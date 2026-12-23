<div align="center">

<img src=".github/banner.svg" alt="Mem-Mini" width="800">

Memory for voice AI and AI hardware. In code that stays readable.

</div>

# Mem-Mini

A long-term memory system for voice agents and AI hardware: extraction, retrieval, and dreaming, all in one SQLite file.

Retrieval is an embedding search on your own machine. It takes a few milliseconds and makes no LLM call, so memory adds no latency to the reply. Extraction and dreaming run asynchronously, off the hot path.

It is about 700 lines of Python, comments included. You can read all of it in an afternoon.

## 🚀 Quick start

You need Python 3.10 or newer, and a key for any OpenAI-compatible chat endpoint.

```bash
pip install git+https://github.com/LeonDing319/Mem-Mini.git

export MEM_MINI_API_KEY=your-key
export MEM_MINI_BASE_URL=https://api.deepseek.com
export MEM_MINI_MODEL=deepseek-flash

mem-mini chat
```

Type as the user. An empty line hangs up, and what you said is saved to `memory.sqlite` in the current folder. The first run downloads a small embedding model (about 90 MB) once.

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

A handful of calls, at the moments a voice agent already has:

```python
from mem_mini import Memory, warm_up

warm_up()                                         # once, when your program starts

# a call connects
memory = Memory(assistant="Nova", user="Sam", path="sam.sqlite")
system_prompt = YOUR_PERSONA + "\n\n" + memory.opening()

# the person finishes a sentence
reply = your_llm(text + memory.recall(text))      # retrieval: a few ms, no LLM call

# both sides have spoken
memory.heard(text)
memory.said(reply)                                # returns at once, extraction is async

# hang-up
await memory.finish()
```

`Memory` lives in your asyncio loop, next to the rest of the call. For Pipecat there is a ready piece in [`examples/pipecat_bot.py`](examples/pipecat_bot.py).

Dreaming, once a night, with no call going on:

```python
memory = Memory(path="sam.sqlite")
await memory.dream()
memory.close()
```

## ✨ Features

* **Zero LLM calls on the hot path**: retrieval is an embedding similarity search over every memory, on your machine. No network round trip and no model call before the reply.
* **Asynchronous extraction**: every 5 turns and at hang-up, a background job extracts what the user revealed and filters out passing moments. A job that fails is logged and never breaks a call.
* **Deduplication and conflict resolution**: a new fact is matched against stored ones by embedding, and the model then decides to add, skip, or update. A renamed puppy updates the old fact and does not add a second puppy.
* **Four memory types**:
  * **Semantic memory**: lasting facts, like "Has a puppy named Bobo".
  * **Episodic memory**: what happened, timestamped. A summary of each call, and things the user looked at.
  * **Core memory**: the user profile, with interests that are reinforced or decay over time.
  * **Procedural memory**: what works when talking with this user, like "Story first, then the facts".
* **Hot cache**: core memory, procedural memory, and the last call's summary are loaded into the system prompt once, when the call connects.
* **Dreaming**: offline memory consolidation, once a night. It merges duplicates, invalidates outdated facts, reinforces and decays interests, rewrites core memory, and updates procedural memory. It is atomic: if any step fails, yesterday's version stays.
* **No hallucinated memories**: the instructions that come with `opening()` tell your agent to admit a gap and never invent a memory.
* **Multimodal episodes**: on a device with a camera, `memory.saw(question, answer)` stores what the user looked at, and `opening(camera=True)` loads the latest ones.
* **Model-agnostic**: extraction and dreaming go to any OpenAI-compatible endpoint with JSON mode. Your live LLM stays your own choice.
* **Token accounting**: every background LLM call logs its token usage in the file, so you can work out what memory costs per user or per device.
* **Single-file storage**: one SQLite file per user, embeddings included. No vector database and no server. Back it up by copying it.

## ⏱️ The memory lifecycle of a call

```text
call connects     opening()   hot cache: core + procedural memory, last call summary   -> system prompt
user turn ends    recall()    retrieval: top 3 by embedding similarity                 -> injected into that turn
agent turn ends   said()      extraction every 5 turns: extract, filter, deduplicate   -> semantic memory   (async)
hang-up           finish()    extraction of the remaining turns, then a call summary   -> episodic memory   (async)
night             dream()     dreaming: consolidate, invalidate, reinforce and decay   -> core + procedural memory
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

Pass them to `Memory(...)` or set them as environment variables.

| `Memory(...)` | Environment variable | What it is | Default |
|---|---|---|---|
| `path` | `MEM_MINI_PATH` | The SQLite file, one per user | `memory.sqlite` |
| `assistant` | `MEM_MINI_ASSISTANT` | What your agent is called | `the assistant` |
| `user` | `MEM_MINI_USER` | Who it talks with | `the user` |
| `base_url` | `MEM_MINI_BASE_URL` | Endpoint for extraction and dreaming | `https://api.openai.com/v1` |
| `api_key` | `MEM_MINI_API_KEY` | Its key | |
| `model` | `MEM_MINI_MODEL` | A small, fast model is enough | |
| `extra` | `MEM_MINI_EXTRA` | Extra request fields, as JSON | `{}` |
| | `MEM_MINI_EMBED` | The embedding model, from [fastembed's list](https://qdrant.github.io/fastembed/examples/Supported_Models/) | `sentence-transformers/all-MiniLM-L6-v2` |

With DeepSeek, `MEM_MINI_EXTRA='{"thinking": {"type": "disabled"}}'` makes extraction and dreaming faster and cheaper.

## 📟 On hardware

Mem-Mini runs in the Python process that runs your agent: a server, or a Linux board. A microcontroller such as an ESP32 stays the ears and the mouth and talks to that process. Give each device its own file with `path`.

## 🚧 Limits

* One file is one user. There is no multi-tenancy and nothing is shared between users.
* It is English out of the box. For other languages, set `MEM_MINI_EMBED` to a multilingual model before the first memory is written. With `paraphrase-multilingual-MiniLM-L12-v2`, the right memory came back first on a handful of Chinese sentences. That is as far as it has been tried.
* Extraction and dreaming have only been run on DeepSeek so far.
* It has not been run on a Raspberry Pi or another small board yet.
* Dreaming runs when you run it. Use a scheduler such as cron.
* This is version 0.1. The file layout may still change.

## 🗺️ Reading the code

Start with `memory.py`, then follow a call.

| File | What it does |
|---|---|
| [`memory.py`](mem_mini/memory.py) | The `Memory` class: the lifecycle of one call |
| [`retrieve.py`](mem_mini/retrieve.py) | Retrieval: the hot cache at the start of a call, and the embedding search after each user turn |
| [`write.py`](mem_mini/write.py) | Extraction: facts, deduplication, the call summary, things seen |
| [`dream.py`](mem_mini/dream.py) | Dreaming: the nightly consolidation |
| [`store.py`](mem_mini/store.py) | The schema: semantic, episodic, core, procedural, spend |
| [`embed.py`](mem_mini/embed.py) | Local text embeddings |
| [`model.py`](mem_mini/model.py) | One background LLM call, answered in JSON |
| [`settings.py`](mem_mini/settings.py) | The few things you choose |
| [`cli.py`](mem_mini/cli.py) | `mem-mini chat`, `show`, `dream` |

The tests need no API key:

```bash
git clone https://github.com/LeonDing319/Mem-Mini.git
cd Mem-Mini
uv run pytest
```

## 🛠️ Stack

Python, SQLite, [fastembed](https://github.com/qdrant/fastembed) for the embeddings, and httpx. MIT licensed.
