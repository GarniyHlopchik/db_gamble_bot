from datetime import datetime, timezone
from html import escape
import logging

from sqlalchemy.exc import SQLAlchemyError
from telebot import types

from src.core.db import SessionLocal
from src.instance import bot
from src.services.bonus_service import BonusService
from src.services.user_service import UserService


logger = logging.getLogger(__name__)
PROMPTS = (
    "Введіть назву бонусу (до 100 символів). /cancel — скасувати.",
    "Введіть опис (до 300 символів), або - без опису.",
    "Введіть кількість монет (додатне ціле число).",
    "Введіть початок у форматі 2026-12-20T12:00+02:00 або зараз. "
    "Часовий зсув обов’язковий.",
    "Введіть завершення у форматі 2026-12-21T12:00+02:00. "
    "Часовий зсув обов’язковий.",
)
FIELDS = ("name", "description", "amount", "starts_at", "ends_at")
PAGE_SIZE = 10


def _parse_field(step, text, data):
    if step == 0:
        if not 1 <= len(text) <= 100:
            raise ValueError("Назва має містити від 1 до 100 символів.")
        return text
    if step == 1:
        if len(text) > 300:
            raise ValueError("Опис має містити до 300 символів.")
        return None if text == "-" else text
    if step == 2:
        if not text.isascii() or not text.isdecimal() or not 0 < int(text) <= 2**63 - 1:
            raise ValueError("Введіть цілу суму від 1 до 9223372036854775807.")
        return int(text)
    if step == 3 and text.lower() == "зараз":
        return datetime.now(timezone.utc)
    try:
        value = datetime.fromisoformat(text)
    except ValueError:
        raise ValueError("Некоректна дата. Приклад: 2026-12-20T12:00+02:00.") from None
    if value.tzinfo is None:
        raise ValueError("Укажіть часовий зсув, наприклад +02:00 або +03:00.")
    value = value.astimezone(timezone.utc)
    if step == 4 and (value <= data["starts_at"] or value <= datetime.now(timezone.utc)):
        raise ValueError("Завершення має бути пізніше початку та поточного часу.")
    return value


def _ask(chat_id, owner_id, step, data, thread_id=None):
    bot.send_message(chat_id, PROMPTS[step], message_thread_id=thread_id)
    bot.register_next_step_handler_by_chat_id(
        chat_id, _creation_step, owner_id, step, data,
        message_thread_id=thread_id, owner_id=owner_id,
    )


@bot.message_handler(commands=["newbonus"])
def handle_new_bonus(message: types.Message):
    with SessionLocal() as db:
        user = UserService(db).users.get_user_by_tg_id(message.from_user.id)
        if user is None or not user.sudo:
            bot.reply_to(message, "Для створення бонусів потрібні права **SUDO**.")
            return
    _ask(message.chat.id, message.from_user.id, 0, {}, message.message_thread_id)


def _creation_step(message, owner_id, step, data):
    if message.from_user is None or message.from_user.id != owner_id:
        bot.register_next_step_handler_by_chat_id(
            message.chat.id, _creation_step, owner_id, step, data,
            message_thread_id=message.message_thread_id, owner_id=owner_id,
        )
        return
    text = (message.text or "").strip()
    if text.split("@", 1)[0].lower() == "/cancel":
        bot.reply_to(message, "Створення скасовано.")
        return
    with SessionLocal() as db:
        user = UserService(db).users.get_user_by_tg_id(owner_id)
        if user is None or not user.sudo:
            bot.reply_to(message, "Створення скасовано: потрібні права **SUDO**.")
            return
        try:
            if message.text is None:
                raise ValueError("Надішліть текстове повідомлення.")
            data = {**data, FIELDS[step]: _parse_field(step, text, data)}
        except ValueError as exc:
            bot.reply_to(message, escape(str(exc)))
            _ask(message.chat.id, owner_id, step, data, message.message_thread_id)
            return
        if step < len(FIELDS) - 1:
            _ask(message.chat.id, owner_id, step + 1, data, message.message_thread_id)
            return
        try:
            bonus = BonusService(db).create_bonus(**data)
            response = f"«{escape(bonus.name)}» створено: {bonus.amount} монет."
        except (ValueError, SQLAlchemyError):
            logger.exception("Could not create bonus")
            response = "Не вдалося зберегти бонус. Почніть знову через /newbonus."
        bot.reply_to(message, response)


def _send_bonuses(chat_id, tg_id, page=0, thread_id=None):
    with SessionLocal() as db:
        user = UserService(db).users.get_user_by_tg_id(tg_id)
        if user is None:
            bot.send_message(chat_id, "Користувач має бути зареєстрований та не в бані.", message_thread_id=thread_id)
            return
        service = BonusService(db)
        bonuses = service.get_active_bonuses()
        if not bonuses:
            bot.send_message(chat_id, "Зараз немає активних бонусів.", message_thread_id=thread_id)
            return
        claimed = {bonus.id for bonus in service.get_user_bonuses(user.id)}
        page = min(max(page, 0), (len(bonuses) - 1) // PAGE_SIZE)
        markup = types.InlineKeyboardMarkup(row_width=1)
        for bonus in bonuses[page * PAGE_SIZE:(page + 1) * PAGE_SIZE]:
            label = "✅ " if bonus.id in claimed else "🎁 "
            markup.add(types.InlineKeyboardButton(
                f"{label}{bonus.name} — {bonus.amount} монет",
                callback_data=f"bonus_view:{bonus.id}",
            ))
        for target, label in ((page - 1, "⬅️"), (page + 1, "➡️")):
            if 0 <= target <= (len(bonuses) - 1) // PAGE_SIZE:
                markup.add(types.InlineKeyboardButton(label, callback_data=f"bonus_page:{target}"))
        bot.send_message(chat_id, "Оберіть бонус. ✅ — уже отримано.", reply_markup=markup, message_thread_id=thread_id)


@bot.message_handler(commands=["bonuses"])
def handle_bonuses(message: types.Message):
    _send_bonuses(message.chat.id, message.from_user.id, thread_id=message.message_thread_id)


@bot.callback_query_handler(func=lambda call: (call.data or "").startswith(
    ("bonus_view:", "bonus_claim:", "bonus_page:")
))
def handle_bonus_callback(call: types.CallbackQuery):
    if not isinstance(call.message, types.Message):
        bot.answer_callback_query(call.id, "Відкрийте /bonuses у чаті з ботом.")
        return
    try:
        action, raw_id = call.data.split(":", 1)
        bonus_id = int(raw_id)
        if bonus_id < 0:
            raise ValueError
    except (ValueError, AttributeError):
        bot.answer_callback_query(call.id, "Некоректна кнопка.")
        return
    bot.answer_callback_query(call.id)
    chat_id = call.message.chat.id
    thread_id = call.message.message_thread_id
    if action == "bonus_page":
        _send_bonuses(chat_id, call.from_user.id, bonus_id, thread_id)
        return
    with SessionLocal() as db:
        users = UserService(db)
        user = users.users.get_user_by_tg_id(call.from_user.id)
        if user is None:
            bot.send_message(chat_id, "Користувач має бути зареєстрований та не в бані.", message_thread_id=thread_id)
            return
        service = BonusService(db)
        bonus = next((b for b in service.get_active_bonuses() if b.id == bonus_id), None)
        if bonus is None:
            bot.send_message(chat_id, "Бонус недоступний.", message_thread_id=thread_id)
            return
        if service.bonuses.get_claim(user.id, bonus_id) is not None:
            bot.send_message(chat_id, "Знову отримати не можна.", message_thread_id=thread_id)
            return
        if action == "bonus_view":
            markup = types.InlineKeyboardMarkup()
            markup.add(types.InlineKeyboardButton(
                f"Отримати {bonus.amount} монет", callback_data=f"bonus_claim:{bonus.id}"
            ))
            bot.send_message(
                chat_id,
                f"🎁 <b>{escape(bonus.name)}</b>\n{escape(bonus.description or '')}\n"
                f"Винагорода: {bonus.amount} монет\n"
                f"Діє до: {bonus.ends_at.astimezone(timezone.utc):%d.%m.%Y %H:%M} UTC",
                reply_markup=markup,
                message_thread_id=thread_id,
            )
            return
        reward = bonus.amount
        try:
            service.claim_bonus(user.id, bonus_id)
        except ValueError:
            bot.send_message(chat_id, "Не вдалося отримати бонус.", message_thread_id=thread_id)
            return
        except SQLAlchemyError:
            logger.exception("Could not claim bonus")
            bot.send_message(chat_id, "Не вдалося отримати бонус. Спробуйте ще раз.", message_thread_id=thread_id)
            return
        balance = users.users.get_money_by_tg_id(call.from_user.id)
        bot.send_message(chat_id, f"✅ Отримано {reward} монет! Баланс: {balance} монет.", message_thread_id=thread_id)
