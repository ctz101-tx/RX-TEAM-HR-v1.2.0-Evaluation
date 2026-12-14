# دليل التشغيل اليومي

## بدء التشغيل
```powershell
docker compose --env-file .env -f infrastructure\docker-compose.yml up -d
```

## إيقاف الخدمات دون حذف البيانات
```powershell
docker compose --env-file .env -f infrastructure\docker-compose.yml down
```

لا تستخدم `down -v` إلا إذا كنت تريد حذف قاعدة البيانات والبيانات نهائياً.

## عرض السجلات
```powershell
docker compose --env-file .env -f infrastructure\docker-compose.yml logs -f api
```

## النسخ الاحتياطي
شغّل `scripts\backup-postgres.ps1` ثم انسخ مجلد النسخ الاحتياطية إلى وسيط مشفر منفصل. لا تعتبر النسخة ناجحة قبل اختبار الاستعادة.

## تغيير كلمة مرور المدير
من داخل حاوية API:
```powershell
docker compose --env-file .env -f infrastructure\docker-compose.yml exec api python manage.py changepassword admin
```

## تنبيه
لا تكشف منفذ قاعدة البيانات أو Redis للإنترنت. استخدم HTTPS reverse proxy، وجدار حماية، وحسابات فردية لكل موظف، ونسخاً احتياطية مشفرة.
