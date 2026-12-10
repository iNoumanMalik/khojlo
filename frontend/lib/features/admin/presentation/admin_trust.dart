import 'package:material_ui/material_ui.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../core/models/moderation.dart';
import '../../../core/network/api_client.dart';
import '../../../core/theme/app_colors.dart';
import '../../../core/theme/app_typography.dart';
import '../../../core/widgets/widgets.dart';
import '../admin_providers.dart';
import '../data/admin_repository.dart';
import 'widgets/admin_widgets.dart';

// Module 8 at 100% — trust and safety in the admin panel.

String _percent(double? share, {int digits = 0}) =>
    share == null ? '–' : '${(share * 100).toStringAsFixed(digits)}%';

/// Is moderation working? (backend: trust_metrics.py)
class TrustCard extends ConsumerWidget {
  const TrustCard({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final value = ref.watch(adminTrustProvider);
    return AsyncSection<TrustMetrics>(
      value: value,
      onRetry: () => ref.invalidate(adminTrustProvider),
      builder: (m) {
        final seen = m.seenBeforeRemoval;
        final test = m.ruleTest;
        return AdminCard(
          key: const Key('admin-trust'),
          child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
            _Number(
              value: _percent(m.prevalence, digits: 2),
              title: 'of page views showed something we later removed',
              note: 'An estimate, from ${plural(m.views, 'view')}. Lower is better.',
            ),
            _Number(
              value: _percent(m.foundFirst),
              title: 'of what we removed, nobody had to report first',
              note: '${plural(m.removed, 'thing')} removed.',
            ),
            _Number(
              value: seen == null ? '–' : seen.toStringAsFixed(seen % 1 == 0 ? 0 : 1),
              title: 'views before a bad thing came down',
              note: 'The middle one of everything removed.',
            ),
            _Number(
              value: '${m.honestHeld}',
              title: 'honest ${m.honestHeld == 1 ? 'listing' : 'listings'} held, '
                  'then let through',
              note: 'Out of ${plural(m.newListings, 'new listing')}.',
            ),
            const Hairline(margin: EdgeInsets.symmetric(vertical: 10)),
            Text(
                'Right now: ${plural(m.heldNow, 'listing')} on hold, '
                '${m.hiddenNow} hidden, ${plural(m.ringsNow, 'group')} of suspect reviewers.',
                style: AppType.sans(size: 12.5, color: AppColors.inkA(0.7))),
            if (test != null) ...[
              const SizedBox(height: 6),
              Text(
                  'Word rules test: ${_percent(test.freshCaughtBefore)} → '
                  '${_percent(test.freshCaught)} caught on ${test.freshCases} wordings the rules '
                  'had never seen (${_percent(test.caughtBefore)} → ${_percent(test.caught)} on '
                  'the ${test.cases} they were built from).',
                  style: AppType.sans(size: 12.5, color: AppColors.inkA(0.7), height: 1.4)),
            ],
          ]),
        );
      },
    );
  }
}

class _Number extends StatelessWidget {
  const _Number({required this.value, required this.title, required this.note});
  final String value;
  final String title;
  final String note;

  @override
  Widget build(BuildContext context) {
    return Padding(
      padding: const EdgeInsets.only(bottom: 12),
      child: Row(children: [
        SizedBox(
            width: 88,
            child: Text(value, style: AppType.serif(size: 24, color: AppColors.emerald))),
        Expanded(
          child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
            Text(title, style: AppType.sans(size: 13, weight: FontWeight.w600)),
            Text(note, style: AppType.sans(size: 11.5, color: AppColors.inkA(0.5))),
          ]),
        ),
      ]),
    );
  }
}

/// Groups of accounts that review the same businesses together. Shows nothing when
/// there are none.
class RingsSection extends ConsumerStatefulWidget {
  const RingsSection({super.key});

  @override
  ConsumerState<RingsSection> createState() => _RingsSectionState();
}

class _RingsSectionState extends ConsumerState<RingsSection> {
  String? _busy;

  Future<void> _act(ReviewRing ring, Future<void> Function() action, String done) async {
    setState(() => _busy = ring.id);
    try {
      await action();
      if (mounted) adminSnack(context, done);
    } catch (e) {
      if (mounted) adminSnack(context, describeApiError(e));
    } finally {
      if (mounted) {
        refreshAdmin(ref);
        setState(() => _busy = null);
      }
    }
  }

  Future<void> _remove(ReviewRing ring) async {
    final note = await showNoteSheet(context,
        title: 'Remove all ${ring.reviews.length} reviews',
        hint: 'A note for the log (optional)',
        confirmLabel: 'Remove all',
        required: false);
    if (note == null) return;
    await _act(
        ring,
        () => ref.read(adminRepositoryProvider).removeRing(ring.id, note: note),
        'Removed. The ratings are worked out again, and the pages say reviews were removed.');
  }

  @override
  Widget build(BuildContext context) {
    final rings = ref.watch(adminRingsProvider).valueOrNull ?? const <ReviewRing>[];
    if (rings.isEmpty) return const SizedBox.shrink();
    return Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
      AdminSectionTitle('Reviewing together', count: rings.length),
      for (final ring in rings)
        Padding(
          padding: const EdgeInsets.only(bottom: 10),
          child: _RingCard(
            ring: ring,
            busy: _busy == ring.id,
            onRemove: _busy != null ? null : () => _remove(ring),
            onDismiss: _busy != null
                ? null
                : () => _act(ring, () => ref.read(adminRepositoryProvider).dismissRing(ring.id),
                    'Dismissed. These accounts won’t be listed again.'),
          ),
        ),
      const AdminSectionTitle('Flags'),
    ]);
  }
}

class _RingCard extends StatelessWidget {
  const _RingCard(
      {required this.ring, required this.busy, required this.onRemove, required this.onDismiss});
  final ReviewRing ring;
  final bool busy;
  final VoidCallback? onRemove;
  final VoidCallback? onDismiss;

  @override
  Widget build(BuildContext context) {
    final small = AppType.sans(size: 12.5, color: AppColors.inkA(0.65), height: 1.4);
    return AdminCard(
      key: Key('ring-${ring.id}'),
      tint: AppColors.plum,
      child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
        Text(
            '${plural(ring.accounts.length, 'account')} gave the same '
            '${ring.businesses.length} businesses '
            '${ring.praise ? '4–5★' : '1–2★'} within two weeks',
            style: AppType.sans(size: 14, weight: FontWeight.w700)),
        const SizedBox(height: 6),
        Text('Accounts: ${ring.accounts.map((a) => a.fullName).join(', ')}', style: small),
        Text('Businesses: ${ring.businesses.map((b) => b.name).join(', ')}', style: small),
        const SizedBox(height: 8),
        for (final r in ring.reviews.take(3))
          Padding(
            padding: const EdgeInsets.only(bottom: 4),
            child: Text('${r.rating}★ ${r.author} on ${r.business}: “${r.comment}”',
                maxLines: 2, overflow: TextOverflow.ellipsis, style: small),
          ),
        if (ring.reviews.length > 3)
          Text('and ${ring.reviews.length - 3} more', style: small),
        const SizedBox(height: 10),
        Wrap(spacing: 8, runSpacing: 8, children: [
          PrimaryButton(
              label: 'Remove all ${ring.reviews.length} reviews',
              small: true,
              expand: false,
              loading: busy,
              onTap: onRemove),
          GhostButton(label: 'It’s fine', small: true, expand: false, onTap: onDismiss),
        ]),
      ]),
    );
  }
}
