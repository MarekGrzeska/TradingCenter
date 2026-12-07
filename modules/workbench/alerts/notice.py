"""The push an agent's write sends the operator (`alerts-rules`, "Zapis agenta jest zgłaszany operatorowi pushem"). Not a
fire: no history row, no hourly ceiling, no retry — a report of what an agent did, sent once, with its outcome returned to
the agent, which tells the operator in the conversation either way."""

from __future__ import annotations

import asyncio
import logging

from .delivery import to_devices
from .push import NOT_CONFIGURED, body_of

log = logging.getLogger(__name__)

# The agent's turn waits on this; a slow Apple is reported, not waited out.
TIMEOUT_SECONDS = 10.0

DONE = {
    "created": "Agent założył regułę",
    "replaced": "Agent zmienił regułę",
    "enabled": "Agent włączył regułę",
    "disabled": "Agent wyłączył regułę",
    "deleted": "Agent usunął regułę",
}


async def agent_wrote(state, *, what: str, name: str, rule_id: int | None) -> str:
    """One sentence on whether the operator's phone was told. `rule_id` is `None` for a rule that is gone."""
    pusher = getattr(state, "pusher", None)
    if pusher is None:
        return f"the operator was not told by push: {NOT_CONFIGURED} (ALERTS_APNS_* not set)"
    link = f"tradingcenter://alerts/rules/{rule_id}" if rule_id is not None else "tradingcenter://alerts"
    try:
        landed, wait, last = await asyncio.wait_for(
            to_devices(state.pool, pusher, title=DONE[what], body=body_of(name), link=link), TIMEOUT_SECONDS
        )
    except TimeoutError:
        return f"the operator was not told by push: APNs did not answer within {TIMEOUT_SECONDS:.0f} s"
    except Exception as err:  # noqa: BLE001 - the write stands whatever the push does
        log.warning("the push about an agent's write failed: %s", err)
        return f"the operator was not told by push: {type(err).__name__}"
    if landed is None:
        return "the operator was not told by push: no device is registered"
    if landed:
        return f"the operator was told by push on {landed} device(s)"
    return f"the operator was not told by push: {wait or last or 'every device was refused'}"
