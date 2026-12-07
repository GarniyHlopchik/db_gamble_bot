import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session

from src.models.user import User
from src.models.wallet import Wallet
from src.services.user_service import UserService


def test_register_user_creates_user_and_wallet(db_session: Session) -> None:
    service = UserService(db_session)

    user = service.register_user(tg_id=1001001)

    assert user.id is not None
    assert user.tg_id == 1001001
    assert user.banned_at is None

    wallet = db_session.scalar(select(Wallet).where(Wallet.user_id == user.id))
    assert wallet is not None
    assert wallet.amount == 0


def test_register_user_duplicate_tg_id_raises_value_error(db_session: Session) -> None:
    service = UserService(db_session)
    existing = service.register_user(tg_id=2002002)

    with pytest.raises(ValueError, match="existing telegram id"):
        service.register_user(tg_id=2002002)

    users = db_session.scalars(select(User).where(User.tg_id == 2002002)).all()
    assert len(users) == 1
    assert users[0].id == existing.id


def test_register_user_banned_tg_id_raises_value_error(db_session: Session) -> None:
    service = UserService(db_session)
    user = service.register_user(tg_id=3003003)
    service.ban_user(user.id)

    with pytest.raises(ValueError, match="could not create user with this tg_id"):
        service.register_user(tg_id=3003003)


def test_user_payment_deposit_and_withdraw(db_session: Session) -> None:
    service = UserService(db_session)
    user = service.register_user(tg_id=4004004)

    after_deposit = service.user_payment(user_id=user.id, delta=500)
    assert after_deposit.amount == 500

    after_withdraw = service.user_payment(user_id=user.id, delta=-200)
    assert after_withdraw.amount == 300


def test_user_payment_zero_delta_raises_value_error(db_session: Session) -> None:
    service = UserService(db_session)
    user = service.register_user(tg_id=5005005)

    with pytest.raises(ValueError, match="payment of 0"):
        service.user_payment(user_id=user.id, delta=0)


def test_user_payment_nonexistent_user_raises_value_error(db_session: Session) -> None:
    service = UserService(db_session)

    with pytest.raises(ValueError, match="Could not retrieve user"):
        service.user_payment(user_id=999_999_999, delta=100)


def test_user_payment_insufficient_funds_does_not_mutate_balance(db_session: Session) -> None:
    service = UserService(db_session)
    user = service.register_user(tg_id=6006006)
    service.user_payment(user_id=user.id, delta=100)

    with pytest.raises(ValueError, match="Insufficient funds"):
        service.user_payment(user_id=user.id, delta=-250)

    wallet = db_session.scalar(select(Wallet).where(Wallet.user_id == user.id))
    assert wallet is not None
    assert wallet.amount == 100


def test_user_payment_banned_user_raises_value_error(db_session: Session) -> None:
    service = UserService(db_session)
    user = service.register_user(tg_id=7007007)
    service.user_payment(user_id=user.id, delta=200)
    service.ban_user(user.id)

    with pytest.raises(ValueError, match="Could not retrieve user"):
        service.user_payment(user_id=user.id, delta=-50)

    wallet = db_session.scalar(select(Wallet).where(Wallet.user_id == user.id))
    assert wallet is not None
    assert wallet.amount == 200


def test_ban_user_sets_banned_at_and_hides_from_active_queries(db_session: Session) -> None:
    service = UserService(db_session)
    user = service.register_user(tg_id=8008008)

    banned = service.ban_user(user.id)

    assert banned.id == user.id
    assert banned.banned_at is not None
    assert service.users.get_user_by_tg_id(8008008) is None
    assert service.users.get_money_by_tg_id(8008008) is None


def test_ban_user_nonexistent_raises_value_error(db_session: Session) -> None:
    service = UserService(db_session)

    with pytest.raises(ValueError, match="non existing user"):
        service.ban_user(user_id=999_999_999)


def test_ban_user_already_banned_still_updates_timestamp(db_session: Session) -> None:
    service = UserService(db_session)
    user = service.register_user(tg_id=9009009)
    first_ban = service.ban_user(user.id)

    second_ban = service.ban_user(user.id)

    assert second_ban.banned_at is not None
    assert second_ban.banned_at >= first_ban.banned_at
