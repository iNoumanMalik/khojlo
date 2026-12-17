import 'package:material_ui/material_ui.dart';

import '../theme/app_colors.dart';
import '../theme/app_typography.dart';

/// The app's root ScaffoldMessenger, for banners raised outside a screen
/// (e.g. a push notification that arrives while the app is open).
final rootMessengerKey = GlobalKey<ScaffoldMessengerState>();

/// The router's root Navigator, for dialogs raised outside a screen (e.g. explaining
/// why Khojlo wants location before the system asks).
final rootNavigatorKey = GlobalKey<NavigatorState>();

/// Tells someone, over whatever is on screen, that their account was just suspended or
/// banned and why. Shown once they're back on the sign-in screen.
Future<void> showAccountBlockedDialog(String message) async {
  // Let the router move to the sign-in screen first, so the dialog sits on top of it.
  await Future<void>.delayed(const Duration(milliseconds: 350));
  final context = rootNavigatorKey.currentContext;
  if (context == null || !context.mounted) return;
  await showDialog<void>(
    context: context,
    builder: (context) => AlertDialog(
      backgroundColor: AppColors.cream,
      icon: const Icon(Icons.block_rounded, color: AppColors.plum, size: 30),
      title: Text('You’ve been signed out',
          textAlign: TextAlign.center, style: AppType.sans(size: 18, weight: FontWeight.w700)),
      content: Text(message,
          style: AppType.sans(size: 14, height: 1.5, color: AppColors.inkA(0.75))),
      actions: [
        TextButton(onPressed: () => Navigator.of(context).pop(), child: const Text('OK')),
      ],
    ),
  );
}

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
