"""
The few things you choose. Each one can be passed to Memory(...) or set as an environment
variable, so a server or a device can be set up without touching code:

    MEM_MINI_PATH        the SQLite file, one per person        memory.sqlite
    MEM_MINI_ASSISTANT   what your agent is called              the assistant
    MEM_MINI_USER        who it talks with                      the user
    MEM_MINI_BASE_URL    any OpenAI-compatible endpoint         https://api.openai.com/v1
    MEM_MINI_API_KEY     its key
    MEM_MINI_MODEL       the model for the background jobs; a small, fast one is enough
    MEM_MINI_EXTRA       extra request fields as JSON, if your provider needs any

The model is only used in the background (write.py, dream.py). The live reply of your agent
never waits for it.
"""
import json
import os
from dataclasses import dataclass, field


def _env(name: str, default: str = ""):
    return field(default_factory=lambda: os.environ.get("MEM_MINI_" + name, default))


@dataclass
class Settings:
    path: str = _env("PATH", "memory.sqlite")
    assistant: str = _env("ASSISTANT", "the assistant")
    user: str = _env("USER", "the user")
    base_url: str = _env("BASE_URL", "https://api.openai.com/v1")
    api_key: str = _env("API_KEY")
    model: str = _env("MODEL")
    extra: dict = field(default_factory=lambda: json.loads(os.environ.get("MEM_MINI_EXTRA", "{}")))
    kinds: str = "family, interest, goal, work, other"      # the labels a fact can get

    def fill(self, prompt: str, **parts) -> str:
        """Put the two names, and whatever else the prompt needs, into a prompt."""
        return prompt.format(assistant=self.assistant, user=self.user, **parts)

    def speakers(self) -> tuple[str, str]:
        """How the two sides are written at the start of a transcript line:
        'the user', 'Nova' -> ('User', 'Nova')."""
        user, assistant = (name.removeprefix("the ") for name in (self.user, self.assistant))
        return user[0].upper() + user[1:], assistant[0].upper() + assistant[1:]
