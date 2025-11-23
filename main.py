import asyncio
import logging
import os

import aiosqlite
from aiogram import Bot, Dispatcher, F
from aiogram.filters import Command
from aiogram.types import (
    Message, CallbackQuery,
    InlineKeyboardMarkup, InlineKeyboardButton,
    ReplyKeyboardMarkup, KeyboardButton
)
from aiogram.client.default import DefaultBotProperties

# 🔴 اینجا توکن بات خودت را بگذار
API_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN", "7227827343:AAFMry230LlPlBGoOq5yeVSf1ka_nn0OVpo")

# 🔴 اینجا آیدی عددی (User ID) تلگرام خودت را بگذار (ادمین)
ADMIN_ID = int(os.getenv("ADMIN_ID", "117232097"))

logging.basicConfig(level=logging.INFO)

DB_PATH = "businesses.db"

# دسته‌بندی‌ها
CATEGORY_MAP = {
    "software": "💻 فناوری و نرم‌افزار",
    "industrial": "⚙️ صنعتی و تولید",
    "finance": "📊 مالی و حسابداری",
    "legal": "⚖️ حقوقی",
    "design": "🎨 طراحی و مارکتینگ",
}

# مناطق
AREA_MAP = {
    "innovation": "📍 منطقه نوآوری",
    "industrial": "🏭 منطقه صنعتی",
}

# ---------- دیتابیس ----------
async def init_db():
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            """
            CREATE TABLE IF NOT EXISTS businesses (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                category_key TEXT NOT NULL,
                area_key TEXT NOT NULL,
                description TEXT,
                services TEXT,
                phone TEXT,
                website TEXT,
                instagram TEXT,
                latitude REAL,
                longitude REAL,
                is_approved INTEGER DEFAULT 0
            )
            """
        )
        await db.commit()


async def add_business_to_db(data: dict):
    async with aiosqlite.connect(DB_PATH) as db:
        cursor = await db.execute(
            """
            INSERT INTO businesses
            (name, category_key, area_key, description, services, phone, website, instagram, latitude, longitude, is_approved)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0)
            """,
            (
                data.get("name"),
                data.get("category_key"),
                data.get("area_key"),
                data.get("description"),
                data.get("services"),
                data.get("phone"),
                data.get("website"),
                data.get("instagram"),
                data.get("latitude"),
                data.get("longitude"),
            ),
        )
        await db.commit()
        return cursor.lastrowid


async def search_businesses(query: str):
    pattern = f"%{query}%"
    async with aiosqlite.connect(DB_PATH) as db:
        cursor = await db.execute(
            """
            SELECT id, name, category_key, area_key, phone
            FROM businesses
            WHERE is_approved = 1 AND (
                name LIKE ? OR
                description LIKE ? OR
                services LIKE ?
            )
            ORDER BY id DESC
            LIMIT 20
            """,
            (pattern, pattern, pattern),
        )
        rows = await cursor.fetchall()
    return rows


async def get_business_by_id(biz_id: int):
    async with aiosqlite.connect(DB_PATH) as db:
        cursor = await db.execute(
            """
            SELECT id, name, category_key, area_key, description, services,
                   phone, website, instagram, latitude, longitude, is_approved
            FROM businesses
            WHERE id = ?
            """,
            (biz_id,),
        )
        row = await cursor.fetchone()
    return row


async def list_businesses_by_category_area(category_key: str = None, area_key: str = None, approved_only: bool = True):
    query = """
        SELECT id, name, category_key, area_key, phone
        FROM businesses
        WHERE 1=1
    """
    params = []
    if approved_only:
        query += " AND is_approved = 1"
    if category_key:
        query += " AND category_key = ?"
        params.append(category_key)
    if area_key:
        query += " AND area_key = ?"
        params.append(area_key)
    query += " ORDER BY id DESC LIMIT 30"

    async with aiosqlite.connect(DB_PATH) as db:
        cursor = await db.execute(query, params)
        rows = await cursor.fetchall()
    return rows


async def get_pending_businesses():
    async with aiosqlite.connect(DB_PATH) as db:
        cursor = await db.execute(
            """
            SELECT id, name, category_key, area_key, phone
            FROM businesses
            WHERE is_approved = 0
            ORDER BY id DESC
            LIMIT 30
            """
        )
        rows = await cursor.fetchall()
    return rows


async def get_approved_businesses():
    async with aiosqlite.connect(DB_PATH) as db:
        cursor = await db.execute(
            """
            SELECT id, name, category_key, area_key, phone
            FROM businesses
            WHERE is_approved = 1
            ORDER BY id DESC
            LIMIT 30
            """
        )
        rows = await cursor.fetchall()
    return rows


async def set_business_approved(biz_id: int, approved: bool):
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            "UPDATE businesses SET is_approved = ? WHERE id = ?",
            (1 if approved else 0, biz_id),
        )
        await db.commit()


async def delete_business(biz_id: int):
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            "DELETE FROM businesses WHERE id = ?",
            (biz_id,),
        )
        await db.commit()


def is_admin(user_id: int) -> bool:
    return user_id == ADMIN_ID

# ---------- کیبوردها ----------
def main_menu_keyboard():
    kb = [
        [KeyboardButton(text="🔍 جستجوی سریع خدمت")],
        [KeyboardButton(text="🗂 مرور بر اساس دسته‌بندی")],
        [KeyboardButton(text="📍 منطقه نوآوری"),
         KeyboardButton(text="🏭 منطقه صنعتی")],
        [KeyboardButton(text="➕ ثبت کسب‌وکار"),
         KeyboardButton(text="ℹ️ راهنما")],
    ]
    return ReplyKeyboardMarkup(keyboard=kb, resize_keyboard=True)


def categories_inline_keyboard():
    buttons = []
    for key, label in CATEGORY_MAP.items():
        buttons.append(
            [InlineKeyboardButton(text=label, callback_data=f"cat:{key}")]
        )
    return InlineKeyboardMarkup(inline_keyboard=buttons)


def areas_inline_keyboard():
    buttons = []
    for key, label in AREA_MAP.items():
        buttons.append(
            [InlineKeyboardButton(text=label, callback_data=f"area:{key}")]
        )
    return InlineKeyboardMarkup(inline_keyboard=buttons)


def businesses_inline_keyboard(rows, prefix="biz"):
    buttons = []
    for (biz_id, name, category_key, area_key, phone) in rows:
        label = f"{name} | {CATEGORY_MAP.get(category_key, category_key)}"
        buttons.append(
            [InlineKeyboardButton(text=label, callback_data=f"{prefix}:{biz_id}")]
        )
    return InlineKeyboardMarkup(inline_keyboard=buttons) if buttons else None


def admin_main_inline_keyboard():
    buttons = [
        [InlineKeyboardButton(text="📥 درخواست‌های در انتظار تایید", callback_data="admin:pending")],
        [InlineKeyboardButton(text="✅ کسب‌وکارهای تایید شده", callback_data="admin:approved")],
    ]
    return InlineKeyboardMarkup(inline_keyboard=buttons)


def admin_businesses_inline_keyboard(rows, mode: str):
    buttons = []
    for (biz_id, name, category_key, area_key, phone) in rows:
        area_label = AREA_MAP.get(area_key, area_key)
        label = f"{biz_id} | {name} ({area_label})"
        buttons.append(
            [InlineKeyboardButton(
                text=label,
                callback_data=f"admin:view:{biz_id}:{mode}"
            )]
        )
    return InlineKeyboardMarkup(inline_keyboard=buttons) if buttons else None


def admin_business_actions_keyboard(biz_id: int, mode: str):
    buttons = [
        [
            InlineKeyboardButton(text="✅ تایید", callback_data=f"admin:approve:{biz_id}:{mode}"),
            InlineKeyboardButton(text="🚫 عدم تایید", callback_data=f"admin:unapprove:{biz_id}:{mode}"),
        ],
        [
            InlineKeyboardButton(text="🗑 حذف", callback_data=f"admin:delete:{biz_id}:{mode}")
        ],
        [
            InlineKeyboardButton(text="↩️ برگشت به لیست", callback_data=f"admin:back:{mode}")
        ]
    ]
    return InlineKeyboardMarkup(inline_keyboard=buttons)

# ---------- وضعیت کاربر (FSM ساده) ----------
user_states = {}


def reset_user_state(user_id: int):
    user_states.pop(user_id, None)

# ---------- راه‌اندازی ربات ----------


bot = Bot(
    token=API_TOKEN,
    default=DefaultBotProperties(parse_mode="HTML")
)

dp = Dispatcher()

# ----- دستورات عمومی -----
@dp.message(Command("start"))
async def cmd_start(message: Message):
    reset_user_state(message.from_user.id)
    text = (
        "سلام 👋\n"
        "من ربات مرجع معرفی کسب‌وکارها در <b>منطقه نوآوری</b> و <b>منطقه صنعتی</b> هستم.\n\n"
        "می‌تونی خدمات مورد نیازت رو جستجو کنی یا کسب‌وکار خودت رو ثبت کنی."
    )
    await message.answer(text, reply_markup=main_menu_keyboard())


@dp.message(Command("help"))
async def cmd_help(message: Message):
    await message.answer(
        "با من می‌تونی:\n"
        "• جستجوی سریع خدمت انجام بدی (مثلاً: «طراح لوگو»)\n"
        "• کسب‌وکارها رو بر اساس دسته‌بندی یا منطقه ببینی\n"
        "• کسب‌وکار خودت رو ثبت کنی تا بقیه پیدات کنن\n"
        "از منوی پایین یکی از گزینه‌ها رو انتخاب کن."
    )


@dp.message(Command("admin"))
async def cmd_admin(message: Message):
    if not is_admin(message.from_user.id):
        await message.answer("⛔ شما دسترسی ادمین ندارید.")
        return

    await message.answer(
        "پنل مدیریت 👨‍💼\nیکی از گزینه‌های زیر را انتخاب کنید:",
        reply_markup=admin_main_inline_keyboard()
    )


@dp.message(F.text == "ℹ️ راهنما")
async def btn_help(message: Message):
    await cmd_help(message)

# ----- جستجوی سریع -----
@dp.message(F.text == "🔍 جستجوی سریع خدمت")
async def quick_search_start(message: Message):
    reset_user_state(message.from_user.id)
    await message.answer(
        "نوع خدمت مورد نیازت رو بنویس 👇\n"
        "مثال: «طراحی سایت»، «حسابدار»، «تعمیر لپ‌تاپ»، «چاپ سه‌بعدی»"
    )
    user_states[message.from_user.id] = {"step": "search_query"}

# ----- مرور بر اساس دسته -----
@dp.message(F.text == "🗂 مرور بر اساس دسته‌بندی")
async def browse_by_category(message: Message):
    await message.answer(
        "دسته‌بندی مورد نظر رو انتخاب کن:",
        reply_markup=categories_inline_keyboard()
    )

# ----- مرور بر اساس منطقه -----
@dp.message(F.text == "📍 منطقه نوآوری")
async def browse_innovation(message: Message):
    rows = await list_businesses_by_category_area(area_key="innovation")
    if not rows:
        await message.answer("فعلاً کسب‌وکاری برای منطقه نوآوری ثبت نشده.")
        return
    kb = businesses_inline_keyboard(rows)
    await message.answer("کسب‌وکارهای ثبت‌شده در منطقه نوآوری:", reply_markup=kb)


@dp.message(F.text == "🏭 منطقه صنعتی")
async def browse_industrial(message: Message):
    rows = await list_businesses_by_category_area(area_key="industrial")
    if not rows:
        await message.answer("فعلاً کسب‌وکاری برای منطقه صنعتی ثبت نشده.")
        return
    kb = businesses_inline_keyboard(rows)
    await message.answer("کسب‌وکارهای ثبت‌شده در منطقه صنعتی:", reply_markup=kb)

# ----- ثبت کسب‌وکار -----
@dp.message(F.text == "➕ ثبت کسب‌وکار")
async def add_business_start(message: Message):
    user_id = message.from_user.id
    user_states[user_id] = {"step": "add_name", "data": {}}
    await message.answer(
        "نام کسب‌وکارت چیه؟ 🏢",
        reply_markup=ReplyKeyboardMarkup(
            keyboard=[[KeyboardButton(text="لغو")]],
            resize_keyboard=True
        )
    )

# لوکیشن (اگر در مرحله لوکیشن باشه)
@dp.message(F.location)
async def handle_location(message: Message):
    user_id = message.from_user.id
    state = user_states.get(user_id)
    if not state:
        return
    if state.get("step") == "add_location":
        data = state.setdefault("data", {})
        data["latitude"] = message.location.latitude
        data["longitude"] = message.location.longitude

        biz_id = await add_business_to_db(data)
        reset_user_state(user_id)

        await message.answer(
            "✅ درخواست ثبت کسب‌وکار شما ثبت شد و بعد از تایید ادمین در لیست قرار می‌گیرد.\n"
            "ممنون از همراهی‌تان 🙌",
            reply_markup=main_menu_keyboard()
        )

        text = (
            "📥 درخواست جدید ثبت کسب‌وکار:\n"
            f"ID: {biz_id}\n"
            f"نام: {data.get('name')}\n"
            f"دسته: {CATEGORY_MAP.get(data.get('category_key'), data.get('category_key'))}\n"
            f"منطقه: {AREA_MAP.get(data.get('area_key'), data.get('area_key'))}\n"
            f"تلفن: {data.get('phone')}\n"
            "\nبرای مدیریت درخواست‌ها /admin را بزنید."
        )
        await bot.send_message(ADMIN_ID, text)

# ----- هندلر کلی متن‌ها -----
@dp.message(F.text)
async def handle_text(message: Message):
    user_id = message.from_user.id
    text = message.text.strip()
    state = user_states.get(user_id)

    # لغو
    if text == "لغو":
        reset_user_state(user_id)
        await message.answer("عملیات لغو شد.", reply_markup=main_menu_keyboard())
        return

    if state:
        step = state.get("step")
        data = state.setdefault("data", {})

        if step == "search_query":
            query = text
            results = await search_businesses(query)
            if not results:
                await message.answer("چیزی پیدا نکردم. 🔎\n"
                                     "می‌تونی با عبارت‌های ساده‌تر دوباره امتحان کنی.")
                return
            kb = businesses_inline_keyboard(results)
            await message.answer("نتایج پیدا شده:", reply_markup=kb)
            reset_user_state(user_id)
            return

        if step == "add_name":
            data["name"] = text
            state["step"] = "add_category"
            await message.answer(
                "دسته‌بندی کسب‌وکار رو انتخاب کن:",
                reply_markup=categories_inline_keyboard()
            )
            return

        if step == "add_description":
            data["description"] = text
            state["step"] = "add_services"
            await message.answer("کمی درباره خدمات و تخصص‌هات توضیح بده 🌟")
            return

        if step == "add_services":
            data["services"] = text
            state["step"] = "add_phone"
            await message.answer("شماره تماس کسب‌وکارت رو ارسال کن ☎️")
            return

        if step == "add_phone":
            data["phone"] = text
            state["step"] = "add_website"
            await message.answer(
                "آدرس وبسایت یا اینستاگرام رو بفرست (یا بنویس «ندارم»):"
            )
            return

        if step == "add_website":
            if text != "ندارم":
                if "instagram.com" in text or "@" in text:
                    data["instagram"] = text
                else:
                    data["website"] = text
            state["step"] = "add_location"
            await message.answer(
                "اگر دوست داری لوکیشن کسب‌وکارت رو بفرست (ارسال لوکیشن از تلگرام) 📍\n"
                "یا بنویس «رد شدن»."
            )
            return

        if step == "add_location":
            if text == "رد شدن":
                biz_id = await add_business_to_db(data)
                reset_user_state(user_id)

                await message.answer(
                    "✅ درخواست ثبت کسب‌وکار شما ثبت شد و بعد از تایید ادمین در لیست قرار می‌گیرد.\n"
                    "ممنون از همراهی‌تان 🙌",
                    reply_markup=main_menu_keyboard()
                )

                info_text = (
                    "📥 درخواست جدید ثبت کسب‌وکار:\n"
                    f"ID: {biz_id}\n"
                    f"نام: {data.get('name')}\n"
                    f"دسته: {CATEGORY_MAP.get(data.get('category_key'), data.get('category_key'))}\n"
                    f"منطقه: {AREA_MAP.get(data.get('area_key'), data.get('area_key'))}\n"
                    f"تلفن: {data.get('phone')}\n"
                    "\nبرای مدیریت درخواست‌ها /admin را بزنید."
                )
                await bot.send_message(ADMIN_ID, info_text)
                return

    # اگر متن جزو دکمه‌های منو نیست، جستجوی حدسی
    if text not in [
        "🔍 جستجوی سریع خدمت", "🗂 مرور بر اساس دسته‌بندی",
        "📍 منطقه نوآوری", "🏭 منطقه صنعتی",
        "➕ ثبت کسب‌وکار", "ℹ️ راهنما"
    ]:
        results = await search_businesses(text)
        if results:
            kb = businesses_inline_keyboard(results)
            await message.answer(
                "فکر می‌کنم دنبال این‌ها هستی 👇",
                reply_markup=kb
            )
        else:
            await message.answer(
                "متوجه نشدم چی می‌خوای 🤔\n"
                "می‌تونی از منوی پایین یکی از گزینه‌ها رو انتخاب کنی."
            )

# ----- کال‌بک‌های عمومی -----
@dp.callback_query(F.data.startswith("cat:"))
async def on_category_selected(callback: CallbackQuery):
    key = callback.data.split(":", 1)[1]
    user_id = callback.from_user.id
    state = user_states.get(user_id)

    if state and state.get("step") == "add_category":
        state["data"]["category_key"] = key
        state["step"] = "add_area"
        await callback.message.edit_text(
            "منطقه فعالیت کسب‌وکارت کجاست؟",
            reply_markup=areas_inline_keyboard()
        )
    else:
        rows = await list_businesses_by_category_area(category_key=key)
        if not rows:
            await callback.answer("کسب‌وکاری در این دسته پیدا نشد.", show_alert=True)
            return
        kb = businesses_inline_keyboard(rows)
        await callback.message.edit_text(
            f"کسب‌وکارها در دسته «{CATEGORY_MAP.get(key, key)}»:",
            reply_markup=kb
        )
    await callback.answer()


@dp.callback_query(F.data.startswith("area:"))
async def on_area_selected(callback: CallbackQuery):
    key = callback.data.split(":", 1)[1]
    user_id = callback.from_user.id
    state = user_states.get(user_id)

    if state and state.get("step") == "add_area":
        state["data"]["area_key"] = key
        state["step"] = "add_description"
        await callback.message.edit_text(
            "یک توضیح کوتاه درباره کسب‌وکارت بنویس ✏️"
        )
    else:
        rows = await list_businesses_by_category_area(area_key=key)
        if not rows:
            await callback.answer("کسب‌وکاری در این منطقه پیدا نشد.", show_alert=True)
            return
        kb = businesses_inline_keyboard(rows)
        await callback.message.edit_text(
            f"کسب‌وکارها در {AREA_MAP.get(key, key)}:",
            reply_markup=kb
        )
    await callback.answer()


@dp.callback_query(F.data.startswith("biz:"))
async def on_business_selected(callback: CallbackQuery):
    biz_id = int(callback.data.split(":", 1)[1])
    row = await get_business_by_id(biz_id)
    if not row:
        await callback.answer("این کسب‌وکار پیدا نشد.", show_alert=True)
        return

    (id_, name, category_key, area_key,
     description, services, phone,
     website, instagram, lat, lon, is_approved) = row

    text = f"<b>{name}</b>\n"
    text += f"دسته‌بندی: {CATEGORY_MAP.get(category_key, category_key)}\n"
    text += f"منطقه: {AREA_MAP.get(area_key, area_key)}\n\n"
    if description:
        text += f"{description}\n\n"
    if services:
        text += f"خدمات: {services}\n\n"
    if phone:
        text += f"☎️ {phone}\n"
    if website:
        text += f"🌐 {website}\n"
    if instagram:
        text += f"📸 {instagram}\n"

    await callback.message.edit_text(text)
    await callback.answer()

# ----- پنل ادمین -----
@dp.callback_query(F.data == "admin:pending")
async def admin_show_pending(callback: CallbackQuery):
    if not is_admin(callback.from_user.id):
        await callback.answer("دسترسی ندارید.", show_alert=True)
        return

    rows = await get_pending_businesses()
    if not rows:
        await callback.message.edit_text("هیچ درخواست در انتظار تاییدی وجود ندارد.")
        await callback.answer()
        return

    kb = admin_businesses_inline_keyboard(rows, mode="pending")
    await callback.message.edit_text(
        "📥 درخواست‌های در انتظار تایید:",
        reply_markup=kb
    )
    await callback.answer()


@dp.callback_query(F.data == "admin:approved")
async def admin_show_approved(callback: CallbackQuery):
    if not is_admin(callback.from_user.id):
        await callback.answer("دسترسی ندارید.", show_alert=True)
        return

    rows = await get_approved_businesses()
    if not rows:
        await callback.message.edit_text("فعلاً کسب‌وکار تایید شده‌ای ثبت نشده.")
        await callback.answer()
        return

    kb = admin_businesses_inline_keyboard(rows, mode="approved")
    await callback.message.edit_text(
        "✅ کسب‌وکارهای تایید شده:",
        reply_markup=kb
    )
    await callback.answer()


@dp.callback_query(F.data.startswith("admin:view:"))
async def admin_view_business(callback: CallbackQuery):
    if not is_admin(callback.from_user.id):
        await callback.answer("دسترسی ندارید.", show_alert=True)
        return

    _, _, biz_id_str, mode = callback.data.split(":")
    biz_id = int(biz_id_str)

    row = await get_business_by_id(biz_id)
    if not row:
        await callback.answer("این کسب‌وکار پیدا نشد (شاید حذف شده).", show_alert=True)
        return

    (id_, name, category_key, area_key,
     description, services, phone,
     website, instagram, lat, lon, is_approved) = row

    text = f"👨‍💼 <b>پنل ادمین - کسب‌وکار {id_}</b>\n\n"
    text += f"<b>{name}</b>\n"
    text += f"دسته‌بندی: {CATEGORY_MAP.get(category_key, category_key)}\n"
    text += f"منطقه: {AREA_MAP.get(area_key, area_key)}\n"
    text += f"وضعیت: {'✅ تایید شده' if is_approved else '⏳ در انتظار تایید'}\n\n"
    if description:
        text += f"{description}\n\n"
    if services:
        text += f"خدمات: {services}\n\n"
    if phone:
        text += f"☎️ {phone}\n"
    if website:
        text += f"🌐 {website}\n"
    if instagram:
        text += f"📸 {instagram}\n"

    await callback.message.edit_text(
        text,
        reply_markup=admin_business_actions_keyboard(biz_id, mode)
    )
    await callback.answer()


@dp.callback_query(F.data.startswith("admin:approve:"))
async def admin_approve_business(callback: CallbackQuery):
    if not is_admin(callback.from_user.id):
        await callback.answer("دسترسی ندارید.", show_alert=True)
        return

    _, _, biz_id_str, mode = callback.data.split(":")
    biz_id = int(biz_id_str)

    await set_business_approved(biz_id, True)
    await callback.answer("✅ کسب‌وکار تایید شد.", show_alert=False)

    if mode == "pending":
        await admin_show_pending(callback)
    else:
        await admin_show_approved(callback)


@dp.callback_query(F.data.startswith("admin:unapprove:"))
async def admin_unapprove_business(callback: CallbackQuery):
    if not is_admin(callback.from_user.id):
        await callback.answer("دسترسی ندارید.", show_alert=True)
        return

    _, _, biz_id_str, mode = callback.data.split(":")
    biz_id = int(biz_id_str)

    await set_business_approved(biz_id, False)
    await callback.answer("🚫 کسب‌وکار غیرفعال شد.", show_alert=False)

    if mode == "pending":
        await admin_show_pending(callback)
    else:
        await admin_show_approved(callback)


@dp.callback_query(F.data.startswith("admin:delete:"))
async def admin_delete_business(callback: CallbackQuery):
    if not is_admin(callback.from_user.id):
        await callback.answer("دسترسی ندارید.", show_alert=True)
        return

    _, _, biz_id_str, mode = callback.data.split(":")
    biz_id = int(biz_id_str)

    await delete_business(biz_id)
    await callback.answer("🗑 کسب‌وکار حذف شد.", show_alert=False)

    if mode == "pending":
        await admin_show_pending(callback)
    else:
        await admin_show_approved(callback)


@dp.callback_query(F.data.startswith("admin:back:"))
async def admin_back_to_list(callback: CallbackQuery):
    if not is_admin(callback.from_user.id):
        await callback.answer("دسترسی ندارید.", show_alert=True)
        return

    _, _, mode = callback.data.split(":")
    if mode == "pending":
        await admin_show_pending(callback)
    else:
        await admin_show_approved(callback)

# ---------- main ----------
async def main():
    await init_db()
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())
