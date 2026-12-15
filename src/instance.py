from src.core.config import settings
from src.topic_bot import TopicBot

bot = TopicBot(
    settings.tg_token,
    parse_mode="HTML",
)
