import 'package:flutter/material.dart';

import '../services/api_client.dart';

class EmployeePortalScreen extends StatefulWidget {
  final ApiClient api;
  final String token;
  final String email;
  final bool isArabic;
  final Future<void> Function() onLogout;

  const EmployeePortalScreen({
    super.key,
    required this.api,
    required this.token,
    required this.email,
    required this.isArabic,
    required this.onLogout,
  });

  @override
  State<EmployeePortalScreen> createState() => _EmployeePortalScreenState();
}

class _EmployeePortalScreenState extends State<EmployeePortalScreen> {
  Map<String, dynamic>? portal;
  bool loading = true;
  bool clockSubmitting = false;
  String? error;

  @override
  void initState() {
    super.initState();
    _load();
  }

  Future<void> _load() async {
    setState(() {
      loading = true;
      error = null;
    });
    try {
      final data = await widget.api.request('GET', 'employee/portal/', widget.token);
      if (!mounted) return;
      setState(() {
        portal = Map<String, dynamic>.from(data as Map);
        loading = false;
      });
    } catch (e) {
      if (!mounted) return;
      setState(() {
        error = e.toString();
        loading = false;
      });
    }
  }

  Future<void> _clock(String action) async {
    if (clockSubmitting) return;
    setState(() => clockSubmitting = true);
    try {
      await widget.api.request(
        'POST',
        'employee/attendance/clock/',
        widget.token,
        body: {'action': action},
      );
      if (!mounted) return;
      ScaffoldMessenger.of(context).showSnackBar(
        SnackBar(
          content: Text(
            action == 'clock_in'
                ? (widget.isArabic ? 'تم تسجيل الحضور' : 'Clocked in')
                : (widget.isArabic ? 'تم تسجيل الانصراف' : 'Clocked out'),
          ),
        ),
      );
      await _load();
    } catch (e) {
      if (!mounted) return;
      ScaffoldMessenger.of(context).showSnackBar(
        SnackBar(content: Text(e.toString())),
      );
    } finally {
      if (mounted) setState(() => clockSubmitting = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final profile = portal?['profile'] is Map
        ? Map<String, dynamic>.from(portal!['profile'] as Map)
        : <String, dynamic>{};
    final attendance = portal?['attendance'] is Map
        ? Map<String, dynamic>.from(portal!['attendance'] as Map)
        : <String, dynamic>{};
    final announcements = portal?['announcements'] is List
        ? portal!['announcements'] as List
        : const [];
    final leaveBalances = portal?['leave_balances'] is List
        ? portal!['leave_balances'] as List
        : const [];

    return Scaffold(
      appBar: AppBar(
        title: Text(widget.isArabic ? 'بوابة الموظف' : 'Employee portal'),
        actions: [
          IconButton(
            tooltip: widget.isArabic ? 'تحديث' : 'Refresh',
            onPressed: _load,
            icon: const Icon(Icons.refresh),
          ),
          IconButton(
            tooltip: widget.isArabic ? 'تسجيل الخروج' : 'Sign out',
            onPressed: () => widget.onLogout(),
            icon: const Icon(Icons.logout),
          ),
        ],
      ),
      body: loading
          ? const Center(child: CircularProgressIndicator())
          : error != null
              ? Center(child: Text(error!))
              : RefreshIndicator(
                  onRefresh: _load,
                  child: ListView(
                    padding: const EdgeInsets.all(16),
                    children: [
                      Text(
                        '${widget.isArabic ? 'مرحباً' : 'Welcome'}, ${profile['full_name'] ?? widget.email}',
                        style: Theme.of(context).textTheme.headlineSmall?.copyWith(
                              fontWeight: FontWeight.bold,
                            ),
                      ),
                      const SizedBox(height: 16),
                      Wrap(
                        spacing: 12,
                        runSpacing: 12,
                        children: [
                          FilledButton.icon(
                            onPressed: clockSubmitting ? null : () => _clock('clock_in'),
                            icon: const Icon(Icons.login),
                            label: Text(widget.isArabic ? 'تسجيل حضور' : 'Clock in'),
                          ),
                          OutlinedButton.icon(
                            onPressed: clockSubmitting ? null : () => _clock('clock_out'),
                            icon: const Icon(Icons.logout),
                            label: Text(widget.isArabic ? 'تسجيل انصراف' : 'Clock out'),
                          ),
                        ],
                      ),
                      const SizedBox(height: 16),
                      Wrap(
                        spacing: 12,
                        runSpacing: 12,
                        children: [
                          _StatCard(
                            title: widget.isArabic ? 'حضور الشهر' : 'Monthly attendance',
                            value: '${attendance['month_present'] ?? 0}',
                            icon: Icons.fact_check,
                          ),
                          _StatCard(
                            title: widget.isArabic ? 'التأخيرات' : 'Late arrivals',
                            value: '${attendance['month_late'] ?? 0}',
                            icon: Icons.schedule,
                          ),
                          _StatCard(
                            title: widget.isArabic ? 'إجازات معلقة' : 'Pending leaves',
                            value: '${portal?['pending_leaves'] ?? 0}',
                            icon: Icons.event_available,
                          ),
                          _StatCard(
                            title: widget.isArabic ? 'إشعارات غير مقروءة' : 'Unread notifications',
                            value: '${portal?['unread_notifications'] ?? 0}',
                            icon: Icons.notifications,
                          ),
                        ],
                      ),
                      const SizedBox(height: 24),
                      Text(
                        widget.isArabic ? 'رصيد الإجازات' : 'Leave balances',
                        style: Theme.of(context).textTheme.titleLarge,
                      ),
                      const SizedBox(height: 8),
                      if (leaveBalances.isEmpty)
                        Text(widget.isArabic ? 'لا توجد أرصدة مسجلة' : 'No leave balances recorded')
                      else
                        ...leaveBalances.map((item) {
                          final balance = item is Map
                              ? Map<String, dynamic>.from(item as Map)
                              : <String, dynamic>{};
                          return Card(
                            child: ListTile(
                              leading: const Icon(Icons.event_available),
                              title: Text('${balance['leave_type'] ?? ''}'),
                              trailing: Text(
                                '${balance['remaining_days'] ?? 0}',
                                style: Theme.of(context).textTheme.titleMedium,
                              ),
                            ),
                          );
                        }),
                      const SizedBox(height: 24),
                      Text(
                        widget.isArabic ? 'آخر الإعلانات' : 'Recent announcements',
                        style: Theme.of(context).textTheme.titleLarge,
                      ),
                      const SizedBox(height: 8),
                      if (announcements.isEmpty)
                        Text(widget.isArabic ? 'لا توجد إعلانات' : 'No announcements')
                      else
                        ...announcements.map((item) {
                          final announcement = item is Map
                              ? Map<String, dynamic>.from(item as Map)
                              : <String, dynamic>{};
                          return Card(
                            child: ListTile(
                              leading: Icon(
                                announcement['is_important'] == true
                                    ? Icons.priority_high
                                    : Icons.campaign,
                              ),
                              title: Text('${announcement['title'] ?? ''}'),
                              subtitle: Text('${announcement['body'] ?? ''}'),
                            ),
                          );
                        }),
                    ],
                  ),
                ),
    );
  }
}

class _StatCard extends StatelessWidget {
  final String title;
  final String value;
  final IconData icon;

  const _StatCard({
    required this.title,
    required this.value,
    required this.icon,
  });

  @override
  Widget build(BuildContext context) {
    return SizedBox(
      width: 210,
      child: Card(
        child: Padding(
          padding: const EdgeInsets.all(16),
          child: Row(
            children: [
              Icon(icon),
              const SizedBox(width: 12),
              Expanded(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Text(value, style: Theme.of(context).textTheme.headlineSmall),
                    Text(title),
                  ],
                ),
              ),
            ],
          ),
        ),
      ),
    );
  }
}
