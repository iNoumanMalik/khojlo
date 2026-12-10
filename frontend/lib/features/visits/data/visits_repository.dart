import 'package:dio/dio.dart';
import 'package:flutter/foundation.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../core/location/location_service.dart';
import '../../../core/models/business.dart';
import '../../../core/providers.dart';

final visitsRepositoryProvider =
    Provider<VisitsRepository>((ref) => VisitsRepository(ref.watch(dioProvider)));

/// Whether this device can check in. The Android app only: a browser's location can be
/// changed by anyone, and Android tells us when an app is making it up (FR-35).
final canCheckInProvider = Provider<bool>(
    (_) => !kIsWeb && defaultTargetPlatform == TargetPlatform.android);

/// What a visitor can say is wrong on a business page.
enum PageMistake {
  hours('hours', 'Opening hours'),
  prices('prices', 'Prices'),
  location('location', 'Place on the map'),
  closed('closed', 'It’s closed for good');

  const PageMistake(this.api, this.label);
  final String api;
  final String label;
}

/// Module 8 R2: "I'm here" check-ins (FR-35).
class VisitsRepository {
  VisitsRepository(this._dio);
  final Dio _dio;

  /// Says the user is at the shop. The server compares [fix] with the shop's pin and
  /// doesn't keep it (SEC-12).
  Future<CheckIn> checkIn(int businessId, LocationFix fix) async {
    final res = await _dio.post('/businesses/$businessId/check-in', data: {
      'latitude': fix.latitude,
      'longitude': fix.longitude,
      'accuracy': fix.accuracy ?? 0, // 0: the phone didn't say
      'is_mocked': fix.isMocked,
    });
    return CheckIn.fromJson(res.data as Map<String, dynamic>);
  }

  /// [wrong] is empty when everything on the page was right.
  Future<void> answer(int checkInId, Set<PageMistake> wrong) =>
      _dio.put('/check-ins/$checkInId/answers', data: {
        'wrong': [for (final w in wrong) w.api]
      });
}
