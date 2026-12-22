import json
import os
import time
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup, LabeledPrice
from telegram.ext import (
    Application, CommandHandler, CallbackQueryHandler,
    MessageHandler, PreCheckoutQueryHandler, filters, ContextTypes
)

# ---------- تنظیمات ----------
TOKEN = os.getenv("BOT_TOKEN", "توکن_خودت_رو_اینجا_بذار")
ADMIN_ID = int(os.getenv("ADMIN_ID", "0"))  # آیدی عددی خودت
DB_FILE = os.getenv("DB_FILE", "users.json")

def fmt(x):
    """نمایش عدد بدون صفر اضافه، مثلا 1.0 بشه 1 و 1.50 بشه 1.5"""
    return f"{round(float(x), 2):g}"

# ---------- دیتابیس ----------
def load_db():
    if os.path.exists(DB_FILE):
        with open(DB_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    return {}

def save_db(db):
    with open(DB_FILE, "w", encoding="utf-8") as f:
        json.dump(db, f, ensure_ascii=False, indent=2)

def get_user(db, uid):
    uid = str(uid)
    if uid not in db:
        db[uid] = {
            "balance": 0.0,
            "lang": "fa",
            "pending_bet": None,
            "win_streak": 0,
            "force_lose": False,
        }
        save_db(db)
    else:
        db[uid].setdefault("balance", 0.0)
        db[uid].setdefault("lang", "fa")
        db[uid].setdefault("pending_bet", None)
        db[uid].setdefault("win_streak", 0)
        db[uid].setdefault("force_lose", False)
    return db[uid]

def add_withdrawal(db, user_id, username, gross, tax, net):
    if "_withdrawals" not in db:
        db["_withdrawals"] = {}
    wid = f"{user_id}_{int(time.time())}"
    db["_withdrawals"][wid] = {
        "user_id": user_id,
        "username": username or "",
        "gross": gross,
        "tax": tax,
        "net": net,
        "status": "pending",
    }
    save_db(db)
    return wid

# ---------- ترجمه‌ها ----------
TEXTS = {
    "fa": {
        "welcome": "سلام! به ربات شرط‌بندی خوش آمدید.",
        "profile": "👤 پروفایل\n\n🆔 آیدی: {uid}\n💰 موجودی: {balance} ⭐️\n🌐 زبان: فارسی",
        "charge": "💳 شارژ موجودی",
        "charge_desc": "شارژ موجودی ربات با Telegram Stars",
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
    },
    "en": {
        "welcome": "Hello! Welcome to the betting bot.",
        "profile": "👤 Profile\n\n🆔 ID: {uid}\n💰 Balance: {balance} ⭐️\n🌐 Language: English",
        "charge": "💳 Top up balance",
        "charge_desc": "Top up bot balance with Telegram Stars",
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
    },
    "ru": {
        "welcome": "Здравствуйте! Добро пожаловать в бот ставок.",
        "profile": "👤 Профиль\n\n🆔 ID: {uid}\n💰 Баланс: {balance} ⭐️\n🌐 Язык: Русский",
        "charge": "💳 Пополнить баланс",
        "charge_desc": "Пополнение баланса бота через Telegram Stars",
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
    },
}

def t(user, key, **kwargs):
    lang = user.get("lang", "fa")
    text = TEXTS.get(lang, TEXTS["fa"]).get(key, key)
    return text.format(**kwargs) if kwargs else text

# ---------- کیبوردها ----------
def main_menu(user):
    kb = [
        [InlineKeyboardButton(t(user, "btn_games"), callback_data="games")],
        [InlineKeyboardButton(t(user, "btn_profile"), callback_data="profile"),
         InlineKeyboardButton(t(user, "btn_charge"), callback_data="charge")],
        [InlineKeyboardButton(t(user, "btn_withdraw"), callback_data="withdraw"),
         InlineKeyboardButton(t(user, "btn_lang"), callback_data="lang")],
    ]
    return InlineKeyboardMarkup(kb)

def back_kb(user, cb="main"):
    return InlineKeyboardMarkup([[InlineKeyboardButton(t(user, "back"), callback_data=cb)]])

def games_kb(user):
    return InlineKeyboardMarkup([
        [InlineKeyboardButton(t(user, "btn_football"), callback_data="game_football"),
         InlineKeyboardButton(t(user, "btn_basketball"), callback_data="game_basketball")],
        [InlineKeyboardButton(t(user, "btn_dice"), callback_data="game_dice")],
        [InlineKeyboardButton(t(user, "back"), callback_data="main")],
    ])

def lang_kb():
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("🇮🇷 فارسی", callback_data="setlang_fa"),
         InlineKeyboardButton("🇬🇧 English", callback_data="setlang_en")],
        [InlineKeyboardButton("🇷🇺 Русский", callback_data="setlang_ru")],
    ])

# ---------- دستور تستی /give ----------
async def give(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if ADMIN_ID == 0 or update.effective_user.id != ADMIN_ID:
        await update.message.reply_text("⛔ دسترسی ندارید.")
        return

    try:
        amount = float(context.args[0]) if context.args else 100.0
        if amount <= 0:
            raise ValueError
    except (ValueError, IndexError):
        await update.message.reply_text("عدد درست بده، مثلا: /give 100")
        return

    db = load_db()
    user = get_user(db, update.effective_user.id)
    user["balance"] = round(user["balance"] + amount, 2)
    save_db(db)

    await update.message.reply_text(
        f"✅ {fmt(amount)} ⭐️ اضافه شد.\n💰 موجودی جدید: {fmt(user['balance'])} ⭐️"
    )

# ---------- هندلرها ----------
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    db = load_db()
    user = get_user(db, update.effective_user.id)
    await update.message.reply_text(t(user, "welcome"), reply_markup=main_menu(user))

async def menu(update: Update, context: ContextTypes.DEFAULT_TYPE):
    db = load_db()
    user = get_user(db, update.effective_user.id)
    await update.message.reply_text(t(user, "welcome"), reply_markup=main_menu(user))

async def on_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    data = query.data

    db = load_db()

    # --- هندلر ادمین برای برداشت‌ها ---
    if data.startswith("adm_ok_") or data.startswith("adm_no_"):
        if ADMIN_ID == 0 or query.from_user.id != ADMIN_ID:
            await query.answer("⛔ فقط ادمین", show_alert=True)
            return

        action = "ok" if data.startswith("adm_ok_") else "no"
        wid = data.replace("adm_ok_", "").replace("adm_no_", "")

        withdrawals = db.get("_withdrawals", {})
        req = withdrawals.get(wid)

        if not req or req["status"] != "pending":
            await query.edit_message_text("⚠️ این درخواست قبلاً پردازش شده.")
            return

        target_id = req["user_id"]
        target_user = get_user(db, target_id)

        if action == "ok":
            req["status"] = "paid"
            save_db(db)
            await query.edit_message_text(
                (query.message.text or "") + "\n\n✅ توسط ادمین پرداخت شد."
            )
            try:
                await context.bot.send_message(
                    chat_id=target_id,
                    text=f"✅ درخواست برداشت شما پرداخت شد.\nمبلغ خالص: {fmt(req['net'])} ⭐️"
                )
            except Exception:
                pass
        else:
            target_user["balance"] = round(target_user["balance"] + req["gross"], 2)
            req["status"] = "rejected"
            save_db(db)
            await query.edit_message_text(
                (query.message.text or "") + "\n\n❌ توسط ادمین رد شد و موجودی برگشت."
            )
            try:
                await context.bot.send_message(
                    chat_id=target_id,
                    text=f"❌ درخواست برداشت شما رد شد.\n{fmt(req['gross'])} ⭐️ به موجودی‌تون برگشت."
                )
            except Exception:
                pass
        return

    # با هر کلیک روی دکمه، حالت انتظار شارژ لغو می‌شود
    context.user_data["await_topup"] = False

    user = get_user(db, query.from_user.id)

    if data == "main":
        context.user_data["await_amount"] = False
        await query.edit_message_text(t(user, "welcome"), reply_markup=main_menu(user))

    elif data == "profile":
        txt = t(user, "profile", uid=query.from_user.id, balance=fmt(user["balance"]))
        await query.edit_message_text(txt, reply_markup=back_kb(user))

    elif data == "lang":
        await query.edit_message_text(t(user, "lang_choose"), reply_markup=lang_kb())

    elif data.startswith("setlang_"):
        lang = data.split("_")[1]
        user["lang"] = lang
        save_db(db)
        await query.edit_message_text(t(user, "welcome"), reply_markup=main_menu(user))

    elif data == "games":
        context.user_data["await_amount"] = False
        await query.edit_message_text(t(user, "games"), reply_markup=games_kb(user))

    elif data == "charge":
        context.user_data["await_amount"] = False
        context.user_data["await_topup"] = True
        await query.edit_message_text(
            t(user, "enter_topup_amount"),
            reply_markup=back_kb(user)
        )

    elif data == "withdraw":
        if user["balance"] < 50:
            await query.edit_message_text(t(user, "withdraw_low"), reply_markup=back_kb(user))
        else:
            gross = round(user["balance"], 2)
            tax = round(gross * 0.1, 2)
            net = round(gross - tax, 2)
            user["balance"] = 0
            save_db(db)

            wid = add_withdrawal(
                db, query.from_user.id, query.from_user.username,
                gross, tax, net
            )

            await query.edit_message_text(
                t(user, "withdraw_ok", gross=fmt(gross), tax=fmt(tax), net=fmt(net)),
                reply_markup=back_kb(user)
            )

            if ADMIN_ID:
                admin_text = (
                    "🔔 <b>درخواست برداشت جدید</b>\n\n"
                    f"🆔 آیدی کاربر: <code>{query.from_user.id}</code>\n"
                    f"👤 یوزرنیم: @{query.from_user.username or 'ندارد'}\n"
                    f"💰 ناخالص: {fmt(gross)} ⭐️\n"
                    f"🧾 مالیات ۱۰٪: {fmt(tax)} ⭐️\n"
                    f"✅ خالص قابل پرداخت: {fmt(net)} ⭐️\n"
                    f"🆔 شناسه درخواست: <code>{wid}</code>"
                )
                admin_kb = InlineKeyboardMarkup([
                    [InlineKeyboardButton("✅ پرداخت شد", callback_data=f"adm_ok_{wid}"),
                     InlineKeyboardButton("❌ رد و برگشت", callback_data=f"adm_no_{wid}")]
                ])
                try:
                    await context.bot.send_message(
                        chat_id=ADMIN_ID,
                        text=admin_text,
                        reply_markup=admin_kb,
                        parse_mode="HTML"
                    )
                except Exception:
                    pass

    elif data == "game_football":
        context.user_data["await_amount"] = False
        await query.edit_message_text(t(user, "football"), reply_markup=InlineKeyboardMarkup([
            [InlineKeyboardButton(t(user, "goal"), callback_data="bet_fb_goal"),
             InlineKeyboardButton(t(user, "out"), callback_data="bet_fb_out")],
            [InlineKeyboardButton(t(user, "back"), callback_data="games")],
        ]))

    elif data == "game_basketball":
        context.user_data["await_amount"] = False
        await query.edit_message_text(t(user, "basketball"), reply_markup=InlineKeyboardMarkup([
            [InlineKeyboardButton(t(user, "goal"), callback_data="bet_bb_goal"),
             InlineKeyboardButton(t(user, "out"), callback_data="bet_bb_out")],
            [InlineKeyboardButton(t(user, "back"), callback_data="games")],
        ]))

    elif data == "game_dice":
        context.user_data["await_amount"] = False
        await query.edit_message_text(t(user, "dice"), reply_markup=InlineKeyboardMarkup([
            [InlineKeyboardButton(t(user, "exact"), callback_data="bet_dice_exact")],
            [InlineKeyboardButton(t(user, "odd_even"), callback_data="bet_dice_oe")],
            [InlineKeyboardButton(t(user, "back"), callback_data="games")],
        ]))

    elif data.startswith("bet_"):
        user["pending_bet"] = data
        save_db(db)
        context.user_data["await_amount"] = False

        if data.endswith("exact"):
            kb = [[InlineKeyboardButton(str(i), callback_data=f"dice_num_{i}") for i in range(1, 7)]]
            kb.append([InlineKeyboardButton(t(user, "back"), callback_data="game_dice")])
            await query.edit_message_text(t(user, "choose_num"), reply_markup=InlineKeyboardMarkup(kb))
        elif data.endswith("oe"):
            await query.edit_message_text(t(user, "choose_oe"), reply_markup=InlineKeyboardMarkup([
                [InlineKeyboardButton(t(user, "odd"), callback_data="dice_oe_odd"),
                 InlineKeyboardButton(t(user, "even"), callback_data="dice_oe_even")],
                [InlineKeyboardButton(t(user, "back"), callback_data="game_dice")],
            ]))
        else:
            context.user_data["await_amount"] = True
            await query.message.reply_text(t(user, "choose_amount"))

    elif data.startswith("dice_num_"):
        num = int(data.split("_")[-1])
        user["pending_bet"] = f"dice_exact_{num}"
        save_db(db)
        context.user_data["await_amount"] = True
        await query.message.reply_text(t(user, "choose_amount"))

    elif data.startswith("dice_oe_"):
        choice = data.split("_")[-1]
        user["pending_bet"] = f"dice_oe_{choice}"
        save_db(db)
        context.user_data["await_amount"] = True
        await query.message.reply_text(t(user, "choose_amount"))

# ---------- پردازش پیام‌ها ----------
def parse_choice(user, bet):
    if bet.startswith("bet_fb_"):
        c = bet.split("_")[-1]
        return "football", c, 1.6, t(user, "res_goal" if c == "goal" else "res_out")
    if bet.startswith("bet_bb_"):
        c = bet.split("_")[-1]
        return "basketball", c, 1.6, t(user, "res_goal" if c == "goal" else "res_out")
    if bet.startswith("dice_exact_"):
        n = bet.split("_")[-1]
        return "dice_exact", n, 4.0, t(user, "res_num", n=n)
    if bet.startswith("dice_oe_"):
        c = bet.split("_")[-1]
        return "dice_oe", c, 1.6, t(user, "res_odd" if c == "odd" else "res_even")
    return None, None, 1.0, ""

async def on_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    db = load_db()
    user = get_user(db, update.effective_user.id)

    # --- حالت ورود مبلغ دلخواه شارژ موجودی ---
    if context.user_data.get("await_topup"):
        raw = update.message.text.strip().replace(",", "")
        try:
            amount = int(raw)
            if amount < 1 or amount > 10000:
                raise ValueError
        except ValueError:
            await update.message.reply_text(
                t(user, "invalid_topup"),
                reply_markup=back_kb(user)
            )
            return

        context.user_data["await_topup"] = False

        await context.bot.send_invoice(
            chat_id=update.effective_chat.id,
            title=f"{amount} Stars",
            description=t(user, "charge_desc"),
            payload=f"topup_{amount}",
            provider_token="",
            currency="XTR",
            prices=[LabeledPrice(label="Stars", amount=amount)],
        )
        return

    # --- حالت ورود مبلغ شرط ---
    if not context.user_data.get("await_amount"):
        return

    try:
        amount = round(float(update.message.text.strip().replace(",", ".")), 2)
        if amount <= 0:
            raise ValueError
    except ValueError:
        await update.message.reply_text(t(user, "invalid"))
        return

    if user["balance"] < amount:
        await update.message.reply_text(t(user, "not_enough"))
        context.user_data["await_amount"] = False
        return

    bet = user.get("pending_bet")
    if not bet:
        return

    context.user_data["await_amount"] = False
    user["pending_bet"] = None

    game, choice_key, multiplier, choice_label = parse_choice(user, bet)
    if not game:
        return

    # کسر مبلغ شرط
    user["balance"] = round(user["balance"] - amount, 2)

    # ارسال ایموجی واقعی
    if game == "football":
        msg = await context.bot.send_dice(chat_id=update.effective_chat.id, emoji="⚽")
        val = msg.dice.value
        result = "goal" if val >= 4 else "out"

    elif game == "basketball":
        msg = await context.bot.send_dice(chat_id=update.effective_chat.id, emoji="🏀")
        val = msg.dice.value
        result = "goal" if val >= 4 else "out"

    elif game == "dice_exact":
        msg = await context.bot.send_dice(chat_id=update.effective_chat.id, emoji="🎲")
        val = msg.dice.value
        result = str(val)

    elif game == "dice_oe":
        msg = await context.bot.send_dice(chat_id=update.effective_chat.id, emoji="🎲")
        val = msg.dice.value
        result = "odd" if val % 2 == 1 else "even"

    else:
        return

    win = (choice_key == result)
    potential = round(amount * multiplier, 2)

    # --- محدودیت حداکثر ۲ برد متوالی ---
    if user.get("force_lose"):
        win = False
        user["force_lose"] = False
        user["win_streak"] = 0
    else:
        if win:
            user["win_streak"] = user.get("win_streak", 0) + 1
            if user["win_streak"] >= 2:
                user["force_lose"] = True
        else:
            user["win_streak"] = 0

    if win:
        profit = potential
        user["balance"] = round(user["balance"] + profit, 2)
        text = t(user, "win_msg", profit=fmt(profit), choice=choice_label,
                 bet=fmt(amount), balance=fmt(user["balance"]))
    else:
        text = t(user, "lose_msg", potential=fmt(potential), choice=choice_label,
                 bet=fmt(amount), balance=fmt(user["balance"]))

    save_db(db)
    await update.message.reply_text(text, reply_markup=main_menu(user))

# ---------- پرداخت Stars ----------
async def precheckout(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.pre_checkout_query.answer(ok=True)

async def successful_payment(update: Update, context: ContextTypes.DEFAULT_TYPE):
    db = load_db()
    user = get_user(db, update.effective_user.id)
    payload = update.message.successful_payment.invoice_payload
    amount = int(payload.split("_")[-1])
    user["balance"] = round(user["balance"] + amount, 2)
    save_db(db)
    await update.message.reply_text(
        t(user, "pay_success", amount=fmt(amount)),
        reply_markup=main_menu(user)
    )

def main():
    app = Application.builder().token(TOKEN).build()

    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("menu", menu))
    app.add_handler(CommandHandler("give", give))
    app.add_handler(CallbackQueryHandler(on_callback))
    app.add_handler(PreCheckoutQueryHandler(precheckout))
    app.add_handler(MessageHandler(filters.SUCCESSFUL_PAYMENT, successful_payment))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, on_message))

    print("ربات روشن شد...")
    app.run_polling()

if __name__ == "__main__":
    main()
