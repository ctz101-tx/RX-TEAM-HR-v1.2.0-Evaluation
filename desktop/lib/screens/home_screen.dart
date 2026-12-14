import 'package:flutter/material.dart';
import '../services/api_client.dart';

class HomeScreen extends StatefulWidget {
  final ApiClient api;
  final String token, email;
  final bool isArabic;
  final VoidCallback onLogout;
  const HomeScreen({super.key, required this.api, required this.token, required this.email, required this.isArabic, required this.onLogout});
  @override State<HomeScreen> createState() => _HomeScreenState();
}

class _HomeScreenState extends State<HomeScreen> {
  int selected = 0;
  bool loading = true;
  String? error;
  List<dynamic> companies = [], rows = [], employees = [];
  int? companyId;
  Map<String, dynamic>? profile;
  late final List<_Module> modules = [
    _Module('employees', 'الموظفون', 'Employees', Icons.groups),
    _Module('attendance', 'الحضور والانصراف', 'Attendance', Icons.fact_check),
    _Module('leaves', 'الإجازات', 'Leave requests', Icons.event_available),
    _Module('payroll', 'الرواتب', 'Payroll', Icons.payments),
    _Module('shifts', 'الورديات', 'Shifts', Icons.schedule),
    _Module('branches', 'الفروع', 'Branches', Icons.store),
    _Module('departments', 'الأقسام', 'Departments', Icons.account_tree),
  ];
  bool get ar => widget.isArabic;
  String t(String a, String e) => ar ? a : e;
  String get endpoint => '/${modules[selected].key}/';

  @override void initState() { super.initState(); _initialize(); }
  Future<void> _initialize() async {
    try {
      profile = await widget.api.getMe(widget.token);
      companies = await widget.api.listCompanies(widget.token);
      companyId = await widget.api.getActiveCompany();
      if (companies.isNotEmpty && !companies.any((c) => c['id'] == companyId)) {
        companyId = companies.first['id'] as int;
        await widget.api.chooseCompany(widget.token, companyId!);
      }
      await _loadRows();
    } catch (e) { error = e.toString(); }
    if (mounted) setState(() => loading = false);
  }
  Future<void> _loadRows() async {
    setState(() { loading = true; error = null; });
    try {
      final data = await widget.api.request('GET', endpoint, widget.token);
      rows = data is List ? data : [];
      final emp = await widget.api.request('GET', '/employees/', widget.token);
      employees = emp is List ? emp : [];
    } catch (e) { error = e.toString(); }
    if (mounted) setState(() => loading = false);
  }
  Future<void> _changeCompany(int id) async {
    try { await widget.api.chooseCompany(widget.token, id); companyId = id; await _loadRows(); }
    catch (e) { setState(() => error = e.toString()); }
  }
  Future<void> _create() async {
    final fields = _fieldsFor(modules[selected].key);
    final controllers = {for (final f in fields) f.key: TextEditingController()};
    String? employeeId;
    String choice = fields.where((f) => f.key == 'status').isNotEmpty ? 'present' : '';
    final formKey = GlobalKey<FormState>();
    final result = await showDialog<Map<String, dynamic>>(context: context, builder: (ctx) => StatefulBuilder(builder: (ctx, refresh) => AlertDialog(
      title: Text(t('إضافة ${modules[selected].ar}', 'Add ${modules[selected].en}')),
      content: SizedBox(width: 480, child: SingleChildScrollView(child: Form(key: formKey, child: Column(mainAxisSize: MainAxisSize.min, children: [
        if (fields.any((f) => f.key == 'employee')) DropdownButtonFormField<String>(value: employeeId,
          decoration: InputDecoration(labelText: t('الموظف', 'Employee')),
          items: employees.map((e) => DropdownMenuItem(value: '${e['id']}', child: Text('${e['employee_number']} - ${e['full_name']}'))).toList(),
          onChanged: (v) => refresh(() => employeeId = v), validator: (v) => v == null ? t('اختر موظفاً', 'Select an employee') : null),
        ...fields.where((f) => f.key != 'employee' && f.key != 'status').map((f) => Padding(padding: const EdgeInsets.only(top: 10), child: TextFormField(
          controller: controllers[f.key], keyboardType: f.numeric ? const TextInputType.numberWithOptions(decimal: true) : TextInputType.text,
          decoration: InputDecoration(labelText: t(f.ar, f.en), border: const OutlineInputBorder()),
          validator: f.required ? (v) => v == null || v.trim().isEmpty ? t('هذا الحقل مطلوب', 'Required') : null : null))),
        if (fields.any((f) => f.key == 'status')) DropdownButtonFormField<String>(value: choice,
          decoration: InputDecoration(labelText: t('الحالة', 'Status')),
          items: (modules[selected].key == 'attendance' ? ['present','late','absent','leave','holiday'] : ['draft','pending']).map((v) => DropdownMenuItem(value: v, child: Text(v))).toList(), onChanged: (v) => refresh(() => choice = v ?? choice)),
      ])))),
      actions: [TextButton(onPressed: () => Navigator.pop(ctx), child: Text(t('إلغاء','Cancel'))), FilledButton(onPressed: () {
        if (!formKey.currentState!.validate()) return;
        final data = <String, dynamic>{};
        for (final f in fields) { if (f.key == 'employee') { data['employee'] = int.parse(employeeId!); } else if (f.key == 'status') { data['status'] = choice; } else { final v = controllers[f.key]!.text.trim(); if (v.isNotEmpty) data[f.key] = f.numeric ? num.tryParse(v) ?? v : v; } }
        Navigator.pop(ctx, data);
      }, child: Text(t('حفظ','Save')))]
    )));
    for (final c in controllers.values) { c.dispose(); }
    if (result == null) return;
    try { await widget.api.request('POST', endpoint, widget.token, body: result); await _loadRows(); }
    catch (e) { if (mounted) setState(() => error = e.toString()); }
  }
  List<_Field> _fieldsFor(String key) => switch (key) {
    'employees' => [_Field('employee_number','الرقم الوظيفي','Employee number',true),_Field('full_name','الاسم الكامل','Full name',true),_Field('email','البريد الإلكتروني','Email'),_Field('phone','الهاتف','Phone'),_Field('job_title','المسمى الوظيفي','Job title')],
    'attendance' => [_Field('employee','employee','employee',true),_Field('work_date','التاريخ YYYY-MM-DD','Date YYYY-MM-DD',true),_Field('check_in','وقت الحضور ISO','Check-in ISO datetime'),_Field('check_out','وقت الانصراف ISO','Check-out ISO datetime'),_Field('status','الحالة','Status')],
    'leaves' => [_Field('employee','employee','employee',true),_Field('leave_type','نوع الإجازة (annual/sick/unpaid)','Leave type',true),_Field('start_date','تاريخ البداية YYYY-MM-DD','Start date',true),_Field('end_date','تاريخ النهاية YYYY-MM-DD','End date',true),_Field('reason','السبب','Reason')],
    'payroll' => [_Field('employee','employee','employee',true),_Field('period_start','بداية الفترة YYYY-MM-DD','Period start',true),_Field('period_end','نهاية الفترة YYYY-MM-DD','Period end',true),_Field('currency','العملة (YER)','Currency'),_Field('basic_salary','الراتب الأساسي','Basic salary',true,true),_Field('allowances','البدلات','Allowances',false,true),_Field('bonuses','المكافآت','Bonuses',false,true),_Field('deductions','الخصومات','Deductions',false,true)],
    'shifts' => [_Field('name','اسم الوردية','Shift name',true),_Field('start_time','وقت البداية HH:MM:SS','Start time',true),_Field('end_time','وقت النهاية HH:MM:SS','End time',true),_Field('grace_minutes','دقائق السماح','Grace minutes',false,true),_Field('break_minutes','دقائق الاستراحة','Break minutes',false,true)],
    'branches' || 'departments' => [_Field('name','الاسم','Name',true),_Field('code','الرمز','Code')],
    _ => []
  };
  String _display(dynamic value) { if (value == null) return '—'; if (value is Map) return value.values.join(' '); return value.toString(); }
  @override Widget build(BuildContext context) {
    final activeCompany = companies.where((c) => c['id'] == companyId).isEmpty ? null : companies.firstWhere((c) => c['id'] == companyId);
    final user = profile?['user'] as Map<String,dynamic>?;
    return Directionality(textDirection: ar ? TextDirection.rtl : TextDirection.ltr, child: Scaffold(
      appBar: AppBar(title: const Text('RX-TEAM HR'), actions: [
        if (companies.isNotEmpty) Padding(padding: const EdgeInsets.symmetric(horizontal: 8), child: DropdownButton<int>(value: companyId,
          underline: const SizedBox(), hint: Text(t('الشركة','Company')), items: companies.map((c) => DropdownMenuItem<int>(value: c['id'] as int, child: Text(c['name'].toString()))).toList(), onChanged: (v) { if (v != null) _changeCompany(v); })),
        IconButton(tooltip: t('تحديث','Refresh'), onPressed: _loadRows, icon: const Icon(Icons.refresh)),
        IconButton(tooltip: t('تسجيل الخروج','Sign out'), onPressed: widget.onLogout, icon: const Icon(Icons.logout)),
      ]),
      body: Row(children: [
        NavigationRail(selectedIndex: selected, onDestinationSelected: (v) { setState(() => selected = v); _loadRows(); }, labelType: NavigationRailLabelType.all,
          destinations: modules.map((m) => NavigationRailDestination(icon: Icon(m.icon), label: Text(t(m.ar,m.en)))).toList()),
        const VerticalDivider(width: 1),
        Expanded(child: Padding(padding: const EdgeInsets.all(24), child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
          Row(children: [Expanded(child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
            Text(t(modules[selected].ar, modules[selected].en), style: Theme.of(context).textTheme.headlineMedium),
            const SizedBox(height: 4), Text('${activeCompany?['name'] ?? t('لا توجد شركة مرتبطة','No company assigned')} • ${user?['full_name'] ?? widget.email}'),
          ])), if (['employees','attendance','leaves','payroll','shifts','branches','departments'].contains(modules[selected].key)) FilledButton.icon(onPressed: _create, icon: const Icon(Icons.add), label: Text(t('إضافة جديد','Add new')))]),
          const SizedBox(height: 18),
          if (error != null) MaterialBanner(content: Text(error!), actions: [TextButton(onPressed: () => setState(() => error = null), child: Text(t('إغلاق','Dismiss')))]),
          Expanded(child: loading ? const Center(child: CircularProgressIndicator()) : rows.isEmpty ? Center(child: Column(mainAxisSize: MainAxisSize.min, children: [Icon(Icons.inbox_outlined, size: 52, color: Theme.of(context).colorScheme.outline), const SizedBox(height: 12), Text(t('لا توجد سجلات حتى الآن','No records yet'))])) : _buildTable()),
        ]))),
      ]),
    ));
  }
  Widget _buildTable() {
    final keys = rows.whereType<Map>().expand((r) => r.keys).toSet().toList();
    final preferred = ['employee_number','full_name','employee_name','job_title','work_date','check_in','check_out','status','leave_type','start_date','end_date','period_start','period_end','net_salary','name','code','start_time','end_time'];
    keys.sort((a,b) { final ai = preferred.indexOf(a), bi = preferred.indexOf(b); if (ai < 0 && bi < 0) return a.compareTo(b); if (ai < 0) return 1; if (bi < 0) return -1; return ai.compareTo(bi); });
    final shown = keys.where((k) => !['id','created_at','updated_at','reviewed_by','reviewed_at','notes','reason'].contains(k)).take(8).toList();
    return Card(clipBehavior: Clip.antiAlias, child: SingleChildScrollView(scrollDirection: Axis.horizontal, child: DataTable(
      columns: [...shown.map((k) => DataColumn(label: Text(_label(k))), if (modules[selected].key == 'leaves' || modules[selected].key == 'payroll') DataColumn(label: Text(ar ? 'الإجراء' : 'Action'))],
      rows: rows.whereType<Map>().map((r) => DataRow(cells: [...shown.map((k) => DataCell(ConstrainedBox(constraints: const BoxConstraints(maxWidth: 220), child: Text(_display(r[k]), overflow: TextOverflow.ellipsis)))), if (modules[selected].key == 'leaves' || modules[selected].key == 'payroll') DataCell(_workflowActions(r))])).toList(),
    )));
  }

  Widget _workflowActions(Map row) {
    final key = modules[selected].key;
    final status = row['status']?.toString() ?? '';
    if (key == 'leaves' && status == 'pending') return Wrap(spacing: 4, children: [
      IconButton(tooltip: ar ? 'موافقة' : 'Approve', icon: const Icon(Icons.check_circle_outline), onPressed: () => _reviewLeave(row['id'] as int, 'approved')),
      IconButton(tooltip: ar ? 'رفض' : 'Reject', icon: const Icon(Icons.cancel_outlined), onPressed: () => _reviewLeave(row['id'] as int, 'rejected')),
    ]);
    if (key == 'payroll' && (status == 'draft' || status == 'approved')) return IconButton(
      tooltip: status == 'draft' ? (ar ? 'اعتماد' : 'Approve') : (ar ? 'تأكيد الدفع' : 'Mark paid'),
      icon: Icon(status == 'draft' ? Icons.verified_outlined : Icons.payments_outlined),
      onPressed: () => _changePayrollStatus(row['id'] as int, status == 'draft' ? 'approved' : 'paid'));
    return const SizedBox.shrink();
  }
  Future<void> _reviewLeave(int id, String decision) async {
    try { await widget.api.request('POST', '/leaves/$id/review/', widget.token, body: {'decision': decision}); await _loadRows(); }
    catch (e) { if (mounted) setState(() => error = e.toString()); }
  }
  Future<void> _changePayrollStatus(int id, String status) async {
    final confirm = await showDialog<bool>(context: context, builder: (ctx) => AlertDialog(
      title: Text(ar ? 'تأكيد الإجراء' : 'Confirm action'),
      content: Text(status == 'paid' ? (ar ? 'هل تؤكد تسجيل صرف الراتب؟' : 'Confirm this payroll as paid?') : (ar ? 'هل تريد اعتماد مسير الرواتب؟' : 'Approve this payroll batch?')),
      actions: [TextButton(onPressed: () => Navigator.pop(ctx, false), child: Text(ar ? 'إلغاء' : 'Cancel')), FilledButton(onPressed: () => Navigator.pop(ctx, true), child: Text(ar ? 'تأكيد' : 'Confirm'))],
    ));
    if (confirm != true) return;
    try { await widget.api.request('POST', '/payroll/$id/status/', widget.token, body: {'status': status}); await _loadRows(); }
    catch (e) { if (mounted) setState(() => error = e.toString()); }
  }
  String _label(String key) => ({'employee_number':'الرقم الوظيفي','full_name':'الاسم','employee_name':'الموظف','job_title':'المسمى','work_date':'التاريخ','check_in':'الحضور','check_out':'الانصراف','status':'الحالة','leave_type':'نوع الإجازة','start_date':'من','end_date':'إلى','period_start':'بداية الفترة','period_end':'نهاية الفترة','net_salary':'الصافي','name':'الاسم','code':'الرمز','start_time':'البداية','end_time':'النهاية'}[key] ?? key);
}
class _Module { final String key, ar, en; final IconData icon; const _Module(this.key,this.ar,this.en,this.icon); }
class _Field { final String key, ar, en; final bool required, numeric; const _Field(this.key,this.ar,this.en,[this.required=false,this.numeric=false]); }
