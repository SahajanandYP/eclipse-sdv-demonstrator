import 'package:flutter/foundation.dart';
import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:provider/provider.dart';

import 'driver_service.dart';
import 'screens/home_shell.dart';
import 'screens/sign_in_screen.dart';
import 'theme.dart';

void main() {
  WidgetsFlutterBinding.ensureInitialized();
  SystemChrome.setSystemUIOverlayStyle(const SystemUiOverlayStyle(
    statusBarColor: Colors.transparent,
    statusBarIconBrightness: Brightness.light,
    systemNavigationBarColor: bg,
  ));
  runApp(ChangeNotifierProvider(create: (_) => DriverService()..restore(), child: const MyVehicleApp()));
}

class MyVehicleApp extends StatelessWidget {
  const MyVehicleApp({super.key});

  @override
  Widget build(BuildContext context) {
    final state = context.select<DriverService, (bool, bool)>((s) => (s.restoring, s.signedIn));
    return MaterialApp(
      title: 'My Vehicle',
      debugShowCheckedModeBanner: false,
      theme: appTheme(),
      // In a wide browser window keep the phone layout, centred.
      builder: (context, child) => !kIsWeb
          ? child!
          : ColoredBox(
              color: Colors.black,
              child: Center(child: ConstrainedBox(constraints: const BoxConstraints(maxWidth: 430), child: child)),
            ),
      home: state.$2
          ? const HomeShell()
          : state.$1
              ? const Scaffold(body: Center(child: CircularProgressIndicator()))
              : const SignInScreen(),
    );
  }
}
