"""
Turns a sentence into a row of numbers (an embedding). Two sentences that mean nearly the
same get nearly the same numbers, so a memory can be found by meaning, not by exact words.

A small model that runs on this machine (all-MiniLM-L6-v2: free, a few ms per sentence,
about 90 MB, downloaded once and kept in ~/.cache/fastembed). Chosen by test: of eight small models tried, it kept related
and unrelated sentences furthest apart. It is an English model. For another language set
MEM_MINI_EMBED to a multilingual model from fastembed's list before the first memory is
written: a file keeps the numbers of the model it was written with.
"""
import os
from functools import lru_cache

import numpy as np
from fastembed import TextEmbedding

MODEL = os.environ.get("MEM_MINI_EMBED", "sentence-transformers/all-MiniLM-L6-v2")
CACHE = os.environ.get("FASTEMBED_CACHE_PATH", os.path.expanduser("~/.cache/fastembed"))


@lru_cache(maxsize=1)
def _model() -> TextEmbedding:
    return TextEmbedding(MODEL, cache_dir=CACHE)


def embed(texts: list[str]) -> np.ndarray:
    """One row of numbers per text, scaled to length 1, so the dot product of two rows is
    how close they are in meaning (about 0.1 unrelated, 1.0 the same)."""
    rows = np.array(list(_model().embed(texts)), dtype=np.float32)
    return rows / np.linalg.norm(rows, axis=1, keepdims=True)


def warm_up() -> None:
    """Load the model now (about a second), so the first sentence of the first call does
    not wait for it. Call it once when your program starts."""
    embed(["warm up"])
