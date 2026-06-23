# main.py
import asyncio
import logging
from aiogram import Bot, Dispatcher
from config import TOKEN
import db_handler as db  # 👈 تعديل مسار قاعدة البيانات لأنها بالخارج أيضاً
import start, exam_engine, admin  # 👈 الاستدعاء الصحيح بدون مجلد handlers
from keep_alive import start_webhook_server
from apscheduler.schedulers.asyncio import AsyncIOScheduler


# إعداد السجلات لقراءة البيانات والأخطاء من السيرفر
logging.basicConfig(level=logging.INFO)

async def main():
    # 1. تهيئة قاعدة البيانات وإدخال المواد الأساسية تلقائياً
    await db.init_db()
    await db.seed_subjects()
    
    # 2. تهيئة مجدل المهام الخلفية لإدارة وقت الاختبارات
    scheduler = AsyncIOScheduler()
    scheduler.start()
    
    # 3. إنشاء كائن البوت والموزع
    bot = Bot(token=TOKEN)
    dp = Dispatcher()
    
    # تمرير الـ scheduler والـ bot كمتغيرات عامة لتكون متاحة داخل الملفات الأخرى
    dp["scheduler"] = scheduler
    dp["bot"] = bot
    
    # 4. تسجيل الموجهين (Handlers) بالترتيب الصحيح
    dp.include_router(start.router)
    dp.include_router(exam_engine.router)
    dp.include_router(admin.router)  # 👈 تم إضافة توجيه لوحة تحكم المسؤول هنا
    
    # 5. تشغيل خادم الويب الملحق (Keep-Alive) لمنع السيرفر من النوم
    await start_webhook_server()
    
    logging.info("🚀 البوت يعمل الآن بكامل طاقته مع لوحة التحكم وحماية الوقت الوزاري...")
    
    # 6. بدء استقبال رسائل تليجرام (Long Polling)
    await dp.start_polling(bot)

if __name__ == '__main__':
    try:
        asyncio.run(main())
    except (KeyboardInterrupt, SystemExit):
        logging.info("تم إيقاف البوت بنجاح.")
