"""identify users by Google account ID instead of email

Written by hand: autogenerate would drop each email column and add a new
one, losing data. Renaming keeps every row.

Revision ID: 0004
Revises: 0003
Create Date: 2026-12-22

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = '0004'
down_revision: Union[str, Sequence[str], None] = '0003'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

# (table, old column, new column, old index name, new index name)
RENAMES = [
    ('customers',           'email',          'user_id',     'ix_customers_email',           'ix_customers_user_id'),
    ('chat_sessions',       'owner_email',    'user_id',     'ix_chat_sessions_owner_email', 'ix_chat_sessions_user_id'),
    ('usage_quotas',        'email',          'user_id',     None,                           None),
    ('review_applications', 'reviewer_email', 'reviewer_id', None,                           None),
]


def upgrade() -> None:
    op.drop_index('uq_customers_email_business_name', table_name='customers')

    for table, old, new, old_index, new_index in RENAMES:
        op.alter_column(table, old, new_column_name=new,
                        existing_type=sa.String(320), type_=sa.String(255))
        if old_index:
            op.execute(f'ALTER INDEX {old_index} RENAME TO {new_index}')

    op.create_index('uq_customers_user_id_business_name', 'customers',
                    ['user_id', sa.literal_column('lower(business_name)')], unique=True)


def downgrade() -> None:
    op.drop_index('uq_customers_user_id_business_name', table_name='customers')

    for table, old, new, old_index, new_index in RENAMES:
        op.alter_column(table, new, new_column_name=old,
                        existing_type=sa.String(255), type_=sa.String(320))
        if old_index:
            op.execute(f'ALTER INDEX {new_index} RENAME TO {old_index}')

    op.create_index('uq_customers_email_business_name', 'customers',
                    [sa.literal_column('lower(email)'), sa.literal_column('lower(business_name)')], unique=True)
