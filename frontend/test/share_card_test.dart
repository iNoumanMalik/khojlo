import 'dart:ui' as ui;

import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:khojlo/core/models/business.dart';
import 'package:khojlo/core/theme/app_theme.dart';
import 'package:khojlo/core/ui/messenger.dart';
import 'package:khojlo/features/discovery/presentation/share_card.dart';
import 'package:material_ui/material_ui.dart';
import 'package:share_plus/share_plus.dart';

/// Share cards: sharing a business as a picture.
Map<String, dynamic> offer(String label, String status) => {
      'title': 'A deal',
      'deal_type': 'other',
      'deal_label': label,
      'start_date': '2026-12-01',
      'status': status,
    };

BusinessDetail place({
  String name = 'Brew & Bloom',
  int reviews = 12,
  String tagline = 'Slow coffee, fast Wi-Fi',
  String address = 'F-7 Markaz, Islamabad',
  List<Map<String, dynamic>> offers = const [],
}) =>
    BusinessDetail.fromJson({
      'id': 7,
      'name': name,
      'tagline': tagline,
      'category_id': 1,
      'category_label': 'Café',
      'price_level': r'$$',
      'price_min': 500,
      'price_max': 1200,
      'rating': 4.6,
      'review_count': reviews,
      'tone': 'gold',
      'address': address,
      'phone': '0300 1234567',
      'latitude': 33.72,
      'longitude': 73.05,
      'services': const [],
      'offers': offers,
      'hours': const [],
      'photos': const [],
    });

/// Stands in for the phone's share sheet.
class FakeSharer {
  FakeSharer({this.status = ShareResultStatus.success, this.failures = 0});
  final ShareResultStatus status;
  int failures;
  final calls = <ShareParams>[];

  Future<ShareResult> call(ShareParams params) async {
    calls.add(params);
    if (failures-- > 0) throw Exception('no');
    return ShareResult('', status);
  }
}

void main() {
  var tracked = 0;

  Future<void> open(WidgetTester tester, FakeSharer sharer,
      {BusinessDetail? business, Size size = const Size(390, 844)}) async {
    tracked = 0;
    tester.view.physicalSize = size;
    tester.view.devicePixelRatio = 1;
    addTearDown(tester.view.reset);
    await tester.pumpWidget(ProviderScope(
      overrides: [sharerProvider.overrideWithValue(sharer.call)],
      child: MaterialApp(
        theme: AppTheme.light(),
        scaffoldMessengerKey: rootMessengerKey,
        home: Scaffold(
          body: Builder(
            builder: (context) => TextButton(
              onPressed: () =>
                  showShareCard(context, business ?? place(), onShare: () => tracked++),
              child: const Text('open'),
            ),
          ),
        ),
      ),
    ));
    await tester.tap(find.text('open'));
    await tester.pump();
    await tester.pump(const Duration(seconds: 1));
    await tester.pump(const Duration(seconds: 4)); // past the wait for fonts
    await tester.pump();
  }

  Future<void> share(WidgetTester tester, FakeSharer sharer) async {
    await tester.tap(find.text('Share'));
    // Making the picture is real work, outside the test's clock: wait until the sheet is
    // called (a slow machine needs longer than a fixed pause), then let any retry finish.
    await tester.runAsync(() async {
      final limit = DateTime.now().add(const Duration(seconds: 20));
      while (sharer.calls.isEmpty && DateTime.now().isBefore(limit)) {
        await Future<void>.delayed(const Duration(milliseconds: 100));
      }
      await Future<void>.delayed(const Duration(milliseconds: 600));
    });
    await tester.pump();
    await tester.pump(const Duration(seconds: 1));
  }

  group('the card', () {
    test('shows a deal only while it runs', () {
      expect(shareDeal(place()), isNull);
      expect(shareDeal(place(offers: [offer('OLD', 'expired'), offer('SOON', 'scheduled')])),
          isNull);
      expect(shareDeal(place(offers: [offer('OLD', 'expired'), offer('20% OFF', 'active')])),
          '20% OFF');
    });

    test('is saved under the place’s name', () {
      expect(shareFileName(place()), 'brew-bloom-khojlo.png');
      expect(shareFileName(place(name: 'چائے خانہ')), 'place-khojlo.png');
    });

    test('goes with the words: address, phone and map link', () {
      final text = shareText(place());
      expect(text, contains('Brew & Bloom · Café'));
      expect(text, contains('F-7 Markaz, Islamabad'));
      expect(text, contains('Call: 0300 1234567'));
      expect(text, contains('query=33.72,73.05'));
    });

    testWidgets('has the main facts on it', (tester) async {
      await open(tester, FakeSharer(), business: place(offers: [offer('20% off', 'active')]));
      for (final words in ['khojlo', 'CAFÉ', 'Brew & Bloom', '20% OFF', 'F-7 Markaz, Islamabad']) {
        expect(find.text(words), findsOneWidget, reason: words);
      }
      expect(find.textContaining('★ 4.6'), findsOneWidget);
    });

    testWidgets('leaves out "No reviews"', (tester) async {
      await open(tester, FakeSharer(), business: place(reviews: 0));
      expect(find.textContaining('No reviews'), findsNothing);
    });

    testWidgets('fits long names, big text settings and small phones', (tester) async {
      tester.platformDispatcher.textScaleFactorTestValue = 2;
      addTearDown(tester.platformDispatcher.clearTextScaleFactorTestValue);
      await open(tester, FakeSharer(),
          size: const Size(320, 560),
          business: place(
            name: 'The Very Long Name of a Family Restaurant and Sweet Shop in Rawalpindi',
            tagline: 'Everything your grandmother used to make, and a few things she never told you',
            address: 'Shop 14, Second Floor, Commercial Market, Satellite Town, Rawalpindi',
            offers: [offer('Buy one get one free on everything', 'active')],
          ));
      expect(tester.getSize(find.byType(ShareCard)), ShareCard.size);
      expect(tester.takeException(), isNull);
    });
  });

  testWidgets('sharing sends a 1080 × 1350 picture with the words', (tester) async {
    final sharer = FakeSharer();
    await open(tester, sharer);
    await share(tester, sharer);

    final sent = sharer.calls.single;
    expect(sent.text, shareText(place()));
    expect(sent.fileNameOverrides, ['brew-bloom-khojlo.png']);
    final image = await tester.runAsync(() async {
      final codec = await ui.instantiateImageCodec(await sent.files!.single.readAsBytes());
      return (await codec.getNextFrame()).image;
    });
    expect((image!.width, image.height), (1080, 1350));
    expect(tracked, 1);
    expect(find.text('Share this place'), findsNothing); // done: the preview closes
  });

  testWidgets('if the picture can’t be shared, the words are', (tester) async {
    final sharer = FakeSharer(failures: 1);
    await open(tester, sharer);
    await share(tester, sharer);
    expect(sharer.calls, hasLength(2));
    expect(sharer.calls.last.files, isNull);
    expect(sharer.calls.last.text, shareText(place()));
  });

  testWidgets('a device that can’t share says so', (tester) async {
    final sharer = FakeSharer(failures: 2);
    await open(tester, sharer);
    await share(tester, sharer);
    expect(find.text('Couldn’t open sharing on this device.'), findsOneWidget);
  });

  testWidgets('backing out of the share sheet keeps the preview', (tester) async {
    final sharer = FakeSharer(status: ShareResultStatus.dismissed);
    await open(tester, sharer);
    await share(tester, sharer);
    expect(find.text('Share this place'), findsOneWidget);
    expect(find.text('Share'), findsOneWidget); // ready for another go
  });
}
