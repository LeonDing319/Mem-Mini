"""
One call's link to memory. A voice bot and the typed test chat (cli.py) use it the same way:

    memory = Memory(assistant="Nova", user="Sam")
    memory.opening()        what is already known, for the agent's instructions
    memory.recall(text)     memories related to what was just said, to put after that sentence
    memory.heard(text)      the person finished a sentence
    memory.said(text)       the agent finished its reply  (every 5 turns: facts saved in the background)
    memory.saw(q, a)        optional, a device with a camera: what was looked at and asked
    await memory.finish()   hang-up: the turns left over, then the call summary

Once a night, with no call going on:

    memory = Memory()
    await memory.dream()
    memory.close()
"""
import asyncio
import logging

from . import dream, retrieve, store, write
from .settings import Settings

EVERY_TURNS = 5
log = logging.getLogger("mem_mini")


class Memory:
    def __init__(self, **choices):
        """choices: any field of Settings (path, assistant, user, model...)."""
        self.s = Settings(**choices)
        self.db = store.connect(self.s.path)
        self.user, self.assistant = self.s.speakers()   # as written in the transcript
        self.lines: list[tuple[str, str]] = []   # this call so far: (who, text)
        self.turns = 0                           # a turn: the person speaks, the agent answers
        self.saved_to = 0                        # lines before this were already checked for facts
        self.job: asyncio.Task | None = None     # the background write now running

    def opening(self, camera: bool = False) -> str:
        return self.s.fill(retrieve.USING_MEMORY) + "\n\n" + retrieve.hot_cache(self.db, self.s, camera)

    def recall(self, said: str) -> str:
        """'' when nothing is near. Otherwise a note to put right after the sentence."""
        found = retrieve.search(self.db, said)
        if not found:
            return ""
        log.info("recalled: %s", found)
        return retrieve.NOTE + "\n".join(f"- {m}" for m in found)

    def heard(self, text: str) -> None:
        self.lines.append((self.user, text))

    def said(self, text: str) -> None:
        if not text:                             # the agent only called a tool, it has not spoken yet
            return
        answered = bool(self.lines) and self.lines[-1][0] == self.user
        self.lines.append((self.assistant, text))
        if answered:
            self.turns += 1
            if self.turns % EVERY_TURNS == 0:
                self._save_facts()

    def saw(self, question: str, answer: str) -> None:
        self._after_last_job(write.remember_seen(self.db, self.s, question, answer))

    async def finish(self) -> None:
        if any(who == self.user for who, _ in self.lines):
            self._save_facts()
            self._after_last_job(write.remember_call(self.db, self.s, self.lines))
        if self.job:
            await self.job
        self.close()

    async def dream(self) -> bool:
        return await dream.dream(self.db, self.s)

    def close(self) -> None:
        self.db.close()

    def _save_facts(self) -> None:
        fresh, self.saved_to = self.lines[self.saved_to:], len(self.lines)
        if fresh:
            self._after_last_job(write.remember_facts(self.db, self.s, fresh))

    def _after_last_job(self, work) -> None:
        """Background writes run one at a time, in order. A failed one is logged, never raised:
        memory must not break a call."""
        before = self.job

        async def run():
            if before:
                await before
            try:
                await work
            except Exception as error:
                log.warning("memory write failed: %r", error)

        self.job = asyncio.create_task(run())
