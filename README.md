# RX-TEAM HR — v1.2.0 Evaluation Build

**المنتج:** RX-TEAM HR  
**نوع البيع:** ترخيص دائم (Perpetual On-Premises) بدفعة شراء واحدة لكل شركة/جهة مرخصة.  
**لا توجد اشتراكات شهرية أو سنوية، ولا فوترة متكررة داخل البرنامج.**  
**المطور:** CRZ101

> هذه حزمة تطوير/تقييم موسعة وليست إصداراً تجارياً معتمداً بعد. لا تستخدمها لإدارة رواتب حقيقية أو بيانات موظفين حساسة قبل إكمال بوابات الجاهزية والاختبارات المستقلة الموضحة في `docs/PRODUCTION-READINESS.md`.

## الوحدات المتاحة في الخادم والعميل
عميل Windows أصبح يحتوي على تنقل عربي/إنجليزي، اختيار الشركة النشطة، عرض قوائم الوحدات، ونماذج إنشاء أساسية للموظفين والحضور والإجازات والرواتب والورديات والفروع والأقسام. يتضمن أيضاً إجراءات اعتماد/رفض الإجازات واعتماد/تأكيد صرف الرواتب. لا تزال عمليات التعديل المتقدم والحذف المنطقي والبحث والتصفية والتصدير والتقارير غير مكتملة في واجهة العميل.
- حسابات المستخدمين وتسجيل الدخول باسم المستخدم عبر JWT.
- الشركات والفروع والأقسام والعضويات والأدوار الأساسية.
- ملفات الموظفين.
- الحضور والانصراف مع مصدر السجل والتحقق من الوقت.
- الورديات وساعات السماح والاستراحة.
- طلبات الإجازة مع الموافقة/الرفض وسجل المراجع.
- سجلات الرواتب: الأساسي والبدلات والمكافآت والخصومات وصافي الراتب المحسوب وحالات المسودة/المعتمد/المدفوع/الملغي.
- سجل تدقيق للأحداث الرئيسية.
- لوحة Django Admin لإدارة بيانات النظام.

## نموذج البيع الدائم
- تثبيت مستقل داخل خادم العميل أو شبكته الداخلية.
- دفعة شراء واحدة تمنح حق استخدام دائم للإصدار المتفق عليه وفق عقد الترخيص.
- لا يوجد اشتراك ولا إيقاف للبرنامج بسبب عدم دفع رسوم دورية.
- التحديثات الرئيسية والدعم والصيانة بعد فترة الضمان يمكن بيعها كخدمة اختيارية منفصلة، وليست شرطاً لاستمرار عمل النسخة المشتراة.
- الترخيص الافتراضي يجب أن يحدد الجهة القانونية، عدد المستخدمين/الموظفين أو حدود النسخة، وعدد مواقع التثبيت، وحق النسخ الاحتياطي. لا تعِد بترخيص غير محدود قبل تحديد العقد.

## حساب مدير النظام
بعد تطبيق migrations:
```powershell
cd backend
python manage.py bootstrap_admin --generate-password
```
اسم المستخدم `admin` وكلمة المرور تُولد مرة واحدة وتظهر في الطرفية. ينشئ الأمر أيضاً الشركة الرئيسية ويمنح المدير دور المالك. احفظ كلمة المرور في مدير كلمات مرور. لا توجد كلمة مرور افتراضية مشتركة داخل ملفات المنتج.

لوحة الإدارة: `http://127.0.0.1:8000/admin/` محلياً. لا تعرضها على الإنترنت دون HTTPS وإعدادات النشر الآمن.

## تشغيل Docker للتقييم
1. انسخ `.env.example` إلى `.env`.
2. استبدل جميع `CHANGE_ME` بأسرار فريدة قوية، واضبط `DJANGO_ALLOWED_HOSTS`.
3. شغّل:
```powershell
docker compose --env-file .env -f infrastructure\docker-compose.yml up -d --build
```
4. أنشئ حساب المدير داخل الحاوية:
```powershell
docker compose --env-file .env -f infrastructure\docker-compose.yml exec api python manage.py bootstrap_admin --generate-password
```
5. ضع reverse proxy مع HTTPS قبل الوصول عن بُعد.

## تشغيل تطوير محلي
- ثبّت Python 3.12 x64 وPostgreSQL 16.
- اضبط `.env` واجعل `POSTGRES_HOST=127.0.0.1`.
- شغّل `scripts\setup-windows.ps1` ثم `scripts\run-api-windows.ps1`.
- للتجارب فقط يمكن اختيار SQLite عبر `DATABASE_ENGINE=sqlite`؛ الإنتاج الموصى به PostgreSQL.

## API
- `POST /api/auth/token/` — username/password
- `POST /api/auth/token/refresh/`
- `GET /api/me/`
- `GET /api/companies/` و`POST /api/companies/create/`
- `GET|POST /api/branches/` و`/api/departments/`
- `GET|POST /api/employees/`
- `GET|POST /api/attendance/`
- `GET|POST /api/shifts/`
- `GET|POST /api/leaves/` و`POST /api/leaves/{id}/review/`
- `GET|POST /api/payroll/` و`POST /api/payroll/{id}/status/`

طلبات الشركة تتطلب JWT و`X-Company-ID`؛ الخادم يعيد التحقق من عضوية الحساب في كل طلب.

## الفحوصات
```powershell
cd backend
$env:DATABASE_ENGINE="sqlite"
$env:DJANGO_DEBUG="1"
python manage.py check
python manage.py test
python manage.py makemigrations --check --dry-run
```

## Flutter Web (Cloudflare Pages / Netlify)
يُنشر تطبيق Flutter Web من `desktop/build/web`، مع استمرار دعم إعداد Netlify الموجود. عنوان API الإنتاجي مضبوط مركزياً؛ لا يحتاج الموظف إلى إدخاله. يمكن للمطور تغييره عند البناء باستخدام `--dart-define=API_BASE_URL=https://api.example.com/api`. اضبط `CORS_ALLOWED_ORIGINS` على أصول الإنتاج والنطاقات المخصصة المستخدمة صراحة. يسمح Django تلقائياً بمعاينات HTTPS التابعة للمشروع فقط على نطاق `rx-team-hr-v1-2-0-evaluation.pages.dev`؛ لا يسمح بمصادر Cloudflare Pages الأخرى أو النطاقات المشابهة.

## Windows Desktop
عميل Flutter يتضمن الآن واجهة وحدات تشغيلية أولية. ما زال يحتاج مراجعة UX واختباراً على Windows، وتخزين أسرار آمن، واستكمال التعديل والبحث والتقارير. لتوليد Windows runner:
```powershell
cd desktop
flutter create --platforms=windows .
flutter pub get
flutter run -d windows
```
لا يوجد EXE موقع رقمياً ضمن هذه الحزمة. يلزم بناء واختبار وتوقيع على Windows قبل التسليم التجاري.

راجع `docs/DEPLOYMENT.md`, `docs/PRODUCTION-READINESS.md`, `docs/PERPETUAL-LICENSE.md`.


## إصدار 1.2.0 — ما تغير
- إصلاح تعريفات serializer الخاصة بالحضور التي كانت تشير بالخطأ إلى عدة موديلات في Meta.
- إصلاح تعريف serializer في endpoints الحضور.
- إضافة عميل Windows متعدد الوحدات مع اختيار الشركة وإرسال X-Company-ID.
- إضافة إجراءات موافقة/رفض الإجازات واعتماد/تأكيد دفع الرواتب مع نافذة تأكيد.
- إضافة قالب Inno Setup للمثبت.
- إضافة أداة إصدار/التحقق من ملف ترخيص دائم بتوقيع RSA؛ الأداة لا تعني أن التحقق مدمج بالكامل في تطبيق Flutter أو الخادم بعد.

### تثبيت Windows
1. نفّذ `scripts\build-windows.ps1` على Windows مع Flutter SDK.
2. افتح `installer\RX-TEAM-HR.iss` بواسطة Inno Setup Compiler.
3. تأكد أن ملف التشغيل الناتج `rx_team_hr.exe` وأن ملفات Flutter Release موجودة.
4. وقّع EXE والمثبت بشهادة Code Signing قبل التوزيع.

### الترخيص الدائم — أداة أولية
تتطلب الأداة حزمة `cryptography`، ويمكن إنشاء مفاتيح RSA وإصدار ملف موقّع والتحقق منه:
```bash
python -m pip install cryptography
python tools/license_tool.py keygen
python tools/license_tool.py issue --private rx-license-private.pem --customer "Customer Ltd" --company "Customer Company" --seats 50 --license-id RX-2026-0001 --output customer.lic
python tools/license_tool.py verify --public rx-license-public.pem --license customer.lic
```
احتفظ بالمفتاح الخاص خارج أجهزة العملاء. يلزم دمج المفتاح العام والتحقق من التوقيع وحدود المقاعد داخل الخادم والعميل قبل وصف الترخيص بأنه مفروض تقنياً.
