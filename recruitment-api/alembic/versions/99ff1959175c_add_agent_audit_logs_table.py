from alembic import op
import sqlalchemy as sa

revision = "99ff1959175c"
down_revision = "dedf5a569e5c"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "agent_audit_logs",
        sa.Column("id", sa.Integer(), primary_key=True, nullable=False),
        sa.Column("actor_user_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("actor_role", sa.String(length=50), nullable=False),
        sa.Column("session_id", sa.String(length=100), nullable=True),
        sa.Column("thread_id", sa.String(length=200), nullable=True),
        sa.Column("action", sa.String(length=100), nullable=False),
        sa.Column("status", sa.String(length=30), nullable=False),
        sa.Column("details", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_agent_audit_logs_id", "agent_audit_logs", ["id"], unique=False)
    op.create_index("ix_agent_audit_logs_actor_user_id", "agent_audit_logs", ["actor_user_id"], unique=False)
    op.create_index("ix_agent_audit_logs_session_id", "agent_audit_logs", ["session_id"], unique=False)
    op.create_index("ix_agent_audit_logs_thread_id", "agent_audit_logs", ["thread_id"], unique=False)
    op.create_index("ix_agent_audit_logs_action", "agent_audit_logs", ["action"], unique=False)


def downgrade() -> None:
    op.drop_index("ix_agent_audit_logs_action", table_name="agent_audit_logs")
    op.drop_index("ix_agent_audit_logs_thread_id", table_name="agent_audit_logs")
    op.drop_index("ix_agent_audit_logs_session_id", table_name="agent_audit_logs")
    op.drop_index("ix_agent_audit_logs_actor_user_id", table_name="agent_audit_logs")
    op.drop_index("ix_agent_audit_logs_id", table_name="agent_audit_logs")
    op.drop_table("agent_audit_logs")