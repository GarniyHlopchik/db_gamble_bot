from collections.abc import Sequence
from datetime import datetime

from sqlalchemy import RowMapping, func, insert, select
from sqlalchemy.orm import Session, selectinload

from src.models.bonus import Bonus
from src.models.user import User
from src.models.user_bonus_claim import UserBonusClaim


class BonusRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def create_bonus(
        self, name: str, description: str | None, starts_at: datetime, ends_at: datetime,
        amount: int,
    ) -> Bonus:
        bonus = Bonus(
            name=name, description=description, starts_at=starts_at, ends_at=ends_at,
            amount=amount,
        )
        self.db.add(bonus)
        self.db.flush()
        return bonus

    def get_bonus_for_update(self, bonus_id: int) -> Bonus | None:
        stmt = (
            select(Bonus)
            .where(Bonus.id == bonus_id, Bonus.deleted_at.is_(None))
            .with_for_update()
            .execution_options(populate_existing=True)
        )
        return self.db.scalar(stmt)

    def get_users_for_update(self, user_ids: Sequence[int]) -> list[User]:
        stmt = (
            select(User)
            .where(User.id.in_(user_ids))
            .order_by(User.id)
            .with_for_update()
            .execution_options(populate_existing=True)
        )
        return list(self.db.scalars(stmt))

    def get_claim(self, user_id: int, bonus_id: int) -> UserBonusClaim | None:
        return self.db.get(UserBonusClaim, (user_id, bonus_id))

    def create_claim(self, user_id: int, bonus_id: int) -> UserBonusClaim:
        claim = UserBonusClaim(user_id=user_id, bonus_id=bonus_id)
        self.db.add(claim)
        self.db.flush()
        return claim

    def create_claims(self, user_ids: Sequence[int], bonus_id: int) -> None:
        if not user_ids:
            return
        stmt = insert(UserBonusClaim).values(
            [{"user_id": user_id, "bonus_id": bonus_id} for user_id in user_ids]
        )
        self.db.execute(stmt)

    def get_bonus_with_claims(self, bonus_id: int) -> Bonus:
        stmt = (
            select(Bonus)
            .where(Bonus.id == bonus_id)
            .options(selectinload(Bonus.claims).selectinload(UserBonusClaim.user))
            .execution_options(populate_existing=True)
        )
        return self.db.scalars(stmt).one()

    def get_active_bonuses(self) -> list[Bonus]:
        stmt = (
            select(Bonus)
            .where(
                Bonus.deleted_at.is_(None),
                Bonus.starts_at <= func.now(),
                Bonus.ends_at > func.now(),
            )
            .order_by(Bonus.ends_at, Bonus.id)
        )
        return list(self.db.scalars(stmt))

    def get_user_bonuses(self, user_id: int) -> list[Bonus]:
        stmt = (
            select(Bonus)
            .join(UserBonusClaim, UserBonusClaim.bonus_id == Bonus.id)
            .where(UserBonusClaim.user_id == user_id, Bonus.deleted_at.is_(None))
            .order_by(Bonus.starts_at.desc(), Bonus.id.desc())
        )
        return list(self.db.scalars(stmt))

    def get_bonus_popularity(self, min_claims: int) -> list[RowMapping]:
        stats = (
            select(Bonus.id, Bonus.name, func.count(UserBonusClaim.user_id).label("claims_count"))
            .outerjoin(UserBonusClaim, UserBonusClaim.bonus_id == Bonus.id)
            .where(Bonus.deleted_at.is_(None))
            .group_by(Bonus.id, Bonus.name)
            .having(func.count(UserBonusClaim.user_id) >= min_claims)
            .cte("bonus_stats")
        )
        rank = func.dense_rank().over(order_by=stats.c.claims_count.desc())
        stmt = select(stats, rank.label("popularity_rank")).order_by(rank, stats.c.id)
        return list(self.db.execute(stmt).mappings())
