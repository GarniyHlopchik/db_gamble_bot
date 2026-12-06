from sqlalchemy import ForeignKey
from sqlalchemy.orm import Mapped, mapped_column, relationship

from src.core.db import Base


class UserBonusClaim(Base):
    __tablename__ = "user_bonus_claim"

    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id"),
        primary_key=True,
    )
    bonus_id: Mapped[int] = mapped_column(
        ForeignKey("bonuses.id"),
        primary_key=True,
    )

    user: Mapped["User"] = relationship(
        back_populates="bonus_claims",
    )
    bonus: Mapped["Bonus"] = relationship(
        back_populates="claims",
    )
