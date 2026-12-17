// Push notifications and the Notifications list, mirroring
// backend/app/schemas/notification.py.

enum NotificationKind {
  message,
  review,
  reviewReply,
  offer,
  newBusiness,
  trending,
  // Module 8: always delivered, not switchable.
  account,
  verification;

  static NotificationKind fromApi(String? s) => switch (s) {
        'message' => message,
        'review' => review,
        'review_reply' => reviewReply,
        'offer' => offer,
        'new_business' => newBusiness,
        'account' => account,
        'verification' => verification,
        _ => trending,
      };
}

/// The case behind a moderation notice (`/notifications/{id}` → `details`): what was
/// acted on, the words involved, the reason, the moderator's note and what happens now.
class NoticeDetails {
  const NoticeDetails({
    this.action = '',
    this.what = '',
    this.excerpt = '',
    this.reason = '',
    this.note = '',
    this.outcome = '',
    this.nextSteps = '',
    this.link = '',
    this.linkLabel = '',
  });

  final String action;
  final String what;
  final String excerpt;
  final String reason;
  final String note;
  final String outcome;
  final String nextSteps;

  /// A screen to open about it, e.g. "/offers/5"; empty when there's none.
  final String link;
  final String linkLabel;

  factory NoticeDetails.fromJson(Map<String, dynamic> j) => NoticeDetails(
        action: j['action'] as String? ?? '',
        what: j['what'] as String? ?? '',
        excerpt: j['excerpt'] as String? ?? '',
        reason: j['reason'] as String? ?? '',
        note: j['note'] as String? ?? '',
        outcome: j['outcome'] as String? ?? '',
        nextSteps: j['next_steps'] as String? ?? '',
        link: j['link'] as String? ?? '',
        linkLabel: j['link_label'] as String? ?? '',
      );
}

/// One notification with its case, for the notice screen.
class NoticeDetail {
  const NoticeDetail({required this.notification, this.details});
  final AppNotification notification;
  final NoticeDetails? details;

  factory NoticeDetail.fromJson(Map<String, dynamic> j) => NoticeDetail(
        notification: AppNotification.fromJson(j),
        details: j['details'] is Map<String, dynamic>
            ? NoticeDetails.fromJson(j['details'] as Map<String, dynamic>)
            : null,
      );
}

class AppNotification {
  const AppNotification({
    required this.id,
    required this.kind,
    required this.title,
    required this.body,
    required this.route,
    required this.isRead,
    required this.createdAt,
  });

  final int id;
  final NotificationKind kind;
  final String title;
  final String body;

  /// The screen to open, e.g. "/business/5/reviews?name=…".
  final String route;
  final bool isRead;
  final DateTime createdAt;

  factory AppNotification.fromJson(Map<String, dynamic> j) => AppNotification(
        id: j['id'] as int,
        kind: NotificationKind.fromApi(j['kind'] as String?),
        title: j['title'] as String? ?? '',
        body: j['body'] as String? ?? '',
        route: j['route'] as String? ?? '',
        isRead: j['is_read'] as bool? ?? false,
        createdAt: DateTime.parse(j['created_at'] as String),
      );

  AppNotification read() => AppNotification(
        id: id,
        kind: kind,
        title: title,
        body: body,
        route: route,
        isRead: true,
        createdAt: createdAt,
      );
}

class NotificationPage {
  const NotificationPage({required this.items, required this.total, required this.unread});
  final List<AppNotification> items;
  final int total;
  final int unread;

  factory NotificationPage.fromJson(Map<String, dynamic> j) => NotificationPage(
        items: (j['items'] as List)
            .map((e) => AppNotification.fromJson(e as Map<String, dynamic>))
            .toList(),
        total: j['total'] as int? ?? 0,
        unread: j['unread'] as int? ?? 0,
      );
}

/// One switch per notification type (all on by default).
class NotificationPrefs {
  const NotificationPrefs({
    this.messages = true,
    this.reviews = true,
    this.offers = true,
    this.newPlaces = true,
    this.trending = true,
  });

  final bool messages;
  final bool reviews;
  final bool offers;
  final bool newPlaces;
  final bool trending;

  factory NotificationPrefs.fromJson(Map<String, dynamic> j) => NotificationPrefs(
        messages: j['messages'] as bool? ?? true,
        reviews: j['reviews'] as bool? ?? true,
        offers: j['offers'] as bool? ?? true,
        newPlaces: j['new_places'] as bool? ?? true,
        trending: j['trending'] as bool? ?? true,
      );

  Map<String, dynamic> toJson() => {
        'messages': messages,
        'reviews': reviews,
        'offers': offers,
        'new_places': newPlaces,
        'trending': trending,
      };

  NotificationPrefs copyWith({
    bool? messages,
    bool? reviews,
    bool? offers,
    bool? newPlaces,
    bool? trending,
  }) =>
      NotificationPrefs(
        messages: messages ?? this.messages,
        reviews: reviews ?? this.reviews,
        offers: offers ?? this.offers,
        newPlaces: newPlaces ?? this.newPlaces,
        trending: trending ?? this.trending,
      );
}
