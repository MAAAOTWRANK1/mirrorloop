package com.mirrorloop

import android.content.Context
import android.content.Intent
import android.provider.Settings
import io.flutter.embedding.android.FlutterActivity
import io.flutter.embedding.engine.FlutterEngine
import io.flutter.plugin.common.MethodChannel
import org.json.JSONArray
import org.json.JSONObject

/**
 * Native bridge for Android UsageStatsManager delta reads + 15-min JobScheduler sync.
 * Shares API-level-safe usage access check and delta computation with MirrorSyncJobService.
 */
class MainActivity : FlutterActivity() {
    private val channelName = "com.mirrorloop/usage_stats"

    override fun configureFlutterEngine(flutterEngine: FlutterEngine) {
        super.configureFlutterEngine(flutterEngine)
        MirrorSyncJobService.schedulePeriodic(applicationContext)

        val prefs = getSharedPreferences(MirrorSyncJobService.PREFS_NAME, Context.MODE_PRIVATE)
        MethodChannel(flutterEngine.dartExecutor.binaryMessenger, channelName)
            .setMethodCallHandler { call, result ->
                when (call.method) {
                    "hasUsageAccess" -> result.success(MirrorSyncJobService.hasUsageAccess(applicationContext))
                    "openUsageAccessSettings" -> {
                        startActivity(Intent(Settings.ACTION_USAGE_ACCESS_SETTINGS))
                        result.success(null)
                    }
                    "setServerConfig" -> {
                        val url = call.argument<String>("url") ?: MirrorSyncJobService.DEFAULT_SERVER_URL
                        val apiKey = call.argument<String>("apiKey") ?: ""
                        prefs.edit()
                            .putString(MirrorSyncJobService.KEY_SERVER_URL, url)
                            .putString(MirrorSyncJobService.KEY_API_KEY, apiKey)
                            .apply()
                        MirrorSyncJobService.schedulePeriodic(applicationContext)
                        result.success(true)
                    }
                    "getServerConfig" -> {
                        result.success(
                            mapOf(
                                "url" to (prefs.getString(
                                    MirrorSyncJobService.KEY_SERVER_URL,
                                    MirrorSyncJobService.DEFAULT_SERVER_URL
                                ) ?: MirrorSyncJobService.DEFAULT_SERVER_URL),
                                "apiKey" to (prefs.getString(MirrorSyncJobService.KEY_API_KEY, "") ?: "")
                            )
                        )
                    }
                    "enqueueNativeEvent" -> {
                        val eventJson = call.argument<String>("eventJson")
                        if (eventJson != null) {
                            val queue = try {
                                JSONArray(prefs.getString(MirrorSyncJobService.KEY_QUEUE_JSON, "[]") ?: "[]")
                            } catch (_: Exception) {
                                JSONArray()
                            }
                            queue.put(JSONObject(eventJson))
                            prefs.edit().putString(MirrorSyncJobService.KEY_QUEUE_JSON, queue.toString()).apply()
                        }
                        result.success(true)
                    }
                    "getRecentUsage" -> {
                        val nowMs = System.currentTimeMillis()
                        val defaultStart = nowMs - (15 * 60_000L)
                        val startMs = prefs.getLong(MirrorSyncJobService.KEY_LAST_COLLECT_MS, defaultStart)
                            .coerceIn(nowMs - (24 * 60 * 60_000L), nowMs)
                        val deltas = MirrorSyncJobService.computeDeltaUsage(applicationContext, startMs, nowMs)
                        if (MirrorSyncJobService.hasUsageAccess(applicationContext)) {
                            prefs.edit().putLong(MirrorSyncJobService.KEY_LAST_COLLECT_MS, nowMs).apply()
                        }
                        result.success(deltas)
                    }
                    else -> result.notImplemented()
                }
            }
    }
}
