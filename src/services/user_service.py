from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from src.repositories.user_repository import UserRepository
from src.models.user import User
from src.models.wallet import Wallet

class UserService:
    def __init__(self, db: Session) -> None:
        self.db = db
        self.users = UserRepository(db)
    def register_user(self, tg_id: int, tg_uasername: str) -> User:
        user = self.users.get_user_by_tg_id(tg_id)
        if user != None:
            raise ValueError("Attempting to register user with existing telegram id")
        try:
            result = self.users.create_user(tg_id=tg_id, tg_username=tg_uasername)
            if not result is None:
                self.db.commit()
                self.db.refresh(result)
                return result
            else:
                self.db.rollback()
                raise ValueError("could not create user with this tg_id")
        except SQLAlchemyError:
            self.db.rollback()
            raise
    def user_payment(self, user_id: int, delta: int) -> Wallet:
        if delta == 0:
            raise ValueError("trying to make payment of 0")
        try:
            result = self.users.update_wallet_by_user_id(user_id=user_id, delta=delta)
            self.db.commit()
            self.db.refresh(result)
            return result
        except SQLAlchemyError:
            self.db.rollback()
            raise
    def ban_user(self, user_id: int) -> User:
        result = self.users.ban_user(user_id)
        if result is None:
            self.db.rollback()
            raise ValueError("Trying to ban non existing user")

        self.db.commit()
        return result
    def get_money_leaderboard_with_bonuses(self):
        return self.users.get_money_leaderboard_with_bonuses()
    def check_admin_rights(self, tg_id: int) -> bool | None:
        return self.users.get_admin_rights_by_tg_id(tg_id)
    def set_admin_rights(self, tg_id: int, value: bool) -> bool:
        if self.users.set_admin_rights_by_tg_id(tg_id, value):
            self.db.commit()
            return True
        else:
            self.db.rollback()
            return False
