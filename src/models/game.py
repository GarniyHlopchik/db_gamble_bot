from datetime import datetime
from typing import List, Optional
from sqlalchemy import Boolean, DateTime, ForeignKey, Identity, func, text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from src.core.db import Base

class Game(Base):
    __tablename__ = "games"

    id: Mapped[int] = mapped_column(
        Identity(always=True), 
        primary_key=True
    )

    rules_id: Mapped[int] = mapped_column(
        ForeignKey("game_rules.id", ondelete="RESTRICT"),
        nullable=False,
    )

    is_settled: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        server_default=text("false"),
    )

    outcome: Mapped[Optional[int]] = mapped_column(
        nullable=True
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )

    rule: Mapped["GameRule"] = relationship(back_populates="games")
    bets: Mapped[List["Bet"]] = relationship(
        back_populates="game",
        cascade="all, delete-orphan",
    )