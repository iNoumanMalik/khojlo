import 'package:material_ui/material_ui.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';

import '../../../core/models/notification.dart';
import '../../../core/network/api_client.dart';
import '../../../core/router/app_router.dart';
import '../../../core/theme/app_colors.dart';
import '../../../core/theme/app_typography.dart';
import '../../../core/widgets/widgets.dart';
import '../data/notifications_repository.dart';
import '../notifications_providers.dart';

/// One notice and the case behind it.
final noticeProvider = FutureProvider.autoDispose.family<NoticeDetail, int>((ref, id) async {
  final notice = await ref.watch(notificationsRepositoryProvider).notice(id);
  ref.read(unreadNotificationsProvider.notifier).refresh(); // opening it read it
  return notice;
});

/// A moderation notice: a warning, removed content, a suspension or a report's outcome.
/// It shows the actual case (what was acted on, the words involved, the reason and the
/// moderator's note), not only the Community Guidelines.
class NoticeScreen extends ConsumerWidget {
  const NoticeScreen({super.key, required this.id});
  final int id;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final async = ref.watch(noticeProvider(id));
    return Scaffold(
      backgroundColor: AppColors.cream,
      body: Column(children: [
        TopBar(
          title: 'Notice',
          subtitle: 'From Khojlo’s moderators',
          onBack: () => context.canPop() ? context.pop() : context.go('/home'),
        ),
        Expanded(
          child: async.when(
            loading: () => const Center(child: CircularProgressIndicator()),
            error: (e, _) => Center(
              child: Padding(
                padding: const EdgeInsets.all(32),
                child: Column(mainAxisSize: MainAxisSize.min, children: [
                  Text(describeApiError(e),
                      textAlign: TextAlign.center,
                      style: AppType.sans(size: 14, color: AppColors.inkA(0.7))),
                  const SizedBox(height: 16),
                  GhostButton(
                      label: 'Try again',
                      expand: false,
                      onTap: () => ref.invalidate(noticeProvider(id))),
                ]),
              ),
            ),
            data: (notice) => _NoticeBody(notice: notice),
          ),
        ),
      ]),
    );
  }
}

class _NoticeBody extends StatelessWidget {
  const _NoticeBody({required this.notice});
  final NoticeDetail notice;

  @override
  Widget build(BuildContext context) {
    final n = notice.notification;
    final d = notice.details ?? NoticeDetails(outcome: n.body, link: n.route);
    final t = n.createdAt.toLocal();
    final when = '${t.day} ${_months[t.month - 1]} ${t.year}';
    final link = d.link.startsWith('/notices/') ? '' : d.link;
    return ListView(
      padding: const EdgeInsets.fromLTRB(22, 0, 22, 48),
      children: [
        Center(
          child: ConstrainedBox(
            constraints: const BoxConstraints(maxWidth: 720),
            child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
              Text(n.title, style: AppType.serif(size: 26)),
              const SizedBox(height: 4),
              Text(when, style: AppType.sans(size: 12.5, color: AppColors.inkA(0.5))),
              const SizedBox(height: 18),
              if (d.what.isNotEmpty) _Section(label: 'ABOUT', child: _Text(d.what)),
              if (d.excerpt.isNotEmpty)
                _Section(
                  label: 'WHAT IT SAID',
                  child: Container(
                    width: double.infinity,
                    padding: const EdgeInsets.all(14),
                    decoration: BoxDecoration(
                      color: AppColors.whiteA(0.75),
                      borderRadius: BorderRadius.circular(14),
                      border: Border(left: BorderSide(color: AppColors.inkA(0.2), width: 3)),
                    ),
                    child: Text('“${d.excerpt}”',
                        style: AppType.sans(
                            size: 13.5, height: 1.5, color: AppColors.inkA(0.75))),
                  ),
                ),
              if (d.reason.isNotEmpty)
                _Section(
                  label: 'REASON',
                  child: Row(children: [
                    const Icon(Icons.gavel_rounded, size: 18, color: AppColors.ink),
                    const SizedBox(width: 8),
                    Expanded(child: _Text(d.reason, strong: true)),
                  ]),
                ),
              if (d.note.isNotEmpty)
                _Section(
                  label: 'NOTE FROM THE MODERATOR',
                  child: Container(
                    width: double.infinity,
                    padding: const EdgeInsets.all(14),
                    decoration: BoxDecoration(
                      color: AppColors.gold.withValues(alpha: 0.12),
                      borderRadius: BorderRadius.circular(14),
                    ),
                    child: _Text(d.note),
                  ),
                ),
              if (d.outcome.isNotEmpty) _Section(label: 'WHAT HAPPENS NOW', child: _Text(d.outcome)),
              if (d.nextSteps.isNotEmpty)
                _Section(label: 'WHAT YOU CAN DO', child: _Text(d.nextSteps)),
              const SizedBox(height: 8),
              if (link.isNotEmpty) ...[
                PrimaryButton(
                  label: d.linkLabel.isEmpty ? 'Open' : d.linkLabel,
                  onTap: () => openAppRoute(GoRouter.of(context), link),
                ),
                const SizedBox(height: 10),
              ],
              GhostButton(
                label: 'Community Guidelines',
                icon: Icons.menu_book_outlined,
                onTap: () => context.push('/guidelines'),
              ),
            ]),
          ),
        ),
      ],
    );
  }

  static const _months = [
    'Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec' //
  ];
}

class _Section extends StatelessWidget {
  const _Section({required this.label, required this.child});
  final String label;
  final Widget child;

  @override
  Widget build(BuildContext context) => Padding(
        padding: const EdgeInsets.only(bottom: 18),
        child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
          Text(label, style: AppType.label()),
          const SizedBox(height: 8),
          child,
        ]),
      );
}

class _Text extends StatelessWidget {
  const _Text(this.text, {this.strong = false});
  final String text;
  final bool strong;

  @override
  Widget build(BuildContext context) => Text(text,
      style: AppType.sans(
          size: 14,
          height: 1.55,
          weight: strong ? FontWeight.w700 : FontWeight.w400,
          color: AppColors.inkA(strong ? 0.9 : 0.75)));
}
