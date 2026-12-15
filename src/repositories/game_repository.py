
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from src.models.bets import Bet
from src.models.game import Game
from src.models.game_rule import GameRule


class GameRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    ### I MAKE THE RULES HERE

    def create_game_rule(
        self,
        name: str,
        description: str,
        gen_number: int,
        min_stake: int,
        max_stake: int,
        multiplier: Decimal,
    ) -> GameRule:
        game_rule = GameRule(
            name=name,
            description=description,
            gen_number=gen_number,
            min_stake=min_stake,
            max_stake=max_stake,
            multiplier=multiplier,
        )
        self.db.add(game_rule)
        self.db.flush()
        return game_rule

    def get_game_rule_by_id(self, game_rule_id: int) -> GameRule | None:
        stmt = select(GameRule).where(GameRule.id == game_rule_id)
        return self.db.scalar(stmt)

    def get_game_rules(self) -> list[GameRule]:
        stmt = select(GameRule).order_by(GameRule.id)
        return list(self.db.scalars(stmt))

    ### GAME

    def create_game(self, rules_id: int) -> Game:
        game = Game(rules_id=rules_id)
        self.db.add(game)
        self.db.flush()
        return game

    def get_game_by_id(self, game_id: int) -> Game | None:
        stmt = select(Game).where(Game.id == game_id)
        return self.db.scalar(stmt)

    def get_game_by_id_for_update(self, game_id: int) -> Game | None:
        stmt = (
            select(Game)
            .where(Game.id == game_id)
            .with_for_update()
            .execution_options(populate_existing=True)
        )
        return self.db.scalar(stmt)

    def settle_game(self, game_id: int, outcome: int) -> Game | None:
        game = self.get_game_by_id_for_update(game_id)
        if game is None:
            return None
        if game.is_settled:
            raise ValueError("Game is already settled")

        game.outcome = outcome
        game.is_settled = True
        self.db.flush()
        return game

    ### BETS

    def create_bet(self, game_id: int, user_id: int, stake: int, chosen_value: int) -> Bet:
        bet = Bet(game_id=game_id, user_id=user_id, stake=stake, chosen_value=chosen_value)
        self.db.add(bet)
        self.db.flush()
        return bet

    def get_bet_by_id(self, bet_id: int) -> Bet | None:
        stmt = select(Bet).where(Bet.id == bet_id)
        return self.db.scalar(stmt)

    def get_bets_by_game_id(self, game_id: int) -> list[Bet]:
        stmt = select(Bet).where(Bet.game_id == game_id).order_by(Bet.id)
        return list(self.db.scalars(stmt))

    def get_bets_by_user_id(self, user_id: int) -> list[Bet]:
        stmt = select(Bet).where(Bet.user_id == user_id).order_by(Bet.id)
        return list(self.db.scalars(stmt))

