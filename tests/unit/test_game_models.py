from decimal import Decimal
from unittest.mock import Mock, patch

import pytest
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from src.models.bets import Bet
from src.models.game import Game
from src.models.game_rule import GameRule
from src.services.game_service import GameService


@pytest.fixture
def db():
    return Mock(spec=Session)


@pytest.fixture
def service(db):
    game_service = GameService(db)
    game_service.games = Mock()
    return game_service


def test_init_creates_game_repository(db):
    with patch("src.services.game_service.GameRepository") as repository:
        GameService(db)

    repository.assert_called_once_with(db)


@pytest.mark.parametrize(
    ("min_stake", "max_stake", "multiplier", "message"),
    [
        (0, 100, Decimal("2"), "minimum stake must be positive"),
        (20, 10, Decimal("2"), "Max stake must be greater than or equal"),
        (10, 100, Decimal("0"), "multiplier must be positive"),
    ],
)
def test_create_game_rule_rejects_invalid_values(
    service, db, min_stake, max_stake, multiplier, message
):
    with pytest.raises(ValueError, match=message):
        service.create_game_rule("dice", "Roll a die", 6, min_stake, max_stake, multiplier)

    service.games.create_game_rule.assert_not_called()
    db.commit.assert_not_called()


def test_create_game_rule_commits_and_refreshes(service, db):
    rule = GameRule(id=7)
    service.games.create_game_rule.return_value = rule

    result = service.create_game_rule(
        "dice", "Roll a die", 6, 10, 100, Decimal("1.50")
    )

    assert result is rule
    db.commit.assert_called_once_with()
    db.refresh.assert_called_once_with(rule)


def test_create_game_rule_rolls_back_on_database_error(service, db):
    service.games.create_game_rule.side_effect = SQLAlchemyError("insert failed")

    with pytest.raises(SQLAlchemyError, match="insert failed"):
        service.create_game_rule(
            "dice", "Roll a die", 6, 10, 100, Decimal("1.50")
        )

    db.rollback.assert_called_once_with()


def test_query_methods_delegate_to_repository(service):
    rule = GameRule(id=3)
    game = Game(id=5, rules_id=3)
    bet = Bet(id=6, game_id=5, user_id=10, stake=25)
    service.games.get_game_rule_by_id.return_value = rule
    service.games.get_game_rules.return_value = [rule]
    service.games.get_game_by_id.return_value = game
    service.games.get_bet_by_id.return_value = bet
    service.games.get_bets_by_game_id.return_value = [bet]
    service.games.get_bets_by_user_id.return_value = [bet]

    assert service.get_game_rule_by_id(3) is rule
    assert service.get_game_rules() == [rule]
    assert service.get_game_by_id(5) is game
    assert service.get_bet_by_id(6) is bet
    assert service.get_bets_by_game_id(5) == [bet]
    assert service.get_bets_by_user_id(10) == [bet]


def test_create_game_rejects_missing_rule_and_rolls_back(service, db):
    service.games.get_game_rule_by_id.return_value = None

    with pytest.raises(ValueError, match="non existing rule"):
        service.create_game(rules_id=99)

    db.rollback.assert_called_once_with()
    service.games.create_game.assert_not_called()


def test_create_game_commits_and_refreshes(service, db):
    game = Game(id=8, rules_id=4)
    service.games.get_game_rule_by_id.return_value = GameRule(id=4)
    service.games.create_game.return_value = game

    result = service.create_game(rules_id=4)

    assert result is game
    db.commit.assert_called_once_with()
    db.refresh.assert_called_once_with(game)


@pytest.mark.parametrize(
    ("game", "rule", "stake", "message"),
    [
        (None, None, 50, "non existing game"),
        (Game(id=1, rules_id=2, is_settled=True), None, 50, "settled game"),
        (
            Game(id=1, rules_id=2, is_settled=False),
            GameRule(id=2, min_stake=10, max_stake=100),
            101,
            "outside the allowed range",
        ),
    ],
)
def test_create_bet_rejects_invalid_bet(service, db, game, rule, stake, message):
    service.games.get_game_by_id_for_update.return_value = game
    if rule is not None:
        service.games.get_game_rule_by_id.return_value = rule

    with pytest.raises(ValueError, match=message):
        service.create_bet(game_id=1, user_id=3, stake=stake)

    db.rollback.assert_called_once_with()
    service.games.create_bet.assert_not_called()


def test_create_bet_commits_and_refreshes(service, db):
    game = Game(id=1, rules_id=2, is_settled=False)
    bet = Bet(id=7, game_id=1, user_id=3, stake=50)
    service.games.get_game_by_id_for_update.return_value = game
    service.games.get_game_rule_by_id.return_value = GameRule(
        id=2, min_stake=10, max_stake=100
    )
    service.games.create_bet.return_value = bet

    result = service.create_bet(game_id=1, user_id=3, stake=50)

    assert result is bet
    db.commit.assert_called_once_with()
    db.refresh.assert_called_once_with(bet)


def test_settle_game_commits_refreshes_and_rejects_invalid_games(service, db):
    game = Game(id=1, rules_id=2, is_settled=True, outcome=42)
    service.games.settle_game.return_value = game

    assert service.settle_game(game_id=1, outcome=42) is game
    db.commit.assert_called_once_with()
    db.refresh.assert_called_once_with(game)

    service.games.settle_game.return_value = None
    with pytest.raises(ValueError, match="non existing game"):
        service.settle_game(game_id=2, outcome=42)
