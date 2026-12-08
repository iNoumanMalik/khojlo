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

/// Module 10, "Why am I seeing this?": one part of a business's feed score.
class WhyFactor {
  const WhyFactor({
    required this.key,
    required this.label,
    required this.detail,
    required this.points,
  });

  final String key;
  final String label;
  final String detail;

  /// Out of 100; negative for "shown often" and "show fewer".
  final double points;

  factory WhyFactor.fromJson(Map<String, dynamic> j) => WhyFactor(
        key: j['key'] as String,
        label: j['label'] as String,
        detail: j['detail'] as String? ?? '',
        points: (j['points'] as num).toDouble(),
      );
}

/// Every part of one business's score for this user, biggest first.
class WhyExplanation {
  const WhyExplanation({
    required this.businessId,
    required this.reason,
    required this.personalized,
    required this.score,
    required this.factors,
  });

  final int businessId;
  final String reason;
  final bool personalized;
  final double score;
  final List<WhyFactor> factors;

  factory WhyExplanation.fromJson(Map<String, dynamic> j) => WhyExplanation(
        businessId: j['business_id'] as int,
        reason: j['reason'] as String? ?? '',
        personalized: j['personalized'] as bool? ?? false,
        score: (j['score'] as num).toDouble(),
        factors: (j['factors'] as List)
            .map((e) => WhyFactor.fromJson(e as Map<String, dynamic>))
            .toList(),
      );
}
