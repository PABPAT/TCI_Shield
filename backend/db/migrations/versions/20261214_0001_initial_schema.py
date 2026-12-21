"""initial schema

Revision ID: 0001
Revises: 
Create Date: 2026-12-14 23:24:13.086588

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = '0001'
down_revision: Union[str, Sequence[str], None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.create_table('buyers',
    sa.Column('buyer_id', sa.Integer(), nullable=False),
    sa.Column('business_name', sa.String(length=200), nullable=False),
    sa.Column('country_code', sa.String(length=2), nullable=False),
    sa.Column('registration_number', sa.String(length=50), nullable=True),
    sa.Column('industry', sa.String(length=100), nullable=True),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.PrimaryKeyConstraint('buyer_id', name=op.f('pk_buyers')),
    sa.UniqueConstraint('country_code', 'registration_number', name=op.f('uq_buyers_country_code'))
    )
    op.create_table('chat_sessions',
    sa.Column('session_id', sa.String(length=64), nullable=False),
    sa.Column('owner_email', sa.String(length=320), nullable=False),
    sa.Column('status', sa.Enum('active', 'closed', 'reset', 'expired', name='sessionstatus', native_enum=False, create_constraint=True, length=20), nullable=False),
    sa.Column('state', postgresql.JSONB(astext_type=sa.Text()), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('last_active', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('closed_at', sa.DateTime(timezone=True), nullable=True),
    sa.PrimaryKeyConstraint('session_id', name=op.f('pk_chat_sessions'))
    )
    op.create_index(op.f('ix_chat_sessions_owner_email'), 'chat_sessions', ['owner_email'], unique=False)
    op.create_index(op.f('ix_chat_sessions_status'), 'chat_sessions', ['status'], unique=False)
    op.create_table('customers',
    sa.Column('customer_id', sa.String(length=20), nullable=False),
    sa.Column('email', sa.String(length=320), nullable=False),
    sa.Column('business_name', sa.String(length=200), nullable=False),
    sa.Column('registration_no', sa.String(length=50), nullable=True),
    sa.Column('industry', sa.String(length=200), nullable=True),
    sa.Column('trade_type', sa.String(length=20), nullable=True),
    sa.Column('annual_turnover', sa.Numeric(precision=18, scale=2), nullable=True),
    sa.Column('country', sa.String(length=100), nullable=True),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.PrimaryKeyConstraint('customer_id', name=op.f('pk_customers'))
    )
    op.create_index(op.f('ix_customers_email'), 'customers', ['email'], unique=False)
    op.create_table('id_counters',
    sa.Column('series', sa.String(length=20), nullable=False),
    sa.Column('last_value', sa.Integer(), nullable=False),
    sa.PrimaryKeyConstraint('series', name=op.f('pk_id_counters'))
    )
    op.create_table('usage_quotas',
    sa.Column('email', sa.String(length=320), nullable=False),
    sa.Column('usage_date', sa.Date(), nullable=False),
    sa.Column('kind', sa.String(length=30), nullable=False),
    sa.Column('count', sa.Integer(), nullable=False),
    sa.PrimaryKeyConstraint('email', 'usage_date', 'kind', name=op.f('pk_usage_quotas'))
    )
    op.create_table('policies',
    sa.Column('policy_id', sa.String(length=20), nullable=False),
    sa.Column('customer_id', sa.String(length=20), nullable=False),
    sa.Column('status', sa.Enum('pending_review', 'inforce', 'expired', 'canceled', 'declined', name='policystatus', native_enum=False, create_constraint=True, length=20), nullable=False),
    sa.Column('risk_score', sa.Integer(), nullable=False),
    sa.Column('risk_tier', sa.String(length=20), nullable=False),
    sa.Column('premium_rate', sa.Numeric(precision=6, scale=3), nullable=False),
    sa.Column('annual_premium', sa.Numeric(precision=18, scale=2), nullable=False),
    sa.Column('term_classification', sa.String(length=30), nullable=False),
    sa.Column('selected_option', sa.String(length=20), nullable=True),
    sa.Column('start_date', sa.Date(), nullable=True),
    sa.Column('end_date', sa.Date(), nullable=True),
    sa.Column('underwriting_result', postgresql.JSONB(astext_type=sa.Text()), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.ForeignKeyConstraint(['customer_id'], ['customers.customer_id'], name=op.f('fk_policies_customer_id_customers')),
    sa.PrimaryKeyConstraint('policy_id', name=op.f('pk_policies'))
    )
    op.create_index(op.f('ix_policies_customer_id'), 'policies', ['customer_id'], unique=False)
    op.create_index(op.f('ix_policies_status'), 'policies', ['status'], unique=False)
    op.create_table('claims',
    sa.Column('claim_id', sa.String(length=20), nullable=False),
    sa.Column('policy_id', sa.String(length=20), nullable=False),
    sa.Column('buyer_id', sa.Integer(), nullable=False),
    sa.Column('invoice_amount', sa.Numeric(precision=18, scale=2), nullable=False),
    sa.Column('claimed_amount', sa.Numeric(precision=18, scale=2), nullable=False),
    sa.Column('reason', sa.String(length=30), nullable=False),
    sa.Column('status', sa.Enum('pending', 'approved', 'rejected', 'paid', name='claimstatus', native_enum=False, create_constraint=True, length=20), nullable=False),
    sa.Column('reviewer_notes', sa.Text(), nullable=True),
    sa.Column('claim_date', sa.Date(), server_default=sa.text('CURRENT_DATE'), nullable=False),
    sa.Column('submitted_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.ForeignKeyConstraint(['buyer_id'], ['buyers.buyer_id'], name=op.f('fk_claims_buyer_id_buyers')),
    sa.ForeignKeyConstraint(['policy_id'], ['policies.policy_id'], name=op.f('fk_claims_policy_id_policies')),
    sa.PrimaryKeyConstraint('claim_id', name=op.f('pk_claims'))
    )
    op.create_index(op.f('ix_claims_policy_id'), 'claims', ['policy_id'], unique=False)
    op.create_index(op.f('ix_claims_status'), 'claims', ['status'], unique=False)
    op.create_table('policy_buyers',
    sa.Column('policy_id', sa.String(length=20), nullable=False),
    sa.Column('buyer_id', sa.Integer(), nullable=False),
    sa.Column('exposure_amount', sa.Numeric(precision=18, scale=2), nullable=False),
    sa.ForeignKeyConstraint(['buyer_id'], ['buyers.buyer_id'], name=op.f('fk_policy_buyers_buyer_id_buyers')),
    sa.ForeignKeyConstraint(['policy_id'], ['policies.policy_id'], name=op.f('fk_policy_buyers_policy_id_policies')),
    sa.PrimaryKeyConstraint('policy_id', 'buyer_id', name=op.f('pk_policy_buyers'))
    )
    op.create_table('review_applications',
    sa.Column('application_id', sa.String(length=20), nullable=False),
    sa.Column('policy_id', sa.String(length=20), nullable=False),
    sa.Column('session_id', sa.String(length=64), nullable=True),
    sa.Column('review_status', sa.Enum('PENDING', 'APPROVED', 'OVERRIDDEN', 'DECLINED', name='reviewstatus', native_enum=False, create_constraint=True, length=20), nullable=False),
    sa.Column('business_name', sa.String(length=200), nullable=False),
    sa.Column('risk_score', sa.Integer(), nullable=False),
    sa.Column('risk_tier', sa.String(length=20), nullable=False),
    sa.Column('trigger_reasons', postgresql.JSONB(astext_type=sa.Text()), nullable=False),
    sa.Column('application_snapshot', postgresql.JSONB(astext_type=sa.Text()), nullable=False),
    sa.Column('reviewer_email', sa.String(length=320), nullable=True),
    sa.Column('justification', sa.Text(), nullable=True),
    sa.Column('override_tier', sa.String(length=20), nullable=True),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('reviewed_at', sa.DateTime(timezone=True), nullable=True),
    sa.ForeignKeyConstraint(['policy_id'], ['policies.policy_id'], name=op.f('fk_review_applications_policy_id_policies')),
    sa.PrimaryKeyConstraint('application_id', name=op.f('pk_review_applications')),
    sa.UniqueConstraint('policy_id', name=op.f('uq_review_applications_policy_id'))
    )
    op.create_index(op.f('ix_review_applications_review_status'), 'review_applications', ['review_status'], unique=False)


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_index(op.f('ix_review_applications_review_status'), table_name='review_applications')
    op.drop_table('review_applications')
    op.drop_table('policy_buyers')
    op.drop_index(op.f('ix_claims_status'), table_name='claims')
    op.drop_index(op.f('ix_claims_policy_id'), table_name='claims')
    op.drop_table('claims')
    op.drop_index(op.f('ix_policies_status'), table_name='policies')
    op.drop_index(op.f('ix_policies_customer_id'), table_name='policies')
    op.drop_table('policies')
    op.drop_table('usage_quotas')
    op.drop_table('id_counters')
    op.drop_index(op.f('ix_customers_email'), table_name='customers')
    op.drop_table('customers')
    op.drop_index(op.f('ix_chat_sessions_status'), table_name='chat_sessions')
    op.drop_index(op.f('ix_chat_sessions_owner_email'), table_name='chat_sessions')
    op.drop_table('chat_sessions')
    op.drop_table('buyers')
