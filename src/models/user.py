from sqlalchemy import BigInteger, DateTime, func, CheckConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship
from datetime import datetime

from sqlalchemy.sql import expression
from src.core.db import Base


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True)
    tg_id: Mapped[int] = mapped_column(BigInteger, unique=True, index = True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )
    banned_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True
    )
    sudo: Mapped[bool] = mapped_column(nullable=False, default=False, server_default = expression.false())

    #ORM stuff
    wallet: Mapped["Wallet"] = relationship(back_populates="user")
    bonus_claims: Mapped[list["UserBonusClaim"]] = relationship(
        back_populates="user",
    )

    #check
    __table_args__ = (
            CheckConstraint("banned_at > created_at", name="ck_event_end_after_start"),
            CheckConstraint("tg_id > 0", name="ck_positive_tgid"),
        )
