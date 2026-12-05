import 'package:material_ui/material_ui.dart';

import '../theme/app_colors.dart';
import '../theme/app_typography.dart';

/// The app's root ScaffoldMessenger, for banners raised outside a screen
/// (e.g. a push notification that arrives while the app is open).
final rootMessengerKey = GlobalKey<ScaffoldMessengerState>();

/// The router's root Navigator, for dialogs raised outside a screen (e.g. explaining
/// why Khojlo wants location before the system asks).
final rootNavigatorKey = GlobalKey<NavigatorState>();

/// A floating ink banner with an optional "Open" action.
void showInAppBanner(String title, String body, {VoidCallback? onOpen}) {
  rootMessengerKey.currentState
    ?..hideCurrentSnackBar()
    ..showSnackBar(SnackBar(
      behavior: SnackBarBehavior.floating,
      margin: const EdgeInsets.fromLTRB(16, 0, 16, 96),
      backgroundColor: AppColors.ink,
      duration: const Duration(seconds: 5),
      shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(14)),
      content: Column(
        mainAxisSize: MainAxisSize.min,
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Text(title, style: AppType.sans(size: 13.5, weight: FontWeight.w700, color: Colors.white)),
          if (body.isNotEmpty)
            Text(body,
                maxLines: 2,
                overflow: TextOverflow.ellipsis,
                style: AppType.sans(size: 12.5, color: AppColors.whiteA(0.8))),
        ],
      ),
      action: onOpen == null
          ? null
          : SnackBarAction(label: 'Open', textColor: AppColors.gold, onPressed: onOpen),
    ));
}

/// A short confirmation ("Offer saved") above the dock, from anywhere in the app.
void showToast(String message, {String? actionLabel, VoidCallback? onAction}) {
  final messenger = rootMessengerKey.currentState;
  if (messenger == null) return;
  messenger
    ..hideCurrentSnackBar()
    ..showSnackBar(SnackBar(
      behavior: SnackBarBehavior.floating,
      margin: const EdgeInsets.fromLTRB(16, 0, 16, 104),
      backgroundColor: AppColors.ink,
      duration: const Duration(seconds: 3),
      shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(14)),
      content: Row(children: [
        const Icon(Icons.check_circle_rounded, size: 18, color: AppColors.gold),
        const SizedBox(width: 10),
        Expanded(
            child: Text(message, style: AppType.sans(size: 13, color: Colors.white))),
      ]),
      action: actionLabel == null || onAction == null
          ? null
          : SnackBarAction(label: actionLabel, textColor: AppColors.gold, onPressed: onAction),
    ));
}
