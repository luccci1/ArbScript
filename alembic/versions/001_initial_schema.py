"""Initial schema with all required tables and indexes

Revision ID: 001
Revises: 
Create Date: 2025-01-27 10:00:00.000000

"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision = '001'
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Create events table
    op.create_table('events',
        sa.Column('event_id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('sport', sa.String(length=50), nullable=False),
        sa.Column('league', sa.String(length=100), nullable=False),
        sa.Column('home', sa.String(length=100), nullable=False),
        sa.Column('away', sa.String(length=100), nullable=False),
        sa.Column('start_time_utc', sa.DateTime(timezone=True), nullable=False),
        sa.Column('source_keys', postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.PrimaryKeyConstraint('event_id')
    )
    
    # Create markets table
    op.create_table('markets',
        sa.Column('market_id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('event_id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('market_type', sa.String(length=20), nullable=False),
        sa.Column('line', sa.Numeric(precision=10, scale=2), nullable=True),
        sa.Column('side', sa.String(length=10), nullable=True),
        sa.Column('status', sa.String(length=20), nullable=False, server_default='open'),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.ForeignKeyConstraint(['event_id'], ['events.event_id'], ),
        sa.PrimaryKeyConstraint('market_id'),
        sa.UniqueConstraint('event_id', 'market_type', 'line', 'side', name='uq_market_event_type_line_side')
    )
    
    # Create quotes table
    op.create_table('quotes',
        sa.Column('quote_id', sa.BigInteger(), nullable=False),
        sa.Column('event_id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('market_id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('provider', sa.String(length=50), nullable=False),
        sa.Column('book', sa.String(length=50), nullable=False),
        sa.Column('outcome', sa.String(length=20), nullable=False),
        sa.Column('price_dec', sa.Numeric(precision=10, scale=3), nullable=False),
        sa.Column('net_price_dec', sa.Numeric(precision=10, scale=3), nullable=False),
        sa.Column('commission', sa.Numeric(precision=5, scale=4), nullable=False, server_default='0.0000'),
        sa.Column('is_exchange', sa.Boolean(), nullable=False, server_default='false'),
        sa.Column('currency', sa.String(length=3), nullable=False, server_default='GBP'),
        sa.Column('min_stake', sa.Numeric(precision=10, scale=2), nullable=False),
        sa.Column('stake_step', sa.Numeric(precision=10, scale=2), nullable=False),
        sa.Column('age_ms', sa.Integer(), nullable=False),
        sa.Column('ts_collected', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.ForeignKeyConstraint(['event_id'], ['events.event_id'], ),
        sa.ForeignKeyConstraint(['market_id'], ['markets.market_id'], ),
        sa.PrimaryKeyConstraint('quote_id')
    )
    
    # Create fx_rates table
    op.create_table('fx_rates',
        sa.Column('ccy', sa.String(length=3), nullable=False),
        sa.Column('rate_to_gbp', sa.Numeric(precision=10, scale=6), nullable=False),
        sa.Column('asof', sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint('ccy', 'asof')
    )
    
    # Create plans table
    op.create_table('plans',
        sa.Column('plan_id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('event_id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('market_id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('inv_sum_before', sa.Numeric(precision=10, scale=6), nullable=False),
        sa.Column('edge_before_pct', sa.Numeric(precision=5, scale=4), nullable=False),
        sa.Column('inv_sum_after', sa.Numeric(precision=10, scale=6), nullable=False),
        sa.Column('edge_after_pct', sa.Numeric(precision=5, scale=4), nullable=False),
        sa.Column('stake_total_gbp', sa.Numeric(precision=10, scale=2), nullable=False),
        sa.Column('payout_uniform_gbp', sa.Numeric(precision=10, scale=2), nullable=False),
        sa.Column('roi_pct', sa.Numeric(precision=5, scale=4), nullable=False),
        sa.Column('status', sa.String(length=20), nullable=False, server_default='advised'),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.ForeignKeyConstraint(['event_id'], ['events.event_id'], ),
        sa.ForeignKeyConstraint(['market_id'], ['markets.market_id'], ),
        sa.PrimaryKeyConstraint('plan_id')
    )
    
    # Create plan_legs table
    op.create_table('plan_legs',
        sa.Column('plan_leg_id', sa.BigInteger(), nullable=False),
        sa.Column('plan_id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('outcome', sa.String(length=20), nullable=False),
        sa.Column('book', sa.String(length=50), nullable=False),
        sa.Column('quoted_price', sa.Numeric(precision=10, scale=3), nullable=False),
        sa.Column('net_price', sa.Numeric(precision=10, scale=3), nullable=False),
        sa.Column('stake_native', sa.Numeric(precision=10, scale=2), nullable=False),
        sa.Column('stake_gbp', sa.Numeric(precision=10, scale=2), nullable=False),
        sa.Column('currency', sa.String(length=3), nullable=False),
        sa.Column('fx_rate', sa.Numeric(precision=10, scale=6), nullable=False),
        sa.Column('notes', sa.String(length=500), nullable=True),
        sa.ForeignKeyConstraint(['plan_id'], ['plans.plan_id'], ),
        sa.PrimaryKeyConstraint('plan_leg_id')
    )
    
    # Create rejections table
    op.create_table('rejections',
        sa.Column('reject_id', sa.BigInteger(), nullable=False),
        sa.Column('event_id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('market_id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('reason_code', sa.String(length=50), nullable=False),
        sa.Column('detail', postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.ForeignKeyConstraint(['event_id'], ['events.event_id'], ),
        sa.ForeignKeyConstraint(['market_id'], ['markets.market_id'], ),
        sa.PrimaryKeyConstraint('reject_id')
    )
    
    # Create settlements table
    op.create_table('settlements',
        sa.Column('settlement_id', sa.BigInteger(), nullable=False),
        sa.Column('event_id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('market_id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('outcome_won', sa.String(length=20), nullable=False),
        sa.Column('settled_at', sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(['event_id'], ['events.event_id'], ),
        sa.ForeignKeyConstraint(['market_id'], ['markets.market_id'], ),
        sa.PrimaryKeyConstraint('settlement_id'),
        sa.UniqueConstraint('event_id', 'market_id', name='uq_settlement_event_market')
    )
    
    # Create indexes for performance
    op.create_index('idx_quotes_event_market_time', 'quotes', ['event_id', 'market_id', 'ts_collected'])
    op.create_index('idx_quotes_provider_outcome', 'quotes', ['provider', 'outcome'])
    op.create_index('idx_quotes_ts_collected', 'quotes', ['ts_collected'])
    op.create_index('idx_plans_created_at', 'plans', ['created_at'])
    op.create_index('idx_plans_status', 'plans', ['status'])
    op.create_index('idx_rejections_reason_code', 'rejections', ['reason_code'])
    op.create_index('idx_rejections_created_at', 'rejections', ['created_at'])
    
    # Create sequences
    op.execute('CREATE SEQUENCE quotes_quote_id_seq AS BIGINT START WITH 1 INCREMENT BY 1 NO MINVALUE NO MAXVALUE CACHE 1')
    op.execute('CREATE SEQUENCE plan_legs_plan_leg_id_seq AS BIGINT START WITH 1 INCREMENT BY 1 NO MINVALUE NO MAXVALUE CACHE 1')
    op.execute('CREATE SEQUENCE rejections_reject_id_seq AS BIGINT START WITH 1 INCREMENT BY 1 NO MINVALUE NO MAXVALUE CACHE 1')
    op.execute('CREATE SEQUENCE settlements_settlement_id_seq AS BIGINT START WITH 1 INCREMENT BY 1 NO MINVALUE NO MAXVALUE CACHE 1')
    
    # Set default values for sequences
    op.execute('ALTER TABLE quotes ALTER COLUMN quote_id SET DEFAULT nextval(\'quotes_quote_id_seq\')')
    op.execute('ALTER TABLE plan_legs ALTER COLUMN plan_leg_id SET DEFAULT nextval(\'plan_legs_plan_leg_id_seq\')')
    op.execute('ALTER TABLE rejections ALTER COLUMN reject_id SET DEFAULT nextval(\'rejections_reject_id_seq\')')
    op.execute('ALTER TABLE settlements ALTER COLUMN settlement_id SET DEFAULT nextval(\'settlements_settlement_id_seq\')')


def downgrade() -> None:
    # Drop indexes
    op.drop_index('idx_rejections_created_at', table_name='rejections')
    op.drop_index('idx_rejections_reason_code', table_name='rejections')
    op.drop_index('idx_plans_status', table_name='plans')
    op.drop_index('idx_plans_created_at', table_name='plans')
    op.drop_index('idx_quotes_ts_collected', table_name='quotes')
    op.drop_index('idx_quotes_provider_outcome', table_name='quotes')
    op.drop_index('idx_quotes_event_market_time', table_name='quotes')
    
    # Drop tables
    op.drop_table('settlements')
    op.drop_table('rejections')
    op.drop_table('plan_legs')
    op.drop_table('plans')
    op.drop_table('fx_rates')
    op.drop_table('quotes')
    op.drop_table('markets')
    op.drop_table('events')
    
    # Drop sequences
    op.execute('DROP SEQUENCE IF EXISTS settlements_settlement_id_seq')
    op.execute('DROP SEQUENCE IF EXISTS rejections_reject_id_seq')
    op.execute('DROP SEQUENCE IF EXISTS plan_legs_plan_leg_id_seq')
    op.execute('DROP SEQUENCE IF EXISTS quotes_quote_id_seq')


