import os
import logging
import sqlite3
from datetime import datetime
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.constants import ChatMemberStatus
from telegram.ext import (
    Application, CommandHandler, CallbackQueryHandler, MessageHandler,
    ContextTypes, filters
)

# ---------- Configuration ----------
BOT_TOKEN = os.getenv("BOT_TOKEN", "").strip()
CHANNEL_USERNAME = "gg_bettor"  # public channel username, without @
CHANNEL_LINK = f"https://t.me/{CHANNEL_USERNAME}"
ADMIN_ID = int(os.getenv("ADMIN_ID", "0"))  # set this after using /myid
DB_PATH = os.getenv("DB_PATH", "gg_bettor.db")

logging.basicConfig(
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
    level=logging.INFO,
)
logger = logging.getLogger(__name__)


# ---------- Database ----------
def db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    with db() as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS predictions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                body TEXT NOT NULL,
                created_at TEXT NOT NULL
            )
        """)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS users (
                user_id INTEGER PRIMARY KEY,
                first_name TEXT,
                username TEXT,
                first_seen TEXT NOT NULL
            )
        """)


def remember_user(user):
    with db() as conn:
        conn.execute(
            """INSERT INTO users(user_id, first_name, username, first_seen)
               VALUES (?, ?, ?, ?)
               ON CONFLICT(user_id) DO UPDATE SET
                 first_name=excluded.first_name,
                 username=excluded.username""",
            (user.id, user.first_name or "", user.username or "",
             datetime.utcnow().isoformat(timespec="seconds")),
        )


def add_prediction(body):
    with db() as conn:
        cur = conn.execute(
            "INSERT INTO predictions(body, created_at) VALUES (?, ?)",
            (body, datetime.utcnow().isoformat(timespec="seconds")),
        )
        return cur.lastrowid


def get_predictions(limit=10):
    with db() as conn:
        return conn.execute(
            "SELECT id, body, created_at FROM predictions ORDER BY id DESC LIMIT ?",
            (limit,),
        ).fetchall()


def get_prediction(prediction_id):
    with db() as conn:
        return conn.execute(
            "SELECT id, body FROM predictions WHERE id = ?", (prediction_id,)
        ).fetchone()


def delete_prediction(prediction_id):
    with db() as conn:
        cur = conn.execute("DELETE FROM predictions WHERE id = ?", (prediction_id,))
        return cur.rowcount > 0


def count_users():
    with db() as conn:
        return conn.execute("SELECT COUNT(*) FROM users").fetchone()[0]


# ---------- Membership and access control ----------
async def is_channel_member(user_id: int, context: ContextTypes.DEFAULT_TYPE) -> bool:
    try:
        member = await context.bot.get_chat_member(
            chat_id=f"@{CHANNEL_USERNAME}", user_id=user_id
        )
        return member.status in (
            ChatMemberStatus.MEMBER,
            ChatMemberStatus.ADMINISTRATOR,
            ChatMemberStatus.OWNER,
        )
    except Exception:
        logger.exception("Could not check membership for user %s", user_id)
        return False


def join_keyboard():
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("📢 عضویت در کانال", url=CHANNEL_LINK)],
        [InlineKeyboardButton("✅ عضو شدم؛ بررسی کن", callback_data="check_join")],
    ])


def main_keyboard():
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("⚽ پیش‌بینی‌های ویژه", callback_data="predictions")],
        [InlineKeyboardButton("ℹ️ درباره ربات", callback_data="about")],
        [InlineKeyboardButton("📢 کانال ما", url=CHANNEL_LINK)],
    ])


async def require_membership(update: Update, context: ContextTypes.DEFAULT_TYPE) -> bool:
    user = update.effective_user
    if not user:
        return False
    if not await is_channel_member(user.id, context):
        text = (
            "برای دسترسی به محتوای اختصاصی GG Bettor ابتدا عضو کانال شوید.\n\n"
            f"کانال: @{CHANNEL_USERNAME}\n"
            "پس از عضویت، دکمه بررسی عضویت را بزنید."
        )
        if update.callback_query:
            await update.callback_query.answer()
            await update.callback_query.message.reply_text(text, reply_markup=join_keyboard())
        elif update.effective_message:
            await update.effective_message.reply_text(text, reply_markup=join_keyboard())
        return False
    return True


# ---------- User commands ----------
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    remember_user(user)
    if not await require_membership(update, context):
        return
    await update.effective_message.reply_text(
        f"سلام {user.first_name or 'دوست عزیز'} 👋\n\n"
        "به ربات رسمی GG Bettor خوش آمدی.\n"
        "برای دیدن محتوای اختصاصی یکی از گزینه‌های زیر را انتخاب کن:",
        reply_markup=main_keyboard(),
    )


async def myid(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.effective_message.reply_text(
        f"شناسه عددی تلگرام شما:\n{update.effective_user.id}\n\n"
        "این عدد را فقط برای تنظیم مدیر ربات لازم داریم؛ توکن ربات را برای کسی نفرست."
    )


async def check_join(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    if await is_channel_member(query.from_user.id, context):
        remember_user(query.from_user)
        await query.edit_message_text(
            "✅ عضویت شما تأیید شد.\nبرای ادامه /start را بزنید."
        )
    else:
        await query.edit_message_text(
            "❌ هنوز عضویت شما در کانال تأیید نشده است.\n"
            "ابتدا عضو کانال شوید و دوباره بررسی کنید.",
            reply_markup=join_keyboard(),
        )


# ---------- Admin panel ----------
def is_admin(user_id: int) -> bool:
    return ADMIN_ID != 0 and user_id == ADMIN_ID


def admin_keyboard():
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("➕ افزودن پیش‌بینی", callback_data="admin_add")],
        [InlineKeyboardButton("📋 فهرست / حذف پیش‌بینی‌ها", callback_data="admin_list")],
        [InlineKeyboardButton("📊 تعداد کاربران", callback_data="admin_stats")],
    ])


async def admin(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_admin(update.effective_user.id):
        await update.effective_message.reply_text("⛔ دسترسی مدیر ندارید.")
        return
    await update.effective_message.reply_text("پنل مدیریت GG Bettor:", reply_markup=admin_keyboard())


async def admin_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    if not is_admin(query.from_user.id):
        await query.edit_message_text("⛔ دسترسی مدیر ندارید.")
        return

    if query.data == "admin_add":
        context.user_data["waiting_for_prediction"] = True
        await query.edit_message_text(
            "متن پیش‌بینی را در یک پیام بفرست.\n"
            "برای لغو، /cancel را بزن."
        )
    elif query.data == "admin_list":
        rows = get_predictions(10)
        if not rows:
            await query.edit_message_text("هنوز پیش‌بینی‌ای ثبت نشده.", reply_markup=admin_keyboard())
            return
        buttons = [
            [InlineKeyboardButton(f"🗑 حذف مورد #{row['id']}", callback_data=f"admin_del:{row['id']}")]
            for row in rows
        ]
        buttons.append([InlineKeyboardButton("↩️ بازگشت", callback_data="admin_home")])
        message = "آخرین پیش‌بینی‌ها:\n\n" + "\n\n".join(
            f"#{r['id']} — {r['body'][:100]}" for r in rows
        )
        await query.edit_message_text(message, reply_markup=InlineKeyboardMarkup(buttons))
    elif query.data.startswith("admin_del:"):
        prediction_id = int(query.data.split(":", 1)[1])
        deleted = delete_prediction(prediction_id)
        await query.edit_message_text(
            "✅ پیش‌بینی حذف شد." if deleted else "این پیش‌بینی پیدا نشد.",
            reply_markup=admin_keyboard(),
        )
    elif query.data == "admin_stats":
        await query.edit_message_text(
            f"👥 تعداد کاربران ثبت‌شده: {count_users()}",
            reply_markup=admin_keyboard(),
        )
    elif query.data == "admin_home":
        await query.edit_message_text("پنل مدیریت GG Bettor:", reply_markup=admin_keyboard())


async def receive_admin_text(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_admin(update.effective_user.id):
        return
    if not context.user_data.get("waiting_for_prediction"):
        return
    body = (update.effective_message.text or "").strip()
    if not body:
        await update.effective_message.reply_text("لطفاً متن را به صورت پیام متنی بفرست.")
        return
    prediction_id = add_prediction(body)
    context.user_data["waiting_for_prediction"] = False
    await update.effective_message.reply_text(
        f"✅ پیش‌بینی با شماره #{prediction_id} ذخیره شد.\n"
        "کاربران عضو کانال می‌توانند آن را از منوی ربات ببینند.",
        reply_markup=admin_keyboard(),
    )


async def cancel(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data["waiting_for_prediction"] = False
    await update.effective_message.reply_text("عملیات لغو شد.")


# ---------- Main menu callbacks ----------
async def user_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    if query.data == "check_join":
        await check_join(update, context)
        return

    if query.data.startswith("admin_"):
        await admin_callback(update, context)
        return

    if not await require_membership(update, context):
        return

    await query.answer()
    if query.data == "predictions":
        rows = get_predictions(10)
        if not rows:
            text = "هنوز پیش‌بینی ویژه‌ای منتشر نشده است. بعداً دوباره سر بزنید."
        else:
            text = "⚽ آخرین پیش‌بینی‌های ویژه GG Bettor:\n\n" + "\n\n──────────\n\n".join(
                row["body"] for row in rows
            )
        await query.edit_message_text(text, reply_markup=main_keyboard())
    elif query.data == "about":
        await query.edit_message_text(
            "🤖 ربات رسمی کانال GG Bettor\n"
            "تحلیل‌ها و پیش‌بینی‌های فوتبالی.\n\n"
            "پیش‌بینی‌ها احتمالی‌اند و نتیجه یا سودی را تضمین نمی‌کنند.",
            reply_markup=main_keyboard(),
        )


async def error_handler(update: object, context: ContextTypes.DEFAULT_TYPE):
    logger.exception("Unhandled exception", exc_info=context.error)


def main():
    if not BOT_TOKEN:
        raise RuntimeError("متغیر محیطی BOT_TOKEN تنظیم نشده است.")
    init_db()
    app = Application.builder().token(BOT_TOKEN).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("myid", myid))
    app.add_handler(CommandHandler("admin", admin))
    app.add_handler(CommandHandler("cancel", cancel))
    app.add_handler(CallbackQueryHandler(user_callback))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, receive_admin_text))
    app.add_error_handler(error_handler)
    logger.info("GG Bettor bot is starting...")
    app.run_polling()


if __name__ == "__main__":
    main()
