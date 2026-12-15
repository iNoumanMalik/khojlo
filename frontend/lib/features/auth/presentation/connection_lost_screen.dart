import 'package:material_ui/material_ui.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../core/theme/app_colors.dart';
import '../../../core/theme/app_typography.dart';
import '../../../core/widgets/widgets.dart';
import '../auth_controller.dart';

/// Shown when the app starts with a saved session but can't reach the server
/// ([AuthStatus.offline]). The user stays signed in: "Try again" re-checks the session,
/// and "Sign out" is there so nobody is ever stuck on this screen.
class ConnectionLostScreen extends ConsumerWidget {
  const ConnectionLostScreen({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final auth = ref.watch(authControllerProvider);
    final controller = ref.read(authControllerProvider.notifier);
    return Scaffold(
      backgroundColor: AppColors.cream,
      body: SafeArea(
        child: Center(
          child: Padding(
            padding: const EdgeInsets.symmetric(horizontal: 32),
            child: ConstrainedBox(
              constraints: const BoxConstraints(maxWidth: 380),
              child: Column(
                mainAxisSize: MainAxisSize.min,
                children: [
                  Container(
                    width: 72,
                    height: 72,
                    decoration: BoxDecoration(
                      color: AppColors.emerald.withValues(alpha: 0.1),
                      shape: BoxShape.circle,
                    ),
                    child: const Icon(Icons.cloud_off_rounded,
                        size: 32, color: AppColors.emerald),
                  ),
                  const SizedBox(height: 22),
                  Text('Can’t reach Khojlo',
                      textAlign: TextAlign.center,
                      style: AppType.serif(size: 26)),
                  const SizedBox(height: 10),
                  Text(
                    'You’re still signed in. Check your connection, then try again.',
                    textAlign: TextAlign.center,
                    style: AppType.sans(
                        size: 13.5, height: 1.55, color: AppColors.inkA(0.6)),
                  ),
                  const SizedBox(height: 26),
                  PrimaryButton(
                    label: 'Try again',
                    tone: ButtonTone.emerald,
                    loading: auth.loading,
                    onTap: auth.loading ? null : controller.bootstrap,
                  ),
                  const SizedBox(height: 6),
                  TextButton(
                    onPressed: auth.loading ? null : controller.logout,
                    child: Text('Sign out',
                        style: AppType.sans(
                            size: 13,
                            weight: FontWeight.w600,
                            color: AppColors.inkA(0.6))),
                  ),
                ],
              ),
            ),
          ),
        ),
      ),
    );
  }
}
