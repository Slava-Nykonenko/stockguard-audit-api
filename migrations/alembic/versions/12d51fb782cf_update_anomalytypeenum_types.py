"""update AnomalyTypeEnum types

Revision ID: 12d51fb782cf
Revises: a1a7ab5c0640
Create Date: 2026-12-26 21:12:27.502690

"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = "12d51fb782cf"
down_revision: Union[str, Sequence[str], None] = "a1a7ab5c0640"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


NEW_VALUES = (
    "OVERWEIGHT",
    "UNDERWEIGHT",
    "NAME_MISMATCH",
    "NEGATIVE_STOCK",
)


def upgrade() -> None:
    for value in NEW_VALUES:
        op.execute(f"ALTER TYPE anomalytypeenum ADD VALUE IF NOT EXISTS '{value}'")


def downgrade() -> None:
    # PostgreSQL does not support dropping individual ENUM values directly.
    # To downgrade cleanly, you would have to recreate the type without those values
    # (after verifying no rows in anomalies or other tables reference them).
    raise NotImplementedError("Downgrading PostgreSQL ENUM values is not supported.")
