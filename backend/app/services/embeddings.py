"""Embeddings with BGE-M3 (design contract, Section 1).

DeepInfra hosts the model. Cloudflare Workers AI hosts the same model and has
a free daily allowance, so it is used when there is no DeepInfra key. Both
have an OpenAI-compatible endpoint, so the openai package is used. The model
id comes from settings (embedding_model); BAAI/bge-m3 gives 1024 dimensions.
"""

import hashlib
import math
from typing import Protocol

from openai import OpenAI

DEEPINFRA_BASE_URL = "https://api.deepinfra.com/v1/openai"
CLOUDFLARE_BASE_URL = "https://api.cloudflare.com/client/v4/accounts/{account_id}/ai/v1"
DIMENSIONS = 1024
BATCH_SIZE = 64
CLOUDFLARE_BATCH_SIZE = 32  # one request has a limit on its total length


class Embedder(Protocol):
    model: str

    def embed(self, texts: list[str]) -> list[list[float]]: ...


class DeepInfraEmbedder:
    batch_size = BATCH_SIZE

    def __init__(self, api_key: str, model: str = "BAAI/bge-m3"):
        self.model = model
        self._client = OpenAI(api_key=api_key, base_url=DEEPINFRA_BASE_URL)

    def hosted_name(self) -> str:
        return self.model

    def embed(self, texts: list[str]) -> list[list[float]]:
        vectors: list[list[float]] = []
        for start in range(0, len(texts), self.batch_size):
            batch = texts[start : start + self.batch_size]
            response = self._client.embeddings.create(
                model=self.hosted_name(), input=batch, encoding_format="float"
            )
            if len(response.data) != len(batch):
                raise ValueError(f"{self.model} returned {len(response.data)} vectors for {len(batch)} texts")
            vectors.extend(item.embedding for item in sorted(response.data, key=lambda item: item.index))
        for vector in vectors:
            if len(vector) != DIMENSIONS:
                raise ValueError(f"{self.model} returned {len(vector)} dimensions, expected {DIMENSIONS}")
        return vectors


class CloudflareEmbedder(DeepInfraEmbedder):
    batch_size = CLOUDFLARE_BATCH_SIZE

    def __init__(self, account_id: str, api_token: str, model: str = "BAAI/bge-m3"):
        self.model = model
        self._client = OpenAI(
            api_key=api_token, base_url=CLOUDFLARE_BASE_URL.format(account_id=account_id), max_retries=4
        )

    def hosted_name(self) -> str:
        """BAAI/bge-m3 is called @cf/baai/bge-m3 there."""
        return f"@cf/{self.model.lower()}"


def hosted_embedder(
    deepinfra_api_key: str, cloudflare_account_id: str, cloudflare_api_token: str, model: str = "BAAI/bge-m3"
) -> DeepInfraEmbedder:
    """DeepInfra when it has a key, else Cloudflare when it has both values."""
    if not deepinfra_api_key and cloudflare_account_id and cloudflare_api_token:
        return CloudflareEmbedder(cloudflare_account_id, cloudflare_api_token, model)
    return DeepInfraEmbedder(deepinfra_api_key, model)


class FakeEmbedder:
    """Deterministic vectors for tests: the same text always gives the same
    unit vector, and different texts are almost orthogonal. Never used for
    real data."""

    model = "fake"

    def embed(self, texts: list[str]) -> list[list[float]]:
        return [self._vector(text) for text in texts]

    @staticmethod
    def _vector(text: str) -> list[float]:
        values: list[float] = []
        counter = 0
        while len(values) < DIMENSIONS:
            digest = hashlib.sha256(f"{counter}:{text}".encode()).digest()
            values.extend((byte - 127.5) / 127.5 for byte in digest)
            counter += 1
        values = values[:DIMENSIONS]
        norm = math.sqrt(sum(value * value for value in values))
        return [value / norm for value in values]


def to_pgvector(vector: list[float]) -> str:
    """Text form of a vector, cast with ::extensions.vector in SQL."""
    return "[" + ",".join(f"{value:.7g}" for value in vector) + "]"
