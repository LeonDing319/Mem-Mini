"""
Mem-Mini in a Pipecat voice bot. Not a whole bot: the five places where memory touches one.
Tried with Pipecat 1.18.

    1  the program starts     load the embedding model
    2  a call starts          what is already known goes into the system prompt
    3  the person finishes    the closest memories are attached to that sentence (Recall)
    4  each side finishes     memory hears the line; every 5 turns it saves facts in the background
    5  hang-up                the turns left over and the call summary are saved

In your bot, after you have made the two aggregators:

    user_turns, assistant_turns = LLMContextAggregatorPair(context, ...)
    recall, known = remember(user_turns, assistant_turns, transport)
    llm = YourLLMService(..., system_instruction=YOUR_PERSONA + "\\n\\n" + known)
    pipeline = Pipeline([transport.input(), stt, user_turns, recall, llm, tts,
                         transport.output(), assistant_turns])
"""
import asyncio

from pipecat.frames.frames import LLMContextFrame
from pipecat.processors.frame_processor import FrameProcessor

from mem_mini import Memory, warm_up

warm_up()             # 1
saving = set()        # hang-up writes still running after their call ended


class Recall(FrameProcessor):
    """Sits just before the LLM. When the person has finished a sentence, looks up the
    closest memories (a few ms, no model call) and attaches them to that sentence."""

    def __init__(self, memory: Memory):
        super().__init__()
        self.memory = memory

    async def process_frame(self, frame, direction):
        await super().process_frame(frame, direction)
        if isinstance(frame, LLMContextFrame):
            last = frame.context.messages[-1]
            if last["role"] == "user" and isinstance(last["content"], str):
                last["content"] += self.memory.recall(last["content"])      # 3
        await self.push_frame(frame, direction)


def remember(user_turns, assistant_turns, transport, **choices) -> tuple[Recall, str]:
    """Give one call a memory. Returns the processor to put just before your LLM, and the
    text to add to your system prompt. choices: path, assistant, user... (see settings.py)."""
    memory = Memory(**choices)

    @user_turns.event_handler("on_user_turn_message_added")
    async def heard(aggregator, message):
        memory.heard(message.content)                                       # 4

    @assistant_turns.event_handler("on_assistant_turn_stopped")
    async def said(aggregator, message):
        memory.said(message.content)                                        # 4

    @transport.event_handler("on_client_disconnected")
    async def hung_up(transport, client):
        job = asyncio.create_task(memory.finish())                          # 5
        saving.add(job)               # kept here so it finishes even though the call is over
        job.add_done_callback(saving.discard)

    return Recall(memory), memory.opening()                                 # 3, 2
