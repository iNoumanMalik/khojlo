import 'package:material_ui/material_ui.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';

import '../../../core/models/business.dart';
import '../../../core/theme/app_colors.dart';
import '../../../core/theme/app_typography.dart';
import '../../../core/widgets/widgets.dart';
import '../business_providers.dart';

/// Lets an owner with more than one business choose which one the Business tab shows,
/// or start registering another.
Future<void> showBusinessSwitcher(
  BuildContext context,
  WidgetRef ref,
  List<BusinessCard> businesses,
  int currentId,
) {
  final router = GoRouter.of(context);
  return showModalBottomSheet<void>(
    context: context,
    useSafeArea: true,
    backgroundColor: AppColors.cream,
    shape: const RoundedRectangleBorder(
        borderRadius: BorderRadius.vertical(top: Radius.circular(28))),
    builder: (ctx) => SingleChildScrollView(
      padding: const EdgeInsets.fromLTRB(22, 22, 22, 28),
      child: Column(
        mainAxisSize: MainAxisSize.min,
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Text('Your businesses', style: AppType.serif(size: 22)),
          const SizedBox(height: 14),
          for (final b in businesses)
            _BusinessRow(
              business: b,
              selected: b.id == currentId,
              onTap: () {
                ref.read(selectedBusinessIdProvider.notifier).state = b.id;
                Navigator.of(ctx).pop();
              },
            ),
          const SizedBox(height: 6),
          _AddRow(onTap: () {
            Navigator.of(ctx).pop();
            router.push('/register-business');
          }),
        ],
      ),
    ),
  );
}

class _BusinessRow extends StatelessWidget {
  const _BusinessRow(
      {required this.business, required this.selected, required this.onTap});
  final BusinessCard business;
  final bool selected;
  final VoidCallback onTap;

  @override
  Widget build(BuildContext context) {
    return InkWell(
      onTap: onTap,
      borderRadius: BorderRadius.circular(14),
      child: Padding(
        padding: const EdgeInsets.symmetric(vertical: 10),
        child: Row(
          children: [
            KhojloAvatar(
                initials: business.name[0],
                tone: business.tone,
                size: 42,
                photo: business.cover),
            const SizedBox(width: 12),
            Expanded(
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Text(business.name,
                      maxLines: 1,
                      overflow: TextOverflow.ellipsis,
                      style: AppType.sans(size: 14.5, weight: FontWeight.w700)),
                  Text(
                    business.isVerified ? 'Verified' : business.address,
                    maxLines: 1,
                    overflow: TextOverflow.ellipsis,
                    style: AppType.sans(size: 12, color: AppColors.inkA(0.53)),
                  ),
                ],
              ),
            ),
            if (selected)
              const Icon(Icons.check_circle_rounded,
                  size: 22, color: AppColors.emerald),
          ],
        ),
      ),
    );
  }
}

class _AddRow extends StatelessWidget {
  const _AddRow({required this.onTap});
  final VoidCallback onTap;

  @override
  Widget build(BuildContext context) {
    return InkWell(
      onTap: onTap,
      borderRadius: BorderRadius.circular(14),
      child: Padding(
        padding: const EdgeInsets.symmetric(vertical: 12),
        child: Row(
          children: [
            Container(
              width: 42,
              height: 42,
              decoration: BoxDecoration(
                shape: BoxShape.circle,
                border: Border.all(color: AppColors.inkA(0.2)),
              ),
              child: const Icon(Icons.add_rounded, color: AppColors.ink),
            ),
            const SizedBox(width: 12),
            Text('Add another business',
                style: AppType.sans(size: 14.5, weight: FontWeight.w700)),
          ],
        ),
      ),
    );
  }
}
