"""Add bonus name and period checks.

Revision ID: b7e9c1d4a602
Revises: 6d7a9c662b2e
"""

from alembic import op


revision: str = "b7e9c1d4a602"
down_revision: str = "6d7a9c662b2e"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_check_constraint(
        "ck_bonuses_name_not_blank", "bonuses", "length(trim(name)) > 0"
    )
    op.create_check_constraint(
        "ck_bonuses_valid_period", "bonuses", "starts_at < ends_at"
    )


def downgrade() -> None:
    op.drop_constraint("ck_bonuses_valid_period", "bonuses", type_="check")
    op.drop_constraint("ck_bonuses_name_not_blank", "bonuses", type_="check")
