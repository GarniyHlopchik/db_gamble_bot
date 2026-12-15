from datetime import datetime
from typing import List, Optional
from sqlalchemy import BigInteger, Boolean, DateTime, ForeignKey, Identity, func, text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from src.core.db import Base

class Bet(Base):
    __tablename__ = "bets"
    
    id: Mapped[int] = mapped_column(
        Identity(always=True), 
        primary_key=True
    )

    game_id: Mapped[int] = mapped_column(
        ForeignKey("games.id", ondelete="CASCADE"),
        nullable=False,
    )

    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
    )

    stake: Mapped[int] = mapped_column(
        BigInteger,
        nullable=False
    )

    chosen_value: Mapped[int] = mapped_column(
        nullable=False
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )

    game: Mapped["Game"] = relationship(back_populates="bets")