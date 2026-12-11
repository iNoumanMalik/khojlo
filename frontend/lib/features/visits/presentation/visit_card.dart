import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:material_ui/material_ui.dart';

import '../../../core/location/location_service.dart';
import '../../../core/models/business.dart';
import '../../../core/network/api_client.dart';
import '../../../core/theme/app_colors.dart';
import '../../../core/theme/app_typography.dart';
import '../../../core/widgets/widgets.dart';
import '../../discovery/discovery_providers.dart';
import '../data/visits_repository.dart';

/// "I'm here" on a business page (Module 8 R2, FR-35): proof of a visit, so a review can
/// say "Visited", and one quick question about the page.
class VisitCard extends ConsumerStatefulWidget {
  const VisitCard({super.key, required this.business});
  final BusinessDetail business;

  @override
  ConsumerState<VisitCard> createState() => _VisitCardState();
}

class _VisitCardState extends ConsumerState<VisitCard> {
  CheckIn? _visit;
  bool _busy = false;

  CheckIn? get _today => _visit ?? widget.business.myCheckIn;

  void _snack(String message) => ScaffoldMessenger.of(context)
    ..hideCurrentSnackBar()
    ..showSnackBar(SnackBar(
      behavior: SnackBarBehavior.floating,
      margin: const EdgeInsets.fromLTRB(16, 0, 16, 96),
      backgroundColor: AppColors.ink,
      shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(14)),
      content: Text(message, style: AppType.sans(size: 13, color: Colors.white)),
    ));

  Future<void> _checkIn() async {
    setState(() => _busy = true);
    try {
      final result =
          await ref.read(locationServiceProvider).locate(prompt: true, fresh: true);
      if (!mounted) return;
      final fix = result.fix;
      if (fix == null) {
        _snack(switch (result.status) {
          LocationStatus.serviceDisabled => 'Turn on location on your phone, then try again.',
          LocationStatus.denied ||
          LocationStatus.deniedForever =>
            'Khojlo needs your location to check you’re here. You can allow it in your '
                'phone’s settings.',
          _ => 'Couldn’t find where you are. Please try again in a moment.',
        });
        return;
      }
      final visit = await ref.read(visitsRepositoryProvider).checkIn(widget.business.id, fix);
      if (!mounted) return;
      setState(() => _visit = visit);
      if (!visit.answered) await _ask(visit);
      // Show what the visit changed on the page ("Confirmed by visitors").
      if (mounted) ref.invalidate(businessDetailProvider(widget.business.id));
    } catch (e) {
      if (mounted) _snack(describeApiError(e));
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  Future<void> _ask(CheckIn visit) async {
    final wrong = await showVisitSheet(context, widget.business.name);
    if (wrong == null || !mounted) return;
    try {
      await ref.read(visitsRepositoryProvider).answer(visit.id, wrong);
      if (mounted) _snack('Thanks! That helps the next visitor.');
    } catch (e) {
      if (mounted) _snack(describeApiError(e));
    }
  }

  @override
  Widget build(BuildContext context) {
    final b = widget.business;
    if (b.isOwner || b.location == null || !ref.watch(canCheckInProvider)) {
      return const SizedBox.shrink();
    }
    final here = _today != null;
    return Padding(
      padding: const EdgeInsets.fromLTRB(20, 18, 20, 0),
      child: Container(
        key: const Key('visit-card'),
        padding: const EdgeInsets.fromLTRB(14, 10, 10, 10),
        decoration: BoxDecoration(
          color: AppColors.emerald.withValues(alpha: 0.07),
          borderRadius: BorderRadius.circular(16),
          border: Border.all(color: AppColors.emerald.withValues(alpha: 0.2)),
        ),
        child: Row(children: [
          Icon(here ? Icons.where_to_vote_rounded : Icons.person_pin_circle_outlined,
              color: AppColors.emerald),
          const SizedBox(width: 10),
          Expanded(
            child: Text(
              here
                  ? 'You checked in today. A review you write now will show “Visited”.'
                  : 'At ${b.name} right now?',
              style: AppType.sans(size: 12.5, height: 1.35, color: AppColors.inkA(0.75)),
            ),
          ),
          if (!here) ...[
            const SizedBox(width: 8),
            PrimaryButton(
              key: const Key('im-here'),
              label: 'I’m here',
              tone: ButtonTone.emerald,
              small: true,
              expand: false,
              loading: _busy,
              onTap: _busy ? null : _checkIn,
            ),
          ],
        ]),
      ),
    );
  }
}

/// "Was everything on the page right?" Resolves to what was wrong (empty: nothing), or
/// null if it was skipped.
Future<Set<PageMistake>?> showVisitSheet(BuildContext context, String businessName) =>
    showModalBottomSheet<Set<PageMistake>>(
      context: context,
      isScrollControlled: true,
      useSafeArea: true,
      backgroundColor: AppColors.cream,
      constraints: const BoxConstraints(maxWidth: 640),
      shape: const RoundedRectangleBorder(
          borderRadius: BorderRadius.vertical(top: Radius.circular(28))),
      builder: (_) => _VisitSheet(businessName: businessName),
    );

class _VisitSheet extends StatefulWidget {
  const _VisitSheet({required this.businessName});
  final String businessName;

  @override
  State<_VisitSheet> createState() => _VisitSheetState();
}

class _VisitSheetState extends State<_VisitSheet> {
  final _wrong = <PageMistake>{};

  @override
  Widget build(BuildContext context) {
    return SingleChildScrollView(
      padding: const EdgeInsets.fromLTRB(22, 24, 22, 22),
      child: Column(
        mainAxisSize: MainAxisSize.min,
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          const Icon(Icons.where_to_vote_rounded, color: AppColors.emerald, size: 34),
          const SizedBox(height: 10),
          Text('You’re checked in at ${widget.businessName}',
              textAlign: TextAlign.center, style: AppType.serif(size: 22)),
          const SizedBox(height: 6),
          Text('A review you write in the next 30 days will show “Visited”.',
              textAlign: TextAlign.center,
              style: AppType.sans(size: 13, height: 1.45, color: AppColors.inkA(0.6))),
          const SizedBox(height: 22),
          Text('Was everything on the page right?',
              style: AppType.sans(size: 15, weight: FontWeight.w700)),
          const SizedBox(height: 4),
          Text('If not, tap what was wrong.',
              style: AppType.sans(size: 12.5, color: AppColors.inkA(0.55))),
          const SizedBox(height: 12),
          Wrap(spacing: 8, runSpacing: 8, children: [
            for (final m in PageMistake.values)
              KhojloChip(
                key: Key('wrong-${m.api}'),
                label: m.label,
                active: _wrong.contains(m),
                activeTone: AppColors.plum,
                onTap: () => setState(
                    () => _wrong.contains(m) ? _wrong.remove(m) : _wrong.add(m)),
              ),
          ]),
          const SizedBox(height: 22),
          PrimaryButton(
            key: const Key('send-visit-answer'),
            label: _wrong.isEmpty ? 'Yes, all of it' : 'Send',
            tone: ButtonTone.emerald,
            onTap: () => Navigator.of(context).pop(_wrong),
          ),
          const SizedBox(height: 10),
          GhostButton(label: 'Skip', onTap: () => Navigator.of(context).pop()),
        ],
      ),
    );
  }
}
