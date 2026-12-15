import 'dart:async';

import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../features/auth/auth_controller.dart';
import 'activity_repository.dart';

/// What the app tells the server about how the feed is used (Module 10, SEC-11).
enum ActivityKind { tap, dwell, call, directions, share }

class ActivityEvent {
  const ActivityEvent(
    this.kind,
    this.businessId, {
    this.surface = '',
    this.position,
    this.value,
    this.feedId,
  });

  final ActivityKind kind;
  final int businessId;

  /// The feed row key ("for_you"), or "search", "map", "detail"...
  final String surface;
  final int? position;

  /// Seconds on the page, for [ActivityKind.dwell].
  final int? value;
  final String? feedId;

  Map<String, dynamic> toJson() => {
    'kind': kind.name,
    'business_id': businessId,
    if (surface.isNotEmpty) 'surface': surface,
    if (position != null) 'position': position,
    if (value != null) 'value': value,
    if (feedId != null && feedId!.isNotEmpty) 'feed_id': feedId,
  };
}

/// A light, batched tracker: events wait in memory and go to the server every
/// [interval], when [batchSize] have queued up, or when the app goes to the
/// background. A batch that fails is dropped (no retries piling up). Nothing is
/// queued while signed out or with the personalised feed switched off.
class ActivityTracker {
  ActivityTracker(
    this._send, {
    required this.enabled,
    this.interval = const Duration(seconds: 15),
    this.batchSize = 20,
  });

  final Future<void> Function(List<Map<String, dynamic>>) _send;
  /// Read on every event: false while signed out or with the switch off.
  final bool Function() enabled;
  final Duration interval;
  final int batchSize;

  /// The server takes at most 50 events per request.
  static const maxPerRequest = 50;

  final _queue = <ActivityEvent>[];
  Timer? _timer;

  int get pending => _queue.length;

  void log(ActivityEvent event) {
    if (!enabled()) return;
    _queue.add(event);
    if (_queue.length >= batchSize) {
      unawaited(flush());
    } else {
      _timer ??= Timer(interval, () => unawaited(flush()));
    }
  }

  void tap(
    int businessId, {
    String surface = '',
    int? position,
    String? feedId,
  }) => log(
    ActivityEvent(
      ActivityKind.tap,
      businessId,
      surface: surface,
      position: position,
      feedId: feedId,
    ),
  );

  Future<void> flush() async {
    _timer?.cancel();
    _timer = null;
    while (_queue.isNotEmpty) {
      final batch = _queue.take(maxPerRequest).toList();
      _queue.removeRange(0, batch.length);
      try {
        await _send([for (final e in batch) e.toJson()]);
      } catch (_) {
        // Dropped: losing a few taps is better than retrying forever.
      }
    }
  }

  /// Signed out: forget whatever hadn't been sent.
  void discard() {
    _timer?.cancel();
    _timer = null;
    _queue.clear();
  }
}

final activityTrackerProvider = Provider<ActivityTracker>((ref) {
  final tracker = ActivityTracker(
    ref.read(activityRepositoryProvider).sendEvents,
    enabled: () =>
        ref.read(authControllerProvider).user?.personalizedFeed ?? false,
  );
  ref.onDispose(tracker.discard);
  return tracker;
});
