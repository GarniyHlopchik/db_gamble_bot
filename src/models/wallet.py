from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy import BigInteger, ForeignKey

from src.core.db import Base


class Wallet(Base):
    __tablename__ = "wallets"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), unique=True, index=True)
    amount: Mapped[int] = mapped_column(BigInteger, nullable=False, default=0)

    #ORM
    user: Mapped["User"] = relationship(back_populates="wallet")
