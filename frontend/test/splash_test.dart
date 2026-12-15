import 'dart:async';

import 'package:material_ui/material_ui.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:khojlo/core/ui/splash_overlay.dart';

/// Stands in for the app under the splash; counts how often its state is created.
class _App extends StatefulWidget {
  const _App();

  static int created = 0;

  @override
  State<_App> createState() => _AppState();
}

class _AppState extends State<_App> {
  @override
  void initState() {
    super.initState();
    _App.created++;
  }

  @override
  Widget build(BuildContext context) => const Text('Home', textDirection: TextDirection.ltr);
}

Future<void> _pumpSplash(WidgetTester tester, ValueNotifier<bool> ready,
    {Future<void>? shown, ValueNotifier<bool>? appBuilt}) {
  final built = appBuilt ?? ValueNotifier(true);
  return tester.pumpWidget(MediaQuery(
    data: const MediaQueryData(size: Size(390, 844)),
    child: ListenableBuilder(
      listenable: Listenable.merge([ready, built]),
      builder: (_, __) => SplashOverlay(
          ready: ready.value,
          shown: shown ?? Future.value(),
          appBuilt: built.value,
          child: const _App()),
    ),
  ));
}

/// Plays [ms] of the animation frame by frame: the splash's clock moves at most ~40ms a
/// frame (so a stall can't skip it), which one big pump would not get through.
Future<void> _play(WidgetTester tester, int ms) async {
  for (var t = 0; t < ms; t += 16) {
    await tester.pump(const Duration(milliseconds: 16));
  }
}

double _taglineOpacity(WidgetTester tester) => tester
    .widget<Opacity>(find.ancestor(of: find.text(splashTagline), matching: find.byType(Opacity)).first)
    .opacity;

void main() {
  setUp(() => _App.created = 0);

  testWidgets('plays the intro, then reveals the app without rebuilding it', (tester) async {
    final ready = ValueNotifier(true);
    await _pumpSplash(tester, ready);
    expect(find.text(splashTagline), findsOneWidget);
    expect(find.text('Home'), findsOneWidget); // already in place underneath

    await tester.pump(); // on screen
    await _play(tester, 2300); // intro
    expect(find.text(splashTagline), findsOneWidget);
    await tester.pump(); // exit starts
    await _play(tester, 1000); // exit
    await tester.pump();

    expect(find.text(splashTagline), findsNothing);
    expect(find.text('Home'), findsOneWidget);
    expect(_App.created, 1);
  });

  testWidgets('holds on the lit window until the session is known', (tester) async {
    final ready = ValueNotifier(false);
    await _pumpSplash(tester, ready);
    await _play(tester, 6000); // the intro is over, the window glow pulses
    expect(find.text(splashTagline), findsOneWidget);
    expect(_taglineOpacity(tester), 1);

    ready.value = true;
    await tester.pump();
    await tester.pump(const Duration(milliseconds: 500)); // route settles
    await _play(tester, 1000); // exit
    await tester.pump();
    expect(find.text(splashTagline), findsNothing);
    expect(_App.created, 1);
  });

  testWidgets('starts the intro only once the splash is on screen', (tester) async {
    // On a slow Android start the native launch screen covers the first frames.
    final shown = Completer<void>();
    await _pumpSplash(tester, ValueNotifier(true), shown: shown.future);
    await tester.pump(const Duration(seconds: 3));
    expect(_taglineOpacity(tester), 0); // still waiting: nothing has played unseen

    shown.complete();
    await tester.pump(); // the intro starts…
    await tester.pump(); // …and its clock with this frame
    await _play(tester, 1000);
    expect(_taglineOpacity(tester), 0); // the tagline comes in at 1.4s…
    await _play(tester, 950);
    expect(_taglineOpacity(tester), 1); // …and is in by 1.85s
  });

  testWidgets('a stalled frame pauses the animation instead of skipping it', (tester) async {
    // A cold start on a slow device: the UI thread is blocked for seconds, then the next
    // frame arrives. The intro must still be at its start, not already over.
    await _pumpSplash(tester, ValueNotifier(true));
    await tester.pump();
    await tester.pump();
    await tester.pump(const Duration(seconds: 5)); // the stall
    expect(_taglineOpacity(tester), 0);
    await _play(tester, 2000);
    expect(_taglineOpacity(tester), 1); // and it then plays through
  });

  testWidgets('the intro starts when the app has had its first build', (tester) async {
    final built = ValueNotifier(false);
    await _pumpSplash(tester, ValueNotifier(true), appBuilt: built);
    await _play(tester, 300); // the app is still building: the tile just stands there
    expect(_taglineOpacity(tester), 0);

    built.value = true;
    await tester.pump();
    await _play(tester, 2100);
    // Started at the build, not when the cap (0.9s) ran out, or it would be only at 1.4s.
    expect(_taglineOpacity(tester), 1);
  });

  testWidgets('the wait for the app\'s first build is capped', (tester) async {
    // Firebase can take seconds on a slow device; the animation doesn't wait for it.
    await _pumpSplash(tester, ValueNotifier(true), appBuilt: ValueNotifier(false));
    await _play(tester, 3600); // 0.9s wait + 1.85s + margin
    expect(_taglineOpacity(tester), 1);
  });

  testWidgets('plays anyway if the splash is never reported on screen', (tester) async {
    await _pumpSplash(tester, ValueNotifier(true), shown: Completer<void>().future);
    await tester.pump(const Duration(seconds: 8)); // the safety timeout
    await tester.pump();
    await _play(tester, 2300); // intro
    await tester.pump();
    await _play(tester, 1000); // exit
    await tester.pump();
    expect(find.text(splashTagline), findsNothing);
  });

  testWidgets('with reduced motion it skips the animation and just fades', (tester) async {
    await tester.pumpWidget(MediaQuery(
      data: const MediaQueryData(size: Size(390, 844), disableAnimations: true),
      child: SplashOverlay(ready: true, child: const _App()),
    ));
    await tester.pump(const Duration(milliseconds: 500)); // route settles
    await _play(tester, 400); // the short fade
    await tester.pump();
    expect(find.text(splashTagline), findsNothing);
  });
}
