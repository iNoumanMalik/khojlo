import 'package:dio/dio.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:khojlo/core/models/user.dart';
import 'package:khojlo/features/auth/auth_controller.dart';
import 'package:khojlo/features/auth/data/auth_repository.dart';

/// Stands in for the API: `me()` answers (or fails) as scripted.
class _FakeRepo implements AuthRepository {
  _FakeRepo({this.hasSavedToken = true});

  bool hasSavedToken;
  Future<AppUser> Function() onMe = () async => _user();
  var logouts = 0;

  @override
  Future<bool> hasToken() async => hasSavedToken;

  @override
  Future<AppUser> me() => onMe();

  @override
  Future<void> logout() async {
    logouts++;
    hasSavedToken = false;
  }

  @override
  dynamic noSuchMethod(Invocation invocation) => throw UnimplementedError();
}

AppUser _user({UserRole role = UserRole.customer}) => AppUser(
      id: 1,
      email: 'ali@khojlo.app',
      fullName: 'Ali Customer',
      role: role,
      avatarTone: 'gold',
      initials: 'AC',
      interests: const [],
      isVerified: true,
      hasPassword: true,
      needsPrivacyConsent: false,
    );

DioException _failure({int? status, DioExceptionType? type}) {
  final request = RequestOptions(path: '/users/me');
  return DioException(
    requestOptions: request,
    type: type ?? DioExceptionType.badResponse,
    response: status == null
        ? null
        : Response(requestOptions: request, statusCode: status),
  );
}

void main() {
  group('restoring a saved session at launch', () {
    test('no saved token means signed out', () async {
      final auth = AuthController(_FakeRepo(hasSavedToken: false));
      await auth.bootstrap();
      expect(auth.state.status, AuthStatus.unauthenticated);
    });

    test('a valid session signs the user straight in', () async {
      final auth = AuthController(_FakeRepo());
      await auth.bootstrap();
      expect(auth.state.status, AuthStatus.authenticated);
      expect(auth.state.user?.email, 'ali@khojlo.app');
      expect(auth.state.loading, isFalse);
    });

    test('no network keeps the session and waits offline', () async {
      final repo = _FakeRepo()
        ..onMe = () async =>
            throw _failure(type: DioExceptionType.connectionError);
      final auth = AuthController(repo);
      await auth.bootstrap();

      expect(auth.state.status, AuthStatus.offline);
      expect(auth.state.loading, isFalse);
      expect(repo.logouts, 0, reason: 'a dropped connection must not sign anyone out');
      expect(repo.hasSavedToken, isTrue);
    });

    test('a timeout or a server error is also just offline', () async {
      for (final failure in [
        _failure(type: DioExceptionType.receiveTimeout),
        _failure(status: 500),
        _failure(status: 502),
      ]) {
        final repo = _FakeRepo()..onMe = () async => throw failure;
        final auth = AuthController(repo);
        await auth.bootstrap();
        expect(auth.state.status, AuthStatus.offline, reason: '$failure');
        expect(repo.logouts, 0);
      }
    });

    test('a refresh token the server refused signs the user out', () async {
      final repo = _FakeRepo();
      // The API client clears the tokens when the refresh is rejected, then the 401 surfaces.
      repo.onMe = () async {
        repo.hasSavedToken = false;
        throw _failure(status: 401);
      };
      final auth = AuthController(repo);
      await auth.bootstrap();
      expect(auth.state.status, AuthStatus.unauthenticated);
    });

    test('a 401 while the tokens are still saved is offline, not a sign-out', () async {
      // The refresh call itself failed (network), so the tokens were kept.
      final repo = _FakeRepo()..onMe = () async => throw _failure(status: 401);
      final auth = AuthController(repo);
      await auth.bootstrap();
      expect(auth.state.status, AuthStatus.offline);
      expect(repo.logouts, 0);
    });

    test('a suspended or banned account (403) is signed out', () async {
      final repo = _FakeRepo()..onMe = () async => throw _failure(status: 403);
      final auth = AuthController(repo);
      await auth.bootstrap();
      expect(auth.state.status, AuthStatus.unauthenticated);
      expect(repo.logouts, 1);
    });

    test('trying again after the network returns signs the user in', () async {
      var online = false;
      final repo = _FakeRepo()
        ..onMe = () async => online
            ? _user()
            : throw _failure(type: DioExceptionType.connectionError);
      final auth = AuthController(repo);

      await auth.bootstrap();
      expect(auth.state.status, AuthStatus.offline);

      online = true;
      await auth.bootstrap();
      expect(auth.state.status, AuthStatus.authenticated);
      expect(auth.state.user, isNotNull);
    });
  });
}
