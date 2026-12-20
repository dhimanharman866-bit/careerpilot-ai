"""Enforce a single answer per interview question on existing installs."""
from alembic import op
import sqlalchemy as sa

revision = "001_answer"
down_revision = None


def upgrade():
    inspector = sa.inspect(op.get_bind())
    if not inspector.has_table("interview_answers"):
        raise RuntimeError("Initialize the application schema first")
    if any(item["column_names"] == ["question_id"]
           for item in inspector.get_unique_constraints("interview_answers")):
        return
    duplicate = op.get_bind().execute(sa.text(
        "SELECT question_id FROM interview_answers WHERE question_id IS NOT NULL "
        "GROUP BY question_id HAVING count(*) > 1 LIMIT 1"
    )).first()
    if duplicate:
        raise RuntimeError("Existing duplicate answers require manual review. No answers removed.")
    op.create_index("uq_answer_question", "interview_answers", ["question_id"], unique=True)


def downgrade():
    indexes = sa.inspect(op.get_bind()).get_indexes("interview_answers")
    if any(item["name"] == "uq_answer_question" for item in indexes):
        op.drop_index("uq_answer_question", table_name="interview_answers")
