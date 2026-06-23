# database/db_handler.py
import aiosqlite
from config import DB_NAME

async def init_db():
    async with aiosqlite.connect(DB_NAME) as db:
        # جدول الطلاب
        await db.execute("""
            CREATE TABLE IF NOT EXISTS students (
                user_id INTEGER PRIMARY KEY,
                fullname TEXT,
                seat_number TEXT UNIQUE,
                section TEXT, -- علمي أو أدبي
                registered_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)
        
        # جدول المواد الدراسية
        await db.execute("""
            CREATE TABLE IF NOT EXISTS subjects (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                section TEXT NOT NULL -- علمي, أدبي, مشترك
            )
        """)
        
        # جدول الأسئلة الوزارية (يدعم بابل شيت: اختيار من متعدد وصح وخطأ)
        await db.execute("""
            CREATE TABLE IF NOT EXISTS questions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                subject_id INTEGER,
                year INTEGER, -- السنة الوزارية مثلاً 2024
                question_text TEXT NOT NULL,
                type TEXT, -- 'MCQ' أو 'TF' (صح وخطأ)
                option_a TEXT,
                option_b TEXT,
                option_c TEXT,
                option_d TEXT,
                correct_option TEXT, -- A, B, C, D أو True, False
                FOREIGN KEY (subject_id) REFERENCES subjects(id)
            )
        """)
        
        # جدول جلسات الاختبار الحالية (تتبع الوقت ومنع الغش)
        await db.execute("""
            CREATE TABLE IF NOT EXISTS exam_sessions (
                user_id INTEGER PRIMARY KEY,
                subject_id INTEGER,
                started_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                duration_minutes INTEGER,
                current_question_index INTEGER DEFAULT 0,
                score INTEGER DEFAULT 0,
                FOREIGN KEY (user_id) REFERENCES students(user_id)
            )
        """)
        
        await db.commit()

# دالة لتسجيل طالب جديد
async def add_student(user_id, fullname, seat_number, section):
    try:
        async with aiosqlite.connect(DB_NAME) as db:
            await db.execute(
                "INSERT INTO students (user_id, fullname, seat_number, section) VALUES (?, ?, ?, ?)",
                (user_id, fullname, seat_number, section)
            )
            await db.commit()
            return True
    except aiosqlite.IntegrityError:
        return False # رقم الجلوس أو المستخدم مسجل مسبقاً

# دالة لجلب الطالب
async def get_student(user_id):
    async with aiosqlite.connect(DB_NAME) as db:
        async with db.execute("SELECT * FROM students WHERE user_id = ?", (user_id,)) as cursor:
            return await cursor.fetchone()

# دالة لإدخال مواد تجريبية تلقائياً إذا كانت فارغة
async def seed_subjects():
    async with aiosqlite.connect(DB_NAME) as db:
        async with db.execute("SELECT COUNT(*) FROM subjects") as cursor:
            count = (await cursor.fetchone())[0]
        if count == 0:
            subjects = [
                ("القرآن الكريم", "مشترك"), ("التربية الإسلامية", "مشترك"),
                ("اللغة العربية", "مشترك"), ("اللغة الإنجليزية", "مشترك"),
                ("الرياضيات", "علمي"), ("الفيزياء", "علمي"),
                ("الكيمياء", "علمي"), ("الأحياء", "علمي"),
                ("التاريخ", "أدبي"), ("الجغرافيا", "أدبي")
            ]
            await db.executemany("INSERT INTO subjects (name, section) VALUES (?, ?)", subjects)
            await db.commit()
