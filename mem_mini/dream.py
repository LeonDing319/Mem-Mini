"""
Dreaming: the nightly tidy, run once while nobody is talking.

    1  merge repeats            several facts about the same thing become one
    2  retire outdated facts    the newer one wins, the older one is marked not valid
    3  adjust interests         came up again and again: stronger; not for two weeks: weaker
    4  write the new profile    today's important things join the old profile
    5  update how to talk       from how the person reacted in today's calls

Three model calls: steps 1 and 2 together, steps 3 and 4 together, step 5 alone.
Skipped when nothing new was remembered since the last night. If any step fails, nothing
is saved and yesterday's version stays.

You decide when night is: run `mem-mini dream` from a scheduler, or call Memory.dream().
"""
import json
import time

from . import retrieve, store
from .model import ask

RECENT_DAYS = 14

TIDY = """These are the facts {assistant} remembers about one person, each with the date it was last
updated. A later date is newer:
{facts}

Tidy them:
"merge"     groups of two or more facts about the very same thing (the same pet, the same
            hobby): give their ids and one sentence that keeps everything still true, in
            the same words. Never join facts about different things or people.
            kind is one of: {kinds}
"outdated"  ids of facts that a newer fact has replaced (wanted to be a doctor, now a pilot)
Leave every other fact alone. Answer only JSON:
{{"merge": [{{"ids": [1, 2], "content": "...", "kind": "..."}}], "outdated": [3]}}"""

PROFILE = """Write the profile that {assistant} keeps of {user}.

Yesterday's profile:
{old}

Facts in memory:
{facts}

What happened in the last {days} days (calls and things looked at):
{episodes}

"about": at most four short sentences: name and age if known, family and pets, dreams, and
last, the one thing from the newest day most worth bringing up next time.
"interests": each interest with a level: strong, medium or weak. Start from yesterday's
levels. One that came up several times in the last {days} days goes up a level. One that
did not come up at all in the last {days} days goes down a level.
Use only what is written above. Answer only JSON:
{{"about": "...", "interests": {{"birds": "strong"}}}}"""

PROCEDURAL = """This is a short list of what works when {assistant} talks with {user}.

The list so far:
{old}

Summaries of the latest calls:
{calls}

Update the list from how {user} reacted: at most five short rules, like "Story first,
then the facts" or "No more than three sentences at a time". Keep a rule that still holds,
change one the calls contradict, add one only if the calls show it.
Answer only JSON: {{"rules": ["..."]}}"""


def _dated(rows) -> str:
    return "\n".join(f"[{r['id']}] ({retrieve.day(r['at'])}) {r['content']}" for r in rows) or "(none)"


async def dream(db, s) -> bool:
    """True if it ran, False if there was nothing new to tidy."""
    last_night = store.latest(db, "core")
    since = last_night["at"] if last_night else 0
    new_episodes = store.episodes(db, since=since)
    if not new_episodes and not any(f["at"] > since for f in store.facts(db)):
        return False

    with db:                                      # all or nothing
        # 1 and 2: merge repeats, retire outdated facts
        tidy = await ask(db, s, "dream tidy", s.fill(TIDY, kinds=s.kinds, facts=_dated(store.facts(db))))
        valid = {f["id"] for f in store.facts(db)}
        for group in tidy.get("merge", []):
            ids = [i for i in group["ids"] if i in valid]
            if len(ids) >= 2:                     # a "merge" of one fact would only rewrite it
                store.retire_facts(db, ids)
                store.add_fact(db, group["content"], group["kind"])
        store.retire_facts(db, tidy.get("outdated", []))

        # 3 and 4: interests up or down, then the new profile
        recent = store.episodes(db, since=time.time() - RECENT_DAYS * 86400)
        core = await ask(db, s, "dream profile", s.fill(
            PROFILE, old=retrieve.profile_text(db) or "(none yet)", facts=_dated(store.facts(db)),
            episodes=_dated(recent), days=RECENT_DAYS))

        # 5: how to talk with this person, only when there was a call to learn from
        calls = [e for e in new_episodes if e["kind"] == "call"]
        if calls:
            how = store.latest(db, "procedural")
            rules = await ask(db, s, "dream procedural", s.fill(
                PROCEDURAL, old=how["content"] if how else "(none yet)", calls=_dated(calls)))
            store.save(db, "procedural", "\n".join(rules["rules"]))

        # saved last, so its time marks the end of this night
        store.save(db, "core", json.dumps({"about": core["about"], "interests": core["interests"]}))
    return True
