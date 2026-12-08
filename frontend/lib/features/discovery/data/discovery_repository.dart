import 'package:dio/dio.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../core/models/business.dart';
import '../../../core/models/feed.dart';
import '../../../core/models/moderation.dart';
import '../../../core/providers.dart';

final discoveryRepositoryProvider = Provider<DiscoveryRepository>((ref) {
  return DiscoveryRepository(ref.watch(dioProvider));
});

class DiscoveryRepository {
  DiscoveryRepository(this._dio);
  final Dio _dio;

  Future<Feed> feed({double? lat, double? lng, int? seed}) async {
    final res = await _dio.get('/feed', queryParameters: {
      if (lat != null) 'lat': lat,
      if (lng != null) 'lng': lng,
      if (seed != null) 'seed': seed,
    });
    return Feed.fromJson(res.data as Map<String, dynamic>);
  }

  /// Module 10: the next page of the endless "More for you" list. Send the
  /// feed's seed, so the pages continue the same ranking.
  Future<List<BusinessCard>> more({
    required int page,
    double? lat,
    double? lng,
    int? seed,
  }) async {
    final res = await _dio.get(
      '/feed/more',
      queryParameters: {
        'page': page,
        if (lat != null) 'lat': lat,
        if (lng != null) 'lng': lng,
        if (seed != null) 'seed': seed,
      },
    );
    return (res.data as List)
        .map((e) => BusinessCard.fromJson(e as Map<String, dynamic>))
        .toList();
  }

  /// Module 10: why [id] is in the feed, as the parts of its score.
  Future<WhyExplanation> why(int id, {double? lat, double? lng}) async {
    final res = await _dio.get('/feed/why/$id', queryParameters: {
      if (lat != null) 'lat': lat,
      if (lng != null) 'lng': lng,
    });
    return WhyExplanation.fromJson(res.data as Map<String, dynamic>);
  }

  Future<List<BusinessCard>> surprise() async {
    final res = await _dio.get('/feed/surprise');
    return (res.data as List)
        .map((e) => BusinessCard.fromJson(e as Map<String, dynamic>))
        .toList();
  }

  Future<BusinessDetail> detail(int id) async {
    final res = await _dio.get('/businesses/$id');
    return BusinessDetail.fromJson(res.data as Map<String, dynamic>);
  }

  Future<BusinessDetail> save(int id, {int? listId}) async {
    final res = await _dio.post('/businesses/$id/save', data: {'list_id': listId});
    return BusinessDetail.fromJson(res.data as Map<String, dynamic>);
  }

  Future<void> report(int id, BusinessReportReason reason, {String note = ''}) =>
      _dio.post('/businesses/$id/report', data: {'reason': reason.api, 'note': note});

  Future<BusinessDetail> unsave(int id) async {
    final res = await _dio.delete('/businesses/$id/save');
    return BusinessDetail.fromJson(res.data as Map<String, dynamic>);
  }
}
