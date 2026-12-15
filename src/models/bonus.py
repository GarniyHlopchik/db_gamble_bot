from datetime import datetime

from sqlalchemy import BigInteger, CheckConstraint, DateTime, Identity, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from src.core.db import Base


class Bonus(Base):
    __tablename__ = "bonuses"
    __table_args__ = (
        CheckConstraint("length(trim(name)) > 0", name="ck_bonuses_name_not_blank"),
        CheckConstraint("starts_at < ends_at", name="ck_bonuses_valid_period"),
        CheckConstraint("amount > 0", name="ck_bonuses_amount_positive"),
    )

    id: Mapped[int] = mapped_column(
        Identity(always=True),
        primary_key=True,
    )
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    amount: Mapped[int] = mapped_column(BigInteger, nullable=False)
    description: Mapped[str | None] = mapped_column(
        String(300),
        nullable=True,
    )
    starts_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
    )
    ends_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
    )
    deleted_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    claims: Mapped[list["UserBonusClaim"]] = relationship(
        back_populates="bonus",
    )
