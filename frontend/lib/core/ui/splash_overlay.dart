import 'dart:async';
import 'dart:math' as math;
import 'dart:ui' as ui;

import 'package:flutter/foundation.dart';
import 'package:flutter/scheduler.dart';
import 'package:material_ui/material_ui.dart';
import 'package:flutter/services.dart';

import '../theme/app_colors.dart';
import '../theme/app_typography.dart';

/// Length of the intro, in ms (shop → awning unrolls → window lights up → wordmark →
/// tagline → a short hold).
const _introMs = 2100.0;

/// Width of the shop tile, in logical pixels, on every screen. The native launch screen
/// shows the same tile in the same place (android/.../drawable-v23/launch_background.xml,
/// drawable/splash_icon.xml, ios/.../LaunchImage*.png), so a slow start waits on the
/// tile instead of a blank screen, and the animation picks up from it without a jump.
/// Change it here and in those files together.
const _tileWidth = 132.0;

/// The most a single frame may move the animation clock, in ms. A frame that arrives
/// later than this (the app building underneath, a slow start) pauses the animation
/// rather than skipping the part of it that should have been seen.
const _maxFrameStepMs = 40.0;

const splashTagline = 'FIND WHAT’S NEAR YOU';

// Brand colours that the app palette doesn't carry (see docs/brand/README.md).
const _goldDeep = Color(0xFFC98A22);
const _windowLight = Color(0xFFF6D48A);

/// Completes once the app's first frame is actually on screen.
///
/// On Android the native launch screen stays up until the first frame has been drawn
/// and the window shown — on a slow start, seconds after Flutter built it — and
/// MainActivity reports that moment. Elsewhere it is the first rasterized frame.
Future<void> firstFrameShown() async {
  if (!kIsWeb && defaultTargetPlatform == TargetPlatform.android) {
    try {
      await const MethodChannel('khojlo/launch').invokeMethod<void>('firstFrameShown');
      return;
    } catch (_) {
      // not our MainActivity: fall back to the rasterized frame
    }
  }
  await WidgetsBinding.instance.waitUntilFirstFrameRasterized;
}

/// The launch animation, played once per cold start above the whole app.
///
/// The Khojlo shop is already standing on the cream page (the native launch screen shows
/// the same tile, dead centre), its striped awning unrolls from the top, and then the
/// window lights up: the gold "places" scattered around drift into it, the k appears,
/// and the wordmark rises underneath. Then the app opens through the window. Underneath,
/// the router restores the session and moves to onboarding or home meanwhile; the reveal
/// waits for both ([ready] and the intro), the window glow pulsing if the session is slow.
class SplashOverlay extends StatefulWidget {
  const SplashOverlay({
    super.key,
    required this.ready,
    this.shown,
    this.appBuilt = true,
    required this.child,
  });

  /// The session restore has finished, so the router is on the first real screen.
  final bool ready;

  /// Completes when the splash is on screen, which starts the intro. Defaults to
  /// [firstFrameShown].
  final Future<void>? shown;

  /// The app under the splash has had its first build. That frame is the heaviest of the
  /// launch, so the intro waits for it (for a second at most) instead of letting it land
  /// in the middle of the awning unrolling.
  final bool appBuilt;
  final Widget child;

  @override
  State<SplashOverlay> createState() => _SplashOverlayState();
}

class _SplashOverlayState extends State<SplashOverlay> with TickerProviderStateMixin {
  // The route change under the overlay animates; let it finish before revealing it.
  static const _routeSettle = Duration(milliseconds: 450);
  // How long the intro waits for the app's first build before starting anyway.
  static const _appBuiltWait = Duration(milliseconds: 900);

  // The intro and exit are driven by _play (a clock that can't skip), not by the
  // controllers' own tickers; the controllers just hold their value.
  late final _intro =
      AnimationController(vsync: this, duration: Duration(milliseconds: _introMs.round()));
  late final _idle =
      AnimationController(vsync: this, duration: const Duration(milliseconds: 1600));
  late final _exit =
      AnimationController(vsync: this, duration: const Duration(milliseconds: 850));
  final _tickers = <Ticker>[];
  final _appBuilt = Completer<void>();
  final _stageKey = GlobalKey();
  final _markKey = GlobalKey();
  _MarkGeometry _mark = _MarkGeometry(_tileWidth / 2.1);
  Timer? _notShownTimeout;
  Timer? _appBuiltTimeout;
  Offset? _exitHole;
  bool _started = false;
  bool _reduceMotion = false;
  bool _routeSettled = false;
  bool _exiting = false;
  bool _gone = false;

  @override
  void initState() {
    super.initState();
    if (widget.appBuilt) _appBuilt.complete();
    if (widget.ready) _settleRoute();
  }

  @override
  void didChangeDependencies() {
    super.didChangeDependencies();
    _reduceMotion = MediaQuery.disableAnimationsOf(context);
    if (!_started) {
      _started = true;
      _start();
    }
  }

  @override
  void didUpdateWidget(SplashOverlay old) {
    super.didUpdateWidget(old);
    if (widget.appBuilt && !_appBuilt.isCompleted) _appBuilt.complete();
    if (widget.ready && !old.ready) _settleRoute();
  }

  @override
  void dispose() {
    _notShownTimeout?.cancel();
    _appBuiltTimeout?.cancel();
    for (final ticker in _tickers) {
      ticker.dispose();
    }
    _intro.dispose();
    _idle.dispose();
    _exit.dispose();
    super.dispose();
  }

  // Fonts were requested in main() (warmUpSplashFonts) and aren't needed until the
  // letters rise, 900ms in.
  Future<void> _start() async {
    if (_reduceMotion) {
      _intro.value = 1;
      _exit.duration = const Duration(milliseconds: 250);
      _maybeExit();
      return;
    }
    // Start the clock once the splash is really on screen, not at this first build:
    // on a slow start the awning would otherwise unroll behind the native launch screen.
    // The timeout only guards against never hearing that it is.
    final shown = Completer<void>();
    void onShown([Object? _]) {
      if (!shown.isCompleted) shown.complete();
    }

    _notShownTimeout = Timer(const Duration(seconds: 8), onShown);
    (widget.shown ?? firstFrameShown()).then(onShown, onError: onShown);
    await shown.future;
    _notShownTimeout?.cancel();
    if (!mounted) return;
    // The app under the splash gets its first build before the animation starts, not
    // during it; the tile just stands there for that moment.
    _appBuiltTimeout = Timer(_appBuiltWait, () {
      if (!_appBuilt.isCompleted) _appBuilt.complete();
    });
    await _appBuilt.future;
    _appBuiltTimeout?.cancel();
    if (!mounted) return;
    await _play(_intro);
    _maybeExit();
  }

  /// Plays [c] from where it is to 1 over its duration, like [AnimationController.forward],
  /// except that a frame arriving late moves it on by at most [_maxFrameStepMs]. The
  /// emulator, a cold start or the app's first build can stall the UI thread for seconds;
  /// with the controller's own wall-clock ticker the first frame after that is already
  /// past the end of the intro, and the animation is never seen.
  Future<void> _play(AnimationController c) {
    final done = Completer<void>();
    final total = c.duration!.inMicroseconds / 1000;
    var ms = c.value * total;
    var last = Duration.zero;
    late final Ticker ticker;
    ticker = createTicker((elapsed) {
      ms += math.min((elapsed - last).inMicroseconds / 1000, _maxFrameStepMs);
      last = elapsed;
      if (ms < total) {
        c.value = ms / total;
        return;
      }
      c.value = 1;
      ticker.stop();
      done.complete();
    });
    _tickers.add(ticker);
    ticker.start();
    return done.future;
  }

  Future<void> _settleRoute() async {
    await Future<void>.delayed(_routeSettle);
    if (!mounted) return;
    _routeSettled = true;
    _maybeExit();
  }

  void _maybeExit() {
    if (!mounted || !_intro.isCompleted || _exiting) return;
    if (!_routeSettled) {
      if (!_reduceMotion && !_idle.isAnimating) _idle.repeat();
      return;
    }
    _exiting = true;
    _idle.stop();
    _exitHole = _markPoint(_mark.hole);
    _play(_exit).whenComplete(() {
      if (mounted) setState(() => _gone = true);
    });
  }

  /// A point of the mark (in the mark's own box), in the splash's own coordinates.
  Offset? _markPoint(Offset local) {
    final mark = _markKey.currentContext?.findRenderObject() as RenderBox?;
    final stage = _stageKey.currentContext?.findRenderObject() as RenderBox?;
    if (mark == null || stage == null || !mark.hasSize) return null;
    return mark.localToGlobal(local, ancestor: stage);
  }

  @override
  Widget build(BuildContext context) {
    // The app stays first and in place, so removing the splash never rebuilds it.
    return Stack(
      fit: StackFit.expand,
      alignment: Alignment.topLeft,
      children: [
        widget.child,
        if (!_gone) _splash(context),
      ],
    );
  }

  Widget _splash(BuildContext context) {
    final size = MediaQuery.sizeOf(context);
    _mark = _MarkGeometry(math.min(_tileWidth, size.shortestSide * 0.4) / 2.1);
    final word = _wordStyle(_mark.fontSize);

    final stage = ColoredBox(
      key: _stageKey,
      color: AppColors.cream,
      child: Stack(
        fit: StackFit.expand,
        children: [
          CustomPaint(painter: _PlacesPainter(_intro, () => _markPoint(_mark.glow))),
          // The tile sits dead centre, where the native launch screen has it; the wordmark
          // and tagline hang below.
          Center(
            child: CustomPaint(
              key: _markKey,
              size: Size(_mark.w, _mark.h),
              painter: _MarkPainter(_mark, _intro, _idle),
            ),
          ),
          Positioned(
            left: 0,
            right: 0,
            top: (size.height + _mark.h) / 2 + _mark.fontSize * 0.5,
            child: Column(
              mainAxisSize: MainAxisSize.min,
              children: [
                Row(
                  mainAxisSize: MainAxisSize.min,
                  crossAxisAlignment: CrossAxisAlignment.baseline,
                  textBaseline: TextBaseline.alphabetic,
                  children: [
                    for (var i = 0; i < 6; i++)
                      _RisingLetter('khojlo'[i], word, _intro, startMs: 900.0 + 70 * i),
                  ],
                ),
                SizedBox(height: _mark.fontSize * 0.62),
                _Tagline(_intro),
              ],
            ),
          ),
        ],
      ),
    );

    return AnnotatedRegion<SystemUiOverlayStyle>(
      value: SystemUiOverlayStyle.dark,
      child: Directionality(
        textDirection: TextDirection.ltr,
        child: Material(
          type: MaterialType.transparency,
          child: AnimatedBuilder(
            animation: _exit,
            child: stage,
            builder: (context, stage) {
              final t = _exit.value;
              if (t == 0) return stage!;
              final hole = _exitHole;
              if (_reduceMotion || hole == null) {
                return IgnorePointer(child: Opacity(opacity: 1 - t, child: stage));
              }
              // Fly through the window: zoom into the glow, where a hole opens onto the
              // app and widens until it covers the screen. Exponential, so the flight
              // feels steady; the k's arms sweep past on the way.
              final far = [
                Offset.zero,
                Offset(size.width, 0),
                Offset(0, size.height),
                Offset(size.width, size.height),
              ].map((c) => (c - hole).distance).reduce(math.max);
              final zoom = math.pow(far / _mark.holeR, Curves.easeInOutCubic.transform(t)).toDouble();
              // The hole starts as a pinhole, so nothing pops when the exit begins.
              final open = Curves.easeOut.transform((t / 0.08).clamp(0.0, 1.0));
              return IgnorePointer(
                child: ClipPath(
                  // a touch wider than the painted hole
                  clipper: _HoleClipper(hole, _mark.holeR * zoom * 1.04 * open),
                  child: Transform(
                    transform: Matrix4.diagonal3Values(zoom, zoom, 1)
                      ..setTranslationRaw(hole.dx * (1 - zoom), hole.dy * (1 - zoom), 0),
                    child: stage,
                  ),
                ),
              );
            },
          ),
        ),
      ),
    );
  }
}

/// Starts downloading the splash's fonts (call before runApp), so they're in by the
/// time the letters rise.
void warmUpSplashFonts() {
  _wordStyle(56);
  _taglineStyle;
}

TextStyle _wordStyle(double size) => AppType.serif(
    size: size, weight: FontWeight.w600, height: 1.0, letterSpacing: -size * 0.01);

final _taglineStyle =
    AppType.mono(size: 11, weight: FontWeight.w500, letterSpacing: 3.2, color: AppColors.inkA(0.55));

/// Progress of `t` through the window [from, to] (all in ms), clamped to 0–1.
double _span(double t, double from, double to) => ((t - from) / (to - from)).clamp(0.0, 1.0);

/// The Khojlo mark (docs/brand/mark/khojlo-mark.svg), sized against the wordmark.
///
/// The drawing code below uses the SVG's own units — a 130 × 140 tile whose top-left
/// corner is at (35, 25) — and [at] and [rect] turn them into pixels.
class _MarkGeometry {
  _MarkGeometry(this.fontSize) : w = fontSize * 2.1;

  final double fontSize;

  /// The tile's width and height in pixels.
  final double w;
  double get h => 140 * s;

  /// Pixels per SVG unit.
  double get s => w / 130;

  Offset at(double x, double y) => Offset((x - 35) * s, (y - 25) * s);

  Rect rect(double x, double y, double width, double height) =>
      Rect.fromLTWH((x - 35) * s, (y - 25) * s, width * s, height * s);

  /// The glow at the middle of the window, where the "places" gather.
  Offset get glow => at(100, 110);

  /// Where the app opens: in the open space between the k's arms. A disc this size
  /// there touches neither arm, the stem nor the window's edge.
  Offset get hole => at(112, 111);
  double get holeR => 9 * s;
}

class _MarkPainter extends CustomPainter {
  _MarkPainter(this.g, this.intro, this.idle) : super(repaint: Listenable.merge([intro, idle]));

  final _MarkGeometry g;
  final Animation<double> intro, idle;

  @override
  void paint(Canvas canvas, Size size) {
    final t = intro.value * _introMs;
    // -1..1 once per breath while the session is still loading, else 0.
    final pulse = math.sin(2 * math.pi * idle.value);
    final tile = RRect.fromRectAndRadius(Offset.zero & size, Radius.circular(30 * g.s));

    // The bare ink tile is there from the first frame, as on the native launch screen;
    // only its soft shadow fades in.
    canvas.drawRRect(
      tile.shift(Offset(0, 5 * g.s)),
      Paint()
        ..color = AppColors.inkA(0.16 * Curves.easeOut.transform(_span(t, 100, 450)))
        ..maskFilter = MaskFilter.blur(BlurStyle.normal, 6 * g.s),
    );

    canvas.save();
    canvas.clipRRect(tile);
    canvas.drawRect(tile.outerRect, Paint()..color = AppColors.ink);
    _awning(canvas, t);
    _window(canvas, t, pulse);
    _k(canvas, t);
    canvas.restore();
  }

  /// Eight 16.25-unit strips, gold and cream, that unroll one after another from left
  /// to right; each overshoots a little before settling, scalloped edge and all.
  void _awning(Canvas canvas, double t) {
    final gold = Paint()..color = AppColors.gold;
    final cream = Paint()..color = AppColors.cream;
    final unroll = [
      for (var i = 0; i < 8; i++)
        Curves.easeOutBack.transform(_span(t, 300 + 45.0 * i, 720 + 45.0 * i)),
    ];
    // Gold first, a hair wider than its strip so no seam shows between neighbours.
    for (var i = 0; i < 8; i++) {
      final p = unroll[i];
      if (p <= 0) continue;
      final x = 35 + 16.25 * i;
      final bottom = 25 + 26 * p;
      final left = g.at(x, bottom);
      final dip = g.at(x + 8.125, bottom + 12 * p);
      final right = g.at(x + 16.25, bottom);
      canvas.drawPath(
        Path()
          ..moveTo(left.dx, left.dy)
          ..quadraticBezierTo(dip.dx, dip.dy, right.dx, right.dy)
          ..close(),
        gold,
      );
      if (i.isEven) canvas.drawRect(g.rect(x - 0.25, 24, 16.75, bottom - 24), gold);
    }
    for (var i = 1; i < 8; i += 2) {
      final p = unroll[i];
      if (p <= 0) continue;
      canvas.drawRect(g.rect(35 + 16.25 * i, 24, 16.25, 25 + 26 * p - 24), cream);
    }
  }

  /// The window switches on: a glow blooms out from its middle, with a soft halo on the
  /// wall around it.
  void _window(Canvas canvas, double t, double pulse) {
    final on = Curves.easeOut.transform(_span(t, 800, 1150));
    if (on == 0) return;
    final lit = Curves.easeOutCubic.transform(_span(t, 800, 1400));
    final window = RRect.fromRectAndRadius(g.rect(66, 72, 68, 76), Radius.circular(8 * g.s));

    canvas.drawRRect(
      window.inflate(3 * g.s),
      Paint()
        ..color = AppColors.gold.withValues(alpha: (lit * (0.32 + 0.1 * pulse)).clamp(0.0, 1.0))
        ..maskFilter = MaskFilter.blur(BlurStyle.normal, 6 * g.s),
    );

    // The same radial gradient as the logo: it fills the window's box, so it is a touch
    // taller than wide.
    final centre = window.center;
    final stretch = 76 / 68;
    canvas.drawRRect(
      window,
      Paint()
        ..shader = ui.Gradient.radial(
          centre,
          34 * g.s * (0.35 + 0.65 * lit) * (1 + 0.04 * pulse),
          [
            for (final c in [_windowLight, AppColors.gold, _goldDeep]) c.withValues(alpha: on),
          ],
          const [0, 0.7, 1],
          TileMode.clamp,
          (Matrix4.diagonal3Values(1, stretch, 1)
                ..setTranslationRaw(0, centre.dy * (1 - stretch), 0))
              .storage,
        ),
    );
  }

  /// The k's stem draws downwards, then its two arms reach out from the stem.
  void _k(Canvas canvas, double t) {
    final stem = Curves.easeInOut.transform(_span(t, 1000, 1230));
    final arms = Curves.easeOut.transform(_span(t, 1180, 1480));
    final paint = Paint()
      ..color = AppColors.ink
      ..style = PaintingStyle.stroke
      ..strokeWidth = 7 * g.s;
    if (stem > 0) canvas.drawLine(g.at(88, 72), g.at(88, 72 + 76 * stem), paint);
    if (arms > 0) {
      final joint = g.at(88, 112);
      canvas.drawLine(joint, Offset.lerp(joint, g.at(134, 72), arms)!, paint);
      canvas.drawLine(joint, Offset.lerp(joint, g.at(134, 148), arms)!, paint);
    }
  }

  @override
  bool shouldRepaint(_MarkPainter old) => old.g.fontSize != g.fontSize;
}

class _Place {
  const _Place(this.at, this.radius, this.color, this.delay);

  /// Position as a fraction of the screen.
  final Offset at;
  final double radius;
  final Color color;

  /// 0–1: when it appears, and gathers, relative to the others.
  final double delay;
}

/// Gold (and a few deeper gold) points of light: the places around you. They twinkle in
/// while the awning unrolls, then drift into the window as it lights up.
class _PlacesPainter extends CustomPainter {
  _PlacesPainter(this.intro, this.target) : super(repaint: intro);

  final Animation<double> intro;
  final Offset? Function() target;

  static final List<_Place> _places = () {
    final rnd = math.Random(11);
    final out = <_Place>[];
    while (out.length < 18) {
      final at = Offset(0.06 + rnd.nextDouble() * 0.88, 0.14 + rnd.nextDouble() * 0.72);
      if ((at.dy - 0.575).abs() < 0.19) continue; // keep the shop and wordmark's band clear
      out.add(_Place(
        at,
        1.6 + rnd.nextDouble() * 2,
        rnd.nextDouble() < 0.75 ? AppColors.gold : _goldDeep,
        rnd.nextDouble(),
      ));
    }
    return out;
  }();

  @override
  void paint(Canvas canvas, Size size) {
    final t = intro.value * _introMs;
    if (t == 0 || t > 1600) return;
    final to = target();
    if (to == null) return;
    final glow = Paint()..maskFilter = const MaskFilter.blur(BlurStyle.normal, 4);
    final dot = Paint();
    for (final p in _places) {
      final appear = _span(t, 150 + p.delay * 450, 450 + p.delay * 450);
      if (appear == 0) continue;
      final gather = Curves.easeInCubic.transform(_span(t, 800 + p.delay * 200, 1350 + p.delay * 200));
      final from = Offset(p.at.dx * size.width, p.at.dy * size.height);
      final at = Offset.lerp(from, to, gather)!;
      final r = p.radius * Curves.easeOutBack.transform(appear) * (1 - 0.5 * gather);
      final alpha = 0.75 * appear * (1 - Curves.easeIn.transform(gather));
      if (alpha <= 0) continue;
      canvas.drawCircle(at, r * 2.6, glow..color = p.color.withValues(alpha: alpha * 0.35));
      canvas.drawCircle(at, r, dot..color = p.color.withValues(alpha: alpha));
    }
  }

  @override
  bool shouldRepaint(_PlacesPainter old) => false;
}

/// One letter of the wordmark, rising from the baseline out of a soft blur.
class _RisingLetter extends StatelessWidget {
  const _RisingLetter(this.letter, this.style, this.intro, {required this.startMs});

  final String letter;
  final TextStyle style;
  final Animation<double> intro;
  final double startMs;

  @override
  Widget build(BuildContext context) {
    return AnimatedBuilder(
      animation: intro,
      child: Text(letter, style: style),
      builder: (context, child) {
        final p = Curves.easeOutCubic.transform(
            _span(intro.value * _introMs, startMs, startMs + 480));
        final blur = (1 - p) * 5;
        return Opacity(
          opacity: p,
          child: ImageFiltered(
            enabled: blur > 0.05,
            imageFilter: ui.ImageFilter.blur(sigmaX: blur, sigmaY: blur),
            child: Transform.translate(
              offset: Offset(0, (1 - p) * style.fontSize! * 0.42),
              child: child,
            ),
          ),
        );
      },
    );
  }
}

class _Tagline extends StatelessWidget {
  const _Tagline(this.intro);

  final Animation<double> intro;

  @override
  Widget build(BuildContext context) {
    return AnimatedBuilder(
      animation: intro,
      child: Text(splashTagline, style: _taglineStyle),
      builder: (context, child) {
        final p = Curves.easeOutCubic.transform(_span(intro.value * _introMs, 1400, 1850));
        return Opacity(
          opacity: p,
          child: Transform.translate(offset: Offset(0, (1 - p) * 8), child: child),
        );
      },
    );
  }
}

/// Everything except a circle: the splash with a hole the app shows through.
class _HoleClipper extends CustomClipper<Path> {
  const _HoleClipper(this.center, this.radius);

  final Offset center;
  final double radius;

  @override
  Path getClip(Size size) => Path()
    ..fillType = PathFillType.evenOdd
    ..addRect(Offset.zero & size)
    ..addOval(Rect.fromCircle(center: center, radius: radius));

  @override
  bool shouldReclip(_HoleClipper old) => old.center != center || old.radius != radius;
}
