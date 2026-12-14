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

  final baseUrl = TextEditingController(
    text: 'https://rx-team-hr-v1-2-0-evaluation.onrender.com/api',
  );

  bool busy = false;
  String? error;

  @override
  void dispose() {
    username.dispose();
    password.dispose();
    baseUrl.dispose();
    super.dispose();
  }

  Future<void> submit() async {
    if (busy) return;

    setState(() {
      busy = true;
      error = null;
    });

    try {
      await widget.api.setBaseUrl(baseUrl.text.trim());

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

                    TextField(
                      controller: baseUrl,
                      keyboardType: TextInputType.url,
                      decoration: InputDecoration(
                        labelText: ar ? 'عنوان API' : 'API Base URL',
                        prefixIcon: const Icon(Icons.cloud),
                      ),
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
                      ar ? 'المطور: CRZ101' : 'Developer: CRZ101',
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
