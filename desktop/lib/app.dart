import 'package:flutter/material.dart';
import 'screens/login_screen.dart';
import 'screens/home_screen.dart';
import 'services/api_client.dart';

class RxTeamHrApp extends StatefulWidget {
  const RxTeamHrApp({super.key});
  @override
  State<RxTeamHrApp> createState() => _RxTeamHrAppState();
}
class _RxTeamHrAppState extends State<RxTeamHrApp> {
  bool isArabic = true;
  bool darkMode = true;
  String? accessToken;
  String? email;
  final api = ApiClient();

  void onLogin(String token, String username) {
    setState(() { accessToken = token; email = username; });
  }
  void logout() => setState(() { accessToken = null; email = null; });

  @override
  Widget build(BuildContext context) {
    return MaterialApp(
      debugShowCheckedModeBanner: false,
      title: 'RX-TEAM HR',
      themeMode: darkMode ? ThemeMode.dark : ThemeMode.light,
      theme: ThemeData(colorSchemeSeed: const Color(0xFF00B879), brightness: Brightness.light, useMaterial3: true),
      darkTheme: ThemeData(colorSchemeSeed: const Color(0xFF00D084), brightness: Brightness.dark, useMaterial3: true),
      home: accessToken == null
        ? LoginScreen(api: api, isArabic: isArabic, onLocale: (v) => setState(() => isArabic = v),
            onTheme: () => setState(() => darkMode = !darkMode), onLogin: onLogin)
        : HomeScreen(api: api, token: accessToken!, email: email!, isArabic: isArabic, onLogout: logout),
    );
  }
}
