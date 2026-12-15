from collections.abc import Generator, Sequence
from contextlib import contextmanager
from datetime import datetime, timezone

from sqlalchemy import RowMapping
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm import Session

from src.models.bonus import Bonus
from src.models.user_bonus_claim import UserBonusClaim
from src.repositories.bonus_repository import BonusRepository
from src.repositories.user_repository import UserRepository


class BonusService:
    def __init__(self, db: Session) -> None:
        self.db = db
        self.bonuses = BonusRepository(db)
        self.users = UserRepository(db)

    # combines operations into a single transaction; if an error occurs, all operations are rolled back
    @contextmanager
    def _transaction(self) -> Generator[None]:
        try:
            yield
            self.db.commit()
        except (SQLAlchemyError, ValueError):
            self.db.rollback()
            raise

    def _require_bonus(self, bonus_id: int) -> Bonus:
        bonus = self.bonuses.get_bonus_for_update(bonus_id)
        if bonus is None:
            raise ValueError("Bonus does not exist or has been deleted")
        return bonus

    def _require_users(self, user_ids: Sequence[int]) -> None:
        users = self.bonuses.get_users_for_update(user_ids)
        if any(user.banned_at is not None for user in users):
            raise ValueError("Banned users cannot claim bonuses")

    @staticmethod
    def _require_active(bonus: Bonus) -> None:
        now = datetime.now(timezone.utc)
        if not bonus.starts_at <= now < bonus.ends_at:
            raise ValueError("Bonus is not active")

    def create_bonus(
        self,
        name: str,
        starts_at: datetime,
        ends_at: datetime,
        description: str | None = None,
        initial_user_ids: Sequence[int] = (), # can be empty, claim_bonus() makes it possible to attach a bonus
        *,
        amount: int,
    ) -> Bonus:
        with self._transaction():
            if type(amount) is not int or not 0 < amount <= 2**63 - 1:
                raise ValueError("Amount must be a positive BIGINT integer")
            name = name.strip()
            user_ids = list(initial_user_ids)
            if len(set(user_ids)) != len(user_ids):
                raise ValueError("Initial recipients must be unique")
            self._require_users(user_ids)
            bonus = self.bonuses.create_bonus(name, description, starts_at, ends_at, amount)
            if user_ids:
                self._require_active(bonus)
            for user_id in user_ids:
                self.bonuses.create_claim(user_id, bonus.id)
                self.users.update_wallet_by_user_id(user_id, bonus.amount)
            result = self.bonuses.get_bonus_with_claims(bonus.id)
        return result

    def claim_bonus(self, user_id: int, bonus_id: int) -> UserBonusClaim:
        try:
            with self._transaction():
                bonus = self._require_bonus(bonus_id)
                self._require_users([user_id])
                self._require_active(bonus)
                if self.bonuses.get_claim(user_id, bonus_id) is not None:
                    raise ValueError("User has already claimed this bonus")
                claim = self.bonuses.create_claim(user_id, bonus_id)
                # Repository flushes only: claim and wallet are committed together here.
                self.users.update_wallet_by_user_id(user_id, bonus.amount)
        except IntegrityError as exc:
            if getattr(exc.orig, "sqlstate", None) == "23505":
                raise ValueError("User has already claimed this bonus") from exc
            raise
        return claim

    def extend_bonus(self, bonus_id: int, new_ends_at: datetime) -> Bonus:
        with self._transaction():
            bonus = self._require_bonus(bonus_id)
            if new_ends_at <= bonus.ends_at:
                raise ValueError("New end date must be later than the current end date")
            bonus.ends_at = new_ends_at
            self.db.flush()
        return bonus

    def delete_bonus(self, bonus_id: int) -> Bonus:
        with self._transaction():
            bonus = self._require_bonus(bonus_id)
            bonus.deleted_at = datetime.now(timezone.utc)
            self.db.flush()
        return bonus

    def get_active_bonuses(self) -> list[Bonus]:
        return self.bonuses.get_active_bonuses()

    def get_user_bonuses(self, user_id: int) -> list[Bonus]:
        return self.bonuses.get_user_bonuses(user_id)

    def get_bonus_popularity(self, min_claims: int = 0) -> list[RowMapping]:
        if min_claims < 0:
            raise ValueError("Minimum claim count must be non-negative")
        return self.bonuses.get_bonus_popularity(min_claims)
