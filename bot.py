# Gg_bettor_botimport os
import logging
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import Application, CommandHandler, CallbackQueryHandler, ContextTypes
from telegram.constants import ChatMemberStatus

# ----------------- تنظیمات -----------------
BOT_TOKEN = os.getenv("BOT_TOKEN")  # توکن رو اینجا نذار، از محیط بگیر
CHANNEL_USERNAME = "gg_bettor"     # بدون @
CHANNEL_LINK = f"https://t.me/{CHANNEL_USERNAME}"

# ----------------- لاگ -----------------
logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO
)
logger = logging.getLogger(__name__)

# ----------------- بررسی عضویت -----------------
async def is_member(user_id: int, context: ContextTypes.DEFAULT_TYPE) -> bool:
    try:
        member = await context.bot.get_chat_member(chat_id=f"@{CHANNEL_USERNAME}", user_id=user_id)
        return member.status in [ChatMemberStatus.MEMBER, ChatMemberStatus.ADMINISTRATOR, ChatMemberStatus.OWNER]
    except Exception as e:
        logger.error(f"Error checking membership: {e}")
        return False

# ----------------- استارت -----------------
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user

    if not await is_member(user.id, context):
        keyboard = [
            [InlineKeyboardButton("📢 عضویت در کانال", url=CHANNEL_LINK)],
            [InlineKeyboardButton("✅ عضو شدم، بررسی کن", callback_data="check_join")]
        ]
        reply_markup = InlineKeyboardMarkup(keyboard)

        await update.message.reply_text(
            f"سلام {user.first_name} 👋\n\n"
            "برای استفاده از ربات، باید اول عضو کانال اصلی ما بشی:\n\n"
            f"👉 @{CHANNEL_USERNAME}\n\n"
            "بعد از عضویت روی دکمه «عضو شدم» بزن.",
            reply_markup=reply_markup
        )
        return

    # اگر عضو بود، منوی اصلی رو نشون بده
    await show_main_menu(update, context)

# ----------------- منوی اصلی -----------------
async def show_main_menu(update: Update, context: ContextTypes.DEFAULT_TYPE):
    keyboard = [
        [InlineKeyboardButton("📊 پیش‌بینی‌های امروز", callback_data="today_predictions")],
        [InlineKeyboardButton("ℹ️ درباره ربات", callback_data="about")],
        [InlineKeyboardButton("📢 کانال ما", url=CHANNEL_LINK)],
    ]
    reply_markup = InlineKeyboardMarkup(keyboard)

    text = (
        "به ربات رسمی **GG_BETTOR** خوش اومدی ⚽\n\n"
        "از منوی زیر یکی از گزینه‌ها رو انتخاب کن:"
    )

    if update.callback_query:
        await update.callback_query.edit_message_text(text, reply_markup=reply_markup, parse_mode="Markdown")
    else:
        await update.message.reply_text(text, reply_markup=reply_markup, parse_mode="Markdown")

# ----------------- بررسی عضویت با دکمه -----------------
async def check_join(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()

    user_id = query.from_user.id

    if await is_member(user_id, context):
        await query.edit_message_text("✅ عضویت شما تأیید شد!")
        await show_main_menu(update, context)
    else:
        keyboard = [
            [InlineKeyboardButton("📢 عضویت در کانال", url=CHANNEL_LINK)],
            [InlineKeyboardButton("✅ عضو شدم، بررسی کن", callback_data="check_join")]
        ]
        reply_markup = InlineKeyboardMarkup(keyboard)

        await query.edit_message_text(
            "❌ هنوز عضو کانال نشدی!\n\n"
            "لطفاً اول عضو شو و دوباره امتحان کن.",
            reply_markup=reply_markup
        )

# ----------------- دکمه‌های منو -----------------
async def button_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()

    data = query.data

    if data == "check_join":
        await check_join(update, context)

    elif data == "today_predictions":
        await query.edit_message_text(
            "📊 پیش‌بینی‌های امروز به زودی اینجا قرار می‌گیره...\n\n"
            "فعلاً برای دیدن پیش‌بینی‌ها به کانال مراجعه کن:\n"
            f"👉 @{CHANNEL_USERNAME}"
        )

    elif data == "about":
        await query.edit_message_text(
            "🤖 **درباره ربات**\n\n"
            "ربات رسمی کانال GG_BETTOR\n"
            "تحلیل و پیش‌بینی تخصصی فوتبال\n\n"
            f"کانال اصلی: @{CHANNEL_USERNAME}",
            parse_mode="Markdown"
        )

# ----------------- اجرای ربات -----------------
def main():
    if not BOT_TOKEN:
        print("❌ لطفاً توکن ربات را در متغیر محیطی BOT_TOKEN قرار دهید.")
        return

    app = Application.builder().token(BOT_TOKEN).build()

    app.add_handler(CommandHandler("start", start))
    app.add_handler(CallbackQueryHandler(button_handler))

    print("ربات با موفقیت روشن شد...")
    app.run_polling()

if __name__ == "__main__":
    main()
