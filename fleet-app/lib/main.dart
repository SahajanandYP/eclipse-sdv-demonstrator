import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:provider/provider.dart';

import 'hub_service.dart';
import 'screens/fleet_screen.dart';
import 'screens/sign_in_screen.dart';

const bg = Color(0xFF0B0E14);
const surface = Color(0xFF131A26);
const accent = Color(0xFF00F0FF);
const good = Color(0xFF3DDC84);
const warn = Color(0xFFFFB020);
const bad = Color(0xFFFF5A5F);
const muted = Color(0xFF8A94A6);

void main() {
  WidgetsFlutterBinding.ensureInitialized();
  SystemChrome.setSystemUIOverlayStyle(const SystemUiOverlayStyle(
    statusBarColor: Colors.transparent,
    statusBarIconBrightness: Brightness.light,
    systemNavigationBarColor: bg,
  ));
  runApp(ChangeNotifierProvider(create: (_) => HubService()..restore(), child: const SdvFleetApp()));
}

class SdvFleetApp extends StatelessWidget {
  const SdvFleetApp({super.key});

  @override
  Widget build(BuildContext context) {
    final signedIn = context.select<HubService, bool>((h) => h.signedIn);
    return MaterialApp(
      title: 'SDV Fleet',
      debugShowCheckedModeBanner: false,
      theme: ThemeData(
        brightness: Brightness.dark,
        scaffoldBackgroundColor: bg,
        colorScheme: const ColorScheme.dark(primary: accent, secondary: Color(0xFF00A3FF), surface: surface),
        cardTheme: const CardThemeData(color: surface, margin: EdgeInsets.zero),
        appBarTheme: const AppBarTheme(backgroundColor: bg, elevation: 0),
      ),
      home: signedIn ? const FleetScreen() : const SignInScreen(),
    );
  }
}
