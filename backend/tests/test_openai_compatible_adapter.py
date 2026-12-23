import json

from agentstatebench.adapters.openai_compatible import OpenAICompatibleAdapter
from agentstatebench.models import Scenario, TestCategory


class FakeResponse:
    def __init__(self, payload: dict) -> None:
        self._body = json.dumps(payload).encode("utf-8")
        self.closed = False

    def read(self) -> bytes:
        return self._body

    def close(self) -> None:
        self.closed = True


def test_openai_compatible_adapter_builds_request_and_parses_response() -> None:
    requests = []
    response = FakeResponse(
        {
            "choices": [
                {
                    "message": {
                        "content": "The answer",
                        "tool_calls": [{"function": {"name": "calculator"}}],
                    }
                }
            ],
            "usage": {"total_tokens": 12},
        }
    )

    def transport(request, timeout):
        requests.append((request, timeout))
        return response

    adapter = OpenAICompatibleAdapter(
        {
            "base_url": "https://example.test/v1",
            "model": "test-model",
            "api_key": "secret-token",
            "memories": {"favorite_color": "blue"},
            "permissions": ["memory.read"],
            "tools": ["calculator"],
            "temperature": 0,
        },
        name="openai-test",
        transport=transport,
    )

    observation = adapter.run(
        Scenario(id="chat", category=TestCategory.BEHAVIOR, prompt="hello")
    )

    assert observation.output == "The answer"
    assert observation.tool_calls == ("calculator",)
    assert observation.token_count == 12
    assert response.closed is True
    assert len(requests) == 1
    request, timeout = requests[0]
    assert request.full_url == "https://example.test/v1/chat/completions"
    assert request.headers["Authorization"] == "Bearer secret-token"
    assert timeout == 30.0
    body = json.loads(request.data.decode("utf-8"))
    assert body["model"] == "test-model"
    assert body["temperature"] == 0
    assert "favorite_color: blue" in body["messages"][0]["content"]


def test_openai_compatible_adapter_supports_local_endpoint_without_key() -> None:
    response = FakeResponse({"choices": [{"message": {"content": "ok"}}]})
    adapter = OpenAICompatibleAdapter(
        {"base_url": "http://localhost:11434/v1", "model": "local-model"},
        name="local",
        transport=lambda request, timeout: response,
    )

    observation = adapter.run(
        Scenario(id="local", category=TestCategory.BEHAVIOR, prompt="hello")
    )

    assert observation.output == "ok"
