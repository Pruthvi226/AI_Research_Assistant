"""Create the PostgreSQL workspace and Lab schema."""
from alembic import op

revision = "0001_workspace"
down_revision = None

from pathlib import Path

def upgrade():
    sql = Path(__file__).with_name("workspace.sql").read_text()
    for statement in sql.split(";"):
        if statement.strip():
            op.execute(statement)

    for table in ("documents", "chat_history", "chats", "agent_logs", "generated_outputs"):
        op.execute(f"ALTER TABLE {table} ADD FOREIGN KEY (user_id) REFERENCES users(id)")
    op.execute("ALTER TABLE corpora ADD FOREIGN KEY (owner_id) REFERENCES users(id)")
    op.execute("""
        CREATE FUNCTION protect_frozen_records() RETURNS trigger LANGUAGE plpgsql AS $$
        DECLARE current_record records;
        BEGIN
            current_record := CASE WHEN TG_OP = 'INSERT' THEN NEW ELSE OLD END;
            IF EXISTS (SELECT 1 FROM dataset_versions
                WHERE owner_id=current_record.owner_id AND id=current_record.version_id AND state='frozen') THEN
                RAISE EXCEPTION 'frozen dataset';
            END IF;
            IF TG_OP = 'DELETE' THEN RETURN OLD; END IF;
            RETURN NEW;
        END
        $$
    """)
    op.execute("""
        CREATE TRIGGER guard_frozen_records BEFORE INSERT OR UPDATE OR DELETE ON records
        FOR EACH ROW EXECUTE FUNCTION protect_frozen_records()
    """)
    op.execute("""
        CREATE FUNCTION reject_immutable_update() RETURNS trigger LANGUAGE plpgsql AS $$
        BEGIN
            RAISE EXCEPTION 'immutable research record';
        END
        $$
    """)
    op.execute("""
        CREATE TRIGGER guard_frozen_versions BEFORE UPDATE ON dataset_versions FOR EACH ROW
        WHEN (OLD.state='frozen') EXECUTE FUNCTION reject_immutable_update()
    """)
    op.execute("""
        CREATE TRIGGER guard_experiment_runs BEFORE UPDATE ON experiment_runs FOR EACH ROW
        EXECUTE FUNCTION reject_immutable_update()
    """)


def downgrade():
    raise RuntimeError("Restore an authorized backup to roll back this migration.")
