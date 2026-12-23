"""
Mem-Mini: memory for voice AI and AI hardware. One SQLite file per person.

    write     every 5 turns and at hang-up, in the background: pull out facts, drop the
              unimportant, skip what is already known
    store     one SQLite file: facts, episodes, the profile, how to talk with this person
    retrieve  at the start of a call load the profile; after each thing the person says,
              attach the 3 closest memories, by meaning, on this machine (no model call)
    dream     once a night: merge repeats, retire outdated facts, rewrite the profile

    memory.py    the Memory class: ties one call to everything below. Start here.
    settings.py  the few things you choose: the names, the file, the background model
    embed.py     a sentence -> numbers, so memories are found by meaning
    model.py     one background question to the model, answered in JSON
    store.py     the SQLite tables
    write.py     facts from a call, the call summary, something seen
    retrieve.py  what is known at the start of a call, and the search after each sentence
    dream.py     the nightly tidy
    cli.py       try it by typing:  mem-mini chat | show | dream
"""
from .embed import warm_up
from .memory import Memory
from .settings import Settings

__all__ = ["Memory", "Settings", "warm_up"]
