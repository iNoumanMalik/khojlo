// Module 8 R2, stage 1: "I'm here", Visited reviews, what visitors confirm, and the wait
// before a first review (FR-35, BR-28).

import 'package:dio/dio.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:khojlo/core/location/location_service.dart';
import 'package:khojlo/core/models/business.dart';
import 'package:khojlo/core/models/otp.dart';
import 'package:khojlo/core/models/review.dart';
import 'package:khojlo/core/models/user.dart';
import 'package:khojlo/core/storage/token_storage.dart';
import 'package:khojlo/core/theme/app_theme.dart';
import 'package:khojlo/features/auth/data/auth_repository.dart';
import 'package:khojlo/features/auth/presentation/email_verification_sheet.dart';
import 'package:khojlo/features/reviews/data/reviews_repository.dart';
import 'package:khojlo/features/reviews/presentation/business_reviews_section.dart';
import 'package:khojlo/features/reviews/presentation/review_sheets.dart';
import 'package:khojlo/features/reviews/presentation/widgets/rating_summary.dart';
import 'package:khojlo/features/reviews/presentation/widgets/review_card.dart';
import 'package:khojlo/features/visits/data/visits_repository.dart';
import 'package:khojlo/features/visits/presentation/visit_card.dart';
import 'package:material_ui/material_ui.dart';

import 'reviews_test.dart' show FakeReviews, review, settle;

BusinessDetail shop([Map<String, dynamic> extra = const {}]) => BusinessDetail.fromJson({
      'id': 7,
      'name': 'Brew & Bloom',
      'price_level': r'$$',
      'tone': 'gold',
      'latitude': 33.7,
      'longitude': 73.0,
      ...extra,
    });

class FakeVisits extends VisitsRepository {
  FakeVisits({this.refusal}) : super(Dio());
  final String? refusal;
  final fixes = <LocationFix>[];
  final answers = <Set<PageMistake>>[];

  @override
  Future<CheckIn> checkIn(int businessId, LocationFix fix) async {
    fixes.add(fix);
    if (refusal != null) {
      final options = RequestOptions(path: '/');
      throw DioException(
          requestOptions: options,
          response: Response(
              requestOptions: options, statusCode: 409, data: {'detail': refusal}));
    }
    return const CheckIn(id: 5);
  }

  @override
  Future<void> answer(int checkInId, Set<PageMistake> wrong) async => answers.add({...wrong});
}

class FixedLocation extends LocationService {
  FixedLocation(this.result);
  final LocationResult result;

  @override
  Future<LocationResult> locate({bool prompt = false, bool fresh = false}) async {
    expect((prompt, fresh), (true, true)); // ask, and no cached position
    return result;
  }
}

const here = LocationResult(
    LocationStatus.available, LocationFix(33.7, 73.0, accuracy: 12, isMocked: true));

Future<void> pump(WidgetTester tester, Widget child, List<Override> overrides,
    {Size size = const Size(1440, 2600)}) async {
  tester.view.physicalSize = size;
  tester.view.devicePixelRatio = 3.0;
  addTearDown(tester.view.reset);
  final c = ProviderContainer(overrides: overrides);
  addTearDown(c.dispose);
  await tester.pumpWidget(UncontrolledProviderScope(
    container: c,
    child: MaterialApp(
        theme: AppTheme.light(),
        home: Scaffold(body: SingleChildScrollView(child: child))),
  ));
  await settle(tester);
}

void main() {
  group('"I\'m here"', () {
    Future<FakeVisits> open(WidgetTester tester,
        {String? refusal,
        LocationResult location = here,
        Map<String, dynamic> business = const {},
        bool android = true}) async {
      final repo = FakeVisits(refusal: refusal);
      await pump(tester, VisitCard(business: shop(business)), [
        visitsRepositoryProvider.overrideWithValue(repo),
        locationServiceProvider.overrideWithValue(FixedLocation(location)),
        canCheckInProvider.overrideWithValue(android),
      ]);
      return repo;
    }

    Future<void> tapHere(WidgetTester tester) async {
      await tester.tap(find.byKey(const Key('im-here')));
      await settle(tester);
    }

    testWidgets('checks in with the accuracy and the mock flag, then asks about the page',
        (tester) async {
      final repo = await open(tester);
      await tapHere(tester);
      expect(repo.fixes.single.accuracy, 12);
      expect(repo.fixes.single.isMocked, isTrue);
      expect(find.text('Was everything on the page right?'), findsOneWidget);

      await tester.tap(find.text('Yes, all of it'));
      await settle(tester);
      expect(repo.answers.single, isEmpty);
      expect(find.textContaining('You checked in today'), findsOneWidget);
      expect(find.byKey(const Key('im-here')), findsNothing);
      await tester.pump(const Duration(seconds: 5));
    });

    testWidgets('says what was wrong', (tester) async {
      final repo = await open(tester);
      await tapHere(tester);
      await tester.tap(find.byKey(const Key('wrong-hours')));
      await tester.tap(find.byKey(const Key('wrong-prices')));
      await tester.tap(find.byKey(const Key('wrong-hours'))); // changed their mind
      await tester.pump();
      await tester.tap(find.text('Send'));
      await settle(tester);
      expect(repo.answers.single, {PageMistake.prices});
      await tester.pump(const Duration(seconds: 5));
    });

    testWidgets('the question can be skipped', (tester) async {
      final repo = await open(tester);
      await tapHere(tester);
      await tester.tap(find.text('Skip'));
      await settle(tester);
      expect(repo.answers, isEmpty);
      expect(find.textContaining('You checked in today'), findsOneWidget);
    });

    testWidgets('a refusal is shown in the server\'s words', (tester) async {
      await open(tester, refusal: 'You don’t seem to be at Brew & Bloom.');
      await tapHere(tester);
      expect(find.text('You don’t seem to be at Brew & Bloom.'), findsOneWidget);
      expect(find.byKey(const Key('im-here')), findsOneWidget); // can try again
      await tester.pump(const Duration(seconds: 5));
    });

    for (final (status, words) in [
      (LocationStatus.denied, 'needs your location'),
      (LocationStatus.deniedForever, 'needs your location'),
      (LocationStatus.serviceDisabled, 'Turn on location'),
      (LocationStatus.error, 'Couldn’t find where you are'),
    ]) {
      testWidgets('without a location (${status.name}) it says why', (tester) async {
        final repo = await open(tester, location: LocationResult(status));
        await tapHere(tester);
        expect(find.textContaining(words), findsOneWidget);
        expect(repo.fixes, isEmpty);
        await tester.pump(const Duration(seconds: 5));
      });
    }

    testWidgets('only on Android, and not for the owner or without a pin', (tester) async {
      await open(tester, android: false);
      expect(find.byKey(const Key('visit-card')), findsNothing);
      await open(tester, business: {'is_owner': true});
      expect(find.byKey(const Key('visit-card')), findsNothing);
      await open(tester, business: {'latitude': null, 'longitude': null});
      expect(find.byKey(const Key('visit-card')), findsNothing);
    });

    testWidgets('remembers today\'s check-in', (tester) async {
      await open(tester, business: {
        'my_check_in': {'id': 5, 'answered': true}
      });
      expect(find.textContaining('You checked in today'), findsOneWidget);
      expect(find.byKey(const Key('im-here')), findsNothing);
    });

    testWidgets('fits a small phone', (tester) async {
      final repo = FakeVisits();
      await pump(
          tester,
          VisitCard(business: shop({'name': 'A very long business name that keeps going'})),
          [
            visitsRepositoryProvider.overrideWithValue(repo),
            locationServiceProvider.overrideWithValue(FixedLocation(here)),
          ],
          size: const Size(1080, 1900));
      await tapHere(tester);
      expect(tester.takeException(), isNull);
    });
  });

  test('what visitors say reads naturally', () {
    String say(List<String> confirmed, [String? open]) => shop({
          'confirmed_by_visitors': confirmed,
          'last_confirmed_open': open,
        }).visitorsSay;
    expect(say([]), '');
    expect(say(['hours']), 'Confirmed by visitors: opening hours.');
    expect(say(['hours', 'prices', 'location'], '2026-12-12'),
        'Confirmed by visitors: opening hours, prices and place on the map. '
        'Last confirmed open on 12 Dec.');
  });

  testWidgets('a Visited review has a badge, and the summary counts them', (tester) async {
    Review visited(bool v) => Review(
        id: 1, businessId: 7, rating: 5, comment: 'Good', visited: v,
        author: const ReviewAuthor(id: 1, name: 'Ali R.', initials: 'A', tone: 'gold'),
        createdAt: DateTime.now());
    await pump(
        tester,
        Column(children: [
          ReviewCard(review: visited(true)),
          ReviewCard(review: visited(false)),
          const ReviewSummaryCard(
              summary: ReviewSummary(
                  average: 4.5, count: 4, visited: 3, distribution: {5: 4})),
        ]),
        []);
    expect(find.text('Visited'), findsOneWidget);
    expect(find.text('3 visited'), findsOneWidget);
  });

  testWidgets('a new account is told when it can review', (tester) async {
    const wait = 'New accounts can write reviews after 24 hours.';
    await pump(
        tester, const BusinessReviewsSection(businessId: 7, businessName: 'Brew & Bloom'), [
      reviewsRepositoryProvider.overrideWithValue(_Waiting(wait)),
    ]);
    expect(find.text(wait), findsOneWidget);
    expect(find.text('Write a review'), findsNothing);
  });

  testWidgets('an unverified email is told to verify it', (tester) async {
    const wait = 'Please verify your email before you write a review.';
    await pump(
        tester, const BusinessReviewsSection(businessId: 7, businessName: 'Brew & Bloom'), [
      reviewsRepositoryProvider.overrideWithValue(_Waiting(wait, verifyEmail: true)),
      authRepositoryProvider.overrideWithValue(_NoEmail()),
    ]);
    expect(find.text(wait), findsOneWidget);
    await tester.tap(find.text('Verify your email'));
    await settle(tester);
    expect(find.byType(BottomSheet), findsOneWidget);
  });

  testWidgets('a wrong email code says so', (tester) async {
    await pump(
        tester,
        Builder(
            builder: (context) => TextButton(
                onPressed: () => showEmailVerificationSheet(context),
                child: const Text('open'))),
        [authRepositoryProvider.overrideWithValue(_NoEmail())]);
    await tester.tap(find.text('open'));
    await settle(tester);
    await tester.enterText(find.byType(EditableText), '111111');
    await settle(tester);
    expect(find.text('That code is incorrect.'), findsOneWidget);
    await tester.enterText(find.byType(EditableText), '2');
    await settle(tester);
    expect(find.text('That code is incorrect.'), findsNothing);
  });

  testWidgets('editing a review doesn\'t ask for the pledge again', (tester) async {
    await pump(
        tester,
        Builder(
            builder: (context) => TextButton(
                onPressed: () => showWriteReviewSheet(context,
                    businessId: 7, businessName: 'Brew & Bloom', existing: review(1)),
                child: const Text('open'))),
        [reviewsRepositoryProvider.overrideWithValue(FakeReviews())]);
    await tester.tap(find.text('open'));
    await settle(tester);
    expect(find.text('Edit your review'), findsOneWidget);
    expect(find.byKey(const Key('review-pledge')), findsNothing);
  });
}

class _NoEmail extends AuthRepository {
  _NoEmail() : super(Dio(), TokenStorage());

  @override
  Future<OtpSentInfo> sendVerificationEmail() async =>
      const OtpSentInfo(expiresInMinutes: 10, resendCooldownSeconds: 0);

  @override
  Future<AppUser> verifyEmail(String code) async {
    final request = RequestOptions();
    throw DioException(
        requestOptions: request,
        response: Response(
            requestOptions: request,
            statusCode: 400,
            data: const {'detail': 'That code is incorrect.'}));
  }
}

class _Waiting extends FakeReviews {
  _Waiting(this.wait, {this.verifyEmail = false});
  final String wait;
  final bool verifyEmail;

  @override
  Future<ReviewPage> list(int businessId,
          {ReviewSort sort = ReviewSort.relevant,
          Set<int> stars = const {},
          bool photosOnly = false,
          int limit = 10,
          int offset = 0}) async =>
      ReviewPage(
          summary: ReviewSummary.empty,
          items: const [],
          total: 0,
          reviewWait: wait,
          verifyEmail: verifyEmail);
}
