"""Text embeddings: Azure OpenAI when configured, else a deterministic hashing fallback (dev only)."""
import hashlib
import logging
import math
import re

from dsd_common.metrics import record_llm

from .settings import settings

DIM = 1536
log = logging.getLogger(__name__)
_azure = None


def hash_embed(text: str) -> list[float]:
    """Deterministic bag-of-words + bigram hashing into DIM dims, L2-normalised. Dev fallback only."""
    toks = re.findall(r"[a-z0-9%]+", text.lower())
    feats = toks + [f"{a}_{b}" for a, b in zip(toks, toks[1:], strict=False)]
    v = [0.0] * DIM
    for f in feats:
        h = int.from_bytes(hashlib.sha1(f.encode()).digest()[:8], "big")
        v[h % DIM] += 1.0 if (h >> 63) & 1 else -1.0
    n = math.sqrt(sum(x * x for x in v)) or 1.0
    return [x / n for x in v]


def _client():
    global _azure
    if _azure is None:
        from langchain_openai import AzureOpenAIEmbeddings
        _azure = AzureOpenAIEmbeddings(
            azure_endpoint=settings.azure_openai_endpoint, api_key=settings.azure_openai_api_key,
            api_version=settings.azure_openai_api_version, azure_deployment=settings.azure_openai_embed,
        )
    return _azure


async def embed(text: str) -> list[float]:
    if not (settings.azure_openai_endpoint and settings.azure_openai_api_key):
        log.warning("AZURE_OPENAI_* not set: using hashing embedding fallback")
        record_llm("memory_embeddings", "unconfigured")
        return hash_embed(text)
    try:
        vec = await _client().aembed_query(text)
    except Exception:
        record_llm("memory_embeddings", "error")
        raise
    record_llm("memory_embeddings", "ok")
    return vec
