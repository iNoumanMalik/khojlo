import 'package:material_ui/material_ui.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';

import '../../../core/activity/activity_repository.dart';
import '../../../core/activity/activity_tracker.dart';
import '../../../core/network/api_client.dart';
import '../../../core/theme/app_colors.dart';
import '../../../core/theme/app_typography.dart';
import '../../../core/widgets/widgets.dart';
import '../../auth/auth_controller.dart';
import '../../discovery/discovery_providers.dart';

/// Account › Your feed (Module 10, FR-34, SEC-11): turn the personalised feed
/// off, or clear the activity it learned from.
class FeedSettingsScreen extends ConsumerStatefulWidget {
  const FeedSettingsScreen({super.key});

  @override
  ConsumerState<FeedSettingsScreen> createState() => _FeedSettingsScreenState();
}

class _FeedSettingsScreenState extends ConsumerState<FeedSettingsScreen> {
  bool _busy = false;

  void _snack(String message) => ScaffoldMessenger.of(context)
    ..hideCurrentSnackBar()
    ..showSnackBar(SnackBar(content: Text(message)));

  Future<void> _setPersonalized(bool on) async {
    setState(() => _busy = true);
    try {
      await ref.read(authControllerProvider.notifier).setPersonalizedFeed(on);
      if (!on) ref.read(activityTrackerProvider).discard();
      ref.invalidate(feedProvider);
    } catch (e) {
      if (mounted) _snack(describeApiError(e));
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  Future<void> _clear() async {
    final sure = await showDialog<bool>(
      context: context,
      builder: (ctx) => AlertDialog(
        backgroundColor: AppColors.cream,
        title: Text('Clear activity history?', style: AppType.serif(size: 20)),
        content: Text(
          'Your feed forgets the places you opened, tapped, called, got directions to or '
          'shared. Saves, reviews, chats and places you hid stay.',
          style: AppType.sans(size: 13.5, color: AppColors.inkA(0.7)),
        ),
        actions: [
          TextButton(onPressed: () => Navigator.pop(ctx, false), child: const Text('Cancel')),
          TextButton(
            key: const Key('confirm-clear-activity'),
            onPressed: () => Navigator.pop(ctx, true),
            child: const Text('Clear'),
          ),
        ],
      ),
    );
    if (sure != true || !mounted) return;
    setState(() => _busy = true);
    try {
      ref.read(activityTrackerProvider).discard();
      await ref.read(activityRepositoryProvider).clear();
      ref.invalidate(feedProvider);
      if (mounted) _snack('Activity cleared. Your feed starts fresh.');
    } catch (e) {
      if (mounted) _snack(describeApiError(e));
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final on = ref.watch(authControllerProvider).user?.personalizedFeed ?? true;
    return Scaffold(
      backgroundColor: AppColors.cream,
      body: Column(
        children: [
          TopBar(title: 'Your feed', onBack: () => context.pop()),
          Expanded(
            child: ListView(
              padding: const EdgeInsets.fromLTRB(22, 0, 22, 40),
              children: [
                Text(
                  'Home learns from what you open, save, review and message, and from your '
                  'interests. Each card says why it’s there. New and less-known places always '
                  'keep a share of your feed.',
                  style: AppType.sans(size: 13, color: AppColors.inkA(0.6)),
                ),
                const SizedBox(height: 14),
                Padding(
                  padding: const EdgeInsets.symmetric(vertical: 14),
                  child: Row(
                    children: [
                      Expanded(
                        child: Column(
                          crossAxisAlignment: CrossAxisAlignment.start,
                          children: [
                            Text('Personalised feed',
                                style: AppType.sans(size: 14, weight: FontWeight.w600)),
                            const SizedBox(height: 2),
                            Text(
                              on
                                  ? 'On: your feed is ranked for you'
                                  : 'Off: everyone sees the same new, nearby and trending places',
                              style: AppType.sans(size: 12, color: AppColors.inkA(0.55)),
                            ),
                          ],
                        ),
                      ),
                      const SizedBox(width: 12),
                      Semantics(
                        toggled: on,
                        label: 'Personalised feed',
                        child: KhojloToggle(
                          key: const Key('personalised-feed-toggle'),
                          value: on,
                          onChanged: _busy ? null : _setPersonalized,
                        ),
                      ),
                    ],
                  ),
                ),
                const Hairline(),
                const SizedBox(height: 24),
                GhostButton(
                  key: const Key('clear-activity'),
                  label: 'Clear my activity',
                  icon: Icons.history_rounded,
                  tone: AppColors.plum,
                  onTap: _busy ? null : _clear,
                ),
                const SizedBox(height: 10),
                Text(
                  'Activity is kept for 90 days. To hide a place or see fewer of a kind of '
                  'place, tap ⋯ on any card in your feed.',
                  style: AppType.sans(size: 12, color: AppColors.inkA(0.5)),
                ),
              ],
            ),
          ),
        ],
      ),
    );
  }
}
