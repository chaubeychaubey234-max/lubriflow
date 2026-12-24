"""Invalidate team views across API replicas on committed revisions."""

from alembic import op

revision = "0022"
down_revision = "0021"


def upgrade():
    op.execute("""
    CREATE FUNCTION lf_invalidate_view() RETURNS trigger LANGUAGE plpgsql AS $$
    BEGIN
        IF TG_TABLE_NAME = 'tenants' THEN
            PERFORM pg_notify('lf_refresh', NEW.id);
        ELSE
            PERFORM pg_notify('lf_refresh', NEW.tenant_id);
        END IF;
        RETURN NEW;
    END;
    $$""")
    op.execute("""CREATE TRIGGER lf_revision AFTER UPDATE OF revision ON tenants
        FOR EACH ROW WHEN (OLD.revision IS DISTINCT FROM NEW.revision)
        EXECUTE FUNCTION lf_invalidate_view()""")
    op.execute("""CREATE TRIGGER lf_team AFTER INSERT OR UPDATE ON team_entries
        FOR EACH ROW WHEN (NEW.kind = 'meta')
        EXECUTE FUNCTION lf_invalidate_view()""")
    op.execute("""CREATE TRIGGER lf_job AFTER UPDATE OF receipt ON assist_plans
        FOR EACH ROW WHEN (OLD.receipt IS DISTINCT FROM NEW.receipt)
        EXECUTE FUNCTION lf_invalidate_view()""")


def downgrade():
    op.execute("DROP TRIGGER lf_job ON assist_plans")
    op.execute("DROP TRIGGER lf_team ON team_entries")
    op.execute("DROP TRIGGER lf_revision ON tenants")
    op.execute("DROP FUNCTION lf_invalidate_view()")
