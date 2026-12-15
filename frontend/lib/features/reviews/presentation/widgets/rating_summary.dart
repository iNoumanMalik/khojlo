import 'dart:math' as math;

import 'package:material_ui/material_ui.dart';

import '../../../../core/models/review.dart';
import '../../../../core/theme/app_colors.dart';
import '../../../../core/theme/app_typography.dart';
import '../../../../core/widgets/widgets.dart';
import 'stars.dart';

/// Animated score circle ("ratings should not simply be stars"): the arc fills to the
/// average out of 5, with the number in the middle.
class RatingCircle extends StatelessWidget {
  const RatingCircle({super.key, required this.average, required this.count, this.size = 104});

  final double average;
  final int count;
  final double size;

  @override
  Widget build(BuildContext context) {
    final hasReviews = count > 0;
    return Semantics(
      label: hasReviews
          ? 'Rated ${average.toStringAsFixed(1)} out of 5 from $count reviews'
          : 'No reviews yet',
      excludeSemantics: true,
      child: TweenAnimationBuilder<double>(
        tween: Tween(begin: 0, end: hasReviews ? average / 5 : 0),
        duration: const Duration(milliseconds: 900),
        curve: Curves.easeOutCubic,
        builder: (context, value, _) => SizedBox.square(
          dimension: size,
          child: CustomPaint(
            painter: _ArcPainter(value),
            child: Center(
              child: Column(
                mainAxisSize: MainAxisSize.min,
                children: [
                  Text(
                    hasReviews ? (value * 5).toStringAsFixed(1) : '–',
                    style: AppType.serif(size: size * 0.3),
                  ),
                  Text(hasReviews ? 'of 5' : 'new',
                      style: AppType.mono(size: 10, color: AppColors.inkA(0.5))),
                ],
              ),
            ),
          ),
        ),
      ),
    );
  }
}

class _ArcPainter extends CustomPainter {
  _ArcPainter(this.progress);
  final double progress;

  @override
  void paint(Canvas canvas, Size size) {
    final stroke = size.width * 0.085;
    final rect = (Offset.zero & size).deflate(stroke / 2);
    canvas.drawArc(
      rect,
      0,
      math.pi * 2,
      false,
      Paint()
        ..style = PaintingStyle.stroke
        ..strokeWidth = stroke
        ..color = AppColors.inkA(0.07),
    );
    if (progress <= 0) return;
    canvas.drawArc(
      rect,
      -math.pi / 2,
      math.pi * 2 * progress,
      false,
      Paint()
        ..style = PaintingStyle.stroke
        ..strokeWidth = stroke
        ..strokeCap = StrokeCap.round
        ..shader = const SweepGradient(
          startAngle: -math.pi / 2,
          endAngle: math.pi * 1.5,
          colors: [AppColors.gold, AppColors.emerald],
          transform: GradientRotation(-math.pi / 2),
        ).createShader(rect),
    );
  }

  @override
  bool shouldRepaint(_ArcPainter old) => old.progress != progress;
}

/// 5★ … 1★ bars. Tapping a bar filters by it when [onTap] is given.
class RatingDistribution extends StatelessWidget {
  const RatingDistribution({
    super.key,
    required this.summary,
    this.selected = const {},
    this.onTap,
  });

  final ReviewSummary summary;
  final Set<int> selected;
  final ValueChanged<int>? onTap;

  @override
  Widget build(BuildContext context) {
    return Column(
      children: [
        for (var stars = 5; stars >= 1; stars--)
          _Bar(
            stars: stars,
            share: summary.shareOf(stars),
            count: summary.countFor(stars),
            active: selected.contains(stars),
            dimmed: selected.isNotEmpty && !selected.contains(stars),
            onTap: onTap == null ? null : () => onTap!(stars),
          ),
      ],
    );
  }
}

class _Bar extends StatelessWidget {
  const _Bar({
    required this.stars,
    required this.share,
    required this.count,
    required this.active,
    required this.dimmed,
    this.onTap,
  });

  final int stars;
  final double share;
  final int count;
  final bool active;
  final bool dimmed;
  final VoidCallback? onTap;

  @override
  Widget build(BuildContext context) {
    final bar = Padding(
      padding: const EdgeInsets.symmetric(vertical: 3),
      child: Opacity(
        opacity: dimmed ? 0.4 : 1,
        child: Row(
          children: [
            SizedBox(
              width: 22,
              child: Text('$stars★',
                  style: AppType.mono(
                      size: 10.5,
                      weight: active ? FontWeight.w700 : FontWeight.w400,
                      color: AppColors.inkA(0.6))),
            ),
            const SizedBox(width: 6),
            Expanded(
              child: ClipRRect(
                borderRadius: BorderRadius.circular(4),
                child: TweenAnimationBuilder<double>(
                  tween: Tween(begin: 0, end: share),
                  duration: const Duration(milliseconds: 700),
                  curve: Curves.easeOutCubic,
                  builder: (_, value, __) => LinearProgressIndicator(
                    value: value,
                    minHeight: 7,
                    backgroundColor: AppColors.inkA(0.06),
                    valueColor: AlwaysStoppedAnimation(
                        active ? AppColors.emerald : AppColors.gold),
                  ),
                ),
              ),
            ),
            const SizedBox(width: 8),
            SizedBox(
              width: 24,
              child: Text('$count',
                  textAlign: TextAlign.right,
                  style: AppType.mono(size: 10.5, color: AppColors.inkA(0.5))),
            ),
          ],
        ),
      ),
    );
    if (onTap == null) return bar;
    return Semantics(
      button: true,
      selected: active,
      label: '$stars star reviews: $count',
      excludeSemantics: true,
      child: GestureDetector(behavior: HitTestBehavior.opaque, onTap: onTap, child: bar),
    );
  }
}

/// Score circle + distribution, used at the top of the reviews screen and on the
/// business page.
class ReviewSummaryCard extends StatelessWidget {
  const ReviewSummaryCard({
    super.key,
    required this.summary,
    this.selected = const {},
    this.onStarsTap,
  });

  final ReviewSummary summary;
  final Set<int> selected;
  final ValueChanged<int>? onStarsTap;

  @override
  Widget build(BuildContext context) {
    return Container(
      padding: const EdgeInsets.all(16),
      decoration: BoxDecoration(
        color: AppColors.whiteA(0.7),
        borderRadius: BorderRadius.circular(20),
        border: Border.all(color: AppColors.inkA(0.06)),
      ),
      child: Row(
        children: [
          Column(
            children: [
              RatingCircle(average: summary.average, count: summary.count),
              const SizedBox(height: 8),
              StarRow(rating: summary.average, size: 13),
              const SizedBox(height: 4),
              Text(
                summary.count == 0
                    ? 'No reviews yet'
                    : '${summary.count} review${summary.count == 1 ? '' : 's'}',
                style: AppType.mono(size: 10.5, color: AppColors.inkA(0.55)),
              ),
              if (summary.visited > 0)
                Text('${summary.visited} visited',
                    style: AppType.mono(size: 10.5, color: AppColors.inkA(0.55))),
              if (summary.count > 0)
                TextButton(
                  key: const Key('rating-info'),
                  onPressed: () => showRatingInfo(context, summary),
                  style: TextButton.styleFrom(
                    padding: const EdgeInsets.symmetric(horizontal: 4),
                    minimumSize: const Size(0, 32),
                    visualDensity: VisualDensity.compact,
                  ),
                  child: Text('How it works',
                      style: AppType.sans(
                          size: 11, weight: FontWeight.w700, color: AppColors.emerald)),
                ),
            ],
          ),
          const SizedBox(width: 18),
          Expanded(
            child: RatingDistribution(
                summary: summary, selected: selected, onTap: onStarsTap),
          ),
        ],
      ),
    );
  }
}

/// "How this rating works" (Module 8 at 100%): the rating isn't a plain average, so say so
/// and show the plain one too.
Future<void> showRatingInfo(BuildContext context, ReviewSummary summary) {
  final plain = summary.plainAverage;
  final body = AppType.sans(size: 13.5, height: 1.5, color: AppColors.inkA(0.72));
  return showModalBottomSheet<void>(
    context: context,
    isScrollControlled: true,
    useSafeArea: true,
    backgroundColor: AppColors.cream,
    constraints: const BoxConstraints(maxWidth: 640),
    shape: const RoundedRectangleBorder(
        borderRadius: BorderRadius.vertical(top: Radius.circular(28))),
    builder: (ctx) => SingleChildScrollView(
      padding: const EdgeInsets.fromLTRB(24, 24, 24, 28),
      child: Column(
        mainAxisSize: MainAxisSize.min,
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          Text('How this rating works', style: AppType.serif(size: 24)),
          const SizedBox(height: 10),
          Text(
              'Every review counts. Reviews from accounts with a track record count for more, '
              'so a few brand-new accounts can’t push a rating up or down.',
              style: body),
          const SizedBox(height: 10),
          Text(
              'A review marked “Visited” is by someone who checked in at the shop. It counts '
              'for half as much again.',
              style: body),
          const SizedBox(height: 10),
          Text(
              'With only a few reviews, the rating starts close to what similar businesses get, '
              'and moves as more people review it. Businesses can’t pay to change it.',
              style: body),
          if (plain != null) ...[
            const SizedBox(height: 14),
            Text(
                'Plain average of ${summary.count == 1 ? 'the 1 review' : 'all ${summary.count} reviews'}: '
                '${plain.toStringAsFixed(1)}',
                style: AppType.sans(size: 13.5, weight: FontWeight.w700)),
          ],
          const SizedBox(height: 18),
          GhostButton(label: 'Got it', onTap: () => Navigator.pop(ctx)),
        ],
      ),
    ),
  );
}
