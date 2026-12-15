from telebot import types
from src.instance import bot
from sqlalchemy.orm import Session
from src.services.user_service import UserService
from src.services.game_service import GameService
from src.core.db import SessionLocal
from telebot import util
from src.core.config import settings
from decimal import Decimal
import random
from typing import List
from src.models.bets import Bet

@bot.message_handler(commands=["newgamerule"])
def handle_new_game_rule(message: types.Message):
    user_id = message.from_user.id
    with SessionLocal() as db:
        svc = UserService(db)
        is_sudo = svc.check_admin_rights(user_id)
        if is_sudo is None or not is_sudo:
            bot.reply_to(
                message,
                "<b>Спроба створення нової гри: невдача</b>\n"
                "Перевірте наявність прав sudo"
            )
            return

        args = util.extract_arguments(message.text).split()

        err = False
        if(len(args) < 6):
            err = True
        else:
            if len(args[0]) > 100 or len(args[1]) > 512 or int(args[2]) < 0 or int(args[3]) < 0 or int(args[4]) < int(args[3]) or Decimal(args[5]) < 0.0:
                err = True
        if err:
            bot.reply_to(
                message,
                "<b>Спроба створення нової гри: невдача</b>\n"
                "Перевірте форматування аргументів: \n"
                "/newgamerule (назва) (опис) (число) (мін ставка) (макс ставка) (коеф)"
            )
        else:
            game_svc = GameService(db)
            game_svc.create_game_rule(args[0], args[1], int(args[2]), int(args[3]), int(args[4]), Decimal(args[5]))
            bot.reply_to(
                message,
                "<b>Спроба створення нової гри: успіх</b>\n"
            )

@bot.message_handler(commands=["listgames"])
def handle_list_games(message: types.Message):
    with SessionLocal() as db:
        svc = GameService(db)
        games = svc.get_game_rules()

        markup = types.InlineKeyboardMarkup(row_width=1)
        buttons = [
            types.InlineKeyboardButton(text=game.name, callback_data=f"gm_{game.id}")
            for game in games
        ]
        markup.add(*buttons)

        bot.reply_to(
            message,
            "<b>Маємо на вибір такі ігри: </b>\n",
            parse_mode="HTML",
            reply_markup=markup,
        )
@bot.callback_query_handler(func=lambda call: call.data.startswith("gm_"))
def handle_game_selection(call: types.CallbackQuery):
    # Дістаємо id з рядка "gm_123" (відрізаємо перші 3 символи "gm_")
    game_id = int(call.data.split("_", 1)[1])

    # Прибираємо стан "завантаження" (годинничок) з натиснутої кнопки в Telegram
    bot.answer_callback_query(call.id)

    with SessionLocal() as db:
        svc = GameService(db)
        msg = call.message
        rules = svc.get_game_rule_by_id(game_id)
        if rules is None:
            return
        game = svc.create_game(game_id)

        markup = types.InlineKeyboardMarkup()
        markup.row(
            types.InlineKeyboardButton(text="Граємо!", callback_data=f"pl_{game.id}")
        )

        # Генеруємо 5 рівномірно розподілених цілих значень від min_stake до max_stake
        min_s = int(rules.min_stake)
        max_s = int(rules.max_stake)
        stakes = sorted({
            round(min_s + i * (max_s - min_s) / 4) for i in range(5)
        })

        stake_buttons = [
            types.InlineKeyboardButton(
                text=str(amount), callback_data=f"st_{game.id}_{amount}"
            )
            for amount in stakes
        ]
        markup.row(*stake_buttons)

        if not isinstance(msg, types.Message):
            return
        bot.reply_to(
            msg,
            "<b>Стартуємо гру: </b>\n"
            f"<b>Назва: </b> {rules.name}\n"
            f"<b>Опис: </b> {rules.description}\n"
            f"<b>Варіантів: </b> {rules.gen_number}\n"
            f"<b>Ставки: </b> {rules.min_stake} - {rules.max_stake}\n"
            f"<b>Множник: </b> {rules.multiplier}\n",
            parse_mode="HTML",
            reply_markup=markup,
        )
@bot.callback_query_handler(func=lambda call: call.data.startswith("pl_"))
def handle_game_play(call: types.CallbackQuery):
    game_id = int(call.data.split("_", 1)[1])

    # Прибираємо стан "завантаження" (годинничок) з натиснутої кнопки в Telegram
    bot.answer_callback_query(call.id)

    with SessionLocal() as db:
        svc = GameService(db)
        user_svc = UserService(db)
        msg = call.message
        if not isinstance(msg, types.Message):
            return
        game = svc.get_game_by_id(game_id)
        if game is None:
            return
        rules = svc.get_game_rule_by_id(game.rules_id)
        if rules is None:
            return
        # гембла відбувається тут!
        outcome = random.randint(1,rules.gen_number)
        game = svc.settle_game(game_id, outcome)

        bets = svc.get_bets_by_game_id(game_id)

        output = ""
        for b in bets:
            if outcome == 1:  # Replace with b.target / b.number if bets store user picks
                user = user_svc.users.get_user_by_id(b.user_id)
                if user is None:
                    continue
                win_amount = int(b.stake * rules.multiplier)
                user_svc.user_payment(user.id, win_amount)
                output += f"\n+{win_amount}"

        bot.reply_to(
            msg,
            f"<b>Результати гри: </b>\nВипало число: <b>{outcome}</b>{output}",
            parse_mode="HTML",
        )
@bot.callback_query_handler(func=lambda call: call.data.startswith("st_"))
def handle_stake_selection(call: types.CallbackQuery):
    # Розбираємо рядок формату "st_{game_id}_{amount}"
    _, game_id_str, amount_str = call.data.split("_", 2)
    game_id = int(game_id_str)
    amount = int(amount_str)
    user_id = call.from_user.id
    with SessionLocal() as db:
        user_svc = UserService(db)
        svc = GameService(db)
        user = user_svc.users.get_user_by_tg_id(user_id)
        if user is None:
            bot.reply_to(
                call.message,
                "Незареєстрований користувач не може робити ставки. /start"
            )
            return
        if user.wallet.amount < amount:
            bot.reply_to(
                call.message,
                "Ви надто бідний щоб зробити ставку :("
            )
            return
        user_svc.user_payment(user.id, -amount)
        svc.create_bet(game_id, user.id, amount, chosen_value=1)
        bot.reply_to(
            call.message,
            "Ставку прийнято"
        )
    bot.answer_callback_query(call.id)
