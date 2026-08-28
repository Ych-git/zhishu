"""make user phone unique

Revision ID: b3d1a2e4f5c6
Revises: 09f00d13515a
Create Date: 2026-06-26 10:00:00.000000
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'b3d1a2e4f5c6'
down_revision: Union[str, None] = '09f00d13515a'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    if op.get_bind().info.get("zhishu_fresh_baseline"):
        return
    # phone 字段添加唯一约束（MySQL 中 NULL 值不受唯一约束限制）
    op.create_unique_constraint('uq_sys_user_phone', 'sys_user', ['phone'])


def downgrade() -> None:
    op.drop_constraint('uq_sys_user_phone', 'sys_user', type_='unique')
