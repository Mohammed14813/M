# handlers/start.py
from aiogram import Router, types
from aiogram.filters import CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.utils.keyboard import InlineKeyboardBuilder
from database import db_handler as db

router = Router()

class RegistrationStates(StatesGroup):
    waiting_for_name = State()
    waiting_for_seat = State()
    waiting_for_section = State()

@router.message(CommandStart())
async def cmd_start(message: types.Message, state: FSMContext):
    student = await db.get_student(message.from_user.id)
    if student:
        await message.answer(f"أهلاً بك مجدداً يا {student[1]} في منصة الاختبارات الوزارية لثالث ثانوي.\nاضغط على /exams لبدء اختبار جديد.")
        return
        
    await message.answer("مرحباً بك في بوت محاكاة الاختبارات الوزارية اليمنية (ثالث ثانوي).\nالرجاء إدخال اسمك الثلاثي للبدء:")
    await state.set_state(RegistrationStates.waiting_for_name)

@router.message(RegistrationStates.waiting_for_name)
async def process_name(message: types.Message, state: FSMContext):
    await state.update_data(fullname=message.text)
    await message.answer("ممتاز، الآن الرجاء إدخال رقم الجلوس الافتراضي أو الحقيقي الخاص بك (أرقام فقط):")
    await state.set_state(RegistrationStates.waiting_for_seat)

@router.message(RegistrationStates.waiting_for_seat)
async def process_seat(message: types.Message, state: FSMContext):
    if not message.text.isdigit():
        await message.answer("الرجاء إدخال رقم جلوس صالح (أرقام فقط):")
        return
        
    await state.update_data(seat_number=message.text)
    
    # لوحة اختيار القسم
    builder = InlineKeyboardBuilder()
    builder.button(text="علمي 🧪", callback_data="section_scientific")
    builder.button(text="أدبي 📚", callback_data="section_literary")
    
    await message.answer("اختر القسم الخاص بك:", reply_markup=builder.as_markup())
    await state.set_state(RegistrationStates.waiting_for_section)

@router.callback_query(RegistrationStates.waiting_for_section)
async def process_section(callback: types.CallbackQuery, state: FSMContext):
    section_map = {"section_scientific": "علمي", "section_literary": "أدبي"}
    chosen_section = section_map.get(callback.data)
    
    user_data = await state.get_data()
    
    # حفظ في قاعدة البيانات
    success = await db.add_student(
        user_id=callback.from_user.id,
        fullname=user_data['fullname'],
        seat_number=user_data['seat_number'],
        section=chosen_section
    )
    
    if success:
        await callback.message.edit_text(
            f"🎉 تم تسجيلك بنجاح وعمل رقم جلوسك!\n\n"
            f"👤 الاسم: {user_data['fullname']}\n"
            f"🆔 رقم الجلوس: {user_data['seat_number']}\n"
            f"📐 القسم: {chosen_section}\n\n"
            f"تمنياتنا لك بالتوفيق والنجاح. لتصفح المواد وبدء الاختبارات اكتب الأمر: /exams"
        )
    else:
        await callback.message.edit_text("❌ حدث خطأ، يبدو أن رقم الجلوس هذا مستخدم مسبقاً. أعد تشغيل البوت عبر /start")
        
    await state.clear()
    await callback.answer()
