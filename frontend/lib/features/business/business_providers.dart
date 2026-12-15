import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../core/models/analytics.dart';
import '../../core/models/business.dart';
import '../../core/models/moderation.dart';
import 'data/business_repository.dart';

/// Businesses owned by the current user (drives CTA-vs-dashboard on the Business tab).
final myBusinessesProvider =
    FutureProvider.autoDispose<List<BusinessCard>>((ref) async {
  return ref.watch(businessRepositoryProvider).mine();
});

/// Which of the owner's businesses the Business tab shows. Null means the first one.
final selectedBusinessIdProvider = StateProvider<int?>((ref) => null);

/// Category list (shared by registration + search).
final categoriesProvider =
    FutureProvider<List<Category>>((ref) async {
  return ref.watch(businessRepositoryProvider).categories();
});

/// Analytics for a specific owned business.
final analyticsProvider =
    FutureProvider.autoDispose.family<BusinessAnalytics, int>((ref, id) async {
  return ref.watch(businessRepositoryProvider).analytics(id);
});

/// An owned business's full profile for editing (fetched without counting a view).
final ownerBusinessDetailProvider =
    FutureProvider.autoDispose.family<BusinessDetail, int>((ref, id) async {
  return ref.watch(businessRepositoryProvider).detail(id);
});

/// Module 8: an owned business's verification checklist (FR-14, UC-12).
final verificationProvider =
    FutureProvider.autoDispose.family<VerificationInfo, int>((ref, id) async {
  return ref.watch(businessRepositoryProvider).verification(id);
});
