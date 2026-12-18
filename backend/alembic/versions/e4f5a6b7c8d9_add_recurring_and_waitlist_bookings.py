"""Add recurring booking fields and waitlist_entries table.

Revision ID: e4f5a6b7c8d9
Revises: d3e4f5a6b7c8
Create Date: 2026-12-18 06:00:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "e4f5a6b7c8d9"
down_revision: str | Sequence[str] | None = "d3e4f5a6b7c8"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Add recurrence columns to bookings and create waitlist_entries table."""
    op.add_column(
        "bookings",
        sa.Column("recurrence_group_id", postgresql.UUID(as_uuid=True), nullable=True),
    )
    op.add_column(
        "bookings",
        sa.Column("recurrence_rule", sa.String(length=64), nullable=True),
    )
    op.create_index(
        "ix_bookings_recurrence_group_id",
        "bookings",
        ["recurrence_group_id"],
        unique=False,
    )

    op.create_table(
        "waitlist_entries",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("tenant_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("customer_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("customer_name", sa.String(length=255), nullable=False),
        sa.Column("customer_email", sa.String(length=255), nullable=True),
        sa.Column("customer_phone", sa.String(length=64), nullable=True),
        sa.Column("service_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("resource_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("preferred_date", sa.Date(), nullable=False),
        sa.Column(
            "status",
            sa.String(length=32),
            server_default="waiting",
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["tenant_id"], ["tenants.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["customer_id"], ["customers.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["service_id"], ["services.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["resource_id"], ["resources.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_waitlist_entries_tenant_id", "waitlist_entries", ["tenant_id"], unique=False)
    op.create_index(
        "ix_waitlist_entries_customer_id",
        "waitlist_entries",
        ["customer_id"],
        unique=False,
    )
    op.create_index(
        "ix_waitlist_entries_service_id",
        "waitlist_entries",
        ["service_id"],
        unique=False,
    )
    op.create_index(
        "ix_waitlist_entries_resource_id",
        "waitlist_entries",
        ["resource_id"],
        unique=False,
    )
    op.create_index(
        "ix_waitlist_entries_preferred_date",
        "waitlist_entries",
        ["preferred_date"],
        unique=False,
    )
    op.create_index("ix_waitlist_entries_status", "waitlist_entries", ["status"], unique=False)


def downgrade() -> None:
    """Drop waitlist_entries table and remove recurrence columns from bookings."""
    op.drop_index("ix_waitlist_entries_status", table_name="waitlist_entries")
    op.drop_index("ix_waitlist_entries_preferred_date", table_name="waitlist_entries")
    op.drop_index("ix_waitlist_entries_resource_id", table_name="waitlist_entries")
    op.drop_index("ix_waitlist_entries_service_id", table_name="waitlist_entries")
    op.drop_index("ix_waitlist_entries_customer_id", table_name="waitlist_entries")
    op.drop_index("ix_waitlist_entries_tenant_id", table_name="waitlist_entries")
    op.drop_table("waitlist_entries")

    op.drop_index("ix_bookings_recurrence_group_id", table_name="bookings")
    op.drop_column("bookings", "recurrence_rule")
    op.drop_column("bookings", "recurrence_group_id")
