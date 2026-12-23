<div align="center">

<img src=".github/banner.svg" alt="Mem-Mini" width="800">

Memory for voice AI and AI hardware. In code that stays readable.

</div>

# Mem-Mini

A memory system for voice agents and AI hardware. Write in the background, retrieve in milliseconds, dream at night.

A voice agent has a few hundred milliseconds to answer, and memory should not take any of them. Mem-Mini retrieves with an embedding search on your own machine and adds zero LLM calls before the reply.

* **Write, off the hot path.** Every 5 turns and at hang-up, a background pass extracts what the user revealed, filters out passing moments, and decides whether each fact is new, already known, or an update.
* **Retrieve, in milliseconds.** A hot cache when the call connects, then the top 3 memories by embedding similarity after every user turn.
* **Dream, once a night.** Consolidation merges duplicates, invalidates outdated facts, and rewrites the user profile.
* **Semantic + episodic + core + procedural memory.** In one SQLite file per user. No vector database, no server.
* **About 700 lines of Python,** comments included. You can read all of it in an afternoon.

## 🚀 Quick start

You need Python 3.10 to 3.14, and a key for any OpenAI-compatible chat endpoint.

```bash
pip install git+https://github.com/LeonDing319/Mem-Mini.git

export MEM_MINI_API_KEY=your-key
export MEM_MINI_BASE_URL=https://api.deepseek.com
export MEM_MINI_MODEL=deepseek-flash

mem-mini chat
```

Type as the user. An empty line hangs up, and what you said is written to `memory.sqlite` in the current folder. Saving takes a few seconds. The first run downloads a small embedding model (about 90 MB) once; the Hugging Face notice about unauthenticated requests is harmless.

Run `mem-mini chat` again and it remembers. A real session, shortened:

```text
$ mem-mini chat
you > Hi! I just got a puppy, his name is Bobo.
Assistant > Oh, congratulations! Bobo is such a cute name. What kind of puppy is he?
you > He's a beagle, three months old.
Assistant > A beagle puppy, how adorable! How's he settling in so far?
you >
(hung up, saving memory...)

$ mem-mini chat
you > My dog chewed my shoe again.
[Your own memories that may relate to this. Use what fits, leave out the rest]
- Got a puppy named Bobo, a three-month-old beagle
Assistant > Oh no, Bobo's already back at it? Which shoe did he get this time?
you > Do you remember my cat's name?
Assistant > I don't remember you having a cat. The only pet I've got on file is Bobo, your beagle puppy.
```

The grey note in square brackets is the retrieved context, injected into that one user turn. Two more commands:

```bash
mem-mini show     # inspect every memory in the file
mem-mini dream    # run dreaming (memory consolidation) now
```

## 🔌 Use it in your agent

```python
import asyncio
from mem_mini import Memory, warm_up

warm_up()                                     # once, when your program starts


async def call():
    memory = Memory(assistant="Nova", user="Sam", path="sam.sqlite")
    system_prompt = YOUR_PERSONA + "\n\n" + memory.opening()    # the hot cache

    while text := await next_user_turn():
        reply = await your_llm(system_prompt, text + memory.recall(text))   # retrieve
        memory.heard(text)
        memory.said(reply)                    # write: returns at once

    await memory.finish()                     # hang-up: write what is left, then close


asyncio.run(call())
```

* `opening()`, `recall()`, `heard()` and `said()` are plain calls, made inside a running asyncio loop. Only `finish()` and `dream()` are awaited.
* `recall()` returns `""`, or a note that starts with a blank line, so it can be added straight to the user's text.
* The write is a task in the same loop. Keep your LLM call awaited, or the write cannot run until hang-up.
* `finish()` makes a few LLM calls, takes several seconds, and closes the file. Run it as a task if hang-up must return at once, and make a new `Memory` for the next call.

For Pipecat there is a ready piece in [`examples/pipecat_bot.py`](examples/pipecat_bot.py), tried with Pipecat 1.18.

Dreaming, once a night, with no call going on:

```python
memory = Memory(path="sam.sqlite")
await memory.dream()
memory.close()
```

## ✨ Features

**Write**

* **Extraction**: one LLM call lists what the user revealed about themselves and filters out passing moments, like a sneeze or today's weather.
* **Deduplication and conflict resolution**: each new fact is matched against stored ones by embedding. Nothing alike, and it is added with no LLM call. Something alike, and the LLM decides: add, skip, or update.
* **Call summaries**: at hang-up, a short summary goes into episodic memory: the topic, the mood, what was left unfinished, and what worked.
* **Multimodal episodes**: on a device with a camera, `memory.saw(question, answer)` stores what the user looked at, and `opening(camera=True)` loads the latest ones.
* **Never blocks, never breaks a call**: every write is asynchronous. One that fails is logged and nothing else happens.

**Retrieve**

* **Hot cache**: core memory, procedural memory, and the last call's summary go into the system prompt once, when the call connects.
* **Per-turn retrieval**: after each user turn, an embedding similarity search over every memory returns the top 3 and injects them into that turn. No network round trip and no LLM call.
* **No hallucinated memories**: the instructions that come with `opening()` tell your agent to admit a gap and never invent a memory.

**Dream**

* **Consolidation**: merges duplicates and invalidates facts that a newer one has replaced.
* **A profile that moves**: interests are reinforced when they come up again and decay when they do not. Core memory is rewritten every night.
* **Learns how to talk**: procedural memory is updated from how the user reacted in the day's calls.
* **Atomic**: if any step fails, nothing is saved and yesterday's version stays.

**Store**

* **Four memory types**: semantic (lasting facts), episodic (what happened, timestamped), core (the user profile), procedural (what works when talking with this user).
* **Single-file storage**: one SQLite file per user, embeddings included. Back it up by copying it.
* **Model-agnostic**: write and dream go to any OpenAI-compatible endpoint with JSON mode. Your live LLM stays your own choice.
* **Token accounting**: every background LLM call logs its token usage in the file, so you can work out what memory costs per user or per device.

## ⏱️ The memory lifecycle of a call

```text
call connects     opening()   hot cache: core + procedural memory, last call summary   -> system prompt
user turn ends    recall()    retrieve: top 3 by embedding similarity                  -> injected into that turn
agent turn ends   said()      write every 5 turns: extract, filter, deduplicate        -> semantic memory   (async)
hang-up           finish()    write the remaining turns, then a call summary           -> episodic memory   (async)
night             dream()     dream: consolidate, invalidate, reinforce and decay      -> core + procedural memory
```

Working memory, the conversation going on right now, stays in your agent's own context window.

Retrieval latency, measured on an Apple M1 Pro laptop:

| Memories in the file | `recall()`, median | File size |
|---|---|---|
| 200 | 3 ms | 0.4 MB |
| 2,000 | 14 ms | 4 MB |
| 10,000 | 80 ms | 21 MB |

Retrieval is a brute-force scan with no index. That keeps the code small, and it is sized for what one user tells one agent.

## ⚙️ Settings

Pass them to `Memory(...)` or set them as environment variables. Arguments win. `chat` and `dream` need the key and the model.

| `Memory(...)` | Environment variable | What it is | Default |
|---|---|---|---|
| `path` | `MEM_MINI_PATH` | The SQLite file, one per user | `memory.sqlite` |
| `assistant` | `MEM_MINI_ASSISTANT` | What your agent is called | `the assistant` |
| `user` | `MEM_MINI_USER` | How memory refers to the user: a name or a role | `the user` |
| `base_url` | `MEM_MINI_BASE_URL` | Endpoint for write and dream | `https://api.openai.com/v1` |
| `api_key` | `MEM_MINI_API_KEY` | Its key | |
| `model` | `MEM_MINI_MODEL` | A small, fast model is enough | |
| `extra` | `MEM_MINI_EXTRA` | Extra request fields, as JSON | `{}` |
| | `MEM_MINI_EMBED` | The embedding model, from [fastembed's list](https://qdrant.github.io/fastembed/examples/Supported_Models/) | `sentence-transformers/all-MiniLM-L6-v2` |
| | `FASTEMBED_CACHE_PATH` | Where the embedding model is kept | `~/.cache/fastembed` |

With DeepSeek, `MEM_MINI_EXTRA='{"thinking": {"type": "disabled"}}'` turns thinking off for write and dream, which cuts their output tokens.

## 📟 On hardware

Mem-Mini runs in the Python process that runs your agent: a server, or a Linux board. A microcontroller such as an ESP32 stays the ears and the mouth and talks to that process. Give each device its own file with `path`.

## 🚧 Limits

* One file is one user. There is no multi-tenancy and nothing is shared between users.
* It is English out of the box. For other languages, set `MEM_MINI_EMBED` to a multilingual model before the first memory is written. With `paraphrase-multilingual-MiniLM-L12-v2`, the right memory came back first on a handful of Chinese sentences. That is as far as it has been tried.
* Write and dream have only been run on DeepSeek so far.
* It has not been run on a Raspberry Pi or another small board yet.
* Dreaming runs when you run it. Use a scheduler such as cron.
* This is version 0.1. The file layout may still change.

## 🗺️ Reading the code

Start with `memory.py`, then follow a call.

| File | What it does |
|---|---|
| [`memory.py`](mem_mini/memory.py) | The `Memory` class: the lifecycle of one call |
| [`retrieve.py`](mem_mini/retrieve.py) | Retrieve: the hot cache at the start of a call, and the embedding search after each user turn |
| [`write.py`](mem_mini/write.py) | Write: extraction, deduplication, the call summary, things seen |
| [`dream.py`](mem_mini/dream.py) | Dream: the nightly consolidation |
| [`store.py`](mem_mini/store.py) | The schema: semantic, episodic, core, procedural, spend |
| [`embed.py`](mem_mini/embed.py) | Local text embeddings |
| [`model.py`](mem_mini/model.py) | One background LLM call, answered in JSON |
| [`settings.py`](mem_mini/settings.py) | The few things you choose |
| [`cli.py`](mem_mini/cli.py) | `mem-mini chat`, `show`, `dream` |

The tests need no API key. They run with [uv](https://docs.astral.sh/uv/):

```bash
git clone https://github.com/LeonDing319/Mem-Mini.git
cd Mem-Mini
uv run pytest
```

## 🛠️ Stack

Python, SQLite, [fastembed](https://github.com/qdrant/fastembed) for the embeddings, and httpx. MIT licensed.
