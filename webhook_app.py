import os
import logging
from aiohttp import web

from aiogram import Bot
from aiogram.types import Update
from aiogram.client.default import DefaultBotProperties

# 👇 اینا رو از main.py ایمپورت می‌کنیم
from main import dp, init_db, API_TOKEN, ADMIN_ID

logging.basicConfig(level=logging.INFO)

# از محیط سرور می‌گیریم، ولی اگر نباشه از توکن main.py استفاده می‌کنیم
BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN", API_TOKEN)

# آدرس وبهوک (این رو بعداً روی سرور تنظیم می‌کنیم، مثل:
# https://your-app-name.onrender.com/webhook)
WEBHOOK_URL = os.getenv("WEBHOOK_URL")

# مسیری که روی سرور برای وبهوک استفاده می‌کنیم
WEBHOOK_PATH = "/webhook"

# پورتی که سرور باید روی اون گوش بده (هاست رایگان معمولاً PORT رو ست می‌کنه)
PORT = int(os.getenv("PORT", "8080"))

# خود Bot (مثل main.py ولی برای این فایل)
bot = Bot(
    token=BOT_TOKEN,
    default=DefaultBotProperties(parse_mode="HTML")
)


async def handle_webhook(request: web.Request):
    """
    این تابع هر بار که تلگرام آپدیت جدید بفرسته صدا زده می‌شه.
    """
    data = await request.json()
    update = Update.model_validate(data)
    await dp.feed_update(bot, update)
    return web.Response(text="OK")


async def on_startup(app: web.Application):
    """
    این تابع موقع استارت سرویس روی سرور اجرا می‌شه.
    """
    logging.info("Starting up... init DB and set webhook")
    # دیتابیس رو آماده کن
    await init_db()

    # اگه WEBHOOK_URL مشخص نشده بود، خطا می‌گیریم (روی سرور باید ست بشه)
    if not WEBHOOK_URL:
        logging.error("WEBHOOK_URL is not set in environment!")
        return

    await bot.set_webhook(
        url=WEBHOOK_URL,
        drop_pending_updates=True
    )
    logging.info(f"Webhook set to: {WEBHOOK_URL}")


async def on_shutdown(app: web.Application):
    """
    هنگام خاموش شدن سرویس، وبهوک رو پاک می‌کنیم.
    """
    logging.info("Shutting down... delete webhook")
    await bot.delete_webhook()


def create_app() -> web.Application:
    app = web.Application()
    app.on_startup.append(on_startup)
    app.on_shutdown.append(on_shutdown)

    # مسیر وبهوک (POST) → تلگرام روی این آدرس آپدیت‌ها رو POST می‌کنه
    app.router.add_post(WEBHOOK_PATH, handle_webhook)

    # یه مسیر ساده برای تست (GET /)
    async def index(request):
        return web.Response(text="Bot is running ✅")

    app.router.add_get("/", index)

    return app


if __name__ == "__main__":
    app = create_app()
    # روی همه‌ی اینترفیس‌ها گوش بده، روی پورتی که هاست مشخص می‌کنه یا 8080
    web.run_app(app, host="0.0.0.0", port=PORT)
