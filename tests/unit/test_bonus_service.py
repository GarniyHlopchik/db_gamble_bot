from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from unittest.mock import Mock, call, create_autospec

import pytest
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm import Session

from src.models import Bonus, User, UserBonusClaim
from src.repositories.bonus_repository import BonusRepository
from src.repositories.user_repository import UserRepository
from src.services.bonus_service import BonusService


NOW = datetime(2026, 12, 13, 12, tzinfo=timezone.utc)


@pytest.fixture
def service(monkeypatch):
    class FrozenDatetime(datetime):
        @classmethod
        def now(cls, tz=None):
            return NOW if tz is not None else NOW.replace(tzinfo=None)

    monkeypatch.setattr("src.services.bonus_service.datetime", FrozenDatetime)
    service = BonusService(Mock(spec=Session))
    service.bonuses = create_autospec(BonusRepository, instance=True)
    service.users = create_autospec(UserRepository, instance=True)
    service.bonuses.get_users_for_update.return_value = []
    service.bonuses.get_claim.return_value = None
    service.bonuses.get_bonus_for_update.return_value = Bonus(
        id=1, name="Welcome", starts_at=NOW - timedelta(days=1),
        ends_at=NOW + timedelta(days=1),
        amount=100,
    )
    return service


def test_create_future_bonus_without_recipients(service):
    start, end = NOW + timedelta(days=1), NOW + timedelta(days=2)
    bonus = Bonus(id=1, name="Future", starts_at=start, ends_at=end, amount=100)
    service.bonuses.create_bonus.return_value = bonus
    service.bonuses.get_bonus_with_claims.return_value = bonus

    result = service.create_bonus("  Future  ", start, end, amount=100)

    assert result is bonus
    service.bonuses.create_bonus.assert_called_once_with("Future", None, start, end, 100)
    service.bonuses.create_claim.assert_not_called()
    service.db.commit.assert_called_once()
    service.db.rollback.assert_not_called()


def test_duplicate_initial_recipients_are_rejected_before_writes(service):
    with pytest.raises(ValueError, match="must be unique"):
        service.create_bonus("Welcome", NOW, NOW + timedelta(days=1), initial_user_ids=[7, 7], amount=100)

    service.bonuses.create_bonus.assert_not_called()
    service.db.commit.assert_not_called()
    service.db.rollback.assert_called_once()


@pytest.mark.parametrize("operation", ["create", "claim"])
def test_banned_recipient_is_rejected(service, operation):
    service.bonuses.get_users_for_update.return_value = [User(id=7, banned_at=NOW)]

    with pytest.raises(ValueError, match="Banned users"):
        if operation == "create":
            service.create_bonus("Welcome", NOW, NOW + timedelta(days=1), initial_user_ids=[7], amount=100)
        else:
            service.claim_bonus(7, 1)

    service.bonuses.create_bonus.assert_not_called()
    service.bonuses.create_claim.assert_not_called()
    service.db.rollback.assert_called_once()


@pytest.mark.parametrize("operation", ["claim", "extend", "delete"])
def test_missing_or_deleted_bonus_is_rejected(service, operation):
    service.bonuses.get_bonus_for_update.return_value = None

    with pytest.raises(ValueError, match="does not exist or has been deleted"):
        if operation == "claim":
            service.claim_bonus(7, 1)
        elif operation == "extend":
            service.extend_bonus(1, NOW + timedelta(days=2))
        else:
            service.delete_bonus(1)

    service.db.commit.assert_not_called()
    service.db.rollback.assert_called_once()


@pytest.mark.parametrize(
    ("start_delta", "end_delta", "active"),
    [(0, 1, True), (-1, 0, False), (1, 2, False), (-2, -1, False)],
    ids=["at-start", "at-end", "future", "expired"],
)
def test_claim_activity_boundaries(service, start_delta, end_delta, active):
    bonus = service.bonuses.get_bonus_for_update.return_value
    bonus.starts_at = NOW + timedelta(seconds=start_delta)
    bonus.ends_at = NOW + timedelta(seconds=end_delta)
    claim = UserBonusClaim(user_id=7, bonus_id=1)
    service.bonuses.create_claim.return_value = claim

    if active:
        assert service.claim_bonus(7, 1) is claim
        service.db.commit.assert_called_once()
    else:
        with pytest.raises(ValueError, match="not active"):
            service.claim_bonus(7, 1)
        service.bonuses.create_claim.assert_not_called()
        service.db.rollback.assert_called_once()


def test_existing_claim_is_rejected(service):
    service.bonuses.get_claim.return_value = UserBonusClaim(user_id=7, bonus_id=1)

    with pytest.raises(ValueError, match="already claimed"):
        service.claim_bonus(7, 1)

    service.bonuses.create_claim.assert_not_called()
    service.db.rollback.assert_called_once()

# 23505 error test
@pytest.mark.parametrize("sqlstate", ["23505", "23503", None]) 
def test_database_error_during_claim_is_translated_only_for_unique_violation(service, sqlstate):
    error = IntegrityError("INSERT", {}, SimpleNamespace(sqlstate=sqlstate))
    service.bonuses.create_claim.side_effect = error

    if sqlstate == "23505":
        with pytest.raises(ValueError, match="already claimed") as caught:
            service.claim_bonus(7, 1)
        assert caught.value.__cause__ is error
    else:
        with pytest.raises(IntegrityError) as caught:
            service.claim_bonus(7, 1)
        assert caught.value is error
    service.db.rollback.assert_called_once()
    service.db.commit.assert_not_called()


def test_commit_failure_rolls_back(service):
    error = SQLAlchemyError("commit failed")
    service.db.commit.side_effect = error

    with pytest.raises(SQLAlchemyError) as caught:
        service.claim_bonus(7, 1)

    assert caught.value is error
    service.db.rollback.assert_called_once()


@pytest.mark.parametrize("amount", [0, -1, True, 1.5, "100", 2**63])
def test_invalid_reward_is_rejected(service, amount):
    with pytest.raises(ValueError, match="positive BIGINT"):
        service.create_bonus("Gift", NOW, NOW + timedelta(days=1), amount=amount)
    service.bonuses.create_bonus.assert_not_called()
    service.db.commit.assert_not_called()


def test_wallet_failure_rolls_back_claim(service):
    service.users.update_wallet_by_user_id.side_effect = ValueError("Missing wallet")
    with pytest.raises(ValueError, match="Missing wallet"):
        service.claim_bonus(7, 1)
    service.bonuses.create_claim.assert_called_once_with(7, 1)
    service.db.commit.assert_not_called()
    service.db.rollback.assert_called_once()


def test_claim_pays_reward_before_commit(service):
    operations = Mock()
    operations.attach_mock(service.users.update_wallet_by_user_id, "payment")
    operations.attach_mock(service.db.commit, "commit")
    service.claim_bonus(7, 1)
    assert operations.mock_calls == [call.payment(7, 100), call.commit()]
