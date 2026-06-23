# handlers/admin.py
from aiogram import Router, types, F
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.utils.keyboard import InlineKeyboardBuilder
import aiosqlite
from config import DB_NAME, ADMIN_ID

router = Router()

# تعريف مراحل إدخال السؤال
class AddQuestionStates(StatesGroup):
    waiting_for_subject = State()
    waiting_for_type = State()
    waiting_for_text = State()
    waiting_for_options_count = State()
    waiting_for_options_text = State()
    waiting_for_correct = State()

@router.message(Command("admin"))
async def admin_panel(message: types.Message):
    if message.from_user.id != ADMIN_ID:
        await message.answer("❌ عذراً، هذا الأمر مخصص لمدير النظام فقط.")
        return
        
    builder = InlineKeyboardBuilder()
    builder.button(text="➕ إضافة سؤال وزاري جديد", callback_data="admin_add_q")
    await message.answer("👋 أهلاً بك في لوحة تحكم الامتحانات الوزارية. اختر إجراءً:", reply_markup=builder.as_markup())

@router.callback_query(F.data == "admin_add_q")
async def admin_start_add(callback: types.CallbackQuery, state: FSMContext):
    if callback.from_user.id != ADMIN_ID: return
    
    # جلب المواد المتوفرة
    async with aiosqlite.connect(DB_NAME) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute("SELECT * FROM subjects") as cursor:
            subjects = await cursor.fetchall()
            
    builder = InlineKeyboardBuilder()
    for sub in subjects:
        builder.button(text=f"📚 {sub['name']}", callback_data=f"admin_sub_{sub['id']}")
        
    builder.adjust(2)
    await callback.message.edit_text("📌 اختر المادة التي تريد إضافة السؤال إليها:", reply_markup=builder.as_markup())
    await state.set_state(AddQuestionStates.waiting_for_subject)
    await callback.answer()

@router.callback_query(AddQuestionStates.waiting_for_subject, F.data.startswith("admin_sub_"))
async def admin_choose_type(callback: types.CallbackQuery, state: FSMContext):
    subject_id = int(callback.data.split("_")[2])
    await state.update_data(subject_id=subject_id, year=2026) # افتراض السنة الحالية
    
    builder = InlineKeyboardBuilder()
    builder.button(text="📝 اختيار من متعدد (MCQ)", callback_data="type_MCQ")
    builder.button(text="✔️❌ صح أم خطأ (TF)", callback_data="type_TF")
    
    await callback.message.edit_text("❓ اختر نوع السؤال الكنترولي:", reply_markup=builder.as_markup())
    await state.set_state(AddQuestionStates.waiting_for_type)
    await callback.answer()

@router.callback_query(AddQuestionStates.waiting_for_type, F.data.startswith("type_"))
async def admin_ask_text(callback: types.CallbackQuery, state: FSMContext):
    q_type = callback.data.split("_")[1]
    await state.update_data(q_type=q_type)
    
    await callback.message.edit_text("✍️ حسناً، الآن أرسل (نص السؤال) الذي سيظهر للطلاب:")
    await state.set_state(AddQuestionStates.waiting_for_text)
    await callback.answer()

@router.message(AddQuestionStates.waiting_for_text)
async def admin_save_text(message: types.Message, state: FSMContext):
    await state.update_data(question_text=message.text)
    data = await state.get_data()
    
    if data['q_type'] == 'TF':
        # إذا كان صح وخطأ، ننتقل مباشرة لتحديد الإجابة الصحيحة
        builder = InlineKeyboardBuilder()
        builder.button(text="صح ✔️", callback_data="correct_True")
        builder.button(text="خطأ ❌", callback_data="correct_False")
        await message.answer("🎯 حدد الإجابة الصحيحة لهذا السؤال:", reply_markup=builder.as_markup())
        await state.set_state(AddQuestionStates.waiting_for_correct)
    else:
        # إذا كان اختيار من متعدد، نسأله عن عدد الخيارات (من 2 إلى 4)
        builder = InlineKeyboardBuilder()
        builder.button(text="خيارين (2)", callback_data="count_2")
        builder.button(text="3 خيارات", callback_data="count_3")
        builder.button(text="4 خيارات (النمط الوزاري)", callback_data="count_4")
        await message.answer("🔢 كم عدد الخيارات التي تريد وضعها لهذا السؤال؟", reply_markup=builder.as_markup())
        await state.set_state(AddQuestionStates.waiting_for_options_count)

@router.callback_query(AddQuestionStates.waiting_for_options_count, F.data.startswith("count_"))
async def admin_options_start(callback: types.CallbackQuery, state: FSMContext):
    count = int(callback.data.split("_")[1])
    await state.update_data(options_count=count, current_option_idx=0, options_list=[])
    
    await callback.message.edit_text("⬇️ أرسل الآن نص [ الخيار الأول (أ) ]:")
    await state.set_state(AddQuestionStates.waiting_for_options_text)
    await callback.answer()

@router.message(AddQuestionStates.waiting_for_options_text)
async def admin_collect_options(message: types.Message, state: FSMContext):
    data = await state.get_data()
    options_list = data['options_list']
    current_idx = data['current_option_idx']
    count = data['options_count']
    
    options_list.append(message.text)
    current_idx += 1
    
    if current_idx < count:
        letters = ["ب", "ج", "د"]
        await state.update_data(options_list=options_list, current_option_idx=current_idx)
        await message.answer(f"⬇️ ممتاز، أرسل الآن نص [ الخيار التالي ({letters[current_idx-1]}) ]:")
    else:
        # انتهى إدخال كافة الخيارات، نطلب منه تحديد الإجابة الصحيحة
        await state.update_data(options_list=options_list)
        builder = InlineKeyboardBuilder()
        letters_code = ["A", "B", "C", "D"]
        letters_text = ["أ", "ب", "ج", "د"]
        
        for i in range(count):
            builder.button(text=f"الخيار ({letters_text[i]}): {options_list[i]}", callback_data=f"correct_{letters_code[i]}")
            
        builder.adjust(1)
        await message.answer("🎯 الآن اختر الخيار الصحيح برمجياً لتعتمد عليه درجة الطالب:", reply_markup=builder.as_markup())
        await state.set_state(AddQuestionStates.waiting_for_correct)

@router.callback_query(AddQuestionStates.waiting_for_correct)
async def admin_finalize_question(callback: types.CallbackQuery, state: FSMContext):
    correct_ans = callback.data.split("_")[1]
    data = await state.get_data()
    
    # تحضير الخيارات للحفظ (وضع None للخيارات غير المستخدمة إذا كان العدد أقل من 4)
    opts = [None, None, None, None]
    if data['q_type'] == 'MCQ':
        for i in range(len(data['options_list'])):
            opts[i] = data['options_list'][i]
            
    async with aiosqlite.connect(DB_NAME) as db:
        await db.execute("""
            INSERT INTO questions (subject_id, year, question_text, type, option_a, option_b, option_c, option_d, correct_option)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            data['subject_id'], data['year'], data['question_text'], data['q_type'],
            opts[0], opts[1], opts[2], opts[3], correct_ans
        ))
        await db.commit()
        
    await callback.message.edit_text("✅ تم حفظ السؤال بنجاح في بنك الأسئلة الوزاري، وهو متاح للطلاب الآن ومحمي بالدرجات!")
    await state.clear()
    await callback.answer()
