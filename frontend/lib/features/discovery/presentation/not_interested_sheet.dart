import 'package:material_ui/material_ui.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../core/activity/activity_repository.dart';
import '../../../core/models/business.dart';
import '../../../core/network/api_client.dart';
import '../../../core/theme/app_colors.dart';
import '../../../core/theme/app_typography.dart';
import '../discovery_providers.dart';
import 'why_sheet.dart';

/// Module 10 (FR-34): what the user can say about a card in their feed.
enum FeedFeedback { why, hide, fewer }

/// The ⋯ / long-press sheet on a feed card: "Not interested in this place" or
/// "Show fewer" of its category. Shows why the card is there, when known.
Future<FeedFeedback?> showNotInterestedSheet(
  BuildContext context,
  BusinessCard b,
) => showModalBottomSheet<FeedFeedback>(
  context: context,
  useSafeArea: true,
  backgroundColor: AppColors.cream,
  shape: const RoundedRectangleBorder(
    borderRadius: BorderRadius.vertical(top: Radius.circular(28)),
  ),
  builder: (ctx) => _Sheet(business: b),
);

class _Sheet extends StatelessWidget {
  const _Sheet({required this.business});
  final BusinessCard business;

  @override
  Widget build(BuildContext context) {
    final category = business.categoryName;
    Widget option(
      IconData icon,
      String label,
      String hint,
      FeedFeedback value,
    ) => ListTile(
      key: Key('feedback-${value.name}'),
      contentPadding: EdgeInsets.zero,
      leading: Icon(icon, color: AppColors.ink),
      title: Text(
        label,
        style: AppType.sans(size: 14.5, weight: FontWeight.w600),
      ),
      subtitle: Text(
        hint,
        style: AppType.sans(size: 12, color: AppColors.inkA(0.55)),
      ),
      onTap: () => Navigator.of(context).pop(value),
    );

    return Padding(
      padding: const EdgeInsets.fromLTRB(22, 12, 22, 22),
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
          Text(business.name, style: AppType.serif(size: 22)),
          if (business.reason != null) ...[
            const SizedBox(height: 6),
            Row(
              children: [
                Icon(
                  Icons.auto_awesome_rounded,
                  size: 15,
                  color: AppColors.emerald,
                ),
                const SizedBox(width: 6),
                Expanded(
                  child: Text(
                    'Why you’re seeing this: ${business.reason}',
                    style: AppType.sans(size: 12.5, color: AppColors.inkA(0.6)),
                  ),
                ),
              ],
            ),
          ],
          const SizedBox(height: 10),
          option(
            Icons.insights_rounded,
            'Why am I seeing this?',
            'See every part of its score.',
            FeedFeedback.why,
          ),
          option(
            Icons.visibility_off_outlined,
            'Not interested in this place',
            'We won’t show it in your feed again.',
            FeedFeedback.hide,
          ),
          if (business.categorySlug != null && category != null)
            option(
              Icons.thumb_down_alt_outlined,
              'Show fewer ${category.toLowerCase()}',
              'Your feed will show less of this kind of place.',
              FeedFeedback.fewer,
            ),
        ],
      ),
    );
  }
}

/// Opens the sheet for [b], sends the choice, refreshes the feed (same seed, so
/// only the change shows) and offers Undo.
Future<void> giveFeedFeedback(
  BuildContext context,
  WidgetRef ref,
  BusinessCard b,
) async {
  final choice = await showNotInterestedSheet(context, b);
  if (choice == null || !context.mounted) return;
  if (choice == FeedFeedback.why) {
    await showWhySheet(context, b);
    return;
  }
  final repo = ref.read(activityRepositoryProvider);
  final messenger = ScaffoldMessenger.of(context);
  final slug = b.categorySlug;
  try {
    if (choice == FeedFeedback.hide) {
      await repo.hide(b.id);
    } else if (slug != null) {
      await repo.showFewer(slug);
    }
  } catch (e) {
    _snack(messenger, describeApiError(e));
    return;
  }
  refreshAfterFeedback(ref);
  _snack(
    messenger,
    choice == FeedFeedback.hide
        ? 'Got it. ${b.name} won’t be in your feed.'
        : 'Got it. You’ll see fewer ${(b.categoryName ?? 'places like this').toLowerCase()}.',
    onUndo: () async {
      try {
        if (choice == FeedFeedback.hide) {
          await repo.unhide(b.id);
        } else if (slug != null) {
          await repo.undoShowFewer(slug);
        }
        refreshAfterFeedback(ref);
      } catch (_) {
        /* the snackbar is gone; the next refresh will tell */
      }
    },
  );
}

void _snack(
  ScaffoldMessengerState messenger,
  String message, {
  VoidCallback? onUndo,
}) {
  messenger
    ..hideCurrentSnackBar()
    ..showSnackBar(
      SnackBar(
        behavior: SnackBarBehavior.floating,
        margin: const EdgeInsets.fromLTRB(16, 0, 16, 96),
        backgroundColor: AppColors.ink,
        duration: const Duration(seconds: 4),
        shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(14)),
        content: Text(
          message,
          style: AppType.sans(size: 13, color: Colors.white),
        ),
        action: onUndo == null
            ? null
            : SnackBarAction(
                label: 'Undo',
                textColor: AppColors.gold,
                onPressed: onUndo,
              ),
      ),
    );
}
