import 'dart:convert';
import 'dart:io';

import '../models/telemetry_event.dart';

/// Offline-first batch queue syncing privacy-safe events to FastAPI.
/// Uses `dart:io` [HttpClient] to avoid unnecessary third-party dependencies.
class MirrorSyncService {
  MirrorSyncService({this.baseUrl = 'http://10.0.2.2:8000', this.apiKey = ''});

  String baseUrl;
  String apiKey;
  final List<TelemetryEvent> _queue = [];

  int get pendingCount => _queue.length;

  void enqueue(TelemetryEvent event) {
    _queue.add(event);
  }

  void enqueueAll(Iterable<TelemetryEvent> events) {
    _queue.addAll(events);
  }

  Future<bool> flushQueue() async {
    if (_queue.isEmpty) return true;
    final batch = List<TelemetryEvent>.from(_queue);

    try {
      final client = HttpClient()..connectionTimeout = const Duration(seconds: 4);
      final req = await client.postUrl(Uri.parse('$baseUrl/api/v1/events/batch'));
      req.headers.contentType = ContentType.json;
      if (apiKey.trim().isNotEmpty) {
        req.headers.set('X-API-Key', apiKey.trim());
      }
      req.write(jsonEncode({'events': batch.map((e) => e.toApiJson()).toList()}));
      final res = await req.close();
      await res.drain<void>();
      client.close();

      if (res.statusCode >= 200 && res.statusCode < 300) {
        _queue.removeRange(0, batch.length);
        return true;
      }
      return false;
    } on Object {
      // Keep queued offline; sync later when server is reachable.
      return false;
    }
  }

  /// Generates local Calm Mirror copy matching `backend/app/services/mirror_rules.py`
  /// so the toggle works instantaneously even offline.
  static MirrorFeedback buildLocalFeedback({
    required int hourLocal,
    required int recentSwitches10m,
    required MirrorTone tone,
    MoodTap? moodTap,
  }) {
    var score = 0.05;
    final triggers = <String>[];

    if (hourLocal >= 23 || hourLocal <= 5) {
      score += 0.25;
      triggers.add('late_night_window');
    }
    if (recentSwitches10m >= 8) {
      score += 0.30;
      triggers.add('rapid_app_switching');
    } else if (recentSwitches10m >= 5) {
      score += 0.15;
      triggers.add('moderate_app_switching');
    }
    if (moodTap != null && moodTap != MoodTap.focused) {
      score += 0.20;
      triggers.add('mood_${moodTap.name}');
    }

    score = score.clamp(0.0, 1.0);
    final level = score >= 0.65
        ? 'high'
        : score >= 0.35
            ? 'elevated'
            : 'low';

    final String message;
    final String action;
    if (tone == MirrorTone.data) {
      final t = triggers.isEmpty ? 'none' : triggers.join(', ');
      message =
          '${hourLocal.toString().padLeft(2, '0')}:00 · switches_10m=$recentSwitches10m · risk=${score.toStringAsFixed(2)} ($level). Signals: $t.';
      action = level == 'high'
          ? 'action=pause_120s | reset_context=true'
          : level == 'elevated'
              ? 'action=break_60s | single_task_cap=1'
              : 'action=maintain_pace | protect_break=true';
    } else if (level == 'high') {
      message =
          "Hey — it's ${hourLocal.toString().padLeft(2, '0')}:00 and you switched apps ${recentSwitches10m}x recently. Usually this is a rough window.";
      action = 'Put the phone down for 2 minutes, drink water, or rest.';
    } else if (level == 'elevated') {
      message = 'Heads up — looks like a mild drift starting. Catching it early saves energy.';
      action = 'Stand up for 60 seconds, then return to just one small step.';
    } else {
      message = 'Everything looks steady right now. Keep a calm, sustainable pace.';
      action = 'Protect your next break so you stay fresh.';
    }

    return MirrorFeedback(
      riskScore: score,
      riskLevel: level,
      tone: tone,
      message: message,
      microAction: action,
      topTriggers: triggers,
    );
  }
}
