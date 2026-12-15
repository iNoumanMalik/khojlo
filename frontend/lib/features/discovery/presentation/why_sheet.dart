import 'package:material_ui/material_ui.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../core/models/business.dart';
import '../../../core/models/feed.dart';
import '../../../core/network/api_client.dart';
import '../../../core/theme/app_colors.dart';
import '../../../core/theme/app_typography.dart';
import '../discovery_providers.dart';

/// The reason the server gives an exploration slot (`recs/reasons.py: EXPLORE`).
const kExploreReason = 'Something different to try';

/// Module 10 (FR-34): "Why am I seeing this?" — every part of the card's score,
/// as bars out of 100, biggest first, with the minuses last.
Future<void> showWhySheet(BuildContext context, BusinessCard b) =>
    showModalBottomSheet<void>(
      context: context,
      useSafeArea: true,
      isScrollControlled: true,
      backgroundColor: AppColors.cream,
      shape: const RoundedRectangleBorder(
        borderRadius: BorderRadius.vertical(top: Radius.circular(28)),
      ),
      builder: (_) => WhySheet(business: b),
    );

class WhySheet extends ConsumerWidget {
  const WhySheet({super.key, required this.business});
  final BusinessCard business;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final value = ref.watch(whyProvider(business.id));
    return ConstrainedBox(
      constraints: BoxConstraints(maxHeight: MediaQuery.sizeOf(context).height * 0.85),
      child: SingleChildScrollView(
        padding: const EdgeInsets.fromLTRB(22, 12, 22, 24),
        child: Column(
          mainAxisSize: MainAxisSize.min,
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            Center(
              child: Container(
                width: 40,
                height: 4,
                margin: const EdgeInsets.only(bottom: 16),
                decoration: BoxDecoration(
                  color: AppColors.inkA(0.15),
                  borderRadius: BorderRadius.circular(99),
                ),
              ),
            ),
            Text('Why you’re seeing this', style: AppType.serif(size: 22)),
            const SizedBox(height: 4),
            Text(
              business.name,
              style: AppType.sans(size: 13, color: AppColors.inkA(0.6)),
            ),
            const SizedBox(height: 16),
            value.when(
              loading: () => const Padding(
                padding: EdgeInsets.symmetric(vertical: 32),
                child: Center(child: CircularProgressIndicator()),
              ),
              error: (e, _) => Padding(
                padding: const EdgeInsets.symmetric(vertical: 24),
                child: Text(
                  describeApiError(e),
                  style: AppType.sans(size: 13, color: AppColors.inkA(0.7)),
                ),
              ),
              data: (why) => _Breakdown(why: why, cardReason: business.reason),
            ),
          ],
        ),
      ),
    );
  }
}

class _Breakdown extends StatelessWidget {
  const _Breakdown({required this.why, this.cardReason});
  final WhyExplanation why;
  final String? cardReason;

  @override
  Widget build(BuildContext context) {
    final top = why.factors.fold<double>(
      0,
      (m, f) => f.points.abs() > m ? f.points.abs() : m,
    );
    final explore = cardReason == kExploreReason;
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        Container(
          padding: const EdgeInsets.all(14),
          decoration: BoxDecoration(
            color: Colors.white,
            borderRadius: BorderRadius.circular(16),
          ),
          child: Row(
            children: [
              Icon(Icons.auto_awesome_rounded, size: 18, color: AppColors.emerald),
              const SizedBox(width: 10),
              Expanded(
                child: Text(
                  cardReason ?? why.reason,
                  key: const Key('why-reason'),
                  style: AppType.sans(size: 14, weight: FontWeight.w600),
                ),
              ),
              Text(
                '${why.score.round()} / 100',
                key: const Key('why-score'),
                style: AppType.sans(size: 12.5, color: AppColors.inkA(0.55)),
              ),
            ],
          ),
        ),
        const SizedBox(height: 16),
        for (final f in why.factors) _FactorBar(factor: f, top: top),
        const SizedBox(height: 12),
        if (explore)
          _Note(
            'This spot is kept for a new or less-known place outside your usual '
            'picks: one in every four places in For you.',
          ),
        _Note(
          why.personalized
              ? 'Based on your interests and the last 90 days of what you opened, saved, '
                  'reviewed and messaged. Change it in Account › Your feed.'
              : 'Your feed isn’t personalised right now (signed out or switched off), '
                  'so this is the same for everyone.',
        ),
      ],
    );
  }
}

class _FactorBar extends StatelessWidget {
  const _FactorBar({required this.factor, required this.top});
  final WhyFactor factor;
  final double top;

  @override
  Widget build(BuildContext context) {
    final minus = factor.points < 0;
    final share = top > 0 ? (factor.points.abs() / top).clamp(0.0, 1.0) : 0.0;
    final points = factor.points == 0
        ? '0'
        : '${minus ? '−' : '+'}${factor.points.abs().toStringAsFixed(1)}';
    return Padding(
      key: Key('why-${factor.key}'),
      padding: const EdgeInsets.only(bottom: 12),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Row(
            children: [
              Expanded(
                child: Text(
                  factor.label,
                  style: AppType.sans(size: 13, weight: FontWeight.w600),
                ),
              ),
              Text(
                points,
                style: AppType.sans(
                  size: 12.5,
                  weight: FontWeight.w700,
                  color: minus ? AppColors.plum : AppColors.emerald,
                ),
              ),
            ],
          ),
          const SizedBox(height: 4),
          ClipRRect(
            borderRadius: BorderRadius.circular(99),
            child: LinearProgressIndicator(
              value: share,
              minHeight: 6,
              backgroundColor: AppColors.inkA(0.07),
              color: minus ? AppColors.plum : AppColors.emerald,
            ),
          ),
          if (factor.detail.isNotEmpty) ...[
            const SizedBox(height: 4),
            Text(
              factor.detail,
              style: AppType.sans(size: 12, color: AppColors.inkA(0.55)),
            ),
          ],
        ],
      ),
    );
  }
}

class _Note extends StatelessWidget {
  const _Note(this.text);
  final String text;

  @override
  Widget build(BuildContext context) => Padding(
        padding: const EdgeInsets.only(top: 6),
        child: Text(
          text,
          style: AppType.sans(size: 12, color: AppColors.inkA(0.5), height: 1.4),
        ),
      );
}
