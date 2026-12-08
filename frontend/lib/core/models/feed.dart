import 'business.dart';
import 'campaign.dart';

class FeedSection {
  const FeedSection({
    required this.key,
    required this.title,
    required this.subtitle,
    required this.layout,
    required this.businesses,
  });

  final String key;
  final String title;
  final String subtitle;
  final String layout; // hero | horizontal | list | stack
  final List<BusinessCard> businesses;

  factory FeedSection.fromJson(Map<String, dynamic> j) => FeedSection(
        key: j['key'] as String,
        title: j['title'] as String,
        subtitle: j['subtitle'] as String? ?? '',
        layout: j['layout'] as String,
        businesses: (j['businesses'] as List)
            .map((e) => BusinessCard.fromJson(e as Map<String, dynamic>))
            .toList(),
      );
}

class Feed {
  const Feed({
    required this.greeting,
    required this.headline,
    required this.categories,
    required this.sections,
    this.campaigns = const [],
    this.feedId = '',
    this.personalized = false,
    this.hasMore = false,
  });

  final String greeting;
  final String headline;
  final List<Category> categories;
  final List<FeedSection> sections;

  /// Live promotional campaigns: banners at the top of Home.
  final List<CampaignBanner> campaigns;

  /// Module 10: identifies this feed load, so taps can be matched to their row.
  final String feedId;

  /// False when signed out or with the personalised feed switched off.
  final bool personalized;

  /// The "More for you" list continues on `/feed/more`.
  final bool hasMore;

  factory Feed.fromJson(Map<String, dynamic> j) => Feed(
        greeting: j['greeting'] as String,
        headline: j['headline'] as String,
        categories: (j['categories'] as List)
            .map((e) => Category.fromJson(e as Map<String, dynamic>))
            .toList(),
        sections: (j['sections'] as List)
            .map((e) => FeedSection.fromJson(e as Map<String, dynamic>))
            .toList(),
        campaigns: (j['campaigns'] as List? ?? const [])
            .map((e) => CampaignBanner.fromJson(e as Map<String, dynamic>))
            .toList(),
        feedId: j['feed_id'] as String? ?? '',
        personalized: j['personalized'] as bool? ?? false,
        hasMore: j['has_more'] as bool? ?? false,
      );
}
