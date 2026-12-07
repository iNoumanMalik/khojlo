import 'package:dio/dio.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../core/location/location_service.dart';
import '../../core/models/kai.dart';
import '../../core/network/api_client.dart';
import 'data/kai_repository.dart';

enum KaiLoad { loading, ready }

/// What Kai's chat shows. [error] is a friendly line for the banner; [limited] is true when
/// the server said "too many messages" so the composer can say so.
class KaiChatState {
  const KaiChatState({
    this.messages = const [],
    this.conversationId,
    this.status = KaiLoad.loading,
    this.sending = false,
    this.error,
    this.limited = false,
  });

  final List<KaiMessage> messages;
  final int? conversationId;
  final KaiLoad status;
  final bool sending;
  final String? error;
  final bool limited;

  KaiChatState copyWith({
    List<KaiMessage>? messages,
    int? conversationId,
    bool clearConversation = false,
    KaiLoad? status,
    bool? sending,
    String? error,
    bool clearError = false,
    bool? limited,
  }) =>
      KaiChatState(
        messages: messages ?? this.messages,
        conversationId: clearConversation ? null : (conversationId ?? this.conversationId),
        status: status ?? this.status,
        sending: sending ?? this.sending,
        error: clearError ? null : (error ?? this.error),
        limited: limited ?? this.limited,
      );
}

/// Kai needs the internet (SRS OE-7): say so plainly instead of "is the backend running?".
String describeKaiError(Object error) {
  if (error is DioException) {
    switch (error.type) {
      case DioExceptionType.connectionError:
      case DioExceptionType.connectionTimeout:
        return 'Kai needs an internet connection. Check yours and try again.';
      case DioExceptionType.receiveTimeout:
      case DioExceptionType.sendTimeout:
        return 'Kai took too long to answer. Please try again.';
      default:
        break;
    }
    // A server crash has no friendly "detail": never show Dio's technical text to people.
    final code = error.response?.statusCode ?? 0;
    final data = error.response?.data;
    final hasDetail = data is Map && data['detail'] is String;
    if (code >= 500 && !hasDetail) return 'Kai ran into a problem. Please try again in a moment.';
  }
  return describeApiError(error);
}

/// One chat per scope: `null` is general Kai, an id is "Ask Kai about this place".
class KaiController extends StateNotifier<KaiChatState> {
  KaiController(this._ref, this.businessId) : super(const KaiChatState()) {
    load();
  }

  final Ref _ref;
  final int? businessId;
  int _tempId = 0;

  KaiRepository get _repo => _ref.read(kaiRepositoryProvider);

  Future<void> load() async {
    state = state.copyWith(status: KaiLoad.loading, clearError: true);
    try {
      final chat = await _repo.latest(businessId: businessId);
      if (!mounted) return;
      state = KaiChatState(
          messages: chat.messages, conversationId: chat.id, status: KaiLoad.ready);
    } catch (e) {
      if (!mounted) return;
      state = state.copyWith(status: KaiLoad.ready, error: describeKaiError(e));
    }
  }

  /// Sends a question. Returns false when it failed, so the screen can put the text back.
  Future<bool> send(String text) async {
    final question = text.trim();
    if (question.isEmpty || state.sending) return false;
    final mine = KaiMessage(id: --_tempId, isMine: true, text: question);
    state = state.copyWith(
        messages: [...state.messages, mine], sending: true, clearError: true, limited: false);
    final fix = _ref.read(locationControllerProvider).fix;
    try {
      final reply = await _repo.ask(
        question,
        conversationId: state.conversationId,
        businessId: businessId,
        lat: fix?.latitude,
        lng: fix?.longitude,
      );
      if (!mounted) return true;
      state = state.copyWith(
        messages: [...state.messages, reply.message],
        conversationId: reply.conversationId,
        sending: false,
      );
      return true;
    } catch (e) {
      if (!mounted) return false;
      final status = e is DioException ? e.response?.statusCode : null;
      state = state.copyWith(
        messages: state.messages.where((m) => m.id != mine.id).toList(),
        sending: false,
        error: describeKaiError(e),
        limited: status == 429,
      );
      return false;
    }
  }

  Future<void> rate(KaiMessage message, int value) async {
    final next = message.feedback == value ? null : value;
    _replace(message, message.withFeedback(next));
    try {
      await _repo.setFeedback(message.id, next);
    } catch (_) {
      _replace(message.withFeedback(next), message); // put it back
    }
  }

  void _replace(KaiMessage from, KaiMessage to) {
    state = state.copyWith(
        messages: [for (final m in state.messages) m.id == from.id ? to : m]);
  }

  /// The Clear button: deletes this chat on the server and starts empty.
  Future<void> clear() async {
    final id = state.conversationId;
    if (id != null) {
      try {
        await _repo.clear(id);
      } catch (e) {
        if (mounted) state = state.copyWith(error: describeKaiError(e));
        return;
      }
    }
    if (mounted) state = const KaiChatState(status: KaiLoad.ready);
  }

  void dismissError() => state = state.copyWith(clearError: true, limited: false);
}

final kaiControllerProvider = StateNotifierProvider.autoDispose
    .family<KaiController, KaiChatState, int?>((ref, businessId) => KaiController(ref, businessId));
