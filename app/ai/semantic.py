from functools import lru_cache
from threading import Lock
import logging

MODEL = "sentence-transformers/all-MiniLM-L6-v2"
REVISION = "1110a243fdf4706b3f48f1d95db1a4f5529b4d41"
_lock = Lock()


@lru_cache(maxsize=1)
def encoder():
    import torch
    from sentence_transformers import SentenceTransformer
    torch.set_num_threads(min(4, torch.get_num_threads()))
    return SentenceTransformer(MODEL, revision=REVISION, device="cpu", local_files_only=True)


def similarities(queries, passages):
    if not queries or not passages:
        return None
    try:
        with _lock:
            vectors = encoder().encode(queries + passages, batch_size=24,
                                       normalize_embeddings=True, show_progress_bar=False)
            return vectors[:len(queries)] @ vectors[len(queries):].T
    except (ImportError, OSError, RuntimeError, ValueError):
        logging.getLogger(__name__).warning("Local encoder unavailable. Using lexical matching.")
        return None
