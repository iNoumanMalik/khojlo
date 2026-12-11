/// Khojlo's privacy policy (SRS FR-31).
///
/// The server records which version each user agreed to. When the wording changes, bump
/// [kPrivacyPolicyVersion] here and `PRIVACY_POLICY_VERSION` in
/// `backend/app/core/privacy.py` together: everyone is then asked to agree again.
library;

const kPrivacyPolicyVersion = '2026-12-11c';
const kPrivacyPolicyEffective = '11 December 2026';
const kPrivacyContactEmail = 'privacy@khojlo.app';

class PolicySection {
  const PolicySection(this.title, this.paragraphs);
  final String title;
  final List<String> paragraphs;
}

/// The short version shown on the consent screen.
const kPrivacyHighlights = <(String, String)>[
  ('Your account', 'Your name, email and anything you add to your profile.'),
  ('Your location', 'Only when you allow it, to show places near you or check you’re at a '
      'shop. We never save it.'),
  ('Your messages', 'Stored so both sides of a chat can read them.'),
  ('Your feed', 'What you open, save and tap shapes the places Home shows you. Kept 90 days; '
      'you can switch it off or clear it.'),
  ('Kai, our assistant', 'Your questions to Kai are sent to AI providers to write an answer, '
      'without your name, email, phone or location. Kept for 30 days.'),
  ('Your control', 'Change your details, switch off notifications or delete your account '
      'at any time.'),
];

const kPrivacyPolicy = <PolicySection>[
  PolicySection('Who we are', [
    'Khojlo helps you discover new and hidden local businesses, and helps those businesses '
        'get found. This policy explains what we collect when you use Khojlo, why, who can '
        'see it and how to remove it.',
  ]),
  PolicySection('What we collect', [
    'Account details: your name, email address and password (stored only as a secure '
        'hash, never as plain text). If you sign in with Google we receive your name, email '
        'and Google account ID.',
    'Profile details you choose to add: phone number, profile photo and interests.',
    'Business details, if you list a business: its name, description, category, address, '
        'map pin, opening hours, prices, offers, contact details and photos.',
    'What you do in Khojlo: reviews and their photos, “helpful” votes, reports, saved '
        'lists, searches you submit (the words and filters, not where you were), and the '
        'business pages you open.',
    'Check-ins: when you tap “I’m here” at a shop, which shop and when, and whether you said '
        'its page was right.',
    'How you use the feed: which places you tap and from which row, how long you spend on a '
        'business page, when you tap Call, Directions or Share, what the feed showed you, and '
        'places or categories you marked “not interested”. Only while you are signed in.',
    'Messages you send in chat, including photos.',
    'Questions you ask Kai, our assistant, and Kai’s answers.',
    'For notifications: a token that identifies this device to Firebase Cloud Messaging, '
        'and which kinds of notification you’ve turned off.',
  ]),
  PolicySection('Your location', [
    'Khojlo asks for your location only when you use a feature that needs it, such as '
        '“near me” results, distances or the map. It is sent with that request to find '
        'nearby places and is not saved to your account or search history.',
    'You can say no, or turn it off later in your device or browser settings. Khojlo still '
        'works; you can search by area or move the map instead.',
    'When you tap “I’m here” at a shop, your location is compared with the shop’s pin and '
        'then thrown away. We keep that you visited and when, never where you were.',
    'A business’s map pin is public, because that is how customers find it.',
  ]),
  PolicySection('How we use it', [
    'To run your account and sign you in, including emailing you one-time codes to verify '
        'your email or reset your password.',
    'To show you places, sort them by distance and personalise your feed from your '
        'interests and activity. Each card says why it is there. New and less-known '
        'businesses always keep a share of your feed.',
    'To deliver messages and send the notifications you’ve left on.',
    'To show business owners how their listing is doing: they see view and save counts, '
        'never who viewed or saved it.',
    'To keep Khojlo safe: moderators review content that has been reported, and automatic '
        'checks read listings, offers, reviews and owners’ replies for scams, hate, shared '
        'personal details and fake reviews. A review or listing can be hidden until a '
        'moderator looks. Private chats are never checked this way.',
    'To keep ratings honest: how old your account is, whether your email is verified and '
        'how your earlier reviews held up decide how much your review counts. The score is '
        'never shown to anyone. How your past reports turned out decides how much a new one '
        'counts.',
    'Chat safety tips are worked out on your phone; your messages aren’t sent to us for '
        'this.',
    'We do not sell your data and we do not show advertising.',
  ]),
  PolicySection('Who can see it', [
    'Everyone: business listings, and reviews with the reviewer’s first name and initial, '
        'and whether they checked in at the shop. What visitors say about a page is shown '
        'without names.',
    'The other person in a chat: your messages, name and profile photo. Khojlo moderators '
        'can read a conversation only if one side reports it.',
    'Service providers who help us run Khojlo: Google (Sign-In, Maps and Firebase Cloud '
        'Messaging) and our email provider. They receive only what their part needs.',
    'AI providers that write Kai’s answers (currently Groq, Cerebras, Cloudflare, Google '
        'Gemini, Cohere and OpenRouter, and the model makers they route to). On free plans '
        'some of them may use what they receive to improve their models. They receive the '
        'question you typed to Kai and public '
        'business information such as names, prices and reviews. They never receive your '
        'name, email, phone number, location, chats with businesses, interests, saved '
        'places or feed activity. Please don’t type personal details into Kai.',
    'Nobody else sees your feed activity: business owners see counts only, never who tapped '
        'or viewed.',
  ]),
  PolicySection('How long we keep it', [
    'We keep your data while your account exists. You can clear your search history at any '
        'time from Explore.',
    'Kai chats are kept for 30 days after the last message, then deleted. You can clear a '
        'chat yourself at any time with the bin icon in Kai.',
    'Feed activity (taps, time on a page, Call, Directions and Share taps, and what the feed '
        'showed) is kept for 90 days, then deleted. So are check-ins; a review you wrote '
        'after one keeps its “Visited” mark.',
    'When a business is deleted or suspended we keep a short record for a year, so that a bad '
        'listing can’t be added again as new: its name, rating and review count, a rough map '
        'position, any reports waiting, and a scrambled form of its phone number. It’s linked '
        'to its owner only while they have an account, so that someone whose listing was '
        'suspended can’t just add another.',
    'When you delete your account we permanently remove your profile, photos, businesses, '
        'reviews, votes, saved lists, conversations and messages (for both sides), '
        'notifications, devices, search history, check-ins and feed activity. Business view counts and the '
        'record of a removed business above stay, without any link to you. This cannot be '
        'undone.',
  ]),
  PolicySection('Your choices', [
    'See and edit your profile from Account › Edit profile.',
    'Choose which notifications you get from Account › Notification settings, or block them '
        'in your device settings.',
    'Turn the personalised feed off, or clear your feed activity, from Account › Your feed. '
        'Hide a place or see fewer of a category from the ⋯ on any card in your feed.',
    'Allow or block location in your device or browser settings.',
    'Delete your account from Account › Delete account.',
  ]),
  PolicySection('Security', [
    'Passwords are hashed with bcrypt, signed-in sessions use tokens that expire, and the '
        'released app talks to our server over HTTPS.',
  ]),
  PolicySection('Children', [
    'Khojlo is not meant for children under 13, and we don’t knowingly collect their data.',
  ]),
  PolicySection('Changes to this policy', [
    'If we change this policy we’ll ask you to read and agree to the new version the next '
        'time you open Khojlo.',
  ]),
  PolicySection('Contact', [
    'Questions or requests about your data: $kPrivacyContactEmail.',
  ]),
];
