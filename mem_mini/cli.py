"""
Look at and try a memory file without a voice call.

    mem-mini chat     type as the user; an empty line hangs up
    mem-mini show     every memory in the file
    mem-mini dream    run dreaming (the nightly consolidation) now

chat goes through the same steps as a real call. Only ears and mouth are missing.
The replies come from the same endpoint and model as the background jobs (settings.py).
"""
import asyncio
import sys

import httpx

from . import retrieve, store
from .memory import Memory
from .settings import Settings

PERSONA = ("You are {assistant}, a voice assistant on a call with {user}. "
           "Reply the way people talk: one to three short sentences, no lists.")


def model_or_exit() -> None:
    """chat and dream need a model. Say so in one line, not in a traceback."""
    s = Settings()
    missing = [name for name, value in (("MEM_MINI_API_KEY", s.api_key), ("MEM_MINI_MODEL", s.model)) if not value]
    if missing:
        sys.exit("Set " + " and ".join(missing) + " first (see the README).")


def show() -> None:
    memory = Memory()
    db = memory.db
    print("== core (who they are) ==\n" + (retrieve.profile_text(db) or "(empty until the first night)"))
    how = store.latest(db, "procedural")
    print("\n== procedural (how to talk) ==\n" + (how["content"] if how else "(empty until the first night)"))
    print("\n== semantic (facts) ==")
    for f in store.facts(db):
        print(f"  [{f['id']}] {retrieve.day(f['at'])}  {f['kind']:9} {f['content']}")
    print("\n== episodic (what happened) ==")
    for e in store.episodes(db):
        print(f"  [{e['id']}] {retrieve.day(e['at'])}  {e['kind']:11} {e['content']}")
    calls, t_in, t_out = db.execute(
        "SELECT COUNT(*), COALESCE(SUM(tokens_in), 0), COALESCE(SUM(tokens_out), 0) FROM spend").fetchone()
    print(f"\n== spend ==\n  {calls} background model calls, {t_in} tokens in, {t_out} tokens out")
    memory.close()


async def chat() -> None:
    memory = Memory()
    s = memory.s
    messages = [{"role": "system", "content": s.fill(PERSONA) + "\n\n" + memory.opening()}]
    async with httpx.AsyncClient(timeout=60, headers={"Authorization": "Bearer " + s.api_key}) as client:
        # typed in another thread, so the background writes keep going while you think
        while text := (await asyncio.to_thread(input, "you > ")).strip():
            recalled = memory.recall(text)
            if recalled:
                print(f"\033[90m{recalled.strip()}\033[0m")
            messages.append({"role": "user", "content": text + recalled})
            r = await client.post(s.base_url.rstrip("/") + "/chat/completions",
                                  json={"model": s.model, "messages": messages, **s.extra})
            r.raise_for_status()
            answer = r.json()["choices"][0]["message"]["content"]
            messages.append({"role": "assistant", "content": answer})
            memory.heard(text)
            memory.said(answer)
            print(f"{memory.assistant} > {answer}")
    print("(hung up, saving memory...)")
    await memory.finish()


async def night() -> None:
    memory = Memory()
    print("Dreamed." if await memory.dream() else "Nothing new since the last night, skipped.")
    memory.close()


def main() -> None:
    command = sys.argv[1] if len(sys.argv) > 1 else ""
    if command in ("chat", "dream"):
        model_or_exit()
    if command == "chat":
        asyncio.run(chat())
    elif command == "show":
        show()
    elif command == "dream":
        asyncio.run(night())
        show()
    else:
        print(__doc__)


if __name__ == "__main__":
    main()
