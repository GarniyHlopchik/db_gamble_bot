from telebot import types
from src.instance import bot
from sqlalchemy.orm import Session
from src.services.user_service import UserService
from src.core.db import SessionLocal
from telebot import util
from src.core.config import settings

@bot.message_handler(commands=["sudo"])
def handle_sudo(message: types.Message):
    user_id = message.from_user.id
    with SessionLocal() as db:
        svc = UserService(db)
        is_sudo = svc.check_admin_rights(user_id)
        if is_sudo is None:
            bot.reply_to(
                message,
                "<b>Спроба отримання прав SUDO: невдача</b>\n"
                "Імовірно, ви не є зареєстровані. Спробуйте спочатку /start"
            )
        else:
            if is_sudo:
                bot.reply_to(
                    message,
                    "<b>Спроба отримання прав SUDO: невдача</b>\n"
                    "Ви вже маєте права SUDO"
                )
            else:
                arg = util.extract_arguments(message.text)
                if arg == settings.tg_admin_pwd:
                    svc.set_admin_rights(user_id,True)
                    bot.reply_to(
                        message,
                        "<b>Спроба отримання прав SUDO: успіх!</b>\n"
                        "Ви тепер маєте доступ до адмін команд"
                    )
                else:
                    bot.reply_to(
                        message,
                        "<b>Спроба отримання прав SUDO: невдача</b>\n"
                        "Неправильний пароль"
                    )
@bot.message_handler(commands=["exit"])
def handle_exit(message: types.Message):
    user_id = message.from_user.id
    with SessionLocal() as db:
        svc = UserService(db)
        result = svc.set_admin_rights(user_id, False)
        if result:
            bot.reply_to(
                message,
                "<b>скидання прав SUDO: успіх</b>\n"
            )
        else:
            bot.reply_to(
                message,
                "<b>скидання прав SUDO: невдача</b>\n"
            )

@bot.message_handler(commands=["start"])
def handle_start(message: types.Message):
    user_id = message.from_user.id
    user_name = message.from_user.username or "Гравець"
    with SessionLocal() as db:
        svc = UserService(db)
        result = svc.users.get_user_by_tg_id(user_id)
        if result is None:
            svc.register_user(user_id, user_name)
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
