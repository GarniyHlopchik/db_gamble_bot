from datetime import datetime, timedelta, timezone
from uuid import uuid4

import pytest
from sqlalchemy import func, select
from sqlalchemy.exc import DataError, IntegrityError
from sqlalchemy.orm import Session

from src.core.db import Base
from src.models import Bonus, User, UserBonusClaim, Wallet
from src.services.bonus_service import BonusService


@pytest.fixture
def bonus_session(test_engine):
    if test_engine.dialect.name != "postgresql":
        pytest.skip("Bonus integration tests require PostgreSQL")
    # isolate tables and constraints from any pre-existing test database schema
    with test_engine.connect() as connection:
        transaction = connection.begin()
        try:
            schema = f"test_bonuses_{uuid4().hex}"
            connection.exec_driver_sql(f'CREATE SCHEMA "{schema}"')
            connection = connection.execution_options(schema_translate_map={None: schema})
            Base.metadata.create_all(connection)
            with Session(
                bind=connection, expire_on_commit=False,
                join_transaction_mode="create_savepoint",
            ) as session:
                yield session
        finally:
            # removes the entire schema.
            transaction.rollback()


@pytest.fixture
def service(bonus_session):
    return BonusService(bonus_session)


@pytest.fixture
def now(bonus_session):
    return bonus_session.scalar(select(func.now()))


def make_users(session, count=1, banned=False):
    users = [
        User(tg_id=100_000 + index, banned_at=datetime.now(timezone.utc) if banned else None)
        for index in range(count)
    ]
    session.add_all(users)
    session.add_all([Wallet(user=user, amount=0) for user in users])
    session.commit()
    return users


def make_bonus(service, now, name="Welcome", **kwargs):
    kwargs.setdefault("amount", 100)
    return service.create_bonus(
        name, now - timedelta(days=1), now + timedelta(days=1), **kwargs
    )


def test_create_future_bonus_without_recipients(service, bonus_session, now):
    bonus = service.create_bonus(
        "  Future  ", now + timedelta(days=1), now + timedelta(days=2), amount=100,
    )
    bonus_session.expire_all()
    stored = bonus_session.get(Bonus, bonus.id)

    assert stored.name == "Future"
    assert stored.description is None
    assert stored.claims == []
    assert service.get_active_bonuses() == []


def test_create_bonus_with_initial_recipients(service, bonus_session, now):
    users = make_users(bonus_session, count=2)
    bonus = make_bonus(
        service, now, description="Welcome gift", initial_user_ids=[u.id for u in users]
    )
    bonus_session.expire_all()
    stored = bonus_session.get(Bonus, bonus.id)

    assert stored.description == "Welcome gift"
    assert {claim.user.tg_id for claim in stored.claims} == {u.tg_id for u in users}
    assert all(claim.bonus is stored for claim in stored.claims)


@pytest.mark.parametrize("name", ["", "   ", "x" * 101])
def test_database_rejects_invalid_names(service, bonus_session, now, name):
    with pytest.raises((IntegrityError, DataError)):
        make_bonus(service, now, name=name)

    assert bonus_session.scalar(select(func.count()).select_from(Bonus)) == 0
    assert make_bonus(service, now).id is not None


def test_database_rejects_long_description(service, bonus_session, now):
    with pytest.raises(DataError):
        make_bonus(service, now, description="x" * 301)
    assert bonus_session.scalar(select(func.count()).select_from(Bonus)) == 0


@pytest.mark.parametrize("end_delta", [0, -1])
def test_database_rejects_invalid_period(service, bonus_session, now, end_delta):
    with pytest.raises(IntegrityError) as caught:
        service.create_bonus("Invalid", now, now + timedelta(days=end_delta), amount=100)
    assert caught.value.orig.diag.constraint_name == "ck_bonuses_valid_period"
    assert bonus_session.scalar(select(func.count()).select_from(Bonus)) == 0


@pytest.mark.parametrize("period", ["future", "expired"])
def test_inactive_initial_claim_rolls_back_bonus(service, bonus_session, now, period):
    user = make_users(bonus_session)[0]
    start, end = ((1, 2) if period == "future" else (-2, -1))
    with pytest.raises(ValueError, match="not active"):
        service.create_bonus(
            "Inactive", now + timedelta(days=start), now + timedelta(days=end),
            initial_user_ids=[user.id],
            amount=100,
        )
    assert bonus_session.scalar(select(func.count()).select_from(Bonus)) == 0
    assert bonus_session.scalar(select(func.count()).select_from(UserBonusClaim)) == 0
    assert bonus_session.get(User, user.id) is user


def test_missing_initial_recipient_rolls_back_bonus_and_previous_claim(service, bonus_session, now):
    user = make_users(bonus_session)[0]
    with pytest.raises(IntegrityError) as caught:
        make_bonus(service, now, initial_user_ids=[user.id, -1])
    assert caught.value.orig.sqlstate == "23503"
    assert bonus_session.scalar(select(func.count()).select_from(Bonus)) == 0
    assert bonus_session.scalar(select(func.count()).select_from(UserBonusClaim)) == 0


def test_claim_later_and_reject_duplicate(service, bonus_session, now):
    user = make_users(bonus_session)[0]
    bonus = make_bonus(service, now)
    claim = service.claim_bonus(user.id, bonus.id)

    assert (claim.user_id, claim.bonus_id) == (user.id, bonus.id)
    with pytest.raises(ValueError, match="already claimed"):
        service.claim_bonus(user.id, bonus.id)
    assert bonus_session.scalar(select(func.count()).select_from(UserBonusClaim)) == 1

@pytest.mark.parametrize("operation", ["create", "claim"])
def test_banned_user_cannot_receive_bonus(service, bonus_session, now, operation):
    user = make_users(bonus_session, banned=True)[0]
    bonus = make_bonus(service, now)
    with pytest.raises(ValueError, match="Banned users"):
        if operation == "create":
            make_bonus(service, now, name="Other", initial_user_ids=[user.id])
        else:
            service.claim_bonus(user.id, bonus.id)
    assert bonus_session.scalar(select(func.count()).select_from(UserBonusClaim)) == 0
    assert bonus_session.scalar(select(func.count()).select_from(Bonus)) == 1


def test_extend_bonus_persists_and_rejects_shortening(service, bonus_session, now):
    bonus = make_bonus(service, now)
    new_end = now + timedelta(days=3)
    service.extend_bonus(bonus.id, new_end)
    bonus_session.refresh(bonus)
    assert bonus.ends_at == new_end
    for invalid_end in (new_end, new_end - timedelta(days=1)):
        with pytest.raises(ValueError, match="later than the current end date"):
            service.extend_bonus(bonus.id, invalid_end)
        bonus_session.refresh(bonus)
        assert bonus.ends_at == new_end


def test_soft_delete_preserves_claims_and_hides_bonus(service, bonus_session, now):
    user = make_users(bonus_session)[0]
    bonus = make_bonus(service, now, initial_user_ids=[user.id])
    service.delete_bonus(bonus.id)
    bonus_session.refresh(bonus)

    assert bonus.deleted_at is not None
    assert bonus_session.get(UserBonusClaim, (user.id, bonus.id)) is not None
    assert service.get_active_bonuses() == []
    assert service.get_user_bonuses(user.id) == []
    assert service.get_bonus_popularity() == []
    with pytest.raises(ValueError, match="does not exist or has been deleted"):
        service.claim_bonus(user.id, bonus.id)


def test_active_bonuses_filter_and_order(service, now):
    later = make_bonus(service, now, name="Later")
    earlier = service.create_bonus("Earlier", now - timedelta(days=1), now + timedelta(hours=1), amount=100)
    tied = service.create_bonus("Tied", earlier.starts_at, earlier.ends_at, amount=100)
    service.create_bonus("Future", now + timedelta(days=1), now + timedelta(days=2), amount=100)
    service.create_bonus("Expired", now - timedelta(days=2), now - timedelta(days=1), amount=100)
    deleted = make_bonus(service, now, name="Deleted")
    service.delete_bonus(deleted.id)

    assert [b.id for b in service.get_active_bonuses()] == [earlier.id, tied.id, later.id]


def test_user_bonuses_include_expired_claims_and_order_by_start(service, bonus_session, now):
    first, second = make_users(bonus_session, count=2)
    older = service.create_bonus("Older", now - timedelta(days=2), now + timedelta(days=1), amount=100)
    newer = make_bonus(service, now, name="Newer")
    tied = make_bonus(service, now, name="Tied")
    for bonus in (older, newer, tied):
        service.claim_bonus(first.id, bonus.id)
    service.claim_bonus(second.id, newer.id)
    # The claim remains in history after expiration.
    older.ends_at = now - timedelta(days=1)
    bonus_session.commit()

    assert [b.id for b in service.get_user_bonuses(first.id)] == [tied.id, newer.id, older.id]
    assert [b.id for b in service.get_user_bonuses(second.id)] == [newer.id]
    assert service.get_user_bonuses(-1) == []
