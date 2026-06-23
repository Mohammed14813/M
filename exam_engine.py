# handlers/exam_engine.py
import asyncio
import time
from aiogram import Router, types, F, Bot
from aiogram.filters import Command
from aiogram.utils.keyboard import InlineKeyboardBuilder
from apscheduler.schedulers.asyncio import AsyncIOScheduler
import aiosqlite
from config import DB_NAME

router = Router()

async def get_exam_questions(subject_id):
    async with aiosqlite.connect(DB_NAME) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute(
            "SELECT * FROM questions WHERE subject_id = ? ORDER BY RANDOM() LIMIT 20", 
            (subject_id,)
        ) as cursor:
            return await cursor.fetchall()

# دالة الجدولة الخلفية التي تنفذ تلقائياً عند انتهاء الوقت الحقيقي
async def auto_close_exam_job(bot: Bot, user_id: int, subject_name: str):
    async with aiosqlite.connect(DB_NAME) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute("SELECT score FROM exam_sessions WHERE user_id = ?", (user_id,)) as cursor:
            session = await cursor.fetchone()
        
        if session:
            # إذا وجدت الجلسة، فهذا يعني أن الطالب لم يكمل وقام الوقت بقفله
            await db.execute("DELETE FROM exam_sessions WHERE user_id = ?", (user_id,))
            await db.commit()
            
            score = session['score']
            percentage = (score / 100) * 100 # افتراضاً من 100 درجة
            
            # إرسال رسالة قسرية للطالب في الخاص تخبره بانتهاء الوقت
            try:
                await bot.send_message(
                    user_id,
                    f"🚨 **سحب ورقة الإجابة وزاريّاً!**\n"
                    f"━━━━━━━━━━━━━━━\n"
                    f"لقد انتهى الوقت المحدد لاختبار مادة ({subject_name}) وتم قفل النظام تلقائياً.\n\n"
                    f"📊 محصلتك النهائية حتى لحظة الإغلاق: {score} درجة من 100."
                )
            except Exception as e:
                print(f"لم نتمكن من إرسال الرسالة للمستخدم: {e}")

@router.message(Command("exams"))
async def list_subjects(message: types.Message):
    async with aiosqlite.connect(DB_NAME) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute("SELECT * FROM subjects") as cursor:
            subjects = await cursor.fetchall()
            
    builder = InlineKeyboardBuilder()
    for sub in subjects:
        builder.button(text=f"📚 {sub['name']}", callback_data=f"start_exam_{sub['id']}_{sub['name']}")
    
    builder.adjust(2)
    await message.answer("🇾🇪 | اختر المادة الدراسية لبدء الاختبار الوزاري المحمي بالوقت:", reply_markup=builder.as_markup())

@router.callback_query(F.data.startswith("start_exam_"))
async def start_exam_session(callback: types.CallbackQuery, scheduler: AsyncIOScheduler, bot: Bot):
    parts = callback.data.split("_")
    subject_id = int(parts[2])
    subject_name = parts[3]
    user_id = callback.from_user.id
    
    questions = await get_exam_questions(subject_id)
    if not questions:
        await callback.answer("⚠️ لا توجد أسئلة متوفرة لهذه المادة حالياً.", show_alert=True)
        return
        
    duration_minutes = 30
    end_time = time.time() + (duration_minutes * 60)
    
    async with aiosqlite.connect(DB_NAME) as db:
        await db.execute("DELETE FROM exam_sessions WHERE user_id = ?", (user_id,))
        await db.execute(
            "INSERT INTO exam_sessions (user_id, subject_id, duration_minutes, current_question_index, score) VALUES (?, ?, ?, 0, 0)",
            (user_id, subject_id)
        )
        await db.commit()
        
    # 📌 هنا السحر: جدولة مهمة خلفية تقفل الاختبار بعد 30 دقيقة بدقة متناهية
    job_id = f"exam_{user_id}"
    # إزالة أي جدولة قديمة لنفس الطالب منعاً للتكرار
    if scheduler.get_job(job_id):
        scheduler.remove_job(job_id)
        
    scheduler.add_job(
        auto_close_exam_job,
        'interval',
        minutes=duration_minutes,
        id=job_id,
        args=[bot, user_id, subject_name]
    )
    
    await callback.message.edit_text("⏳ تم تفعيل مراقبة الوقت الوزاري الخلفية... بالتوفيق!")
    await send_question(callback.message, user_id, questions, 0, end_time, scheduler)
    await callback.answer()

async def send_question(message: types.Message, user_id: int, questions: list, index: int, end_time: float, scheduler: AsyncIOScheduler):
    remaining_time = int(end_time - time.time())
    if remaining_time <= 0:
        await finish_exam(message, user_id, questions, index, timeout=True, scheduler=scheduler)
        return
        
    if index >= len(questions):
        await finish_exam(message, user_id, questions, index, timeout=False, scheduler=scheduler)
        return
        
    q = questions[index]
    minutes, seconds = divmod(remaining_time, 60)
    
    text = (
        f"📝 **الاختبار الوزاري التجريبي**\n"
        f"⏱ الوقت المتبقي: {minutes:02d}:{seconds:02d}\n"
        f"📊 الفقرة رقم: ({index + 1} من {len(questions)})\n"
        f"━━━━━━━━━━━━━━━\n\n"
        f"❓ **السؤال:** {q['question_text']}\n\n"
    )
    
    builder = InlineKeyboardBuilder()
    if q['type'] == 'MCQ':
        text += f"أ) {q['option_a']}\nب) {q['option_b']}\nج) {q['option_c']}\nد) {q['option_d']}"
        builder.button(text="أ", callback_data=f"ans_{index}_A_{end_time}")
        builder.button(text="ب", callback_data=f"ans_{index}_B_{end_time}")
        builder.button(text="ج", callback_data=f"ans_{index}_C_{end_time}")
        builder.button(text="د", callback_data=f"ans_{index}_D_{end_time}")
    else:
        builder.button(text="✔️ صح", callback_data=f"ans_{index}_True_{end_time}")
        builder.button(text="❌ خطأ", callback_data=f"ans_{index}_False_{end_time}")
        
    builder.adjust(2)
    await message.edit_text(text, parse_mode="Markdown", reply_markup=builder.as_markup())

@router.callback_query(F.data.startswith("ans_"))
async def handle_answer(callback: types.CallbackQuery, scheduler: AsyncIOScheduler):
    parts = callback.data.split("_")
    index = int(parts[1])
    chosen_ans = parts[2]
    end_time = float(parts[3])
    user_id = callback.from_user.id
    
    async with aiosqlite.connect(DB_NAME) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute("SELECT subject_id FROM exam_sessions WHERE user_id = ?", (user_id,)) as cursor:
            session = await cursor.fetchone()
            
    if not session:
        await callback.answer("⚠️ انتهى وقت هذا الاختبار أو تم إغلاقه سلفاً.", show_alert=True)
        return
        
    questions = await get_exam_questions(session['subject_id'])
    current_q = questions[index]
    
    if chosen_ans == current_q['correct_option']:
        async with aiosqlite.connect(DB_NAME) as db:
            await db.execute("UPDATE exam_sessions SET score = score + 5 WHERE user_id = ?", (user_id,))
            await db.commit()
            
    await send_question(callback.message, user_id, questions, index + 1, end_time, scheduler)
    await callback.answer()

async def finish_exam(message: types.Message, user_id: int, questions: list, index: int, timeout: bool, scheduler: AsyncIOScheduler):
    # إزالة وظيفة الجدولة لأن الطالب أنهى الحل بنفسه قبل انتهاء الوقت
    job_id = f"exam_{user_id}"
    if scheduler.get_job(job_id):
        scheduler.remove_job(job_id)
        
    async with aiosqlite.connect(DB_NAME) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute("SELECT score FROM exam_sessions WHERE user_id = ?", (user_id,)) as cursor:
            session = await cursor.fetchone()
        await db.execute("DELETE FROM exam_sessions WHERE user_id = ?", (user_id,))
        await db.commit()
        
    score = session['score'] if session else 0
    total_possible = len(questions) * 5
    percentage = (score / total_possible) * 100
    
    if percentage >= 90: grade = "امتياز 🌟"
    elif percentage >= 80: grade = "جيد جداً 📜"
    elif percentage >= 65: grade = "جيد 📐"
    elif percentage >= 50: grade = "مقبول 👍"
    else: grade = "راسب 💔"
    
    status = "🚨 انتهى الوقت!" if timeout else "🏁 تم إكمال الاختبار!"
    
    await message.edit_text(
        f"{status}\n"
        f"━━━━━━━━━━━━━━━\n"
        f"📊 **النتيجة الرسمية للمحاكاة الوزارية:**\n"
        f"🔺 المحصلة: {score} من {total_possible} درجة.\n"
        f"📈 النسبة: {percentage:.2f}%\n"
        f"🏅 التقدير: {grade}"
    )
