// Module 8 R2, stage 2: honest "New", unchecked claims, the new report reasons, the scam
// warnings, and the admin's "Take New away" (FR-19, FR-37, BR-24, BR-26).

import 'package:flutter_test/flutter_test.dart';
import 'package:khojlo/core/maps/map_service.dart';
import 'package:khojlo/core/models/business.dart';
import 'package:khojlo/core/models/chat.dart';
import 'package:khojlo/core/models/moderation.dart';
import 'package:khojlo/core/widgets/widgets.dart';
import 'package:khojlo/features/account/presentation/guidelines_screen.dart';
import 'package:khojlo/features/admin/data/admin_repository.dart';
import 'package:khojlo/features/admin/presentation/admin_business_screen.dart';
import 'package:khojlo/features/admin/presentation/admin_report_screen.dart';
import 'package:khojlo/features/business/business_providers.dart';
import 'package:khojlo/features/business/data/business_repository.dart';
import 'package:khojlo/features/business/presentation/edit_business_screen.dart';
import 'package:khojlo/features/business/presentation/verification_screen.dart';
import 'package:khojlo/features/business/presentation/widgets/business_form_fields.dart';
import 'package:khojlo/features/discovery/discovery_providers.dart';
import 'package:khojlo/features/discovery/presentation/business_detail_screen.dart';
import 'package:khojlo/features/discovery/presentation/report_business_sheet.dart';
import 'package:khojlo/features/reviews/data/reviews_repository.dart';
import 'package:khojlo/features/search/presentation/widgets/search_result_row.dart';
import 'package:material_ui/material_ui.dart';

import 'kai_notes_test.dart' as page;
import 'moderation_test.dart';

BusinessDetail shop([Map<String, dynamic> extra = const {}]) =>
    BusinessDetail.fromJson({...page.detail(), 'is_owner': false, ...extra});

class NewAdmin extends FakeAdmin {
  NewAdmin({this.isNew = true, this.upholdLabel = ''});
  bool isNew;
  final String upholdLabel;
  final calls = <(int, bool, String)>[];

  @override
  Future<AdminBusinessDetail> business(int id) async => AdminBusinessDetail.fromJson({
        ...briefJson(status: 'unverified'),
        'owner': personJson(3, 'Sara Owner', role: 'business_owner'),
        'is_new': isNew,
        'opened_on': '2019-03-05',
        'is_branch': true,
        'new_revoked_at': isNew ? null : '2026-12-01T10:00:00Z',
      });

  @override
  Future<AdminBusinessDetail> setNew(int id, {required bool allowed, String note = ''}) async {
    calls.add((id, allowed, note));
    isNew = allowed;
    return business(id);
  }

  @override
  Future<ReportDetail> report(ReportKind kind, int targetId) async =>
      ReportDetail.fromJson({...reportDetailJson(open: true), 'uphold_label': upholdLabel});
}

void main() {
  group('"New"', () {
    test('a branch shows "New branch", and an old place nothing', () {
      expect(shop({'is_new': true}).newLabel, 'New');
      expect(shop({'is_new_branch': true}).newLabel, 'New branch');
      expect(shop().newLabel, '');
      final b = shop({'opened_on': '2019-03-05', 'is_branch': true});
      expect((b.openedOn, b.isBranch), (DateTime(2019, 3, 5), true));
    });

    testWidgets('in search results', (tester) async {
      await pumpApp(
          tester,
          Scaffold(
              body: SearchResultRow(
                  business: shop({'is_new_branch': true}),
                  selected: false,
                  onTap: () {},
                  onToggleCompare: () {})),
          const []);
      expect(find.text('New branch'), findsOneWidget);
    });

    test('a new listing sends when it opened', () {
      final draft = BusinessDraft()..name = 'Brew';
      expect(draft.toJson()['opened_on'], isNull);
      expect(draft.toJson()['is_branch'], isFalse);
      draft
        ..openedOn = DateTime(2019, 3, 5)
        ..isBranch = true;
      expect(draft.toJson()['opened_on'], '2019-03-05');
      expect(draft.toJson()['is_branch'], isTrue);
    });

    testWidgets('the date can be cleared and the branch switch turned on', (tester) async {
      DateTime? date = DateTime(2019, 3, 5);
      var branch = false;
      await pumpApp(
          tester,
          Scaffold(
            body: StatefulBuilder(
              builder: (_, setState) => OpeningFields(
                openedOn: date,
                isBranch: branch,
                onOpenedOn: (d) => setState(() => date = d),
                onBranch: (v) => setState(() => branch = v),
              ),
            ),
          ),
          const []);
      expect(find.text('5 Mar 2019'), findsOneWidget);
      await tester.tap(find.byTooltip('Clear the date'));
      await tester.pump();
      expect(date, isNull);
      expect(find.text('Pick a date'), findsOneWidget);
      await tester.tap(find.byType(Switch));
      await tester.pump();
      expect(branch, isTrue);
    });

    testWidgets('editing the listing keeps and sends both', (tester) async {
      final repo = page.FakeBusinesses();
      await page.pump(tester, const EditBusinessScreen(businessId: 7), [
        businessRepositoryProvider.overrideWithValue(repo),
        ownerBusinessDetailProvider.overrideWith(
            (ref, id) async => shop({'is_owner': true, 'opened_on': '2019-03-05'})),
      ]);
      final toggle = find.byKey(const Key('is-branch'));
      await tester.scrollUntilVisible(toggle, 300, scrollable: find.byType(Scrollable).first);
      await tester.tap(toggle);
      await tester.pump();
      await tester.tap(find.text('Save changes').last);
      await tester.pump(const Duration(milliseconds: 300));
      expect(repo.updates.single['opened_on'], '2019-03-05');
      expect(repo.updates.single['is_branch'], isTrue);
    });
  });

  group('business page', () {
    Future<void> open(WidgetTester tester, Map<String, dynamic> extra) =>
        page.pump(tester, const BusinessDetailScreen(id: 7), [
          businessDetailProvider.overrideWith((ref, id) async => shop(extra)),
          reviewsRepositoryProvider.overrideWithValue(page.NoReviews()),
          mapServiceProvider.overrideWithValue(const SketchMapService()),
        ]);

    testWidgets('says which claims Khojlo has not checked, and shows "New"', (tester) async {
      await open(tester, {
        'is_new': true,
        'owner_claims': ['Halal certified', 'PTA approved'],
      });
      expect(
          find.text('Owner’s claim, not checked by Khojlo: Halal certified, PTA approved',
              skipOffstage: false),
          findsOneWidget);
      expect(find.widgetWithText(KhojloBadge, 'New'), findsOneWidget);
    });

    testWidgets('has neither for an ordinary place', (tester) async {
      await open(tester, {});
      expect(find.byKey(const Key('owner-claims'), skipOffstage: false), findsNothing);
      expect(find.widgetWithText(KhojloBadge, 'New'), findsNothing);
    });
  });

  group('reports', () {
    Future<void> open(WidgetTester tester, {required bool isNew}) async {
      await pumpApp(
          tester,
          Builder(
              builder: (context) => TextButton(
                  onPressed: () => showReportBusinessSheet(context, 'Brew', isNew: isNew),
                  child: const Text('open'))),
          const []);
      await tester.tap(find.text('open'));
      await settle(tester);
    }

    testWidgets('"Not actually new" is only there for a new place', (tester) async {
      await open(tester, isNew: true);
      expect(find.text('Not actually new'), findsOneWidget);
      await open(tester, isNew: false);
      expect(find.text('Pretending to be another business or Khojlo'), findsWidgets);
    });

    testWidgets('an older place can still be reported for impersonation', (tester) async {
      await open(tester, isNew: false);
      expect(find.text('Not actually new'), findsNothing);
      expect(find.text('Pretending to be another business or Khojlo'), findsOneWidget);
    });

    test('a threat over a review can be reported from a chat', () {
      expect(ConversationReportReason.reviewThreat.api, 'review_threat');
      expect(BusinessReportReason.notNew.api, 'not_new');
      expect(BusinessReportReason.impersonation.api, 'impersonation');
    });
  });

  group('scam warnings', () {
    testWidgets('verification is free', (tester) async {
      await pumpApp(tester, const VerificationScreen(businessId: 7),
          [businessRepositoryProvider.overrideWithValue(FakeBusinesses())]);
      expect(find.textContaining('never charges for verification', skipOffstage: false),
          findsOneWidget);
    });

    testWidgets('the guidelines say how Khojlo contacts people, and what New means',
        (tester) async {
      await pumpApp(tester, const GuidelinesScreen(), const [],
          size: const Size(1440, 5200));
      expect(find.textContaining('never in a chat', skipOffstage: false), findsOneWidget);
      expect(find.textContaining('opened in the last 30 days', skipOffstage: false),
          findsOneWidget);
    });
  });

  group('admin', () {
    testWidgets('takes "New" away and gives it back', (tester) async {
      final admin = NewAdmin();
      await pumpApp(tester, const AdminBusinessScreen(businessId: 7),
          [adminRepositoryProvider.overrideWithValue(admin)]);
      expect(find.text('New'), findsOneWidget);
      expect(find.text('Opened 5 Mar 2019'), findsOneWidget);
      expect(find.text('A branch'), findsOneWidget);
      await tester.tap(find.text('Take “New” away'));
      await settle(tester);
      await tester.tap(find.text('Take it away'));
      await settle(tester);
      expect(admin.calls.single, (7, false, ''));
      expect(find.text('“New” taken away'), findsOneWidget);
      await tester.tap(find.text('Give “New” back'));
      await settle(tester);
      await tester.tap(find.text('Give it back'));
      await settle(tester);
      expect(admin.calls.last, (7, true, ''));
      expect(find.text('New'), findsOneWidget);
    });

    testWidgets('a "Not actually new" report says what upholding it does', (tester) async {
      await pumpApp(tester, const AdminReportScreen(kind: ReportKind.business, targetId: 7), [
        adminRepositoryProvider
            .overrideWithValue(NewAdmin(upholdLabel: 'Take “New” away')),
      ]);
      await tester.tap(find.text('Decide'));
      await settle(tester);
      expect(find.text('Take “New” away'), findsWidgets);
    });

    test('a flag\'s own label wins over the usual one', () {
      AdminFlag flag([String label = '']) => AdminFlag.fromJson({
            'id': 1,
            'target_type': 'business',
            'target_id': 7,
            'target_title': 'Brew',
            'rule': 'listed_before',
            'label': 'relisted',
            'detail': 'Looks like “Brew”',
            'created_at': '2026-12-11T10:00:00Z',
            'uphold_label': label,
          });
      expect(flag('Take “New” away').upholdLabel, 'Take “New” away');
      expect(flag().upholdLabel, isNot('Take “New” away'));
      expect(flag().upholdLabel, isNotEmpty);
    });
  });
}
