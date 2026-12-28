/// Privacy-strict telemetry event matching `backend/app/schemas/events.py`.
///
/// By design, NO raw URL, page title, search query, or package name exists on
/// this model so sensitive browsing details can never be serialized or synced.
enum AppCategory { coding, study, browser, social, video, chat, other }

enum MoodTap { bored, stuck, tired, lonely, focused }

enum EventTag { urge, slipReset, smallWinDone }

enum MirrorTone { gentle, data }

extension EventTagWire on EventTag {
  String get wireValue {
    switch (this) {
      case EventTag.urge:
        return 'urge';
      case EventTag.slipReset:
        return 'slip_reset';
      case EventTag.smallWinDone:
        return 'small_win_done';
    }
  }
}

class TelemetryEvent {
  const TelemetryEvent({
    required this.tsBucketUtc,
    required this.appCategory,
    this.switchCount = 0,
    this.durationSec = 0,
    this.isNight = false,
    this.isIncognitoSession = false,
    this.moodTap,
    this.eventTag,
  });

  final DateTime tsBucketUtc;
  final AppCategory appCategory;
  final int switchCount;
  final int durationSec;
  final bool isNight;
  final bool isIncognitoSession;
  final MoodTap? moodTap;
  final EventTag? eventTag;

  Map<String, dynamic> toApiJson() {
    return {
      'device_type': 'android',
      'ts_bucket': tsBucketUtc.toUtc().toIso8601String(),
      'app_category': appCategory.name,
      'switch_count': switchCount,
      'duration_sec': durationSec,
      'is_night': isNight,
      'is_incognito_session': isIncognitoSession,
      if (moodTap != null) 'mood_tap': moodTap!.name,
      if (eventTag != null) 'event_tag': eventTag!.wireValue,
    };
  }
}

class MirrorFeedback {
  const MirrorFeedback({
    required this.riskScore,
    required this.riskLevel,
    required this.tone,
    required this.message,
    required this.microAction,
    required this.topTriggers,
  });

  final double riskScore;
  final String riskLevel; // low | elevated | high
  final MirrorTone tone;
  final String message;
  final String microAction;
  final List<String> topTriggers;
}
