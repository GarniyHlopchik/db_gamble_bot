"""removed index from wallet, added to user

Revision ID: aecd4ef1601e
Revises: a8b25ab5daaa
Create Date: 2026-12-13 15:18:02.056904

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'aecd4ef1601e'
down_revision: Union[str, Sequence[str], None] = 'a8b25ab5daaa'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.drop_constraint(op.f('users_tg_id_key'), 'users', type_='unique')
    op.create_index(op.f('ix_users_tg_id'), 'users', ['tg_id'], unique=True)
    op.drop_index(op.f('ix_wallets_user_id'), table_name='wallets')


def downgrade() -> None:
    """Downgrade schema."""
    op.create_index(op.f('ix_wallets_user_id'), 'wallets', ['user_id'], unique=True)
    op.drop_index(op.f('ix_users_tg_id'), table_name='users')
    op.create_unique_constraint(op.f('users_tg_id_key'), 'users', ['tg_id'], postgresql_nulls_not_distinct=False)
