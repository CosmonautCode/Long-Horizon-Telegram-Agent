"""Load Hugging Face models from the local cache first, and go online only to download them.

Without this, every load asks huggingface.co whether the model changed, which fills the log
with requests (and 404s for files the model does not have). A leaf module: no ``app`` imports.
"""

from __future__ import annotations

import os
from collections.abc import Callable
from typing import TypeVar

__all__ = ["from_pretrained"]

T = TypeVar("T")


def from_pretrained(loader: Callable[..., T], name: str) -> T:
    """``loader.from_pretrained(name)`` from the cache, or downloaded once if it is not there.

    For a model with only ``.bin`` weights, ``transformers`` otherwise starts a background
    search of huggingface.co for a converted copy on every load; the variable turns that off.
    """
    os.environ.setdefault("DISABLE_SAFETENSORS_CONVERSION", "1")
    try:
        return loader(name, local_files_only=True)
    except OSError:
        return loader(name)
