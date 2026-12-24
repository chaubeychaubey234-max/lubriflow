"""Schedule company routines and process approved work in independent transactions."""

import argparse
import logging
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta

from langgraph.checkpoint.postgres import PostgresSaver
from sqlalchemy import select

from .agent_mail import monitor_once
from .approval_policy import escalation_once
from .assist import order_once
from .automation import build_graph
from .config import settings
from .db import Session
from .finance_scheduler import finance_once
from .message_delivery import messaging_once, poll_whatsapp
from .models import AutomationRun, Tenant, now

logger = logging.getLogger("lubriflow.worker")


def schedule():
    with Session.begin() as db:
        tenants = db.scalars(
            select(Tenant).where(Tenant.next_run <= now()).with_for_update(skip_locked=True)
        ).all()
        for tenant in tenants:
            tenant.next_run = now() + timedelta(minutes=5)
            if "routines" not in tenant.settings.get("pausedWorkflows",[]) and tenant.settings.get("mode") == "automatic" and not tenant.settings.get(
                "automationPaused", False
            ):
                active = db.scalar(
                    select(AutomationRun).where(
                        AutomationRun.tenant_id == tenant.id, AutomationRun.status.in_(["Queued", "Running"])
                    )
                )
                if not active:
                    db.add(AutomationRun(tenant_id=tenant.id, requested_by="scheduler"))


def work_once(graph):
    # Keep the job lock until completion. A process crash rolls the claim back to Queued.
    with Session.begin() as db:
        run = db.scalar(
            select(AutomationRun)
            .where(AutomationRun.status == "Queued")
            .order_by(AutomationRun.created_at)
            .with_for_update(skip_locked=True)
            .limit(1)
        )
        if not run:
            return False
        config = {"configurable": {"thread_id": run.tenant_id + ":" + run.id}}
        try:
            checkpoint = graph.get_state(config)
            input_state = None if checkpoint.values else {"tenant_id": run.tenant_id, "run_id": run.id}
            result = (
                checkpoint.values
                if checkpoint.values and not checkpoint.next
                else graph.invoke(input_state, config)
            )
            run.status = "Completed"
            run.result = {k: result.get(k) for k in ["completed", "skipped"]}
        except Exception:
            logger.exception("Automation run failed: %s", run.id)
            run.status, run.result = (
                "Failed",
                {"error": "Automation failed. Review server logs using run ID."},
            )
        run.updated_at = now()
    return True


def process_cycle(graph):
    """Run each queue once so delegated work cannot starve routine jobs."""
    schedule()
    escalation_once()
    delegated = order_once()
    order_once(resume=True)
    routine = work_once(graph)
    finance_once()
    messaging_once()
    poll_whatsapp()
    return routine or delegated


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--once", action="store_true")
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO)
    uri = settings().database_url.replace("postgresql+psycopg://", "postgresql://")
    with PostgresSaver.from_conn_string(uri) as saver, ThreadPoolExecutor(max_workers=1) as mailbox:
        saver.setup()
        graph = build_graph(saver)
        pending = None
        last_seen = None
        while True:
            if last_seen is None or time.monotonic()-last_seen >= 15:
                from sqlalchemy.dialects.postgresql import insert
                from .models import WorkerPulse
                with Session.begin() as db:
                    db.execute(insert(WorkerPulse).values(name="main",seen=now()).on_conflict_do_update(
                        index_elements=["name"],set_={"seen":now()}))
                last_seen=time.monotonic()
            if settings().quote_mail_monitor and (pending is None or pending.done()):
                if pending and pending.exception():
                    logger.error("Quotation monitor failed. Check database and mailbox settings.")
                pending = mailbox.submit(monitor_once)
                if args.once:
                    pending.result()
            did_work = process_cycle(graph)
            try:
                from .routines import daily_review
                with Session.begin() as db:
                    did_work=daily_review(db) or did_work
            except Exception:
                logger.exception("Daily review unavailable. Retrying on next worker cycle.")
            if args.once:
                return
            if not did_work:
                time.sleep(5)


if __name__ == "__main__":
    main()
