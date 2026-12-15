import 'package:dio/dio.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../core/models/kai.dart';
import '../../../core/providers.dart';

final kaiRepositoryProvider = Provider<KaiRepository>((ref) {
  return KaiRepository(ref.watch(dioProvider));
});

/// Module 7 endpoints: `/kai/*`.
class KaiRepository {
  KaiRepository(this._dio);
  final Dio _dio;

  // A model call can take a few seconds (and a fallback provider longer).
  static final _slow = Options(receiveTimeout: const Duration(seconds: 30));

  /// The latest chat: general, or about one business. Empty when there is none.
  Future<KaiConversation> latest({int? businessId}) async {
    final res = await _dio.get('/kai/conversations/latest', queryParameters: {
      if (businessId != null) 'business_id': businessId,
    });
    return KaiConversation.fromJson(res.data as Map<String, dynamic>);
  }

  /// Location is used by the server for distance only; it never goes to the model.
  Future<KaiReply> ask(
    String text, {
    int? conversationId,
    int? businessId,
    double? lat,
    double? lng,
  }) async {
    final res = await _dio.post('/kai/messages',
        data: {
          'text': text,
          if (conversationId != null) 'conversation_id': conversationId,
          if (businessId != null) 'business_id': businessId,
          if (lat != null && lng != null) ...{'lat': lat, 'lng': lng},
        },
        options: _slow);
    return KaiReply.fromJson(res.data as Map<String, dynamic>);
  }

  Future<void> setFeedback(int messageId, int? value) =>
      _dio.put('/kai/messages/$messageId/feedback', data: {'value': value});

  Future<void> clear(int conversationId) => _dio.delete('/kai/conversations/$conversationId');
}
