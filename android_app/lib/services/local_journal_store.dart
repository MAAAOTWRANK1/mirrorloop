import '../models/telemetry_event.dart';

/// In-memory local journal for Week 3 (easily backed by SQLite/Hive in Week 4).
/// Computes today's 24-hour mini timeline directly from logged events and enforces
/// the anti-burnout cap of max 3 Small Wins per day.
class LocalJournalStore {
  static const int maxSmallWinsPerDay = 3;

  final List<TelemetryEvent> _events = [];
  int _smallWinsToday = 0;

  List<TelemetryEvent> get events => List.unmodifiable(_events);
  int get smallWinsToday => _smallWinsToday;
  bool get reachedDailyWinCap => _smallWinsToday >= maxSmallWinsPerDay;

  void record(TelemetryEvent event) {
    _events.add(event);
    if (event.eventTag == EventTag.smallWinDone) {
      _smallWinsToday = (_smallWinsToday + 1).clamp(0, maxSmallWinsPerDay);
    }
  }

  /// Returns 24 hourly state integers: 0=quiet, 1=focus, 2=elevated, 3=high-risk.
  List<int> computeHourlyTimeline() {
    final states = List<int>.filled(24, 0);
    for (final ev in _events) {
      final h = ev.tsBucketUtc.toLocal().hour.clamp(0, 23);
      int nextState = 0;
      if (ev.eventTag == EventTag.slipReset || ev.isIncognitoSession || ev.switchCount >= 8) {
        nextState = 3;
      } else if (ev.eventTag == EventTag.urge ||
          (ev.moodTap != null && ev.moodTap != MoodTap.focused) ||
          ev.switchCount >= 5) {
        nextState = 2;
      } else if (ev.appCategory == AppCategory.coding ||
          ev.appCategory == AppCategory.study ||
          ev.moodTap == MoodTap.focused ||
          ev.eventTag == EventTag.smallWinDone) {
        nextState = 1;
      }
      // Preserve highest-signal state inside each hour bucket.
      if (nextState > states[h]) {
        states[h] = nextState;
      }
    }
    return states;
  }

  int totalFocusMinutes() {
    var sec = 0;
    for (final ev in _events) {
      if (ev.appCategory == AppCategory.coding ||
          ev.appCategory == AppCategory.study ||
          ev.eventTag == EventTag.smallWinDone) {
        sec += ev.durationSec;
      }
    }
    return sec ~/ 60;
  }
}
