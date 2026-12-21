"""unique customer per email and business name

Revision ID: 0002
Revises: 0001
Create Date: 2026-12-19 07:37:39.991114

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '0002'
down_revision: Union[str, Sequence[str], None] = '0001'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.create_index('uq_customers_email_business_name', 'customers', [sa.literal_column('lower(email)'), sa.literal_column('lower(business_name)')], unique=True)


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_index('uq_customers_email_business_name', table_name='customers')
