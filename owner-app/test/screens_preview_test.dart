// Renders each screen at phone size into test/preview/*.png:  flutter test --update-goldens test/screens_preview_test.dart
@Tags(['preview'])
library;

import 'dart:io';

import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:provider/provider.dart';
import 'package:sdv_driver/driver_service.dart';
import 'package:sdv_driver/models.dart';
import 'package:sdv_driver/screens/home_shell.dart';
import 'package:sdv_driver/theme.dart';

Future<void> loadFonts() async {
  const dir = 'C:/Users/user/dev/flutter/bin/cache/artifacts/material_fonts';
  Future<ByteData> read(String f) async => ByteData.sublistView(await File('$dir/$f').readAsBytes());
  final roboto = FontLoader('Roboto')
    ..addFont(read('Roboto-Regular.ttf'))
    ..addFont(read('Roboto-Medium.ttf'))
    ..addFont(read('Roboto-Bold.ttf'));
  final icons = FontLoader('MaterialIcons')..addFont(read('MaterialIcons-Regular.otf'));
  await roboto.load();
  await icons.load();
}

void main() {
  testWidgets('screens', (tester) async {
    await tester.runAsync(loadFonts);
    tester.view.physicalSize = const Size(1080, 2280);
    tester.view.devicePixelRatio = 2.75;
    final v = Vehicle.empty('APM-DBW-01')
      ..presence = 'online'
      ..meta = {'sw_version': '3.1.5', 'can_source': 'sim'}
      ..applyLive({vssSpeed: 4.2, vssSoc: 86, vssGear: 1, vssSteer: -20, vssThrottle: 35, vssBrake: 0}, null);
    v.hubFaults = [
      {'code': 'F-BATT-LOW', 'severity': 'warning', 'text': 'Traction battery below 15 %'}
    ];
    v.health = HealthReport.fromJson({
      'status': 'attention',
      'headline': 'The battery is low',
      'summary': 'The battery is at 14 %. Charge soon so you are not stranded.',
      'source': 'ai',
      'ai_state': 'ready',
      'items': [
        {'title': 'Battery low', 'text': 'Charge level is 14 %.', 'level': 'warn', 'action': 'Charge the vehicle soon.', 'codes': ['F-BATT-LOW']},
        {'title': 'Connection', 'text': 'Connected and up to date.', 'level': 'ok', 'action': '', 'codes': []},
      ],
    });
    v
      ..hasLockFields = true
      ..dbw = DbwState('auto', false, false, false, false, true)
      ..lock = VehicleLock(true, true, null)
      ..lockAvailable = true;
    v.ota = OtaState.fromJson({
      'state': 'offered',
      'current': {'os': '3.1.5', 'apps': {'vehicle-gateway': '1.1.0'}},
      'offer': {'name': 'Platform 3.2', 'needs_restart': true,
        'modules': [{'type': 'os', 'name': 'leda-os', 'version': '3.2.0', 'size': 188743680}]}
    });
    final service = DriverService()
      ..preview(v,
          [FleetEvent('APM-DBW-01', 'fault', 'F-CAN-SILENT', 'critical', 'cleared', '', DateTime(2026, 11, 30, 18, 4))]);
    await tester.pumpWidget(ChangeNotifierProvider<DriverService>.value(
      value: service,
      child: MaterialApp(
          debugShowCheckedModeBanner: false,
          theme: appTheme().copyWith(textTheme: appTheme().textTheme.apply(fontFamily: 'Roboto')),
          home: const DefaultTextStyle(style: TextStyle(fontFamily: 'Roboto'), child: HomeShell())),
    ));
    await tester.pump(const Duration(seconds: 1));
    for (final (i, label) in [(0, 'Home'), (1, 'Live'), (2, 'Health'), (3, 'Updates'), (4, 'Ask')]) {
      if (i > 0) {
        await tester.tap(find.descendant(of: find.byType(NavigationBar), matching: find.text(label)));
        await tester.pump(const Duration(seconds: 1));
        await tester.pump(const Duration(seconds: 1));
      }
      expect(tester.takeException(), isNull, reason: '$label screen lays out without errors');
      await expectLater(find.byType(MaterialApp), matchesGoldenFile('preview/${label.toLowerCase()}.png'));
    }
  });
}
