import 'package:material_ui/material_ui.dart';
import 'package:flutter/services.dart';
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
import 'widgets/business_form_fields.dart';
import 'widgets/photo_manager.dart';

class RegistrationStepper extends ConsumerStatefulWidget {
  const RegistrationStepper({super.key});

  @override
  ConsumerState<RegistrationStepper> createState() =>
      _RegistrationStepperState();
}

class _RegistrationStepperState extends ConsumerState<RegistrationStepper> {
  final _draft = BusinessDraft();
  int _step = 0;
  bool _publishing = false;
  bool _done = false;
  String? _error;
  Category? _category;
  bool _photosUploading = false;

  /// Once the owner picks a colour, choosing a category stops overriding it.
  bool _tonePicked = false;

  final _name = TextEditingController();
  final _tagline = TextEditingController();
  final _description = TextEditingController();
  final _address = TextEditingController();
  final _serviceName = TextEditingController();
  final _serviceAmount = TextEditingController();
  final _priceMin = TextEditingController();
  final _priceMax = TextEditingController();
  final _custom = TextEditingController();
  final _phone = TextEditingController();

  static const _steps = [
    'Name', 'Category', 'Location', 'Photos', 'About', 'Hours', 'Services', 'Review',
  ];

  @override
  void dispose() {
    for (final c in [
      _name, _tagline, _description, _address, _serviceName, _serviceAmount,
      _priceMin, _priceMax, _custom, _phone,
    ]) {
      c.dispose();
    }
    super.dispose();
  }

  String? get _priceError => PriceRangeFields.validate(
      PriceRangeFields.parse(_priceMin), PriceRangeFields.parse(_priceMax));

  bool get _canAdvance => switch (_step) {
        0 => _name.text.trim().isNotEmpty,
        1 => _draft.categoryId != null &&
            CategoryPicker.customError(_category, _custom.text) == null,
        2 => PhoneField.validate(_phone.text) == null,
        3 => !_photosUploading,
        4 => _priceError == null,
        _ => true,
      };

  void _next() {
    if (_step < _steps.length - 1) {
      setState(() => _step++);
    } else {
      _publish();
    }
  }

  Future<void> _publish() async {
    setState(() {
      _publishing = true;
      _error = null;
    });
    _draft
      ..name = _name.text.trim()
      ..tagline = _tagline.text.trim()
      ..description = _description.text.trim()
      ..address = _address.text.trim()
      ..phone = PhoneField.value(_phone)
      ..customCategory = (_category?.isOther ?? false) ? _custom.text.trim() : null
      ..priceMin = PriceRangeFields.parse(_priceMin)
      ..priceMax = PriceRangeFields.parse(_priceMax);
    try {
      await ref.read(businessRepositoryProvider).create(_draft);
      ref.invalidate(myBusinessesProvider);
      ref.invalidate(feedProvider);
      ref.invalidate(categoriesProvider);
      if (mounted) setState(() => _done = true);
    } catch (e) {
      if (mounted) {
        setState(() => _error = describeApiError(e));
      }
    } finally {
      if (mounted) setState(() => _publishing = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    if (_done) return _CompletionScreen(name: _draft.name);
    return Scaffold(
      backgroundColor: AppColors.cream,
      body: SafeArea(
        child: Column(
          children: [
            _progress(),
            Expanded(
              child: SingleChildScrollView(
                padding: const EdgeInsets.symmetric(horizontal: 24),
                child: AnimatedSwitcher(
                  duration: const Duration(milliseconds: 250),
                  child: KeyedSubtree(
                    key: ValueKey(_step),
                    child: _stepBody(),
                  ),
                ),
              ),
            ),
            if (_error != null)
              Padding(
                padding: const EdgeInsets.fromLTRB(24, 0, 24, 8),
                child: Text(_error!,
                    style: AppType.sans(size: 12.5, color: AppColors.plum)),
              ),
            Padding(
              padding: const EdgeInsets.fromLTRB(24, 8, 24, 24),
              child: PrimaryButton(
                label: _step == _steps.length - 1 ? 'Publish business' : 'Continue',
                tone: ButtonTone.emerald,
                loading: _publishing,
                onTap: _canAdvance ? _next : null,
              ),
            ),
          ],
        ),
      ),
    );
  }

  Widget _progress() {
    return Padding(
      padding: const EdgeInsets.fromLTRB(24, 16, 24, 8),
      child: Row(
        children: [
          GlassIconButton(
            icon: Icons.chevron_left_rounded,
            size: 38,
            onTap: () => _step == 0
                ? context.pop()
                : setState(() => _step--),
          ),
          const SizedBox(width: 14),
          Expanded(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text('STEP ${_step + 1} OF ${_steps.length} · ${_steps[_step].toUpperCase()}',
                    style: AppType.label()),
                const SizedBox(height: 8),
                ClipRRect(
                  borderRadius: BorderRadius.circular(3),
                  child: LinearProgressIndicator(
                    value: (_step + 1) / _steps.length,
                    minHeight: 6,
                    backgroundColor: AppColors.ink.withValues(alpha: 0.08),
                    valueColor:
                        const AlwaysStoppedAnimation(AppColors.emerald),
                  ),
                ),
              ],
            ),
          ),
        ],
      ),
    );
  }

  Widget _stepBody() {
    return switch (_step) {
      0 => _nameStep(),
      1 => _categoryStep(),
      2 => _locationStep(),
      3 => _photosStep(),
      4 => _aboutStep(),
      5 => _hoursStep(),
      6 => _servicesStep(),
      _ => _reviewStep(),
    };
  }

  Widget _heading(String eyebrow, String title, String sub) => Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          const SizedBox(height: 12),
          Text(eyebrow, style: AppType.label()),
          const SizedBox(height: 12),
          Text(title, style: AppType.serif(size: 30, height: 1.1)),
          const SizedBox(height: 8),
          Text(sub,
              style: AppType.sans(
                  size: 13.5, height: 1.5, color: AppColors.inkA(0.53))),
          const SizedBox(height: 24),
        ],
      );

  Widget _nameStep() => Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          _heading('LET’S START', 'What’s your\nbusiness called?',
              'This is how people will find you on Khojlo.'),
          AppField(
              label: 'Business name',
              controller: _name,
              hint: 'e.g. Brew & Bloom',
              onChanged: (_) => setState(() {})),
          const SizedBox(height: 24),
          Text('PICK A COLOR', style: AppType.label()),
          const SizedBox(height: 4),
          Text('Your cards use it until you add photos.',
              style: AppType.sans(size: 12.5, color: AppColors.inkA(0.5))),
          const SizedBox(height: 12),
          TonePicker(
            value: _draft.tone,
            onChanged: (t) => setState(() {
              _draft.tone = t;
              _tonePicked = true;
            }),
          ),
        ],
      );

  Widget _categoryStep() {
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        _heading('CATEGORY', 'What kind of\nbusiness is it?',
            'We’ll show you in the right discovery sections. Nothing fits? Pick “Other” and describe it.'),
        CategoryPicker(
          selectedId: _draft.categoryId,
          customController: _custom,
          onCustomChanged: () => setState(() {}),
          onSelected: (c) => setState(() {
            _category = c;
            _draft.categoryId = c.id;
            if (!_tonePicked) _draft.tone = c.tone;
          }),
        ),
      ],
    );
  }

  Widget _locationStep() => Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          _heading('LOCATION & CONTACT', 'Where can\npeople find you?',
              'An address helps us place you on the map and nearby feeds. A phone number lets people call you from your page.'),
          AppField(
              label: 'Address',
              controller: _address,
              hint: 'Street, area, city'),
          const SizedBox(height: 16),
          PhoneField(controller: _phone, onChanged: () => setState(() {})),
          const SizedBox(height: 16),
          LocationPinField(
            address: _address,
            latitude: _draft.latitude,
            longitude: _draft.longitude,
            onChanged: (lat, lng) => setState(() {
              _draft.latitude = lat;
              _draft.longitude = lng;
            }),
          ),
        ],
      );

  Widget _photosStep() => Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          _heading('PHOTOS', 'Show people\nwhat it’s like.',
              'A cover for your cards and up to ${maxBusinessPhotos - 1} more for your page. No photos yet? Your colour stands in, and you can add them later.'),
          PhotoManager(
            initial: _draft.photos,
            tone: _draft.tone,
            onChanged: (photos, uploading) => setState(() {
              _draft.photos = photos;
              _photosUploading = uploading;
            }),
          ),
          const SizedBox(height: 12),
        ],
      );

  Widget _aboutStep() => Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          _heading('THE PITCH', 'Tell people\nwhy they’ll love it.',
              'A short tagline and a description go a long way.'),
          AppField(
              label: 'Tagline',
              controller: _tagline,
              hint: 'Specialty coffee & a wall of plants'),
          const SizedBox(height: 16),
          AppField(
              label: 'Description',
              controller: _description,
              hint: 'What makes you special?',
              maxLines: 4),
          const SizedBox(height: 16),
          Text('PRICE LEVEL', style: AppType.label()),
          const SizedBox(height: 10),
          PriceTierSelector(
            value: _draft.priceLevel,
            onChanged: (p) => setState(() => _draft.priceLevel = p),
          ),
          const SizedBox(height: 20),
          Text('TYPICAL PRICES · OPTIONAL', style: AppType.label()),
          const SizedBox(height: 4),
          Text('What does a visit usually cost? Shoppers can filter and compare by this.',
              style: AppType.sans(size: 12.5, color: AppColors.inkA(0.5))),
          const SizedBox(height: 12),
          PriceRangeFields(
            minController: _priceMin,
            maxController: _priceMax,
            onChanged: () => setState(() {}),
            error: _priceError,
          ),
          const SizedBox(height: 24),
          OpeningFields(
            openedOn: _draft.openedOn,
            isBranch: _draft.isBranch,
            onOpenedOn: (d) => setState(() => _draft.openedOn = d),
            onBranch: (v) => setState(() => _draft.isBranch = v),
          ),
          const SizedBox(height: 12),
        ],
      );

  Widget _hoursStep() => Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          _heading('OPENING HOURS', 'When are\nyou open?',
              'Shoppers can filter for places that are open right now.'),
          Row(
            children: [
              Expanded(
                child: Text('List my opening hours',
                    style: AppType.sans(size: 14, weight: FontWeight.w600)),
              ),
              KhojloToggle(
                value: _draft.includeHours,
                onChanged: (v) => setState(() => _draft.includeHours = v),
              ),
            ],
          ),
          const SizedBox(height: 12),
          if (_draft.includeHours)
            HoursEditor(
              hours: _draft.hours,
              onChanged: (h) => setState(() => _draft.hours = h),
            )
          else
            Text('No problem. You can add them later from your dashboard.',
                style: AppType.sans(size: 13, color: AppColors.inkA(0.55))),
        ],
      );

  void _addService() {
    final name = _serviceName.text.trim();
    if (name.isEmpty) return;
    setState(() {
      _draft.services.add((name: name, amount: int.tryParse(_serviceAmount.text.trim())));
      _serviceName.clear();
      _serviceAmount.clear();
    });
  }

  Widget _servicesStep() => Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          _heading('SERVICES', 'What do you\noffer?',
              'Optional — add a few signature services or items with their price.'),
          Row(
            crossAxisAlignment: CrossAxisAlignment.end,
            children: [
              Expanded(
                flex: 3,
                child: AppField(
                    label: 'Service', controller: _serviceName, hint: 'e.g. Pour over'),
              ),
              const SizedBox(width: 10),
              Expanded(
                flex: 2,
                child: AppField(
                  label: 'Price',
                  controller: _serviceAmount,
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
              GlassIconButton(icon: Icons.add_rounded, onTap: _addService),
            ],
          ),
          const SizedBox(height: 16),
          for (var i = 0; i < _draft.services.length; i++)
            Padding(
              padding: const EdgeInsets.only(bottom: 8),
              child: Row(
                children: [
                  const Icon(Icons.check_circle, size: 18, color: AppColors.emerald),
                  const SizedBox(width: 8),
                  Expanded(
                    child: Text(_draft.services[i].name, style: AppType.sans(size: 14)),
                  ),
                  if (_draft.services[i].amount != null)
                    Text(formatRupees(_draft.services[i].amount!),
                        style: AppType.mono(size: 12, color: AppColors.inkA(0.6))),
                  IconButton(
                    visualDensity: VisualDensity.compact,
                    tooltip: 'Remove',
                    icon: Icon(Icons.close_rounded, size: 16, color: AppColors.inkA(0.45)),
                    onPressed: () => setState(() => _draft.services.removeAt(i)),
                  ),
                ],
              ),
            ),
        ],
      );

  Widget _reviewStep() => Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          _heading('ALMOST THERE', 'Review &\npublish.',
              'Here’s how your listing looks. You can edit anytime.'),
          _reviewCard(),
        ],
      );

  Widget _reviewCard() {
    final preview = BusinessCard(
      id: 0,
      name: _name.text.trim().isEmpty ? 'Your business' : _name.text.trim(),
      tagline: _tagline.text.trim(),
      tone: _draft.tone,
      address: _address.text.trim(),
      priceLevel: _draft.priceLevel,
      rating: 0,
      reviewCount: 0,
      saveCount: 0,
      isVerified: false,
    );
    return GlassSurface(
      radius: 24,
      opacity: 0.8,
      padding: const EdgeInsets.all(16),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          ImageTile(
              height: 150, tone: _draft.tone, radius: 16, photo: _draft.photos.firstOrNull),
          const SizedBox(height: 12),
          Text(preview.name, style: AppType.serif(size: 20)),
          if (preview.tagline.isNotEmpty) ...[
            const SizedBox(height: 4),
            Text(preview.tagline,
                style: AppType.sans(size: 13, color: AppColors.inkA(0.6))),
          ],
          const SizedBox(height: 10),
          Text(
            [
              if (_category != null)
                _category!.isOther && _custom.text.trim().isNotEmpty
                    ? _custom.text.trim()
                    : _category!.name,
              preview.priceLevel,
              priceRangeLabel(PriceRangeFields.parse(_priceMin),
                  PriceRangeFields.parse(_priceMax)),
              if (_draft.services.isNotEmpty)
                '${_draft.services.length} service${_draft.services.length == 1 ? '' : 's'}',
              if (preview.address.isNotEmpty) preview.address,
            ].where((part) => part.isNotEmpty).join(' · '),
            style: AppType.mono(size: 11, color: AppColors.inkA(0.53)),
          ),
          const SizedBox(height: 8),
          Wrap(
            spacing: 8,
            runSpacing: 6,
            children: [
              KhojloBadge(
                label: _draft.includeHours ? 'Opening hours set' : 'No opening hours',
                tone: _draft.includeHours ? BadgeTone.emerald : BadgeTone.ink,
              ),
              KhojloBadge(
                label: _draft.latitude != null ? 'Location pinned' : 'No map pin',
                tone: _draft.latitude != null ? BadgeTone.emerald : BadgeTone.ink,
              ),
              KhojloBadge(
                label: switch (_draft.photos.length) {
                  0 => 'No photos yet',
                  1 => '1 photo',
                  final n => '$n photos',
                },
                tone: _draft.photos.isEmpty ? BadgeTone.ink : BadgeTone.emerald,
              ),
              KhojloBadge(
                label: PhoneField.value(_phone) != null ? 'Phone added' : 'No phone',
                tone: PhoneField.value(_phone) != null ? BadgeTone.emerald : BadgeTone.ink,
              ),
            ],
          ),
        ],
      ),
    );
  }
}

class _CompletionScreen extends StatelessWidget {
  const _CompletionScreen({required this.name});
  final String name;

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      backgroundColor: AppColors.cream,
      body: Stack(
        children: [
          const Positioned.fill(child: MeshBackground()),
          SafeArea(
            child: Padding(
              padding: const EdgeInsets.all(28),
              child: Column(
                mainAxisAlignment: MainAxisAlignment.center,
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Container(
                    width: 72,
                    height: 72,
                    decoration: const BoxDecoration(
                        color: AppColors.emerald, shape: BoxShape.circle),
                    child: const Icon(Icons.check_rounded,
                        color: Colors.white, size: 40),
                  ),
                  const SizedBox(height: 24),
                  Text('You’re live!', style: AppType.serif(size: 36)),
                  const SizedBox(height: 10),
                  Text(
                    '$name is now on Khojlo and can start appearing in discovery feeds. Manage everything from your dashboard.',
                    style: AppType.sans(
                        size: 14, height: 1.55, color: AppColors.inkA(0.6)),
                  ),
                  const SizedBox(height: 28),
                  PrimaryButton(
                    label: 'Go to dashboard',
                    tone: ButtonTone.emerald,
                    onTap: () => context.go('/business'),
                  ),
                ],
              ),
            ),
          ),
        ],
      ),
    );
  }
}
