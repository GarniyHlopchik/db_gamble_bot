import telebot
from telebot import types

# 1. Load environment
from src.core.config import settings
BOT_TOKEN = settings.tg_token

if not BOT_TOKEN:
    raise ValueError("BOT_TOKEN is missing. Set it in your .env file or environment.")


# 2. Initialize the bot
bot = telebot.TeleBot(BOT_TOKEN, parse_mode="HTML")


# 3. Command handlers
@bot.message_handler(commands=["start"])
def handle_start(message: types.Message):
    user_name: str
    if message.from_user is None:
        user_name = "друже"
    else:
        user_name = message.from_user.first_name

    # Example inline keyboard
    markup = types.InlineKeyboardMarkup(row_width=2)
    btn_help = types.InlineKeyboardButton("Help", callback_data="action_help")
    btn_about = types.InlineKeyboardButton("About", callback_data="action_about")
    markup.add(btn_help, btn_about)

    bot.send_message(
        message.chat.id,
        f"Привіт, <b>{user_name}</b>!\nВітаю на нашому боті гемблінгу!.",
        reply_markup=markup,
    )


@bot.message_handler(commands=["help"])
def handle_help(message: types.Message):
    help_text = (
        "<b>Available Commands:</b>\n"
        "/start - Initialize the bot\n"
        "/help - Show this help message"
    )
    bot.reply_to(message, help_text)


# 4. Inline button callback handler
@bot.callback_query_handler(func=lambda call: True)
def handle_callback(call: types.CallbackQuery):
    if call.data == "action_help":
        bot.answer_callback_query(call.id)
        bot.send_message(call.message.chat.id, "Send /help to see all commands.")
    elif call.data == "action_about":
        bot.answer_callback_query(call.id, "Built with pyTelegramBotAPI")


# 5. Fallback handler for regular text messages
@bot.message_handler(content_types=["text"])
def handle_text(message: types.Message):
    bot.reply_to(message, f"You said: <i>{message.text}</i>")


# 6. Entry point
if __name__ == "__main__":
    try:
        # infinity_polling automatically restarts on network hiccups
        bot.infinity_polling(timeout=10, long_polling_timeout=5)
    except KeyboardInterrupt:
        raise ValueError("Bot stopped manually.")
    except Exception as e:
        raise ValueError(f"Unexpected error: {e}")
