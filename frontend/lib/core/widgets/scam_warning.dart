import 'package:material_ui/material_ui.dart';

import '../theme/app_colors.dart';
import '../theme/app_typography.dart';

/// A short line where scammers strike: "Khojlo never asks you for this code".
class ScamWarning extends StatelessWidget {
  const ScamWarning(this.text, {super.key});
  final String text;

  @override
  Widget build(BuildContext context) {
    return Container(
      padding: const EdgeInsets.all(12),
      decoration: BoxDecoration(
        color: AppColors.gold.withValues(alpha: 0.12),
        borderRadius: BorderRadius.circular(14),
      ),
      child: Row(crossAxisAlignment: CrossAxisAlignment.start, children: [
        const Icon(Icons.shield_outlined, size: 18, color: AppColors.plum),
        const SizedBox(width: 10),
        Expanded(
          child: Text(text,
              style: AppType.sans(size: 12.5, height: 1.4, color: AppColors.inkA(0.75))),
        ),
      ]),
    );
  }
}
