from telebot import types
from src.instance import bot
from sqlalchemy.orm import Session
from src.services.user_service import UserService
from src.core.db import SessionLocal

@bot.message_handler(commands=["start"])
def handle_start(message: types.Message):
    user_id = message.from_user.id
    user_name = message.from_user.first_name or "Гравець"
    with SessionLocal() as db:
        svc = UserService(db)
        result = svc.users.get_user_by_tg_id(user_id)
        if result is None:
            svc.register_user(user_id)
            bot.reply_to(
                message,
                f"<b>{user_name}, вітаємо вас на нашому ігровому боті!</b>\n"
                "Ваш акаунт було успішно зареєстровано!"
            )
        else:
            bot.reply_to(
                message,
                f"<b>{user_name}, вітаємо вас на нашому ігровому боті!</b>\n"
                "Схоже, ви тут вже не вперше!"
            )


@bot.message_handler(commands=["wallet"])
def handle_wallet(message: types.Message):
    user_id = message.from_user.id
    user_name = message.from_user.first_name or "Гравець"
    with SessionLocal() as db:
        svc = UserService(db)
        balance = svc.users.get_money_by_tg_id(user_id)
        if balance is None:
            bot.reply_to(
                message,
                f"💳 <b>{user_name}'s Wallet</b>\n"
                "Не знайдено! Переконайтеся, що спочатку ввели /start"
            )


        bot.reply_to(
            message,
            f"💳 <b>{user_name}'s Wallet</b>\n"
            f"Баланс: <code>{balance}</code> монет",
        )
