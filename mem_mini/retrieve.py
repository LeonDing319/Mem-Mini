"""
Reading memory. Two moments, neither asks the model whether to look:

    start of a call        load the profile, how to talk with this person, and the last call's
                           summary once; they stay in the agent's instructions for the whole call
    after each sentence    compare what was just said with every fact and episode, by meaning,
                           on this machine (a few ms); attach the 3 closest
"""
import json
import time

import numpy as np

from . import store
from .embed import embed

# The 3 closest memories are attached if they pass a low floor, and the agent's own model
# decides which of them fit the reply. A high bar was tried first and lost one memory in
# four: small embedding models rank memories well, but their scores cannot tell "related"
# from "not related" sharply. The floor only keeps memories away from plain "okay" and "bye".
FLOOR = 0.20
MAX_RECALL = 3
SAME_FACT = 0.30      # closer than this to a new fact: may be the same fact, let the model decide
RECENT_SEEN = 10      # how many of the latest things looked at are loaded at the start

# Goes first in what the agent is told at the start of a call.
USING_MEMORY = (
    "Below is what you remember about {user} from earlier calls. Sometimes what they say is "
    "followed by a note in square brackets: those are more of your own memories, looked up "
    "for that moment, and they are true. Use a memory when it fits what is being said, the "
    "way a friend would, and never recite them. If you are asked about something from the "
    "past and it is neither below nor in the note, say honestly that you do not remember. "
    "Never make one up."
)

# Put after a sentence, followed by the memories closest to it.
NOTE = "\n\n[Your own memories that may relate to this. Use what fits, leave out the rest]\n"


def day(at: float) -> str:
    return time.strftime("%d %b %Y", time.localtime(at))


def profile_text(db) -> str:
    """The core profile as plain lines, or '' before the first night."""
    row = store.latest(db, "core")
    if not row:
        return ""
    core = json.loads(row["content"])
    interests = ", ".join(f"{name} ({level})" for name, level in core["interests"].items())
    return core["about"] + (f"\nInterests: {interests}" if interests else "")


def hot_cache(db, s, camera: bool = False) -> str:
    """Everything the agent should already know when the call connects. With camera, also
    the last things looked at, so a new one can be linked to them without a search."""
    parts = [f"Today is {day(time.time())}."]
    if not store.facts(db) and not store.episodes(db):
        return parts[0] + f"\n\nThis is your first call with {s.user}. You have no memories of them yet."
    if profile := profile_text(db):
        parts.append(f"What you know about {s.user}:\n" + profile)
    if how := store.latest(db, "procedural"):
        parts.append(f"How to talk with {s.user}:\n" + how["content"])
    if calls := store.episodes(db, kind="call"):
        parts.append(f"Your last call ({day(calls[-1]['at'])}): {calls[-1]['content']}")
    seen = store.episodes(db, kind="observation")[-RECENT_SEEN:]
    if camera and seen:
        parts.append(f"What {s.user} looked at lately:\n" + "\n".join(
            f"- {day(e['at'])}: {e['content']}" for e in seen))
    return "\n\n".join(parts)


def _closest(text: str, rows: list, at_least: float) -> list[tuple[float, object]]:
    """Rows whose meaning is close enough to the text, as (score, row), closest first."""
    if not rows:
        return []
    vecs = np.frombuffer(b"".join(r["vec"] for r in rows), dtype=np.float32).reshape(len(rows), -1)
    scores = vecs @ embed([text])[0]
    found = [(float(s), r) for s, r in zip(scores, rows) if s >= at_least]
    return sorted(found, key=lambda x: x[0], reverse=True)


def search(db, said: str) -> list[str]:
    """The 3 memories closest to what was just said. Empty when nothing is near."""
    found = _closest(said, store.facts(db) + store.episodes(db), FLOOR)
    lines = []
    for _, r in found[:MAX_RECALL]:
        happened = "category" in r.keys()          # an episode has a time worth telling
        lines.append(f"On {day(r['at'])}: {r['content']}" if happened else r["content"])
    return lines


def similar_facts(db, content: str) -> list:
    """Facts already stored that may say the same thing as a new one."""
    return [r for _, r in _closest(content, store.facts(db), SAME_FACT)[:3]]
