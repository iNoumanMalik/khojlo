import 'dart:math';

import 'package:flutter/gestures.dart';
import 'package:flutter/services.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_secure_storage/flutter_secure_storage.dart';
import 'package:go_router/go_router.dart';
import 'package:material_ui/material_ui.dart';

import '../../core/models/business.dart';
import '../../core/theme/app_colors.dart';
import '../../core/theme/app_typography.dart';
import '../../core/widgets/widgets.dart';
import '../discovery/discovery_providers.dart';

/// How Surprise Me shows its cards.
enum SurpriseView {
  /// A stack: throw the top card away for the next one.
  swipe,

  /// One full-screen card at a time, scrolled up and down.
  scroll,
}

/// The view the user last chose, remembered on this device.
class SurpriseViewController extends StateNotifier<SurpriseView> {
  SurpriseViewController([FlutterSecureStorage? storage])
    : _storage = storage ?? const FlutterSecureStorage(),
      super(SurpriseView.swipe) {
    _restore();
  }

  static const _key = 'khojlo_surprise_view';
  final FlutterSecureStorage _storage;
  bool _chosen = false;

  Future<void> _restore() async {
    try {
      final saved = await _storage.read(key: _key);
      // A tap on the switch wins over a slow read.
      if (!mounted || _chosen) return;
      if (saved == SurpriseView.scroll.name) state = SurpriseView.scroll;
    } catch (_) {
      // Nothing readable: keep the default.
    }
  }

  Future<void> toggle() async {
    _chosen = true;
    state = state == SurpriseView.swipe
        ? SurpriseView.scroll
        : SurpriseView.swipe;
    try {
      await _storage.write(key: _key, value: state.name);
    } catch (_) {
      // Not saved: it only lasts until the app closes.
    }
  }
}

final surpriseViewProvider =
    StateNotifierProvider<SurpriseViewController, SurpriseView>(
      (ref) => SurpriseViewController(),
    );

/// Another round of [deck] in a new order, to follow the cards already [dealt]. The
/// last few places seen (up to 5, or half of a small deck) don't open it.
List<BusinessCard> nextRound(
  List<BusinessCard> deck,
  List<BusinessCard> dealt, {
  Random? random,
}) {
  final gap = min(5, deck.length ~/ 2);
  final recent = {
    for (final b in dealt.skip(max(0, dealt.length - gap))) b.id,
  };
  final fresh = [
    for (final b in deck)
      if (!recent.contains(b.id)) b,
  ]..shuffle(random);
  final rest = [
    ...fresh.skip(gap),
    for (final b in deck)
      if (recent.contains(b.id)) b,
  ]..shuffle(random);
  return [...fresh.take(gap), ...rest];
}

/// Module 3 — "Surprise Me": every listed business in a random order (/feed/surprise),
/// without end: after a full round the places come again, reshuffled. A button switches
/// between the swipe stack and the full-screen scroll, staying on the same business.
class SurpriseScreen extends ConsumerStatefulWidget {
  const SurpriseScreen({super.key});

  @override
  ConsumerState<SurpriseScreen> createState() => _SurpriseScreenState();
}

class _SurpriseScreenState extends ConsumerState<SurpriseScreen> {
  int _index = 0;

  /// What the server sent, and the endless run dealt from it.
  List<BusinessCard> _deckCards = const [];
  final List<BusinessCard> _dealt = [];

  BusinessCard _cardAt(int i) {
    while (i >= _dealt.length) {
      _dealt.addAll(
        _dealt.isEmpty ? _deckCards : nextRound(_deckCards, _dealt),
      );
    }
    return _dealt[i];
  }

  void _next() => setState(() => _index++);

  void _open() => context.push('/business/${_cardAt(_index).id}');

  @override
  Widget build(BuildContext context) {
    final async = ref.watch(surpriseProvider);
    final view = ref.watch(surpriseViewProvider);
    final list = async.valueOrNull ?? const <BusinessCard>[];
    if (list.isNotEmpty) _deckCards = list;
    final fullScreen = view == SurpriseView.scroll && list.isNotEmpty;
    return Scaffold(
      backgroundColor: AppColors.cream,
      body: Stack(
        children: [
          const Positioned.fill(child: MeshBackground()),
          if (fullScreen)
            _fullScreen()
          else
            SafeArea(
              child: Column(
                children: [
                  _header(view),
                  Expanded(
                    child: async.when(
                      loading: () => const Center(
                        child: CircularProgressIndicator(
                          color: AppColors.emerald,
                        ),
                      ),
                      error: (_, __) => _failed(),
                      data: (list) => list.isEmpty
                          ? _message('Nothing to surprise you with yet')
                          : _swipeView(),
                    ),
                  ),
                ],
              ),
            ),
        ],
      ),
    );
  }

  /// Back, the title and the view switch. [onPhoto]: over a full-screen photo.
  Widget _header(SurpriseView view, {bool onPhoto = false}) => Padding(
    padding: const EdgeInsets.fromLTRB(22, 12, 22, 0),
    child: Row(
      children: [
        GlassIconButton(
          icon: Icons.chevron_left_rounded,
          size: 38,
          dark: onPhoto,
          onTap: () => context.pop(),
        ),
        Expanded(
          child: Text(
            'SURPRISE ME',
            textAlign: TextAlign.center,
            style: AppType.label(color: onPhoto ? AppColors.whiteA(0.9) : null),
          ),
        ),
        Tooltip(
          message: view == SurpriseView.swipe
              ? 'Switch to scroll view'
              : 'Switch to swipe view',
          child: GlassIconButton(
            icon: view == SurpriseView.swipe
                ? Icons.swipe_vertical_rounded
                : Icons.style_rounded,
            size: 38,
            dark: onPhoto,
            onTap: ref.read(surpriseViewProvider.notifier).toggle,
          ),
        ),
      ],
    ),
  );

  Widget _fullScreen() => AnnotatedRegion<SystemUiOverlayStyle>(
    value: SystemUiOverlayStyle.light,
    child: Center(
      child: ConstrainedBox(
        // Phone-shaped on the web and tablets, or wide photos lose too much.
        constraints: const BoxConstraints(maxWidth: 460),
        child: Stack(
          fit: StackFit.expand,
          children: [
            _ScrollDeck(
              initial: _index,
              cardAt: _cardAt,
              onPage: (i) => _index = i,
              onTap: (b) => context.push('/business/${b.id}'),
            ),
            SafeArea(
              child: Align(
                alignment: Alignment.topCenter,
                child: _header(SurpriseView.scroll, onPhoto: true),
              ),
            ),
          ],
        ),
      ),
    ),
  );

  Widget _message(String text) => Center(
    child: Text(text, style: AppType.sans(color: AppColors.inkA(0.6))),
  );

  Widget _failed() => Center(
    child: Column(
      mainAxisSize: MainAxisSize.min,
      children: [
        Text(
          'Couldn’t shuffle right now',
          style: AppType.sans(color: AppColors.inkA(0.6)),
        ),
        const SizedBox(height: 14),
        GhostButton(
          label: 'Try again',
          expand: false,
          onTap: () => ref.invalidate(surpriseProvider),
        ),
      ],
    ),
  );

  final _deck = GlobalKey<_SwipeDeckState>();

  Widget _swipeView() => Column(
    children: [
      Expanded(child: _swipeDeck()),
      Padding(
        padding: const EdgeInsets.fromLTRB(22, 0, 22, 12),
        child: Row(
          children: [
            Expanded(
              child: GhostButton(
                label: 'Skip',
                tone: AppColors.inkA(0.6),
                // The same fly-off as a swipe, not an instant jump.
                onTap: () => _deck.currentState?.flyOut(-1),
              ),
            ),
            const SizedBox(width: 12),
            Expanded(
              child: PrimaryButton(
                label: 'View',
                tone: ButtonTone.ink,
                onTap: _open,
              ),
            ),
          ],
        ),
      ),
      Text(
        '← swipe to explore →',
        style: AppType.mono(
          size: 10,
          color: AppColors.inkA(0.45),
          letterSpacing: 1.4,
        ),
      ),
      const SizedBox(height: 16),
    ],
  );

  Widget _swipeDeck() => Padding(
    padding: const EdgeInsets.symmetric(vertical: 12),
    // Scales the fixed-size card down on short screens instead of overflowing.
    child: FittedBox(
      fit: BoxFit.scaleDown,
      child: Padding(
        padding: const EdgeInsets.only(bottom: 30),
        child: _SwipeDeck(
          key: _deck,
          position: _index,
          current: _cardAt(_index),
          next: _cardAt(_index + 1),
          onSwiped: _next,
          onTap: _open,
        ),
      ),
    ),
  );
}

/// One full-screen card at a time, scrolled up and down without end.
class _ScrollDeck extends StatefulWidget {
  const _ScrollDeck({
    required this.initial,
    required this.cardAt,
    required this.onPage,
    required this.onTap,
  });

  final int initial;
  final BusinessCard Function(int) cardAt;
  final ValueChanged<int> onPage;
  final ValueChanged<BusinessCard> onTap;

  @override
  State<_ScrollDeck> createState() => _ScrollDeckState();
}

class _ScrollDeckState extends State<_ScrollDeck> {
  late final _pages = PageController(initialPage: widget.initial);

  Duration _lastWheel = Duration.zero;
  Duration _lastTurn = Duration.zero;

  @override
  void dispose() {
    _pages.dispose();
    super.dispose();
  }

  /// A mouse wheel or trackpad on the web: one push turns one card. Left alone, a
  /// page view snaps back after every notch. A trackpad keeps sending events while it
  /// slows down, so a run of them counts as one push (but holding on keeps turning).
  void _onWheel(PointerScrollEvent e) {
    final dy = e.scrollDelta.dy;
    if (dy == 0) return;
    final sameRun =
        e.timeStamp - _lastWheel < const Duration(milliseconds: 150);
    _lastWheel = e.timeStamp;
    if (sameRun &&
        e.timeStamp - _lastTurn < const Duration(milliseconds: 1000)) {
      return;
    }
    _lastTurn = e.timeStamp;
    const time = Duration(milliseconds: 380);
    const curve = Curves.easeOutCubic;
    dy > 0
        ? _pages.nextPage(duration: time, curve: curve)
        : _pages.previousPage(duration: time, curve: curve);
  }

  @override
  Widget build(BuildContext context) {
    return Stack(
      fit: StackFit.expand,
      children: [
        ScrollConfiguration(
          // The web doesn't drag with a mouse unless told to.
          behavior: ScrollConfiguration.of(context).copyWith(
            scrollbars: false,
            dragDevices: PointerDeviceKind.values.toSet(),
          ),
          child: PageView.builder(
            scrollDirection: Axis.vertical,
            controller: _pages,
            // The next card is ready, photo included, before it's scrolled to.
            allowImplicitScrolling: true,
            onPageChanged: widget.onPage,
            itemBuilder: (context, i) {
              final business = widget.cardAt(i);
              return GestureDetector(
                onTap: () => widget.onTap(business),
                child: RepaintBoundary(
                  child: _FullCard(
                    business: business,
                    onView: () => widget.onTap(business),
                  ),
                ),
              );
            },
          ),
        ),
        // On top, so it hears the wheel before the page view does; touches pass through.
        Listener(
          behavior: HitTestBehavior.translucent,
          onPointerSignal: (e) {
            if (e is PointerScrollEvent) {
              GestureBinding.instance.pointerSignalResolver.register(
                e,
                (e) => _onWheel(e as PointerScrollEvent),
              );
            }
          },
        ),
      ],
    );
  }
}

/// A business filling the screen: its photo, with the details over a dark fade.
class _FullCard extends StatelessWidget {
  const _FullCard({required this.business, required this.onView});
  final BusinessCard business;
  final VoidCallback onView;

  @override
  Widget build(BuildContext context) {
    final type = business.typeLabel ?? '';
    return Stack(
      fit: StackFit.expand,
      children: [
        ImageTile(tone: business.tone, radius: 0, photo: business.cover),
        // Keeps the status bar, title and details readable on any photo.
        const DecoratedBox(
          decoration: BoxDecoration(
            gradient: LinearGradient(
              begin: Alignment.topCenter,
              end: Alignment.bottomCenter,
              colors: [
                Color(0x8C000000),
                Color(0x00000000),
                Color(0x00000000),
                Color(0xB3000000),
                Color(0xE6000000),
              ],
              stops: [0, 0.2, 0.42, 0.72, 1],
            ),
          ),
        ),
        SafeArea(
          child: Padding(
            padding: const EdgeInsets.fromLTRB(22, 0, 22, 20),
            child: Column(
              mainAxisAlignment: MainAxisAlignment.end,
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                if (type.isNotEmpty) ...[
                  Text(
                    type.toUpperCase(),
                    maxLines: 1,
                    overflow: TextOverflow.ellipsis,
                    style: AppType.label(color: AppColors.whiteA(0.85)),
                  ),
                  const SizedBox(height: 8),
                ],
                Text(
                  business.name,
                  maxLines: 2,
                  overflow: TextOverflow.ellipsis,
                  style: AppType.serif(
                    size: 32,
                    height: 1.1,
                    color: Colors.white,
                  ),
                ),
                if (business.tagline.isNotEmpty) ...[
                  const SizedBox(height: 8),
                  Text(
                    business.tagline,
                    maxLines: 2,
                    overflow: TextOverflow.ellipsis,
                    style: AppType.sans(
                      size: 14.5,
                      height: 1.4,
                      color: AppColors.whiteA(0.88),
                    ),
                  ),
                ],
                const SizedBox(height: 12),
                Text(
                  _meta(business),
                  maxLines: 1,
                  overflow: TextOverflow.ellipsis,
                  style: AppType.mono(size: 12, color: AppColors.whiteA(0.85)),
                ),
                const SizedBox(height: 18),
                PrimaryButton(
                  label: 'View',
                  tone: ButtonTone.white,
                  onTap: onView,
                ),
              ],
            ),
          ),
        ),
      ],
    );
  }
}

/// "★ 4.6 · Rs 500–1,200 · 1.2 km"
String _meta(BusinessCard business) => [
  business.ratingLabel,
  business.priceLabel,
  if (business.distanceLabel.isNotEmpty) business.distanceLabel,
].join('  ·  ');

/// The card stack: the top card follows the finger and tilts; past a threshold (or
/// a quick flick) it flies off and the next card rises into place, otherwise it
/// springs back. [flyOut] runs the same animation for the Skip button.
class _SwipeDeck extends StatefulWidget {
  const _SwipeDeck({
    super.key,
    required this.position,
    required this.current,
    required this.next,
    required this.onSwiped,
    required this.onTap,
  });

  /// Which card in the run is on top. The same business can come twice in a row when
  /// it's the only one, so its id wouldn't tell.
  final int position;
  final BusinessCard current;
  final BusinessCard next;
  final VoidCallback onSwiped;
  final VoidCallback onTap;

  @override
  State<_SwipeDeck> createState() => _SwipeDeckState();
}

class _SwipeDeckState extends State<_SwipeDeck>
    with SingleTickerProviderStateMixin {
  static const _cardWidth = 280.0;
  static const _flyDistance = 520.0;

  late final _anim = AnimationController(vsync: this);
  Offset _drag = Offset.zero;
  Offset _from = Offset.zero;
  Offset _to = Offset.zero;
  bool _leaving = false;

  /// Where the top card is: follows the finger, or the running animation.
  Offset get _offset => _drag;

  @override
  void initState() {
    super.initState();
    _anim.addListener(
      () => setState(() => _drag = Offset.lerp(_from, _to, _anim.value)!),
    );
  }

  @override
  void didUpdateWidget(_SwipeDeck old) {
    super.didUpdateWidget(old);
    if (old.position != widget.position) {
      // A new top card: start centred.
      _anim.stop();
      _anim.value = 0;
      _drag = _from = _to = Offset.zero;
      _leaving = false;
    }
  }

  @override
  void dispose() {
    _anim.dispose();
    super.dispose();
  }

  void _animateTo(Offset target, {required bool leave, double velocity = 0}) {
    _from = _offset;
    _to = target;
    _leaving = leave;
    final distance = (target - _from).distance;
    final ms = leave
        ? (velocity > 0 ? (distance / velocity * 1000).clamp(140, 320) : 300)
              .round()
        : 260;
    _anim.duration = Duration(milliseconds: ms);
    _anim.value = 0;
    _anim
        .animateTo(1, curve: leave ? Curves.easeOutCubic : Curves.easeOutBack)
        .whenCompleteOrCancel(() {
          if (!mounted) return;
          if (leave && _leaving) widget.onSwiped();
        });
  }

  /// Throw the top card off to the left (-1) or right (1).
  void flyOut(int direction) {
    if (_leaving) return;
    _animateTo(Offset(direction * _flyDistance, -30), leave: true);
  }

  void _onPanUpdate(DragUpdateDetails d) {
    if (_leaving) return;
    _anim.stop();
    setState(() => _drag += d.delta);
  }

  void _onPanEnd(DragEndDetails d) {
    if (_leaving) return;
    final vx = d.velocity.pixelsPerSecond.dx;
    final flung = vx.abs() > 700;
    if (_drag.dx.abs() > _cardWidth * 0.35 || flung) {
      final dir = (flung ? vx : _drag.dx).sign.toInt();
      _animateTo(
        Offset(dir * _flyDistance, _drag.dy + 40),
        leave: true,
        velocity: vx.abs(),
      );
    } else {
      _animateTo(Offset.zero, leave: false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final offset = _offset;
    final progress = (offset.dx.abs() / (_cardWidth * 0.8)).clamp(0.0, 1.0);
    return Stack(
      alignment: Alignment.center,
      clipBehavior: Clip.none,
      children: [
          // The next card rises and straightens as the top one leaves.
          Transform.translate(
            offset: Offset(0, 14 * (1 - progress)),
            child: Transform.rotate(
              angle: 0.04 * (1 - progress),
              child: Transform.scale(
                scale: 0.94 + 0.06 * progress,
                child: RepaintBoundary(
                  child: _Card(business: widget.next, behind: true),
                ),
              ),
            ),
          ),
        GestureDetector(
          onPanUpdate: _onPanUpdate,
          onPanEnd: _onPanEnd,
          onTap: widget.onTap,
          child: Transform.translate(
            offset: offset,
            child: Transform.rotate(
              angle: offset.dx / _cardWidth * 0.25,
              child: RepaintBoundary(child: _Card(business: widget.current)),
            ),
          ),
        ),
      ],
    );
  }
}

class _Card extends StatelessWidget {
  const _Card({required this.business, this.behind = false});
  final BusinessCard business;

  /// The next card, waiting under the top one.
  final bool behind;

  @override
  Widget build(BuildContext context) {
    return Container(
      width: 280,
      height: 380,
      padding: const EdgeInsets.all(12),
      decoration: BoxDecoration(
        color: Colors.white,
        borderRadius: BorderRadius.circular(28),
        boxShadow: [
          BoxShadow(
            color: AppColors.ink.withValues(alpha: behind ? 0.1 : 0.2),
            blurRadius: 28,
            offset: const Offset(0, 18),
          ),
        ],
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          ImageTile(
            height: 220,
            tone: business.tone,
            radius: 18,
            photo: business.cover,
          ),
          const SizedBox(height: 14),
          Text(
            business.name,
            maxLines: 2,
            overflow: TextOverflow.ellipsis,
            style: AppType.serif(size: 22, height: 1.15),
          ),
          const SizedBox(height: 4),
          Text(
            business.typeLabel ?? '',
            maxLines: 1,
            overflow: TextOverflow.ellipsis,
            style: AppType.sans(size: 12.5, color: AppColors.inkA(0.6)),
          ),
          const Spacer(),
          Text(
            _meta(business),
            maxLines: 1,
            overflow: TextOverflow.ellipsis,
            style: AppType.mono(size: 12, color: AppColors.inkA(0.7)),
          ),
        ],
      ),
    );
  }
}
