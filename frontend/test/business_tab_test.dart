import 'package:dio/dio.dart';
import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:go_router/go_router.dart';
import 'package:khojlo/core/models/business.dart';
import 'package:khojlo/core/models/user.dart';
import 'package:khojlo/core/theme/app_theme.dart';
import 'package:khojlo/features/auth/auth_controller.dart';
import 'package:khojlo/features/auth/data/auth_repository.dart';
import 'package:khojlo/features/business/business_providers.dart';
import 'package:khojlo/features/business/presentation/business_tab_screen.dart';

class _UnusedRepo implements AuthRepository {
  @override
  dynamic noSuchMethod(Invocation invocation) => throw UnimplementedError();
}

AppUser _user(UserRole role) => AppUser(
      id: 1,
      email: 'ali@khojlo.app',
      fullName: 'Ali',
      role: role,
      avatarTone: 'gold',
      initials: 'A',
      interests: const [],
      isVerified: true,
      hasPassword: true,
      needsPrivacyConsent: false,
    );

class _Auth extends AuthController {
  _Auth(AppUser user, {this.fail = false}) : super(_UnusedRepo()) {
    state = AuthState(status: AuthStatus.authenticated, user: user);
  }

  final bool fail;
  var becameOwner = 0;

  @override
  Future<void> becomeOwner() async {
    if (fail) {
      throw DioException(
        requestOptions: RequestOptions(path: '/users/me/become-owner'),
        response: Response(
          requestOptions: RequestOptions(path: '/users/me/become-owner'),
          statusCode: 403,
          data: {'detail': 'Your account is suspended.'},
        ),
      );
    }
    becameOwner++;
    state = state.copyWith(user: _user(UserRole.businessOwner));
  }
}

Future<void> _pump(WidgetTester tester, Widget screen,
    {required _Auth auth, List<Override> overrides = const []}) async {
  // Wide enough for the test font (wider than the real one) not to overflow buttons.
  tester.view.physicalSize = const Size(1600, 2400);
  tester.view.devicePixelRatio = 2;
  addTearDown(tester.view.reset);
  final router = GoRouter(routes: [
    GoRoute(path: '/', builder: (_, __) => screen),
    GoRoute(
        path: '/register-business',
        builder: (_, __) => const Scaffold(body: Text('REGISTRATION STEPPER'))),
  ]);
  await tester.pumpWidget(ProviderScope(
    overrides: [
      authControllerProvider.overrideWith((_) => auth),
      ...overrides,
    ],
    child: MaterialApp.router(theme: AppTheme.light(), routerConfig: router),
  ));
  await tester.pumpAndSettle();
}

void main() {
  group('Register your business', () {
    // A customer's list of businesses answers 403, which shows the call to action.
    final asCustomer = myBusinessesProvider
        .overrideWith((_) => Future<List<BusinessCard>>.error('403'));

    testWidgets('a customer becomes an owner first, then the stepper opens', (tester) async {
      final auth = _Auth(_user(UserRole.customer));
      await _pump(tester, const BusinessTabScreen(), auth: auth, overrides: [asCustomer]);

      await tester.tap(find.text('Register your business'));
      await tester.pumpAndSettle();

      expect(auth.becameOwner, 1);
      expect(auth.state.user?.role, UserRole.businessOwner);
      expect(find.text('REGISTRATION STEPPER'), findsOneWidget);
    });

    testWidgets('an owner goes straight to the stepper', (tester) async {
      final auth = _Auth(_user(UserRole.businessOwner));
      await _pump(tester, const BusinessTabScreen(), auth: auth, overrides: [asCustomer]);

      await tester.tap(find.text('Register your business'));
      await tester.pumpAndSettle();

      expect(auth.becameOwner, 0);
      expect(find.text('REGISTRATION STEPPER'), findsOneWidget);
    });

    testWidgets('a refusal keeps the stepper closed and the button usable', (tester) async {
      final auth = _Auth(_user(UserRole.customer), fail: true);
      await _pump(tester, const BusinessTabScreen(), auth: auth, overrides: [asCustomer]);

      await tester.tap(find.text('Register your business'));
      await tester.pumpAndSettle();

      expect(find.text('REGISTRATION STEPPER'), findsNothing);
      expect(find.text('Register your business'), findsOneWidget);
    });
  });
}
