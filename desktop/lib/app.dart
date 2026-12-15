import 'package:flutter/material.dart';
import 'package:shared_preferences/shared_preferences.dart';

import 'screens/login_screen.dart';
import 'screens/home_screen.dart';
import 'screens/employee_portal_screen.dart';
import 'services/api_client.dart';

class RxTeamHrApp extends StatefulWidget {
  const RxTeamHrApp({super.key});

  @override
  State<RxTeamHrApp> createState() => _RxTeamHrAppState();
}

class _RxTeamHrAppState extends State<RxTeamHrApp> {
  // Application configuration
  static const String appName = 'RX-TEAM HR';

  static const String _languageKey = 'rx_hr_language';
  static const String _themeKey = 'rx_hr_dark_mode';
  final _scaffoldMessengerKey = GlobalKey<ScaffoldMessengerState>();

  // Application state
  bool isArabic = true;
  bool darkMode = true;
  bool isInitializing = true;

  String? accessToken;
  String? email;
  String? role;

  late final ApiClient api;

  @override
  void initState() {
    super.initState();

    api = ApiClient();
    api.sessionExpired.addListener(_handleSessionExpired);

    _initializeApp();
  }

  @override
  void dispose() {
    api.sessionExpired.removeListener(_handleSessionExpired);
    api.dispose();
    super.dispose();
  }

  void _handleSessionExpired() {
    if (!api.sessionExpired.value || accessToken == null || !mounted) return;
    setState(() {
      accessToken = null;
      email = null;
      role = null;
    });
  }

  // Initialize application settings
  Future<void> _initializeApp() async {
    try {
      final preferences = await SharedPreferences.getInstance();

      if (!mounted) return;

      setState(() {
        isArabic = preferences.getBool(_languageKey) ?? true;
        darkMode = preferences.getBool(_themeKey) ?? true;
        isInitializing = false;
      });
    } catch (_) {
      if (!mounted) return;

      setState(() {
        isInitializing = false;
      });
    }
  }

  // Save language settings
  Future<void> _changeLanguage(bool arabic) async {
    if (isArabic == arabic) return;

    setState(() {
      isArabic = arabic;
    });

    final preferences = await SharedPreferences.getInstance();

    await preferences.setBool(_languageKey, arabic);
  }

  // Change application theme
  Future<void> _toggleTheme() async {
    setState(() {
      darkMode = !darkMode;
    });

    final preferences = await SharedPreferences.getInstance();

    await preferences.setBool(_themeKey, darkMode);
  }

  // Login callback
  void _onLogin(String token, String username) {
    if (token.trim().isEmpty) return;

    setState(() {
      accessToken = token;
      email = username;
      role = null;
    });
    api.getMe(token).then((profile) {
      if (!mounted) return;
      final active = profile['active_company'];
      String? nextRole;
      if (active is Map) nextRole = active['role']?.toString();
      if (nextRole == null) {
        final companies = profile['companies'];
        if (companies is List && companies.isNotEmpty && companies.first is Map) {
          final companyId = companies.first['company_id'];
          final id = companyId is int
              ? companyId
              : int.tryParse(companyId?.toString() ?? '');
          if (id != null) {
            api.chooseCompany(token, id).then((_) {
              api.getMe(token).then((selectedProfile) {
                if (!mounted) return;
                final selected = selectedProfile['active_company'];
                setState(() {
                  role = selected is Map ? selected['role']?.toString() : null;
                });
              }).catchError((_) {});
            }).catchError((_) {});
            return;
          }
        }
      }
      setState(() => role = nextRole);
    }).catchError((_) {});
  }

  // Logout callback
  Future<void> _logout() async {
    var sessionRevoked = true;
    try {
      await api.logout();
    } on ApiException {
      sessionRevoked = false;
    } finally {
      if (mounted) {
        setState(() {
          accessToken = null;
          email = null;
        });
      }
    }
    if (!sessionRevoked) {
      _scaffoldMessengerKey.currentState?.showSnackBar(
        SnackBar(
          content: Text(
            isArabic
                ? 'تم تسجيل الخروج محلياً، وتعذر إبطال الجلسة على الخادم.'
                : 'Signed out locally, but the server could not revoke this session.',
          ),
        ),
      );
    }
  }

  // Light theme
  ThemeData _buildLightTheme() {
    return ThemeData(
      useMaterial3: true,
      brightness: Brightness.light,
      colorScheme: ColorScheme.fromSeed(
        seedColor: const Color(0xFF00B879),
        brightness: Brightness.light,
      ),
      scaffoldBackgroundColor: const Color(0xFFF5F7FA),
      appBarTheme: const AppBarTheme(
        centerTitle: false,
        elevation: 0,
        backgroundColor: Colors.white,
        foregroundColor: Color(0xFF17212B),
      ),
      cardTheme: CardThemeData(
        elevation: 0,
        color: Colors.white,
        shape: RoundedRectangleBorder(
          borderRadius: BorderRadius.circular(16),
        ),
      ),
      inputDecorationTheme: InputDecorationTheme(
        filled: true,
        fillColor: const Color(0xFFF5F7FA),
        border: OutlineInputBorder(
          borderRadius: BorderRadius.circular(12),
          borderSide: BorderSide.none,
        ),
      ),
    );
  }

  // Dark theme
  ThemeData _buildDarkTheme() {
    return ThemeData(
      useMaterial3: true,
      brightness: Brightness.dark,
      colorScheme: ColorScheme.fromSeed(
        seedColor: const Color(0xFF00D084),
        brightness: Brightness.dark,
      ),
      scaffoldBackgroundColor: const Color(0xFF101820),
      appBarTheme: const AppBarTheme(
        centerTitle: false,
        elevation: 0,
        backgroundColor: Color(0xFF17232D),
        foregroundColor: Colors.white,
      ),
      cardTheme: CardThemeData(
        elevation: 0,
        color: const Color(0xFF1B2935),
        shape: RoundedRectangleBorder(
          borderRadius: BorderRadius.circular(16),
        ),
      ),
      inputDecorationTheme: InputDecorationTheme(
        filled: true,
        fillColor: const Color(0xFF253541),
        border: OutlineInputBorder(
          borderRadius: BorderRadius.circular(12),
          borderSide: BorderSide.none,
        ),
      ),
    );
  }

  // Loading screen
  Widget _buildLoadingScreen() {
    return MaterialApp(
      debugShowCheckedModeBanner: false,
      title: appName,
      theme: _buildDarkTheme(),
      home: const Scaffold(
        body: Center(
          child: Column(
            mainAxisSize: MainAxisSize.min,
            children: [
              CircularProgressIndicator(),
              SizedBox(height: 20),
              Text(
                'RX-TEAM HR',
                style: TextStyle(
                  fontSize: 20,
                  fontWeight: FontWeight.bold,
                  letterSpacing: 2,
                ),
              ),
            ],
          ),
        ),
      ),
    );
  }

  @override
  Widget build(BuildContext context) {
    if (isInitializing) {
      return _buildLoadingScreen();
    }

    return MaterialApp(
      debugShowCheckedModeBanner: false,
      title: appName,
      scaffoldMessengerKey: _scaffoldMessengerKey,

      theme: _buildLightTheme(),
      darkTheme: _buildDarkTheme(),

      themeMode: darkMode ? ThemeMode.dark : ThemeMode.light,

      locale: Locale(isArabic ? 'ar' : 'en'),

      builder: (context, child) {
        return Directionality(
          textDirection:
              isArabic ? TextDirection.rtl : TextDirection.ltr,
          child: child ?? const SizedBox.shrink(),
        );
      },

      home: accessToken == null
          ? LoginScreen(
              api: api,
              isArabic: isArabic,
              onLocale: _changeLanguage,
              onTheme: _toggleTheme,
              onLogin: _onLogin,
            )
          : role == 'employee'
              ? EmployeePortalScreen(
                  api: api,
                  token: accessToken!,
                  email: email!,
                  isArabic: isArabic,
                  onLogout: _logout,
                )
              : HomeScreen(
                  api: api,
                  token: accessToken!,
                  email: email!,
                  isArabic: isArabic,
                  onLogout: _logout,
                ),
    );
  }
}
