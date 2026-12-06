from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from src.repositories.user_repository import UserRepository
from src.models.user import User

class UserService:
    def __init__(self, db: Session) -> None:
        self.db = db
        self.users = UserRepository(db)
    def register_user(self, tg_id: int) -> User | None:
        try:
            result = self.users.create_user(tg_id=tg_id)
            if not result is None:
                self.db.commit()
                self.db.refresh(result)
                return result
            else:
                self.db.rollback()
                return None
        except SQLAlchemyError:
            self.db.rollback()
            raise
