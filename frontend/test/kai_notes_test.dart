import 'package:dio/dio.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:khojlo/core/maps/map_service.dart';
import 'package:khojlo/core/models/business.dart';
import 'package:khojlo/core/models/review.dart';
import 'package:khojlo/core/theme/app_theme.dart';
import 'package:khojlo/features/business/business_providers.dart';
import 'package:khojlo/features/business/data/business_repository.dart';
import 'package:khojlo/features/business/presentation/edit_business_screen.dart';
import 'package:khojlo/features/discovery/discovery_providers.dart';
import 'package:khojlo/features/discovery/presentation/business_detail_screen.dart';
import 'package:khojlo/features/reviews/data/reviews_repository.dart';
import 'package:material_ui/material_ui.dart';

/// Module 7, tier 3: the owner's "Notes for Kai".
const notes = 'We deliver in F-7, F-8 and G-9. Party packages from Rs 4,000.';

Map<String, dynamic> detail({String? kaiNotes}) => {
      'id': 7,
      'name': 'Brew & Bloom',
      'category_id': 1,
      'price_level': r'$$',
      'tone': 'gold',
      'is_owner': true,
      if (kaiNotes != null) 'kai_notes': kaiNotes,
      'services': const [],
      'offers': const [],
      'hours': const [],
      'photos': const [],
    };

class FakeBusinesses extends BusinessRepository {
  FakeBusinesses() : super(Dio());
  final updates = <Map<String, dynamic>>[];

  @override
  Future<List<Category>> categories() async =>
      [const Category(id: 1, slug: 'cafes', name: 'Cafés', tone: 'gold')];

  @override
  Future<BusinessDetail> update(int id, Map<String, dynamic> changes) async {
    updates.add(changes);
    return BusinessDetail.fromJson(detail(kaiNotes: changes['kai_notes'] as String?));
  }
}

class NoReviews extends ReviewsRepository {
  NoReviews() : super(Dio());
  @override
  Future<ReviewPage> list(int businessId,
          {ReviewSort sort = ReviewSort.relevant,
          Set<int> stars = const {},
          bool photosOnly = false,
          int limit = 10,
          int offset = 0}) async =>
      const ReviewPage(summary: ReviewSummary.empty, items: [], total: 0);
}

Future<void> pump(WidgetTester tester, Widget screen, List<Override> overrides) async {
  tester.view.physicalSize = const Size(1440, 4200);
  tester.view.devicePixelRatio = 3.0;
  addTearDown(tester.view.reset);
  final c = ProviderContainer(overrides: overrides);
  addTearDown(c.dispose);
  await tester.pumpWidget(UncontrolledProviderScope(
    container: c,
    child: MaterialApp(theme: AppTheme.light(), home: screen),
  ));
  for (var i = 0; i < 5; i++) {
    await tester.pump(const Duration(milliseconds: 300));
  }
}

void main() {
  test('the notes are parsed, and are empty when the server sends none', () {
    expect(BusinessDetail.fromJson(detail(kaiNotes: notes)).kaiNotes, notes);
    expect(BusinessDetail.fromJson(detail()).kaiNotes, '');
  });

  group('business page', () {
    Future<void> open(WidgetTester tester, String? kaiNotes) =>
        pump(tester, const BusinessDetailScreen(id: 7), [
          businessDetailProvider
              .overrideWith((ref, id) async => BusinessDetail.fromJson(detail(kaiNotes: kaiNotes))),
          reviewsRepositoryProvider.overrideWithValue(NoReviews()),
          mapServiceProvider.overrideWithValue(const SketchMapService()),
        ]);

    testWidgets('shows the owner notes in their own section', (tester) async {
      await open(tester, notes);
      expect(find.text('FROM THE OWNER', skipOffstage: false), findsOneWidget);
      expect(find.byKey(const Key('owner-notes'), skipOffstage: false), findsOneWidget);
      expect(find.text(notes, skipOffstage: false), findsOneWidget);
    });

    testWidgets('has no section when there are no notes', (tester) async {
      await open(tester, '');
      expect(find.byKey(const Key('owner-notes'), skipOffstage: false), findsNothing);
    });
  });

  group('edit screen', () {
    late FakeBusinesses repo;

    Future<void> open(WidgetTester tester, {String? kaiNotes}) async {
      repo = FakeBusinesses();
      await pump(tester, const EditBusinessScreen(businessId: 7), [
        businessRepositoryProvider.overrideWithValue(repo),
        ownerBusinessDetailProvider
            .overrideWith((ref, id) async => BusinessDetail.fromJson(detail(kaiNotes: kaiNotes))),
      ]);
    }

    Finder notesBox() => find.descendant(
        of: find.byKey(const Key('kai-notes-field')), matching: find.byType(TextFormField));

    testWidgets('the saved notes are filled in, with a public warning and a counter',
        (tester) async {
      await open(tester, kaiNotes: notes);
      expect(tester.widget<TextFormField>(notesBox()).controller!.text, notes);
      final help = tester.widget<Text>(find.byKey(const Key('kai-notes-help')));
      expect(help.data, contains('Public'));
      expect(help.data, contains('${notes.length}/$kaiNotesMax'));
    });

    testWidgets('saving sends the notes',
        (tester) async {
      await open(tester);
      await tester.enterText(notesBox(), notes);
      await tester.pump();
      await tester.tap(find.text('Save changes'));
      for (var i = 0; i < 5; i++) {
        await tester.pump(const Duration(milliseconds: 300));
      }
      expect(repo.updates, isNotEmpty);
      expect(repo.updates.last['kai_notes'], notes);
    });

    testWidgets('the notes box stops at the limit', (tester) async {
      await open(tester);
      await tester.enterText(notesBox(), 'a' * (kaiNotesMax + 50));
      await tester.pump();
      final text = tester.widget<TextFormField>(notesBox()).controller!.text;
      expect(text.length, kaiNotesMax);
    });
  });
}
