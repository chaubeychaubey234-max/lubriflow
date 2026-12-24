"""Custom profiles can narrow a company role, never increase its authority."""

from fastapi import HTTPException
from .models import TeamEntry
from .domain import PERMISSIONS
from .accounting import ACTIONS


def choices(role):
    return sorted(set(PERMISSIONS.get(role, ())) | (set(ACTIONS) if role == "finance" else set()))


def policy(db, company, person, role):
    profile = db.get(TeamEntry, (company, "person", person))
    if not profile or not profile.data.get("policy") or role == "admin":
        return None
    item = db.get(TeamEntry, (company, "policy", profile.data["policy"]))
    if not item or item.data["base"] != role:
        return []
    return sorted(set(choices(role)).intersection(item.data["actions"]))


def enforce(db, user, action):
    actions = policy(db, user.tenant_id, user.id, user.role)
    if actions is not None and action not in actions:
        raise HTTPException(403, "This action is outside your custom role.")


def check_decision(db, company, actor, state, action, data):
    """Optional extra checks. Existing separation and route rules remain authoritative."""
    from .domain import get, require, dec
    from .approval_policy import base_value

    if action in ("approvePR", "rejectPR"):
        request = get(state, "requisitions", data["id"])
        creator = db.get(TeamEntry, (company, "person", request["createdBy"]))
        if creator and creator.data.get("managerReview"):
            require(creator.data["manager"] == actor["id"], "This requisition requires its assigned manager.")
    if action == "approve" and actor["role"] != "system":
        profile = db.get(TeamEntry, (company, "person", actor["id"]))
        if profile and profile.data.get("ceiling"):
            order = get(state, "orders", data["id"])
            require(
                base_value(order) <= dec(profile.data["ceiling"]),
                "This order exceeds your personal approval limit.",
            )
