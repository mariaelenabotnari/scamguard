"""Labels a text with the fine-tuned narrative model in `ml/models`.

The label means "resembles a known disinformation narrative, worth a human look". It is not a
verdict that a text is false. Without an installed model nothing is labelled, never guessed.
"""

import hashlib
import json
import re
import threading
from collections.abc import Sequence
from pathlib import Path
from typing import Any, Protocol

from app.core.logging import get_logger

logger = get_logger("narrative_model")

BENIGN = "benign"
NARRATIVE_NAMES = {
    "war_russia_mobilisation": "War, Russia and mobilisation",
    "eu_nato_west": "EU, NATO and the West",
    "gov_election_delegitimisation": "Government and elections",
    "other_narrative": "Other narrative",
}

# Same cleaning as ml/scripts/text_clean.py and ml/tools/eval_flag.py; a test compares them.
_URL = re.compile(r"https?://\S+|www\.\S+|t\.me/\S+")
_HANDLE = re.compile(r"@\w+")
_BOILERPLATE = re.compile(
    r"(Detalii aici|Подробнее здесь|Mlive|WTF\?!|Друзья, новый выпуск|Prieteni, noua ediție)[^\n]*",
    re.IGNORECASE,
)
_EMOJI = re.compile("[\U0001f000-\U0001faff\u2600-\u27bf\ufe0f\u200d\u2b00-\u2bff\u2190-\u21ff]+")
_LANGUAGE_SEPARATOR = re.compile(r"\s*\*{3,}\s*")


def clean_for_model(text: str) -> str:
    text = _LANGUAGE_SEPARATOR.split(text)[0]
    for pattern in (_URL, _HANDLE, _BOILERPLATE, _EMOJI):
        text = pattern.sub(" ", text)
    return re.sub(r"\s+", " ", text).strip()


def narrative_name(key: str) -> str:
    return NARRATIVE_NAMES.get(key, key.replace("_", " ").capitalize())


class INarrativeModel(Protocol):
    @property
    def version(self) -> str | None: ...
    def probabilities(self, texts: Sequence[str]) -> list[dict[str, float]]: ...


class NarrativeModel:
    """Loads the model on first use; `version` is None when no usable model is installed."""

    def __init__(self, model_dir: Path) -> None:
        self._dir = model_dir
        self._lock = threading.Lock()
        self._loaded_version: str | None = None
        self._broken_version: str | None = None
        self._parts: tuple[Any, Any, list[str], int] | None = None

    @property
    def version(self) -> str | None:
        """Changes when another model is unpacked in the folder, so old labels aren't reused."""
        meta, weights = self._dir / "scamguard_meta.json", self._dir / "model.safetensors"
        if not meta.is_file() or not weights.is_file():
            return None
        stat = weights.stat()
        digest = hashlib.sha256(meta.read_bytes() + f"{stat.st_size}:{stat.st_mtime_ns}".encode())
        version = digest.hexdigest()[:16]
        return None if version == self._broken_version else version

    def probabilities(self, texts: Sequence[str]) -> list[dict[str, float]]:
        """The probability of every label, for each text."""
        with self._lock:
            tokenizer, model, names, max_length = self._load()
            import torch

            cleaned = [clean_for_model(t) for t in texts]
            result: list[dict[str, float]] = [{} for _ in texts]
            order = sorted(range(len(texts)), key=lambda i: len(cleaned[i]))
            with torch.no_grad():
                for start in range(0, len(order), 32):
                    part = order[start : start + 32]
                    encoded = tokenizer(
                        [cleaned[i] for i in part],
                        truncation=True,
                        padding=True,
                        max_length=max_length,
                        return_tensors="pt",
                    )
                    rows = torch.softmax(model(**encoded).logits, -1).tolist()
                    for i, row in zip(part, rows, strict=True):
                        result[i] = {n: round(p, 5) for n, p in zip(names, row, strict=True)}
            return result

    def _load(self) -> tuple[Any, Any, list[str], int]:
        version = self.version
        if self._parts is None or version != self._loaded_version:
            try:
                from transformers import AutoModelForSequenceClassification, AutoTokenizer

                meta = json.loads((self._dir / "scamguard_meta.json").read_text(encoding="utf-8"))
                names = [str(meta["group_names"][str(label)]) for label in meta["labels"]]
                if BENIGN not in names:
                    raise ValueError("the model has no 'benign' label")
                tokenizer = AutoTokenizer.from_pretrained(self._dir, local_files_only=True)
                model = AutoModelForSequenceClassification.from_pretrained(
                    self._dir, local_files_only=True
                ).eval()
            except Exception:
                # Reported once; until another model is installed the app runs without labels.
                self._broken_version = version
                raise
            self._parts = (tokenizer, model, names, int(meta["max_len"]))
            self._loaded_version = version
            logger.info("Narrative model %s loaded from %s", version, self._dir)
        return self._parts
