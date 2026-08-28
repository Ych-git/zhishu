"""add engineer_id to quotation

Revision ID: 09f00d13515a
Revises: 0ca5e798c8f8
Create Date: 2026-06-25 09:45:56.992307
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '09f00d13515a'
down_revision: Union[str, None] = '0ca5e798c8f8'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    if op.get_bind().info.get("zhishu_fresh_baseline"):
        return
    # 添加 engineer_id 字段到 service_quotation 表
    op.add_column('service_quotation', sa.Column('engineer_id', sa.String(36), nullable=True, comment='指派工程师ID（管理员派单时填写）'))
    op.create_foreign_key('fk_service_quotation_engineer', 'service_quotation', 'sys_user', ['engineer_id'], ['id'])


def downgrade() -> None:
    # 删除 engineer_id 字段
    op.drop_constraint('fk_service_quotation_engineer', 'service_quotation', type_='foreignkey')
    op.drop_column('service_quotation', 'engineer_id')
