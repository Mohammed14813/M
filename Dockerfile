# استخدام نسخة بايثون مستقرة وخفيفة مبنية على توزيعة Alpine أو Slim لتوفير المساحة وسرعة التشغيل
FROM python:3.10-slim

# منع بايثون من كتابة ملفات التخزين المؤقت (.pyc) داخل الحاوية
ENV PYTHONDONTWRITEBYTECODE=1

# إجبار بايثون على إرسال المخرجات (Logs) مباشرة إلى شاشة المنصة دون تأخير لقراءة الأخطاء فوراً
ENV PYTHONUNBUFFERED=1

# تحديد المجلد الرئيسي داخل الحاوية الذي ستوضع فيه ملفات البوت
WORKDIR /app

# تحديث حزم النظام الأساسية وتثبيت الأدوات المساعدة (مهم جداً للتعامل مع قواعد البيانات والمكتبات المعقدة)
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    && rm -rf /var/lib/apt/lists/*

# نسخ ملف المكتبات المطلوبة أولاً للاستفادة من الـ Cache أثناء إعادة البناء
COPY requirements.txt /app/

# تثبيت المكتبات البرمجية وتحديث أداة pip
RUN pip install --no-cache-dir --upgrade pip \
    && pip install --no-cache-dir -r requirements.txt

# نسخ كافة ملفات ومجلدات مشروع البوت (المواد، الأسئلة، المعالجات) إلى داخل الحاوية
COPY . /app/

# فتح المنفذ الخاص بخادم الحفاظ على الحياة (Keep-Alive) لتلقي طلبات الـ Ping
EXPOSE 8080

# الأمر النهائي والأساسي لتشغيل البوت فور إقلاع الحاوية
CMD ["python", "main.py"]
