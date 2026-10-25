"""faq_tables

Revision ID: 0014_faq_tables
Revises: 0013_demo_data_flag
Create Date: 2026-10-23 14:20:00.000000

"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa
from sqlalchemy import inspect


# revision identifiers, used by Alembic.
revision: str = '0014_faq_tables'
down_revision: Union[str, None] = '0013_demo_data_flag'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    bind = op.get_bind()
    insp = inspect(bind)
    existing_tables = set(insp.get_table_names())

    # 1. Create faq_entries
    if 'faq_entries' not in existing_tables:
        op.create_table(
            'faq_entries',
            sa.Column('id', sa.String(length=50), nullable=False),
            sa.Column('category_id', sa.String(length=50), nullable=False),
            sa.Column('category_name', sa.String(length=255), nullable=False),
            sa.Column('data', sa.JSON(), nullable=False),
            sa.Column('reviewed', sa.JSON(), nullable=False),
            sa.Column('sort_order', sa.Integer(), nullable=False, server_default='0'),
            sa.Column('active', sa.Boolean(), nullable=False, server_default=sa.true()),
            sa.Column('updated_by', sa.Integer(), nullable=True),
            sa.Column('updated_at', sa.DateTime(), nullable=False),
            sa.ForeignKeyConstraint(['updated_by'], ['users.id'], ondelete='SET NULL'),
            sa.PrimaryKeyConstraint('id'),
        )
        op.create_index(op.f('ix_faq_entries_category_id'), 'faq_entries', ['category_id'], unique=False)

    # 2. Create faq_queries
    if 'faq_queries' not in existing_tables:
        op.create_table(
            'faq_queries',
            sa.Column('id', sa.Integer(), nullable=False),
            sa.Column('user_id', sa.Integer(), nullable=False),
            sa.Column('question', sa.String(length=300), nullable=False),
            sa.Column('detected_lang', sa.String(length=10), nullable=False),
            sa.Column('status', sa.String(length=20), nullable=False),
            sa.Column('matched_faq_id', sa.String(length=50), nullable=True),
            sa.Column('method', sa.String(length=20), nullable=True),
            sa.Column('score', sa.Float(), nullable=False, server_default='0.0'),
            sa.Column('helpful', sa.Boolean(), nullable=True),
            sa.Column('created_at', sa.DateTime(), nullable=False),
            sa.ForeignKeyConstraint(['matched_faq_id'], ['faq_entries.id'], ondelete='SET NULL'),
            sa.ForeignKeyConstraint(['user_id'], ['users.id'], ondelete='CASCADE'),
            sa.PrimaryKeyConstraint('id'),
        )
        op.create_index(op.f('ix_faq_queries_id'), 'faq_queries', ['id'], unique=False)
        op.create_index(op.f('ix_faq_queries_user_id'), 'faq_queries', ['user_id'], unique=False)
        op.create_index(op.f('ix_faq_queries_created_at'), 'faq_queries', ['created_at'], unique=False)

    # 3. Make audit_log.case_id nullable
    if 'audit_log' in existing_tables:
        try:
            with op.batch_alter_table('audit_log') as batch_op:
                batch_op.alter_column('case_id', existing_type=sa.Integer(), nullable=True)
        except Exception:
            pass


def downgrade() -> None:
    bind = op.get_bind()
    insp = inspect(bind)
    existing_tables = set(insp.get_table_names())

    if 'faq_queries' in existing_tables:
        op.drop_table('faq_queries')
    if 'faq_entries' in existing_tables:
        op.drop_table('faq_entries')
