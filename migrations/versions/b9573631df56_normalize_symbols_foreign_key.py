"""normalize symbols foreign key

Revision ID: b9573631df56
Revises: 4663730c482f
Create Date: 2026-12-14 14:05:28.624520

"""
from typing import Sequence, Union

from alembic import op


# revision identifiers, used by Alembic.
revision: str = 'b9573631df56'
down_revision: Union[str, Sequence[str], None] = '4663730c482f'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Rebuild the legacy SQLite table with a reflectable cascade constraint."""
    if op.get_bind().dialect.name != "sqlite":
        return

    naming_convention = {
        "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
    }
    with op.batch_alter_table(
        "symbols",
        naming_convention=naming_convention,
        recreate="always",
    ) as batch_op:
        batch_op.drop_constraint(
            "fk_symbols_owner_user_id_users",
            type_="foreignkey",
        )
        batch_op.create_foreign_key(
            "fk_symbols_owner_user_id_users",
            "users",
            ["owner_user_id"],
            ["user_id"],
            ondelete="CASCADE",
        )


def downgrade() -> None:
    """Keep the equivalent canonical SQLite constraint when reverting revision."""
    # This migration normalizes SQLite's stored table definition without changing
    # columns or behavior. The normalized form is safe to retain at the baseline.
    pass
