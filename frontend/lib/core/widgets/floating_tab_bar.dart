import 'package:material_ui/material_ui.dart';

import '../theme/app_colors.dart';
import '../theme/app_typography.dart';
import 'glass.dart';

class TabItem {
  const TabItem(this.label, this.icon);
  final String label;
  final IconData icon;
}

/// The floating glass dock — Home · Explore · Map · Chat · Business.
/// Matches the `TabBar` primitive from the bundle (rounded 26, blur, emerald active).
class FloatingTabBar extends StatelessWidget {
  const FloatingTabBar({
    super.key,
    required this.currentIndex,
    required this.onTap,
    this.badges = const {},
  });

  final int currentIndex;
  final ValueChanged<int> onTap;

  /// Unread counts shown on tabs, by index (e.g. messages on Chat).
  final Map<int, int> badges;

  static const items = <TabItem>[
    TabItem('Home', Icons.circle_outlined),
    TabItem('Explore', Icons.travel_explore_rounded),
    TabItem('Map', Icons.place_rounded),
    TabItem('Chat', Icons.chat_bubble_outline_rounded),
    TabItem('Business', Icons.storefront_rounded),
  ];

  @override
  Widget build(BuildContext context) {
    // Clear of the system gesture bar (the home swipe-up handle) on any phone.
    final inset = MediaQuery.viewPaddingOf(context).bottom;
    return RepaintBoundary(
      child: Padding(
      padding: EdgeInsets.fromLTRB(14, 0, 14, inset + 10),
      child: GlassSurface(
        radius: 26,
        padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 10),
        child: Row(
          children: [
            for (var i = 0; i < items.length; i++)
              Expanded(child: _tab(i)),
          ],
        ),
      ),
      ),
    );
  }

  Widget _tab(int i) {
    final selected = i == currentIndex;
    final color = selected ? AppColors.emerald : AppColors.inkA(0.45);
    return GestureDetector(
      behavior: HitTestBehavior.opaque,
      onTap: () => onTap(i),
      child: Column(
        mainAxisSize: MainAxisSize.min,
        children: [
          Stack(
            clipBehavior: Clip.none,
            children: [
              AnimatedScale(
                scale: selected ? 1.15 : 1.0,
                duration: const Duration(milliseconds: 200),
                curve: Curves.easeOutBack,
                child: Icon(items[i].icon, size: 20, color: color),
              ),
              if ((badges[i] ?? 0) > 0)
                Positioned(
                  top: -6,
                  right: -10,
                  child: Container(
                    constraints: const BoxConstraints(minWidth: 16),
                    height: 16,
                    padding: const EdgeInsets.symmetric(horizontal: 4),
                    alignment: Alignment.center,
                    decoration: BoxDecoration(
                      color: AppColors.plum,
                      borderRadius: BorderRadius.circular(99),
                      border: Border.all(color: Colors.white, width: 1.5),
                    ),
                    child: Text(badges[i]! > 99 ? '99+' : '${badges[i]}',
                        style: AppType.sans(
                            size: 9, weight: FontWeight.w700, color: Colors.white)),
                  ),
                ),
            ],
          ),
          const SizedBox(height: 4),
          Text(
            items[i].label,
            style: AppType.sans(
              size: 9.5,
              weight: selected ? FontWeight.w700 : FontWeight.w500,
              color: color,
            ),
          ),
        ],
      ),
    );
  }
}
