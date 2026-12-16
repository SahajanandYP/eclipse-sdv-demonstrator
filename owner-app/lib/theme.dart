import 'package:flutter/material.dart';

const bg = Color(0xFF0B0E14);
const surface = Color(0xFF131A26);
const accent = Color(0xFF00E5D0);
const good = Color(0xFF3DDC84);
const warn = Color(0xFFFFB020);
const bad = Color(0xFFFF5A5F);
const muted = Color(0xFF8A94A6);

ThemeData appTheme() => ThemeData(
      brightness: Brightness.dark,
      scaffoldBackgroundColor: bg,
      colorScheme: const ColorScheme.dark(primary: accent, secondary: Color(0xFF00A3FF), surface: surface),
      cardTheme: const CardThemeData(color: surface, margin: EdgeInsets.zero),
      appBarTheme: const AppBarTheme(backgroundColor: bg, elevation: 0),
      navigationBarTheme: const NavigationBarThemeData(backgroundColor: surface),
    );

/// A driver-friendly sentence and advice for each fault code the vehicle can raise.
const faultHelp = <String, (String, String)>{
  'F-CAN-SILENT': ('Vehicle data is not arriving', 'Live readings are paused. If it stays, contact your service team.'),
  'F-CAN-BUSOFF': ('Problem on the vehicle network', 'Contact your service team.'),
  'F-KUKSA-DOWN': ('Vehicle data service stopped', 'It restarts on its own. If it stays, restart the vehicle.'),
  'F-APP-DOWN': ('A vehicle app stopped', 'It restarts on its own. If it stays, contact your service team.'),
  'F-BATT-LOW': ('Battery is low', 'Charge the vehicle soon.'),
  'F-HUB-OFFLINE': ('Vehicle lost its internet connection', 'Check mobile coverage. It reconnects on its own.'),
};
