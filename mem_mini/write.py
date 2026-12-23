"""
Writing memory. Always in the background, never in the way of the conversation.

    every 5 turns, and at hang-up for the turns left over
        extract   the model lists what the person revealed about themselves
        filter    only what would change a later answer is kept (same model call)
        dedupe    embeddings find stored facts that look alike; the model then says
                  add, skip (already known) or update (it changed)      -> semantic

    at hang-up        a short summary of the call                       -> episodic

    a device with a camera, after each answer about something in view
        what was looked at and asked (one small model call)             -> episodic
"""
from . import retrieve, store
from .model import ask

EXTRACT = """You keep the long-term memory of {assistant}, a voice assistant that talks with {user}.
Below is part of a call. List what {user} revealed about themselves that {assistant} should
still know weeks from now.

Keep: family, friends, pets, interests, plans and dreams, work or school, lasting likes and dislikes.
Drop: passing moments (a sneeze, today's weather), anything only {assistant} said, guesses.
A fact is kept only if knowing it would change how {assistant} answers later.

Write each fact as one short sentence with no subject, like "Has a puppy named Bobo".
When something changed, write the change itself, like "Renamed the puppy from Bobo to Max".
Keep the speaker's own words for names and things. One piece of news is one fact: do not
split it into several, and do not add small details about other people.
kind is one of: {kinds}.
Answer only JSON: {{"facts": [{{"content": "...", "kind": "..."}}]}}. No facts: {{"facts": []}}.

The call:
{call}"""

DEDUPE = """These facts about {user} are already in the memory of {assistant}:
{known}

A new fact came up: "{new}"

Choose one:
"add"     it is about something else than every fact above
          (if it and a fact above describe the same thing, or cannot both be true, it is an update)
"skip"    a fact above already says it
"update"  it changes, replaces or adds detail to one fact above. Give that fact's id and
          one sentence for it: keep the old details that are still true, in the speaker's
          own words, and put in what is new.
          "Lives with his aunt" + "Moved in with his grandfather" -> "Lives with his grandfather (used to live with his aunt)"
          "Likes drawing" + "Draws mostly animals" -> "Likes drawing, mostly animals"
Answer only JSON: {{"action": "add" | "skip" | "update", "id": 0, "content": "..."}}"""

SUMMARY = """Summarise this call for the memory of {assistant} in at most 40 words, as short
notes in the past tense with no names for the speakers, like:
"Talked about the new puppy Bobo. Mood: happy. Unfinished: how to train it. Long explanations lost them, a story worked."
Cover: what was talked about, the mood of {user}, anything left unfinished, and what worked
or did not in the way {assistant} talked, if it showed.
Answer only JSON: {{"summary": "..."}}

The call:
{call}"""

SEEN = """Someone pointed a camera at something and asked {assistant} about it.

The question: "{question}"
The answer: "{answer}"

"thing": what the camera showed, in one to three words, as the answer named it. null if the
answer could not tell what it was, or the question was not about something in view.
"category": one word for its kind: bird, plant, insect, reptile, mammal, fish, food, tool,
building, vehicle, or another fitting word.
Answer only JSON: {{"thing": "...", "category": "..."}}"""


def script(lines: list[tuple[str, str]]) -> str:
    return "\n".join(f"{who}: {text}" for who, text in lines)


async def remember_facts(db, s, lines: list[tuple[str, str]]) -> None:
    """Extract and filter in one model call, then dedupe each fact against what is stored."""
    with db:
        found = await ask(db, s, "extract", s.fill(EXTRACT, kinds=s.kinds, call=script(lines)))
        for fact in found["facts"]:
            await _save_fact(db, s, fact["content"], fact["kind"])


async def _save_fact(db, s, content: str, kind: str) -> None:
    alike = retrieve.similar_facts(db, content)
    if not alike:                                   # nothing like it stored: new, no model call
        return store.add_fact(db, content, kind)
    known = "\n".join(f"[{r['id']}] {r['content']}" for r in alike)
    choice = await ask(db, s, "dedupe", s.fill(DEDUPE, known=known, new=content))
    if choice["action"] == "add":
        store.add_fact(db, content, kind)
    elif choice["action"] == "update" and choice["id"] in [r["id"] for r in alike]:
        store.update_fact(db, choice["id"], choice["content"], kind)


async def remember_call(db, s, lines: list[tuple[str, str]]) -> None:
    with db:
        answer = await ask(db, s, "call summary", s.fill(SUMMARY, call=script(lines)))
        store.add_episode(db, answer["summary"], "call")


async def remember_seen(db, s, question: str, answer: str) -> None:
    """Save what was looked at and asked, as one episode."""
    with db:
        seen = await ask(db, s, "observation", s.fill(SEEN, question=question, answer=answer))
        if seen.get("thing"):
            store.add_episode(db, f"Looked at: {seen['thing']} ({seen['category']}). Asked: {question}",
                              "observation", seen["category"])
