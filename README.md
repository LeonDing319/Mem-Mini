<div align="center">

<img src=".github/banner.svg" alt="Mem-Mini" width="800">

Memory for voice AI and AI hardware. In code that stays readable.

</div>

# Mem-Mini

A memory system for voice agents and AI hardware: write, recall, and a nightly tidy, all in one SQLite file.

Recall is a lookup on your own machine. It takes a few milliseconds and never calls a model, so remembering does not slow the conversation down. Everything that needs a model runs in the background.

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

The grey note in square brackets is what memory hands to the model for that one sentence. Two more commands:

```bash
mem-mini show     # everything in the file
mem-mini dream    # run the nightly tidy now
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
reply = your_llm(text + memory.recall(text))      # a few ms, no model call

# both sides have spoken
memory.heard(text)
memory.said(reply)                                # returns at once

# hang-up
await memory.finish()
```

`Memory` lives in your asyncio loop, next to the rest of the call. For Pipecat there is a ready piece in [`examples/pipecat_bot.py`](examples/pipecat_bot.py).

Once a night, with no call going on:

```python
memory = Memory(path="sam.sqlite")
await memory.dream()
memory.close()
```

## ✨ Features

* **Never in the way of the reply**: recall compares what was just said with every memory, by meaning, on your machine. No network, no model call. Writing happens in the background, every 5 turns and at hang-up. A write that fails is logged and never breaks a call.
* **One SQLite file per person**: no vector database and no server. Back it up by copying it, and open it with any SQLite tool.
* **Four kinds of memory**:
  * **Semantic**: lasting facts, like "Has a puppy named Bobo".
  * **Episodic**: what happened, with the time. A short summary of each call, and things the person looked at.
  * **Core**: who the person is, with interests that rise and fade.
  * **Procedural**: what works when talking with this person, like "Story first, then the facts".
* **Writes that think first**: one model call lists what was revealed and drops passing moments. Facts that look like a stored one are found by embedding, and the model then says add, skip, or update. A renamed puppy changes the old fact and does not add a second puppy.
* **A nightly tidy**: merges repeats, retires outdated facts, raises and lowers interests, rewrites the profile, and updates how to talk. If any step fails, yesterday's version stays.
* **Says so when it does not know**: the instructions that come with `opening()` tell your agent to admit a gap and never invent a memory.
* **A camera is welcome**: on a device that can see, `memory.saw(question, answer)` keeps what was looked at, and `opening(camera=True)` brings the latest ones back.
* **Any model**: the background jobs go to any OpenAI-compatible endpoint with JSON mode. Your live LLM stays your own choice.
* **The cost is in the file**: every background model call saves its token counts, so you can work out what memory costs per person or per device.

## ⏱️ How a call uses it

```text
call connects       opening()   profile, how to talk, the last call's summary   -> your system prompt
person finishes     recall()    the 3 closest memories, by meaning              -> after that sentence
agent finishes      said()      every 5 turns: extract, filter, dedupe          -> semantic     (background)
hang-up             finish()    the turns left over, then a call summary        -> episodic     (background)
night               dream()     merge, retire, interests, profile, how to talk  -> core, procedural
```

How long `recall()` takes, measured on an Apple M1 Pro laptop:

| Memories in the file | `recall()`, median | File size |
|---|---|---|
| 200 | 3 ms | 0.4 MB |
| 2,000 | 14 ms | 4 MB |
| 10,000 | 80 ms | 21 MB |

It reads every memory on each search. That keeps the code small, and it is sized for what one person tells one agent.

## ⚙️ Settings

Pass them to `Memory(...)` or set them as environment variables.

| `Memory(...)` | Environment variable | What it is | Default |
|---|---|---|---|
| `path` | `MEM_MINI_PATH` | The SQLite file, one per person | `memory.sqlite` |
| `assistant` | `MEM_MINI_ASSISTANT` | What your agent is called | `the assistant` |
| `user` | `MEM_MINI_USER` | Who it talks with | `the user` |
| `base_url` | `MEM_MINI_BASE_URL` | Endpoint for the background jobs | `https://api.openai.com/v1` |
| `api_key` | `MEM_MINI_API_KEY` | Its key | |
| `model` | `MEM_MINI_MODEL` | A small, fast model is enough | |
| `extra` | `MEM_MINI_EXTRA` | Extra request fields, as JSON | `{}` |
| | `MEM_MINI_EMBED` | The embedding model, from [fastembed's list](https://qdrant.github.io/fastembed/examples/Supported_Models/) | `sentence-transformers/all-MiniLM-L6-v2` |

With DeepSeek, `MEM_MINI_EXTRA='{"thinking": {"type": "disabled"}}'` makes the background jobs faster and cheaper.

## 📟 On hardware

Mem-Mini runs in the Python process that runs your agent: a server, or a Linux board. A microcontroller such as an ESP32 stays the ears and the mouth and talks to that process. Give each device its own file with `path`.

## 🚧 Limits

* One file is one person. There are no accounts and nothing is shared between people.
* It is English out of the box. For other languages, set `MEM_MINI_EMBED` to a multilingual model before the first memory is written. With `paraphrase-multilingual-MiniLM-L12-v2`, the right memory came back first on a handful of Chinese sentences. That is as far as it has been tried.
* The background jobs have only been run on DeepSeek so far.
* It has not been run on a Raspberry Pi or another small board yet.
* The nightly tidy runs when you run it. Use a scheduler such as cron.
* This is version 0.1. The file layout may still change.

## 🗺️ Reading the code

Start with `memory.py`, then follow a call.

| File | What it does |
|---|---|
| [`memory.py`](mem_mini/memory.py) | The `Memory` class: ties one call to everything below |
| [`retrieve.py`](mem_mini/retrieve.py) | What is known at the start of a call, and the search after each sentence |
| [`write.py`](mem_mini/write.py) | Facts from a call, the call summary, something seen |
| [`dream.py`](mem_mini/dream.py) | The nightly tidy |
| [`store.py`](mem_mini/store.py) | The SQLite tables |
| [`embed.py`](mem_mini/embed.py) | A sentence becomes numbers, so memories are found by meaning |
| [`model.py`](mem_mini/model.py) | One background question to the model, answered in JSON |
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
