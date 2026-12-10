import '../../core/models/chat.dart';

// Module 8 at 100% — the chat safety tip. It's worked out on this phone: no request is
// made, nothing is stored, and Khojlo's server never reads the message (SEC-5).

const chatSafetyTip = 'Khojlo never asks for codes. Only pay an advance to a business you '
    'trust. You can report this chat.';

/// A login code, an advance payment, or a wallet or bank account to pay into: English,
/// Roman Urdu and Urdu script.
final _risky = [
  // codes
  r'\bo\.?t\.?p\b',
  r'\b(verification|security|login|one[- ]?time)\s+(code|password|pin)\b',
  r'\b(send|share|tell|give|forward)\b.{0,24}\bcode\b',
  r'\bcode\b.{0,16}\b(bhej|bata|share|send|de\s?d)',
  'او ٹی پی',
  'کوڈ.{0,16}(بھیج|بتا|شیئر)',
  // paying first
  r'\badvance\b(?!\s+(booking|order|notice|appointment|reservation))',
  r'\b(bayana|byana|peshgi)\b',
  r'\bpay(ment)?\b.{0,12}\b(first|before|pehle|pehlay)\b',
  r'\b(pehle|pehlay)\b.{0,16}\b(pay|paise|paisay|payment)\b',
  'ایڈوانس|پیشگی|بیعانہ',
  // where to pay
  r'\b(easy\s?paisa|jazz\s?cash|naya\s?pay|sada\s?pay|raast|iban)\b',
  r'\b(account|acc)\s*(number|no\b|#)',
  r'\bpk\d{2}\s?[a-z]{4}',
  'ایزی پیسہ|جیز کیش|اکاؤنٹ نمبر',
].map((p) => RegExp(p, caseSensitive: false, unicode: true)).toList();

bool looksRisky(String text) => _risky.any((r) => r.hasMatch(text));

/// The newest message a customer should be careful with, or null. Owners don't get the tip.
ChatMessage? safetyTipFor(List<ChatMessage> messages, {required bool iAmTheBusiness}) {
  if (iAmTheBusiness) return null;
  for (final m in messages.reversed) {
    if (!m.isMine && m.fromBusiness && !m.deleted && looksRisky(m.body)) return m;
  }
  return null;
}
