import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session
from datetime import datetime, timezone, timedelta
from src.models.user import User
from src.models.wallet import Wallet
from src.models.bonus import Bonus
from src.services.user_service import UserService
from src.models.user_bonus_claim import UserBonusClaim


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

def test_get_money_leaderboard_excludes_zero_balance_users(db_session: Session) -> None:
    service = UserService(db_session)
    service.register_user(tg_id=1001)  # register_user initializes wallet to 0

    result = service.get_money_leaderboard_with_bonuses()

    assert result == []


def test_get_money_leaderboard_orders_by_balance_and_counts_bonuses(db_session: Session) -> None:
    service = UserService(db_session)
    u1 = service.register_user(tg_id=2001)
    u2 = service.register_user(tg_id=2002)
    u3 = service.register_user(tg_id=2003)

    service.user_payment(u1.id, 100)
    service.user_payment(u2.id, 500)
    service.user_payment(u3.id, 300)

    # Pass any non-nullable fields defined on your Bonus model
    b1, b2, b3 = Bonus(name="b1", starts_at=datetime.utcnow(), ends_at=datetime.utcnow()+timedelta(days=10)), Bonus(name="b2", starts_at=datetime.utcnow(), ends_at=datetime.utcnow()+timedelta(days=10)), Bonus(name="b3", starts_at=datetime.utcnow(), ends_at=datetime.utcnow()+timedelta(days=10))
    db_session.add_all([b1, b2, b3])
    db_session.flush()

    # u2 has no claims -> verifies outerjoin preserves user with bonuses_count = 0
    db_session.add_all([
        UserBonusClaim(user_id=u1.id, bonus_id=b1.id),
        UserBonusClaim(user_id=u1.id, bonus_id=b2.id),
        UserBonusClaim(user_id=u1.id, bonus_id=b3.id),
        UserBonusClaim(user_id=u3.id, bonus_id=b1.id),
    ])
    db_session.commit()

    rows = service.get_money_leaderboard_with_bonuses()

    assert [
        (r.user_id, r.tg_id, r.wallet_amount, r.bonuses_count, r.balance_rank)
        for r in rows
    ] == [
        (u2.id, 2002, 500, 0, 1),
        (u3.id, 2003, 300, 1, 2),
        (u1.id, 2001, 100, 3, 3),
    ]


def test_get_money_leaderboard_excludes_banned_users(db_session: Session) -> None:
    service = UserService(db_session)
    active = service.register_user(tg_id=3001)
    banned = service.register_user(tg_id=3002)

    service.user_payment(active.id, 250)
    service.user_payment(banned.id, 999)
    service.ban_user(banned.id)

    rows = service.get_money_leaderboard_with_bonuses()

    assert len(rows) == 1
    assert rows[0].user_id == active.id
    assert rows[0].balance_rank == 1


def test_get_money_leaderboard_rank_handles_ties_with_gaps(db_session: Session) -> None:
    service = UserService(db_session)
    u1 = service.register_user(tg_id=4001)
    u2 = service.register_user(tg_id=4002)
    u3 = service.register_user(tg_id=4003)

    service.user_payment(u1.id, 400)
    service.user_payment(u2.id, 400)
    service.user_payment(u3.id, 100)

    rows = service.get_money_leaderboard_with_bonuses()

    assert [r.balance_rank for r in rows] == [1, 1, 3]
    assert {rows[0].user_id, rows[1].user_id} == {u1.id, u2.id}
    assert rows[2].user_id == u3.id


def test_get_money_leaderboard_limits_to_top_10(db_session: Session) -> None:
    service = UserService(db_session)
    for i in range(1, 13):
        user = service.register_user(tg_id=5000 + i)
        service.user_payment(user.id, i * 10)

    rows = service.get_money_leaderboard_with_bonuses()

    assert len(rows) == 10
    assert [r.wallet_amount for r in rows] == [120, 110, 100, 90, 80, 70, 60, 50, 40, 30]
    assert [r.balance_rank for r in rows] == list(range(1, 11))
