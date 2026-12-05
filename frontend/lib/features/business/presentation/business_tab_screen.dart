import 'package:material_ui/material_ui.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';

import '../../../core/network/api_client.dart';
import '../../../core/theme/app_colors.dart';
import '../../../core/theme/app_typography.dart';
import '../../../core/ui/messenger.dart';
import '../../../core/widgets/widgets.dart';
import '../../auth/auth_controller.dart';
import '../business_providers.dart';
import 'dashboard_screen.dart';

/// Business tab — the consumer CTA before the user owns a business, or the
/// owner dashboard once they do.
class BusinessTabScreen extends ConsumerWidget {
  const BusinessTabScreen({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final mine = ref.watch(myBusinessesProvider);
    final selectedId = ref.watch(selectedBusinessIdProvider);
    return mine.when(
      loading: () => const Scaffold(
        backgroundColor: AppColors.cream,
        body: Center(child: CircularProgressIndicator(color: AppColors.emerald)),
      ),
      // A customer account gets a 403 → still show the CTA to upsell.
      error: (_, __) => const _GrowCta(),
      data: (businesses) {
        if (businesses.isEmpty) return const _GrowCta();
        // The owner's pick, or the first business (also when the pick was deleted).
        final shown = businesses.firstWhere((b) => b.id == selectedId,
            orElse: () => businesses.first);
        return DashboardScreen(business: shown);
      },
    );
  }
}

class _GrowCta extends ConsumerStatefulWidget {
  const _GrowCta();

  @override
  ConsumerState<_GrowCta> createState() => _GrowCtaState();

  static const _benefits = [
    ('Get listed in minutes', 'Add your details, photos and hours — no approval wait.'),
    ('Reach nearby customers organically',
        'Show up in discovery feeds without paying for placement.'),
    ('Manage everything from your phone',
        'Offers, messages and insights, all in one dashboard.'),
  ];
}

class _GrowCtaState extends ConsumerState<_GrowCta> {
  bool _busy = false;

  /// A customer becomes a business owner first (the API refuses listings from
  /// customers), then the registration stepper opens.
  Future<void> _register() async {
    final user = ref.read(authControllerProvider).user;
    if (user != null && !user.isOwner) {
      setState(() => _busy = true);
      try {
        await ref.read(authControllerProvider.notifier).becomeOwner();
        // The list was loaded as a customer (a 403); load it again as an owner.
        ref.invalidate(myBusinessesProvider);
      } catch (e) {
        if (mounted) setState(() => _busy = false);
        showToast(describeApiError(e));
        return;
      }
      if (mounted) setState(() => _busy = false);
    }
    if (mounted) context.push('/register-business');
  }

  @override
  Widget build(BuildContext context) {
    const benefits = _GrowCta._benefits;
    return Scaffold(
      backgroundColor: AppColors.cream,
      body: ListView(
        padding: EdgeInsets.zero,
        children: [
          Container(
            padding: const EdgeInsets.fromLTRB(24, 64, 24, 40),
            decoration: const BoxDecoration(
              gradient: LinearGradient(
                begin: Alignment(-0.3, -1),
                end: Alignment(0.3, 1),
                colors: [AppColors.emerald, Color(0xFF123F34)],
              ),
            ),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text('FOR BUSINESS OWNERS',
                    style: AppType.mono(
                        size: 10.5,
                        color: AppColors.coral.withValues(alpha: 0.85),
                        letterSpacing: 1.6)),
                const SizedBox(height: 10),
                Text('Own a business?\nGet discovered.',
                    style: AppType.serif(
                        size: 32, color: Colors.white, height: 1.1)),
                const SizedBox(height: 12),
                Text(
                  'List on Khojlo and reach people looking for exactly what you offer — no ad spend required.',
                  style: AppType.sans(
                      size: 13.5,
                      height: 1.55,
                      color: AppColors.whiteA(0.8)),
                ),
                const SizedBox(height: 20),
                PrimaryButton(
                  label: 'Register your business',
                  tone: ButtonTone.gold,
                  expand: false,
                  loading: _busy,
                  onTap: _busy ? null : _register,
                ),
              ],
            ),
          ),
          Padding(
            padding: const EdgeInsets.fromLTRB(24, 26, 24, 140),
            child: Column(
              children: [
                for (var i = 0; i < benefits.length; i++)
                  Container(
                    padding: const EdgeInsets.symmetric(vertical: 16),
                    decoration: BoxDecoration(
                      border: i == 0
                          ? null
                          : Border(
                              top: BorderSide(
                                  color: AppColors.ink.withValues(alpha: 0.06))),
                    ),
                    child: Row(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        Container(
                          margin: const EdgeInsets.only(top: 6),
                          width: 8,
                          height: 8,
                          decoration: const BoxDecoration(
                              color: AppColors.gold, shape: BoxShape.circle),
                        ),
                        const SizedBox(width: 14),
                        Expanded(
                          child: Column(
                            crossAxisAlignment: CrossAxisAlignment.start,
                            children: [
                              Text(benefits[i].$1,
                                  style: AppType.sans(
                                      size: 14, weight: FontWeight.w700)),
                              const SizedBox(height: 3),
                              Text(benefits[i].$2,
                                  style: AppType.sans(
                                      size: 12.5,
                                      height: 1.5,
                                      color: AppColors.inkA(0.53))),
                            ],
                          ),
                        ),
                      ],
                    ),
                  ),
              ],
            ),
          ),
        ],
      ),
    );
  }
}
