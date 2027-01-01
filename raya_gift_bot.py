import os
import json
import time
import shutil
import tempfile
import logging
import sqlite3
import uuid
from contextlib import contextmanager
from datetime import datetime

from telegram import (
    Update, InlineKeyboardButton, InlineKeyboardMarkup,
    ReplyKeyboardMarkup, KeyboardButton, LabeledPrice,
)
from telegram.ext import (
    Application, CommandHandler, MessageHandler,
    CallbackQueryHandler, PreCheckoutQueryHandler,
    ContextTypes, filters,
)
from telegram.error import TelegramError

# ========== CONFIG ==========
BOT_TOKEN = os.environ.get("BOT_TOKEN", "").strip()
ADMIN_IDS = [int(x) for x in os.environ.get("ADMIN_IDS", "8048110540").replace(" ", "").split(",") if x.strip()]

BOT_USERNAME = os.environ.get("BOT_USERNAME", "RayaGiftBot").lstrip("@")
CHANNELS = [
    ("@RayaGift_Official", "https://t.me/RayaGift_Official"),
]
REFERRAL_POINTS = 1
SUPPORT_USERNAME = "@RayaGift_Bank"
WEBAPP_URL = os.environ.get("WEBAPP_URL", "").strip()

GIFTS = {
    "15_star": {"cost": 20},
    "25_star": {"cost": 32},
    "50_star": {"cost": 62},
}

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.environ.get("DB_PATH", "winner_gift.db")
if not os.path.isabs(DB_PATH):
    DB_PATH = os.path.join(BASE_DIR, DB_PATH)

logging.basicConfig(format="%(asctime)s - %(name)s - %(levelname)s - %(message)s", level=logging.INFO)
logger = logging.getLogger(__name__)

admin_states = {}


def fmt(x):
    return f"{round(float(x), 2):g}"


# ========== TRANSLATIONS (MAIN BOT) ==========
T = {
    "fa": {
        "choose_lang": "لطفاً زبان خود را انتخاب کنید:",
        "lang_saved": "✅ زبان شما تنظیم شد.",
        "welcome": "درود گلم به بات \" Winner Gift \" خوش اومدی🌹",
        "join_required": "برای استفاده از ربات، اول باید عضو کانال‌های زیر بشی 👇",
        "join_btn": "📢 عضویت در {channel}",
        "joined_btn": "✅ عضو شدم",
        "not_joined_yet": "هنوز عضو همه کانال‌ها نشدی ❌\nدوباره امتحان کن:",
        "joined_ok": "✅ تایید شد!",
        "btn_sponsor": "اسپانسری📈",
        "btn_shop": "فروشگاه گیفت🎁",
        "btn_invite": "دعوت دوستان👤",
        "btn_free_gift": "گیفت رایگان🪙",
        "btn_game_menu": "بازی‌ها🎮",
        "sponsor_msg": (
            "جهت رزرو اسپانسری پیام دهید:\n@ItzTanilan\n\n"
            "مضایای اسپانسری:\n"
            "+ جذب فوق‌العاده نسبت به قیمت\n"
            "+ رشد چنل در کمترین زمان"
        ),
        "shop_msg": (
            "قیمت گیفت های ۱۵ استارزی ← ۸۰ تومن🧸\n"
            "قیمت گیفت های ۲۵ استارزی ← ۱۳۰ تومن🌹\n"
            "قیمت گیفت های ۵۰ استارزی ← ۲۵۵ تومن🍾\n"
            "قیمت گیفت های ۱۰۰ استارزی ← ۵۱۰ تومن💎\n"
            "جهت سفارش پیام دهید:\n@ItzTanilan"
        ),
        "invite_msg": (
            "🔗 لینک دعوت اختصاصی کاربر:\n{link}\n\n"
            "👥 تعداد رفرال های کاربر: {count}\n\n"
            "دوستات رو دعوت کن ، هدیه بگیر🎁\n"
            "💰 از هر بازی رفرالت ۱۰٪ کمیسیون می‌گیری!"
        ),
        "gift_15_star": "گیفت ۱۵ استارزی 🧸",
        "gift_25_star": "گیفت ۲۵ استارزی 🌹",
        "gift_50_star": "گیفت ۵۰ استارزی 🍾",
        "gifts_menu": (
            "امتیازات کاربر : {pts} 🪙\n\n"
            "لیست گیفت های رایگان:\n"
            "گیفت های ۱۵ استارزی ← ۲۰ امتیاز🧸\n"
            "گیفت های ۲۵ استارزی ← ۳۲ امتیاز🌹\n"
            "گیفت های ۵۰ استارزی ← ۶۲ امتیاز🍾\n\n"
            "یکی از گیفت‌ها رو انتخاب کن 👇"
        ),
        "gift_btn": "{name} ← {cost} امتیاز",
        "not_enough_points": "موجودی امتیازات شما کافی نمیباشد.",
        "order_placed": (
            "سفارش شما ثبت شد و بعد از بررسی و تایید توسط ادمین انجام خواهد شد👤\n\n"
            "🆔 شماره سفارش: #{oid}\n"
            "🎁 گیفت: {gift}\n"
            "💰 امتیاز مورد نیاز: {cost}\n"
            "💎 امتیاز فعلی شما: {pts}\n\n"
            "⚠️ امتیاز پس از تایید ادمین کسر خواهد شد."
        ),
        "btn_back": "🔙 برگشت",
        "admin_panel": (
            "👨‍💼 پنل مدیریت\n\n"
            "👥 کاربران: {users}\n"
            "📦 سفارش‌های در انتظار: {pending}\n\n"
            "دستورات متنی:\n"
            "/addstock 15 10 → افزودن ۱۰ گیفت ۱۵ استارزی\n"
            "/inventory → دیدن موجودی\n"
            "/addpoints <id> <count> → افزودن امتیاز\n"
            "/setpoints <id> <count> → تنظیم امتیاز\n"
            "/backup → دانلود بکاپ دیتابیس\n"
            "/restore → آپلود و بازیابی دیتابیس"
        ),
        "admin_pending_btn": "📋 سفارش‌های در انتظار ({pending})",
        "admin_users_btn": "👥 لیست کاربران و زیرمجموعه‌ها",
        "admin_transfer_btn": "💸 انتقال امتیاز به کاربر",
        "admin_inventory_btn": "📦 موجودی گیفت‌ها",
        "no_pending": "✅ سفارش در انتظاری نیست.",
        "pending_title": "📋 {n} سفارش در انتظار:",
        "order_not_found": "سفارش پیدا نشد.",
        "order_details": (
            "📦 سفارش #{oid}\n\n"
            "👤 کاربر: {name} (@{username})\n"
            "🆔 آیدی: {uid}\n"
            "🎁 گیفت: {gift}\n"
            "💰 امتیاز مورد نیاز: {cost}\n"
            "💎 امتیاز فعلی کاربر: {pts}\n"
            "📊 وضعیت: {status}\n"
            "📦 موجودی این گیفت: {stock}\n"
            "📅 تاریخ: {date}"
        ),
        "status_pending": "⏳ در انتظار",
        "status_approved": "✅ تایید شده",
        "status_rejected": "❌ رد شده",
        "btn_approve": "✅ تایید",
        "btn_reject": "❌ رد",
        "order_invalid": "سفارش معتبر نیست یا پردازش شده.",
        "not_enough_points_admin": (
            "⚠️ کاربر امتیاز کافی نداره!\n"
            "امتیاز فعلی: {pts}\n"
            "نیاز: {cost}\n\n"
            "سفارش رو رد کن یا امتیاز کاربر رو شارژ کن."
        ),
        "stock_msg_new": "📦 موجودی جدید: {stock}",
        "stock_zero_warn": "⚠️ هشدار: موجودی صفر بود! لطفاً دستی شارژ کن.",
        "approved_admin_msg": (
            "✅ سفارش #{oid} تایید شد.\n"
            "💰 {cost} امتیاز از کاربر کسر شد.\n"
            "{stock_msg}"
        ),
        "approved_user_msg": (
            "✅ سفارش شما #{oid} تایید شد!\n"
            "💰 {cost} امتیاز کسر شد.\n"
            "💎 امتیاز باقیمانده: {pts}\n"
            "🎁 گیفت به زودی ارسال میشه."
        ),
        "rejected_admin_msg": "❌ سفارش #{oid} رد شد. (امتیازی کسر نشده بود)",
        "rejected_user_msg": (
            "❌ سفارش #{oid} رد شد.\n"
            "امتیازی کسر نشده بود، می‌تونی دوباره سفارش بدی 🪙"
        ),
        "users_no_more": "کاربری نیست.",
        "users_list_title": "👥 کاربران ({total}) - صفحه {page}:",
        "btn_prev": "⬅️ قبلی",
        "btn_next": "بعدی ➡️",
        "user_not_found": "کاربر پیدا نشد.",
        "user_details": (
            "👤 {name}\n"
            "🆔 {uid}\n"
            "📎 @{username}\n"
            "🪙 امتیاز: {pts}\n"
            "👥 تعداد رفرال: {refs}\n"
            "📅 عضویت: {date}"
        ),
        "transfer_prompt": (
            "💸 انتقال امتیاز\n\n"
            "فرمت پیام:\nUSER_ID AMOUNT\n\n"
            "مثال:\n123456789 50\n"
            "(برای کسر امتیاز، عدد منفی بده: 123456789 -10)\n\n"
            "برای لغو: /cancel"
        ),
        "transfer_bad_format": "فرمت اشتباهه. مثال:\n123456789 50\nبرای لغو /cancel بزن.",
        "transfer_not_found": "❌ کاربر با این آیدی پیدا نشد.",
        "transfer_zero": "❌ مقدار امتیاز نمی‌تونه صفر باشه.",
        "transfer_no_points": "❌ کاربر امتیاز کافی برای کسر ندارد.",
        "transfer_sent": "✅ {amt} امتیاز به کاربر {uid} منتقل شد.",
        "transfer_deducted": "✅ {amt} امتیاز از کاربر {uid} کسر شد.",
        "points_added_user": "🪙 {amt} امتیاز به حسابت اضافه شد!",
        "inventory_title": "📦 موجودی گیفت‌ها:\n\n{lines}\n\nافزودن: /addstock 15 10",
        "inventory_item": "{name}: {stock} عدد",
        "cmd_cancel_done": "لغو شد.",
        "addstock_usage": "مثال: /addstock 15 10",
        "bad_format": "فرمت اشتباه.",
        "gift_not_defined": "گیفت {star} تعریف نشده. گزینه‌ها: 15, 25, 50",
        "stock_added": "✅ {amount} عدد به موجودی {name} اضافه شد.\nموجودی جدید: {stock}",
        "addpoints_usage": "مثال: /addpoints 123456789 50",
        "addpoints_done": "✅ {amount} امتیاز به {uid} اضافه شد.\nامتیاز جدید: {pts}",
        "setpoints_usage": "مثال: /setpoints 123456789 100",
        "setpoints_done": "✅ امتیاز {uid} روی {amount} تنظیم شد.",
        "admin_order_notify": (
            "🔔 سفارش جدید ثبت شد!\n\n"
            "👤 {name} با این آیدی سفارش ثبت کرد:\n"
            "🆔 {uid}\n"
            "📎 یوزرنیم: @{username}\n"
            "🎁 {gift}\n"
            "💰 {cost} امتیاز\n"
            "📦 شماره سفارش: #{oid}\n\n"
            "مدیریت: /admin"
        ),
        "no_username": "ندارد",
    },
    "en": {
        "choose_lang": "Please choose your language:",
        "lang_saved": "✅ Language changed.",
        "welcome": "Hello dear, welcome to \"Winner Gift\" bot🌹",
        "join_required": "To use the bot, you must first join the following channels 👇",
        "join_btn": "📢 Join {channel}",
        "joined_btn": "✅ I joined",
        "not_joined_yet": "You haven't joined all channels yet ❌\nTry again:",
        "joined_ok": "✅ Confirmed!",
        "btn_sponsor": "Sponsorship📈",
        "btn_shop": "Gift Shop🎁",
        "btn_invite": "Invite Friends👤",
        "btn_free_gift": "Free Gift🪙",
        "btn_game_menu": "Games🎮",
        "sponsor_msg": (
            "To book sponsorship, message:\n@ItzTanilan\n\n"
            "Sponsorship benefits:\n"
            "+ Incredible engagement for the price\n"
            "+ Channel growth in minimum time"
        ),
        "shop_msg": (
            "Price of 15-star gifts ← 80 Toman🧸\n"
            "Price of 25-star gifts ← 130 Toman🌹\n"
            "Price of 50-star gifts ← 255 Toman🍾\n"
            "Price of 100-star gifts ← 510 Toman💎\n"
            "To order, message:\n@ItzTanilan"
        ),
        "invite_msg": (
            "🔗 Your personal invite link:\n{link}\n\n"
            "👥 Your referrals count: {count}\n\n"
            "Invite your friends and get rewards🎁\n"
            "💰 Get 10% commission from their game bets!"
        ),
        "gift_15_star": "15-Star Gift 🧸",
        "gift_25_star": "25-Star Gift 🌹",
        "gift_50_star": "50-Star Gift 🍾",
        "gifts_menu": (
            "User points: {pts} 🪙\n\n"
            "Free gifts list:\n"
            "15-Star Gifts ← 20 points🧸\n"
            "25-Star Gifts ← 32 points🌹\n"
            "50-Star Gifts ← 62 points🍾\n\n"
            "Choose one of the gifts 👇"
        ),
        "gift_btn": "{name} ← {cost} points",
        "not_enough_points": "Your points balance is insufficient.",
        "order_placed": (
            "Your order has been registered and will be processed after review and approval by the admin👤\n\n"
            "🆔 Order ID: #{oid}\n"
            "🎁 Gift: {gift}\n"
            "💰 Points required: {cost}\n"
            "💎 Your current points: {pts}\n\n"
            "⚠️ Points will be deducted after admin approval."
        ),
        "btn_back": "🔙 Back",
        "admin_panel": (
            "👨‍💼 Admin Panel\n\n"
            "👥 Users: {users}\n"
            "📦 Pending orders: {pending}\n\n"
            "Text commands:\n"
            "/addstock 15 10 → Add 10 gifts of 15-star\n"
            "/inventory → View inventory\n"
            "/addpoints <id> <count> → Add points\n"
            "/setpoints <id> <count> → Set points\n"
            "/backup → Download database backup\n"
            "/restore → Upload and restore database"
        ),
        "admin_pending_btn": "📋 Pending orders ({pending})",
        "admin_users_btn": "👥 Users & referrals",
        "admin_transfer_btn": "💸 Transfer points",
        "admin_inventory_btn": "📦 Gift inventory",
        "no_pending": "✅ No pending orders.",
        "pending_title": "📋 {n} pending orders:",
        "order_not_found": "Order not found.",
        "order_details": (
            "📦 Order #{oid}\n\n"
            "👤 User: {name} (@{username})\n"
            "🆔 ID: {uid}\n"
            "🎁 Gift: {gift}\n"
            "💰 Points required: {cost}\n"
            "💎 User's current points: {pts}\n"
            "📊 Status: {status}\n"
            "📦 Stock of this gift: {stock}\n"
            "📅 Date: {date}"
        ),
        "status_pending": "⏳ Pending",
        "status_approved": "✅ Approved",
        "status_rejected": "❌ Rejected",
        "btn_approve": "✅ Approve",
        "btn_reject": "❌ Reject",
        "order_invalid": "Order is invalid or already processed.",
        "not_enough_points_admin": (
            "⚠️ User doesn't have enough points!\n"
            "Current points: {pts}\n"
            "Required: {cost}\n\n"
            "Reject the order or add points to user."
        ),
        "stock_msg_new": "📦 New stock: {stock}",
        "stock_zero_warn": "⚠️ Warning: stock was zero! Please restock manually.",
        "approved_admin_msg": (
            "✅ Order #{oid} approved.\n"
            "💰 {cost} points deducted from user.\n"
            "{stock_msg}"
        ),
        "approved_user_msg": (
            "✅ Your order #{oid} has been approved!\n"
            "💰 {cost} points deducted.\n"
            "💎 Remaining points: {pts}\n"
            "🎁 Gift will be sent soon."
        ),
        "rejected_admin_msg": "❌ Order #{oid} rejected. (No points were deducted)",
        "rejected_user_msg": (
            "❌ Your order #{oid} was rejected.\n"
            "No points were deducted, you can order again 🪙"
        ),
        "users_no_more": "No users.",
        "users_list_title": "👥 Users ({total}) - Page {page}:",
        "btn_prev": "⬅️ Prev",
        "btn_next": "Next ➡️",
        "user_not_found": "User not found.",
        "user_details": (
            "👤 {name}\n"
            "🆔 {uid}\n"
            "📎 @{username}\n"
            "🪙 Points: {pts}\n"
            "👥 Referrals: {refs}\n"
            "📅 Joined: {date}"
        ),
        "transfer_prompt": (
            "💸 Transfer points\n\n"
            "Message format:\nUSER_ID AMOUNT\n\n"
            "Example:\n123456789 50\n"
            "(For deducting points, use negative number: 123456789 -10)\n\n"
            "To cancel: /cancel"
        ),
        "transfer_bad_format": "Invalid format. Example:\n123456789 50\nTo cancel: /cancel",
        "transfer_not_found": "❌ User with this ID not found.",
        "transfer_zero": "❌ Points amount cannot be zero.",
        "transfer_no_points": "❌ User doesn't have enough points to deduct.",
        "transfer_sent": "✅ {amt} points transferred to user {uid}.",
        "transfer_deducted": "✅ {amt} points deducted from user {uid}.",
        "points_added_user": "🪙 {amt} points added to your account!",
        "inventory_title": "📦 Gift inventory:\n\n{lines}\n\nRestock: /addstock 15 10",
        "inventory_item": "{name}: {stock} pcs",
        "cmd_cancel_done": "Cancelled.",
        "addstock_usage": "Example: /addstock 15 10",
        "bad_format": "Invalid format.",
        "gift_not_defined": "Gift {star} not defined. Options: 15, 25, 50",
        "stock_added": "✅ {amount} pcs added to {name}.\nNew stock: {stock}",
        "addpoints_usage": "Example: /addpoints 123456789 50",
        "addpoints_done": "✅ {amount} points added to {uid}.\nNew points: {pts}",
        "setpoints_usage": "Example: /setpoints 123456789 100",
        "setpoints_done": "✅ Points of {uid} set to {amount}.",
        "admin_order_notify": (
            "🔔 New order registered!\n\n"
            "👤 {name} registered an order with ID:\n"
            "🆔 {uid}\n"
            "📎 Username: @{username}\n"
            "🎁 {gift}\n"
            "💰 {cost} points\n"
            "📦 Order ID: #{oid}\n\n"
            "Manage: /admin"
        ),
        "no_username": "none",
    },
    "ru": {
        "choose_lang": "Пожалуйста, выберите язык:",
        "lang_saved": "✅ Язык изменен.",
        "welcome": "Здравствуйте, добро пожаловать в бот \"Winner Gift\"🌹",
        "join_required": "Чтобы использовать бота, сначала подпишитесь на следующие каналы 👇",
        "join_btn": "📢 Подписаться на {channel}",
        "joined_btn": "✅ Я подписался",
        "not_joined_yet": "Вы еще не подписались на все каналы ❌\nПопробуйте снова:",
        "joined_ok": "✅ Подтверждено!",
        "btn_sponsor": "Спонсорство📈",
        "btn_shop": "Магазин подарков🎁",
        "btn_invite": "Пригласить друзей👤",
        "btn_free_gift": "Бесплатный подарок🪙",
        "btn_game_menu": "Игры🎮",
        "sponsor_msg": (
            "Для бронирования спонсорства напишите:\n@ItzTanilan\n\n"
            "Преимущества спонсорства:\n"
            "+ Невероятная привлекательность за свою цену\n"
            "+ Рост канала в кратчайшие сроки"
        ),
        "shop_msg": (
            "Цена подарков на 15 звезд ← 80 томан🧸\n"
            "Цена подарков на 25 звезд ← 130 томан🌹\n"
            "Цена подарков на 50 звезд ← 255 томан🍾\n"
            "Цена подарков на 100 звезд ← 510 томан💎\n"
            "Для заказа напишите:\n@ItzTanilan"
        ),
        "invite_msg": (
            "🔗 Ваша персональная ссылка для приглашения:\n{link}\n\n"
            "👥 Количество ваших рефералов: {count}\n\n"
            "Приглашайте друзей и получайте награды🎁\n"
            "💰 Получайте 10% комиссии с их игровых ставок!"
        ),
        "gift_15_star": "Подарок на 15 звезд 🧸",
        "gift_25_star": "Подарок на 25 звезд 🌹",
        "gift_50_star": "Подарок на 50 звезд 🍾",
        "gifts_menu": (
            "Баллы пользователя: {pts} 🪙\n\n"
            "Список бесплатных подарков:\n"
            "Подарки на 15 звезд ← 20 баллов🧸\n"
            "Подарки на 25 звезд ← 32 балла🌹\n"
            "Подарки на 50 звезд ← 62 балла🍾\n\n"
            "Выберите один из подарков 👇"
        ),
        "gift_btn": "{name} ← {cost} баллов",
        "not_enough_points": "У вас недостаточно баллов.",
        "order_placed": (
            "Ваш заказ зарегистрирован и будет выполнен после проверки и одобрения администратором👤\n\n"
            "🆔 Номер заказа: #{oid}\n"
            "🎁 Подарок: {gift}\n"
            "💰 Требуется баллов: {cost}\n"
            "💎 Ваши текущие баллы: {pts}\n\n"
            "⚠️ Баллы будут списаны после одобрения администратором."
        ),
        "btn_back": "🔙 Назад",
        "admin_panel": (
            "👨‍💼 Панель администратора\n\n"
            "👥 Пользователи: {users}\n"
            "📦 Ожидающие заказы: {pending}\n\n"
            "Текстовые команды:\n"
            "/addstock 15 10 → Добавить 10 подарков на 15 звезд\n"
            "/inventory → Просмотр наличия\n"
            "/addpoints <id> <count> → Добавить баллы\n"
            "/setpoints <id> <count> → Установить баллы\n"
            "/backup → Скачать бэкап базы\n"
            "/restore → Загрузить и восстановить базу"
        ),
        "admin_pending_btn": "📋 Ожидающие заказы ({pending})",
        "admin_users_btn": "👥 Пользователи и рефералы",
        "admin_transfer_btn": "💸 Перевести баллы",
        "admin_inventory_btn": "📦 Наличие подарков",
        "no_pending": "✅ Нет ожидающих заказов.",
        "pending_title": "📋 {n} ожидающих заказов:",
        "order_not_found": "Заказ не найден.",
        "order_details": (
            "📦 Заказ #{oid}\n\n"
            "👤 Пользователь: {name} (@{username})\n"
            "🆔 ID: {uid}\n"
            "🎁 Подарок: {gift}\n"
            "💰 Требуется баллов: {cost}\n"
            "💎 Текущие баллы пользователя: {pts}\n"
            "📊 Статус: {status}\n"
            "📦 Наличие этого подарка: {stock}\n"
            "📅 Дата: {date}"
        ),
        "status_pending": "⏳ В ожидании",
        "status_approved": "✅ Одобрено",
        "status_rejected": "❌ Отклонено",
        "btn_approve": "✅ Одобрить",
        "btn_reject": "❌ Отклонить",
        "order_invalid": "Заказ недействителен или уже обработан.",
        "not_enough_points_admin": (
            "⚠️ У пользователя недостаточно баллов!\n"
            "Текущие баллы: {pts}\n"
            "Требуется: {cost}\n\n"
            "Отклоните заказ или пополните баллы."
        ),
        "stock_msg_new": "📦 Новое наличие: {stock}",
        "stock_zero_warn": "⚠️ Внимание: наличие было равно нулю! Пополните вручную.",
        "approved_admin_msg": (
            "✅ Заказ #{oid} одобрен.\n"
            "💰 {cost} баллов списано у пользователя.\n"
            "{stock_msg}"
        ),
        "approved_user_msg": (
            "✅ Ваш заказ #{oid} одобрен!\n"
            "💰 Списано {cost} баллов.\n"
            "💎 Осталось баллов: {pts}\n"
            "🎁 Подарок скоро будет отправлен."
        ),
        "rejected_admin_msg": "❌ Заказ #{oid} отклонен. (Баллы не списывались)",
        "rejected_user_msg": (
            "❌ Ваш заказ #{oid} отклонен.\n"
            "Баллы не списывались, вы можете заказать снова 🪙"
        ),
        "users_no_more": "Нет пользователей.",
        "users_list_title": "👥 Пользователи ({total}) - Страница {page}:",
        "btn_prev": "⬅️ Назад",
        "btn_next": "Далее ➡️",
        "user_not_found": "Пользователь не найден.",
        "user_details": (
            "👤 {name}\n"
            "🆔 {uid}\n"
            "📎 @{username}\n"
            "🪙 Баллы: {pts}\n"
            "👥 Рефералы: {refs}\n"
            "📅 Регистрация: {date}"
        ),
        "transfer_prompt": (
            "💸 Перевод баллов\n\n"
            "Формат сообщения:\nUSER_ID AMOUNT\n\n"
            "Пример:\n123456789 50\n"
            "(Для списания баллов укажите отрицательное число: 123456789 -10)\n\n"
            "Для отмены: /cancel"
        ),
        "transfer_bad_format": "Неверный формат. Пример:\n123456789 50\nДля отмены: /cancel",
        "transfer_not_found": "❌ Пользователь с таким ID не найден.",
        "transfer_zero": "❌ Количество баллов не может быть нулем.",
        "transfer_no_points": "❌ У пользователя недостаточно баллов для списания.",
        "transfer_sent": "✅ {amt} баллов переведено пользователю {uid}.",
        "transfer_deducted": "✅ {amt} баллов списано у пользователя {uid}.",
        "points_added_user": "🪙 {amt} баллов добавлено на ваш счет!",
        "inventory_title": "📦 Наличие подарков:\n\n{lines}\n\nПополнить: /addstock 15 10",
        "inventory_item": "{name}: {stock} шт.",
        "cmd_cancel_done": "Отменено.",
        "addstock_usage": "Пример: /addstock 15 10",
        "bad_format": "Неверный формат.",
        "gift_not_defined": "Подарок {star} не определен. Варианты: 15, 25, 50",
        "stock_added": "✅ Добавлено {amount} шт. к {name}.\nНовое наличие: {stock}",
        "addpoints_usage": "Пример: /addpoints 123456789 50",
        "addpoints_done": "✅ {amount} баллов добавлено пользователю {uid}.\nНовые баллы: {pts}",
        "setpoints_usage": "Пример: /setpoints 123456789 100",
        "setpoints_done": "✅ Баллы пользователя {uid} установлены на {amount}.",
        "admin_order_notify": (
            "🔔 Зарегистрирован новый заказ!\n\n"
            "👤 {name} оформил заказ с ID:\n"
            "🆔 {uid}\n"
            "📎 Юзернейм: @{username}\n"
            "🎁 {gift}\n"
            "💰 {cost} баллов\n"
            "📦 Номер заказа: #{oid}\n\n"
            "Управление: /admin"
        ),
        "no_username": "нет",
    },
}


def t(lang, key, **kwargs):
    data = T.get(lang, T["fa"])
    text = data.get(key, T["fa"].get(key, key))
    return text.format(**kwargs) if kwargs else text


# ========== GAME TRANSLATIONS ==========
GAME_T = {
    "fa": {
        "welcome": "سلام! به بخش بازی‌ها خوش آمدید.",
        "profile": "👤 پروفایل\n\n🆔 آیدی: {uid}\n💰 موجودی: {balance} ⭐️\n🌐 زبان: فارسی",
        "charge": "💳 شارژ موجودی",
        "charge_desc": "شارژ موجودی بازی با Telegram Stars",
        "enter_topup_amount": "💳 شارژ موجودی\n\nلطفاً تعداد استارز مورد نظر را به صورت عدد وارد کنید (مثلاً 75):\n\nحداقل ۱ و حداکثر ۱۰۰۰۰ استارز",
        "invalid_topup": "❌ ورودی نامعتبر. لطفاً یک عدد صحیح بین ۱ تا ۱۰۰۰۰ وارد کنید.",
        "games": "🎮 بازی‌ها\n\nیک بازی انتخاب کنید:",
        "withdraw": "💸 برداشت\n\nبرداشت فقط زمانی مجاز است که موجودی شما حداقل ۵۰ استارز باشد.\n۱۰٪ مالیات کسر می‌شود.\n\nموجودی فعلی: {balance} ⭐️",
        "withdraw_ok": "✅ درخواست برداشت ثبت شد.\nمبلغ ناخالص: {gross} ⭐️\nمالیات (۱۰٪): {tax} ⭐️\nمبلغ خالص: {net} ⭐️\n\nپس از تایید ادمین، مبلغ به شما پرداخت می‌شود.",
        "withdraw_low": "❌ موجودی شما کمتر از ۵۰ استارز است. امکان برداشت وجود ندارد.",
        "football": "⚽ فوتبال\n\nپیش‌بینی کنید: توپ بیرونه یا گل؟ (ضریب ۱.۶)",
        "basketball": "🏀 بسکتبال\n\nپیش‌بینی کنید: توپ بیرونه یا گل؟ (ضریب ۱.۶)",
        "dice": "🎲 تاس\n\nنوع پیش‌بینی را انتخاب کنید:",
        "out": "بیرون",
        "goal": "گل",
        "exact": "عدد دقیق (ضریب ۴)",
        "odd_even": "فرد یا زوج (ضریب ۱.۶)",
        "choose_amount": "مبلغ شرط را وارد کنید (عدد):",
        "choose_num": "عدد دقیق را انتخاب کنید (۱ تا ۶):",
        "choose_oe": "فرد یا زوج؟",
        "odd": "فرد",
        "even": "زوج",
        "not_enough": "❌ موجودی کافی نیست.",
        "invalid": "❌ ورودی نامعتبر.",
        "pay_success": "✅ پرداخت موفق! {amount} استارز به موجودی شما اضافه شد.",
        "back": "⬅️ بازگشت",
        "btn_repeat": "🔁 دوباره",
        "no_last_bet": "❌ شرط قبلی برای تکرار پیدا نشد.",
        "btn_profile": "👤 پروفایل",
        "btn_games": "🎮 بازی‌ها",
        "btn_charge": "💳 شارژ موجودی",
        "btn_withdraw": "💸 برداشت",
        "btn_lang": "🌐 زبان",
        "btn_football": "⚽ فوتبال",
        "btn_basketball": "🏀 بسکتبال",
        "btn_dice": "🎲 تاس",
        "lang_choose": "زبان را انتخاب کنید:",
        "win_msg": "⬆️ برد +{profit} ⭐️\n\nانتخاب شده : {choice}\nشرط: {bet} ⭐️\nموجودی: {balance} ⭐️",
        "lose_msg": "💀 می‌تونست +{potential} باشه ⭐️\n\nانتخاب شده:  {choice}\nشرط: {bet} ⭐️\nموجودی: {balance} ⭐️",
        "res_goal": "گل",
        "res_out": "بیرون",
        "res_odd": "فرد",
        "res_even": "زوج",
        "res_num": "{n}",
        "withdraw_paid_user": "✅ درخواست برداشت شما پرداخت شد.\nمبلغ خالص: {net} ⭐️",
        "withdraw_rejected_user": "❌ درخواست برداشت شما رد شد.\n{gross} ⭐️ به موجودی‌تون برگشت.",
        "withdraw_admin_paid": "\n\n✅ توسط ادمین پرداخت شد.",
        "withdraw_admin_rejected": "\n\n❌ توسط ادمین رد شد و موجودی برگشت.",
        "withdraw_already": "⚠️ این درخواست قبلاً پردازش شده.",
        "admin_only": "⛔ فقط ادمین",
        "give_usage": "مثال: /give 100 یا /give <user_id> 100",
        "give_done": "✅ {amount} ⭐️ اضافه شد.\n💰 موجودی جدید: {balance} ⭐️",
        "access_denied": "⛔ دسترسی ندارید.",
        "bad_number": "عدد درست بده، مثلا: /give 100",
        "commission_received": "🎁 شما ۱۵٪ کمیسیون از هزینه بازی زیرمجموعه‌تان دریافت کردید: +{amount} ⭐️",
    },
    "en": {
        "welcome": "Hello! Welcome to the games section.",
        "profile": "👤 Profile\n\n🆔 ID: {uid}\n💰 Balance: {balance} ⭐️\n🌐 Language: English",
        "charge": "💳 Top up balance",
        "charge_desc": "Top up game balance with Telegram Stars",
        "enter_topup_amount": "💳 Top up balance\n\nPlease enter the number of Stars you want to buy (e.g. 75):\n\nMin 1, Max 10000 Stars",
        "invalid_topup": "❌ Invalid input. Please enter an integer between 1 and 10000.",
        "games": "🎮 Games\n\nChoose a game:",
        "withdraw": "💸 Withdraw\n\nWithdrawal allowed only if balance ≥ 50 Stars.\n10% tax applies.\n\nCurrent balance: {balance} ⭐️",
        "withdraw_ok": "✅ Withdrawal requested.\nGross: {gross} ⭐️\nTax (10%): {tax} ⭐️\nNet: {net} ⭐️\n\nYou will be paid after admin approval.",
        "withdraw_low": "❌ Balance below 50 Stars. Withdrawal not allowed.",
        "football": "⚽ Football\n\nPredict: Out or Goal? (1.6x)",
        "basketball": "🏀 Basketball\n\nPredict: Out or Goal? (1.6x)",
        "dice": "🎲 Dice\n\nChoose prediction type:",
        "out": "Out",
        "goal": "Goal",
        "exact": "Exact number (4x)",
        "odd_even": "Odd/Even (1.6x)",
        "choose_amount": "Enter bet amount (number):",
        "choose_num": "Choose exact number (1-6):",
        "choose_oe": "Odd or Even?",
        "odd": "Odd",
        "even": "Even",
        "not_enough": "❌ Not enough balance.",
        "invalid": "❌ Invalid input.",
        "pay_success": "✅ Payment successful! {amount} Stars added.",
        "back": "⬅️ Back",
        "btn_repeat": "🔁 Play again",
        "no_last_bet": "❌ No previous bet found to repeat.",
        "btn_profile": "👤 Profile",
        "btn_games": "🎮 Games",
        "btn_charge": "💳 Top up",
        "btn_withdraw": "💸 Withdraw",
        "btn_lang": "🌐 Language",
        "btn_football": "⚽ Football",
        "btn_basketball": "🏀 Basketball",
        "btn_dice": "🎲 Dice",
        "lang_choose": "Choose language:",
        "win_msg": "⬆️ Win +{profit} ⭐️\n\nSelected : {choice}\nBet: {bet} ⭐️\nBalance: {balance} ⭐️",
        "lose_msg": "💀 Could've been +{potential} ⭐️\n\nSelected:  {choice}\nBet: {bet} ⭐️\nBalance: {balance} ⭐️",
        "res_goal": "Goal",
        "res_out": "Out",
        "res_odd": "Odd",
        "res_even": "Even",
        "res_num": "{n}",
        "withdraw_paid_user": "✅ Your withdrawal has been paid.\nNet amount: {net} ⭐️",
        "withdraw_rejected_user": "❌ Your withdrawal was rejected.\n{gross} ⭐️ returned to your balance.",
        "withdraw_admin_paid": "\n\n✅ Paid by admin.",
        "withdraw_admin_rejected": "\n\n❌ Rejected by admin and refunded.",
        "withdraw_already": "⚠️ This request has already been processed.",
        "admin_only": "⛔ Admin only",
        "give_usage": "Example: /give 100 or /give <user_id> 100",
        "give_done": "✅ {amount} ⭐️ added.\n💰 New balance: {balance} ⭐️",
        "access_denied": "⛔ Access denied.",
        "bad_number": "Give a valid number, e.g. /give 100",
        "commission_received": "🎁 You received 15% commission from your referral's game cost: +{amount} ⭐️",
    },
    "ru": {
        "welcome": "Здравствуйте! Добро пожаловать в раздел игр.",
        "profile": "👤 Профиль\n\n🆔 ID: {uid}\n💰 Баланс: {balance} ⭐️\n🌐 Язык: Русский",
        "charge": "💳 Пополнить баланс",
        "charge_desc": "Пополнение игрового баланса через Telegram Stars",
        "enter_topup_amount": "💳 Пополнить баланс\n\nВведите желаемое количество Stars (например, 75):\n\nМин 1, Макс 10000 Stars",
        "invalid_topup": "❌ Неверный ввод. Введите целое число от 1 до 10000.",
        "games": "🎮 Игры\n\nВыберите игру:",
        "withdraw": "💸 Вывод\n\nВывод возможен только при балансе ≥ 50 Stars.\nНалог 10%.\n\nТекущий баланс: {balance} ⭐️",
        "withdraw_ok": "✅ Заявка на вывод.\nБрутто: {gross} ⭐️\nНалог (10%): {tax} ⭐️\nНетто: {net} ⭐️\n\nОплата после подтверждения админом.",
        "withdraw_low": "❌ Баланс меньше 50 Stars. Вывод невозможен.",
        "football": "⚽ Футбол\n\nПрогноз: Вне или Гол? (1.6x)",
        "basketball": "🏀 Баскетбол\n\nПрогноз: Вне или Гол? (1.6x)",
        "dice": "🎲 Кости\n\nВыберите тип прогноза:",
        "out": "Вне",
        "goal": "Гол",
        "exact": "Точное число (4x)",
        "odd_even": "Чет/Нечет (1.6x)",
        "choose_amount": "Введите сумму ставки (число):",
        "choose_num": "Выберите точное число (1-6):",
        "choose_oe": "Чет или Нечет?",
        "odd": "Нечет",
        "even": "Чет",
        "not_enough": "❌ Недостаточно средств.",
        "invalid": "❌ Неверный ввод.",
        "pay_success": "✅ Оплата успешна! {amount} Stars добавлено.",
        "back": "⬅️ Назад",
        "btn_repeat": "🔁 Ещё раз",
        "no_last_bet": "❌ Предыдущая ставка не найдена.",
        "btn_profile": "👤 Профиль",
        "btn_games": "🎮 Игры",
        "btn_charge": "💳 Пополнить",
        "btn_withdraw": "💸 Вывод",
        "btn_lang": "🌐 Язык",
        "btn_football": "⚽ Футбол",
        "btn_basketball": "🏀 Баскетбол",
        "btn_dice": "🎲 Кости",
        "lang_choose": "Выберите язык:",
        "win_msg": "⬆️ Выигрыш +{profit} ⭐️\n\nВыбрано : {choice}\nСтавка: {bet} ⭐️\nБаланс: {balance} ⭐️",
        "lose_msg": "💀 Могло быть +{potential} ⭐️\n\nВыбрано:  {choice}\nСтавка: {bet} ⭐️\nБаланс: {balance} ⭐️",
        "res_goal": "Гол",
        "res_out": "Вне",
        "res_odd": "Нечет",
        "res_even": "Чет",
        "res_num": "{n}",
        "withdraw_paid_user": "✅ Ваш вывод оплачен.\nЧистая сумма: {net} ⭐️",
        "withdraw_rejected_user": "❌ Ваш вывод отклонен.\n{gross} ⭐️ возвращено на баланс.",
        "withdraw_admin_paid": "\n\n✅ Оплачено администратором.",
        "withdraw_admin_rejected": "\n\n❌ Отклонено администратором и возвращено.",
        "withdraw_already": "⚠️ Эта заявка уже обработана.",
        "admin_only": "⛔ Только админ",
        "give_usage": "Пример: /give 100 или /give <user_id> 100",
        "give_done": "✅ {amount} ⭐️ добавлено.\n💰 Новый баланс: {balance} ⭐️",
        "access_denied": "⛔ Доступ запрещен.",
        "bad_number": "Введите корректное число, например: /give 100",
        "commission_received": "🎁 Вы получили 15% комиссии от расходов реферала на игру: +{amount} ⭐️",
    },
}


def gt(lang, key, **kwargs):
    data = GAME_T.get(lang, GAME_T["fa"])
    text = data.get(key, GAME_T["fa"].get(key, key))
    return text.format(**kwargs) if kwargs else text

# ========== DB BACKUP TRANSLATIONS ==========
DB_T = {
    "fa": {
        "admin_db_btn": "🗄 دیتابیس و بکاپ",
        "db_menu_text": "🗄 مدیریت دیتابیس\n\n📁 مسیر: {path}\n📦 حجم: {size} KB\n\n⚠️ قبل از خاموش کردن یا ری‌دپلوی سرور حتماً «دانلود دیتابیس» رو بزن تا امتیازها، استارزها، سفارش‌ها و کاربران از دست نرن.\n\nبرای برگرداندن بکاپ، «آپلود دیتابیس» رو بزن و فایل .db رو بفرست.",
        "db_download_btn": "📥 دانلود دیتابیس",
        "db_upload_btn": "📤 آپلود دیتابیس",
        "db_caption": "🗄 بکاپ کامل دیتابیس (امتیازها، استارزها، سفارش‌ها، کاربران)",
        "db_upload_prompt": "📤 فایل دیتابیس (.db) رو همین‌جا بفرست.\n⚠️ دیتابیس فعلی قبل از جایگزینی به صورت خودکار ذخیره می‌شه.\n\nبرای لغو /cancel بزن.",
        "db_upload_invalid": "❌ فایل باید پسوند .db داشته باشه و دیتابیس معتبر باشه.",
        "db_upload_success": "✅ دیتابیس با موفقیت جایگزین شد.\n📁 {path}",
        "db_error": "❌ خطا: {err}",
        "db_auto_caption": "🗄 بکاپ خودکار قبل از خاموش شدن سرور",
    },
    "en": {
        "admin_db_btn": "🗄 Database & Backup",
        "db_menu_text": "🗄 Database management\n\n📁 Path: {path}\n📦 Size: {size} KB\n\n⚠️ Before shutting down or redeploying the server, tap «Download database» to save points, Stars, orders and users.\n\nTo restore a backup, tap «Upload database» and send the .db file.",
        "db_download_btn": "📥 Download database",
        "db_upload_btn": "📤 Upload database",
        "db_caption": "🗄 Full database backup (points, Stars, orders, users)",
        "db_upload_prompt": "📤 Send the database (.db) file here.\n⚠️ Current database will be saved automatically before replacement.\n\nTo cancel: /cancel",
        "db_upload_invalid": "❌ File must be a valid .db database.",
        "db_upload_success": "✅ Database replaced successfully.\n📁 {path}",
        "db_error": "❌ Error: {err}",
        "db_auto_caption": "🗄 Auto backup before server shutdown",
    },
    "ru": {
        "admin_db_btn": "🗄 База данных и бэкап",
        "db_menu_text": "🗄 Управление базой данных\n\n📁 Путь: {path}\n📦 Размер: {size} KB\n\n⚠️ Перед выключением или редеплоем сервера нажмите «Скачать базу», чтобы сохранить баллы, Stars, заказы и пользователей.\n\nДля восстановления нажмите «Загрузить базу» и отправьте .db файл.",
        "db_download_btn": "📥 Скачать базу",
        "db_upload_btn": "📤 Загрузить базу",
        "db_caption": "🗄 Полный бэкап базы (баллы, Stars, заказы, пользователи)",
        "db_upload_prompt": "📤 Отправьте сюда файл базы (.db).\n⚠️ Текущая база будет сохранена автоматически перед заменой.\n\nДля отмены: /cancel",
        "db_upload_invalid": "❌ Файл должен быть корректной базой .db.",
        "db_upload_success": "✅ База данных успешно заменена.\n📁 {path}",
        "db_error": "❌ Ошибка: {err}",
        "db_auto_caption": "🗄 Автобэкап перед выключением сервера",
    },
}


def dt(lang, key, **kwargs):
    data = DB_T.get(lang, DB_T["fa"])
    text = data.get(key, DB_T["fa"].get(key, key))
    return text.format(**kwargs) if kwargs else text


# ========== DB ==========
@contextmanager
def db():
    conn = sqlite3.connect(DB_PATH, timeout=30)
    conn.row_factory = sqlite3.Row
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_db():
    d = os.path.dirname(os.path.abspath(DB_PATH))
    if d:
        os.makedirs(d, exist_ok=True)
    with db() as conn:
        conn.execute("""CREATE TABLE IF NOT EXISTS users (
            user_id INTEGER PRIMARY KEY,
            username TEXT,
            first_name TEXT,
            points INTEGER DEFAULT 0,
            referred_by INTEGER,
            joined_at TEXT,
            lang TEXT,
            balance REAL DEFAULT 0,
            pending_bet TEXT,
            win_streak INTEGER DEFAULT 0,
            force_lose INTEGER DEFAULT 0,
            last_bet TEXT
        )""")
        conn.execute("""CREATE TABLE IF NOT EXISTS orders (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER,
            gift_type TEXT,
            points_cost INTEGER,
            status TEXT DEFAULT 'pending',
            created_at TEXT,
            reviewed_at TEXT
        )""")
        conn.execute("""CREATE TABLE IF NOT EXISTS inventory (
            gift_type TEXT PRIMARY KEY,
            stock INTEGER DEFAULT 0
        )""")

        conn.execute("""CREATE TABLE IF NOT EXISTS wallet_ledger (
            id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER NOT NULL,
            kind TEXT NOT NULL, amount REAL NOT NULL, note TEXT, created_at TEXT NOT NULL)""")
        conn.execute("""CREATE TABLE IF NOT EXISTS referral_commissions (
            bet_id TEXT PRIMARY KEY, referrer_id INTEGER NOT NULL, player_id INTEGER NOT NULL,
            bet_amount REAL NOT NULL, commission REAL NOT NULL, created_at TEXT NOT NULL)""")
        conn.execute("""CREATE TABLE IF NOT EXISTS case_opens (
            id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER NOT NULL,
            case_name TEXT NOT NULL, cost REAL NOT NULL, reward REAL NOT NULL,
            reward_label TEXT NOT NULL, created_at TEXT NOT NULL)""")
        conn.execute("""CREATE TABLE IF NOT EXISTS daily_claims (
            user_id INTEGER PRIMARY KEY, claim_date TEXT NOT NULL)""")
        conn.execute("""CREATE TABLE IF NOT EXISTS user_stats (
            user_id INTEGER PRIMARY KEY, deposits REAL DEFAULT 0, withdrawals REAL DEFAULT 0,
            wagered REAL DEFAULT 0, spent REAL DEFAULT 0, updated_at TEXT)""")
        conn.execute("""CREATE TABLE IF NOT EXISTS withdrawals (
            wid TEXT PRIMARY KEY,
            user_id INTEGER,
            username TEXT,
            gross REAL,
            tax REAL,
            net REAL,
            status TEXT DEFAULT 'pending',
            created_at TEXT
        )""")
        for col_sql in (
            "ALTER TABLE users ADD COLUMN lang TEXT",
            "ALTER TABLE users ADD COLUMN balance REAL DEFAULT 0",
            "ALTER TABLE users ADD COLUMN pending_bet TEXT",
            "ALTER TABLE users ADD COLUMN win_streak INTEGER DEFAULT 0",
            "ALTER TABLE users ADD COLUMN force_lose INTEGER DEFAULT 0",
            "ALTER TABLE users ADD COLUMN last_bet TEXT",
        ):
            try:
                conn.execute(col_sql)
            except sqlite3.OperationalError:
                pass
        conn.commit()


def get_user(uid):
    with db() as conn:
        return conn.execute("SELECT * FROM users WHERE user_id=?", (uid,)).fetchone()


def get_lang(uid):
    u = get_user(uid)
    return (u["lang"] if u and u["lang"] else "fa")


def add_user(uid, username, first_name, referred_by=None):
    with db() as conn:
        existing = conn.execute("SELECT 1 FROM users WHERE user_id=?", (uid,)).fetchone()
        if existing:
            conn.execute("UPDATE users SET username=?, first_name=? WHERE user_id=?",
                         (username, first_name, uid))
        else:
            conn.execute(
                "INSERT INTO users (user_id, username, first_name, referred_by, joined_at) VALUES (?,?,?,?,?)",
                (uid, username, first_name, referred_by, datetime.now().isoformat())
            )
            if referred_by and referred_by != uid:
                conn.execute("UPDATE users SET points=points+1 WHERE user_id=?", (referred_by,))
        conn.commit()


def set_lang(uid, lang):
    with db() as conn:
        conn.execute("UPDATE users SET lang=? WHERE user_id=?", (lang, uid))
        conn.commit()


def add_points(uid, amount):
    with db() as conn:
        conn.execute("UPDATE users SET points = points + ? WHERE user_id=?", (amount, uid))
        conn.commit()


def get_points(uid):
    with db() as conn:
        row = conn.execute("SELECT points FROM users WHERE user_id=?", (uid,)).fetchone()
        return row["points"] if row else 0


def get_ref_count(uid):
    with db() as conn:
        row = conn.execute("SELECT COUNT(*) as c FROM users WHERE referred_by=?", (uid,)).fetchone()
        return row["c"] if row else 0


def get_referrals(uid):
    with db() as conn:
        return conn.execute(
            "SELECT * FROM users WHERE referred_by=? ORDER BY joined_at DESC",
            (uid,)
        ).fetchall()


def create_order(uid, gift_type, cost):
    with db() as conn:
        cur = conn.execute(
            "INSERT INTO orders (user_id, gift_type, points_cost, status, created_at) VALUES (?,?,?,?,?)",
            (uid, gift_type, cost, "pending", datetime.now().isoformat())
        )
        conn.commit()
        return cur.lastrowid


def get_order(oid):
    with db() as conn:
        return conn.execute("SELECT * FROM orders WHERE id=?", (oid,)).fetchone()


def update_order(oid, status):
    with db() as conn:
        conn.execute("UPDATE orders SET status=?, reviewed_at=? WHERE id=?",
                     (status, datetime.now().isoformat(), oid))
        conn.commit()


def get_pending_orders():
    with db() as conn:
        return conn.execute("SELECT * FROM orders WHERE status='pending' ORDER BY id ASC").fetchall()


def get_all_users():
    with db() as conn:
        return conn.execute("SELECT * FROM users ORDER BY joined_at DESC").fetchall()


def get_stock(gift_type):
    with db() as conn:
        row = conn.execute("SELECT stock FROM inventory WHERE gift_type=?", (gift_type,)).fetchone()
        return row["stock"] if row else 0


def add_stock(gift_type, amount):
    with db() as conn:
        existing = conn.execute("SELECT 1 FROM inventory WHERE gift_type=?", (gift_type,)).fetchone()
        if existing:
            conn.execute("UPDATE inventory SET stock = stock + ? WHERE gift_type=?", (amount, gift_type))
        else:
            conn.execute("INSERT INTO inventory (gift_type, stock) VALUES (?,?)", (gift_type, amount))
        conn.commit()


def deduct_stock(gift_type):
    with db() as conn:
        conn.execute("UPDATE inventory SET stock = MAX(0, stock - 1) WHERE gift_type=?", (gift_type,))
        conn.commit()


def get_game_user(uid):
    u = get_user(uid)
    if not u:
        add_user(uid, None, None)
        u = get_user(uid)
    d = dict(u)
    d["balance"] = float(d.get("balance") or 0.0)
    d["pending_bet"] = d.get("pending_bet")
    d["win_streak"] = int(d.get("win_streak") or 0)
    d["force_lose"] = bool(d.get("force_lose"))
    lb = d.get("last_bet")
    try:
        d["last_bet"] = json.loads(lb) if lb else None
    except Exception:
        d["last_bet"] = None
    if not d.get("lang"):
        d["lang"] = "fa"
    return d


def save_game_user(uid, user):
    with db() as conn:
        conn.execute(
            "UPDATE users SET balance=?, pending_bet=?, win_streak=?, force_lose=?, last_bet=?, lang=? WHERE user_id=?",
            (
                round(float(user.get("balance", 0.0)), 2),
                user.get("pending_bet"),
                int(user.get("win_streak", 0) or 0),
                1 if user.get("force_lose") else 0,
                json.dumps(user.get("last_bet"), ensure_ascii=False) if user.get("last_bet") else None,
                user.get("lang", "fa"),
                uid,
            ),
        )
        conn.commit()


def add_withdrawal(uid, username, gross, tax, net):
    wid = f"{uid}_{int(time.time())}"
    with db() as conn:
        conn.execute(
            "INSERT INTO withdrawals (wid, user_id, username, gross, tax, net, status, created_at) VALUES (?,?,?,?,?,?,?,?)",
            (wid, uid, username or "", gross, tax, net, "pending", datetime.now().isoformat()),
        )
        conn.commit()
    return wid


def get_withdrawal(wid):
    with db() as conn:
        return conn.execute("SELECT * FROM withdrawals WHERE wid=?", (wid,)).fetchone()


def set_withdrawal_status(wid, status):
    with db() as conn:
        conn.execute("UPDATE withdrawals SET status=? WHERE wid=?", (status, wid))
        conn.commit()


# ========== HELPERS ==========
def lang_keyboard():
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("فارسی 🇮🇷", callback_data="lang_fa"),
         InlineKeyboardButton("English 🇬🇧", callback_data="lang_en")],
        [InlineKeyboardButton("Русский 🇷🇺", callback_data="lang_ru")],
    ])


async def check_membership(bot, uid):
    not_joined = []
    for channel, link in CHANNELS:
        try:
            m = await bot.get_chat_member(channel, uid)
            if m.status in ("left", "kicked"):
                not_joined.append((channel, link))
        except TelegramError as e:
            logger.error(f"⚠️ چک عضویت {channel} شکست خورد: {e}")
            not_joined.append((channel, link))
    return not_joined


def join_keyboard(not_joined, lang):
    buttons = [[InlineKeyboardButton(
        t(lang, "join_btn", channel=ch.lstrip("@")), url=link
    )] for ch, link in not_joined]
    buttons.append([InlineKeyboardButton(t(lang, "joined_btn"), callback_data="check_join")])
    return InlineKeyboardMarkup(buttons)


def main_kb(lang):
    kb = [
        [KeyboardButton(t(lang, "btn_sponsor")), KeyboardButton(t(lang, "btn_shop"))],
        [KeyboardButton(t(lang, "btn_invite")), KeyboardButton(t(lang, "btn_free_gift"))],
        [KeyboardButton(t(lang, "btn_game_menu"))],
    ]
    return ReplyKeyboardMarkup(kb, resize_keyboard=True)


def build_gifts_keyboard(lang):
    btns = []
    for key, info in GIFTS.items():
        gift_name = t(lang, f"gift_{key}")
        btns.append([InlineKeyboardButton(
            t(lang, "gift_btn", name=gift_name, cost=info["cost"]),
            callback_data=f"gift_{key}"
        )])
    return InlineKeyboardMarkup(btns)


def gifts_menu_text(uid, lang):
    pts = get_points(uid)
    return t(lang, "gifts_menu", pts=pts)


async def safe_edit(q, text, reply_markup=None):
    try:
        await q.edit_message_text(text, reply_markup=reply_markup)
    except TelegramError:
        try:
            await q.message.reply_text(text, reply_markup=reply_markup)
        except TelegramError:
            pass


def admin_only(func):
    async def wrapper(update: Update, context: ContextTypes.DEFAULT_TYPE):
        uid = update.effective_user.id
        if uid not in ADMIN_IDS:
            if update.callback_query:
                await update.callback_query.answer("⛔ دسترسی نداری!", show_alert=True)
            elif update.message:
                await update.message.reply_text("⛔ دسترسی نداری!")
            return
        return await func(update, context)
    return wrapper


# ========== GAME KEYBOARDS ==========
def game_main_menu(lang):
    kb = [
        [InlineKeyboardButton("👤 پروفایل", callback_data="profile"),
         InlineKeyboardButton("🎮 بازی‌ها", callback_data="games")],
        [InlineKeyboardButton("🎁 کیس‌ها", callback_data="cases"),
         InlineKeyboardButton("⛓️‍💥 دعوت دوستان", callback_data="invite")],
        [InlineKeyboardButton("🪙 شارژ موجودی", callback_data="charge"),
         InlineKeyboardButton("🧾 برداشت موجودی", callback_data="withdraw")],
        [InlineKeyboardButton("🌐 زبان", callback_data="lang"),
         InlineKeyboardButton("🆘 پشتیبانی", url="https://t.me/RayaGift_Bank")],
    ]
    if WEBAPP_URL:
        from telegram import WebAppInfo
        kb.insert(0, [InlineKeyboardButton("🚀 ورود به اپلیکیشن", web_app=WebAppInfo(url=WEBAPP_URL))])
    return InlineKeyboardMarkup(kb)


def game_back_kb(lang, cb="main"):
    return InlineKeyboardMarkup([[InlineKeyboardButton(gt(lang, "back"), callback_data=cb)]])


def games_kb(lang):
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("🏀 بسکتبال", callback_data="game_basketball"),
         InlineKeyboardButton("⚽ فوتبال", callback_data="game_football")],
        [InlineKeyboardButton("🎲 تاس", callback_data="game_dice"),
         InlineKeyboardButton("🎰 اسلات", callback_data="game_slots")],
        [InlineKeyboardButton("🚀 CRASH", callback_data="mode_crash"),
         InlineKeyboardButton("🪙 COIN", callback_data="mode_coin")],
        [InlineKeyboardButton("⚔️ Arena", callback_data="mode_arena"),
         InlineKeyboardButton("🔺 Plinko", callback_data="mode_plinko")],
        [InlineKeyboardButton("🎡 Wheel", callback_data="mode_wheel")],
        [InlineKeyboardButton(gt(lang, "back"), callback_data="main")],
    ])


def game_lang_kb():
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("🇮🇷 فارسی", callback_data="setlang_fa"),
         InlineKeyboardButton("🇬🇧 English", callback_data="setlang_en")],
        [InlineKeyboardButton("🇷🇺 Русский", callback_data="setlang_ru")],
    ])


def game_result_kb(lang):
    return InlineKeyboardMarkup([
        [InlineKeyboardButton(gt(lang, "btn_repeat"), callback_data="repeat_bet")],
        [InlineKeyboardButton(gt(lang, "back"), callback_data="main")],
    ])


# ========== GAME CORE ==========
def parse_choice(lang, bet):
    if bet.startswith("bet_fb_"):
        c = bet.split("_")[-1]
        return "football", c, 1.6, gt(lang, "res_goal" if c == "goal" else "res_out")
    if bet.startswith("bet_bb_"):
        c = bet.split("_")[-1]
        return "basketball", c, 1.6, gt(lang, "res_goal" if c == "goal" else "res_out")
    if bet.startswith("dice_exact_"):
        n = bet.split("_")[-1]
        return "dice_exact", n, 4.0, gt(lang, "res_num", n=n)
    if bet.startswith("dice_oe_"):
        c = bet.split("_")[-1]
        return "dice_oe", c, 1.6, gt(lang, "res_odd" if c == "odd" else "res_even")
    return None, None, 1.0, ""


async def execute_bet(context: ContextTypes.DEFAULT_TYPE, chat_id: int, user: dict, bet: str, amount: float):
    lang = user.get("lang", "fa")
    uid = user.get("user_id") or chat_id
    game, choice_key, multiplier, choice_label = parse_choice(lang, bet)
    if not game:
        return

    user["pending_bet"] = None
    user["balance"] = round(float(user["balance"]) - amount, 2)

    # --- Referral commission: 15% of the amount actually spent on this bet ---
    ref_id = user.get("referred_by")
    if ref_id and ref_id != uid:
        commission = round(float(amount) * 0.15, 2)
        if commission > 0:
            bet_id = uuid.uuid4().hex
            # Record the commission and credit the inviter in one DB transaction.
            # The primary key prevents the same bet_id from being credited twice.
            with db() as conn:
                inserted = conn.execute(
                    "INSERT OR IGNORE INTO referral_commissions "
                    "(bet_id,referrer_id,player_id,bet_amount,commission,created_at) VALUES (?,?,?,?,?,?)",
                    (bet_id, ref_id, uid, amount, commission, datetime.now().isoformat())
                ).rowcount
                if inserted:
                    conn.execute("UPDATE users SET balance=COALESCE(balance,0)+? WHERE user_id=?",
                                 (commission, ref_id))
                    conn.execute(
                        "INSERT INTO wallet_ledger(user_id,kind,amount,note,created_at) VALUES (?,?,?,?,?)",
                        (ref_id, "referral_commission", commission, f"15% of player {uid} bet", datetime.now().isoformat())
                    )
            if inserted:
                ref_game = get_game_user(ref_id)
                ref_lang = ref_game.get("lang", "fa")
                try:
                    await context.bot.send_message(
                        chat_id=ref_id,
                        text=gt(ref_lang, "commission_received", amount=fmt(commission))
                    )
                except TelegramError:
                    pass

    if game == "football":
        msg = await context.bot.send_dice(chat_id=chat_id, emoji="⚽")
        val = msg.dice.value
        result = "goal" if val >= 4 else "out"
    elif game == "basketball":
        msg = await context.bot.send_dice(chat_id=chat_id, emoji="🏀")
        val = msg.dice.value
        result = "goal" if val >= 4 else "out"
    elif game == "dice_exact":
        msg = await context.bot.send_dice(chat_id=chat_id, emoji="🎲")
        val = msg.dice.value
        result = str(val)
    elif game == "dice_oe":
        msg = await context.bot.send_dice(chat_id=chat_id, emoji="🎲")
        val = msg.dice.value
        result = "odd" if val % 2 == 1 else "even"
    else:
        return

    win = (choice_key == result)
    potential = round(amount * multiplier, 2)

    # Use the actual Telegram dice outcome; never secretly force a loss.
    user["win_streak"] = int(user.get("win_streak", 0)) + 1 if win else 0
    ensure_stats(uid)
    with db() as conn:
        conn.execute("UPDATE user_stats SET wagered=wagered+?,updated_at=? WHERE user_id=?",
                     (amount, datetime.now().isoformat(), uid))
    ledger(uid, "game_bet", -amount, game)

    if win:
        profit = potential
        user["balance"] = round(float(user["balance"]) + profit, 2)
        text = gt(lang, "win_msg", profit=fmt(profit), choice=choice_label,
                  bet=fmt(amount), balance=fmt(user["balance"]))
    else:
        text = gt(lang, "lose_msg", potential=fmt(potential), choice=choice_label,
                  bet=fmt(amount), balance=fmt(user["balance"]))

    user["last_bet"] = {"bet": bet, "amount": amount}
    save_game_user(uid, user)

    await context.bot.send_message(
        chat_id=chat_id,
        text=text,
        reply_markup=game_result_kb(lang)
    )



# ========== RAYA GIFT ADDITIONS ==========
CASE_CONFIG = {
 "normal":{"stars":5,"tickets":20,"min":1,"max":4,"rare":0.001},
 "special":{"stars":10,"tickets":40,"min":1,"max":11,"rare":0.01},
 "amazing":{"stars":30,"tickets":120,"min":1,"max":29,"rare":0.01},
 "legendary":{"stars":100,"tickets":400,"min":1,"max":49,"rare":0.05},
 "raya":{"stars":250,"tickets":1000,"min":101,"max":250,"rare":0.10},
}
CASE_LABELS={"normal":"Normal","special":"Special","amazing":"Amazing","legendary":"Legendary","raya":"Raya Case"}

def ensure_stats(uid):
    with db() as c:
        c.execute("INSERT OR IGNORE INTO user_stats(user_id,updated_at) VALUES (?,?)",(uid,datetime.now().isoformat()))

def get_stats(uid):
    ensure_stats(uid)
    with db() as c:
        return dict(c.execute("SELECT * FROM user_stats WHERE user_id=?",(uid,)).fetchone())

def ledger(uid,kind,amount,note=""):
    with db() as c:
        c.execute("INSERT INTO wallet_ledger(user_id,kind,amount,note,created_at) VALUES (?,?,?,?,?)",
                  (uid,kind,float(amount),note,datetime.now().isoformat()))

def cases_keyboard():
    rows = [[InlineKeyboardButton(
        f"🎁 {CASE_LABELS[k]} — {v['stars']} ⭐ / {v['tickets']} 🎟",
        callback_data=f"case_{k}"
    )] for k, v in CASE_CONFIG.items()]
    rows.append([InlineKeyboardButton("🔙 بازگشت",callback_data="main")])
    return InlineKeyboardMarkup(rows)

def open_case(uid,key,tickets=False):
    import random
    cfg=CASE_CONFIG[key]; cost=cfg["tickets"] if tickets else cfg["stars"]
    gu=get_game_user(uid)
    if tickets:
        if get_points(uid)<cost: return None
        add_points(uid,-cost)
    else:
        if gu["balance"]<cost: return None
        gu["balance"]=round(gu["balance"]-cost,2); save_game_user(uid,gu)
    with db() as c:
        count=c.execute("SELECT COUNT(*) n FROM case_opens WHERE user_id=? AND case_name='raya'",(uid,)).fetchone()["n"]
    rare=random.random()<cfg["rare"]
    reward=round(random.uniform(cfg["min"],cfg["max"]),2)
    label=f"{fmt(reward)} Stars"
    if rare: reward=float(cfg["max"]); label=f"Rare credit {fmt(reward)} Stars"
    if key=="raya" and (count+1)%50==0:
        reward=max(reward,150); label=f"50-open milestone {fmt(reward)} Stars"
    gu=get_game_user(uid); gu["balance"]=round(gu["balance"]+reward,2); save_game_user(uid,gu)
    with db() as c:
        c.execute("INSERT INTO case_opens(user_id,case_name,cost,reward,reward_label,created_at) VALUES (?,?,?,?,?,?)",
                  (uid,key,cost,reward,label,datetime.now().isoformat()))
        c.execute("UPDATE user_stats SET spent=spent+?,updated_at=? WHERE user_id=?",
                  (cost,datetime.now().isoformat(),uid))
    ledger(uid,"case_reward",reward,label)
    return cost,reward,tickets

async def cmd_daily(update: Update, context: ContextTypes.DEFAULT_TYPE):
    uid=update.effective_user.id; today=datetime.now().date().isoformat()
    with db() as c:
        row=c.execute("SELECT claim_date FROM daily_claims WHERE user_id=?",(uid,)).fetchone()
        if row and row["claim_date"]==today:
            await update.message.reply_text("⏳ پاداش امروز را قبلاً گرفته‌ای."); return
        c.execute("INSERT INTO daily_claims(user_id,claim_date) VALUES (?,?) ON CONFLICT(user_id) DO UPDATE SET claim_date=excluded.claim_date",(uid,today))
    gu=get_game_user(uid); gu["balance"]=round(gu["balance"]+3,2); save_game_user(uid,gu)
    ledger(uid,"daily_bonus",3,"daily reward")
    await update.message.reply_text("✅ ۳ استارز پاداش روزانه اضافه شد.")

async def cmd_broadcast(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_user.id not in ADMIN_IDS: return
    msg=update.message.text.partition(" ")[2].strip()
    if not msg: await update.message.reply_text("استفاده: /broadcast متن"); return
    users=get_all_users(); sent=0
    for row in users:
        try: await context.bot.send_message(row["user_id"],msg); sent+=1
        except TelegramError: pass
    await update.message.reply_text(f"ارسال شد: {sent}/{len(users)}")

# ========== DB BACKUP / RESTORE ==========
def backup_db_file(dest_path):
    src = sqlite3.connect(DB_PATH)
    dst = sqlite3.connect(dest_path)
    try:
        src.backup(dst)
    finally:
        dst.close()
        src.close()


async def send_db_to_chat(bot, chat_id, caption):
    tmp = os.path.join(tempfile.gettempdir(), f"winner_gift_backup_{int(time.time())}.db")
    backup_db_file(tmp)
    try:
        with open(tmp, "rb") as f:
            await bot.send_document(
                chat_id=chat_id,
                document=f,
                filename="winner_gift.db",
                caption=caption
            )
    finally:
        try:
            os.remove(tmp)
        except Exception:
            pass


async def on_shutdown_backup(application):
    try:
        auto_dir = os.path.dirname(os.path.abspath(DB_PATH))
        auto_path = os.path.join(auto_dir, "winner_gift_autobackup.db")
        backup_db_file(auto_path)
        for aid in ADMIN_IDS:
            try:
                lang = get_lang(aid)
                await send_db_to_chat(application.bot, aid, dt(lang, "db_auto_caption"))
            except Exception as e:
                logger.error(f"Auto backup send failed: {e}")
    except Exception as e:
        logger.error(f"Auto backup failed: {e}")


@admin_only
async def cmd_backup(update: Update, context: ContextTypes.DEFAULT_TYPE):
    lang = get_lang(update.effective_user.id)
    try:
        await send_db_to_chat(context.bot, update.effective_chat.id, dt(lang, "db_caption"))
    except Exception as e:
        await update.message.reply_text(dt(lang, "db_error", err=str(e)))


@admin_only
async def cmd_restore(update: Update, context: ContextTypes.DEFAULT_TYPE):
    lang = get_lang(update.effective_user.id)
    admin_states[update.effective_user.id] = "restore_db"
    await update.message.reply_text(dt(lang, "db_upload_prompt"))


@admin_only
async def ad_db(update: Update, context: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query
    await q.answer()
    lang = get_lang(q.from_user.id)
    try:
        size_kb = round(os.path.getsize(DB_PATH) / 1024, 1)
    except Exception:
        size_kb = 0
    kb = InlineKeyboardMarkup([
        [InlineKeyboardButton(dt(lang, "db_download_btn"), callback_data="ad_db_download")],
        [InlineKeyboardButton(dt(lang, "db_upload_btn"), callback_data="ad_db_upload")],
        [InlineKeyboardButton(t(lang, "btn_back"), callback_data="ad_back")],
    ])
    await safe_edit(q, dt(lang, "db_menu_text", path=DB_PATH, size=size_kb), reply_markup=kb)


@admin_only
async def ad_db_download(update: Update, context: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query
    await q.answer()
    lang = get_lang(q.from_user.id)
    try:
        await send_db_to_chat(context.bot, q.from_user.id, dt(lang, "db_caption"))
    except Exception as e:
        await context.bot.send_message(q.from_user.id, dt(lang, "db_error", err=str(e)))


@admin_only
async def ad_db_upload(update: Update, context: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query
    await q.answer()
    lang = get_lang(q.from_user.id)
    admin_states[q.from_user.id] = "restore_db"
    kb = InlineKeyboardMarkup([[InlineKeyboardButton(t(lang, "btn_back"), callback_data="ad_back")]])
    await safe_edit(q, dt(lang, "db_upload_prompt"), reply_markup=kb)


async def on_document(update: Update, context: ContextTypes.DEFAULT_TYPE):
    u = update.effective_user
    if u.id not in ADMIN_IDS:
        return
    if admin_states.get(u.id) != "restore_db":
        return
    lang = get_lang(u.id)
    doc = update.message.document
    if not doc or not (doc.file_name or "").lower().endswith(".db"):
        await update.message.reply_text(dt(lang, "db_upload_invalid"))
        return
    tmp = os.path.join(tempfile.gettempdir(), f"restore_tmp_{int(time.time())}.db")
    try:
        tg_file = await doc.get_file()
        await tg_file.download_to_drive(tmp)
        conn = sqlite3.connect(tmp)
        try:
            tables = {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        finally:
            conn.close()
        if "users" not in tables:
            raise ValueError("not a valid winner_gift database")
        try:
            if os.path.exists(DB_PATH):
                shutil.copy2(DB_PATH, os.path.join(os.path.dirname(os.path.abspath(DB_PATH)), "winner_gift_before_restore.db"))
        except Exception:
            pass
        os.replace(tmp, DB_PATH)
        init_db()
        admin_states.pop(u.id, None)
        await update.message.reply_text(dt(lang, "db_upload_success", path=DB_PATH))
    except Exception as e:
        try:
            if os.path.exists(tmp):
                os.remove(tmp)
        except Exception:
            pass
        await update.message.reply_text(dt(lang, "db_error", err=str(e)))


# ========== LANGUAGE HANDLERS =========
async def cmd_lang(update: Update, context: ContextTypes.DEFAULT_TYPE):
    u = update.effective_user
    if not get_user(u.id):
        add_user(u.id, u.username, u.first_name)
    await update.message.reply_text(
        "لطفاً زبان خود را انتخاب کنید:\nPlease choose your language:\nПожалуйста, выберите язык:",
        reply_markup=lang_keyboard()
    )


async def lang_cb(update: Update, context: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query
    u = update.effective_user
    await q.answer()

    lang = q.data.replace("lang_", "")
    if lang not in ("fa", "en", "ru"):
        lang = "fa"

    if not get_user(u.id):
        add_user(u.id, u.username, u.first_name)
    set_lang(u.id, lang)

    await safe_edit(q, t(lang, "lang_saved"))

    nj = await check_membership(context.bot, u.id)
    if nj:
        await context.bot.send_message(
            u.id,
            t(lang, "join_required"),
            reply_markup=join_keyboard(nj, lang)
        )
    else:
        await context.bot.send_message(
            u.id,
            t(lang, "welcome"),
            reply_markup=main_kb(lang)
        )


# ========== USER HANDLERS ==========
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    u = update.effective_user
    referred_by = None
    if context.args and context.args[0].startswith("ref_"):
        try:
            referred_by = int(context.args[0].replace("ref_", ""))
            if referred_by == u.id:
                referred_by = None
        except ValueError:
            referred_by = None

    is_new = get_user(u.id) is None
    valid_ref = referred_by if (is_new and referred_by and get_user(referred_by)) else None
    add_user(u.id, u.username, u.first_name, valid_ref)

    if is_new and valid_ref:
        add_points(valid_ref, REFERRAL_POINTS)
        ref_lang = get_lang(valid_ref)
        try:
            await context.bot.send_message(
                valid_ref,
                f"🎉 +{REFERRAL_POINTS} 🪙" if ref_lang != "fa" else
                f"🎉 یه نفر با لینک تو اومد!\n+{REFERRAL_POINTS} امتیاز بهت اضافه شد."
            )
        except TelegramError:
            pass

    user = get_user(u.id)
    if not user or not user["lang"]:
        await update.message.reply_text(
            "لطفاً زبان خود را انتخاب کنید:\nPlease choose your language:\nПожалуйста, выберите язык:",
            reply_markup=lang_keyboard()
        )
        return

    lang = user["lang"]
    nj = await check_membership(context.bot, u.id)
    if nj:
        await update.message.reply_text(
            t(lang, "join_required"),
            reply_markup=join_keyboard(nj, lang)
        )
        return

    await update.message.reply_text(
        t(lang, "welcome"),
        reply_markup=main_kb(lang)
    )


async def check_join_cb(update: Update, context: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query
    await q.answer()
    u = update.effective_user
    lang = get_lang(u.id)
    nj = await check_membership(context.bot, u.id)
    if nj:
        await safe_edit(
            q,
            t(lang, "not_joined_yet"),
            reply_markup=join_keyboard(nj, lang)
        )
    else:
        await safe_edit(q, t(lang, "joined_ok"))
        await context.bot.send_message(
            u.id,
            t(lang, "welcome"),
            reply_markup=main_kb(lang)
        )


async def cmd_cancel(update: Update, context: ContextTypes.DEFAULT_TYPE):
    u = update.effective_user
    lang = get_lang(u.id)
    admin_states.pop(u.id, None)
    context.user_data["await_topup"] = False
    context.user_data["await_amount"] = False
    await update.message.reply_text(t(lang, "cmd_cancel_done"))


async def cmd_menu(update: Update, context: ContextTypes.DEFAULT_TYPE):
    u = update.effective_user
    if not get_user(u.id):
        add_user(u.id, u.username, u.first_name)
    lang = get_lang(u.id)
    await update.message.reply_text(gt(lang, "welcome"), reply_markup=game_main_menu(lang))


@admin_only
async def cmd_give(update: Update, context: ContextTypes.DEFAULT_TYPE):
    u = update.effective_user
    lang = get_lang(u.id)
    args = context.args or []
    try:
        if len(args) >= 2:
            target = int(args[0])
            amount = float(args[1])
        else:
            target = u.id
            amount = float(args[0]) if args else 100.0
        if amount <= 0:
            raise ValueError
    except (ValueError, IndexError):
        await update.message.reply_text(gt(lang, "bad_number"))
        return

    gu = get_game_user(target)
    gu["balance"] = round(gu["balance"] + amount, 2)
    save_game_user(target, gu)

    await update.message.reply_text(
        gt(lang, "give_done", amount=fmt(amount), balance=fmt(gu["balance"]))
    )


async def on_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    text = update.message.text or ""
    u = update.effective_user

    if not get_user(u.id):
        add_user(u.id, u.username, u.first_name)

    user = get_user(u.id)
    if not user["lang"]:
        await update.message.reply_text(
            "لطفاً زبان خود را انتخاب کنید:\nPlease choose your language:\nПожалуйста, выберите язык:",
            reply_markup=lang_keyboard()
        )
        return

    lang = user["lang"]

    if u.id in ADMIN_IDS and admin_states.get(u.id) == "restore_db":
        await update.message.reply_text(dt(lang, "db_upload_prompt"))
        return

    if u.id in ADMIN_IDS and admin_states.get(u.id) == "transfer":
        trans = str.maketrans("۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩", "01234567890123456789")
        norm = text.translate(trans)
        parts = norm.split()
        if len(parts) != 2:
            await update.message.reply_text(t(lang, "transfer_bad_format"))
            return
        try:
            target_id = int(parts[0])
            amount = int(parts[1])
        except ValueError:
            await update.message.reply_text(t(lang, "transfer_bad_format"))
            return
        if not get_user(target_id):
            await update.message.reply_text(t(lang, "transfer_not_found"))
            return
        if amount == 0:
            await update.message.reply_text(t(lang, "transfer_zero"))
            return
        if amount < 0 and get_points(target_id) < abs(amount):
            await update.message.reply_text(t(lang, "transfer_no_points"))
            return
        add_points(target_id, amount)
        admin_states.pop(u.id, None)
        if amount > 0:
            await update.message.reply_text(t(lang, "transfer_sent", amt=amount, uid=target_id))
            target_lang = get_lang(target_id)
            try:
                await context.bot.send_message(
                    target_id,
                    t(target_lang, "points_added_user", amt=amount)
                )
            except TelegramError:
                pass
        else:
            await update.message.reply_text(t(lang, "transfer_deducted", amt=abs(amount), uid=target_id))
        return

    if context.user_data.get("await_topup"):
        trans = str.maketrans("۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩", "01234567890123456789")
        raw = text.strip().replace(",", "").translate(trans)
        try:
            amount = int(raw)
            if amount < 1 or amount > 10000:
                raise ValueError
        except ValueError:
            await update.message.reply_text(
                gt(lang, "invalid_topup"),
                reply_markup=game_back_kb(lang)
            )
            return

        context.user_data["await_topup"] = False

        await context.bot.send_invoice(
            chat_id=update.effective_chat.id,
            title=f"{amount} Stars",
            description=gt(lang, "charge_desc"),
            payload=f"topup_{amount}",
            provider_token="",
            currency="XTR",
            prices=[LabeledPrice(label="Stars", amount=amount)],
        )
        return

    if context.user_data.get("await_amount"):
        trans = str.maketrans("۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩", "01234567890123456789")
        norm = text.strip().replace(",", ".").translate(trans)
        try:
            amount = round(float(norm), 2)
            if amount <= 0:
                raise ValueError
        except ValueError:
            await update.message.reply_text(gt(lang, "invalid"))
            return

        gu = get_game_user(u.id)
        gu["lang"] = lang
        if gu["balance"] < amount:
            await update.message.reply_text(gt(lang, "not_enough"))
            context.user_data["await_amount"] = False
            return

        bet = gu.get("pending_bet")
        if not bet:
            return
        context.user_data["await_amount"] = False
        await execute_bet(context, update.effective_chat.id, gu, bet, amount)
        return

    nj = await check_membership(context.bot, u.id)
    if nj:
        await update.message.reply_text(
            t(lang, "join_required"),
            reply_markup=join_keyboard(nj, lang)
        )
        return

    if text in ("اسپانسری📈", "Sponsorship📈", "Спонсорство📈"):
        await update.message.reply_text(t(lang, "sponsor_msg"))

    elif text in ("فروشگاه گیفت🎁", "Gift Shop🎁", "Магазин подарков🎁"):
        await update.message.reply_text(t(lang, "shop_msg"))

    elif text in ("دعوت دوستان👤", "Invite Friends👤", "Пригласить друзей👤"):
        link = f"https://t.me/{BOT_USERNAME}?start=ref_{u.id}"
        count = get_ref_count(u.id)
        await update.message.reply_text(
            t(lang, "invite_msg", link=link, count=count)
        )

    elif text in ("گیفت رایگان🪙", "Free Gift🪙", "Бесплатный подарок🪙"):
        await update.message.reply_text(
            gifts_menu_text(u.id, lang),
            reply_markup=build_gifts_keyboard(lang)
        )

    elif text in ("بازی‌ها🎮", "Games🎮", "Игры🎮"):
        await update.message.reply_text(
            gt(lang, "welcome"),
            reply_markup=game_main_menu(lang)
        )


async def gift_cb(update: Update, context: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query
    u = update.effective_user
    await q.answer()

    lang = get_lang(u.id)
    key = q.data.replace("gift_", "")
    if key not in GIFTS:
        return
    gift = GIFTS[key]
    pts = get_points(u.id)
    gift_name = t(lang, f"gift_{key}")

    if pts < gift["cost"]:
        await safe_edit(
            q,
            t(lang, "not_enough_points"),
            reply_markup=InlineKeyboardMarkup([[
                InlineKeyboardButton(t(lang, "btn_back"), callback_data="back_gifts")
            ]])
        )
        return

    oid = create_order(u.id, key, gift["cost"])

    await safe_edit(
        q,
        t(lang, "order_placed", oid=oid, gift=gift_name, cost=gift["cost"], pts=pts),
        reply_markup=InlineKeyboardMarkup([[
            InlineKeyboardButton(t(lang, "btn_back"), callback_data="back_gifts")
        ]])
    )

    for aid in ADMIN_IDS:
        admin_lang = get_lang(aid)
        try:
            await context.bot.send_message(
                aid,
                t(
                    admin_lang,
                    "admin_order_notify",
                    name=u.first_name,
                    uid=u.id,
                    username=u.username or t(admin_lang, "no_username"),
                    gift=t(admin_lang, f"gift_{key}"),
                    cost=gift["cost"],
                    oid=oid
                )
            )
        except TelegramError as e:
            logger.error(f"Admin notify failed: {e}")


async def back_gifts_cb(update: Update, context: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query
    await q.answer()
    u = update.effective_user
    lang = get_lang(u.id)
    await safe_edit(q, gifts_menu_text(u.id, lang), reply_markup=build_gifts_keyboard(lang))


# ========== GAME CALLBACK ==========
async def game_cb(update: Update, context: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query
    data = q.data

    if data.startswith("adm_ok_") or data.startswith("adm_no_"):
        admin_lang = get_lang(q.from_user.id)
        if q.from_user.id not in ADMIN_IDS:
            await q.answer(gt(admin_lang, "admin_only"), show_alert=True)
            return
        await q.answer()

        action = "ok" if data.startswith("adm_ok_") else "no"
        wid = data.replace("adm_ok_", "").replace("adm_no_", "")
        req = get_withdrawal(wid)

        if not req or req["status"] != "pending":
            await safe_edit(q, gt(admin_lang, "withdraw_already"))
            return

        target_id = req["user_id"]
        target_user = get_game_user(target_id)
        target_lang = target_user.get("lang", "fa")

        if action == "ok":
            set_withdrawal_status(wid, "paid")
            await safe_edit(
                q,
                (q.message.text or "") + gt(admin_lang, "withdraw_admin_paid")
            )
            try:
                await context.bot.send_message(
                    chat_id=target_id,
                    text=gt(target_lang, "withdraw_paid_user", net=fmt(req["net"]))
                )
            except TelegramError:
                pass
        else:
            target_user["balance"] = round(target_user["balance"] + req["gross"], 2)
            save_game_user(target_id, target_user)
            set_withdrawal_status(wid, "rejected")
            await safe_edit(
                q,
                (q.message.text or "") + gt(admin_lang, "withdraw_admin_rejected")
            )
            try:
                await context.bot.send_message(
                    chat_id=target_id,
                    text=gt(target_lang, "withdraw_rejected_user", gross=fmt(req["gross"]))
                )
            except TelegramError:
                pass
        return

    await q.answer()

    context.user_data["await_topup"] = False
    context.user_data["await_amount"] = False

    user = get_game_user(q.from_user.id)
    lang = user.get("lang") or "fa"

    if data == "invite":
        link=f"https://t.me/{BOT_USERNAME}?start=ref_{q.from_user.id}"
        await safe_edit(q,f"⛓️‍💥 دعوت دوستان\n👥 تعداد: {get_ref_count(q.from_user.id)}\n\nبا هر دعوت موفق ۱ تیکت رایگان بگیر 🎟\n\n{link}",
                        reply_markup=game_back_kb(lang)); return
    if data == "cases":
        await safe_edit(q,"🎁 کیس‌ها\n\nجوایز به شکل اعتبار داخلی هستند؛ NFT واقعی بدون تراکنش و دارایی واقعی صادر نمی‌شود.",
                        reply_markup=cases_keyboard()); return
    if data.startswith("case_") and not data.startswith("caseopen_"):
        key=data[5:]
        if key not in CASE_CONFIG: return
        cfg=CASE_CONFIG[key]
        txt=(f"🎁 {CASE_LABELS[key]}\n⭐ {cfg['stars']} Stars یا 🎟 {cfg['tickets']} Tickets\n"
             f"بازه جایزه اعتباری: {cfg['min']} تا {cfg['max']} Stars\n"
             f"احتمال جایزه ویژه: {cfg['rare']*100:.2f}%")
        await safe_edit(q,txt,reply_markup=InlineKeyboardMarkup([
          [InlineKeyboardButton("⭐ بازکردن با استارز",callback_data=f"caseopen_s_{key}")],
          [InlineKeyboardButton("🎟 بازکردن با تیکت",callback_data=f"caseopen_t_{key}")],
          [InlineKeyboardButton("🔙 کیس‌ها",callback_data="cases")]])); return
    if data.startswith("caseopen_"):
        _,pay,key=data.split("_",2)
        if key not in CASE_CONFIG: return
        result=open_case(q.from_user.id,key,pay=="t")
        if not result: await q.answer("موجودی کافی نیست.",show_alert=True); return
        cost,reward,used_tickets=result
        await safe_edit(q,f"🎉 کیس باز شد!\nجایزه: +{fmt(reward)} ⭐\nهزینه: {cost} {'🎟' if used_tickets else '⭐'}",
                        reply_markup=cases_keyboard()); return
    if data.startswith("mode_") or data=="game_slots":
        label={"mode_crash":"CRASH","mode_coin":"COIN","mode_arena":"Arena","mode_plinko":"Plinko","mode_wheel":"Wheel","game_slots":"Slots"}.get(data,"Game")
        await safe_edit(q,f"🎮 {label}\n\nاین موتور بازی هنوز پیاده‌سازی و تست نشده؛ برای جلوگیری از نتیجه ساختگی فعلاً غیرفعال است.",
                        reply_markup=game_back_kb(lang,"games")); return

    if data == "repeat_bet":
        lb = user.get("last_bet")
        if not lb:
            await context.bot.send_message(
                chat_id=q.from_user.id,
                text=gt(lang, "no_last_bet"),
                reply_markup=game_main_menu(lang)
            )
            return

        bet = lb.get("bet")
        amount = float(lb.get("amount", 0))
        if user["balance"] < amount:
            await context.bot.send_message(
                chat_id=q.from_user.id,
                text=gt(lang, "not_enough"),
                reply_markup=game_main_menu(lang)
            )
            return

        await execute_bet(context, q.from_user.id, user, bet, amount)
        return

    if data == "main":
        await safe_edit(q, gt(lang, "welcome"), reply_markup=game_main_menu(lang))

    elif data == "profile":
        st=get_stats(q.from_user.id)
        txt=(f"👤 پروفایل Raya Gift\n\n🆔 {q.from_user.id}\n⭐ موجودی: {fmt(user['balance'])}\n"
             f"🎟 تیکت: {get_points(q.from_user.id)}\n\n📥 شارژ: {fmt(st['deposits'])}\n"
             f"📤 برداشت: {fmt(st['withdrawals'])}\n🎮 گردش بازی: {fmt(st['wagered'])}\n"
             f"🎁 هزینه کیس: {fmt(st['spent'])}\n🆘 {SUPPORT_USERNAME}")
        await safe_edit(q,txt,reply_markup=InlineKeyboardMarkup([
          [InlineKeyboardButton("🪙 شارژ",callback_data="charge"),InlineKeyboardButton("🧾 برداشت",callback_data="withdraw")],
          [InlineKeyboardButton("🎁 کیس‌ها",callback_data="cases"),InlineKeyboardButton("🔙 منو",callback_data="main")]]))

    elif data == "lang":
        await safe_edit(q, gt(lang, "lang_choose"), reply_markup=game_lang_kb())

    elif data.startswith("setlang_"):
        lang2 = data.split("_")[1]
        if lang2 not in ("fa", "en", "ru"):
            lang2 = "fa"
        user["lang"] = lang2
        save_game_user(q.from_user.id, user)
        await safe_edit(q, gt(lang2, "welcome"), reply_markup=game_main_menu(lang2))

    elif data == "games":
        await safe_edit(q, gt(lang, "games"), reply_markup=games_kb(lang))

    elif data == "charge":
        context.user_data["await_topup"] = True
        await safe_edit(
            q,
            gt(lang, "enter_topup_amount"),
            reply_markup=game_back_kb(lang)
        )

    elif data == "withdraw":
        if user["balance"] < 50:
            await safe_edit(q, gt(lang, "withdraw_low"), reply_markup=game_back_kb(lang))
        else:
            gross = round(user["balance"], 2)
            tax = round(gross * 0.1, 2)
            net = round(gross - tax, 2)
            user["balance"] = 0
            save_game_user(q.from_user.id, user)

            wid = add_withdrawal(
                q.from_user.id, q.from_user.username,
                gross, tax, net
            )
            ensure_stats(q.from_user.id)
            with db() as conn:
                conn.execute("UPDATE user_stats SET withdrawals=withdrawals+?,updated_at=? WHERE user_id=?",
                             (gross, datetime.now().isoformat(), q.from_user.id))
            ledger(q.from_user.id, "withdrawal_request", -gross, f"tax={tax}; net={net}")

            await safe_edit(
                q,
                gt(lang, "withdraw_ok", gross=fmt(gross), tax=fmt(tax), net=fmt(net)),
                reply_markup=game_back_kb(lang)
            )

            admin_text = (
                "🔔 <b>درخواست برداشت جدید</b>\n\n"
                f"🆔 آیدی کاربر: <code>{q.from_user.id}</code>\n"
                f"👤 یوزرنیم: @{q.from_user.username or 'ندارد'}\n"
                f"💰 ناخالص: {fmt(gross)} ⭐️\n"
                f"🧾 مالیات ۱۰٪: {fmt(tax)} ⭐️\n"
                f"✅ خالص قابل پرداخت: {fmt(net)} ⭐️\n"
                f"🆔 شناسه درخواست: <code>{wid}</code>"
            )
            admin_kb = InlineKeyboardMarkup([
                [InlineKeyboardButton("✅ پرداخت شد", callback_data=f"adm_ok_{wid}"),
                 InlineKeyboardButton("❌ رد و برگشت", callback_data=f"adm_no_{wid}")]
            ])
            for aid in ADMIN_IDS:
                try:
                    await context.bot.send_message(
                        chat_id=aid,
                        text=admin_text,
                        reply_markup=admin_kb,
                        parse_mode="HTML"
                    )
                except TelegramError:
                    pass

    elif data == "game_football":
        await safe_edit(
            q,
            gt(lang, "football"),
            reply_markup=InlineKeyboardMarkup([
                [InlineKeyboardButton(gt(lang, "goal"), callback_data="bet_fb_goal"),
                 InlineKeyboardButton(gt(lang, "out"), callback_data="bet_fb_out")],
                [InlineKeyboardButton(gt(lang, "back"), callback_data="games")],
            ])
        )

    elif data == "game_basketball":
        await safe_edit(
            q,
            gt(lang, "basketball"),
            reply_markup=InlineKeyboardMarkup([
                [InlineKeyboardButton(gt(lang, "goal"), callback_data="bet_bb_goal"),
                 InlineKeyboardButton(gt(lang, "out"), callback_data="bet_bb_out")],
                [InlineKeyboardButton(gt(lang, "back"), callback_data="games")],
            ])
        )

    elif data == "game_dice":
        await safe_edit(
            q,
            gt(lang, "dice"),
            reply_markup=InlineKeyboardMarkup([
                [InlineKeyboardButton(gt(lang, "exact"), callback_data="bet_dice_exact")],
                [InlineKeyboardButton(gt(lang, "odd_even"), callback_data="bet_dice_oe")],
                [InlineKeyboardButton(gt(lang, "back"), callback_data="games")],
            ])
        )

    elif data.startswith("bet_"):
        user["pending_bet"] = data
        save_game_user(q.from_user.id, user)

        if data.endswith("exact"):
            kb = [[InlineKeyboardButton(str(i), callback_data=f"dice_num_{i}") for i in range(1, 7)]]
            kb.append([InlineKeyboardButton(gt(lang, "back"), callback_data="game_dice")])
            await safe_edit(q, gt(lang, "choose_num"), reply_markup=InlineKeyboardMarkup(kb))
        elif data.endswith("oe"):
            await safe_edit(
                q,
                gt(lang, "choose_oe"),
                reply_markup=InlineKeyboardMarkup([
                    [InlineKeyboardButton(gt(lang, "odd"), callback_data="dice_oe_odd"),
                     InlineKeyboardButton(gt(lang, "even"), callback_data="dice_oe_even")],
                    [InlineKeyboardButton(gt(lang, "back"), callback_data="game_dice")],
                ])
            )
        else:
            context.user_data["await_amount"] = True
            await q.message.reply_text(gt(lang, "choose_amount"))

    elif data.startswith("dice_num_"):
        num = int(data.split("_")[-1])
        user["pending_bet"] = f"dice_exact_{num}"
        save_game_user(q.from_user.id, user)
        context.user_data["await_amount"] = True
        await q.message.reply_text(gt(lang, "choose_amount"))

    elif data.startswith("dice_oe_"):
        choice = data.split("_")[-1]
        user["pending_bet"] = f"dice_oe_{choice}"
        save_game_user(q.from_user.id, user)
        context.user_data["await_amount"] = True
        await q.message.reply_text(gt(lang, "choose_amount"))


# ========== PAYMENTS ==========
async def precheckout(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.pre_checkout_query.answer(ok=True)


async def successful_payment(update: Update, context: ContextTypes.DEFAULT_TYPE):
    u = update.effective_user
    lang = get_lang(u.id)
    payload = update.message.successful_payment.invoice_payload
    amount = int(payload.split("_")[-1])

    gu = get_game_user(u.id)
    gu["lang"] = lang
    gu["balance"] = round(gu["balance"] + amount, 2)
    save_game_user(u.id, gu)
    ensure_stats(u.id)
    with db() as conn:
        conn.execute("UPDATE user_stats SET deposits=deposits+?,updated_at=? WHERE user_id=?",
                     (amount, datetime.now().isoformat(), u.id))
    ledger(u.id, "deposit", amount, "Telegram Stars")

    await update.message.reply_text(
        gt(lang, "pay_success", amount=fmt(amount)),
        reply_markup=game_main_menu(lang)
    )


# ========== ADMIN PANEL ==========
def admin_home(lang):
    pending = get_pending_orders()
    users = get_all_users()
    text = t(lang, "admin_panel", users=len(users), pending=len(pending))
    btns = [
        [InlineKeyboardButton(t(lang, "admin_pending_btn", pending=len(pending)), callback_data="ad_pending_all")],
        [InlineKeyboardButton(t(lang, "admin_users_btn"), callback_data="ad_users_0")],
        [InlineKeyboardButton(t(lang, "admin_transfer_btn"), callback_data="ad_transfer")],
        [InlineKeyboardButton(t(lang, "admin_inventory_btn"), callback_data="ad_inventory")],
        [InlineKeyboardButton(dt(lang, "admin_db_btn"), callback_data="ad_db")],
    ]
    return text, InlineKeyboardMarkup(btns)


@admin_only
async def admin_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    lang = get_lang(update.effective_user.id)
    text, kb = admin_home(lang)
    await update.message.reply_text(text, reply_markup=kb)


@admin_only
async def ad_back_cb(update: Update, context: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query
    await q.answer()
    lang = get_lang(q.from_user.id)
    text, kb = admin_home(lang)
    await safe_edit(q, text, reply_markup=kb)


@admin_only
async def ad_pending_all(update: Update, context: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query
    await q.answer()
    lang = get_lang(q.from_user.id)
    pending = get_pending_orders()
    if not pending:
        await safe_edit(
            q,
            t(lang, "no_pending"),
            reply_markup=InlineKeyboardMarkup([[
                InlineKeyboardButton(t(lang, "btn_back"), callback_data="ad_back")
            ]])
        )
        return
    btns = []
    for o in pending[:15]:
        usr = get_user(o["user_id"])
        name = usr["first_name"] if usr else "?"
        gift_name = t(lang, f"gift_{o['gift_type']}")
        btns.append([InlineKeyboardButton(
            f"#{o['id']} - {name} - {gift_name}",
            callback_data=f"ad_order_{o['id']}"
        )])
    btns.append([InlineKeyboardButton(t(lang, "btn_back"), callback_data="ad_back")])
    await safe_edit(
        q,
        t(lang, "pending_title", n=len(pending)),
        reply_markup=InlineKeyboardMarkup(btns)
    )


@admin_only
async def ad_order(update: Update, context: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query
    await q.answer()
    lang = get_lang(q.from_user.id)
    oid = int(q.data.replace("ad_order_", ""))
    o = get_order(oid)
    if not o:
        await safe_edit(q, t(lang, "order_not_found"))
        return
    usr = get_user(o["user_id"])
    stock = get_stock(o["gift_type"])
    current_pts = get_points(o["user_id"]) if usr else 0

    status_fa = {
        "pending": t(lang, "status_pending"),
        "approved": t(lang, "status_approved"),
        "rejected": t(lang, "status_rejected"),
    }.get(o["status"], o["status"])

    text = t(
        lang,
        "order_details",
        oid=o["id"],
        name=usr["first_name"] if usr else "—",
        username=usr["username"] if usr and usr["username"] else "—",
        uid=usr["user_id"] if usr else o["user_id"],
        gift=t(lang, f"gift_{o['gift_type']}"),
        cost=o["points_cost"],
        pts=current_pts,
        status=status_fa,
        stock=stock,
        date=o["created_at"][:16]
    )
    btns = []
    if o["status"] == "pending":
        btns.append([
            InlineKeyboardButton(t(lang, "btn_approve"), callback_data=f"ad_approve_{oid}"),
            InlineKeyboardButton(t(lang, "btn_reject"), callback_data=f"ad_reject_{oid}"),
        ])
    btns.append([InlineKeyboardButton(t(lang, "btn_back"), callback_data="ad_pending_all")])
    await safe_edit(q, text, reply_markup=InlineKeyboardMarkup(btns))


@admin_only
async def ad_approve(update: Update, context: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query
    await q.answer()
    lang = get_lang(q.from_user.id)
    oid = int(q.data.replace("ad_approve_", ""))
    o = get_order(oid)
    if not o or o["status"] != "pending":
        await safe_edit(q, t(lang, "order_invalid"))
        return

    current_pts = get_points(o["user_id"])
    if current_pts < o["points_cost"]:
        await safe_edit(
            q,
            t(lang, "not_enough_points_admin", pts=current_pts, cost=o["points_cost"]),
            reply_markup=InlineKeyboardMarkup([
                [InlineKeyboardButton(t(lang, "btn_reject"), callback_data=f"ad_reject_{oid}")],
                [InlineKeyboardButton(t(lang, "btn_back"), callback_data="ad_pending_all")],
            ])
        )
        return

    add_points(o["user_id"], -o["points_cost"])

    stock = get_stock(o["gift_type"])
    if stock > 0:
        deduct_stock(o["gift_type"])
        stock_msg = t(lang, "stock_msg_new", stock=get_stock(o["gift_type"]))
    else:
        stock_msg = t(lang, "stock_zero_warn")

    update_order(oid, "approved")

    user_lang = get_lang(o["user_id"])
    try:
        await context.bot.send_message(
            o["user_id"],
            t(
                user_lang,
                "approved_user_msg",
                oid=oid,
                cost=o["points_cost"],
                pts=get_points(o["user_id"])
            )
        )
    except TelegramError:
        pass

    await safe_edit(
        q,
        t(lang, "approved_admin_msg", oid=oid, cost=o["points_cost"], stock_msg=stock_msg),
        reply_markup=InlineKeyboardMarkup([[
            InlineKeyboardButton(t(lang, "btn_back"), callback_data="ad_pending_all")
        ]])
    )


@admin_only
async def ad_reject(update: Update, context: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query
    await q.answer()
    lang = get_lang(q.from_user.id)
    oid = int(q.data.replace("ad_reject_", ""))
    o = get_order(oid)
    if not o or o["status"] != "pending":
        await safe_edit(q, t(lang, "order_invalid"))
        return
    update_order(oid, "rejected")
    user_lang = get_lang(o["user_id"])
    try:
        await context.bot.send_message(
            o["user_id"],
            t(user_lang, "rejected_user_msg", oid=oid)
        )
    except TelegramError:
        pass
    await safe_edit(
        q,
        t(lang, "rejected_admin_msg", oid=oid),
        reply_markup=InlineKeyboardMarkup([[
            InlineKeyboardButton(t(lang, "btn_back"), callback_data="ad_pending_all")
        ]])
    )


@admin_only
async def ad_users(update: Update, context: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query
    await q.answer()
    lang = get_lang(q.from_user.id)
    page = int(q.data.replace("ad_users_", ""))
    users = get_all_users()
    per_page = 10
    total = len(users)
    slice_ = users[page * per_page:(page + 1) * per_page]
    if not slice_:
        await safe_edit(
            q,
            t(lang, "users_no_more"),
            reply_markup=InlineKeyboardMarkup([[
                InlineKeyboardButton(t(lang, "btn_back"), callback_data="ad_back")
            ]])
        )
        return
    btns = []
    for u in slice_:
        refs = get_ref_count(u["user_id"])
        btns.append([InlineKeyboardButton(
            f"{u['first_name'] or '—'} | {u['points']}🪙 | 👥{refs}",
            callback_data=f"ad_user_{u['user_id']}"
        )])
    nav = []
    if page > 0:
        nav.append(InlineKeyboardButton(t(lang, "btn_prev"), callback_data=f"ad_users_{page-1}"))
    if (page + 1) * per_page < total:
        nav.append(InlineKeyboardButton(t(lang, "btn_next"), callback_data=f"ad_users_{page+1}"))
    if nav:
        btns.append(nav)
    btns.append([InlineKeyboardButton(t(lang, "btn_back"), callback_data="ad_back")])
    await safe_edit(
        q,
        t(lang, "users_list_title", total=total, page=page+1),
        reply_markup=InlineKeyboardMarkup(btns)
    )


@admin_only
async def ad_user(update: Update, context: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query
    await q.answer()
    lang = get_lang(q.from_user.id)
    uid = int(q.data.replace("ad_user_", ""))
    u = get_user(uid)
    if not u:
        await safe_edit(q, t(lang, "user_not_found"))
        return
    refs = get_referrals(uid)
    text = t(
        lang,
        "user_details",
        name=u["first_name"] or "—",
        uid=u["user_id"],
        username=u["username"] or "—",
        pts=u["points"],
        refs=len(refs),
        date=u["joined_at"][:16] if u["joined_at"] else "—"
    )
    await safe_edit(
        q,
        text,
        reply_markup=InlineKeyboardMarkup([[
            InlineKeyboardButton(t(lang, "btn_back"), callback_data="ad_users_0")
        ]])
    )


@admin_only
async def ad_transfer(update: Update, context: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query
    await q.answer()
    lang = get_lang(q.from_user.id)
    admin_states[q.from_user.id] = "transfer"
    await safe_edit(
        q,
        t(lang, "transfer_prompt"),
        reply_markup=InlineKeyboardMarkup([[
            InlineKeyboardButton(t(lang, "btn_back"), callback_data="ad_back")
        ]])
    )


@admin_only
async def ad_inventory(update: Update, context: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query
    await q.answer()
    lang = get_lang(q.from_user.id)
    lines = []
    for key in GIFTS:
        lines.append(t(lang, "inventory_item", name=t(lang, f"gift_{key}"), stock=get_stock(key)))
    text = t(lang, "inventory_title", lines="\n".join(lines))
    await safe_edit(
        q,
        text,
        reply_markup=InlineKeyboardMarkup([[
            InlineKeyboardButton(t(lang, "btn_back"), callback_data="ad_back")
        ]])
    )


@admin_only
async def cmd_addstock(update: Update, context: ContextTypes.DEFAULT_TYPE):
    lang = get_lang(update.effective_user.id)
    if len(context.args) < 2:
        await update.message.reply_text(t(lang, "addstock_usage"))
        return
    try:
        star = context.args[0]
        amount = int(context.args[1])
    except ValueError:
        await update.message.reply_text(t(lang, "bad_format"))
        return
    key = f"{star}_star"
    if key not in GIFTS:
        await update.message.reply_text(t(lang, "gift_not_defined", star=star))
        return
    add_stock(key, amount)
    await update.message.reply_text(
        t(lang, "stock_added", amount=amount, name=t(lang, f"gift_{key}"), stock=get_stock(key))
    )


@admin_only
async def cmd_inventory(update: Update, context: ContextTypes.DEFAULT_TYPE):
    lang = get_lang(update.effective_user.id)
    lines = []
    for key in GIFTS:
        lines.append(t(lang, "inventory_item", name=t(lang, f"gift_{key}"), stock=get_stock(key)))
    await update.message.reply_text(t(lang, "inventory_title", lines="\n".join(lines)))


@admin_only
async def cmd_addpoints(update: Update, context: ContextTypes.DEFAULT_TYPE):
    lang = get_lang(update.effective_user.id)
    if len(context.args) < 2:
        await update.message.reply_text(t(lang, "addpoints_usage"))
        return
    try:
        uid = int(context.args[0])
        amount = int(context.args[1])
    except ValueError:
        await update.message.reply_text(t(lang, "bad_format"))
        return
    if not get_user(uid):
        await update.message.reply_text(t(lang, "transfer_not_found"))
        return
    add_points(uid, amount)
    await update.message.reply_text(
        t(lang, "addpoints_done", amount=amount, uid=uid, pts=get_points(uid))
    )
    target_lang = get_lang(uid)
    try:
        await context.bot.send_message(uid, t(target_lang, "points_added_user", amt=amount))
    except TelegramError:
        pass


@admin_only
async def cmd_setpoints(update: Update, context: ContextTypes.DEFAULT_TYPE):
    lang = get_lang(update.effective_user.id)
    if len(context.args) < 2:
        await update.message.reply_text(t(lang, "setpoints_usage"))
        return
    try:
        uid = int(context.args[0])
        amount = int(context.args[1])
    except ValueError:
        await update.message.reply_text(t(lang, "bad_format"))
        return
    if not get_user(uid):
        await update.message.reply_text(t(lang, "transfer_not_found"))
        return
    with db() as conn:
        conn.execute("UPDATE users SET points=? WHERE user_id=?", (amount, uid))
        conn.commit()
    await update.message.reply_text(t(lang, "setpoints_done", uid=uid, amount=amount))


# ========== MAIN ==========
def main():
    if not BOT_TOKEN:
        raise RuntimeError("BOT_TOKEN is missing; set it in Railway Variables.")
    init_db()
    app = (
        Application.builder()
        .token(BOT_TOKEN)
        .connect_timeout(30)
        .read_timeout(30)
        .write_timeout(30)
        .pool_timeout(30)
        .post_shutdown(on_shutdown_backup)
        .build()
    )

    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("lang", cmd_lang))
    app.add_handler(CommandHandler("admin", admin_cmd))
    app.add_handler(CommandHandler("cancel", cmd_cancel))
    app.add_handler(CommandHandler("menu", cmd_menu))
    app.add_handler(CommandHandler("give", cmd_give))
    app.add_handler(CommandHandler("backup", cmd_backup))
    app.add_handler(CommandHandler("restore", cmd_restore))
    app.add_handler(CommandHandler("addstock", cmd_addstock))
    app.add_handler(CommandHandler("inventory", cmd_inventory))
    app.add_handler(CommandHandler("addpoints", cmd_addpoints))
    app.add_handler(CommandHandler("setpoints", cmd_setpoints))
    app.add_handler(CommandHandler("daily", cmd_daily))
    app.add_handler(CommandHandler("broadcast", cmd_broadcast))

    app.add_handler(CallbackQueryHandler(lang_cb, pattern="^lang_"))
    app.add_handler(CallbackQueryHandler(check_join_cb, pattern="^check_join$"))
    app.add_handler(CallbackQueryHandler(gift_cb, pattern="^gift_"))
    app.add_handler(CallbackQueryHandler(back_gifts_cb, pattern="^back_gifts$"))
    app.add_handler(CallbackQueryHandler(ad_back_cb, pattern="^ad_back$"))
    app.add_handler(CallbackQueryHandler(ad_pending_all, pattern="^ad_pending_all$"))
    app.add_handler(CallbackQueryHandler(ad_order, pattern="^ad_order_"))
    app.add_handler(CallbackQueryHandler(ad_approve, pattern="^ad_approve_"))
    app.add_handler(CallbackQueryHandler(ad_reject, pattern="^ad_reject_"))
    app.add_handler(CallbackQueryHandler(ad_users, pattern="^ad_users_"))
    app.add_handler(CallbackQueryHandler(ad_user, pattern="^ad_user_"))
    app.add_handler(CallbackQueryHandler(ad_transfer, pattern="^ad_transfer$"))
    app.add_handler(CallbackQueryHandler(ad_inventory, pattern="^ad_inventory$"))
    app.add_handler(CallbackQueryHandler(ad_db, pattern="^ad_db$"))
    app.add_handler(CallbackQueryHandler(ad_db_download, pattern="^ad_db_download$"))
    app.add_handler(CallbackQueryHandler(ad_db_upload, pattern="^ad_db_upload$"))

    app.add_handler(CallbackQueryHandler(game_cb, pattern="^(main|profile|charge|withdraw|lang|games|repeat_bet)$"))
    app.add_handler(CallbackQueryHandler(game_cb, pattern="^(game_|bet_|dice_|adm_ok_|adm_no_|setlang_)"))
    app.add_handler(CallbackQueryHandler(game_cb, pattern="^(cases|invite|case_|caseopen_|mode_)"))

    app.add_handler(PreCheckoutQueryHandler(precheckout))
    app.add_handler(MessageHandler(filters.SUCCESSFUL_PAYMENT, successful_payment))
    app.add_handler(MessageHandler(filters.Document.ALL, on_document))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, on_message))

    logger.info("Bot started...")
    app.run_polling(allowed_updates=Update.ALL_TYPES)


if __name__ == "__main__":
    main()
