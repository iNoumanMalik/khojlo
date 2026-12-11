import 'dart:async';
import 'dart:typed_data';
import 'dart:ui' as ui;

import 'package:cached_network_image/cached_network_image.dart';
import 'package:flutter/rendering.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:google_fonts/google_fonts.dart';
import 'package:material_ui/material_ui.dart';
import 'package:share_plus/share_plus.dart';

import '../../../core/models/business.dart';
import '../../../core/theme/app_colors.dart';
import '../../../core/theme/app_typography.dart';
import '../../../core/ui/messenger.dart';
import '../../../core/widgets/khojlo_mark.dart';
import '../../../core/widgets/widgets.dart';

/// Opens the phone's share sheet. A provider so tests can stand in for it.
final sharerProvider = Provider<Future<ShareResult> Function(ShareParams)>(
  (ref) => SharePlus.instance.share,
);

/// The words that go with the card: what the place is, where, and a map link.
String shareText(BusinessDetail b) {
  final point = b.location;
  return [
    '${b.name}${b.typeLabel != null ? ' · ${b.typeLabel}' : ''}',
    if (b.tagline.isNotEmpty) b.tagline,
    if (b.address.isNotEmpty) b.address,
    if (b.phone != null) 'Call: ${b.phone}',
    if (point != null)
      'Map: https://www.google.com/maps/search/?api=1&query=${point.latitude},${point.longitude}',
    'Found on Khojlo',
  ].join('\n');
}

/// "20% OFF": the deal shown on the card, if one is running now (an owner's own page
/// also lists drafts and finished ones).
String? shareDeal(BusinessDetail b) => b.offers
    .where((o) => o.status == PromoStatus.active)
    .map((o) => o.dealLabel)
    .firstOrNull;

/// Preview the share card, then share it. [onShare] is called when they go ahead.
Future<void> showShareCard(
  BuildContext context,
  BusinessDetail business, {
  VoidCallback? onShare,
}) => showModalBottomSheet<void>(
  context: context,
  isScrollControlled: true,
  useSafeArea: true,
  backgroundColor: AppColors.cream,
  shape: const RoundedRectangleBorder(
    borderRadius: BorderRadius.vertical(top: Radius.circular(28)),
  ),
  builder: (_) => _ShareSheet(business: business, onShare: onShare),
);

class _ShareSheet extends ConsumerStatefulWidget {
  const _ShareSheet({required this.business, this.onShare});
  final BusinessDetail business;
  final VoidCallback? onShare;

  @override
  ConsumerState<_ShareSheet> createState() => _ShareSheetState();
}

class _ShareSheetState extends ConsumerState<_ShareSheet> {
  final _card = GlobalKey();
  ImageProvider? _photo;

  /// The photo is in (or there's none to wait for), so the picture would be complete.
  bool _ready = false;
  bool _sharing = false;

  @override
  void initState() {
    super.initState();
    WidgetsBinding.instance.addPostFrameCallback((_) => _loadPhoto());
  }

  Future<void> _loadPhoto() async {
    final cover = widget.business.cover;
    if (cover != null && mounted) {
      final photo = CachedNetworkImageProvider(cover.url);
      var failed = false;
      try {
        await precacheImage(
          photo,
          context,
          onError: (_, __) => failed = true,
        ).timeout(const Duration(seconds: 10));
      } catch (_) {
        failed = true; // slow or broken: the card goes out in the business's colour
      }
      if (!mounted) return;
      if (!failed) _photo = photo;
    }
    try {
      await GoogleFonts.pendingFonts().timeout(const Duration(seconds: 3));
    } catch (_) {
      // The card's text falls back to the phone's own font.
    }
    if (mounted) setState(() => _ready = true);
  }

  /// The card as a 1080 × 1350 picture; null if it can't be made.
  Future<Uint8List?> _picture() async {
    try {
      final boundary =
          _card.currentContext!.findRenderObject()! as RenderRepaintBoundary;
      final image = await boundary.toImage(
        pixelRatio: 1080 / ShareCard.size.width,
      );
      final data = await image.toByteData(format: ui.ImageByteFormat.png);
      image.dispose();
      return data?.buffer.asUint8List();
    } catch (_) {
      return null;
    }
  }

  Future<void> _share() async {
    if (_sharing) return;
    setState(() => _sharing = true);
    widget.onShare?.call();
    final b = widget.business;
    final share = ref.read(sharerProvider);
    final picture = await _picture();
    final text = ShareParams(text: shareText(b), subject: b.name);
    ShareResult? result;
    try {
      result = await share(
        picture == null
            ? text
            : ShareParams(
                text: shareText(b),
                subject: b.name,
                files: [XFile.fromData(picture, mimeType: 'image/png')],
                fileNameOverrides: [shareFileName(b)],
              ),
      );
    } catch (_) {
      // The picture wouldn't go: the words alone, as before there were cards.
      if (picture != null) {
        try {
          result = await share(text);
        } catch (_) {
          // Nothing on this device can share.
        }
      }
    }
    if (!mounted) return;
    setState(() => _sharing = false);
    if (result?.status == ShareResultStatus.dismissed) return; // changed their mind
    Navigator.of(context).pop(); // first: it would cover the toast
    if (result == null) {
      showToast('Couldn’t open sharing on this device.');
    }
  }

  @override
  Widget build(BuildContext context) {
    return Padding(
      padding: const EdgeInsets.fromLTRB(22, 12, 22, 22),
      child: Column(
        mainAxisSize: MainAxisSize.min,
        children: [
          Container(
            width: 40,
            height: 4,
            margin: const EdgeInsets.only(bottom: 16),
            decoration: BoxDecoration(
              color: AppColors.inkA(0.15),
              borderRadius: BorderRadius.circular(99),
            ),
          ),
          Text('Share this place', style: AppType.serif(size: 22)),
          const SizedBox(height: 16),
          Flexible(
            child: ConstrainedBox(
              constraints: BoxConstraints.loose(ShareCard.size),
              // Shrinks on short screens; the picture is made at full size anyway.
              child: FittedBox(
                // Rounded here only: the picture itself has square corners.
                child: ClipRRect(
                  borderRadius: BorderRadius.circular(20),
                  child: RepaintBoundary(
                    key: _card,
                    child: ShareCard(business: widget.business, photo: _photo),
                  ),
                ),
              ),
            ),
          ),
          const SizedBox(height: 18),
          PrimaryButton(
            label: 'Share',
            icon: Icons.ios_share_rounded,
            tone: ButtonTone.emerald,
            loading: !_ready || _sharing,
            onTap: _share,
          ),
        ],
      ),
    );
  }
}

/// "brew-bloom-khojlo.png"
String shareFileName(BusinessDetail b) {
  final slug = b.name
      .toLowerCase()
      .replaceAll(RegExp('[^a-z0-9]+'), '-')
      .replaceAll(RegExp(r'^-+|-+$'), '');
  return '${slug.isEmpty ? 'place' : slug}-khojlo.png';
}

/// The picture that gets shared: a 4:5 poster of the business, which WhatsApp and
/// Instagram both show whole. It carries the main facts itself, because some apps drop
/// the words sent with a picture.
class ShareCard extends StatelessWidget {
  const ShareCard({super.key, required this.business, this.photo});
  final BusinessDetail business;

  /// The loaded cover. null: the business's colour.
  final ImageProvider? photo;

  static const size = Size(360, 450);

  @override
  Widget build(BuildContext context) {
    final b = business;
    final type = b.typeLabel ?? '';
    final deal = shareDeal(b);
    final facts = [
      if (b.hasReviews) b.ratingLabel,
      if (b.priceRange.isNotEmpty) b.priceRange,
    ].join('  ·  ');
    // The same picture whatever text size the phone is set to.
    return MediaQuery.withNoTextScaling(
      child: SizedBox.fromSize(
        size: size,
        child: Stack(
          fit: StackFit.expand,
          children: [
            ImageTile(tone: b.tone, radius: 0),
            if (photo != null)
              Image(
                image: photo!,
                fit: BoxFit.cover,
                alignment: b.cover?.alignmentFor(size.aspectRatio) ?? Alignment.center,
              ),
            const DecoratedBox(
              decoration: BoxDecoration(
                gradient: LinearGradient(
                  begin: Alignment.topCenter,
                  end: Alignment.bottomCenter,
                  colors: [
                    Color(0x99000000),
                    Color(0x00000000),
                    Color(0x00000000),
                    Color(0xB3000000),
                    Color(0xE6000000),
                  ],
                  stops: [0, 0.25, 0.38, 0.7, 1],
                ),
              ),
            ),
            Padding(
              padding: const EdgeInsets.all(22),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Row(
                    children: [
                      const KhojloMark(width: 28),
                      const SizedBox(width: 9),
                      Text(
                        'khojlo',
                        style: AppType.serif(
                          size: 20,
                          weight: FontWeight.w600,
                          color: AppColors.cream,
                        ),
                      ),
                      const SizedBox(width: 12),
                      Expanded(
                        child: deal == null
                            ? const SizedBox.shrink()
                            : Align(
                                alignment: Alignment.centerRight,
                                child: _DealBadge(deal),
                              ),
                      ),
                    ],
                  ),
                  const Spacer(),
                  if (type.isNotEmpty) ...[
                    Text(
                      type.toUpperCase(),
                      maxLines: 1,
                      overflow: TextOverflow.ellipsis,
                      style: AppType.label(color: AppColors.whiteA(0.85)),
                    ),
                    const SizedBox(height: 6),
                  ],
                  Text(
                    b.name,
                    maxLines: 2,
                    overflow: TextOverflow.ellipsis,
                    style: AppType.serif(
                      size: 31,
                      height: 1.1,
                      color: Colors.white,
                    ),
                  ),
                  if (b.tagline.isNotEmpty) ...[
                    const SizedBox(height: 7),
                    Text(
                      b.tagline,
                      maxLines: 2,
                      overflow: TextOverflow.ellipsis,
                      style: AppType.sans(
                        height: 1.35,
                        color: AppColors.whiteA(0.88),
                      ),
                    ),
                  ],
                  if (facts.isNotEmpty) ...[
                    const SizedBox(height: 10),
                    Text(
                      facts,
                      maxLines: 1,
                      overflow: TextOverflow.ellipsis,
                      style: AppType.mono(size: 12.5, color: Colors.white),
                    ),
                  ],
                  if (b.address.isNotEmpty) ...[
                    const SizedBox(height: 9),
                    Row(
                      children: [
                        const Icon(
                          Icons.location_on_rounded,
                          size: 15,
                          color: AppColors.gold,
                        ),
                        const SizedBox(width: 5),
                        Expanded(
                          child: Text(
                            b.address,
                            maxLines: 1,
                            overflow: TextOverflow.ellipsis,
                            style: AppType.sans(
                              size: 12.5,
                              color: AppColors.whiteA(0.88),
                            ),
                          ),
                        ),
                      ],
                    ),
                  ],
                ],
              ),
            ),
          ],
        ),
      ),
    );
  }
}

class _DealBadge extends StatelessWidget {
  const _DealBadge(this.label);
  final String label;

  @override
  Widget build(BuildContext context) => Container(
    padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 7),
    decoration: BoxDecoration(
      color: AppColors.gold,
      borderRadius: BorderRadius.circular(99),
    ),
    child: Text(
      label.toUpperCase(),
      maxLines: 1,
      overflow: TextOverflow.ellipsis,
      style: AppType.sans(size: 12.5, weight: FontWeight.w800),
    ),
  );
}
