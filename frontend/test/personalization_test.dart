// Module 10: the personalised feed in the app — the activity tracker, reasons on
// cards, "not interested" with Undo, and Account › Your feed (FR-22, FR-34, SEC-11).
import 'dart:async';

import 'package:material_ui/material_ui.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:go_router/go_router.dart';
import 'package:khojlo/core/activity/activity_repository.dart';
import 'package:khojlo/core/activity/activity_tracker.dart';
import 'package:khojlo/core/models/business.dart';
import 'package:khojlo/core/models/feed.dart';
import 'package:khojlo/core/models/user.dart';
import 'package:khojlo/core/theme/app_theme.dart';
import 'package:khojlo/features/account/presentation/feed_settings_screen.dart';
import 'package:khojlo/features/auth/auth_controller.dart';
import 'package:khojlo/features/auth/data/auth_repository.dart';
import 'package:khojlo/features/discovery/discovery_providers.dart';
import 'package:khojlo/features/discovery/presentation/home_screen.dart';
import 'package:khojlo/features/legal/privacy_policy.dart';

class _UnusedRepo implements AuthRepository {
  @override
  dynamic noSuchMethod(Invocation invocation) => throw UnimplementedError();
}

AppUser _user({bool personalized = true}) => AppUser(
      id: 1,
      email: 'ayesha@khojlo.app',
      fullName: 'Ayesha Khan',
      role: UserRole.customer,
      avatarTone: 'gold',
      initials: 'AK',
      interests: const ['cafes'],
      isVerified: true,
      personalizedFeed: personalized,
    );

class _Auth extends AuthController {
  _Auth(AppUser user) : super(_UnusedRepo()) {
    state = AuthState(status: AuthStatus.authenticated, user: user);
  }

  final switches = <bool>[];

  @override
  Future<void> setPersonalizedFeed(bool on) async {
    switches.add(on);
    state = state.copyWith(user: _user(personalized: on));
  }
}

class _FakeActivity implements ActivityRepository {
  final calls = <String>[];

  @override
  Future<void> sendEvents(List<Map<String, dynamic>> events) async =>
      calls.add('events:${events.length}');
  @override
  Future<void> hide(int businessId) async => calls.add('hide:$businessId');
  @override
  Future<void> unhide(int businessId) async => calls.add('unhide:$businessId');
  @override
  Future<void> showFewer(String categorySlug) async => calls.add('fewer:$categorySlug');
  @override
  Future<void> undoShowFewer(String categorySlug) async => calls.add('unfewer:$categorySlug');
  @override
  Future<void> clear() async => calls.add('clear');
}

BusinessCard _card(int id, String name, {String? reason}) => BusinessCard(
      id: id,
      name: name,
      tagline: '',
      tone: 'gold',
      address: '',
      priceLevel: r'$$',
      rating: 4.5,
      reviewCount: 3,
      saveCount: 1,
      isVerified: true,
      categoryName: 'Cafés',
      categorySlug: 'cafes',
      reason: reason,
    );

Feed _feed() => Feed(
      greeting: 'Good evening, Ayesha',
      headline: 'Hi',
      categories: const [],
      feedId: 'abc123',
      personalized: true,
      sections: [
        FeedSection(key: 'for_you', title: 'For you', subtitle: '', layout: 'horizontal',
            businesses: [
              _card(1, 'Chai Khana', reason: 'Because you saved Brew & Bloom'),
              _card(2, 'Mornings Café', reason: 'Because you like cafés'),
            ]),
        FeedSection(key: 'trending', title: 'Trending this week', subtitle: '',
            layout: 'list', businesses: [_card(3, 'Forno Italiano')]),
      ],
    );

WhyExplanation _why(int id) => WhyExplanation(
      businessId: id,
      reason: 'Because you saved Brew & Bloom',
      personalized: true,
      score: 61,
      factors: const [
        WhyFactor(key: 'match', label: 'Your taste', detail: 'You like cafés', points: 38),
        WhyFactor(key: 'similar', label: 'Like places you engaged with',
            detail: 'People who liked Brew & Bloom also liked it', points: 15),
        WhyFactor(key: 'near', label: 'Distance', detail: '1.2 km away', points: 8),
        WhyFactor(key: 'fresh', label: 'New on Khojlo',
            detail: 'Opened more than 30 days ago', points: 0),
        WhyFactor(key: 'fatigue', label: 'Shown to you often',
            detail: 'Shown 3 or more times this week and not opened', points: -10),
      ],
    );

void main() {
  group('ActivityTracker', () {
    test('batches events and sends them on flush, at most 50 a request', () async {
      final sent = <int>[];
      final tracker = ActivityTracker((events) async => sent.add(events.length),
          enabled: () => true, batchSize: 1000);
      for (var i = 0; i < 60; i++) {
        tracker.tap(i, surface: 'for_you', position: i, feedId: 'abc');
      }
      expect(sent, isEmpty);
      expect(tracker.pending, 60);
      await tracker.flush();
      expect(sent, [50, 10]);
      expect(tracker.pending, 0);
      tracker.discard();
    });

    test('sends by itself when the batch is full', () async {
      final sent = <List<Map<String, dynamic>>>[];
      final tracker = ActivityTracker((events) async => sent.add(events),
          enabled: () => true, batchSize: 2);
      tracker.tap(7, surface: 'for_you', position: 0, feedId: 'abc');
      tracker.log(const ActivityEvent(ActivityKind.dwell, 7, surface: 'detail', value: 42));
      await Future<void>.delayed(Duration.zero);
      expect(sent.single, [
        {'kind': 'tap', 'business_id': 7, 'surface': 'for_you', 'position': 0, 'feed_id': 'abc'},
        {'kind': 'dwell', 'business_id': 7, 'surface': 'detail', 'value': 42},
      ]);
    });

    test('logs nothing while switched off or signed out, and drops a failed batch', () async {
      var on = false;
      var attempts = 0;
      final tracker = ActivityTracker((_) async {
        attempts++;
        throw Exception('offline');
      }, enabled: () => on);
      tracker.tap(1);
      expect(tracker.pending, 0);
      on = true;
      tracker.tap(1);
      await tracker.flush();
      expect(attempts, 1);
      expect(tracker.pending, 0); // not retried
      tracker.discard();
    });
  });

  test('models read the reason, the feed id and the switch', () {
    final card = BusinessCard.fromJson({'id': 1, 'name': 'X', 'reason': 'New this week'});
    expect(card.reason, 'New this week');
    final feed = Feed.fromJson({
      'greeting': 'Hi', 'headline': 'H', 'categories': [], 'sections': [],
      'feed_id': 'f00d', 'personalized': true, 'has_more': true,
    });
    expect((feed.feedId, feed.personalized, feed.hasMore), ('f00d', true, true));
    final user = AppUser.fromJson({
      'id': 1, 'email': 'a@b.c', 'full_name': 'A', 'role': 'customer',
      'personalized_feed': false,
    });
    expect(user.personalizedFeed, isFalse);
  });

  group('Home', () {
    late _FakeActivity activity;
    late List<Map<String, dynamic>> sent;

    Future<void> pumpHome(WidgetTester tester) async {
      tester.view.physicalSize = const Size(1170, 2532);
      tester.view.devicePixelRatio = 3;
      addTearDown(tester.view.reset);
      activity = _FakeActivity();
      sent = [];
      final router = GoRouter(initialLocation: '/home', routes: [
        GoRoute(path: '/home', builder: (_, __) => const HomeScreen()),
        GoRoute(path: '/business/:id', builder: (_, s) => Text('Business ${s.pathParameters['id']}')),
      ]);
      await tester.pumpWidget(ProviderScope(
        overrides: [
          authControllerProvider.overrideWith((ref) => _Auth(_user())),
          feedProvider.overrideWith((ref) async => _feed()),
          whyProvider.overrideWith((ref, id) async => _why(id)),
          activityRepositoryProvider.overrideWithValue(activity),
          activityTrackerProvider.overrideWithValue(ActivityTracker(
              (events) async => sent.addAll(events),
              enabled: () => true)),
        ],
        child: MaterialApp.router(theme: AppTheme.light(), routerConfig: router),
      ));
      await tester.pump(const Duration(milliseconds: 400));
      await tester.pump(const Duration(milliseconds: 400));
    }

    testWidgets('feed cards say why they are there; Trending has no reasons', (tester) async {
      await pumpHome(tester);
      expect(find.text('Because you saved Brew & Bloom'), findsOneWidget);
      expect(find.text('Because you like cafés'), findsOneWidget);
      expect(find.byKey(const Key('card-reason')), findsNWidgets(2));
      // ⋯ on the two personal cards only.
      expect(find.byKey(const Key('card-more')), findsNWidgets(2));
    });

    testWidgets('a tap is logged with its row, position and feed', (tester) async {
      await pumpHome(tester);
      await tester.tap(find.text('Mornings Café'));
      await tester.pump(const Duration(milliseconds: 400));
      expect(find.text('Business 2'), findsOneWidget);
      final container = ProviderScope.containerOf(tester.element(find.text('Business 2')));
      await container.read(activityTrackerProvider).flush();
      expect(sent.single, {
        'kind': 'tap', 'business_id': 2, 'surface': 'for_you', 'position': 1,
        'feed_id': 'abc123',
      });
    });

    testWidgets('"Not interested" hides the place and offers Undo', (tester) async {
      await pumpHome(tester);
      await tester.tap(find.byKey(const Key('card-more')).first);
      await tester.pumpAndSettle();
      expect(find.text('Why you’re seeing this: Because you saved Brew & Bloom'), findsOneWidget);
      expect(find.text('Show fewer cafés'), findsOneWidget);
      await tester.tap(find.text('Not interested in this place'));
      await tester.pumpAndSettle(); // the sheet closes and the snackbar slides in
      expect(activity.calls, ['hide:1']);
      expect(find.text('Got it. Chai Khana won’t be in your feed.'), findsOneWidget);
      await tester.tap(find.text('Undo'));
      await tester.pump(const Duration(milliseconds: 400));
      expect(activity.calls, ['hide:1', 'unhide:1']);
    });

    testWidgets('"Why am I seeing this?" shows every part of the score', (tester) async {
      await pumpHome(tester);
      await tester.tap(find.byKey(const Key('card-more')).first);
      await tester.pumpAndSettle();
      await tester.tap(find.byKey(const Key('feedback-why')));
      await tester.pumpAndSettle();
      expect(find.text('Why you’re seeing this'), findsOneWidget);
      expect(find.text('61 / 100'), findsOneWidget);
      for (final key in ['match', 'similar', 'near', 'fresh', 'fatigue']) {
        expect(find.byKey(Key('why-$key')), findsOneWidget);
      }
      expect(find.text('+38.0'), findsOneWidget);
      expect(find.text('−10.0'), findsOneWidget);
      expect(find.text('People who liked Brew & Bloom also liked it'), findsOneWidget);
      expect(find.textContaining('Account › Your feed'), findsOneWidget);
      expect(activity.calls, isEmpty); // looking is not feedback
    });

    testWidgets('"Show fewer" sends the category', (tester) async {
      await pumpHome(tester);
      await tester.longPress(find.text('Mornings Café'));
      await tester.pumpAndSettle();
      await tester.tap(find.byKey(const Key('feedback-fewer')));
      await tester.pump(const Duration(milliseconds: 400));
      expect(activity.calls, ['fewer:cafes']);
      expect(find.text('Got it. You’ll see fewer cafés.'), findsOneWidget);
    });
  });

  group('Account › Your feed', () {
    Future<(_Auth, _FakeActivity)> pumpSettings(WidgetTester tester) async {
      tester.view.physicalSize = const Size(1170, 2532);
      tester.view.devicePixelRatio = 3;
      addTearDown(tester.view.reset);
      final auth = _Auth(_user());
      final activity = _FakeActivity();
      final router = GoRouter(routes: [
        GoRoute(path: '/', builder: (_, __) => const FeedSettingsScreen()),
      ]);
      await tester.pumpWidget(ProviderScope(
        overrides: [
          authControllerProvider.overrideWith((ref) => auth),
          activityRepositoryProvider.overrideWithValue(activity),
          feedProvider.overrideWith((ref) => Completer<Feed>().future),
        ],
        child: MaterialApp.router(theme: AppTheme.light(), routerConfig: router),
      ));
      await tester.pumpAndSettle();
      return (auth, activity);
    }

    testWidgets('the switch turns the personalised feed off', (tester) async {
      final (auth, _) = await pumpSettings(tester);
      expect(find.text('On: your feed is ranked for you'), findsOneWidget);
      await tester.tap(find.byKey(const Key('personalised-feed-toggle')));
      await tester.pumpAndSettle();
      expect(auth.switches, [false]);
      expect(find.textContaining('Off: everyone sees'), findsOneWidget);
    });

    testWidgets('clearing activity asks first', (tester) async {
      final (_, activity) = await pumpSettings(tester);
      await tester.tap(find.byKey(const Key('clear-activity')));
      await tester.pumpAndSettle();
      expect(find.text('Clear activity history?'), findsOneWidget);
      expect(activity.calls, isEmpty);
      await tester.tap(find.byKey(const Key('confirm-clear-activity')));
      await tester.pumpAndSettle();
      expect(activity.calls, ['clear']);
      expect(find.text('Activity cleared. Your feed starts fresh.'), findsOneWidget);
    });
  });

  test('the privacy policy explains feed activity, its 90 days and the controls', () {
    final text = [
      for (final section in kPrivacyPolicy) ...section.paragraphs,
      for (final (_, detail) in kPrivacyHighlights) detail,
    ].join(' ');
    expect(text, contains('how long you spend on a business page'));
    expect(text, contains('90 days'));
    expect(text, contains('Account › Your feed'));
    expect(text, contains('feed activity'));
  });
}
