import 'package:material_ui/material_ui.dart';

import '../models/business.dart';
import '../theme/app_colors.dart';
import '../theme/app_typography.dart';
import 'image_tile.dart';
import 'promotion_badge.dart';

/// Module 10: the "why you're seeing this" line on feed cards.
class ReasonLine extends StatelessWidget {
  const ReasonLine(this.reason, {super.key, this.onDark = false});
  final String reason;
  final bool onDark;

  @override
  Widget build(BuildContext context) {
    final color = onDark ? AppColors.whiteA(0.85) : AppColors.emerald;
    return Row(
      mainAxisSize: MainAxisSize.min,
      children: [
        Icon(Icons.auto_awesome_rounded, size: 11, color: color),
        const SizedBox(width: 4),
        Flexible(
          child: Text(reason,
              key: const Key('card-reason'),
              maxLines: 1,
              overflow: TextOverflow.ellipsis,
              style: AppType.sans(size: 11, weight: FontWeight.w600, color: color)),
        ),
      ],
    );
  }
}

/// Module 10: the ⋯ on feed cards that opens "Not interested".
class CardMoreButton extends StatelessWidget {
  const CardMoreButton({super.key, required this.onTap, this.onDark = false});
  final VoidCallback onTap;
  final bool onDark;

  @override
  Widget build(BuildContext context) {
    return Semantics(
      button: true,
      label: 'More options',
      child: GestureDetector(
        key: const Key('card-more'),
        onTap: onTap,
        behavior: HitTestBehavior.opaque,
        child: Container(
          width: 28,
          height: 28,
          alignment: Alignment.center,
          decoration: BoxDecoration(
            color: onDark ? AppColors.whiteA(0.85) : Colors.transparent,
            shape: BoxShape.circle,
          ),
          child: Icon(Icons.more_horiz_rounded,
              size: 18, color: onDark ? AppColors.ink : AppColors.inkA(0.5)),
        ),
      ),
    );
  }
}

/// Compact vertical business card (image + name + rating/distance) used in
/// horizontal carousels.
class BusinessMiniCard extends StatelessWidget {
  const BusinessMiniCard({
    super.key,
    required this.business,
    this.onTap,
    this.onMore,
    this.width = 150,
  });

  final BusinessCard business;
  final VoidCallback? onTap;

  /// Feed cards: the ⋯ button and long-press open "Not interested" (Module 10).
  final VoidCallback? onMore;
  final double width;

  /// The height a horizontal row needs for these cards, without and with the
  /// "Promotion" badge (text lines use generous line heights, so the fonts'
  /// ascenders and descenders fit on every platform).
  static const double height = 164;
  static const double heightWithBadge = 194;

  /// Extra height for the reason line on feed cards.
  static const double reasonHeight = 18;

  @override
  Widget build(BuildContext context) {
    return GestureDetector(
      onTap: onTap,
      onLongPress: onMore,
      child: SizedBox(
        width: width,
        child: Column(
          mainAxisSize: MainAxisSize.min,
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Stack(
              children: [
                ImageTile(
                    height: 100,
                    tone: business.tone,
                    radius: 16,
                    photo: business.cover),
                if (onMore != null)
                  Positioned(
                      top: 6, right: 6, child: CardMoreButton(onTap: onMore!, onDark: true)),
              ],
            ),
            const SizedBox(height: 8),
            Text(business.name,
                maxLines: 1,
                overflow: TextOverflow.ellipsis,
                style: AppType.serif(size: 14.5)),
            const SizedBox(height: 2),
            Text(
              '${business.ratingLabel}'
              '${business.distanceLabel.isNotEmpty ? ' · ${business.distanceLabel}' : ''}',
              maxLines: 1,
              overflow: TextOverflow.ellipsis,
              style: AppType.mono(size: 10.5, color: AppColors.inkA(0.47)),
            ),
            if (business.reason != null) ...[
              const SizedBox(height: 3),
              ReasonLine(business.reason!),
            ],
            if (business.activeCampaign != null) ...[
              const SizedBox(height: 5),
              PromotionBadge(campaign: business.activeCampaign!, compact: true),
            ],
          ],
        ),
      ),
    );
  }
}

/// Full-width editorial hero card (image + gradient overlay + name/tagline).
class BusinessHeroCard extends StatelessWidget {
  const BusinessHeroCard({super.key, required this.business, this.onTap, this.onMore});

  final BusinessCard business;
  final VoidCallback? onTap;
  final VoidCallback? onMore;

  @override
  Widget build(BuildContext context) {
    return GestureDetector(
      onTap: onTap,
      onLongPress: onMore,
      child: Stack(
        children: [
          ImageTile(
              height: 230,
              tone: business.tone,
              radius: 26,
              photo: business.cover),
          Positioned.fill(
            child: DecoratedBox(
              decoration: BoxDecoration(
                borderRadius: BorderRadius.circular(26),
                gradient: LinearGradient(
                  begin: Alignment.topCenter,
                  end: Alignment.bottomCenter,
                  colors: [
                    Colors.transparent,
                    Colors.black.withValues(alpha: 0.8),
                  ],
                ),
              ),
            ),
          ),
          if (business.activeCampaign != null)
            Positioned(
              top: 14,
              left: 14,
              child: PromotionBadge(campaign: business.activeCampaign!, onDark: true),
            ),
          if (onMore != null)
            Positioned(
                top: 12, right: 12, child: CardMoreButton(onTap: onMore!, onDark: true)),
          if (business.distanceLabel.isNotEmpty)
            Positioned(
              top: 14,
              right: onMore != null ? 48 : 14,
              child: Container(
                padding:
                    const EdgeInsets.symmetric(horizontal: 10, vertical: 5),
                decoration: BoxDecoration(
                  color: AppColors.whiteA(0.85),
                  borderRadius: BorderRadius.circular(8),
                ),
                child: Text(business.distanceLabel,
                    style: AppType.mono(size: 11)),
              ),
            ),
          Positioned(
            left: 18,
            right: 18,
            bottom: 16,
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                if (business.reason != null) ...[
                  ReasonLine(business.reason!, onDark: true),
                  const SizedBox(height: 4),
                ],
                Text(business.name,
                    maxLines: 2,
                    overflow: TextOverflow.ellipsis,
                    style: AppType.serif(size: 24, color: Colors.white)),
                if (business.tagline.isNotEmpty) ...[
                  const SizedBox(height: 4),
                  Text(business.tagline,
                      maxLines: 1,
                      overflow: TextOverflow.ellipsis,
                      style: AppType.sans(
                          size: 12.5, color: AppColors.whiteA(0.8))),
                ],
              ],
            ),
          ),
        ],
      ),
    );
  }
}

/// Horizontal list row (thumbnail + name + meta).
class BusinessListRow extends StatelessWidget {
  const BusinessListRow({
    super.key,
    required this.business,
    this.onTap,
    this.onMore,
    this.showDivider = true,
  });

  final BusinessCard business;
  final VoidCallback? onTap;

  /// Feed rows: ⋯ (instead of the chevron) and long-press open "Not interested".
  final VoidCallback? onMore;
  final bool showDivider;

  @override
  Widget build(BuildContext context) {
    return GestureDetector(
      onTap: onTap,
      onLongPress: onMore,
      behavior: HitTestBehavior.opaque,
      child: Container(
        padding: const EdgeInsets.symmetric(vertical: 14),
        decoration: BoxDecoration(
          border: showDivider
              ? Border(
                  top: BorderSide(color: AppColors.ink.withValues(alpha: 0.07)))
              : null,
        ),
        child: Row(
          children: [
            SizedBox(
              width: 64,
              height: 64,
              child: ImageTile(
                  tone: business.tone,
                  radius: 14,
                  photo: business.cover),
            ),
            const SizedBox(width: 14),
            Expanded(
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Text(business.name,
                      maxLines: 2,
                      overflow: TextOverflow.ellipsis,
                      style: AppType.serif(size: 18)),
                  const SizedBox(height: 3),
                  Text(
                    '${business.ratingLabel}'
                    '${business.distanceLabel.isNotEmpty ? ' · ${business.distanceLabel}' : ''}'
                    ' · ${business.priceLevel}',
                    maxLines: 1,
                    overflow: TextOverflow.ellipsis,
                    style: AppType.mono(size: 11.5, color: AppColors.inkA(0.53)),
                  ),
                  if (business.reason != null) ...[
                    const SizedBox(height: 4),
                    ReasonLine(business.reason!),
                  ],
                  if (business.activeCampaign != null) ...[
                    const SizedBox(height: 6),
                    PromotionBadge(campaign: business.activeCampaign!),
                  ],
                ],
              ),
            ),
            if (onMore != null)
              CardMoreButton(onTap: onMore!)
            else
              Icon(Icons.chevron_right_rounded, color: AppColors.inkA(0.33)),
          ],
        ),
      ),
    );
  }
}

