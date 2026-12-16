// Integration test against tool/mock_owner_hub.py (must be running on 127.0.0.1:8099).
import 'dart:convert';

import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:sdv_driver/attention.dart';
import 'package:sdv_driver/driver_service.dart';
import 'package:sdv_driver/screens/health_screen.dart';
import 'package:shared_preferences/shared_preferences.dart';

const hub = 'http://127.0.0.1:8099';
Future<void> wait([int ms = 1500]) => Future<void>.delayed(Duration(milliseconds: ms));
Future<void> control(String path, [Map<String, dynamic>? body]) => http.post(Uri.parse('$hub/_test/$path'),
    headers: {'Content-Type': 'application/json'}, body: jsonEncode(body ?? {}));

void main() {
  test('owner flow follows the owner API', () async {
    SharedPreferences.setMockInitialValues({});
    final s = DriverService();
    await expectLater(s.signIn(hub, 'owner@x.in', 'wrong'), throwsA(isA<HubException>()));
    await expectLater(s.signIn(hub, 'staff@x.in', 'password-123'),
        throwsA(predicate((e) => e.toString().contains('owner account'))));
    expect(s.signedIn, isFalse);

    await s.signIn(hub, 'owner@x.in', 'password-123');
    expect(s.myVehicles, ['APM-DBW-01']);
    await wait();
    expect(s.link, LinkState.connected);
    final v = s.vehicle!;
    expect(v.online, isTrue);
    expect(v.soc, 86);
    expect(v.gear, 'N'); // 0 is neutral
    expect(v.canSource, 'pcan'); // the summary wins over meta
    expect(v.swVersion, '3.1.5'); // meta says unknown
    expect(v.faults.single['code'], 'F-APP-DOWN', reason: 'asked from the vehicle');
    v.applyFaultEvent('F-APP-DOWN', true, {});
    expect(v.faults, isEmpty);
    expect(v.ota.state, 'offered');
    expect(s.speedHistory, isNotEmpty);
    expect(s.events.single.code, 'F-CAN-SILENT');

    expect(v.brakeApplied, isTrue);
    expect(v.parkBrake, isTrue);
    expect(s.vehicle!.health?.status, 'problem');
    expect(attentionOf(s.vehicle!).single.title, 'Apps Not Running');
    await s.loadHealth();
    await s.loadHealth();
    expect(s.vehicle!.health!.pending, isFalse);
    expect(s.vehicle!.health!.isAi, isTrue);
    await s.ask('Is it safe?');
    expect(s.chatFor('APM-DBW-01').single.answer, contains('fine'));
    await s.ask('turn off');
    expect(s.chatFor('APM-DBW-01').last.error, 'The assistant is not available right now');
    expect(await s.forgotPassword(hub, 'owner@x.in'), contains('code is on its way'));

    // companion lock: state shown only from the vehicle's confirmation
    expect(s.vehicle!.dbw?.auto, isTrue);
    expect(s.vehicle!.lockAvailable, isTrue);
    await s.setLock(true);
    expect(s.lockPending, isTrue);
    await wait(1500);
    expect(s.lockPending, isNull);
    expect(s.vehicle!.lock!.locked, isTrue);
    expect(s.vehicle!.dbw!.brakeApplied, isTrue);
    await control('lock', {'confirm': false});
    s.lockTimeout = const Duration(seconds: 1);
    await s.setLock(false);
    await wait(1800);
    expect(s.lockNote, 'No confirmation from the vehicle');
    expect(s.vehicle!.lock!.locked, isTrue, reason: 'never taken from the tap');
    await control('lock', {'feature': false});
    await s.setLock(false);
    expect(s.lockFeatureOff, contains('APM-DBW-01'), reason: '503 hides the section');
    await control('lock', {'feature': true, 'confirm': true, 'locked': false});

    await s.updateDecision('later', minutes: 60);
    final sent = jsonDecode((await http.get(Uri.parse('$hub/_test/sent'))).body) as List;
    expect(sent.last, {'vid': 'APM-DBW-01', 'action': 'later', 'minutes': 60});

    final report = vehicleReport(await s.check('components'), await s.check('system'));
    expect(report.any((l) => !l.$1 && l.$2.contains('cockpit')), isTrue);
    expect(report.any((l) => l.$2.contains('example')), isFalse);
    final bad = vehicleReport({'services': {'sdv-uplink': 'inactive'}}, {});
    expect(bad.single.$1, isFalse, reason: "'inactive' is not 'active'");

    await expectLater(s.changePassword('password-123', 'short'), throwsA(isA<HubException>()));
    await s.changePassword('password-123', 'password-456');
    await wait();
    await s.refresh(); // works only if the new token was stored
    expect(s.link, LinkState.connected);

    await control('vehicles', {'vehicles': ['APM-DBW-01', 'APM-DBW-07']});
    await wait();
    expect(s.myVehicles, ['APM-DBW-01', 'APM-DBW-07']);
    await s.select('APM-DBW-07');
    await control('vehicles', {'vehicles': ['APM-DBW-01', 'APM-DBW-09']});
    await wait();
    expect(s.myVehicles, ['APM-DBW-01', 'APM-DBW-09'], reason: 'a never-connected vehicle is still mine');
    expect(s.selected, 'APM-DBW-01');
    await control('vehicles', {'vehicles': <String>[]});
    await wait();
    expect(s.myVehicles, isEmpty);
    expect(s.vehicle, isNull);

    await control('expire');
    await wait();
    expect(s.signedIn, isFalse, reason: 'close code 4401 returns to sign-in');

    await s.signIn(hub, 'owner@x.in', 'password-456');
    await wait();
    await control('drop');
    await wait(3000);
    expect(s.signedIn, isFalse, reason: 'a refused handshake with a dead token returns to sign-in');
    await expectLater(s.acceptInvite(hub, 'owner@x.in', 'WRONG-CODE', 'password-789'),
        throwsA(predicate((e) => e.toString().contains('wrong or has expired'))));
    await s.acceptInvite(hub, 'owner@x.in', 'abcd efgh', 'password-789'); // spaces and case are accepted
    expect(s.signedIn, isTrue);
    s.dispose();
  });
}
