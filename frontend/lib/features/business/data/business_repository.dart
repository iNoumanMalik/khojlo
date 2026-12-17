import 'package:dio/dio.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../core/models/analytics.dart';
import '../../../core/models/business.dart';
import '../../../core/models/moderation.dart';
import '../../../core/models/photo.dart';
import '../../../core/providers.dart';
import '../../promotions/data/promotions_repository.dart' show apiDate;

final businessRepositoryProvider = Provider<BusinessRepository>((ref) {
  return BusinessRepository(ref.watch(dioProvider));
});

/// Mon–Sat 09:00–21:00, closed Sunday — the starting point for the hours editor.
List<OpeningHours> defaultWeekHours() => [
      for (var day = 0; day < 7; day++)
        OpeningHours(dayOfWeek: day, opens: '09:00', closes: '21:00', isClosed: day == 6),
    ];

/// Payload for the registration stepper.
class BusinessDraft {
  String name = '';
  int? categoryId;

  /// Required when the category is "Other", e.g. "Calligraphy studio".
  String? customCategory;
  String tone = 'gold';
  String tagline = '';
  String description = '';
  String address = '';
  String? phone;
  double? latitude;
  double? longitude;
  String priceLevel = '\$\$';

  /// Optional price range in PKR (Module 4 budget filter + comparison).
  int? priceMin;
  int? priceMax;
  List<({String name, int? amount})> services = [];

  /// Weekly hours; sent only when [includeHours] is on.
  List<OpeningHours> hours = defaultWeekHours();
  bool includeHours = true;

  /// Uploaded photos in display order; the first is the cover.
  List<Photo> photos = [];

  /// Module 8 R2, both optional: when it opened, and whether it's a branch.
  DateTime? openedOn;
  bool isBranch = false;

  Map<String, dynamic> toJson() => {
        'name': name,
        'category_id': categoryId,
        'custom_category': customCategory,
        'phone': phone,
        'photos': [for (final p in photos) p.key],
        'tone': tone,
        'tagline': tagline,
        'description': description,
        'address': address,
        'latitude': latitude,
        'longitude': longitude,
        'price_level': priceLevel,
        'price_min': priceMin,
        'price_max': priceMax,
        'services': [
          for (final s in services)
            {
              'name': s.name,
              'price': s.amount == null ? '' : formatRupees(s.amount!),
              'price_amount': s.amount,
            }
        ],
        'opened_on': openedOn == null ? null : apiDate(openedOn!),
        'is_branch': isBranch,
        'hours': includeHours ? [for (final h in hours) h.toJson()] : [],
      };
}

class BusinessRepository {
  BusinessRepository(this._dio);
  final Dio _dio;

  Future<List<Category>> categories() async {
    final res = await _dio.get('/categories');
    return (res.data as List)
        .map((e) => Category.fromJson(e as Map<String, dynamic>))
        .toList();
  }

  Future<List<BusinessCard>> mine() async {
    final res = await _dio.get('/businesses/mine');
    return (res.data as List)
        .map((e) => BusinessCard.fromJson(e as Map<String, dynamic>))
        .toList();
  }

  Future<BusinessDetail> create(BusinessDraft draft) async {
    final res = await _dio.post('/businesses', data: draft.toJson());
    return BusinessDetail.fromJson(res.data as Map<String, dynamic>);
  }

  /// Full profile for the owner's edit screens (not counted as a profile view).
  Future<BusinessDetail> detail(int id) async {
    final res = await _dio.get('/businesses/$id', queryParameters: {'track': false});
    return BusinessDetail.fromJson(res.data as Map<String, dynamic>);
  }

  /// Partial update — send only the fields that change (null clears a field).
  Future<BusinessDetail> update(int id, Map<String, dynamic> changes) async {
    final res = await _dio.patch('/businesses/$id', data: changes);
    return BusinessDetail.fromJson(res.data as Map<String, dynamic>);
  }

  /// Replace the gallery: photo keys in display order, the first being the cover.
  Future<BusinessDetail> replacePhotos(int id, List<Photo> photos) async {
    final res = await _dio.put('/businesses/$id/photos', data: {
      'photos': [for (final p in photos) p.key],
    });
    return BusinessDetail.fromJson(res.data as Map<String, dynamic>);
  }

  /// Replace the weekly opening hours (an empty list removes them).
  Future<BusinessDetail> replaceHours(int id, List<OpeningHours> hours) async {
    final res = await _dio.put('/businesses/$id/hours', data: {
      'hours': [for (final h in hours) h.toJson()],
    });
    return BusinessDetail.fromJson(res.data as Map<String, dynamic>);
  }

  /// Replace the services and prices (an empty list removes them). B15.
  Future<BusinessDetail> replaceServices(
      int id, List<({String name, int? amount})> services) async {
    final res = await _dio.put('/businesses/$id/services', data: {
      'services': [
        for (final s in services)
          {
            'name': s.name,
            'price': s.amount == null ? '' : formatRupees(s.amount!),
            'price_amount': s.amount,
          }
      ],
    });
    return BusinessDetail.fromJson(res.data as Map<String, dynamic>);
  }

  // ── Module 8: automatic verification (FR-14, UC-12) ──
  Future<VerificationInfo> verification(int id) async {
    final res = await _dio.get('/businesses/$id/verification');
    return VerificationInfo.fromJson(res.data as Map<String, dynamic>);
  }

  /// [photoKey] is an upload from POST /media, taken with the camera.
  Future<VerificationInfo> setStorefront(int id, String photoKey) async {
    final res =
        await _dio.put('/businesses/$id/verification/storefront', data: {'photo': photoKey});
    return VerificationInfo.fromJson(res.data as Map<String, dynamic>);
  }

  /// After the admin asked for more (UC-12) or declined: ask for another look.
  Future<VerificationInfo> requestReview(int id, {String note = ''}) async {
    final res = await _dio.post('/businesses/$id/verification/review', data: {'note': note});
    return VerificationInfo.fromJson(res.data as Map<String, dynamic>);
  }

  Future<BusinessAnalytics> analytics(int id) async {
    final res = await _dio.get('/businesses/$id/analytics');
    return BusinessAnalytics.fromJson(res.data as Map<String, dynamic>);
  }
}
