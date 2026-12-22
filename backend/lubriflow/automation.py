"""Persistent LangGraph execution over the same commands used by manual entry."""

from typing import TypedDict
from langgraph.graph import StateGraph, START, END
from .db import Session
from .repository import tenant_lock, load, save, execute
from .domain import automation_plan, record_automation_exception, RuleError
from .workflow_steps import apply_step, effect_digest

SYSTEM = {"id": "automation", "name": "Automation", "role": "system"}


class RunState(TypedDict, total=False):
    tenant_id: str
    run_id: str
    commands: list
    effect_hashes: list
    completed: int
    skipped: list


def build_graph(checkpointer):
    def plan(state: RunState):
        with Session.begin() as db:
            s = load(db, tenant_lock(db, state["tenant_id"]))
            commands = [] if "routines" in s["settings"].get("pausedWorkflows",[]) else automation_plan(s)
            hashes = []
            for action, data in commands:
                try:
                    _, effects = apply_step(s, action, data, SYSTEM)
                    hashes.append(effect_digest(effects))
                except RuleError:
                    # Execution records a review item even if a failed preview later becomes eligible.
                    hashes.append(None)
            return {"commands": commands, "effect_hashes": hashes, "completed": 0, "skipped": []}

    def apply_commands(state: RunState):
        completed, skipped = 0, []
        for index, (action, data) in enumerate(state["commands"]):
            try:
                with Session.begin() as db:
                    tenant = tenant_lock(db, state["tenant_id"])
                    if "routines" in tenant.settings.get("pausedWorkflows",[]) or tenant.settings.get("mode") != "automatic" or tenant.settings.get("automationPaused", False):
                        skipped.append("Automation disabled during this run.")
                        break
                    # A policy change after planning must revoke the corresponding authority.
                    policy = {
                        "requisition": "autoReorder",
                        "forecastRequisition": "autoReorder",
                        "convert": "autoPO",
                        "submit": "autoApprove",
                        "approve": "autoApprove",
                        "match": "autoMatch",
                    }[action]
                    if not tenant.settings.get(policy):
                        skipped.append(action + ": policy disabled")
                        continue
                    if action in {"requisition", "forecastRequisition"}:
                        method = tenant.settings.get('reorderMethod', 'threshold')
                        if (action == 'forecastRequisition') != (method == 'forecast'):
                            skipped.append(action + ': replenishment method changed')
                            continue
                    hashes = state.get("effect_hashes", [])
                    execute(
                        db,
                        state["tenant_id"],
                        SYSTEM,
                        action,
                        data,
                        state["run_id"] + "-" + str(index),
                        expected_effect=hashes[index] if index < len(hashes) else None,
                    )
                    completed += 1
            except RuleError as exc:
                # The command transaction was rolled back. Persist a separate review item
                # so the error cannot disappear into an execution log.
                with Session.begin() as db:
                    tenant = tenant_lock(db, state["tenant_id"])
                    current = load(db, tenant)
                    record_automation_exception(current, action, str(exc), state["run_id"] + "-" + str(index))
                    save(db, tenant, current)
                skipped.append(action + ": " + str(exc))
        return {"completed": completed, "skipped": skipped}

    builder = StateGraph(RunState)
    builder.add_node("plan", plan)
    builder.add_node("apply_commands", apply_commands)
    builder.add_edge(START, "plan")
    builder.add_edge("plan", "apply_commands")
    builder.add_edge("apply_commands", END)
    return builder.compile(checkpointer=checkpointer)
