from collections.abc import Sequence

from sqlalchemy import select, func, update
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from datetime import datetime, timezone
from src.models.user import User
from src.models.wallet import Wallet
from src.models.user_bonus_claim import UserBonusClaim


class UserRepository:
    def __init__(self, db: Session) -> None:
        self.db = db
    def get_admin_rights_by_tg_id(self,tg_id: int) -> bool | None:
        stmt = select(User.sudo).where(User.tg_id == tg_id)
        return self.db.scalar(stmt)
    def set_admin_rights_by_tg_id(self, tg_id: int, value: bool) -> bool:
        user = self.get_user_by_tg_id_for_update(tg_id)
        if user is None:
            return False
        user.sudo = value
        self.db.flush()
        return True
    def create_user(self, tg_id: int, tg_username: str) -> User | None:
        user = User(tg_id=tg_id, username=tg_username)
        wallet = Wallet(user=user)
        try:
            self.db.add_all([user, wallet])
            self.db.flush()
            self.db.refresh(user)
            return user
        except IntegrityError:
            self.db.rollback()
            # Likely duplicate tg_id or missing required constraint
            return None
        except SQLAlchemyError:
            self.db.rollback()
            raise
    def get_user_by_tg_id(self, tg_id: int) -> User | None:
        stmt = select(User).where(User.tg_id == tg_id, User.banned_at.is_(None))
        return self.db.scalar(stmt)
    def get_user_by_tg_id_for_update(self, tg_id: int) -> User | None:
        stmt = select(User).where(User.tg_id == tg_id, User.banned_at.is_(None)).with_for_update()
        return self.db.scalar(stmt)
    def get_user_by_id(self, id: int) -> User | None:
        stmt = select(User).where(User.id == id, User.banned_at.is_(None))
        return self.db.scalar(stmt)
    def get_money_by_tg_id(self, tg_id: int) -> int | None:
        stmt = (
            select(Wallet.amount)
            .select_from(User)
            .join(Wallet, User.id == Wallet.user_id)
            .where(User.tg_id == tg_id, User.banned_at.is_(None))
        )
        return self.db.scalar(stmt)
    def get_money_by_id(self, id: int) -> int | None:
        stmt = (
            select(Wallet.amount)
            .select_from(User)
            .join(Wallet, User.id == Wallet.user_id)
            .where(User.id == id, User.banned_at.is_(None))
        )
        return self.db.scalar(stmt)
    def ban_user(self, id: int) -> User | None: #soft delete
        stmt = select(User).where(User.id == id).with_for_update()
        result = self.db.scalar(stmt)
        if result == None:
            return None
        result.banned_at = datetime.now(timezone.utc)
        self.db.flush()
        return result
    def update_wallet_by_user_id(self, user_id: int, delta: int) -> Wallet:
        if delta == 0:
            raise ValueError("Attempting to add/sub 0 from wallet")
        stmt = (
            select(Wallet)
            .join(User, Wallet.user_id == User.id)
            .where(User.id == user_id, User.banned_at.is_(None))
            .with_for_update(of=Wallet)
            .execution_options(populate_existing=True)
        )
        wallet = self.db.execute(stmt).scalar()
        if wallet == None:
            raise ValueError("Could not retrieve user with such telegram id")

        if delta < 0 and wallet.amount < abs(delta):
            raise ValueError("Insufficient funds")
        wallet.amount += delta
        self.db.flush()
        return wallet
    def update_wallets_by_user_ids(self, user_ids: Sequence[int], delta: int) -> None:
        if not user_ids:
            return
        if delta == 0:
            raise ValueError("Attempting to add/sub 0 from wallet")
        stmt = (
            update(Wallet)
            .where(
                Wallet.user_id.in_(user_ids),
                Wallet.user_id.in_(select(User.id).where(User.banned_at.is_(None))),
            )
            .values(amount=Wallet.amount + delta)
            .returning(Wallet.user_id)
        )
        if delta < 0:
            stmt = stmt.where(Wallet.amount >= -delta)
        updated_ids = list(self.db.scalars(stmt))

    def get_money_leaderboard_with_bonuses(self):
        stmt = (
            select(
                User.id.label("user_id"),
                User.tg_id,
                Wallet.amount.label("wallet_amount"),
                func.count(UserBonusClaim.bonus_id).label("bonuses_count"),
                func.rank().over(order_by=Wallet.amount.desc()).label("balance_rank")
            )
            .join(Wallet, Wallet.user_id == User.id)
            .outerjoin(UserBonusClaim, UserBonusClaim.user_id == User.id)
            .where(User.banned_at.is_(None))
            .group_by(User.id, Wallet.amount)
            .having(Wallet.amount > 0)
            .order_by(Wallet.amount.desc())
            .limit(10)
        )

        result = self.db.execute(stmt)
        return result.all()
