import 'package:flutter/services.dart';
import 'package:material_ui/material_ui.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';

import '../../../core/models/business.dart';
import '../../../core/network/api_client.dart';
import '../../../core/theme/app_colors.dart';
import '../../../core/theme/app_typography.dart';
import '../../../core/widgets/widgets.dart';
import '../../discovery/discovery_providers.dart';
import '../business_providers.dart';
import '../data/business_repository.dart';
import 'widgets/owner_screen_states.dart';

typedef ServiceDraft = ({String name, int? amount});

/// Owner screen: services and prices (dashboard → "Services & prices"). B15: before this,
/// services could only be added while registering.
class EditServicesScreen extends ConsumerWidget {
  const EditServicesScreen({super.key, required this.businessId});
  final int businessId;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final async = ref.watch(ownerBusinessDetailProvider(businessId));
    return Scaffold(
      backgroundColor: AppColors.cream,
      body: async.when(
        loading: () => const OwnerFormSkeleton(title: 'Services & prices'),
        error: (e, _) => OwnerLoadError(
          title: 'Services & prices',
          message: describeApiError(e),
          onRetry: () => ref.invalidate(ownerBusinessDetailProvider(businessId)),
        ),
        data: (b) => _ServicesForm(business: b),
      ),
    );
  }
}

class _ServicesForm extends ConsumerStatefulWidget {
  const _ServicesForm({required this.business});
  final BusinessDetail business;

  @override
  ConsumerState<_ServicesForm> createState() => _ServicesFormState();
}

class _ServicesFormState extends ConsumerState<_ServicesForm> {
  late final List<ServiceDraft> _services = [
    for (final s in widget.business.services) (name: s.name, amount: s.priceAmount),
  ];
  final _name = TextEditingController();
  final _amount = TextEditingController();
  bool _saving = false;
  String? _error;

  static const max = 50;

  @override
  void dispose() {
    _name.dispose();
    _amount.dispose();
    super.dispose();
  }

  void _add() {
    final name = _name.text.trim();
    if (name.isEmpty || _services.length >= max) return;
    setState(() {
      _services.add((name: name, amount: int.tryParse(_amount.text.trim())));
      _name.clear();
      _amount.clear();
    });
  }

  Future<void> _save() async {
    if (_name.text.trim().isNotEmpty) _add(); // typed but not added yet
    setState(() {
      _saving = true;
      _error = null;
    });
    final id = widget.business.id;
    try {
      await ref.read(businessRepositoryProvider).replaceServices(id, _services);
      ref.invalidate(ownerBusinessDetailProvider(id));
      ref.invalidate(businessDetailProvider(id));
      ref.invalidate(myBusinessesProvider);
      if (!mounted) return;
      ScaffoldMessenger.of(context).showSnackBar(
        SnackBar(
          behavior: SnackBarBehavior.floating,
          backgroundColor: AppColors.ink,
          content:
              Text('Services saved', style: AppType.sans(size: 13, color: Colors.white)),
        ),
      );
      context.pop();
    } catch (e) {
      if (mounted) setState(() => _error = describeApiError(e));
    } finally {
      if (mounted) setState(() => _saving = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    return Column(
      children: [
        TopBar(
          title: 'Services & prices',
          subtitle: widget.business.name,
          onBack: () => context.pop(),
        ),
        Expanded(
          child: ListView(
            padding: const EdgeInsets.fromLTRB(22, 0, 22, 24),
            children: [
              Text(
                'Shoppers see these on your page, can search for them, and can compare '
                'your prices with other places.',
                style: AppType.sans(size: 13, height: 1.5, color: AppColors.inkA(0.55)),
              ),
              const SizedBox(height: 18),
              Row(
                crossAxisAlignment: CrossAxisAlignment.end,
                children: [
                  Expanded(
                    flex: 3,
                    child: AppField(label: 'Service', controller: _name, hint: 'e.g. Pour over'),
                  ),
                  const SizedBox(width: 10),
                  Expanded(
                    flex: 2,
                    child: AppField(
                      label: 'Price',
                      controller: _amount,
                      hint: '650',
                      prefixText: 'Rs ',
                      keyboardType: TextInputType.number,
                      inputFormatters: [
                        FilteringTextInputFormatter.digitsOnly,
                        LengthLimitingTextInputFormatter(7),
                      ],
                    ),
                  ),
                  const SizedBox(width: 10),
                  GlassIconButton(icon: Icons.add_rounded, onTap: _add),
                ],
              ),
              const SizedBox(height: 16),
              if (_services.isEmpty)
                Text('No services yet. Add a few signature ones with their price.',
                    style: AppType.sans(size: 13, color: AppColors.inkA(0.55))),
              for (var i = 0; i < _services.length; i++)
                Padding(
                  key: ValueKey('service-$i-${_services[i].name}'),
                  padding: const EdgeInsets.only(bottom: 8),
                  child: Row(
                    children: [
                      const Icon(Icons.check_circle, size: 18, color: AppColors.emerald),
                      const SizedBox(width: 8),
                      Expanded(
                          child: Text(_services[i].name, style: AppType.sans(size: 14))),
                      if (_services[i].amount != null)
                        Text(formatRupees(_services[i].amount!),
                            style: AppType.mono(size: 12, color: AppColors.inkA(0.6))),
                      IconButton(
                        visualDensity: VisualDensity.compact,
                        tooltip: 'Remove ${_services[i].name}',
                        icon: Icon(Icons.close_rounded, size: 16, color: AppColors.inkA(0.45)),
                        onPressed: () => setState(() => _services.removeAt(i)),
                      ),
                    ],
                  ),
                ),
            ],
          ),
        ),
        if (_error != null)
          Padding(
            padding: const EdgeInsets.fromLTRB(22, 0, 22, 8),
            child: Text(_error!, style: AppType.sans(size: 12.5, color: AppColors.plum)),
          ),
        SafeArea(
          top: false,
          child: Padding(
            padding: const EdgeInsets.fromLTRB(22, 4, 22, 20),
            child: PrimaryButton(
              label: 'Save services',
              tone: ButtonTone.emerald,
              loading: _saving,
              onTap: _save,
            ),
          ),
        ),
      ],
    );
  }
}
