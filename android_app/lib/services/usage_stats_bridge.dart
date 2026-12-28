import 'package:flutter/services.dart';

import '../models/telemetry_event.dart';
import 'package_category_mapper.dart';

/// Native bridge to Android `UsageStatsManager`.
/// Converts package names → coarse categories on-device immediately.
class UsageStatsBridge {
  static const MethodChannel _channel = MethodChannel('com.mirrorloop/usage_stats');

  Future<bool> hasUsageAccess() async {
    try {
      final result = await _channel.invokeMethod<bool>('hasUsageAccess');
      return result ?? false;
    } on PlatformException {
      return false;
    } on MissingPluginException {
      return false;
    }
  }

  Future<void> openUsageAccessSettings() async {
    try {
      await _channel.invokeMethod<void>('openUsageAccessSettings');
    } on PlatformException {
      // Ignore on unsupported hosts.
    } on MissingPluginException {
      // Ignore on tests/desktop.
    }
  }

  Future<void> persistServerConfig({required String url, required String apiKey}) async {
    try {
      await _channel.invokeMethod<bool>('setServerConfig', {'url': url, 'apiKey': apiKey});
    } on PlatformException {
      // Ignore on unsupported hosts.
    } on MissingPluginException {
      // Ignore on tests/desktop.
    }
  }

  Future<Map<String, String>?> loadServerConfig() async {
    try {
      final raw = await _channel.invokeMapMethod<String, String>('getServerConfig');
      return raw;
    } on PlatformException {
      return null;
    } on MissingPluginException {
      return null;
    }
  }

  Future<void> persistOfflineEventJson(String eventJson) async {
    try {
      await _channel.invokeMethod<bool>('enqueueNativeEvent', {'eventJson': eventJson});
    } on PlatformException {
      // Ignore on unsupported hosts.
    } on MissingPluginException {
      // Ignore on tests/desktop.
    }
  }

  /// Collects coarse bucketed events for the last [windowMinutes] minutes.
  /// Raw package names never leave this function.
  Future<List<TelemetryEvent>> collectRecentBuckets({int windowMinutes = 60}) async {
    try {
      final raw = await _channel.invokeListMethod<Map<dynamic, dynamic>>(
        'getRecentUsage',
        {'windowMinutes': windowMinutes},
      );
      if (raw == null || raw.isEmpty) return const [];

      final nowUtc = DateTime.now().toUtc();
      final bucket = DateTime.utc(nowUtc.year, nowUtc.month, nowUtc.day, nowUtc.hour, nowUtc.minute);
      final localHour = DateTime.now().hour;
      final isNight = localHour >= 23 || localHour <= 5;

      final durations = <AppCategory, int>{};
      final switches = <AppCategory, int>{};

      for (final row in raw) {
        final pkg = row['packageName'] as String? ?? '';
        final durationSec = (row['durationSec'] as num?)?.toInt() ?? 0;
        final switchCount = (row['switchCount'] as num?)?.toInt() ?? 0;
        if (durationSec <= 0 && switchCount <= 0) continue;

        final category = PackageCategoryMapper.mapPackage(pkg);
        durations[category] = (durations[category] ?? 0) + durationSec;
        switches[category] = (switches[category] ?? 0) + switchCount;
      }

      return durations.entries
          .map(
            (entry) => TelemetryEvent(
              tsBucketUtc: bucket,
              appCategory: entry.key,
              durationSec: entry.value.clamp(0, 3600),
              switchCount: (switches[entry.key] ?? 0).clamp(0, 500),
              isNight: isNight,
            ),
          )
          .toList();
    } on PlatformException {
      return const [];
    } on MissingPluginException {
      return const [];
    }
  }
}
