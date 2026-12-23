"""
Run with:  uv run pytest

No API key needed: the background model is replaced by a scripted one. The embedding model
is the real one (downloaded once, about 90 MB).
"""
import asyncio
import json

import pytest

from mem_mini import Memory, dream, retrieve, store, write

BOBO = {"extract": {"facts": [{"content": "Has a puppy named Bobo", "kind": "family"}]},
        "call summary": {"summary": "Talked about the new puppy Bobo. Mood: happy."}}


@pytest.fixture
def scripted(monkeypatch):
    """Replace the background model. answers: step name -> the JSON it gives back.
    Returns the list of (step, prompt) it was asked."""
    def install(answers: dict) -> list:
        asked = []

        async def ask(db, s, step, prompt):
            asked.append((step, prompt))
            if isinstance(answers[step], Exception):
                raise answers[step]
            return answers[step]

        monkeypatch.setattr(write, "ask", ask)
        monkeypatch.setattr(dream, "ask", ask)
        return asked
    return install


def new(tmp_path, **choices) -> Memory:
    return Memory(path=str(tmp_path / "sam.sqlite"), assistant="Nova", user="Sam", **choices)


async def one_call(memory: Memory, turns: int = 1) -> None:
    for _ in range(turns):
        memory.heard("I got a puppy, his name is Bobo.")
        memory.said("A puppy! What is Bobo like?")
    await memory.finish()


def test_first_call_knows_nothing(tmp_path):
    opening = new(tmp_path).opening()
    assert "first call with Sam" in opening
    assert "never recite" in opening            # how to use memory comes with it


def test_a_call_leaves_facts_and_a_summary(tmp_path, scripted):
    asked = scripted(BOBO)
    asyncio.run(one_call(new(tmp_path)))
    db = store.connect(str(tmp_path / "sam.sqlite"))
    assert [f["content"] for f in store.facts(db)] == ["Has a puppy named Bobo"]
    assert [e["content"] for e in store.episodes(db, kind="call")] == [BOBO["call summary"]["summary"]]
    extract = dict(asked)["extract"]
    assert "Nova" in extract and "Sam: I got a puppy" in extract      # your names reach the prompt


def test_facts_are_saved_every_five_turns_without_waiting(tmp_path, scripted):
    asked = scripted(BOBO)

    async def call():
        memory = new(tmp_path)
        for _ in range(5):
            memory.heard("I got a puppy, his name is Bobo.")
            memory.said("A puppy! What is Bobo like?")
        assert asked == []                       # said() returned at once: nothing ran yet
        await memory.job                         # the background write, started by the 5th turn
        assert [step for step, _ in asked] == ["extract"]
        await memory.finish()

    asyncio.run(call())


def test_recall_finds_by_meaning_and_stays_quiet(tmp_path, scripted):
    scripted(BOBO)
    asyncio.run(one_call(new(tmp_path)))
    memory = new(tmp_path)                       # a new call, the same file
    assert "Your last call" in memory.opening()
    assert "Bobo" in memory.recall("My dog chewed my shoe again")      # no word in common with the fact
    assert memory.recall("Okay, bye!") == ""


def test_a_changed_fact_is_updated_not_doubled(tmp_path, scripted):
    scripted(BOBO)
    asyncio.run(one_call(new(tmp_path)))
    scripted({**BOBO,
              "extract": {"facts": [{"content": "Renamed the puppy to Max", "kind": "family"}]},
              "dedupe": {"action": "update", "id": 1, "content": "Has a puppy named Max (used to be Bobo)"}})
    asyncio.run(one_call(new(tmp_path)))
    db = store.connect(str(tmp_path / "sam.sqlite"))
    assert [f["content"] for f in store.facts(db)] == ["Has a puppy named Max (used to be Bobo)"]


def test_a_failed_write_never_breaks_the_call(tmp_path, scripted):
    scripted({"extract": RuntimeError("the model is down"), "call summary": RuntimeError("still down")})
    asyncio.run(one_call(new(tmp_path)))         # finish() returns, nothing is raised
    db = store.connect(str(tmp_path / "sam.sqlite"))
    assert store.facts(db) == [] and store.episodes(db) == []


def test_something_seen_is_remembered(tmp_path, scripted):
    scripted({**BOBO, "observation": {"thing": "kingfisher", "category": "bird"}})

    async def call():
        memory = new(tmp_path)
        memory.saw("What bird is that?", "That is a kingfisher.")
        await one_call(memory)

    asyncio.run(call())
    opening = new(tmp_path).opening(camera=True)
    assert "What Sam looked at lately" in opening and "kingfisher (bird)" in opening


TIDY = {"dream tidy": {"merge": [{"ids": [1, 2], "content": "Has a puppy named Bobo who chews shoes", "kind": "family"}],
                       "outdated": [3]},
        "dream profile": {"about": "Sam has a puppy named Bobo and wants to be a pilot.", "interests": {"dogs": "strong"}},
        "dream procedural": {"rules": ["Story first, then the facts"]}}


def messy(tmp_path) -> Memory:
    memory = new(tmp_path)
    with memory.db as db:
        for fact in ("Has a puppy named Bobo", "Bobo chews shoes", "Wants to be a doctor", "Wants to be a pilot"):
            store.add_fact(db, fact, "other")
        store.add_episode(db, "Talked about Bobo. A story worked.", "call")
    return memory


def test_dream_merges_retires_and_writes_the_profile(tmp_path, scripted):
    scripted(TIDY)
    memory = messy(tmp_path)
    assert asyncio.run(memory.dream()) is True
    assert sorted(f["content"] for f in store.facts(memory.db)) == [
        "Has a puppy named Bobo who chews shoes", "Wants to be a pilot"]
    opening = memory.opening()
    assert "wants to be a pilot" in opening and "dogs (strong)" in opening and "Story first" in opening
    assert asyncio.run(memory.dream()) is False  # nothing new since: skipped, no model call


def test_a_failed_dream_keeps_yesterday(tmp_path, scripted):
    scripted({**TIDY, "dream profile": RuntimeError("the model is down")})
    memory = messy(tmp_path)
    with pytest.raises(RuntimeError):
        asyncio.run(memory.dream())
    assert len(store.facts(memory.db)) == 4      # the merge of step 1 was rolled back too
    assert retrieve.profile_text(memory.db) == ""
