package com.mirrorloop

import android.app.AppOpsManager
import android.app.job.JobInfo
import android.app.job.JobParameters
import android.app.job.JobScheduler
import android.app.job.JobService
import android.app.usage.UsageEvents
import android.app.usage.UsageStatsManager
import android.content.ComponentName
import android.content.Context
import android.os.Build
import android.os.Process
import org.json.JSONArray
import org.json.JSONObject
import java.io.OutputStreamWriter
import java.net.HttpURLConnection
import java.net.URL
import java.text.SimpleDateFormat
import java.util.Calendar
import java.util.Date
import java.util.Locale
import java.util.TimeZone
import kotlin.concurrent.thread

/**
 * Repeatable Android background job (every 15 min via built-in JobScheduler).
 *
 * Fixes applied:
 * 1. Persisted across reboot (`setPersisted(true)` + `RECEIVE_BOOT_COMPLETED`).
 * 2. True delta computation from `UsageEvents` (`lastSyncMs` -> `nowMs`), avoiding
 *    `INTERVAL_DAILY` cumulative double-counting.
 * 3. API 23-28 compatible `hasUsageAccess` (`Build.VERSION.SDK_INT >= Q` guard).
 * 4. Optional `X-API-Key` header support loaded from SharedPreferences.
 */
class MirrorSyncJobService : JobService() {

    companion object {
        const val JOB_ID = 7042
        const val PREFS_NAME = "mirrorloop_prefs"
        const val KEY_SERVER_URL = "server_url"
        const val KEY_API_KEY = "api_key"
        const val KEY_QUEUE_JSON = "offline_queue_json"
        const val KEY_LAST_COLLECT_MS = "last_collect_ms"
        const val DEFAULT_SERVER_URL = "http://10.0.2.2:8000"
        private const val INTERVAL_MS = 15 * 60_000L
        private const val MAX_LOOKBACK_MS = 24 * 60 * 60_000L

        fun schedulePeriodic(context: Context) {
            val scheduler = context.getSystemService(Context.JOB_SCHEDULER_SERVICE) as JobScheduler
            val component = ComponentName(context, MirrorSyncJobService::class.java)
            val info = JobInfo.Builder(JOB_ID, component)
                .setRequiredNetworkType(JobInfo.NETWORK_TYPE_ANY)
                .setPeriodic(INTERVAL_MS)
                .setPersisted(true)
                .build()
            scheduler.schedule(info)
        }

        fun hasUsageAccess(context: Context): Boolean {
            val appOps = context.getSystemService(Context.APP_OPS_SERVICE) as AppOpsManager
            val mode = if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.Q) {
                appOps.unsafeCheckOpNoThrow(
                    AppOpsManager.OPSTR_GET_USAGE_STATS,
                    Process.myUid(),
                    context.packageName
                )
            } else {
                @Suppress("DEPRECATION")
                appOps.checkOpNoThrow(
                    AppOpsManager.OPSTR_GET_USAGE_STATS,
                    Process.myUid(),
                    context.packageName
                )
            }
            return mode == AppOpsManager.MODE_ALLOWED
        }

        fun mapPackageToCategory(pkg: String): String {
            val p = pkg.lowercase(Locale.ROOT).trim()
            return when {
                p in setOf(
                    "com.android.chrome", "org.mozilla.firefox", "com.brave.browser",
                    "com.opera.browser", "com.microsoft.emmx", "com.duckduckgo.mobile.android"
                ) || p.contains("browser") || p.contains("chrome") || p.contains("firefox") -> "browser"
                p in setOf(
                    "com.instagram.android", "com.zhiliaoapp.musically",
                    "com.twitter.android", "com.reddit.frontpage", "com.facebook.katana"
                ) || p.contains("social") || p.contains("insta") || p.contains("reddit") -> "social"
                p in setOf(
                    "com.google.android.youtube", "tv.twitch.android.app", "com.netflix.mediaclient"
                ) || p.contains("video") || p.contains("tube") -> "video"
                p in setOf(
                    "com.whatsapp", "org.telegram.messenger", "com.discord"
                ) || p.contains("msg") || p.contains("chat") || p.contains("mail") -> "chat"
                p in setOf("com.github.android", "com.termux")
                    || p.contains("code") || p.contains("git") || p.contains("ide") -> "coding"
                p in setOf(
                    "notion.id", "md.obsidian", "com.google.android.apps.docs", "com.duolingo"
                ) || p.contains("learn") || p.contains("study") || p.contains("anki") -> "study"
                else -> "other"
            }
        }

        /**
         * Computes non-overlapping foreground duration & switch deltas strictly between
         * `startTimeMs` and `endTimeMs` using `UsageEvents` (no INTERVAL_DAILY double-counting).
         */
        fun computeDeltaUsage(
            context: Context,
            startTimeMs: Long,
            endTimeMs: Long
        ): List<Map<String, Any>> {
            if (!hasUsageAccess(context) || endTimeMs <= startTimeMs) return emptyList()
            val manager = context.getSystemService(Context.USAGE_STATS_SERVICE) as UsageStatsManager
            val events = manager.queryEvents(startTimeMs, endTimeMs)
            val ev = UsageEvents.Event()

            val activeStart = mutableMapOf<String, Long>()
            val durationsMs = mutableMapOf<String, Long>()
            val switches = mutableMapOf<String, Int>()

            while (events.hasNextEvent()) {
                events.getNextEvent(ev)
                val pkg = ev.packageName ?: continue
                when (ev.eventType) {
                    UsageEvents.Event.ACTIVITY_RESUMED -> {
                        switches[pkg] = (switches[pkg] ?: 0) + 1
                        activeStart[pkg] = ev.timeStamp
                    }
                    UsageEvents.Event.ACTIVITY_PAUSED,
                    UsageEvents.Event.ACTIVITY_STOPPED -> {
                        val started = activeStart.remove(pkg)
                        if (started != null && ev.timeStamp > started) {
                            durationsMs[pkg] = (durationsMs[pkg] ?: 0L) + (ev.timeStamp - started)
                        }
                    }
                }
            }

            // Close any app still in foreground at endTimeMs
            for ((pkg, started) in activeStart) {
                if (endTimeMs > started) {
                    durationsMs[pkg] = (durationsMs[pkg] ?: 0L) + (endTimeMs - started)
                }
            }

            val allPkgs = (durationsMs.keys + switches.keys)
            return allPkgs.mapNotNull { pkg ->
                val durSec = ((durationsMs[pkg] ?: 0L) / 1000L).toInt()
                val sw = switches[pkg] ?: 0
                if (durSec <= 0 && sw <= 0) {
                    null
                } else {
                    mapOf(
                        "packageName" to pkg,
                        "durationSec" to durSec.coerceIn(0, 3600),
                        "switchCount" to sw.coerceIn(0, 500)
                    )
                }
            }
        }

        private fun utcIsoNowBucket(): String {
            val fmt = SimpleDateFormat("yyyy-MM-dd'T'HH:mm:00'Z'", Locale.US)
            fmt.timeZone = TimeZone.getTimeZone("UTC")
            return fmt.format(Date())
        }

        fun collectAndFlush(context: Context): Boolean {
            val prefs = context.getSharedPreferences(PREFS_NAME, Context.MODE_PRIVATE)
            val baseUrl = (prefs.getString(KEY_SERVER_URL, DEFAULT_SERVER_URL) ?: DEFAULT_SERVER_URL)
                .trimEnd('/')
            val apiKey = (prefs.getString(KEY_API_KEY, "") ?: "").trim()
            val nowMs = System.currentTimeMillis()
            val defaultStart = nowMs - INTERVAL_MS
            val lastCollect = prefs.getLong(KEY_LAST_COLLECT_MS, defaultStart)
                .coerceIn(nowMs - MAX_LOOKBACK_MS, nowMs)

            val queue = try {
                JSONArray(prefs.getString(KEY_QUEUE_JSON, "[]") ?: "[]")
            } catch (_: Exception) {
                JSONArray()
            }

            if (hasUsageAccess(context)) {
                val deltas = computeDeltaUsage(context, lastCollect, nowMs)
                val catDurations = mutableMapOf<String, Int>()
                val catSwitches = mutableMapOf<String, Int>()

                for (row in deltas) {
                    val pkg = row["packageName"] as? String ?: continue
                    val dur = row["durationSec"] as? Int ?: 0
                    val sw = row["switchCount"] as? Int ?: 0
                    val cat = mapPackageToCategory(pkg)
                    catDurations[cat] = (catDurations[cat] ?: 0) + dur
                    catSwitches[cat] = (catSwitches[cat] ?: 0) + sw
                }

                val hourLocal = Calendar.getInstance().get(Calendar.HOUR_OF_DAY)
                val isNight = hourLocal >= 23 || hourLocal <= 5
                val tsBucket = utcIsoNowBucket()
                for ((cat, dur) in catDurations) {
                    val sw = catSwitches[cat] ?: 0
                    queue.put(
                        JSONObject().apply {
                            put("device_type", "android")
                            put("ts_bucket", tsBucket)
                            put("app_category", cat)
                            put("switch_count", sw.coerceIn(0, 500))
                            put("duration_sec", dur.coerceIn(0, 3600))
                            put("is_night", isNight)
                            put("is_incognito_session", false)
                        }
                    )
                }
                // Advance watermark ONLY after successfully snapshotting the delta
                prefs.edit().putLong(KEY_LAST_COLLECT_MS, nowMs).apply()
            }

            if (queue.length() == 0) return true

            val trimmed = JSONArray()
            val startIdx = (queue.length() - 300).coerceAtLeast(0)
            for (i in startIdx until queue.length()) {
                trimmed.put(queue.get(i))
            }

            return try {
                val url = URL("$baseUrl/api/v1/events/batch")
                val conn = (url.openConnection() as HttpURLConnection).apply {
                    requestMethod = "POST"
                    connectTimeout = 5000
                    readTimeout = 5000
                    doOutput = true
                    setRequestProperty("Content-Type", "application/json")
                    if (apiKey.isNotEmpty()) {
                        setRequestProperty("X-API-Key", apiKey)
                    }
                }
                val body = JSONObject().put("events", trimmed).toString()
                OutputStreamWriter(conn.outputStream, Charsets.UTF_8).use { it.write(body) }
                val code = conn.responseCode
                conn.disconnect()
                if (code in 200..299) {
                    prefs.edit().putString(KEY_QUEUE_JSON, "[]").apply()
                    true
                } else {
                    prefs.edit().putString(KEY_QUEUE_JSON, trimmed.toString()).apply()
                    false
                }
            } catch (_: Exception) {
                prefs.edit().putString(KEY_QUEUE_JSON, trimmed.toString()).apply()
                false
            }
        }
    }

    override fun onStartJob(params: JobParameters?): Boolean {
        thread {
            val ok = collectAndFlush(applicationContext)
            jobFinished(params, !ok)
        }
        return true
    }

    override fun onStopJob(params: JobParameters?): Boolean = true
}
