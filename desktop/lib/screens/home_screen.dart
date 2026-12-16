import 'package:flutter/material.dart';

import '../services/api_client.dart';

class HomeScreen extends StatefulWidget {
  final ApiClient api;
  final String token;
  final String email;
  final bool isArabic;
  final Future<void> Function() onLogout;

  const HomeScreen({
    super.key,
    required this.api,
    required this.token,
    required this.email,
    required this.isArabic,
    required this.onLogout,
  });

  @override
  State<HomeScreen> createState() => _HomeScreenState();
}

class _HomeScreenState extends State<HomeScreen> {
  // ============================================================
  // STATE
  // ============================================================

  int selected = 0;

  bool loading = true;
  bool submitting = false;

  String? error;

  List<dynamic> companies = [];
  List<dynamic> rows = [];
  List<dynamic> employees = [];

  int? companyId;

  Map<String, dynamic>? profile;

  final TextEditingController searchController =
      TextEditingController();

  String searchQuery = '';

  bool get ar => widget.isArabic;

  String t(String arabic, String english) {
    return ar ? arabic : english;
  }

  // ============================================================
  // MODULES
  // ============================================================

  late final List<_Module> modules = [
    _Module(
      'employees',
      'الموظفون',
      'Employees',
      Icons.groups,
    ),
    _Module(
      'attendance',
      'الحضور والانصراف',
      'Attendance',
      Icons.fact_check,
    ),
    _Module(
      'leaves',
      'الإجازات',
      'Leave requests',
      Icons.event_available,
    ),
    _Module(
      'payroll',
      'الرواتب',
      'Payroll',
      Icons.payments,
    ),
    _Module(
      'shifts',
      'الورديات',
      'Shifts',
      Icons.schedule,
    ),
    _Module(
      'branches',
      'الفروع',
      'Branches',
      Icons.store,
    ),
    _Module(
      'departments',
      'الأقسام',
      'Departments',
      Icons.account_tree,
    ),
  ];

  String get endpoint => '/${modules[selected].key}/';

  bool get hasWorkflowActions {
    return modules[selected].key == 'leaves' ||
        modules[selected].key == 'payroll';
  }

  // ============================================================
  // LIFECYCLE
  // ============================================================

  @override
  void initState() {
    super.initState();
    _initialize();
  }

  @override
  void dispose() {
    searchController.dispose();
    super.dispose();
  }

  // ============================================================
  // SAFE DATA HELPERS
  // ============================================================

  Map<String, dynamic> _toMap(dynamic value) {
    if (value is Map<String, dynamic>) {
      return value;
    }

    if (value is Map) {
      return value.map(
        (key, value) => MapEntry(
          key.toString(),
          value,
        ),
      );
    }

    return {};
  }

  int? _toInt(dynamic value) {
    if (value is int) return value;

    if (value is num) {
      return value.toInt();
    }

    return int.tryParse(value?.toString() ?? '');
  }

  String _string(dynamic value) {
    if (value == null) return '';

    if (value is Map) {
      return value.values
          .map((v) => v?.toString() ?? '')
          .where((v) => v.isNotEmpty)
          .join(' ');
    }

    if (value is List) {
      return value.join(', ');
    }

    return value.toString();
  }

  String _display(dynamic value) {
    final result = _string(value).trim();

    return result.isEmpty ? '—' : result;
  }

  String _errorMessage(Object e) {
    return e.toString().replaceFirst('Exception: ', '');
  }

  void _setError(Object e) {
    if (!mounted) return;

    setState(() {
      error = _errorMessage(e);
    });
  }

  void _clearError() {
    if (!mounted) return;

    setState(() {
      error = null;
    });
  }

  // ============================================================
  // INITIALIZATION
  // ============================================================

  Future<void> _initialize() async {
    if (!mounted) return;

    setState(() {
      loading = true;
      error = null;
    });

    try {
      profile = await widget.api.getMe(widget.token);

      companies = await widget.api.listCompanies(
        widget.token,
      );

      companyId = await widget.api.getActiveCompany();

      if (companies.isNotEmpty) {
        final validCompany = companies.any(
          (company) =>
              _toInt(_toMap(company)['id']) == companyId,
        );

        if (!validCompany) {
          companyId = _toInt(
            _toMap(companies.first)['id'],
          );

          if (companyId != null) {
            await widget.api.chooseCompany(
              widget.token,
              companyId!,
            );
          }
        }
      }

      await _loadRows(showLoading: false);
    } catch (e) {
      _setError(e);
    }

    if (!mounted) return;

    setState(() {
      loading = false;
    });
  }

  // ============================================================
  // DATA LOADING
  // ============================================================

  Future<void> _loadRows({
    bool showLoading = true,
  }) async {
    if (!mounted) return;

    setState(() {
      error = null;

      if (showLoading) {
        loading = true;
      }
    });

    try {
      final results = await Future.wait<dynamic>([
        widget.api.request(
          'GET',
          endpoint,
          widget.token,
        ),
        widget.api.request(
          'GET',
          '/employees/',
          widget.token,
        ),
      ]);

      final moduleData = results[0];
      final employeeData = results[1];

      if (!mounted) return;

      setState(() {
        rows = moduleData is List
            ? moduleData
            : [];

        employees = employeeData is List
            ? employeeData
            : [];

        loading = false;
      });
    } catch (e) {
      if (!mounted) return;

      setState(() {
        error = _errorMessage(e);
        loading = false;
      });
    }
  }

  // ============================================================
  // COMPANY MANAGEMENT
  // ============================================================

  Future<void> _changeCompany(int id) async {
    if (submitting) return;

    setState(() {
      submitting = true;
      error = null;
    });

    try {
      await widget.api.chooseCompany(
        widget.token,
        id,
      );

      if (!mounted) return;

      setState(() {
        companyId = id;
      });

      await _loadRows();
    } catch (e) {
      _setError(e);
    }

    if (!mounted) return;

    setState(() {
      submitting = false;
    });
  }

  // ============================================================
  // SEARCH
  // ============================================================

  List<Map<String, dynamic>> get filteredRows {
    final data = rows
        .whereType<Map>()
        .map(_toMap)
        .toList();

    if (searchQuery.trim().isEmpty) {
      return data;
    }

    final query = searchQuery.trim().toLowerCase();

    return data.where((row) {
      return row.values.any((value) {
        return _string(value).toLowerCase().contains(query);
      });
    }).toList();
  }

  // ============================================================
  // CREATE RECORD
  // ============================================================

  Future<void> _create() async {
    if (submitting) return;

    final fields = _fieldsFor(
      modules[selected].key,
    );

    if (fields.isEmpty) return;

    final controllers = <String, TextEditingController>{
      for (final field in fields)
        field.key: TextEditingController(),
    };

    String? employeeId;

    String choice = 'present';

    final formKey = GlobalKey<FormState>();

    Map<String, dynamic>? result;

    try {
      result = await showDialog<Map<String, dynamic>>(
        context: context,
        builder: (ctx) {
          return StatefulBuilder(
            builder: (ctx, refresh) {
              return AlertDialog(
                title: Text(
                  t(
                    'إضافة ${modules[selected].ar}',
                    'Add ${modules[selected].en}',
                  ),
                ),
                content: SizedBox(
                  width: 480,
                  child: SingleChildScrollView(
                    child: Form(
                      key: formKey,
                      child: Column(
                        mainAxisSize: MainAxisSize.min,
                        children: [
                          if (fields.any(
                            (f) => f.key == 'employee',
                          ))
                            DropdownButtonFormField<String>(
                              value: employeeId,
                              isExpanded: true,
                              decoration: InputDecoration(
                                labelText: t(
                                  'الموظف',
                                  'Employee',
                                ),
                                border: const OutlineInputBorder(),
                              ),
                              items: employees.map((employee) {
                                final e = _toMap(employee);

                                final id = _string(e['id']);

                                final name =
                                    '${e['employee_number'] ?? ''} - '
                                    '${e['full_name'] ?? ''}';

                                return DropdownMenuItem<String>(
                                  value: id,
                                  child: Text(
                                    name,
                                    overflow: TextOverflow.ellipsis,
                                  ),
                                );
                              }).toList(),
                              onChanged: (value) {
                                refresh(() {
                                  employeeId = value;
                                });
                              },
                              validator: (value) {
                                if (value == null ||
                                    value.isEmpty) {
                                  return t(
                                    'اختر موظفاً',
                                    'Select an employee',
                                  );
                                }

                                return null;
                              },
                            ),

                          ...fields
                              .where(
                                (f) =>
                                    f.key != 'employee' &&
                                    f.key != 'status',
                              )
                              .map((field) {
                            return Padding(
                              padding: const EdgeInsets.only(
                                top: 12,
                              ),
                              child: TextFormField(
                                controller:
                                    controllers[field.key],
                                keyboardType: field.numeric
                                    ? const TextInputType
                                        .numberWithOptions(
                                        decimal: true,
                                      )
                                    : TextInputType.text,
                                decoration: InputDecoration(
                                  labelText: t(
                                    field.ar,
                                    field.en,
                                  ),
                                  border:
                                      const OutlineInputBorder(),
                                ),
                                validator: (value) {
                                  if (field.required &&
                                      (value == null ||
                                          value.trim().isEmpty)) {
                                    return t(
                                      'هذا الحقل مطلوب',
                                      'This field is required',
                                    );
                                  }

                                  if (field.numeric &&
                                      value != null &&
                                      value.trim().isNotEmpty &&
                                      num.tryParse(value.trim()) ==
                                          null) {
                                    return t(
                                      'أدخل رقماً صحيحاً',
                                      'Enter a valid number',
                                    );
                                  }

                                  return null;
                                },
                              ),
                            );
                          }),

                          if (fields.any(
                            (f) => f.key == 'status',
                          ))
                            Padding(
                              padding: const EdgeInsets.only(
                                top: 12,
                              ),
                              child: DropdownButtonFormField<String>(
                                value: choice,
                                decoration: InputDecoration(
                                  labelText: t(
                                    'الحالة',
                                    'Status',
                                  ),
                                  border:
                                      const OutlineInputBorder(),
                                ),
                                items: (
                                  modules[selected].key ==
                                          'attendance'
                                      ? [
                                          'present',
                                          'late',
                                          'absent',
                                          'leave',
                                          'holiday',
                                        ]
                                      : [
                                          'draft',
                                          'pending',
                                        ]
                                ).map((value) {
                                  return DropdownMenuItem<String>(
                                    value: value,
                                    child: Text(value),
                                  );
                                }).toList(),
                                onChanged: (value) {
                                  refresh(() {
                                    choice = value ?? choice;
                                  });
                                },
                              ),
                            ),
                        ],
                      ),
                    ),
                  ),
                ),
                actions: [
                  TextButton(
                    onPressed: () {
                      Navigator.pop(ctx);
                    },
                    child: Text(
                      t('إلغاء', 'Cancel'),
                    ),
                  ),
                  FilledButton.icon(
                    onPressed: () {
                      if (!formKey.currentState!.validate()) {
                        return;
                      }

                      final data = <String, dynamic>{};

                      for (final field in fields) {
                        if (field.key == 'employee') {
                          final id = _toInt(employeeId);

                          if (id == null) return;

                          data['employee'] = id;
                        } else if (field.key == 'status') {
                          data['status'] = choice;
                        } else {
                          final value = controllers[field.key]!
                              .text
                              .trim();

                          if (value.isNotEmpty) {
                            data[field.key] = field.numeric
                                ? num.parse(value)
                                : value;
                          }
                        }
                      }

                      Navigator.pop(ctx, data);
                    },
                    icon: const Icon(Icons.save),
                    label: Text(
                      t('حفظ', 'Save'),
                    ),
                  ),
                ],
              );
            },
          );
        },
      );
    } finally {
      for (final controller in controllers.values) {
        controller.dispose();
      }
    }

    if (result == null || !mounted) return;

    setState(() {
      submitting = true;
    });

    try {
      await widget.api.request(
        'POST',
        endpoint,
        widget.token,
        body: result,
      );

      if (!mounted) return;

      await _loadRows();
    } catch (e) {
      _setError(e);
    }

    if (!mounted) return;

    setState(() {
      submitting = false;
    });
  }

  // ============================================================
  // FIELD DEFINITIONS
  // ============================================================

  List<_Field> _fieldsFor(String key) {
    return switch (key) {
      'employees' => [
          _Field(
            'employee_number',
            'الرقم الوظيفي',
            'Employee number',
            true,
          ),
          _Field(
            'full_name',
            'الاسم الكامل',
            'Full name',
            true,
          ),
          _Field(
            'email',
            'البريد الإلكتروني',
            'Email',
          ),
          _Field(
            'phone',
            'الهاتف',
            'Phone',
          ),
          _Field(
            'job_title',
            'المسمى الوظيفي',
            'Job title',
          ),
        ],

      'attendance' => [
          _Field(
            'employee',
            'الموظف',
            'Employee',
            true,
          ),
          _Field(
            'work_date',
            'التاريخ YYYY-MM-DD',
            'Date YYYY-MM-DD',
            true,
          ),
          _Field(
            'check_in',
            'وقت الحضور ISO',
            'Check-in ISO datetime',
          ),
          _Field(
            'check_out',
            'وقت الانصراف ISO',
            'Check-out ISO datetime',
          ),
          _Field(
            'status',
            'الحالة',
            'Status',
          ),
        ],

      'leaves' => [
          _Field(
            'employee',
            'الموظف',
            'Employee',
            true,
          ),
          _Field(
            'leave_type',
            'نوع الإجازة (annual/sick/unpaid)',
            'Leave type',
            true,
          ),
          _Field(
            'start_date',
            'تاريخ البداية YYYY-MM-DD',
            'Start date',
            true,
          ),
          _Field(
            'end_date',
            'تاريخ النهاية YYYY-MM-DD',
            'End date',
            true,
          ),
          _Field(
            'reason',
            'السبب',
            'Reason',
          ),
        ],

      'payroll' => [
          _Field(
            'employee',
            'الموظف',
            'Employee',
            true,
          ),
          _Field(
            'period_start',
            'بداية الفترة YYYY-MM-DD',
            'Period start',
            true,
          ),
          _Field(
            'period_end',
            'نهاية الفترة YYYY-MM-DD',
            'Period end',
            true,
          ),
          _Field(
            'currency',
            'العملة (YER)',
            'Currency',
          ),
          _Field(
            'basic_salary',
            'الراتب الأساسي',
            'Basic salary',
            true,
            true,
          ),
          _Field(
            'allowances',
            'البدلات',
            'Allowances',
            false,
            true,
          ),
          _Field(
            'bonuses',
            'المكافآت',
            'Bonuses',
            false,
            true,
          ),
          _Field(
            'deductions',
            'الخصومات',
            'Deductions',
            false,
            true,
          ),
        ],

      'shifts' => [
          _Field(
            'name',
            'اسم الوردية',
            'Shift name',
            true,
          ),
          _Field(
            'start_time',
            'وقت البداية HH:MM:SS',
            'Start time',
            true,
          ),
          _Field(
            'end_time',
            'وقت النهاية HH:MM:SS',
            'End time',
            true,
          ),
          _Field(
            'grace_minutes',
            'دقائق السماح',
            'Grace minutes',
            false,
            true,
          ),
          _Field(
            'break_minutes',
            'دقائق الاستراحة',
            'Break minutes',
            false,
            true,
          ),
        ],

      'branches' => [
          _Field(
            'name',
            'الاسم',
            'Name',
            true,
          ),
          _Field(
            'code',
            'الرمز',
            'Code',
          ),
        ],
      'departments' => [
          _Field(
            'name',
            'الاسم',
            'Name',
            true,
          ),
          _Field(
            'code',
            'الرمز',
            'Code',
          ),
        ],

      _ => [],
    };
  }

  // ============================================================
  // WORKFLOW: LEAVES
  // ============================================================

  Future<void> _reviewLeave(
    int id,
    String decision,
  ) async {
    if (submitting) return;

    setState(() {
      submitting = true;
    });

    try {
      await widget.api.request(
        'POST',
        '/leaves/$id/review/',
        widget.token,
        body: {
          'decision': decision,
        },
      );

      if (!mounted) return;

      await _loadRows();
    } catch (e) {
      _setError(e);
    }

    if (!mounted) return;

    setState(() {
      submitting = false;
    });
  }

  // ============================================================
  // WORKFLOW: PAYROLL
  // ============================================================

  Future<void> _changePayrollStatus(
    int id,
    String status,
  ) async {
    final confirm = await showDialog<bool>(
      context: context,
      builder: (ctx) {
        return AlertDialog(
          title: Text(
            t(
              'تأكيد الإجراء',
              'Confirm action',
            ),
          ),
          content: Text(
            status == 'paid'
                ? t(
                    'هل تؤكد تسجيل صرف الراتب؟',
                    'Confirm this payroll as paid?',
                  )
                : t(
                    'هل تريد اعتماد مسير الرواتب؟',
                    'Approve this payroll batch?',
                  ),
          ),
          actions: [
            TextButton(
              onPressed: () {
                Navigator.pop(ctx, false);
              },
              child: Text(
                t('إلغاء', 'Cancel'),
              ),
            ),
            FilledButton(
              onPressed: () {
                Navigator.pop(ctx, true);
              },
              child: Text(
                t('تأكيد', 'Confirm'),
              ),
            ),
          ],
        );
      },
    );

    if (confirm != true || !mounted || submitting) {
      return;
    }

    setState(() {
      submitting = true;
    });

    try {
      await widget.api.request(
        'POST',
        '/payroll/$id/status/',
        widget.token,
        body: {
          'status': status,
        },
      );

      if (!mounted) return;

      await _loadRows();
    } catch (e) {
      _setError(e);
    }

    if (!mounted) return;

    setState(() {
      submitting = false;
    });
  }

  // ============================================================
  // WORKFLOW ACTIONS
  // ============================================================

  Widget _workflowActions(Map<String, dynamic> row) {
    final key = modules[selected].key;

    final status = row['status']?.toString() ?? '';

    final id = _toInt(row['id']);

    if (id == null) {
      return const SizedBox.shrink();
    }

    if (key == 'leaves' && status == 'pending') {
      return Wrap(
        spacing: 4,
        children: [
          IconButton(
            tooltip: t('موافقة', 'Approve'),
            icon: const Icon(
              Icons.check_circle_outline,
              color: Colors.green,
            ),
            onPressed: submitting
                ? null
                : () => _reviewLeave(id, 'approved'),
          ),
          IconButton(
            tooltip: t('رفض', 'Reject'),
            icon: const Icon(
              Icons.cancel_outlined,
              color: Colors.red,
            ),
            onPressed: submitting
                ? null
                : () => _reviewLeave(id, 'rejected'),
          ),
        ],
      );
    }

    if (key == 'payroll' &&
        (status == 'draft' || status == 'approved')) {
      return IconButton(
        tooltip: status == 'draft'
            ? t('اعتماد', 'Approve')
            : t('تأكيد الدفع', 'Mark paid'),
        icon: Icon(
          status == 'draft'
              ? Icons.verified_outlined
              : Icons.payments_outlined,
        ),
        onPressed: submitting
            ? null
            : () => _changePayrollStatus(
                  id,
                  status == 'draft' ? 'approved' : 'paid',
                ),
      );
    }

    return const SizedBox.shrink();
  }

  // ============================================================
  // TABLE LABELS
  // ============================================================

  String _label(String key) {
    final labels = <String, String>{
      'employee_number': 'الرقم الوظيفي',
      'full_name': 'الاسم',
      'employee_name': 'الموظف',
      'job_title': 'المسمى الوظيفي',
      'work_date': 'التاريخ',
      'check_in': 'الحضور',
      'check_out': 'الانصراف',
      'status': 'الحالة',
      'leave_type': 'نوع الإجازة',
      'start_date': 'من',
      'end_date': 'إلى',
      'period_start': 'بداية الفترة',
      'period_end': 'نهاية الفترة',
      'net_salary': 'صافي الراتب',
      'basic_salary': 'الراتب الأساسي',
      'allowances': 'البدلات',
      'deductions': 'الخصومات',
      'bonuses': 'المكافآت',
      'name': 'الاسم',
      'code': 'الرمز',
      'start_time': 'البداية',
      'end_time': 'النهاية',
      'currency': 'العملة',
    };

    return ar ? labels[key] ?? key : key;
  }

  // ============================================================
  // TABLE
  // ============================================================

  Widget _buildTable() {
    final data = filteredRows;

    if (data.isEmpty) {
      return _emptyState();
    }

    final keys = data
        .expand((row) => row.keys)
        .toSet()
        .toList();

    final preferred = [
      'employee_number',
      'full_name',
      'employee_name',
      'job_title',
      'work_date',
      'check_in',
      'check_out',
      'status',
      'leave_type',
      'start_date',
      'end_date',
      'period_start',
      'period_end',
      'net_salary',
      'name',
      'code',
      'start_time',
      'end_time',
    ];

    keys.sort((a, b) {
      final ai = preferred.indexOf(a);
      final bi = preferred.indexOf(b);

      if (ai < 0 && bi < 0) {
        return a.compareTo(b);
      }

      if (ai < 0) return 1;
      if (bi < 0) return -1;

      return ai.compareTo(bi);
    });

    final hiddenColumns = [
      'id',
      'created_at',
      'updated_at',
      'reviewed_by',
      'reviewed_at',
      'notes',
      'reason',
    ];

    final shown = keys
        .where((key) => !hiddenColumns.contains(key))
        .take(8)
        .toList();

    return Card(
      clipBehavior: Clip.antiAlias,
      child: SingleChildScrollView(
        scrollDirection: Axis.horizontal,
        child: SingleChildScrollView(
          child: DataTable(
            headingRowHeight: 54,
            dataRowMinHeight: 54,
            dataRowMaxHeight: 72,
            columns: [
              ...shown.map(
                (key) => DataColumn(
                  label: Text(
                    _label(key),
                  ),
                ),
              ),
              if (hasWorkflowActions)
                DataColumn(
                  label: Text(
                    t('الإجراء', 'Action'),
                  ),
                ),
            ],
            rows: data.map((row) {
              return DataRow(
                cells: [
                  ...shown.map(
                    (key) => DataCell(
                      ConstrainedBox(
                        constraints: const BoxConstraints(
                          maxWidth: 220,
                        ),
                        child: Text(
                          _display(row[key]),
                          overflow: TextOverflow.ellipsis,
                          maxLines: 2,
                        ),
                      ),
                    ),
                  ),
                  if (hasWorkflowActions)
                    DataCell(
                      _workflowActions(row),
                    ),
                ],
              );
            }).toList(),
          ),
        ),
      ),
    );
  }

  // ============================================================
  // EMPTY STATE
  // ============================================================

  Widget _emptyState() {
    return Center(
      child: Column(
        mainAxisSize: MainAxisSize.min,
        children: [
          Icon(
            searchQuery.isNotEmpty
                ? Icons.search_off
                : Icons.inbox_outlined,
            size: 58,
            color: Theme.of(context).colorScheme.outline,
          ),
          const SizedBox(height: 14),
          Text(
            searchQuery.isNotEmpty
                ? t(
                    'لا توجد نتائج مطابقة',
                    'No matching results',
                  )
                : t(
                    'لا توجد سجلات حتى الآن',
                    'No records yet',
                  ),
            style: Theme.of(context).textTheme.titleMedium,
          ),
          const SizedBox(height: 8),
          Text(
            searchQuery.isNotEmpty
                ? t(
                    'جرّب تغيير كلمات البحث',
                    'Try another search',
                  )
                : t(
                    'يمكنك إضافة سجل جديد',
                    'You can add a new record',
                  ),
            style: Theme.of(context).textTheme.bodySmall,
          ),
        ],
      ),
    );
  }

  // ============================================================
  // ERROR BANNER
  // ============================================================

  Widget _errorBanner() {
    if (error == null) {
      return const SizedBox.shrink();
    }

    return Padding(
      padding: const EdgeInsets.only(bottom: 12),
      child: MaterialBanner(
        leading: const Icon(
          Icons.error_outline,
          color: Colors.red,
        ),
        content: Text(error!),
        actions: [
          TextButton(
            onPressed: _clearError,
            child: Text(
              t('إغلاق', 'Dismiss'),
            ),
          ),
          TextButton(
            onPressed: _loadRows,
            child: Text(
              t('إعادة المحاولة', 'Retry'),
            ),
          ),
        ],
      ),
    );
  }

  // ============================================================
  // COMPANY SELECTOR
  // ============================================================

  Widget _companySelector() {
    if (companies.isEmpty) {
      return const SizedBox.shrink();
    }

    final validCompanies = companies
        .map(_toMap)
        .where((company) => _toInt(company['id']) != null)
        .toList();

    final validIds = validCompanies
        .map((company) => _toInt(company['id'])!)
        .toSet();

    final selectedCompany =
        validIds.contains(companyId) ? companyId : null;

    return Padding(
      padding: const EdgeInsets.symmetric(horizontal: 8),
      child: DropdownButton<int>(
        value: selectedCompany,
        underline: const SizedBox.shrink(),
        hint: Text(
          t('الشركة', 'Company'),
        ),
        items: validCompanies.map((company) {
          final id = _toInt(company['id'])!;

          return DropdownMenuItem<int>(
            value: id,
            child: Text(
              _string(company['name']),
            ),
          );
        }).toList(),
        onChanged: submitting
            ? null
            : (value) {
                if (value != null) {
                  _changeCompany(value);
                }
              },
      ),
    );
  }

  // ============================================================
  // MAIN BUILD
  // ============================================================

  @override
  Widget build(BuildContext context) {
    final activeCompany = companies
        .map(_toMap)
        .where((company) => _toInt(company['id']) == companyId)
        .toList();

    final company = activeCompany.isNotEmpty
        ? activeCompany.first
        : null;

    final user = _toMap(profile?['user']);

    return Directionality(
      textDirection: ar
          ? TextDirection.rtl
          : TextDirection.ltr,
      child: Scaffold(
        appBar: AppBar(
          title: const Text(
            'RX-TEAM HR',
          ),
          actions: [
            _companySelector(),

            IconButton(
              tooltip: t('تحديث', 'Refresh'),
              onPressed: loading ? null : _loadRows,
              icon: const Icon(Icons.refresh),
            ),

            IconButton(
              tooltip: t('تسجيل الخروج', 'Sign out'),
              onPressed: () async {
                try {
                  await widget.onLogout();
                } on ApiException {
                  if (!mounted) return;
                  ScaffoldMessenger.of(context).showSnackBar(
                    SnackBar(
                      content: Text(
                        t(
                          'تم تسجيل الخروج محلياً، وتعذر إبطال الجلسة على الخادم.',
                          'Signed out locally, but the server could not revoke this session.',
                        ),
                      ),
                    ),
                  );
                }
              },
              icon: const Icon(Icons.logout),
            ),
          ],
        ),

        body: SafeArea(
          child: Row(
            children: [
              NavigationRail(
                selectedIndex: selected,
                onDestinationSelected: submitting
                    ? null
                    : (value) {
                        setState(() {
                          selected = value;
                          searchQuery = '';
                          searchController.clear();
                        });

                        _loadRows();
                      },
                labelType: NavigationRailLabelType.all,
                destinations: modules.map((module) {
                  return NavigationRailDestination(
                    icon: Icon(module.icon),
                    label: Text(
                      t(module.ar, module.en),
                    ),
                  );
                }).toList(),
              ),

              const VerticalDivider(
                width: 1,
              ),

              Expanded(
                child: Padding(
                  padding: const EdgeInsets.all(20),
                  child: Column(
                    crossAxisAlignment:
                        CrossAxisAlignment.stretch,
                    children: [
                      // HEADER

                      Row(
                        children: [
                          Expanded(
                            child: Column(
                              crossAxisAlignment:
                                  CrossAxisAlignment.start,
                              children: [
                                Text(
                                  t(
                                    modules[selected].ar,
                                    modules[selected].en,
                                  ),
                                  style: Theme.of(context)
                                      .textTheme
                                      .headlineMedium,
                                ),

                                const SizedBox(height: 6),

                                Text(
                                  '${company?['name'] ?? t('لا توجد شركة مرتبطة', 'No company assigned')}'
                                  ' • '
                                  '${user['full_name'] ?? widget.email}',
                                ),
                              ],
                            ),
                          ),

                          if (!submitting)
                            FilledButton.icon(
                              onPressed: _create,
                              icon: const Icon(
                                Icons.add,
                              ),
                              label: Text(
                                t(
                                  'إضافة جديد',
                                  'Add new',
                                ),
                              ),
                            ),
                        ],
                      ),

                      const SizedBox(height: 18),

                      // SEARCH

                      TextField(
                        controller: searchController,
                        onChanged: (value) {
                          setState(() {
                            searchQuery = value;
                          });
                        },
                        decoration: InputDecoration(
                          hintText: t(
                            'البحث في السجلات...',
                            'Search records...',
                          ),
                          prefixIcon: const Icon(
                            Icons.search,
                          ),
                          suffixIcon: searchQuery.isNotEmpty
                              ? IconButton(
                                  onPressed: () {
                                    searchController.clear();

                                    setState(() {
                                      searchQuery = '';
                                    });
                                  },
                                  icon: const Icon(
                                    Icons.close,
                                  ),
                                )
                              : null,
                          border: OutlineInputBorder(
                            borderRadius:
                                BorderRadius.circular(12),
                          ),
                        ),
                      ),

                      const SizedBox(height: 14),

                      // ERRORS

                      _errorBanner(),

                      // SUBMITTING INDICATOR

                      if (submitting)
                        const LinearProgressIndicator(),

                      const SizedBox(height: 8),

                      // CONTENT

                      Expanded(
                        child: loading
                            ? const Center(
                                child: CircularProgressIndicator(),
                              )
                            : _buildTable(),
                      ),
                    ],
                  ),
                ),
              ),
            ],
          ),
        ),
      ),
    );
  }
}

// ================================================================
// MODULE MODEL
// ================================================================

class _Module {
  final String key;
  final String ar;
  final String en;
  final IconData icon;

  const _Module(
    this.key,
    this.ar,
    this.en,
    this.icon,
  );
}

// ================================================================
// FIELD MODEL
// ================================================================

class _Field {
  final String key;
  final String ar;
  final String en;

  final bool required;
  final bool numeric;

  const _Field(
    this.key,
    this.ar,
    this.en, [
    this.required = false,
    this.numeric = false,
  ]);
}
