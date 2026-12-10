// Module 8 at 100% — trust and safety: the chat tip, page notes, "under review" labels,
// the rating sheet, and the admin's Trust card, rings and held listings.

import 'package:flutter_test/flutter_test.dart';
import 'package:khojlo/core/models/chat.dart';
import 'package:khojlo/core/models/moderation.dart';
import 'package:khojlo/core/models/review.dart';
import 'package:khojlo/core/theme/app_theme.dart';
import 'package:khojlo/features/admin/data/admin_repository.dart';
import 'package:khojlo/features/admin/presentation/admin_business_screen.dart';
import 'package:khojlo/features/admin/presentation/admin_screen.dart';
import 'package:khojlo/features/business/presentation/verification_screen.dart';
import 'package:khojlo/features/business/data/business_repository.dart';
import 'package:khojlo/features/chat/data/chat_repository.dart';
import 'package:khojlo/features/chat/presentation/conversation_screen.dart';
import 'package:khojlo/features/chat/safety_tip.dart';
import 'package:khojlo/features/reviews/presentation/widgets/rating_summary.dart';
import 'package:khojlo/features/reviews/presentation/widgets/review_card.dart';
import 'package:khojlo/core/realtime/realtime_service.dart';
import 'package:material_ui/material_ui.dart';

import 'chat_test.dart' as chat;
import 'moderation_test.dart';

class TrustAdmin extends FakeAdmin {
  final removedRings = <String>[];
  final released = <int>[];

  @override
  Future<List<ReviewRing>> rings() async => removedRings.isNotEmpty
      ? const []
      : ReviewRing.listFromJson({
          'items': [
            {
              'id': 'abc',
              'praise': true,
              'accounts': [
                for (final (i, n) in ['Ali One', 'Bea Two', 'Cas Three'].indexed)
                  personJson(20 + i, n)
              ],
              'businesses': [briefJson(id: 1), briefJson(id: 2), briefJson(id: 3)],
              'reviews': [
                for (var i = 0; i < 9; i++)
                  {
                    'id': i,
                    'author': 'Ali One',
                    'business': 'Brew & Bloom',
                    'rating': 5,
                    'comment': 'Best ever',
                    'created_at': DateTime.now().toUtc().toIso8601String(),
                  }
              ],
            }
          ]
        });

  @override
  Future<void> removeRing(String id, {String note = ''}) async => removedRings.add(id);

  @override
  Future<TrustMetrics> trustMetrics() async => TrustMetrics.fromJson({
        'days': 30,
        'views': 200,
        'removed': 4,
        'prevalence': 0.025,
        'found_first': 0.75,
        'seen_before_removal': 3.0,
        'new_listings': 5,
        'honest_held': 1,
        'held_now': 1,
        'hidden_now': 2,
        'rings_now': 1,
        'rule_test': {
          'cases': 60,
          'caught_before': 0.1,
          'caught': 1.0,
          'false_alarms': 0.0,
          'fresh_cases': 14,
          'fresh_caught_before': 0.14,
          'fresh_caught': 0.36,
          'fresh_false_alarms': 0.0,
        },
      });

  @override
  Future<Paged<AdminFlag>> flags({String status = 'open', int limit = 50, int offset = 0}) async =>
      Paged(items: [
        AdminFlag.fromJson({
          'id': 1,
          'target_type': 'reply',
          'target_id': 4,
          'target_title': 'Brew & Bloom’s reply to a review',
          'rule': 'hate_speech',
          'label': 'hate',
          'detail': 'Hate against a faith or sect',
          'taken_down': true,
          'created_at': DateTime.now().toUtc().toIso8601String(),
        })
      ], total: 1);

  @override
  Future<AdminBusinessDetail> business(int id) async => AdminBusinessDetail.fromJson({
        ...briefJson(status: 'unverified'),
        'is_held': released.isEmpty,
        'held_reason': released.isEmpty ? 'The name looks like a well-known brand.' : '',
        'owner': personJson(3, 'Sara Owner', role: 'business_owner'),
      });

  @override
  Future<AdminBusinessDetail> releaseBusiness(int id, {String note = ''}) async {
    released.add(id);
    return business(id);
  }
}

ChatMessage _message(int id, String body, {bool mine = false, bool fromBusiness = true}) =>
    ChatMessage.fromJson(chat.messageJson(id, body: body, mine: mine, fromBusiness: fromBusiness));

Review _review({bool underReview = false, bool replyUnderReview = false}) => Review.fromJson({
      'id': 1,
      'business_id': 7,
      'rating': 1,
      'comment': 'Text',
      'author': {'id': 3, 'name': 'Ayesha K.'},
      'created_at': '2026-09-20T10:00:00Z',
      'is_mine': true,
      'is_visible': !underReview,
      'under_review': underReview,
      'owner_reply': {
        'text': 'Reply',
        'created_at': '2026-09-22T10:00:00Z',
        'under_review': replyUnderReview,
      },
    });

Future<void> _pump(WidgetTester tester, Widget child) async {
  tester.view.physicalSize = const Size(1440, 2600);
  tester.view.devicePixelRatio = 2.0;
  addTearDown(tester.view.reset);
  await tester.pumpWidget(MaterialApp(theme: AppTheme.light(), home: Scaffold(body: child)));
  await settle(tester);
}

void main() {
  group('chat safety tip', () {
    test('codes, advances and wallets, in English, Roman Urdu and Urdu', () {
      for (final text in [
        'Send me the OTP you got',
        'Please share the 6 digit code',
        'Jo code aya hai woh bhej dein',
        'Please pay 50% advance to confirm',
        'Pehle paise bhej dein phir delivery hogi',
        'JazzCash number 03001234567',
        'Easy paisa kar dein',
        'My account number is 1234',
        'پہلے ایڈوانس بھیج دیں',
        'جیز کیش کر دیں',
      ]) {
        expect(looksRisky(text), isTrue, reason: text);
      }
    });

    test('ordinary messages are left alone', () {
      for (final text in [
        'Yes, we’re open until 11pm.',
        'Advance booking is better on weekends',
        'You can pay in cash at the shop',
        'Use promo code SAVE10 for a discount',
        'ہم گیارہ بجے تک کھلے ہیں',
      ]) {
        expect(looksRisky(text), isFalse, reason: text);
      }
    });

    test('only for customers, and only on what the business wrote', () {
      final messages = [_message(1, 'Send advance on JazzCash'), _message(2, 'Thanks')];
      expect(safetyTipFor(messages, iAmTheBusiness: false)!.id, 1);
      expect(safetyTipFor(messages, iAmTheBusiness: true), isNull);
      expect(
          safetyTipFor([_message(3, 'Can I pay by JazzCash?', mine: true, fromBusiness: false)],
              iAmTheBusiness: false),
          isNull);
    });

    Future<void> conversation(WidgetTester tester, String side) async {
      final repo = chat.FakeChat(detail: chat.detail(side: side), messages: [
        _message(1, 'Hello', mine: true, fromBusiness: false),
        _message(2, 'Send advance on JazzCash'),
        _message(3, 'Are you there?'),
      ]);
      await pumpApp(tester, const ConversationScreen(conversationId: 1), [
        chatRepositoryProvider.overrideWithValue(repo),
        realtimeProvider.overrideWithValue(chat.FakeRealtime()),
      ]);
    }

    testWidgets('shows under the message, with Report', (tester) async {
      await conversation(tester, 'customer');
      expect(find.byKey(const Key('safety-tip')), findsOneWidget);
      expect(find.text(chatSafetyTip), findsOneWidget);
      await tester.tap(find.text('Report'));
      await settle(tester);
      expect(find.text('A scam or fraud'), findsOneWidget); // the report sheet
    });

    testWidgets('the business never sees it', (tester) async {
      await conversation(tester, 'business');
      expect(find.byKey(const Key('safety-tip')), findsNothing);
    });
  });

  group('reviews', () {
    testWidgets('a review and a reply under review say so', (tester) async {
      const note = 'Hidden while Khojlo’s team checks it. Only you can see it.';
      await _pump(tester, ReviewCard(review: _review(underReview: true)));
      expect(find.text(note), findsOneWidget);
      expect(find.textContaining('Hidden by Khojlo’s moderators'), findsNothing);
      await _pump(tester, ReviewCard(review: _review(replyUnderReview: true)));
      expect(find.text(note), findsOneWidget);
    });

    testWidgets('"How it works" explains the rating and shows the plain average', (tester) async {
      await _pump(
          tester,
          ReviewSummaryCard(
              summary: ReviewSummary.fromJson({
            'average': 4.02,
            'plain_average': 4.6,
            'count': 5,
            'distribution': {'5': 3, '4': 2},
          })));
      await tester.tap(find.byKey(const Key('rating-info')));
      await settle(tester);
      expect(find.text('How this rating works'), findsOneWidget);
      expect(find.text('Plain average of all 5 reviews: 4.6'), findsOneWidget);
    });
  });

  testWidgets('a held listing tells its owner why', (tester) async {
    final repo = FakeBusinesses()
      ..info = VerificationInfo.fromJson({
        'business_id': 7,
        'status': 'unverified',
        'is_verified': false,
        'checks': [],
        'is_held': true,
        'held_reason': 'The name looks like a well-known brand.',
      });
    await pumpApp(tester, const VerificationScreen(businessId: 7),
        [businessRepositoryProvider.overrideWithValue(repo)]);
    expect(find.text('We’re checking your listing'), findsOneWidget);
    expect(find.textContaining('looks like a well-known brand'), findsOneWidget);
  });

  group('admin', () {
    testWidgets('the Trust card shows the numbers and the honest test result', (tester) async {
      await pumpApp(tester, const AdminScreen(),
          [adminRepositoryProvider.overrideWithValue(TrustAdmin())]);
      expect(find.text('2.50%'), findsOneWidget);
      expect(find.text('75%'), findsOneWidget);
      expect(find.textContaining('14% → 36% caught on 14 wordings'), findsOneWidget);
    });

    testWidgets('a ring is removed in one go', (tester) async {
      final admin = TrustAdmin();
      await pumpApp(tester, const AdminScreen(initial: AdminSection.flags),
          [adminRepositoryProvider.overrideWithValue(admin)]);
      expect(find.text('3 accounts gave the same 3 businesses 4–5★ within two weeks'),
          findsOneWidget);
      expect(find.text('Hidden until you decide'), findsOneWidget); // the hate reply
      await tester.tap(find.text('Remove all 9 reviews'));
      await settle(tester);
      await tester.tap(find.text('Remove all'));
      await settle(tester);
      expect(admin.removedRings, ['abc']);
      expect(find.textContaining('gave the same 3 businesses'), findsNothing);
    });

    testWidgets('a held listing can be let through', (tester) async {
      final admin = TrustAdmin();
      await pumpApp(tester, const AdminBusinessScreen(businessId: 7),
          [adminRepositoryProvider.overrideWithValue(admin)]);
      expect(find.text('On hold'), findsOneWidget);
      expect(find.text('Verify'), findsNothing); // not while it's held
      await tester.tap(find.text('Let it through'));
      await settle(tester);
      await tester.tap(find.text('Let it through').last);
      await settle(tester);
      expect(admin.released, [7]);
      expect(find.text('On hold'), findsNothing);
    });
  });
}
