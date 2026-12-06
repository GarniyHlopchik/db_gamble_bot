from sqlalchemy import select
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError, SQLAlchemyError

from src.models.user import User
from src.models.wallet import Wallet


class UserRepository:
    def __init__(self, db: Session) -> None:
        self.db = db
    def create_user(self, tg_id: int) -> User | None:
        user = User(tg_id=tg_id)
        wallet = Wallet(user=user)
        try:
            self.db.add_all([user, wallet])
            self.db.flush()
            self.db.refresh(user)
            return user
        except IntegrityError:
            self.db.rollback()
            # Likely duplicate tg_id or missing required constraint                return None
        except SQLAlchemyError:
            self.db.rollback()
            raise
