// User-reported bugs, 17 Dec 2026: the typing bubble (1), live pop-ups (2), the case
// behind a notice (5), tab links from notifications (6) and a ban ending the session (7).
import 'dart:convert';
import 'dart:typed_data';

import 'package:dio/dio.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:go_router/go_router.dart';
import 'package:khojlo/core/models/notification.dart';
import 'package:khojlo/core/models/user.dart';
import 'package:khojlo/core/network/api_client.dart';
import 'package:khojlo/core/router/app_router.dart';
import 'package:khojlo/core/storage/token_storage.dart';
import 'package:khojlo/core/theme/app_theme.dart';
import 'package:khojlo/core/ui/messenger.dart';
import 'package:khojlo/features/auth/auth_controller.dart';
import 'package:khojlo/features/auth/data/auth_repository.dart';
import 'package:khojlo/features/chat/chat_providers.dart';
import 'package:khojlo/features/chat/presentation/conversation_screen.dart';
import 'package:khojlo/features/notifications/data/notifications_repository.dart';
import 'package:khojlo/features/notifications/push_controller.dart';
import 'package:khojlo/features/notifications/presentation/notice_screen.dart';
import 'package:material_ui/material_ui.dart';

import 'chat_test.dart' as chat hide main;
import 'notifications_test.dart' as notes hide main;

/// Signed in, until told otherwise.
class _FakeAuthRepo implements AuthRepository {
  var logouts = 0;
  bool signedIn = true;

  @override
  Future<bool> hasToken() async => signedIn;

  @override
  Future<AppUser> me() async => const AppUser(
        id: 1,
        email: 'ali@khojlo.app',
        fullName: 'Ali Raza',
        role: UserRole.customer,
        avatarTone: 'gold',
        initials: 'AR',
        interests: [],
        isVerified: true,
        hasPassword: true,
        needsPrivacyConsent: false,
      );

  @override
  Future<void> logout() async {
    logouts++;
    signedIn = false;
  }

  @override
  dynamic noSuchMethod(Invocation invocation) => throw UnimplementedError();
}

/// No saved tokens, so no secure storage is touched.
class _NoTokens extends TokenStorage {
  @override
  Future<String?> get accessToken async => null;
  @override
  Future<String?> get refreshToken async => null;
}

/// Answers every request with the given status, body and headers.
class _Answer implements HttpClientAdapter {
  _Answer(this.status, this.body, [this.headers = const {}]);
  final int status;
  final Map<String, dynamic> body;
  final Map<String, List<String>> headers;

  @override
  Future<ResponseBody> fetch(RequestOptions options, Stream<Uint8List>? requestStream,
          Future<void>? cancelFuture) async =>
      ResponseBody.fromString(jsonEncode(body), status, headers: {
        Headers.contentTypeHeader: [Headers.jsonContentType],
        ...headers,
      });

  @override
  void close({bool force = false}) {}
}

class _NoticeRepo extends notes.FakeNotifications {
  _NoticeRepo(this.detail);
  final NoticeDetail detail;
  final opened = <int>[];

  @override
  Future<NoticeDetail> notice(int id) async {
    opened.add(id);
    return detail;
  }
}

NoticeDetail _warning({String link = ''}) => NoticeDetail.fromJson({
      'id': 9,
      'kind': 'account',
      'title': 'A warning from Khojlo',
      'body': 'Harassment, hate or threats. Tap to see why.',
      'route': '/notices/9',
      'is_read': true,
      'created_at': '2026-12-17T10:00:00Z',
      'details': {
        'action': 'warning',
        'what': 'Your Khojlo account',
        'excerpt': 'You people are useless',
        'reason': 'Harassment, hate or threats',
        'note': 'Your messages to Chai Corner were insulting.',
        'outcome': 'Nothing has changed on your account. This is a warning.',
        'next_steps': 'Please read the Community Guidelines.',
        'link': link,
        'link_label': link.isEmpty ? '' : 'Open your offers',
      },
    });

void main() {
  group('bug 7: a suspended or banned account is signed out at once', () {
    test('the API client reports a blocked account, and only that', () async {
      final client = ApiClient(_NoTokens());
      final reasons = <String>[];
      client.blocked.listen(reasons.add);

      client.dio.httpClientAdapter = _Answer(403, {'detail': 'Admin account required'});
      await expectLater(client.dio.get('/admin/overview'), throwsA(isA<DioException>()));

      client.dio.httpClientAdapter = _Answer(
          403, {'detail': 'This account has been banned.'}, {'x-account-status': ['blocked']});
      await expectLater(client.dio.post('/businesses/4/save'), throwsA(isA<DioException>()));
      await Future<void>.delayed(Duration.zero);

      expect(reasons, ['This account has been banned.']);
    });

    test('the first refusal signs out with the reason; the rest change nothing', () async {
      final repo = _FakeAuthRepo();
      final auth = AuthController(repo);
      await auth.bootstrap();
      expect(auth.state.isAuthenticated, isTrue);

      expect(await auth.accountBlocked('Banned: scam or fraud.'), isTrue);
      expect(auth.state.status, AuthStatus.unauthenticated);
      expect(auth.state.error, 'Banned: scam or fraud.'); // shown on the sign-in screen
      expect(repo.logouts, 1);

      expect(await auth.accountBlocked('Banned: scam or fraud.'), isFalse);
      expect(repo.logouts, 1);
    });

    test('a blocked account at launch also sees why', () async {
      final request = RequestOptions(path: '/users/me');
      final repo = _FakeAuthRepo();
      final auth = AuthController(_ThrowingMe(repo, DioException(
        requestOptions: request,
        response: Response(
            requestOptions: request,
            statusCode: 403,
            data: {'detail': 'Your account is suspended until 20 Dec 2026.'}),
      )));
      await auth.bootstrap();
      expect(auth.state.status, AuthStatus.unauthenticated);
      expect(auth.state.error, 'Your account is suspended until 20 Dec 2026.');
    });
  });

  group('bug 6: links from notifications', () {
    testWidgets('a tab is switched to, any other screen is pushed', (tester) async {
      final router = GoRouter(initialLocation: '/notifications', routes: [
        StatefulShellRoute.indexedStack(
          builder: (_, __, shell) => shell,
          branches: [
            StatefulShellBranch(routes: [
              GoRoute(path: '/home', builder: (_, __) => const Text('home tab')),
            ]),
            StatefulShellBranch(routes: [
              GoRoute(path: '/business', builder: (_, __) => const Text('business tab')),
            ]),
          ],
        ),
        GoRoute(path: '/notifications', builder: (_, __) => const Text('notifications')),
        GoRoute(path: '/guidelines', builder: (_, __) => const Text('guidelines')),
      ]);
      await tester.pumpWidget(MaterialApp.router(routerConfig: router));

      openAppRoute(router, '/home'); // "Your account is active again"
      await tester.pumpAndSettle();
      expect(tester.takeException(), isNull);
      expect(find.text('home tab'), findsOneWidget);

      openAppRoute(router, '/guidelines');
      await tester.pumpAndSettle();
      expect(find.text('guidelines'), findsOneWidget);
      expect(router.canPop(), isTrue, reason: 'Back returns to where you were');
    });
  });

  group('bug 5: a notice shows the actual case', () {
    Future<_NoticeRepo> pumpNotice(WidgetTester tester, NoticeDetail detail) async {
      tester.view.physicalSize = const Size(1440, 3200);
      tester.view.devicePixelRatio = 3.0;
      addTearDown(tester.view.reset);
      final repo = _NoticeRepo(detail);
      final router = GoRouter(routes: [
        GoRoute(path: '/', builder: (_, __) => const NoticeScreen(id: 9)),
        GoRoute(path: '/guidelines', builder: (_, __) => const Text('guidelines')),
        GoRoute(path: '/offers/:id', builder: (_, s) => Text('offers ${s.pathParameters['id']}')),
      ]);
      await tester.pumpWidget(ProviderScope(
        overrides: [notificationsRepositoryProvider.overrideWithValue(repo)],
        child: MaterialApp.router(theme: AppTheme.light(), routerConfig: router),
      ));
      await tester.pumpAndSettle();
      return repo;
    }

    testWidgets('what happened, the reason and the moderator’s note', (tester) async {
      final repo = await pumpNotice(tester, _warning());
      expect(repo.opened, [9]);
      expect(find.text('A warning from Khojlo'), findsOneWidget);
      expect(find.text('“You people are useless”'), findsOneWidget);
      expect(find.text('Harassment, hate or threats'), findsOneWidget);
      expect(find.text('NOTE FROM THE MODERATOR'), findsOneWidget);
      expect(find.text('Your messages to Chai Corner were insulting.'), findsOneWidget);
      expect(find.text('Nothing has changed on your account. This is a warning.'),
          findsOneWidget);

      await tester.tap(find.text('Community Guidelines'));
      await tester.pumpAndSettle();
      expect(find.text('guidelines'), findsOneWidget);
    });

    testWidgets('a notice about an offer opens the offers', (tester) async {
      await pumpNotice(tester, _warning(link: '/offers/5'));
      await tester.tap(find.text('Open your offers'));
      await tester.pumpAndSettle();
      expect(find.text('offers 5'), findsOneWidget);
    });

    test('older notices without details still parse', () {
      final n = NoticeDetail.fromJson({
        'id': 1,
        'kind': 'account',
        'title': 'Thanks for your report',
        'body': 'We reviewed it.',
        'route': '/guidelines',
        'is_read': false,
        'created_at': '2026-12-01T10:00:00Z',
      });
      expect(n.details, isNull);
      expect(n.notification.title, 'Thanks for your report');
    });
  });

  group('bug 2: live pop-ups while the app is open', () {
    testWidgets('a live notice shows a pop-up that opens it', (tester) async {
      final repo = notes.FakeNotifications();
      final c = await notes.pumpApp(tester, const Scaffold(body: Text('home')), repo: repo);
      c.read(pushControllerProvider.notifier).showLive({
        'id': 9,
        'kind': 'account',
        'title': 'A warning from Khojlo',
        'body': 'Tap to see why.',
        'route': '/business/4',
      });
      await notes.settle(tester);
      expect(find.text('A warning from Khojlo'), findsOneWidget);
      await tester.tap(find.text('Open'));
      await notes.settle(tester);
      expect(find.text('business 4'), findsOneWidget);
      expect(rootMessengerKey.currentState, isNotNull);
    });
  });

  group('bug 1: typing', () {
    testWidgets('the other side typing shows a bubble at the bottom of the chat',
        (tester) async {
      final realtime = chat.FakeRealtime();
      final c = chat.makeContainer(chat.FakeChat(), realtime);
      addTearDown(c.dispose);
      tester.view.physicalSize = const Size(1440, 2600);
      tester.view.devicePixelRatio = 3.0;
      addTearDown(tester.view.reset);
      final router = GoRouter(routes: [
        GoRoute(path: '/', builder: (_, __) => const ConversationScreen(conversationId: 1)),
      ]);
      await tester.pumpWidget(UncontrolledProviderScope(
        container: c,
        child: MaterialApp.router(theme: AppTheme.light(), routerConfig: router),
      ));
      await chat.settle(tester);
      expect(find.byType(TypingBubble), findsNothing);

      realtime.emit({'type': 'typing', 'conversation_id': 1, 'side': 'business'});
      await tester.pump(); // the event arrives
      await tester.pump(); // the screen rebuilds
      expect(c.read(conversationControllerProvider(1)).otherTyping, isTrue);
      expect(find.byType(TypingBubble), findsOneWidget);
      expect(find.text('typing…'), findsOneWidget);

      await tester.pump(ConversationController.typingShownFor);
      await tester.pump();
      expect(find.byType(TypingBubble), findsNothing);
    });
  });
}

/// The repo above, but `me()` fails as given.
class _ThrowingMe extends _FakeAuthRepo {
  _ThrowingMe(this._inner, this._error);
  final _FakeAuthRepo _inner;
  final Object _error;

  @override
  Future<AppUser> me() async => throw _error;

  @override
  Future<void> logout() => _inner.logout();
}
