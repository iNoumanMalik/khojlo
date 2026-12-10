import 'package:material_ui/material_ui.dart';

import '../../../../core/theme/app_colors.dart';
import '../../../../core/theme/app_typography.dart';

/// Shown instead of "Write a review" while the viewer has to wait (BR-28): a brand-new
/// account, or today's reviews used up. [text] is the server's.
class ReviewWaitNote extends StatelessWidget {
  const ReviewWaitNote(this.text, {super.key});
  final String text;

  @override
  Widget build(BuildContext context) => Container(
        key: const Key('review-wait'),
        padding: const EdgeInsets.all(12),
        decoration: BoxDecoration(
          color: AppColors.inkA(0.04),
          borderRadius: BorderRadius.circular(14),
          border: Border.all(color: AppColors.inkA(0.08)),
        ),
        child: Row(children: [
          Icon(Icons.schedule_rounded, size: 18, color: AppColors.inkA(0.5)),
          const SizedBox(width: 10),
          Expanded(
              child: Text(text,
                  style: AppType.sans(size: 12.5, height: 1.4, color: AppColors.inkA(0.7)))),
        ]),
      );
}
