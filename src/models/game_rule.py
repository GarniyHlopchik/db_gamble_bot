from decimal import Decimal
from sqlalchemy import BigInteger, Identity, Numeric, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from src.core.db import Base

class GameRule(Base):
    __tablename__ = "game_rules"

    id: Mapped[int] = mapped_column(
        primary_key=True, 
        autoincrement=True
    )

    name: Mapped[str] = mapped_column(
        String(100), 
        unique=True, 
        nullable=False
    )

    description: Mapped[str] = mapped_column(
        String(512), 
        nullable=False
    )

    gen_number: Mapped[int] = mapped_column(
        nullable=False
    )

    min_stake: Mapped[int] = mapped_column(
        BigInteger,
        nullable=False
    )

    max_stake: Mapped[int] = mapped_column(
        BigInteger,
        nullable=False
    )

    multiplier: Mapped[Decimal] = mapped_column(
        Numeric(10, 2),
        nullable=False
    )

    games: Mapped[list["Game"]] = relationship(
        back_populates="rule"
    )
