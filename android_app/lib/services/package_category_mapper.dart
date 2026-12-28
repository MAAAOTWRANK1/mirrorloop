import '../models/telemetry_event.dart';

/// Maps raw Android package IDs to coarse categories **on-device**.
/// Raw package names are discarded immediately after mapping.
class PackageCategoryMapper {
  static const Map<String, AppCategory> _exactMap = {
    // Browsers
    'com.android.chrome': AppCategory.browser,
    'org.mozilla.firefox': AppCategory.browser,
    'com.brave.browser': AppCategory.browser,
    'com.opera.browser': AppCategory.browser,
    'com.microsoft.emmx': AppCategory.browser,
    'com.duckduckgo.mobile.android': AppCategory.browser,
    // Social
    'com.instagram.android': AppCategory.social,
    'com.zhiliaoapp.musically': AppCategory.social, // TikTok
    'com.twitter.android': AppCategory.social,
    'com.reddit.frontpage': AppCategory.social,
    'com.facebook.katana': AppCategory.social,
    // Video
    'com.google.android.youtube': AppCategory.video,
    'tv.twitch.android.app': AppCategory.video,
    'com.netflix.mediaclient': AppCategory.video,
    // Chat
    'com.whatsapp': AppCategory.chat,
    'org.telegram.messenger': AppCategory.chat,
    'com.discord': AppCategory.chat,
    // Study & Coding
    'com.github.android': AppCategory.coding,
    'com.termux': AppCategory.coding,
    'notion.id': AppCategory.study,
    'md.obsidian': AppCategory.study,
    'com.google.android.apps.docs': AppCategory.study,
    'com.duolingo': AppCategory.study,
  };

  static AppCategory mapPackage(String packageName) {
    final lower = packageName.toLowerCase().trim();
    final exact = _exactMap[lower];
    if (exact != null) return exact;

    if (lower.contains('browser') || lower.contains('chrome') || lower.contains('firefox')) {
      return AppCategory.browser;
    }
    if (lower.contains('code') || lower.contains('git') || lower.contains('ide')) {
      return AppCategory.coding;
    }
    if (lower.contains('learn') || lower.contains('study') || lower.contains('anki')) {
      return AppCategory.study;
    }
    if (lower.contains('video') || lower.contains('tube')) {
      return AppCategory.video;
    }
    if (lower.contains('social') || lower.contains('insta') || lower.contains('reddit')) {
      return AppCategory.social;
    }
    if (lower.contains('msg') || lower.contains('chat') || lower.contains('mail')) {
      return AppCategory.chat;
    }
    return AppCategory.other;
  }
}
