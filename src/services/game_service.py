from decimal import Decimal

from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from src.models.bets import Bet
from src.models.game import Game
from src.models.game_rule import GameRule
from src.repositories.game_repository import GameRepository


class GameService:
    def __init__(self, db: Session) -> None:
        self.db = db
        self.games = GameRepository(db)

    def create_game_rule(
        self,
        name: str,
        description: str,
        gen_number: int,
        min_stake: int,
        max_stake: int,
        multiplier: Decimal,
    ) -> GameRule:
        if min_stake <= 0:
            raise ValueError("Game rule minimum stake must be positive")
        if max_stake < min_stake:
            raise ValueError("Max stake must be greater than or equal to min stake")
        if multiplier <= 0:
            raise ValueError("Game rule multiplier must be positive")

        try:
            game_rule = self.games.create_game_rule(
                name=name,
                description=description,
                gen_number=gen_number,
                min_stake=min_stake,
                max_stake=max_stake,
                multiplier=multiplier,
            )
            self.db.commit()
            self.db.refresh(game_rule)
            return game_rule
        except SQLAlchemyError:
            self.db.rollback()
            raise

    def get_game_rule_by_id(self, game_rule_id: int) -> GameRule | None:
        return self.games.get_game_rule_by_id(game_rule_id)

    def get_game_rules(self) -> list[GameRule]:
        return self.games.get_game_rules()

    def create_game(self, rules_id: int) -> Game:
        if self.games.get_game_rule_by_id(rules_id) is None:
            self.db.rollback()
            raise ValueError("Trying to create a game with a non existing rule")

        try:
            game = self.games.create_game(rules_id)
            self.db.commit()
            self.db.refresh(game)
            return game
        except SQLAlchemyError:
            self.db.rollback()
            raise

    def get_game_by_id(self, game_id: int) -> Game | None:
        return self.games.get_game_by_id(game_id)

    def create_bet(self, game_id: int, user_id: int, stake: int, chosen_value: int) -> Bet:
        try:
            game = self.games.get_game_by_id_for_update(game_id)
            if game is None:
                raise ValueError("Trying to place a bet on a non existing game")
            if game.is_settled:
                raise ValueError("Cannot place a bet on a settled game")

            game_rule = self.games.get_game_rule_by_id(game.rules_id)
            if not game_rule.min_stake <= stake <= game_rule.max_stake:
                raise ValueError("Bet stake is outside the allowed range")

            bet = self.games.create_bet(game_id=game_id, user_id=user_id, stake=stake, chosen_value=chosen_value)
            self.db.commit()
            self.db.refresh(bet)
            return bet
        except ValueError:
            self.db.rollback()
            raise
        except SQLAlchemyError:
            self.db.rollback()
            raise

    def get_bet_by_id(self, bet_id: int) -> Bet | None:
        return self.games.get_bet_by_id(bet_id)

    def get_bets_by_game_id(self, game_id: int) -> list[Bet]:
        return self.games.get_bets_by_game_id(game_id)

    def get_bets_by_user_id(self, user_id: int) -> list[Bet]:
        return self.games.get_bets_by_user_id(user_id)

    def settle_game(self, game_id: int, outcome: int) -> Game:
        try:
            game = self.games.settle_game(game_id=game_id, outcome=outcome)
            if game is None:
                raise ValueError("Trying to settle a non existing game")

            self.db.commit()
            self.db.refresh(game)
            return game
        except ValueError:
            self.db.rollback()
            raise
        except SQLAlchemyError:
            self.db.rollback()
            raise
