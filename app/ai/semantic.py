"""Bounded local MiniLM inference. Run python -m app.ai.semantic to provision."""
import hashlib
import logging
import os
import tempfile
import time
from collections import OrderedDict
from concurrent.futures import ThreadPoolExecutor, TimeoutError
from functools import lru_cache
from pathlib import Path
from threading import Lock

MODEL = "sentence-transformers/all-MiniLM-L6-v2"
REVISION = "1110a243fdf4706b3f48f1d95db1a4f5529b4d41"
ROOT = Path(__file__).resolve().parents[2] / ".minilm"
WEIGHTS = "onnx/model_quint8_avx2.onnx"
FILES = {
    WEIGHTS: "b941bf19f1f1283680f449fa6a7336bb5600bdcd5f84d10ddc5cd72218a0fd21",
    "tokenizer.json": "be50c3628f2bf5bb5e3a7f17b1f74611b2561a3a27eeab05e5aa30f411572037",
}
log = logging.getLogger("uvicorn.error.matching")
_pool = ThreadPoolExecutor(max_workers=1, thread_name_prefix="matching")
_lock = Lock()
_cache = OrderedDict()
TIMEOUT = 12


def digest(path):
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def provision(download):
    for name, expected in FILES.items():
        path = ROOT / Path(name).name
        if path.exists() and digest(path) == expected:
            continue
        if not download:
            raise FileNotFoundError(name)
        import requests
        ROOT.mkdir(exist_ok=True)
        url = f"https://huggingface.co/{MODEL}/resolve/{REVISION}/{name}"
        with tempfile.TemporaryDirectory(dir=ROOT) as tmp:
            part = Path(tmp) / "download"
            with requests.get(url, stream=True, timeout=(4, 10)) as response:
                response.raise_for_status()
                with part.open("wb") as target:
                    for chunk in response.iter_content(65536):
                        target.write(chunk)
            if digest(part) != expected:
                raise ValueError("Unexpected MiniLM file digest")
            part.replace(path)


@lru_cache(maxsize=1)
def encoder():
    start = time.monotonic()
    provision(os.getenv("MINILM_DOWNLOAD", os.getenv("RENDER", "")).lower() in ("true", "1"))
    import onnxruntime as ort
    from tokenizers import Tokenizer
    tokenizer = Tokenizer.from_file(str(ROOT / "tokenizer.json"))
    tokenizer.enable_truncation(max_length=256)
    tokenizer.no_padding()
    opts = ort.SessionOptions()
    opts.intra_op_num_threads = opts.inter_op_num_threads = 1
    opts.enable_cpu_mem_arena = False
    opts.enable_mem_pattern = False
    session = ort.InferenceSession(str(ROOT / Path(WEIGHTS).name), opts,
                                   providers=["CPUExecutionProvider"])
    log.info("INT8 MiniLM loaded in %.2fs", time.monotonic() - start)
    return tokenizer, session


def vectors(texts):
    import numpy as np
    keys = [hashlib.sha256(t.encode()).digest() for t in texts]
    missing = {key: text for key, text in zip(keys, texts) if key not in _cache}
    result = {}
    for key in keys:
        if key in _cache:
            _cache.move_to_end(key)
            result[key] = _cache[key]
    if missing:
        tokenizer, session = encoder()
        # Dynamic INT8 scales depend on batch neighbors. Encode independently
        # so a cached passage always has the same representation.
        for key, text in missing.items():
            token = tokenizer.encode(text)
            inputs = {name: np.asarray([getattr(token, attr)], dtype=np.int64)
                      for name, attr in (("input_ids", "ids"), ("attention_mask", "attention_mask"),
                                         ("token_type_ids", "type_ids"))}
            hidden = session.run(None, inputs)[0]
            # Single unpadded input, so every token contributes to mean pooling.
            vector = hidden[0].mean(axis=0)
            vector /= max(np.linalg.norm(vector), 1e-12)
            result[key] = _cache[key] = vector
            if len(_cache) > 512:
                _cache.popitem(last=False)
    return np.stack([result[k] for k in keys])


def _compare(queries, passages):
    start = time.monotonic()
    try:
        return vectors(queries) @ vectors(passages).T
    finally:
        import psutil
        log.info("Matching took %.3fs, RSS %.1f MiB", time.monotonic() - start,
                 psutil.Process().memory_info().rss / 1048576)


def similarities(queries, passages):
    if not queries or not passages or not _lock.acquire(blocking=False):
        return None
    # A timeout stops waiting, not native execution. Keep the slot until completion.
    try:
        future = _pool.submit(_compare, queries, passages)
    except RuntimeError:
        _lock.release()
        return None
    future.add_done_callback(lambda _: _lock.release())
    try:
        return future.result(timeout=TIMEOUT)
    except TimeoutError:
        log.warning("MiniLM exceeded %ss. Using lexical matching.", TIMEOUT)
    except Exception as exc:
        log.warning("MiniLM unavailable (%s). Using lexical matching.", type(exc).__name__)
    return None


if __name__ == "__main__":
    provision(True)
