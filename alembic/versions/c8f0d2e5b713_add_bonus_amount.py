"""Add positive bonus rewards; existing bonuses receive a reward of 100 coins.

Revision ID: c8f0d2e5b713
Revises: f161b53e36e4
"""

from alembic import op
import sqlalchemy as sa


revision = "c8f0d2e5b713"
down_revision = "f161b53e36e4"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "bonuses", sa.Column("amount", sa.BigInteger(), nullable=False, server_default="100")
    )
    op.alter_column("bonuses", "amount", server_default=None)
    op.create_check_constraint("ck_bonuses_amount_positive", "bonuses", "amount > 0")


def downgrade() -> None:
    op.drop_constraint("ck_bonuses_amount_positive", "bonuses", type_="check")
    op.drop_column("bonuses", "amount")
