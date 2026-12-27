"""Turns texts into vectors, so the same story in other words or another language can be found."""

import threading
from collections.abc import Sequence
from typing import TYPE_CHECKING, Any, Protocol

from app.core.logging import get_logger

if TYPE_CHECKING:
    import numpy as np

logger = get_logger("text_embedder")

MODEL_NAME = "sentence-transformers/paraphrase-multilingual-mpnet-base-v2"


class ITextEmbedder(Protocol):
    name: str

    def is_available(self) -> bool: ...
    def embed(self, texts: Sequence[str]) -> "np.ndarray": ...


class SentenceEmbedder:
    """Uses the model only when it is already on this computer: nothing is downloaded silently."""

    name = MODEL_NAME

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._model: Any = None
        self._tried = False

    def is_available(self) -> bool:
        with self._lock:
            if not self._tried:
                self._tried = True
                try:
                    from sentence_transformers import SentenceTransformer

                    self._model = SentenceTransformer(MODEL_NAME, local_files_only=True)
                    self._model.max_seq_length = 128
                except Exception as exc:
                    logger.warning("Reworded copies won't be found, no sentence model: %s", exc)
            return self._model is not None

    def embed(self, texts: Sequence[str]) -> "np.ndarray":
        import numpy as np

        with self._lock:
            vectors = self._model.encode(
                [" ".join(t.split()) for t in texts],
                batch_size=64,
                normalize_embeddings=True,
                show_progress_bar=False,
            )
        return np.asarray(vectors, dtype=np.float32)
