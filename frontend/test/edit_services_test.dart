// B15: owners can change their services and prices after registering.
import 'package:dio/dio.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:go_router/go_router.dart';
import 'package:khojlo/core/models/business.dart';
import 'package:khojlo/core/theme/app_theme.dart';
import 'package:khojlo/features/business/business_providers.dart';
import 'package:khojlo/features/business/data/business_repository.dart';
import 'package:khojlo/features/business/presentation/edit_services_screen.dart';
import 'package:material_ui/material_ui.dart';

Map<String, dynamic> _detail(List<Map<String, dynamic>> services) => {
      'id': 7,
      'name': 'Brew & Bloom',
      'category_id': 1,
      'price_level': r'$$',
      'tone': 'gold',
      'is_owner': true,
      'services': services,
      'offers': const [],
      'hours': const [],
      'photos': const [],
    };

class _FakeBusinesses extends BusinessRepository {
  _FakeBusinesses() : super(Dio());
  List<({String name, int? amount})>? saved;

  @override
  Future<BusinessDetail> replaceServices(
      int id, List<({String name, int? amount})> services) async {
    saved = List.of(services);
    return BusinessDetail.fromJson(_detail([
      for (final (i, s) in services.indexed)
        {'id': i + 1, 'name': s.name, 'price': '', 'price_amount': s.amount},
    ]));
  }
}

void main() {
  testWidgets('add, remove and save services', (tester) async {
    tester.view.physicalSize = const Size(1440, 3200);
    tester.view.devicePixelRatio = 3.0;
    addTearDown(tester.view.reset);
    final repo = _FakeBusinesses();
    final router = GoRouter(routes: [
      GoRoute(path: '/', builder: (_, __) => const Scaffold(body: Text('dashboard'))),
      GoRoute(path: '/edit', builder: (_, __) => const EditServicesScreen(businessId: 7)),
    ]);
    await tester.pumpWidget(ProviderScope(
      overrides: [
        businessRepositoryProvider.overrideWithValue(repo),
        ownerBusinessDetailProvider.overrideWith((ref, id) async => BusinessDetail.fromJson(
            _detail([
              {'id': 1, 'name': 'Flat white', 'price': 'Rs 650', 'price_amount': 650},
              {'id': 2, 'name': 'Old cake', 'price': '', 'price_amount': null},
            ]))),
      ],
      child: MaterialApp.router(theme: AppTheme.light(), routerConfig: router),
    ));
    await tester.pumpAndSettle();
    router.push('/edit');
    await tester.pumpAndSettle();

    expect(find.text('Flat white'), findsOneWidget);
    expect(find.text('Old cake'), findsOneWidget);

    await tester.tap(find.byTooltip('Remove Old cake'));
    await tester.pump();
    await tester.enterText(find.byType(TextField).at(0), 'Croissant');
    await tester.enterText(find.byType(TextField).at(1), '450');
    await tester.tap(find.byIcon(Icons.add_rounded));
    await tester.pump();
    expect(find.text('Croissant'), findsOneWidget);

    await tester.tap(find.text('Save services'));
    await tester.pumpAndSettle();
    expect(repo.saved, [(name: 'Flat white', amount: 650), (name: 'Croissant', amount: 450)]);
    expect(find.text('dashboard'), findsOneWidget); // back to where it was opened
  });
}
