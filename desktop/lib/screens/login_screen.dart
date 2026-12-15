import 'dart:async';

import 'package:flutter/material.dart';
import '../services/api_client.dart';

class LoginScreen extends StatefulWidget {
  final ApiClient api;
  final bool isArabic;
  final ValueChanged<bool> onLocale;
  final VoidCallback onTheme;
  final void Function(String token, String username) onLogin;

  const LoginScreen({
    super.key,
    required this.api,
    required this.isArabic,
    required this.onLocale,
    required this.onTheme,
    required this.onLogin,
  });

  @override
  State<LoginScreen> createState() => _LoginScreenState();
}

class _LoginScreenState extends State<LoginScreen> {
  final username = TextEditingController();
  final password = TextEditingController();
  Timer? _diagnosticsTimer;

  bool busy = false;
  String? error;

  @override
  void initState() {
    super.initState();
    unawaited(widget.api.checkConnection());
    _diagnosticsTimer = Timer.periodic(
      const Duration(seconds: 45),
      (_) => unawaited(widget.api.checkConnection()),
    );
  }

  @override
  void dispose() {
    username.dispose();
    password.dispose();
    _diagnosticsTimer?.cancel();
    super.dispose();
  }

  Future<void> submit() async {
    if (busy) return;

    setState(() {
      busy = true;
      error = null;
    });

    try {
      final result = await widget.api.login(
        username.text.trim(),
        password.text,
      );

      if (!mounted) return;

      widget.onLogin(
        result['access'] as String,
        username.text.trim(),
      );
    } catch (e) {
      if (!mounted) return;

      setState(() {
        error = e.toString().replaceFirst('Exception: ', '');
      });
    } finally {
      if (mounted) {
        setState(() => busy = false);
      }
    }
  }

  @override
  Widget build(BuildContext context) {
    final ar = widget.isArabic;

    final title = ar
        ? 'إدارة أعمالك تبدأ من هنا'
        : 'Manage your people, smarter';

    return Scaffold(
      body: Center(
        child: SingleChildScrollView(
          padding: const EdgeInsets.all(20),
          child: ConstrainedBox(
            constraints: const BoxConstraints(maxWidth: 460),
            child: Card(
              child: Padding(
                padding: const EdgeInsets.all(28),
                child: Column(
                  mainAxisSize: MainAxisSize.min,
                  crossAxisAlignment: CrossAxisAlignment.stretch,
                  children: [
                    Row(
                      mainAxisAlignment: MainAxisAlignment.spaceBetween,
                      children: [
                        const Text(
                          'RX-TEAM HR',
                          style: TextStyle(
                            fontSize: 25,
                            fontWeight: FontWeight.bold,
                          ),
                        ),
                        Wrap(
                          children: [
                            IconButton(
                              tooltip: 'Language',
                              onPressed: () => widget.onLocale(!ar),
                              icon: const Icon(Icons.language),
                            ),
                            IconButton(
                              tooltip: 'Theme',
                              onPressed: widget.onTheme,
                              icon: const Icon(Icons.contrast),
                            ),
                          ],
                        ),
                      ],
                    ),

                    const SizedBox(height: 10),

                    Text(
                      title,
                      style: Theme.of(context).textTheme.titleMedium,
                    ),

                    const SizedBox(height: 24),

                    ValueListenableBuilder<ConnectionStatus>(
                      valueListenable: widget.api.connectionStatus,
                      builder: (context, status, _) {
                        final (label, color, icon) = switch (status) {
                          ConnectionStatus.connected => (
                              ar ? 'متصل' : 'Connected',
                              Colors.green,
                              Icons.cloud_done,
                            ),
                          ConnectionStatus.connecting => (
                              ar ? 'جارٍ الاتصال' : 'Connecting',
                              Colors.blue,
                              Icons.cloud_sync,
                            ),
                          ConnectionStatus.serverUnavailable => (
                              ar ? 'الخادم غير متاح' : 'Server unavailable',
                              Colors.orange,
                              Icons.cloud_off,
                            ),
                          ConnectionStatus.internetUnavailable => (
                              ar ? 'لا يوجد اتصال بالإنترنت' : 'Internet unavailable',
                              Colors.red,
                              Icons.wifi_off,
                            ),
                        };
                        return Align(
                          alignment: AlignmentDirectional.centerStart,
                          child: Chip(
                            avatar: Icon(icon, size: 18, color: color),
                            label: Text(label),
                            side: BorderSide(color: color.withValues(alpha: 0.3)),
                            backgroundColor: color.withValues(alpha: 0.08),
                          ),
                        );
                      },
                    ),

                    const SizedBox(height: 12),

                    TextField(
                      controller: username,
                      decoration: InputDecoration(
                        labelText: ar ? 'اسم المستخدم' : 'Username',
                        prefixIcon: const Icon(Icons.person),
                      ),
                    ),

                    const SizedBox(height: 12),

                    TextField(
                      controller: password,
                      obscureText: true,
                      decoration: InputDecoration(
                        labelText: ar ? 'كلمة المرور' : 'Password',
                        prefixIcon: const Icon(Icons.lock),
                      ),
                      onSubmitted: (_) {
                        if (!busy) submit();
                      },
                    ),

                    if (error != null) ...[
                      const SizedBox(height: 12),
                      Text(
                        error!,
                        style: TextStyle(
                          color: Theme.of(context).colorScheme.error,
                        ),
                      ),
                    ],

                    const SizedBox(height: 20),

                    FilledButton(
                      onPressed: busy ? null : submit,
                      child: Padding(
                        padding: const EdgeInsets.all(12),
                        child: busy
                            ? const SizedBox(
                                width: 20,
                                height: 20,
                                child: CircularProgressIndicator(
                                  strokeWidth: 2,
                                ),
                              )
                            : Text(
                                ar ? 'تسجيل الدخول' : 'Sign in',
                              ),
                      ),
                    ),

                    const SizedBox(height: 12),

                    Text(
                      ar ? 'الموارد البشرية، بوضوح وثقة' : 'People operations, with clarity',
                      textAlign: TextAlign.center,
                      style: Theme.of(context).textTheme.bodySmall,
                    ),
                  ],
                ),
              ),
            ),
          ),
        ),
      ),
    );
  }
}
