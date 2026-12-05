"""enable postgres extensions

Hand-written: autogenerate can't see extensions, so they get their own migration.
- vector (pgvector): enabled but unused until fuzzy matching needs it (docs/decisions.md).
- pg_trgm: trigram similarity, the first thing to try for fuzzy name matching.

Revision ID: c87cbc966871
Revises:
Create Date: 2026-12-05 17:28:13.710625

"""

from collections.abc import Sequence

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "c87cbc966871"
down_revision: str | Sequence[str] | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute("CREATE EXTENSION IF NOT EXISTS vector")
    op.execute("CREATE EXTENSION IF NOT EXISTS pg_trgm")


def downgrade() -> None:
    op.execute("DROP EXTENSION IF EXISTS pg_trgm")
    op.execute("DROP EXTENSION IF EXISTS vector")
