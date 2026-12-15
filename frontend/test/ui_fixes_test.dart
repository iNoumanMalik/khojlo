// Home search bar, home card rows and the "Surprise me" deck.

import 'dart:math';

import 'package:flutter/gestures.dart';
import 'package:material_ui/material_ui.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_secure_storage/flutter_secure_storage.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:go_router/go_router.dart';
import 'package:khojlo/core/models/business.dart';
import 'package:khojlo/core/models/feed.dart';
import 'package:khojlo/core/models/user.dart';
import 'package:khojlo/core/router/app_router.dart';
import 'package:khojlo/core/theme/app_theme.dart';
import 'package:khojlo/core/widgets/fields.dart';
import 'package:khojlo/core/widgets/search_pill.dart';
import 'package:khojlo/features/auth/auth_controller.dart';
import 'package:khojlo/features/auth/data/auth_repository.dart';
import 'package:khojlo/features/discovery/discovery_providers.dart';
import 'package:khojlo/features/discovery/presentation/home_screen.dart';
import 'package:khojlo/features/prototype/surprise_screen.dart';

class _UnusedRepo implements AuthRepository {
  @override
  dynamic noSuchMethod(Invocation invocation) => throw UnimplementedError();
}

class _SignedOut extends AuthController {
  _SignedOut() : super(_UnusedRepo()) {
    state = const AuthState(status: AuthStatus.unauthenticated);
  }
}

class _SignedIn extends AuthController {
  _SignedIn() : super(_UnusedRepo()) {
    state = const AuthState(
      status: AuthStatus.authenticated,
      user: AppUser(
        id: 1,
        email: 'ali@khojlo.app',
        fullName: 'Ali Customer',
        role: UserRole.customer,
        avatarTone: 'gold',
        initials: 'AC',
        interests: [],
        isVerified: true,
      ),
    );
  }
}

Map<String, dynamic> cardJson(int id, String name, {bool promo = false}) => {
      'id': id,
      'name': name,
      'tagline': 'A new place',
      'tone': 'emerald',
      'rating': 4.6,
      'review_count': 12,
      'is_verified': true,
      if (promo) 'active_campaign': {'id': 3, 'name': 'Grand Opening'},
    };

final _feed = Feed.fromJson({
  'greeting': 'Good evening, explorer',
  'headline': '12 hidden gems',
  'categories': [],
  'sections': [
    {
      'key': 'interest',
      'title': 'Because you like cafés',
      'layout': 'horizontal',
      'businesses': [cardJson(1, 'Brew & Bloom', promo: true), cardJson(2, 'Mornings Café')],
    }
  ],
});

void _phone(WidgetTester tester) {
  tester.view.physicalSize = const Size(1080, 2340);
  tester.view.devicePixelRatio = 3.0;
  addTearDown(tester.view.reset);
}

Future<void> _settle(WidgetTester tester) async {
  for (var i = 0; i < 3; i++) {
    await tester.pump(const Duration(milliseconds: 300));
  }
}

void main() {
  testWidgets('the whole home search bar opens Explore, including its top edge',
      (tester) async {
    _phone(tester);
    final router = GoRouter(initialLocation: '/home', routes: [
      GoRoute(path: '/home', builder: (_, __) => const HomeScreen()),
      GoRoute(path: '/explore', builder: (_, __) => const Text('Explore page')),
    ]);
    await tester.pumpWidget(ProviderScope(
      overrides: [
        authControllerProvider.overrideWith((ref) => _SignedIn()),
        feedProvider.overrideWith((ref) async => _feed),
      ],
      child: MaterialApp.router(theme: AppTheme.light(), routerConfig: router),
    ));
    await _settle(tester);

    // The cards under the featured card fit, promotion badge included (no overflow).
    expect(find.text('Promotion'), findsOneWidget);
    expect(tester.takeException(), isNull);

    // It used to take taps only in its bottom strip (it was shifted with a Transform).
    final pill = tester.getRect(find.byType(SearchPill));
    await tester.tapAt(pill.topCenter + const Offset(0, 4));
    await _settle(tester);
    expect(find.text('Explore page'), findsOneWidget);
  });

  group('Surprise me', () {
    setUp(() => FlutterSecureStorage.setMockInitialValues({}));

    Future<void> open(WidgetTester tester, {int places = 3}) async {
      _phone(tester);
      final deck = [
        for (var i = 1; i <= places; i++) BusinessCard.fromJson(cardJson(i, 'Place $i')),
      ];
      final router = GoRouter(routes: [
        GoRoute(path: '/', builder: (_, __) => const SurpriseScreen()),
        GoRoute(
            path: '/business/:id',
            builder: (_, state) => Text('Business ${state.pathParameters['id']}')),
      ]);
      // A new key: opening it again is a fresh start of the app.
      await tester.pumpWidget(ProviderScope(
        key: UniqueKey(),
        overrides: [surpriseProvider.overrideWith((ref) async => deck)],
        child: MaterialApp.router(theme: AppTheme.light(), routerConfig: router),
      ));
      await _settle(tester);
    }

    Future<void> slide(WidgetTester tester, double dy) async {
      await tester.fling(find.byType(PageView), Offset(0, dy), 1500);
      await tester.pumpAndSettle();
    }

    Finder onScreen(String text) => find.text(text).hitTestable();

    testWidgets('the cards never end, and no count is shown', (tester) async {
      await open(tester);
      expect(find.text('Place 1'), findsOneWidget);
      for (var i = 0; i < 10; i++) {
        expect(find.textContaining(' of 3'), findsNothing);
        await tester.tap(find.text('Skip'));
        await _settle(tester);
      }
      expect(find.textContaining('seen all'), findsNothing);
      expect(find.textContaining('Place '), findsWidgets);
      expect(tester.takeException(), isNull);
    });

    testWidgets('a single business can be skipped again and again', (tester) async {
      await open(tester, places: 1);
      for (var i = 0; i < 4; i++) {
        await tester.tap(find.text('Skip'));
        await _settle(tester);
        // Back in the middle, not stuck off-screen.
        expect(tester.getCenter(find.text('Place 1').last).dx, inInclusiveRange(0, 360));
      }
    });

    testWidgets('the scroll view fills the screen and moves both ways', (tester) async {
      await open(tester);
      await tester.tap(find.byTooltip('Switch to scroll view'));
      await tester.pumpAndSettle();
      expect(find.text('Skip'), findsNothing);
      expect(onScreen('Place 1'), findsOneWidget); // the same business as before
      expect(tester.getSize(find.byType(PageView)), const Size(360, 780));

      await slide(tester, -400);
      await slide(tester, -400);
      await slide(tester, 400);
      expect(onScreen('Place 2'), findsOneWidget);
      await tester.tap(onScreen('View'));
      await tester.pumpAndSettle();
      expect(find.text('Business 2'), findsOneWidget);
      expect(tester.takeException(), isNull);
    });

    testWidgets('scrolling never ends, and switching back keeps the place', (tester) async {
      await open(tester);
      await tester.tap(find.byTooltip('Switch to scroll view'));
      await tester.pumpAndSettle();
      for (var i = 0; i < 8; i++) {
        await slide(tester, -400);
      }
      expect(tester.widget<PageView>(find.byType(PageView)).controller!.page, 8);
      final shown = [1, 2, 3].singleWhere((i) => onScreen('Place $i').evaluate().isNotEmpty);
      await tester.tap(find.byTooltip('Switch to swipe view'));
      await tester.pumpAndSettle();
      await tester.tap(find.text('View'));
      await tester.pumpAndSettle();
      expect(find.text('Business $shown'), findsOneWidget);
    });

    testWidgets('a mouse wheel turns one card per push', (tester) async {
      await open(tester);
      await tester.tap(find.byTooltip('Switch to scroll view'));
      await tester.pumpAndSettle();
      final mouse = TestPointer(1, PointerDeviceKind.mouse);
      await tester.sendEventToBinding(mouse.hover(tester.getCenter(find.byType(PageView))));
      Future<void> wheel(double dy, int ms) async {
        await tester.sendEventToBinding(
            mouse.scroll(Offset(0, dy), timeStamp: Duration(milliseconds: ms)));
        await tester.pump(const Duration(milliseconds: 20));
      }

      // A trackpad's run of events, slowing down.
      for (var ms = 2000; ms < 2800; ms += 40) {
        await wheel(60, ms);
      }
      await tester.pumpAndSettle();
      expect(onScreen('Place 2'), findsOneWidget);
      await wheel(100, 4000);
      await tester.pumpAndSettle();
      expect(onScreen('Place 3'), findsOneWidget);
      await wheel(-100, 6000);
      await tester.pumpAndSettle();
      expect(onScreen('Place 2'), findsOneWidget);
    });

    testWidgets('on a wide screen the card stays phone-shaped', (tester) async {
      await open(tester);
      tester.view.physicalSize = const Size(1400, 800);
      tester.view.devicePixelRatio = 1;
      await tester.pumpAndSettle();
      await tester.tap(find.byTooltip('Switch to scroll view'));
      await tester.pumpAndSettle();
      expect(tester.getRect(find.byType(PageView)), const Rect.fromLTWH(470, 0, 460, 800));
      expect(tester.takeException(), isNull);
    });

    testWidgets('the chosen view is remembered', (tester) async {
      await open(tester);
      await tester.tap(find.byTooltip('Switch to scroll view'));
      await tester.pumpAndSettle();
      await open(tester);
      await tester.pumpAndSettle();
      expect(find.byType(PageView), findsOneWidget);
    });

    test('a new round has every place once and doesn’t open with the last ones seen', () {
      for (final size in [1, 2, 3, 8, 33]) {
        final deck = [
          for (var i = 1; i <= size; i++) BusinessCard.fromJson(cardJson(i, 'Place $i')),
        ];
        final gap = [5, size ~/ 2].reduce((a, b) => a < b ? a : b);
        for (var seed = 0; seed < 50; seed++) {
          final round = nextRound(deck, deck, random: Random(seed));
          expect({for (final b in round) b.id}.length, size);
          expect(round.length, size);
          final last = {for (final b in deck.skip(size - gap)) b.id};
          expect(round.take(gap).where((b) => last.contains(b.id)), isEmpty);
        }
      }
    });
  });

  group('the welcome screen', () {
    Future<void> open(WidgetTester tester) async {
      _phone(tester);
      // Wider: the test font is, and Google's button doesn't fit 360.
      tester.view.physicalSize = const Size(1170, 2532);
      await tester.pumpWidget(ProviderScope(
        overrides: [authControllerProvider.overrideWith((ref) => _SignedOut())],
        child: Consumer(
          builder: (_, ref, __) => MaterialApp.router(
              theme: AppTheme.light(), routerConfig: ref.watch(routerProvider)),
        ),
      ));
      await tester.pumpAndSettle();
    }

    testWidgets('“I already have an account” opens Sign in', (tester) async {
      await open(tester);
      await tester.tap(find.text('I already have an account'));
      await tester.pumpAndSettle();
      expect(find.text('Welcome back'), findsOneWidget);
      expect(find.text('Create your account'), findsNothing);
    });

    testWidgets('“Get started” still opens Sign up', (tester) async {
      await open(tester);
      for (final label in ['Next', 'Next', 'Get started']) {
        await tester.tap(find.text(label));
        await tester.pumpAndSettle();
      }
      expect(find.text('Create your account'), findsOneWidget);
    });
  });

  testWidgets('password fields have an eye to show and hide the password', (tester) async {
    await tester.pumpWidget(MaterialApp(
      theme: AppTheme.light(),
      home: const Scaffold(body: AppField(label: 'Password', obscure: true)),
    ));
    EditableText field() => tester.widget<EditableText>(find.byType(EditableText));
    expect(field().obscureText, isTrue);
    await tester.tap(find.byTooltip('Show password'));
    await tester.pump();
    expect(field().obscureText, isFalse);
    await tester.tap(find.byTooltip('Hide password'));
    await tester.pump();
    expect(field().obscureText, isTrue);
  });
}
