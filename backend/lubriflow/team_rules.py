"""Time-limited cover, reporting lines and independent team configuration review."""

from datetime import date, timedelta
from .domain import require, today
from .models import now, uid
from .team_access import policy


def substitute(people, owner, day):
    person = people.get(owner, {})
    other = person.get("deputy")
    if (
        other
        and other in people
        and people[other]["role"] == person["role"]
        and person.get("fromDay", "") <= day <= person.get("untilDay", "")
    ):
        return other
    return None


def escalation(people, owner, due, day):
    if not due or due >= day:
        return []
    days = (date.fromisoformat(day) - date.fromisoformat(due)).days
    chain = []
    for _ in range(min(3, 1 + (days - 1) // 2)):
        owner = people.get(owner, {}).get("manager")
        if not owner or owner not in people or owner in chain:
            break
        chain.append(owner)
    return chain


def coverage(db, c, people, b):
    if not b.deputy:
        return dict(deputy="", fromDay="", untilDay="")
    require(
        b.deputy != b.id and b.deputy in people and people[b.deputy]["role"] == people[b.id]["role"],
        "Choose a different active colleague in the same role.",
    )
    require(
        b.fromDay
        and b.untilDay
        and b.fromDay <= b.untilDay <= b.fromDay + timedelta(days=89)
        and b.untilDay.isoformat() >= today(),
        "Enter an active or future interval of at most 90 days.",
    )
    person = people[b.deputy]
    require(person.get("department", "") == b.department, "Cover must belong to the same department.")
    require(
        policy(db, c, b.deputy, person["role"]) == policy(db, c, b.id, person["role"])
        and b.policy == people[b.id].get("policy", ""),
        "Save role changes separately and choose a colleague with matching permissions.",
    )
    require(
        not person.get("deputy")
        or person.get("untilDay", "") < b.fromDay.isoformat()
        or person.get("fromDay", "") > b.untilDay.isoformat(),
        "Overlapping chains of substitutes are not allowed.",
    )
    for other in people.values():
        require(
            other.get("deputy") != b.id
            or other["untilDay"] < b.fromDay.isoformat()
            or other["fromDay"] > b.untilDay.isoformat(),
            "Another colleague depends on this employee for cover.",
        )
    return dict(deputy=b.deputy, fromDay=b.fromDay.isoformat(), untilDay=b.untilDay.isoformat())


def review_config(db, c, people, u, b, read, write):
    """Stage changes when two reviewers exist. Preserve the exact proposal and before image."""
    if b.action == "decision":
        item = read(db, c, "proposal", b.id)
        require(item.get("status") == "Pending", "Review is unavailable or has already been decided.")
        require(
            b.note and b.status in {"Approved", "Rejected", "Withdrawn"},
            "Choose a decision and enter a reason.",
        )
        if b.status == "Withdrawn":
            require(item["maker"] == u.id, "Only the author can withdraw.")
        else:
            require(item["maker"] != u.id, "Another administrator must decide.")
        write(
            db,
            c,
            "proposal",
            b.id,
            dict(item, status=b.status, checker=u.id, reason=b.note, decided=now().isoformat()),
        )
        if b.status != "Approved":
            return None, b.id
        require(
            people.get(item["maker"], {}).get("role") == "admin", "Author no longer has administrator access."
        )
        command = type(b).model_validate(item["command"])
        require(command.action in ("person", "policy"), "Invalid proposal.")
        require(
            not command.id or read(db, c, command.action, command.id) == item["previous"],
            "The original record changed. Reject and resubmit.",
        )
        require(item["expires"] > now().isoformat(), "Review expired. Reject and resubmit.")
        return command.model_copy(update={"version": b.version}), None
    if b.action not in ("person", "policy"):
        return b, None
    admins = [p for p in people.values() if p["role"] == "admin"]
    if len(admins) < 2:
        from .config import settings

        require(
            settings().environment != "production", "Add a second active administrator to review changes."
        )
        return b, None
    previous = read(db, c, b.action, b.id) if b.id else {}
    if b.action == "person":
        require(b.id in people, "Choose an active employee.")
    key = uid()
    write(
        db,
        c,
        "proposal",
        key,
        dict(
            maker=u.id,
            status="Pending",
            previous=previous,
            command=b.model_dump(mode="json"),
            created=now().isoformat(),
            expires=(now() + timedelta(days=2)).isoformat(),
        ),
    )
    return None, key


def active_cover(db, c, people):
    day = today()
    for person in people.values():
        substitute_id = substitute(people, person["id"], day)
        if not substitute_id:
            continue
        other = people[substitute_id]
        if person.get("department", "") == other.get("department", "") and policy(
            db, c, other["id"], other["role"]
        ) == policy(db, c, person["id"], person["role"]):
            person["cover"] = substitute_id
