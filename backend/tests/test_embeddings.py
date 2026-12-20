"""The embeddings come from DeepInfra, or from the same model on Cloudflare."""

import json

import httpx
import pytest
from openai import OpenAI

from app.services.embeddings import (
    CLOUDFLARE_BATCH_SIZE,
    DIMENSIONS,
    CloudflareEmbedder,
    DeepInfraEmbedder,
    hosted_embedder,
)
from scripts.setup_check import check_model


def test_deepinfra_is_used_when_it_has_a_key() -> None:
    assert type(hosted_embedder("key", "account", "token")) is DeepInfraEmbedder
    assert type(hosted_embedder("", "account", "token")) is CloudflareEmbedder
    assert type(hosted_embedder("key", "", "")) is DeepInfraEmbedder


def test_cloudflare_request() -> None:
    sent = []

    def answer(request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content)
        sent.append((str(request.url), request.headers["authorization"], body["model"], len(body["input"])))
        data = [
            {"object": "embedding", "index": index, "embedding": [float(text)] * DIMENSIONS}
            for index, text in enumerate(body["input"])
        ]
        return httpx.Response(200, json={"object": "list", "model": body["model"], "data": data[::-1]})

    embedder = CloudflareEmbedder("account", "token")
    embedder._client = OpenAI(
        api_key="token",
        base_url=embedder._client.base_url,
        http_client=httpx.Client(transport=httpx.MockTransport(answer)),
    )
    count = CLOUDFLARE_BATCH_SIZE + 3
    vectors = embedder.embed([str(number) for number in range(count)])

    assert [vector[0] for vector in vectors] == [float(number) for number in range(count)]
    url = "https://api.cloudflare.com/client/v4/accounts/account/ai/v1/embeddings"
    assert sent == [
        (url, "Bearer token", "@cf/baai/bge-m3", CLOUDFLARE_BATCH_SIZE),
        (url, "Bearer token", "@cf/baai/bge-m3", 3),
    ]


def test_another_model_is_refused() -> None:
    with pytest.raises(ValueError, match="not like BGE-M3"):
        check_model([[1.0, 0.0], [1.0, 0.1], [1.0, 0.2], [1.0, 0.3]])
