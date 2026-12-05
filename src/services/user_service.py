from sqlalchemy.orm import Session

from src.repositories.user_repository import UserRepository


class DuplicateEmailError(Exception):
    pass


class UserService:
    def __init__(self, db: Session) -> None:
        self.db = db
        self.users = UserRepository(db)
