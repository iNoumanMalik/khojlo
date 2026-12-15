import 'business.dart';

/// One line of a Kai chat (Module 7). Replies carry real business cards built by the
/// server; the text already has the business names filled in.
class KaiMessage {
  const KaiMessage({
    required this.id,
    required this.isMine,
    required this.text,
    this.cards = const [],
    this.feedback,
    this.isFallback = false,
    this.createdAt,
  });

  final int id;
  final bool isMine;
  final String text;
  final List<BusinessCard> cards;

  /// 1 (helpful), -1 (not helpful) or null.
  final int? feedback;

  /// The server couldn't give a reliable answer and showed its fixed message instead.
  final bool isFallback;
  final DateTime? createdAt;

  KaiMessage withFeedback(int? value) => KaiMessage(
        id: id,
        isMine: isMine,
        text: text,
        cards: cards,
        feedback: value,
        isFallback: isFallback,
        createdAt: createdAt,
      );

  factory KaiMessage.fromJson(Map<String, dynamic> j) => KaiMessage(
        id: j['id'] as int,
        isMine: j['role'] == 'user',
        text: j['text'] as String? ?? '',
        cards: ((j['cards'] as List?) ?? const [])
            .map((e) => BusinessCard.fromJson(e as Map<String, dynamic>))
            .toList(),
        feedback: j['feedback'] as int?,
        isFallback: j['is_fallback'] as bool? ?? false,
        createdAt: DateTime.tryParse(j['created_at'] as String? ?? ''),
      );
}

class KaiConversation {
  const KaiConversation({this.id, this.messages = const []});

  /// null when the user has no chat yet.
  final int? id;
  final List<KaiMessage> messages;

  factory KaiConversation.fromJson(Map<String, dynamic> j) => KaiConversation(
        id: j['id'] as int?,
        messages: ((j['messages'] as List?) ?? const [])
            .map((e) => KaiMessage.fromJson(e as Map<String, dynamic>))
            .toList(),
      );
}

class KaiReply {
  const KaiReply({required this.conversationId, required this.message});
  final int conversationId;
  final KaiMessage message;

  factory KaiReply.fromJson(Map<String, dynamic> j) => KaiReply(
        conversationId: j['conversation_id'] as int,
        message: KaiMessage.fromJson(j['message'] as Map<String, dynamic>),
      );
}
