import 'package:dio/dio.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:google_sign_in/google_sign_in.dart';

import '../../core/models/user.dart';
import '../../core/network/api_client.dart';
import '../notifications/push_controller.dart';
import 'data/auth_repository.dart';

/// [offline]: a session is saved but the server couldn't be reached to confirm it
/// (no network, a timeout, a server error). The user is not signed out.
enum AuthStatus { unknown, authenticated, unauthenticated, offline }

class AuthState {
  const AuthState({
    this.status = AuthStatus.unknown,
    this.user,
    this.loading = false,
    this.googleLoading = false,
    this.error,
  });

  final AuthStatus status;
  final AppUser? user;
  final bool loading;
  final bool googleLoading;
  final String? error;

  bool get isAuthenticated => status == AuthStatus.authenticated;

  AuthState copyWith({
    AuthStatus? status,
    AppUser? user,
    bool? loading,
    bool? googleLoading,
    String? error,
    bool clearError = false,
  }) {
    return AuthState(
      status: status ?? this.status,
      user: user ?? this.user,
      loading: loading ?? this.loading,
      googleLoading: googleLoading ?? this.googleLoading,
      error: clearError ? null : (error ?? this.error),
    );
  }
}

final authControllerProvider =
    StateNotifierProvider<AuthController, AuthState>((ref) {
  return AuthController(
    ref.watch(authRepositoryProvider),
    // While still signed in: stop push notifications to this device.
    beforeLogout: () => ref.read(pushControllerProvider.notifier).unregister(),
  )..bootstrap();
});

class AuthController extends StateNotifier<AuthState> {
  AuthController(this._repo, {this._beforeLogout}) : super(const AuthState());

  final AuthRepository _repo;
  final Future<void> Function()? _beforeLogout;

  /// Restore a session from a stored token on launch (and on "Try again" from the
  /// offline screen). Only a rejected session signs the user out; if the server can't
  /// be reached the token is kept and the status becomes [AuthStatus.offline].
  Future<void> bootstrap() async {
    if (!await _repo.hasToken()) {
      state = state.copyWith(status: AuthStatus.unauthenticated);
      return;
    }
    state = state.copyWith(loading: true);
    try {
      final user = await _repo.me();
      state = state.copyWith(
          status: AuthStatus.authenticated, user: user, loading: false);
    } catch (e) {
      if (await _sessionRejected(e)) {
        await _repo.logout();
        final code = e is DioException ? e.response?.statusCode : null;
        state = AuthState(
            status: AuthStatus.unauthenticated,
            // A suspended or banned account sees why on the sign-in screen.
            error: code == 403 ? describeApiError(e) : null);
      } else {
        state = state.copyWith(status: AuthStatus.offline, loading: false);
      }
    }
  }

  /// True when the server says this session is over: the account is suspended or
  /// banned (403), or the access token expired and the refresh token was refused
  /// too (401, after which the API client has already cleared the tokens).
  Future<bool> _sessionRejected(Object error) async {
    if (error is! DioException) return false;
    final code = error.response?.statusCode;
    if (code == 403) return true;
    return code == 401 && !await _repo.hasToken();
  }

  Future<bool> login(String email, String password) async {
    state = state.copyWith(loading: true, clearError: true);
    try {
      final user = await _repo.login(email: email, password: password);
      state = state.copyWith(
          status: AuthStatus.authenticated, user: user, loading: false);
      return true;
    } catch (e) {
      state = state.copyWith(loading: false, error: describeApiError(e));
      return false;
    }
  }

  Future<bool> register({
    required String fullName,
    required String email,
    required String password,
    required UserRole role,
    List<String> interests = const [],
  }) async {
    state = state.copyWith(loading: true, clearError: true);
    try {
      final user = await _repo.register(
        fullName: fullName,
        email: email,
        password: password,
        role: role,
        interests: interests,
      );
      state = state.copyWith(
          status: AuthStatus.authenticated, user: user, loading: false);
      return true;
    } catch (e) {
      state = state.copyWith(loading: false, error: describeApiError(e));
      return false;
    }
  }

  /// Mobile: runs Google's account picker, then signs in to Khojlo.
  Future<bool> loginWithGoogle() => _loginWithGoogle(_repo.signInWithGoogle);

  /// Web: signs in to Khojlo with an account Google's rendered button already
  /// signed in (delivered on [googleSignInEvents]).
  Future<bool> loginWithGoogleAccount(GoogleSignInAccount account) =>
      _loginWithGoogle(() => _repo.signInWithGoogleAccount(account));

  /// Must complete before Google's web button can render.
  Future<void> prepareGoogleSignIn() => _repo.ensureGoogleSignInReady();

  Stream<GoogleSignInAuthenticationEvent> get googleSignInEvents =>
      _repo.googleAuthEvents;

  Future<bool> _loginWithGoogle(Future<AppUser> Function() signIn) async {
    state = state.copyWith(googleLoading: true, clearError: true);
    try {
      final user = await signIn();
      state = state.copyWith(
          status: AuthStatus.authenticated, user: user, googleLoading: false);
      return true;
    } catch (e) {
      googleSignInFailed(e);
      return false;
    }
  }

  void googleSignInFailed(Object error) {
    if (error is GoogleSignInException) {
      final canceled = error.code == GoogleSignInExceptionCode.canceled;
      state = state.copyWith(
        googleLoading: false,
        error: canceled ? null : 'Google sign-in failed. Please try again.',
      );
    } else {
      state = state.copyWith(googleLoading: false, error: describeApiError(error));
    }
  }

  /// Verifies the current user's email with an OTP. Throws on failure (the
  /// caller shows the specific error inline); on success syncs [state.user].
  Future<void> verifyEmailCode(String code) async {
    final user = await _repo.verifyEmail(code);
    state = state.copyWith(user: user);
  }

  /// A customer taps "Register your business": they become a business owner first
  /// (UC-10). Throws so the caller can show what went wrong; on success
  /// [state.user] has the new role.
  Future<void> becomeOwner() async {
    final user = await _repo.becomeOwner();
    state = state.copyWith(user: user);
  }

  /// Records agreement to the current privacy policy; throws so the consent
  /// screen can show what went wrong.
  Future<void> acceptPrivacyPolicy() async {
    final user = await _repo.acceptPrivacyPolicy();
    state = state.copyWith(user: user);
  }

  /// Deletes the account for good, then signs out. Throws (e.g. wrong
  /// password) so the confirmation sheet can show the error.
  Future<void> deleteAccount({String? password}) async {
    await _repo.deleteAccount(password: password);
    try {
      // The server already forgot this device; this also drops its push token.
      await _beforeLogout?.call();
    } catch (_) {}
    await _repo.logout();
    state = const AuthState(status: AuthStatus.unauthenticated);
  }

  /// Turns the personalised feed on or off; throws so the screen can say why.
  Future<void> setPersonalizedFeed(bool on) async {
    final user = await _repo.setPersonalizedFeed(on);
    state = state.copyWith(user: user);
  }

  Future<void> setInterests(List<String> interests) async {
    try {
      final user = await _repo.setInterests(interests);
      state = state.copyWith(user: user);
    } catch (_) {/* non-fatal */}
  }

  /// Saves the edit-profile screen; throws so the screen can show what went wrong.
  Future<void> saveProfile({
    required String fullName,
    required String avatarTone,
    required String? phone,
    required String? avatarKey,
    required List<String> interests,
  }) async {
    var user = await _repo.saveProfile(
      fullName: fullName,
      avatarTone: avatarTone,
      phone: phone,
      avatarKey: avatarKey,
    );
    if (!_sameItems(user.interests, interests)) {
      user = await _repo.setInterests(interests);
    }
    state = state.copyWith(user: user);
  }

  static bool _sameItems(List<String> a, List<String> b) =>
      a.length == b.length && a.toSet().containsAll(b);

  /// The server says this account was just suspended or banned: sign out here, keeping
  /// the reason for the sign-in screen. Returns false if nobody was signed in (a second
  /// refused request, or a sign-in attempt that was refused).
  Future<bool> accountBlocked(String message) async {
    if (!state.isAuthenticated) return false;
    state = AuthState(status: AuthStatus.unauthenticated, error: message);
    await _repo.logout();
    return true;
  }

  Future<void> logout() async {
    try {
      await _beforeLogout?.call();
    } catch (_) {/* never block signing out */}
    await _repo.logout();
    state = const AuthState(status: AuthStatus.unauthenticated);
  }
}
