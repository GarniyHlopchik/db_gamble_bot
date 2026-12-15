from datetime import datetime, timezone

import pytest
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session

from src.core.db import Base
from src.models import Bonus, User, UserBonusClaim, Wallet
from src.schemas.user import UserRead
from src.services.user_service import UserService


@pytest.fixture
def session():
    engine = create_engine("sqlite+pysqlite:///:memory:")
    Base.metadata.create_all(engine)
    with Session(engine) as db:
        yield db
    engine.dispose()


def test_registration_creates_wallet_and_serializable_user(session):
    user = UserService(session).register_user(tg_id=8298342920)

    assert user is not None
    assert user.wallet.user is user
    assert user.wallet.amount == 0
    assert user.wallet.user_id == user.id
    result = UserRead.model_validate(user)
    assert result.tg_id == 8298342920
    assert result.created_at is not None
    assert result.banned_at is None


def test_duplicate_registration_does_not_create_extra_wallet(session):
    service = UserService(session)
    with pytest.raises(ValueError, match="existing telegram id"):
        assert service.register_user(tg_id=8298342920) is not None
        assert service.register_user(tg_id=8298342920) is None

    assert len(session.scalars(select(User)).all()) == 1
    assert len(session.scalars(select(Wallet)).all()) == 1


def test_bonus_claim_relationships_round_trip(session):
    user = UserService(session).register_user(tg_id=8298342920)
    bonus = Bonus(
        name="Welcome",
        starts_at=datetime(2026, 1, 1, tzinfo=timezone.utc),
        ends_at=datetime(2027, 1, 1, tzinfo=timezone.utc),
        amount=100,
    )
    claim = UserBonusClaim(user=user, bonus=bonus)
    session.add(claim)
    session.commit()
    session.expire_all()

    stored_claim = session.get(UserBonusClaim, (user.id, bonus.id))
    assert stored_claim.user is user
    assert stored_claim.bonus is bonus
    assert user.bonus_claims == [stored_claim]
    assert bonus.claims == [stored_claim]
