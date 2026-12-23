<div align="center">

<img src=".github/banner.svg" alt="Mem-Mini" width="800">

Memory for voice AI and AI hardware. In code that stays readable.

</div>

# Mem-Mini

A memory system for voice agents and AI hardware. Write in the background, retrieve in milliseconds, dream at night.

A voice agent has a few hundred milliseconds to answer, and memory should not take any of them. Mem-Mini retrieves with an embedding search on your own machine and adds zero LLM calls before the reply.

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

The note in square brackets is the retrieved memory, injected into that one user turn. `mem-mini show` prints everything in the file, and `mem-mini dream` runs dreaming now.

## ✨ Features

* **Write**: every 5 turns and at hang-up, a background pass extracts what the user revealed, drops passing moments, and decides whether each fact is new, already known, or an update.
* **Retrieve**: a hot cache when the call connects, then the top 3 memories by embedding similarity after every user turn. 3 ms with 200 memories and 14 ms with 2,000, on an M1 Pro laptop.
* **Dream**: once a night, consolidation merges duplicates, invalidates outdated facts, and rewrites the user profile.
* **Four memory types**: semantic, episodic, core, and procedural.
* **One SQLite file per user**: no vector database and no server.
* **Readable**: about 700 lines of Python, comments included. Start with [`memory.py`](mem_mini/memory.py).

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

`finish()` and `dream()` are awaited; the other calls return at once. For Pipecat there is a ready piece in [`examples/pipecat_bot.py`](examples/pipecat_bot.py).

## ⚙️ Settings

Pass them to `Memory(...)` or set them as environment variables.

| `Memory(...)` | Environment variable | What it is | Default |
|---|---|---|---|
| `path` | `MEM_MINI_PATH` | The SQLite file, one per user | `memory.sqlite` |
| `assistant` | `MEM_MINI_ASSISTANT` | What your agent is called | `the assistant` |
| `user` | `MEM_MINI_USER` | How memory refers to the user | `the user` |
| `base_url` | `MEM_MINI_BASE_URL` | Endpoint for write and dream | `https://api.openai.com/v1` |
| `api_key` | `MEM_MINI_API_KEY` | Its key | |
| `model` | `MEM_MINI_MODEL` | A small, fast model is enough | |

The rest are in [`settings.py`](mem_mini/settings.py).

## 🚧 Limits

* One file is one user.
* English out of the box. Other languages need a multilingual embedding model, set with `MEM_MINI_EMBED`, and are only lightly tried.
* Write and dream have only been run on DeepSeek so far.
* It runs wherever your agent's Python runs: a server or a Linux board. It has not been tried on a Raspberry Pi yet.
* Dreaming runs when you run it. Use a scheduler such as cron.

## 🛠️ Stack

Python, SQLite, [fastembed](https://github.com/qdrant/fastembed), and httpx. MIT licensed.
