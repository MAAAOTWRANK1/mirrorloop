import 'package:flutter_test/flutter_test.dart';
import 'package:mirrorloop_android/main.dart';
import 'package:mirrorloop_android/models/telemetry_event.dart';
import 'package:mirrorloop_android/services/local_journal_store.dart';
import 'package:mirrorloop_android/services/package_category_mapper.dart';
import 'package:mirrorloop_android/services/sync_service.dart';

void main() {
  test('PackageCategoryMapper strips raw package info into coarse categories', () {
    expect(PackageCategoryMapper.mapPackage('com.android.chrome'), AppCategory.browser);
    expect(PackageCategoryMapper.mapPackage('com.instagram.android'), AppCategory.social);
    expect(PackageCategoryMapper.mapPackage('com.google.android.youtube'), AppCategory.video);
    expect(PackageCategoryMapper.mapPackage('com.github.android'), AppCategory.coding);
    expect(PackageCategoryMapper.mapPackage('md.obsidian'), AppCategory.study);
    expect(PackageCategoryMapper.mapPackage('com.whatsapp'), AppCategory.chat);
    expect(PackageCategoryMapper.mapPackage('com.random.game'), AppCategory.other);
  });

  test('TelemetryEvent JSON enforces strict privacy allowlist (no URL or package)', () {
    final ev = TelemetryEvent(
      tsBucketUtc: DateTime.utc(2027, 1, 5, 23, 40),
      appCategory: AppCategory.browser,
      switchCount: 9,
      durationSec: 180,
      isNight: true,
      moodTap: MoodTap.lonely,
      eventTag: EventTag.slipReset,
    );
    final json = ev.toApiJson();
    expect(json.containsKey('url'), isFalse);
    expect(json.containsKey('title'), isFalse);
    expect(json.containsKey('packageName'), isFalse);
    expect(json['event_tag'], 'slip_reset');
    expect(json['mood_tap'], 'lonely');
  });

  test('MirrorSyncService produces Gentle vs Data tone output', () {
    final gentle = MirrorSyncService.buildLocalFeedback(
      hourLocal: 23,
      recentSwitches10m: 9,
      tone: MirrorTone.gentle,
      moodTap: MoodTap.lonely,
    );
    final data = MirrorSyncService.buildLocalFeedback(
      hourLocal: 23,
      recentSwitches10m: 9,
      tone: MirrorTone.data,
      moodTap: MoodTap.lonely,
    );
    expect(gentle.riskLevel, 'high');
    expect(gentle.message, contains('Hey'));
    expect(data.message, contains('switches_10m=9'));
  });

  testWidgets('Home screen renders Card Feed and switches Gentle <-> Data tone', (tester) async {
    await tester.pumpWidget(const MirrorLoopApp());
    expect(find.text('MirrorLoop'), findsOneWidget);
    expect(find.text("Today's Mini Timeline"), findsOneWidget);
    expect(find.text('Quick Check-In (1 Tap)'), findsOneWidget);
    expect(find.text('ONE SMALL WIN'), findsOneWidget);
    expect(find.text('Need a reset'), findsOneWidget);
    expect(find.text('Calm Mirror'), findsOneWidget);

    await tester.tap(find.text('Data'));
    await tester.pumpAndSettle();
    expect(find.text('RISK WINDOW'), findsOneWidget);
  });

  test('LocalJournalStore caps daily small wins at 3 and maps timeline states', () {
    final store = LocalJournalStore();
    for (var i = 0; i < 5; i++) {
      store.record(
        TelemetryEvent(
          tsBucketUtc: DateTime.utc(2027, 1, 6, 10 + i),
          appCategory: AppCategory.coding,
          durationSec: 900,
          eventTag: EventTag.smallWinDone,
        ),
      );
    }
    expect(store.smallWinsToday, 3);
    expect(store.reachedDailyWinCap, isTrue);

    store.record(
      TelemetryEvent(
        tsBucketUtc: DateTime.utc(2027, 1, 6, 23),
        appCategory: AppCategory.browser,
        switchCount: 10,
        isNight: true,
        eventTag: EventTag.slipReset,
      ),
    );
    final timeline = store.computeHourlyTimeline();
    expect(timeline.length, 24);
    expect(timeline[DateTime.utc(2027, 1, 6, 23).toLocal().hour], 3);
  });
}
