"""Opt-in language interpretation. Returns editable suggestions only."""

import json
import re
from urllib.parse import urlparse

import httpx
from fastapi import Depends, HTTPException

from .agent_goals import REFERENCE, Goal, interpret
from .agent_language import clauses, normalize
from .auth import role, staff
from .config import settings
from .db import database
from .domain import require
from .repository import tenant_lock

EXAMPLES = {
    "draft": "Draft POs",
    "submit": "Create and submit POs",
    "source": "Create RFQs",
    "invite": "Create and send RFQs",
    "award": "Award quote and submit",
    "replenish": "Handle shortages",
    "forecast": "Forecast reorders",
    "rfqSend": "Send open RFQs",
    "dispatch": "Send approved POs",
    "chase": "Chase overdue deliveries",
    "remind": "Send RFQ reminders",
    "ack": "Send acknowledgement reminders",
}


def validate_suggestion(original, answer):
    tasks = answer.get("tasks") if isinstance(answer, dict) else None
    require(isinstance(tasks, list) and 1 <= len(tasks) <= 8, "Please clarify the tasks and document IDs.")
    # Only canonicalize fully understood clauses. An unknown modifier can restrict
    # scope, so neither a similar label nor matching document counts are sufficient.
    parts = clauses(re.sub(r" and (?=nudge suppliers on delayed deliveries$)", ";", original, flags=re.I))
    require(len(parts) == len(tasks), "Task count changed. Specify each task separately.")
    result = []
    for source, task in zip(parts, tasks, strict=True):
        require(isinstance(task, dict) and set(task) == {"action", "ids"}, "Unknown task structure.")
        key, ids = task["action"], task["ids"]
        require(
            isinstance(key, str)
            and key in EXAMPLES
            and isinstance(ids, list)
            and len(ids) <= 10
            and all(isinstance(i, str) and REFERENCE.fullmatch(i) for i in ids),
            "Unsupported action or scope.",
        )
        sentence = EXAMPLES[key] + (" for " + ", ".join(ids) if ids else "")
        parsed = interpret(Goal(instruction=sentence))
        require(parsed and parsed[0] == key, "Clarify the requested action.")
        expected = interpret(Goal(instruction=normalize(source)))
        require(
            expected is not None and expected == parsed,
            "Action, scope or conditions changed. Specify the exact operation and document IDs.",
        )
        result.append(sentence)
    return "\n".join(result)


def routes(router):
    @router.post("/goals/interpret")
    def interpret_request(body: Goal, user=Depends(staff), db=Depends(database)):
        role(user, "admin", "buyer")
        require(not body.references, "Enter references inline for each task before requesting a rewrite.")
        cfg = settings()
        require(
            cfg.agent_model_url and cfg.agent_model_name and user.tenant_id in cfg.agent_model_companies,
            "Language service unavailable for this company.",
        )
        require(
            tenant_lock(db, user.tenant_id, read_only=True).settings.get("aiProcessingConsent") is True,
            "Company AI consent is required.",
        )
        db.rollback()
        url = urlparse(cfg.agent_model_url)
        require(
            url.scheme == "https"
            and url.hostname
            and not url.username
            and not url.password
            and not url.query
            and not url.fragment,
            "Use a configured HTTPS language service.",
        )
        require(not body.references, "Put references in the instruction before requesting suggestions.")
        require(
            not re.search(
                r"\d|[$€£%]|(?:\b(?:except|unless|not|never|excluding|only|limit|under|without|if|don't|avoid|skip|before|after)\b|إلا|بدون|فقط|لا )",
                REFERENCE.sub("", body.instruction),
                re.I,
            ),
            "Keep numeric limits, exclusions and conditions explicit. Use the direct preview or narrow by document ID.",
        )
        prompt = (
            "Translate the user's English or Arabic procurement request into JSON with a tasks array. "
            "Use exactly action and ids for each task, preserving every explicit document ID. "
            "An empty IDs list means every eligible document. Use it only for a clearly broad request. "
            "Never invent an action, reference or permission. If any constraint, name, item, "
            "condition or operation cannot be represented return an empty tasks list. "
            "Preserve order. Catalog " + json.dumps(EXAMPLES)
        )
        headers = {"Authorization": "Bearer " + cfg.agent_model_key} if cfg.agent_model_key else {}
        try:
            response = httpx.post(
                cfg.agent_model_url,
                timeout=15,
                headers=headers,
                json={
                    "model": cfg.agent_model_name,
                    "temperature": 0,
                    "max_tokens": 500,
                    "response_format": {"type": "json_object"},
                    "messages": [
                        {"role": "system", "content": prompt},
                        {"role": "user", "content": body.instruction},
                    ],
                },
            )
            response.raise_for_status()
            answer = json.loads(response.json()["choices"][0]["message"]["content"])
        except (httpx.HTTPError, ValueError, KeyError, IndexError, TypeError):
            raise HTTPException(
                502, "Language service unavailable. Edit the task or choose an example."
            ) from None
        return {"suggestion": validate_suggestion(body.instruction, answer)}
