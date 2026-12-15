import 'package:flutter_animate/flutter_animate.dart';
import 'package:go_router/go_router.dart';
import 'package:material_ui/material_ui.dart';

import '../../../core/theme/app_colors.dart';
import '../../../core/theme/app_typography.dart';

/// Kai, pinned at the top of the Chat tab (SRS USE-5: reachable from the main navigation).
class KaiCard extends StatelessWidget {
  const KaiCard({super.key});

  @override
  Widget build(BuildContext context) {
    return GestureDetector(
      onTap: () => context.push('/kai'),
      child: Container(
        padding: const EdgeInsets.all(16),
        decoration: BoxDecoration(
          gradient: const LinearGradient(colors: [AppColors.emerald, Color(0xFF123F34)]),
          borderRadius: BorderRadius.circular(20),
        ),
        child: Row(
          children: [
            const KaiOrb(size: 44),
            const SizedBox(width: 14),
            Expanded(
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Row(
                    children: [
                      Text('Kai', style: AppType.serif(size: 18, color: Colors.white)),
                      const SizedBox(width: 8),
                      Container(
                        padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 2),
                        decoration: BoxDecoration(
                          color: AppColors.whiteA(0.2),
                          borderRadius: BorderRadius.circular(999),
                        ),
                        child: Text('AI',
                            style: AppType.mono(size: 9, color: Colors.white, letterSpacing: 1)),
                      ),
                    ],
                  ),
                  const SizedBox(height: 2),
                  Text('Ask me anything about places nearby',
                      style: AppType.sans(size: 12, color: AppColors.whiteA(0.8))),
                ],
              ),
            ),
            Icon(Icons.chevron_right_rounded, color: AppColors.whiteA(0.8)),
          ],
        ),
      ),
    );
  }
}

/// Breathing AI orb. [animate] is off in tests (an endless animation never settles).
class KaiOrb extends StatelessWidget {
  const KaiOrb({super.key, required this.size, this.animate = true});
  final double size;
  final bool animate;

  @override
  Widget build(BuildContext context) {
    final orb = Container(
      width: size,
      height: size,
      decoration: BoxDecoration(
        shape: BoxShape.circle,
        gradient: const RadialGradient(
          center: Alignment(-0.3, -0.3),
          colors: [Color(0xFFF3C365), AppColors.gold],
        ),
        boxShadow: [
          BoxShadow(
              color: AppColors.gold.withValues(alpha: 0.5), blurRadius: 24, spreadRadius: 2),
        ],
      ),
      child: Icon(Icons.auto_awesome, color: Colors.white, size: size * 0.4),
    );
    if (!animate) return orb;
    return orb
        .animate(onPlay: (c) => c.repeat(reverse: true))
        .scale(
            duration: 2.seconds,
            begin: const Offset(1, 1),
            end: const Offset(1.08, 1.08),
            curve: Curves.easeInOut);
  }
}
