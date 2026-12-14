import telebot
from src.core.config import settings

bot = telebot.TeleBot(settings.tg_token, parse_mode="HTML")
