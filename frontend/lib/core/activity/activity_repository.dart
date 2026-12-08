import 'package:dio/dio.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../providers.dart';

final activityRepositoryProvider = Provider<ActivityRepository>((ref) {
  return ActivityRepository(ref.watch(dioProvider));
});

/// Module 10: the feed's activity log and the "not interested" controls.
class ActivityRepository {
  ActivityRepository(this._dio);
  final Dio _dio;

  Future<void> sendEvents(List<Map<String, dynamic>> events) =>
      _dio.post('/activity/events', data: {'events': events});

  /// "Not interested in this place". [unhide] is its Undo.
  Future<void> hide(int businessId) =>
      _dio.post('/activity/hide', data: {'business_id': businessId});

  Future<void> unhide(int businessId) =>
      _dio.delete('/activity/hide/$businessId');

  /// "Show fewer" of a category. [undoShowFewer] is its Undo.
  Future<void> showFewer(String categorySlug) =>
      _dio.post('/activity/show-fewer', data: {'category_slug': categorySlug});

  Future<void> undoShowFewer(String categorySlug) =>
      _dio.delete('/activity/show-fewer/${Uri.encodeComponent(categorySlug)}');

  /// "Clear activity history" (hidden places and "show fewer" choices stay).
  Future<void> clear() => _dio.delete('/activity');
}
