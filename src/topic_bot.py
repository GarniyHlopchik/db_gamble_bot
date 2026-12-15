"""Keep replies and multi-step conversations in their originating topic."""

import telebot


class TopicBot(telebot.TeleBot):
    def reply_to(self, message, text, **kwargs):
        kwargs.setdefault("message_thread_id", message.message_thread_id)
        return super().reply_to(message, text, **kwargs)

    def register_next_step_handler_by_chat_id(
        self, chat_id, callback, *args, message_thread_id=None, owner_id=None, **kwargs
    ):
        key = (chat_id, message_thread_id, owner_id) if owner_id is not None else chat_id
        super().register_next_step_handler_by_chat_id(key, callback, *args, **kwargs)

    def _notify_next_handlers(self, new_messages):
        remaining = []
        for message in new_messages:
            owner_id = message.from_user.id if message.from_user else None
            key = (message.chat.id, message.message_thread_id, owner_id)
            handlers = self.next_step_backend.get_handlers(key)
            if not handlers:
                handlers = self.next_step_backend.get_handlers(message.chat.id)
            if handlers:
                for handler in handlers:
                    self._exec_task(
                        handler["callback"], message, *handler["args"], **handler["kwargs"]
                    )
            else:
                remaining.append(message)
        new_messages[:] = remaining
