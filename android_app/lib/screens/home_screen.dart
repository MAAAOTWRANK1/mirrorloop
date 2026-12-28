import 'dart:async';
import 'dart:convert';

import 'package:flutter/material.dart';

import '../models/telemetry_event.dart';
import '../services/local_journal_store.dart';
import '../services/sync_service.dart';
import '../services/usage_stats_bridge.dart';
import '../theme/mirror_theme.dart';

class MirrorHomeScreen extends StatefulWidget {
  const MirrorHomeScreen({super.key, this.onToggleTheme, this.isDark = true});

  final VoidCallback? onToggleTheme;
  final bool isDark;

  @override
  State<MirrorHomeScreen> createState() => _MirrorHomeScreenState();
}

class _MirrorHomeScreenState extends State<MirrorHomeScreen> with WidgetsBindingObserver {
  final _bridge = UsageStatsBridge();
  final _sync = MirrorSyncService();
  final _journal = LocalJournalStore();
  Timer? _autoSyncTimer;

  MirrorTone _tone = MirrorTone.gentle;
  MoodTap? _selectedMood;
  bool _hasUsageAccess = false;
  bool _syncOnline = false;
  bool _smallWinDone = false;
  String _smallWinTitle = 'Run MirrorLoop for 10 min and log 1 honest check-in';
  final int _recentSwitches10m = 6;
  int _focusMinutesToday = 100;

  @override
  void initState() {
    super.initState();
    WidgetsBinding.instance.addObserver(this);
    _initAutoSync();
  }

  @override
  void dispose() {
    WidgetsBinding.instance.removeObserver(this);
    _autoSyncTimer?.cancel();
    super.dispose();
  }

  @override
  void didChangeAppLifecycleState(AppLifecycleState state) {
    if (state == AppLifecycleState.resumed) {
      unawaited(_syncNow(silent: true));
    }
  }

  Future<void> _initAutoSync() async {
    final config = await _bridge.loadServerConfig();
    if (config != null && mounted) {
      setState(() {
        final url = config['url'] ?? '';
        if (url.isNotEmpty) _sync.baseUrl = url;
        _sync.apiKey = config['apiKey'] ?? '';
      });
    }
    await _checkUsageAccess();
    await _syncNow(silent: true);
    // Foreground safety timer alongside native 15-min Android JobScheduler
    _autoSyncTimer = Timer.periodic(
      const Duration(minutes: 5),
      (_) => unawaited(_syncNow(silent: true)),
    );
  }

  List<int> get _hourlyStates {
    // Seed with a calm baseline pattern until real events populate the journal.
    if (_journal.events.isEmpty) {
      return const [
        0, 0, 0, 0, 0, 0, 0, 2, 1, 1, 1, 0, 2, 1, 1, 2, 0, 0, 0, 2, 1, 0, 0, 3,
      ];
    }
    return _journal.computeHourlyTimeline();
  }

  int get _smallWinsToday => _journal.smallWinsToday;

  Future<void> _checkUsageAccess() async {
    final granted = await _bridge.hasUsageAccess();
    if (!mounted) return;
    setState(() => _hasUsageAccess = granted);
  }

  Future<void> _syncNow({bool silent = false}) async {
    final buckets = await _bridge.collectRecentBuckets(windowMinutes: 60);
    _sync.enqueueAll(buckets);
    final ok = await _sync.flushQueue();
    if (!ok) {
      for (final ev in buckets) {
        await _bridge.persistOfflineEventJson(jsonEncode(ev.toApiJson()));
      }
    }
    if (!mounted) return;
    setState(() => _syncOnline = ok);
    if (!silent) {
      _showToast(ok ? 'Synced privacy-safe counts' : 'Queued for auto-sync (${_sync.pendingCount})');
    }
  }

  Future<void> _logMood(MoodTap mood) async {
    final nowUtc = DateTime.now().toUtc();
    final hour = DateTime.now().hour;
    final ev = TelemetryEvent(
      tsBucketUtc: DateTime.utc(nowUtc.year, nowUtc.month, nowUtc.day, nowUtc.hour, nowUtc.minute),
      appCategory: mood == MoodTap.focused ? AppCategory.coding : AppCategory.other,
      isNight: hour >= 23 || hour <= 5,
      moodTap: mood,
    );
    _journal.record(ev);
    _sync.enqueue(ev);
    setState(() => _selectedMood = mood);
    final ok = await _sync.flushQueue();
    if (!ok) {
      await _bridge.persistOfflineEventJson(jsonEncode(ev.toApiJson()));
    }
    if (!mounted) return;
    setState(() => _syncOnline = ok);
    _showToast('Logged: ${mood.name}');
  }

  Future<void> _toggleSmallWin() async {
    if (_smallWinDone) return;
    final nowUtc = DateTime.now().toUtc();
    final ev = TelemetryEvent(
      tsBucketUtc: DateTime.utc(nowUtc.year, nowUtc.month, nowUtc.day, nowUtc.hour, nowUtc.minute),
      appCategory: AppCategory.coding,
      durationSec: 900,
      isNight: DateTime.now().hour >= 23 || DateTime.now().hour <= 5,
      eventTag: EventTag.smallWinDone,
    );
    _journal.record(ev);
    _sync.enqueue(ev);
    setState(() {
      _smallWinDone = true;
      _focusMinutesToday += 15;
    });
    final ok = await _sync.flushQueue();
    if (!ok) {
      await _bridge.persistOfflineEventJson(jsonEncode(ev.toApiJson()));
    }
    if (!mounted) return;
    _showWinCompleteSheet();
  }

  void _showWinCompleteSheet() {
    showModalBottomSheet<void>(
      context: context,
      showDragHandle: true,
      builder: (ctx) => Padding(
        padding: const EdgeInsets.fromLTRB(20, 4, 20, 28),
        child: Column(
          mainAxisSize: MainAxisSize.min,
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Text(
              _journal.reachedDailyWinCap ? 'Daily cap reached (3/3)' : 'Small win logged',
              style: const TextStyle(fontSize: 18, fontWeight: FontWeight.w600),
            ),
            const SizedBox(height: 6),
            Text(
              _journal.reachedDailyWinCap
                  ? 'You hit your healthy cap for today. Protect your energy and rest.'
                  : 'That counts. Want to add 1 more tiny step or stop cleanly for today?',
              style: TextStyle(
                fontSize: 13,
                color: widget.isDark ? MirrorColors.darkTextMuted : MirrorColors.lightTextMuted,
              ),
            ),
            const SizedBox(height: 16),
            Row(
              children: [
                Expanded(
                  child: OutlinedButton(
                    onPressed: () => Navigator.of(ctx).pop(),
                    child: const Text('Stop for today'),
                  ),
                ),
                if (!_journal.reachedDailyWinCap) ...[
                  const SizedBox(width: 10),
                  Expanded(
                    child: FilledButton(
                      onPressed: () {
                        Navigator.of(ctx).pop();
                        _editSmallWin();
                      },
                      child: const Text('Add 1 tiny step'),
                    ),
                  ),
                ],
              ],
            ),
          ],
        ),
      ),
    );
  }

  void _openResetSheet() {
    showModalBottomSheet<void>(
      context: context,
      showDragHandle: true,
      builder: (ctx) {
        final triggers = [
          (MoodTap.bored, 'Boredom / idle'),
          (MoodTap.stuck, 'Stuck on a hard task'),
          (MoodTap.tired, 'Tired / late night'),
          (MoodTap.lonely, 'Lonely / stressed'),
        ];
        return Padding(
          padding: const EdgeInsets.fromLTRB(20, 4, 20, 28),
          child: Column(
            mainAxisSize: MainAxisSize.min,
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              const Text(
                'Need a reset?',
                style: TextStyle(fontSize: 18, fontWeight: FontWeight.w600),
              ),
              const SizedBox(height: 6),
              Text(
                _tone == MirrorTone.gentle
                    ? 'No streak lost and no shame. Tap what triggered it and start fresh.'
                    : 'event=slip_reset · history preserved · select trigger context.',
                style: TextStyle(
                  fontSize: 13,
                  color: widget.isDark ? MirrorColors.darkTextMuted : MirrorColors.lightTextMuted,
                ),
              ),
              const SizedBox(height: 16),
              ...triggers.map(
                (entry) => Padding(
                  padding: const EdgeInsets.only(bottom: 8),
                  child: SizedBox(
                    width: double.infinity,
                    child: OutlinedButton(
                      onPressed: () async {
                        Navigator.of(ctx).pop();
                        final nowUtc = DateTime.now().toUtc();
                        final resetEv = TelemetryEvent(
                          tsBucketUtc: nowUtc,
                          appCategory: AppCategory.browser,
                          isNight: DateTime.now().hour >= 23 || DateTime.now().hour <= 5,
                          moodTap: entry.$1,
                          eventTag: EventTag.slipReset,
                        );
                        _sync.enqueue(resetEv);
                        final ok = await _sync.flushQueue();
                        if (!ok) {
                          await _bridge.persistOfflineEventJson(jsonEncode(resetEv.toApiJson()));
                        }
                        if (!mounted) return;
                        _showToast('Reset logged. Recovery mode on.');
                      },
                      style: OutlinedButton.styleFrom(
                        alignment: Alignment.centerLeft,
                        padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 14),
                      ),
                      child: Text(entry.$2),
                    ),
                  ),
                ),
              ),
            ],
          ),
        );
      },
    );
  }

  void _editSmallWin() {
    final controller = TextEditingController(text: _smallWinTitle);
    showDialog<void>(
      context: context,
      builder: (ctx) => AlertDialog(
        title: const Text('One tiny step'),
        content: TextField(
          controller: controller,
          maxLength: 100,
          decoration: const InputDecoration(
            hintText: 'e.g., Write 1 function or read 2 pages',
          ),
        ),
        actions: [
          TextButton(onPressed: () => Navigator.of(ctx).pop(), child: const Text('Cancel')),
          FilledButton(
            onPressed: () {
              final text = controller.text.trim();
              if (text.isNotEmpty) {
                setState(() {
                  _smallWinTitle = text;
                  _smallWinDone = false;
                });
              }
              Navigator.of(ctx).pop();
            },
            child: const Text('Save'),
          ),
        ],
      ),
    );
  }

  void _editServerUrl() {
    final urlController = TextEditingController(text: _sync.baseUrl);
    final keyController = TextEditingController(text: _sync.apiKey);
    showDialog<void>(
      context: context,
      builder: (ctx) => AlertDialog(
        title: const Text('Server & API Key'),
        content: Column(
          mainAxisSize: MainAxisSize.min,
          children: [
            TextField(
              controller: urlController,
              keyboardType: TextInputType.url,
              decoration: const InputDecoration(
                labelText: 'Server URL',
                hintText: 'http://192.168.1.15:8000',
                helperText: 'Emulator: 10.0.2.2 · Real phone: laptop Wi-Fi IP',
              ),
            ),
            const SizedBox(height: 12),
            TextField(
              controller: keyController,
              obscureText: true,
              decoration: const InputDecoration(
                labelText: 'X-API-Key (optional)',
                hintText: 'Leave blank for local dev',
              ),
            ),
          ],
        ),
        actions: [
          TextButton(onPressed: () => Navigator.of(ctx).pop(), child: const Text('Cancel')),
          FilledButton(
            onPressed: () {
              final next = urlController.text.trim();
              final nextKey = keyController.text.trim();
              if (next.startsWith('http://') || next.startsWith('https://')) {
                final clean = next.replaceAll(RegExp(r'/+$'), '');
                setState(() {
                  _sync.baseUrl = clean;
                  _sync.apiKey = nextKey;
                });
                unawaited(_bridge.persistServerConfig(url: clean, apiKey: nextKey));
                _showToast('Auto-sync updated');
              }
              Navigator.of(ctx).pop();
            },
            child: const Text('Save'),
          ),
        ],
      ),
    );
  }

  void _showToast(String message) {
    ScaffoldMessenger.of(context).showSnackBar(
      SnackBar(
        content: Text(message),
        duration: const Duration(seconds: 2),
        behavior: SnackBarBehavior.floating,
      ),
    );
  }

  @override
  Widget build(BuildContext context) {
    final isDark = widget.isDark;
    final muted = isDark ? MirrorColors.darkTextMuted : MirrorColors.lightTextMuted;
    final border = isDark ? MirrorColors.darkBorder : MirrorColors.lightBorder;
    final subtle = isDark ? MirrorColors.darkSubtle : MirrorColors.lightSubtle;
    final teal = isDark ? MirrorColors.darkSage : MirrorColors.lightSage;
    final amber = isDark ? MirrorColors.darkTerracotta : MirrorColors.lightTerracotta;
    final coral = isDark ? MirrorColors.darkRose : MirrorColors.lightRose;
    final accent = isDark ? MirrorColors.darkSlate : MirrorColors.lightSlate;

    final feedback = MirrorSyncService.buildLocalFeedback(
      hourLocal: DateTime.now().hour,
      recentSwitches10m: _recentSwitches10m,
      tone: _tone,
      moodTap: _selectedMood,
    );

    final riskColor = feedback.riskLevel == 'high'
        ? coral
        : feedback.riskLevel == 'elevated'
            ? amber
            : teal;

    return Scaffold(
      appBar: AppBar(
        backgroundColor: Colors.transparent,
        elevation: 0,
        titleSpacing: 16,
        title: Row(
          children: [
            const Text(
              'MirrorLoop',
              style: TextStyle(
                fontFamily: 'serif',
                fontSize: 22,
                fontWeight: FontWeight.w500,
                letterSpacing: -0.3,
              ),
            ),
            const SizedBox(width: 8),
            Container(
              width: 8,
              height: 8,
              decoration: BoxDecoration(
                color: _syncOnline ? teal : muted.withValues(alpha: 0.5),
                shape: BoxShape.circle,
              ),
            ),
          ],
        ),
        actions: [
          Padding(
            padding: const EdgeInsets.only(right: 4),
            child: SegmentedButton<MirrorTone>(
              showSelectedIcon: false,
              style: ButtonStyle(
                visualDensity: VisualDensity.compact,
                textStyle: WidgetStateProperty.all(const TextStyle(fontSize: 11, fontWeight: FontWeight.w600)),
                side: WidgetStateProperty.all(BorderSide(color: border)),
              ),
              segments: const [
                ButtonSegment(value: MirrorTone.gentle, label: Text('Gentle')),
                ButtonSegment(value: MirrorTone.data, label: Text('Data')),
              ],
              selected: {_tone},
              onSelectionChanged: (sel) => setState(() => _tone = sel.first),
            ),
          ),
          IconButton(
            onPressed: _editServerUrl,
            tooltip: 'API Server URL',
            icon: const Icon(Icons.settings_outlined, size: 19),
          ),
          if (widget.onToggleTheme != null)
            IconButton(
              onPressed: widget.onToggleTheme,
              tooltip: 'Toggle theme',
              icon: Icon(isDark ? Icons.light_mode_outlined : Icons.dark_mode_outlined, size: 19),
            ),
        ],
      ),
      body: SafeArea(
        child: ListView(
          padding: const EdgeInsets.fromLTRB(16, 8, 16, 24),
          children: [
            // 1. Calm Mirror status card (live Gentle <-> Data toggle)
            Card(
              child: Padding(
                padding: const EdgeInsets.all(16),
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Row(
                      mainAxisAlignment: MainAxisAlignment.spaceBetween,
                      children: [
                        Text(
                          _tone == MirrorTone.gentle ? 'Calm Mirror' : 'RISK WINDOW',
                          style: TextStyle(fontSize: 12, fontWeight: FontWeight.w600, color: muted),
                        ),
                        Container(
                          padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 3),
                          decoration: BoxDecoration(
                            color: riskColor.withValues(alpha: 0.14),
                            borderRadius: BorderRadius.circular(999),
                            border: Border.all(color: riskColor.withValues(alpha: 0.35)),
                          ),
                          child: Text(
                            '${feedback.riskLevel.toUpperCase()} · ${feedback.riskScore.toStringAsFixed(2)}',
                            style: TextStyle(
                              fontSize: 11,
                              fontWeight: FontWeight.w600,
                              color: riskColor,
                              fontFeatures: const [FontFeature.tabularFigures()],
                            ),
                          ),
                        ),
                      ],
                    ),
                    const SizedBox(height: 12),
                    Container(
                      width: double.infinity,
                      padding: const EdgeInsets.all(14),
                      decoration: BoxDecoration(
                        color: subtle,
                        borderRadius: BorderRadius.circular(12),
                        border: Border.all(color: border),
                      ),
                      child: Column(
                        crossAxisAlignment: CrossAxisAlignment.start,
                        children: [
                          Text(
                            _tone == MirrorTone.gentle ? '“${feedback.message}”' : feedback.message,
                            style: TextStyle(
                              fontSize: _tone == MirrorTone.gentle ? 15 : 12.5,
                              height: 1.45,
                              fontFamily: _tone == MirrorTone.gentle ? 'serif' : 'monospace',
                              fontStyle: _tone == MirrorTone.gentle ? FontStyle.italic : FontStyle.normal,
                            ),
                          ),
                          const SizedBox(height: 8),
                          Text(
                            feedback.microAction,
                            style: TextStyle(
                              fontSize: 12,
                              color: muted,
                              fontFamily: _tone == MirrorTone.data ? 'monospace' : null,
                            ),
                          ),
                        ],
                      ),
                    ),
                  ],
                ),
              ),
            ),
            const SizedBox(height: 12),

            // 2. Today's Mini Timeline Card
            Card(
              child: Padding(
                padding: const EdgeInsets.all(16),
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Row(
                      mainAxisAlignment: MainAxisAlignment.spaceBetween,
                      children: [
                        const Text(
                          "Today's Mini Timeline",
                          style: TextStyle(fontSize: 14, fontWeight: FontWeight.w600),
                        ),
                        TextButton.icon(
                          onPressed: _hasUsageAccess ? () => _syncNow() : _bridge.openUsageAccessSettings,
                          icon: Icon(
                            _hasUsageAccess ? Icons.autorenew_rounded : Icons.lock_open_rounded,
                            size: 15,
                          ),
                          label: Text(_hasUsageAccess ? 'Auto (15m)' : 'Enable Usage'),
                          style: TextButton.styleFrom(visualDensity: VisualDensity.compact),
                        ),
                      ],
                    ),
                    const SizedBox(height: 10),
                    Row(
                      children: List.generate(24, (hour) {
                        final state = _hourlyStates[hour];
                        final color = state == 1
                            ? teal
                            : state == 2
                                ? amber
                                : state == 3
                                    ? coral
                                    : border;
                        return Expanded(
                          child: Container(
                            height: 16,
                            margin: const EdgeInsets.symmetric(horizontal: 1),
                            decoration: BoxDecoration(
                              color: color,
                              borderRadius: BorderRadius.circular(3),
                            ),
                          ),
                        );
                      }),
                    ),
                    const SizedBox(height: 6),
                    Row(
                      mainAxisAlignment: MainAxisAlignment.spaceBetween,
                      children: [
                        Text('00h', style: TextStyle(fontSize: 10, color: muted, fontFamily: 'monospace')),
                        Text('12h', style: TextStyle(fontSize: 10, color: muted, fontFamily: 'monospace')),
                        Text('23h', style: TextStyle(fontSize: 10, color: muted, fontFamily: 'monospace')),
                      ],
                    ),
                    const SizedBox(height: 12),
                    Text(
                      '${_focusMinutesToday ~/ 60}h ${_focusMinutesToday % 60}m focus · $_recentSwitches10m switches · $_smallWinsToday small win',
                      style: TextStyle(
                        fontSize: 12,
                        color: muted,
                        fontFamily: 'monospace',
                        fontFeatures: const [FontFeature.tabularFigures()],
                      ),
                    ),
                  ],
                ),
              ),
            ),
            const SizedBox(height: 12),

            // 3. 1-Tap Mood Check-In Card
            Card(
              child: Padding(
                padding: const EdgeInsets.all(16),
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    const Text(
                      'Quick Check-In (1 Tap)',
                      style: TextStyle(fontSize: 14, fontWeight: FontWeight.w600),
                    ),
                    const SizedBox(height: 4),
                    Text(
                      'No journaling needed. Tap what matches right now.',
                      style: TextStyle(fontSize: 12, color: muted),
                    ),
                    const SizedBox(height: 12),
                    Wrap(
                      spacing: 8,
                      runSpacing: 8,
                      children: MoodTap.values.map((mood) {
                        final active = _selectedMood == mood;
                        final label = mood.name[0].toUpperCase() + mood.name.substring(1);
                        return ChoiceChip(
                          label: Text(label),
                          selected: active,
                          selectedColor: (mood == MoodTap.focused ? teal : accent).withValues(alpha: 0.18),
                          side: BorderSide(
                            color: active ? (mood == MoodTap.focused ? teal : accent) : border,
                          ),
                          onSelected: (_) => _logMood(mood),
                        );
                      }).toList(),
                    ),
                  ],
                ),
              ),
            ),
            const SizedBox(height: 12),

            // 4. 1-Small-Win Card (Hard Cap: 1 active task)
            Card(
              child: Padding(
                padding: const EdgeInsets.all(16),
                child: Row(
                  crossAxisAlignment: CrossAxisAlignment.center,
                  children: [
                    IconButton(
                      onPressed: _toggleSmallWin,
                      icon: Icon(
                        _smallWinDone ? Icons.check_circle_rounded : Icons.radio_button_unchecked_rounded,
                        color: _smallWinDone ? teal : accent,
                        size: 28,
                      ),
                    ),
                    const SizedBox(width: 4),
                    Expanded(
                      child: Column(
                        crossAxisAlignment: CrossAxisAlignment.start,
                        children: [
                          Text(
                            'ONE SMALL WIN',
                            style: TextStyle(
                              fontSize: 11,
                              fontWeight: FontWeight.w600,
                              color: muted,
                              letterSpacing: 0.4,
                            ),
                          ),
                          const SizedBox(height: 3),
                          Text(
                            _smallWinTitle,
                            style: TextStyle(
                              fontSize: 14,
                              fontWeight: FontWeight.w500,
                              decoration: _smallWinDone ? TextDecoration.lineThrough : null,
                            ),
                          ),
                        ],
                      ),
                    ),
                    IconButton(
                      onPressed: _editSmallWin,
                      tooltip: 'Edit small win',
                      icon: Icon(Icons.edit_outlined, size: 18, color: muted),
                    ),
                  ],
                ),
              ),
            ),
            const SizedBox(height: 20),

            // 5. Calm Footer Recovery Action
            SizedBox(
              width: double.infinity,
              child: OutlinedButton(
                onPressed: _openResetSheet,
                style: OutlinedButton.styleFrom(
                  padding: const EdgeInsets.symmetric(vertical: 14),
                  side: BorderSide(color: border),
                  shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(12)),
                ),
                child: Text(
                  'Need a reset',
                  style: TextStyle(color: muted, fontWeight: FontWeight.w600),
                ),
              ),
            ),
            const SizedBox(height: 12),
            Center(
              child: Text(
                'Zero raw URLs or app titles ever leave this device.',
                style: TextStyle(fontSize: 11, color: muted),
              ),
            ),
          ],
        ),
      ),
    );
  }
}
