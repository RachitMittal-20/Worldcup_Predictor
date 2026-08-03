"""initial schema: teams, matches, model_runs, predictions

Revision ID: 0001
Revises:
Create Date: 2026-08-03

"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "teams",
        sa.Column("id", sa.String(), primary_key=True),
        sa.Column("name", sa.String(), nullable=False),
        sa.Column("confederation", sa.String(), nullable=True),
        sa.Column("current_elo", sa.Float(), nullable=False, server_default="1500.0"),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
    )
    op.create_index("ix_teams_name", "teams", ["name"], unique=True)

    op.create_table(
        "matches",
        sa.Column("id", sa.String(), primary_key=True),
        sa.Column("date", sa.DateTime(), nullable=False),
        sa.Column("home_team_id", sa.String(), sa.ForeignKey("teams.id"), nullable=False),
        sa.Column("away_team_id", sa.String(), sa.ForeignKey("teams.id"), nullable=False),
        sa.Column("home_score", sa.Integer(), nullable=True),
        sa.Column("away_score", sa.Integer(), nullable=True),
        sa.Column("neutral", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("tournament", sa.String(), nullable=True),
        sa.Column("tier", sa.String(), nullable=True),
    )
    op.create_index("ix_matches_date", "matches", ["date"])

    op.create_table(
        "model_runs",
        sa.Column("id", sa.String(), primary_key=True),
        sa.Column("version", sa.String(), nullable=False),
        sa.Column("trained_at", sa.DateTime(), nullable=False),
        sa.Column("train_cutoff_date", sa.DateTime(), nullable=False),
        sa.Column("log_loss", sa.Float(), nullable=True),
        sa.Column("brier", sa.Float(), nullable=True),
        sa.Column("params", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
    )
    op.create_index("ix_model_runs_version", "model_runs", ["version"], unique=True)

    op.create_table(
        "predictions",
        sa.Column("id", sa.String(), primary_key=True),
        sa.Column("match_key", sa.String(), nullable=False),
        sa.Column("home_team_id", sa.String(), sa.ForeignKey("teams.id"), nullable=False),
        sa.Column("away_team_id", sa.String(), sa.ForeignKey("teams.id"), nullable=False),
        sa.Column("neutral", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("p_home", sa.Float(), nullable=False),
        sa.Column("p_draw", sa.Float(), nullable=False),
        sa.Column("p_away", sa.Float(), nullable=False),
        sa.Column("expected_goals_home", sa.Float(), nullable=False),
        sa.Column("expected_goals_away", sa.Float(), nullable=False),
        sa.Column("top_scorelines", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("model_version", sa.String(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("resolved_at", sa.DateTime(), nullable=True),
        sa.Column("actual_outcome", sa.String(), nullable=True),
    )
    op.create_index("ix_predictions_match_key", "predictions", ["match_key"])
    op.create_index("ix_predictions_created_at", "predictions", ["created_at"])


def downgrade() -> None:
    op.drop_table("predictions")
    op.drop_table("model_runs")
    op.drop_table("matches")
    op.drop_table("teams")
