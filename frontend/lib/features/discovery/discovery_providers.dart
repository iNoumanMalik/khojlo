import 'dart:async';
import 'dart:math';

import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../core/location/location_service.dart';
import '../../core/models/business.dart';
import '../../core/models/feed.dart';
import 'data/discovery_repository.dart';

/// Home feed. With the device location it adds distances and a "Nearby" row (SDD
/// Screen 1: the location indicator drives nearby recommendations).
final feedProvider = FutureProvider.autoDispose<Feed>((ref) async {
  final fix = ref.watch(locationControllerProvider.select((s) => s.fix));
  final seed = ref.watch(feedSeedProvider);
  return ref
      .watch(discoveryRepositoryProvider)
      .feed(lat: fix?.latitude, lng: fix?.longitude, seed: seed);
});

/// Picks which businesses the feed's rotating rows show. It changes only on
/// pull-to-refresh, so returning to Home shows the same feed as before.
final feedSeedProvider = StateProvider<int>((ref) => _newSeed());

int _newSeed() => Random().nextInt(1 << 31);

/// Pull-to-refresh: a new seed, so the server picks a fresh mix of places.
Future<Feed> refreshFeed(WidgetRef ref) {
  ref.read(feedSeedProvider.notifier).state = _newSeed();
  return ref.read(feedProvider.future);
}

/// After "not interested" (or its Undo): reload the feed with the same seed, so
/// only that change shows, and start "More for you" again.
void refreshAfterFeedback(WidgetRef ref) {
  ref.invalidate(feedProvider);
  ref.invalidate(moreForYouProvider);
}

/// Module 10: the pages of "More for you" after the first (which the feed
/// includes). Starts over when the seed (pull-to-refresh) or location changes.
class MoreForYouState {
  const MoreForYouState({
    this.items = const [],
    this.nextPage = 1,
    this.loading = false,
    this.done = false,
  });
  final List<BusinessCard> items;
  final int nextPage;
  final bool loading;
  final bool done;
}

class MoreForYouController extends StateNotifier<MoreForYouState> {
  MoreForYouController(this._load) : super(const MoreForYouState());

  final Future<List<BusinessCard>> Function(int page) _load;

  /// Page size of `/feed/more` (backend `MORE_PAGE`).
  static const pageSize = 10;

  Future<void> loadMore() async {
    if (state.loading || state.done) return;
    state = MoreForYouState(
      items: state.items,
      nextPage: state.nextPage,
      loading: true,
    );
    try {
      final page = await _load(state.nextPage);
      if (!mounted) return;
      final seen = {for (final b in state.items) b.id};
      state = MoreForYouState(
        items: [...state.items, ...page.where((b) => !seen.contains(b.id))],
        nextPage: state.nextPage + 1,
        done: page.length < pageSize,
      );
    } catch (_) {
      if (!mounted) return;
      // Stop here; pull-to-refresh starts over.
      state = MoreForYouState(
        items: state.items,
        nextPage: state.nextPage,
        done: true,
      );
    }
  }
}

final moreForYouProvider =
    StateNotifierProvider.autoDispose<MoreForYouController, MoreForYouState>((
      ref,
    ) {
      final fix = ref.watch(locationControllerProvider.select((s) => s.fix));
      final seed = ref.watch(feedSeedProvider);
      final repo = ref.watch(discoveryRepositoryProvider);
      return MoreForYouController(
        (page) => repo.more(
          page: page,
          lat: fix?.latitude,
          lng: fix?.longitude,
          seed: seed,
        ),
      );
    });

/// Module 10: "Why am I seeing this?" for one business.
final whyProvider = FutureProvider.autoDispose.family<WhyExplanation, int>((ref, id) {
  final fix = ref.read(locationControllerProvider).fix;
  return ref
      .watch(discoveryRepositoryProvider)
      .why(id, lat: fix?.latitude, lng: fix?.longitude);
});

/// Business detail (records a view server-side on each fetch). Kept for a minute
/// after the page closes, so reopening it is instant.
final businessDetailProvider =
    FutureProvider.autoDispose.family<BusinessDetail, int>((ref, id) async {
  final detail = await ref.watch(discoveryRepositoryProvider).detail(id);
  final link = ref.keepAlive();
  final timer = Timer(const Duration(minutes: 1), link.close);
  ref.onDispose(timer.cancel);
  return detail;
});

/// Shuffle stack for "Surprise Me".
final surpriseProvider =
    FutureProvider.autoDispose<List<BusinessCard>>((ref) async {
  return ref.watch(discoveryRepositoryProvider).surprise();
});
