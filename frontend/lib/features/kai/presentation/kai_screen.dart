import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import 'package:material_ui/material_ui.dart';

import '../../../core/models/kai.dart';
import '../../../core/theme/app_colors.dart';
import '../../../core/theme/app_typography.dart';
import '../../../core/widgets/widgets.dart';
import '../kai_providers.dart';
import 'kai_widgets.dart';

const kaiMaxChars = 500;

const _generalChips = [
  'A quiet café open now',
  'Cheap eats under Rs 1,500',
  'What’s new this week?',
  'Places with an offer',
];

const _businessChips = [
  'What’s the price range?',
  'Is it open now?',
  'What do people say?',
  'Any offers right now?',
];

/// Kai (Module 7, FR-13): ask about places on Khojlo. [businessId] is set when opened from a
/// business page ("Ask Kai about this place"): the chat is then about that business first.
class KaiScreen extends ConsumerStatefulWidget {
  const KaiScreen({super.key, this.businessId, this.animateOrb = true});
  final int? businessId;
  final bool animateOrb;

  @override
  ConsumerState<KaiScreen> createState() => _KaiScreenState();
}

class _KaiScreenState extends ConsumerState<KaiScreen> {
  final _input = TextEditingController();
  final _scroll = ScrollController();

  KaiController get _controller => ref.read(kaiControllerProvider(widget.businessId).notifier);

  @override
  void dispose() {
    _input.dispose();
    _scroll.dispose();
    super.dispose();
  }

  Future<void> _send([String? preset]) async {
    final text = (preset ?? _input.text).trim();
    if (text.isEmpty) return;
    _input.clear();
    _toBottom();
    final ok = await _controller.send(text);
    if (!ok && mounted && _input.text.isEmpty) _input.text = text; // let them retry
    _toBottom();
  }

  void _toBottom() {
    WidgetsBinding.instance.addPostFrameCallback((_) {
      if (_scroll.hasClients) {
        _scroll.animateTo(_scroll.position.maxScrollExtent,
            duration: const Duration(milliseconds: 200), curve: Curves.easeOut);
      }
    });
  }

  Future<void> _confirmClear() async {
    final yes = await showDialog<bool>(
      context: context,
      builder: (ctx) => AlertDialog(
        title: const Text('Clear this chat?'),
        content: const Text('Your messages with Kai will be deleted.'),
        actions: [
          TextButton(onPressed: () => Navigator.pop(ctx, false), child: const Text('Cancel')),
          TextButton(onPressed: () => Navigator.pop(ctx, true), child: const Text('Clear')),
        ],
      ),
    );
    if (yes == true) await _controller.clear();
  }

  @override
  Widget build(BuildContext context) {
    final state = ref.watch(kaiControllerProvider(widget.businessId));
    final scoped = widget.businessId != null;
    ref.listen(kaiControllerProvider(widget.businessId), (prev, next) {
      if ((prev?.messages.length ?? 0) != next.messages.length) _toBottom();
    });
    return Scaffold(
      backgroundColor: AppColors.cream,
      body: Column(
        children: [
          TopBar(
            title: 'Kai',
            subtitle: scoped ? 'Asking about this place' : 'Your discovery assistant',
            onBack: () => context.pop(),
            trailing: state.messages.isEmpty
                ? null
                : GlassIconButton(
                    icon: Icons.delete_outline_rounded,
                    onTap: _confirmClear,
                  ),
          ),
          Expanded(child: _body(state, scoped)),
          if (state.error != null)
            _ErrorBanner(
                message: state.error!,
                onClose: _controller.dismissError,
                onRetry: state.messages.isEmpty && !state.sending ? _controller.load : null),
          _Composer(
            controller: _input,
            sending: state.sending,
            limited: state.limited,
            onSend: _send,
          ),
        ],
      ),
    );
  }

  Widget _body(KaiChatState state, bool scoped) {
    if (state.status == KaiLoad.loading && state.messages.isEmpty) {
      return const Center(child: CircularProgressIndicator());
    }
    final chips = scoped ? _businessChips : _generalChips;
    return ListView(
      controller: _scroll,
      padding: const EdgeInsets.fromLTRB(20, 8, 20, 20),
      children: [
        Center(child: KaiOrb(size: 72, animate: widget.animateOrb)),
        const SizedBox(height: 20),
        ChatBubble(
          glass: true,
          text: scoped
              ? 'Hi! Ask me about this place: prices, hours, offers or what people say.'
              : 'Hi! I can find places from real Khojlo listings. What are you looking for?',
        ),
        if (state.messages.isEmpty) ...[
          const SizedBox(height: 12),
          Wrap(
            spacing: 8,
            runSpacing: 8,
            children: [
              for (final c in chips)
                ActionChip(
                  label: Text(c, style: AppType.sans(size: 12.5)),
                  backgroundColor: AppColors.whiteA(0.8),
                  onPressed: state.sending ? null : () => _send(c),
                ),
            ],
          ),
        ],
        for (final m in state.messages) _MessageView(message: m, businessId: widget.businessId),
        if (state.sending) const _Thinking(),
      ],
    );
  }
}

class _MessageView extends ConsumerWidget {
  const _MessageView({required this.message, required this.businessId});
  final KaiMessage message;
  final int? businessId;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    if (message.isMine) {
      return Padding(
        padding: const EdgeInsets.only(top: 12),
        child: ChatBubble(text: message.text, isMe: true),
      );
    }
    return Padding(
      padding: const EdgeInsets.only(top: 12),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          ChatBubble(text: message.text, glass: true),
          for (final card in message.cards)
            Padding(
              padding: const EdgeInsets.only(top: 8),
              child: GlassSurface(
                radius: 18,
                padding: const EdgeInsets.symmetric(horizontal: 12),
                child: BusinessListRow(
                  business: card,
                  showDivider: false,
                  onTap: () => context.push('/business/${card.id}'),
                ),
              ),
            ),
          if (!message.isFallback && message.id > 0)
            Row(
              children: [
                _Thumb(
                  icon: Icons.thumb_up_alt_outlined,
                  activeIcon: Icons.thumb_up_alt_rounded,
                  active: message.feedback == 1,
                  label: 'Helpful',
                  onTap: () =>
                      ref.read(kaiControllerProvider(businessId).notifier).rate(message, 1),
                ),
                _Thumb(
                  icon: Icons.thumb_down_alt_outlined,
                  activeIcon: Icons.thumb_down_alt_rounded,
                  active: message.feedback == -1,
                  label: 'Not helpful',
                  onTap: () =>
                      ref.read(kaiControllerProvider(businessId).notifier).rate(message, -1),
                ),
              ],
            ),
        ],
      ),
    );
  }
}

class _Thumb extends StatelessWidget {
  const _Thumb({
    required this.icon,
    required this.activeIcon,
    required this.active,
    required this.label,
    required this.onTap,
  });
  final IconData icon;
  final IconData activeIcon;
  final bool active;
  final String label;
  final VoidCallback onTap;

  @override
  Widget build(BuildContext context) => IconButton(
        tooltip: label,
        visualDensity: VisualDensity.compact,
        iconSize: 18,
        color: active ? AppColors.emerald : AppColors.inkA(0.4),
        icon: Icon(active ? activeIcon : icon),
        onPressed: onTap,
      );
}

class _Thinking extends StatelessWidget {
  const _Thinking();

  @override
  Widget build(BuildContext context) => const Padding(
        padding: EdgeInsets.only(top: 12),
        child: Align(
          alignment: Alignment.centerLeft,
          child: Row(mainAxisSize: MainAxisSize.min, children: [
            KaiOrb(size: 22, animate: false),
            SizedBox(width: 10),
            Text('Kai is thinking…', key: Key('kai-thinking')),
          ]),
        ),
      );
}

class _ErrorBanner extends StatelessWidget {
  const _ErrorBanner({required this.message, required this.onClose, this.onRetry});
  final String message;
  final VoidCallback onClose;
  final VoidCallback? onRetry;

  @override
  Widget build(BuildContext context) => Container(
        key: const Key('kai-error'),
        margin: const EdgeInsets.fromLTRB(20, 0, 20, 8),
        padding: const EdgeInsets.fromLTRB(14, 10, 6, 10),
        decoration: BoxDecoration(
          color: AppColors.coral.withValues(alpha: 0.12),
          borderRadius: BorderRadius.circular(14),
        ),
        child: Row(children: [
          Expanded(child: Text(message, style: AppType.sans(size: 12.5))),
          if (onRetry != null) TextButton(onPressed: onRetry, child: const Text('Retry')),
          IconButton(
              iconSize: 18, onPressed: onClose, icon: const Icon(Icons.close_rounded)),
        ]),
      );
}

class _Composer extends StatelessWidget {
  const _Composer({
    required this.controller,
    required this.sending,
    required this.limited,
    required this.onSend,
  });
  final TextEditingController controller;
  final bool sending;
  final bool limited;
  final VoidCallback onSend;

  @override
  Widget build(BuildContext context) {
    return Padding(
      padding: EdgeInsets.fromLTRB(20, 8, 20, 20 + MediaQuery.of(context).padding.bottom),
      child: Row(
        children: [
          Expanded(
            child: GlassSurface(
              radius: 999,
              padding: const EdgeInsets.symmetric(horizontal: 18),
              child: TextField(
                key: const Key('kai-input'),
                controller: controller,
                enabled: !limited,
                maxLength: kaiMaxChars,
                maxLines: 1,
                textInputAction: TextInputAction.send,
                onSubmitted: (_) => onSend(),
                style: AppType.sans(size: 14),
                decoration: InputDecoration(
                  counterText: '',
                  border: InputBorder.none,
                  hintText: limited ? 'Kai’s limit reached for now' : 'Ask Kai…',
                ),
              ),
            ),
          ),
          const SizedBox(width: 10),
          GestureDetector(
            key: const Key('kai-send'),
            onTap: sending || limited ? null : onSend,
            child: Container(
              width: 48,
              height: 48,
              decoration: BoxDecoration(
                  color: sending || limited ? AppColors.inkA(0.3) : AppColors.ink,
                  shape: BoxShape.circle),
              child: const Icon(Icons.arrow_upward_rounded, color: Colors.white),
            ),
          ),
        ],
      ),
    );
  }
}
