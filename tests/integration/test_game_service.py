from decimal import Decimal

import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session

from src.models.bets import Bet
from src.models.user import User
from src.services.game_service import GameService


def _create_game_and_user(db_session: Session) -> tuple[GameService, int, int]:
    service = GameService(db_session)
    rule = service.create_game_rule(
        name="test game rule",
        description="Game service test",
        gen_number=100,
        min_stake=10,
        max_stake=100,
        multiplier=Decimal("2.00"),
    )
    game = service.create_game(rule.id)
    user = User(tg_id=420148867)
    db_session.add(user)
    db_session.flush()
    return service, game.id, user.id


def test_game_service_creates_and_reads_rule_game_and_bet(db_session: Session) -> None:
    service, game_id, user_id = _create_game_and_user(db_session)

    bet = service.create_bet(game_id=game_id, user_id=user_id, stake=50)

    game = service.get_game_by_id(game_id)
    assert game is not None
    assert game.rules_id == game.rule.id
    assert service.get_bet_by_id(bet.id).stake == 50
    assert [item.id for item in service.get_bets_by_game_id(game_id)] == [bet.id]
    assert [item.id for item in service.get_bets_by_user_id(user_id)] == [bet.id]


def test_game_rule_creation_and_queries(db_session: Session) -> None:
    service = GameService(db_session)

    rule = service.create_game_rule(
        name="query test rule",
        description="Rule query test",
        gen_number=50,
        min_stake=5,
        max_stake=500,
        multiplier=Decimal("1.50"),
    )

    assert service.get_game_rule_by_id(rule.id) == rule
    assert rule in service.get_game_rules()
    assert (rule.name, rule.min_stake, rule.max_stake, rule.multiplier) == (
        "query test rule",
        5,
        500,
        Decimal("1.50"),
    )


def test_game_service_returns_empty_results_for_missing_records(db_session: Session) -> None:
    service = GameService(db_session)

    assert service.get_game_rule_by_id(-1) is None
    assert service.get_game_by_id(-1) is None
    assert service.get_bet_by_id(-1) is None
    assert service.get_bets_by_game_id(-1) == []
    assert service.get_bets_by_user_id(-1) == []


def test_create_bet_requires_stake_within_game_rule(db_session: Session) -> None:
    service, game_id, user_id = _create_game_and_user(db_session)

    with pytest.raises(ValueError, match="Bet stake is outside the allowed range"):
        service.create_bet(game_id=game_id, user_id=user_id, stake=9)

    assert db_session.scalar(select(Bet).where(Bet.game_id == game_id)) is None


def test_create_bet_accepts_minimum_and_maximum_stakes(db_session: Session) -> None:
    service, game_id, user_id = _create_game_and_user(db_session)

    minimum_bet = service.create_bet(game_id=game_id, user_id=user_id, stake=10)
    maximum_bet = service.create_bet(game_id=game_id, user_id=user_id, stake=100)

    assert [bet.stake for bet in service.get_bets_by_game_id(game_id)] == [10, 100]
    assert [bet.id for bet in service.get_bets_by_user_id(user_id)] == [
        minimum_bet.id,
        maximum_bet.id,
    ]


def test_create_game_rejects_missing_rule(db_session: Session) -> None:
    service = GameService(db_session)

    with pytest.raises(ValueError, match="non existing rule"):
        service.create_game(rules_id=999_999)


def test_create_bet_and_settlement_reject_missing_game(db_session: Session) -> None:
    service = GameService(db_session)

    with pytest.raises(ValueError, match="non existing game"):
        service.create_bet(game_id=-1, user_id=-1, stake=10)
    with pytest.raises(ValueError, match="non existing game"):
        service.settle_game(game_id=-1, outcome=42)


def test_settled_game_rejects_new_bets(db_session: Session) -> None:
    service, game_id, user_id = _create_game_and_user(db_session)
    bet = service.create_bet(game_id=game_id, user_id=user_id, stake=10)

    settled_game = service.settle_game(game_id=game_id, outcome=42)

    assert settled_game.is_settled is True
    assert settled_game.outcome == 42
    assert service.get_bet_by_id(bet.id) is not None
    with pytest.raises(ValueError, match="settled game"):
        service.create_bet(game_id=game_id, user_id=user_id, stake=10)
    with pytest.raises(ValueError, match="already settled"):
        service.settle_game(game_id=game_id, outcome=17)
