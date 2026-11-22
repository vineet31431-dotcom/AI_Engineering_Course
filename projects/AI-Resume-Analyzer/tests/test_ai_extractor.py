import json
from collections.abc import Iterable
from dataclasses import dataclass
from typing import NoReturn, Protocol
from unittest.mock import MagicMock

import httpx
import pytest
from groq import (
    APIConnectionError,
    APITimeoutError,
    PermissionDeniedError,
    RateLimitError,
)
from groq.types.chat.chat_completion_message_param import ChatCompletionMessageParam
from groq.types.chat.completion_create_params import ResponseFormat
from pydantic import ValidationError

import ai_extractor
from models import Candidate


@dataclass
class FakeMessage:
    content: str | None


@dataclass
class FakeChoice:
    message: FakeMessage


@dataclass
class FakeResponse:
    choices: list[FakeChoice]


class FakeCompletionsProtocol(Protocol):
    def create(
        self,
        *,
        model: str,
        messages: Iterable[ChatCompletionMessageParam],
        response_format: ResponseFormat,
    ) -> FakeResponse: ...


@dataclass
class FakeChat:
    completions: FakeCompletionsProtocol


@dataclass
class CapturedRequest:
    model: str | None = None
    messages: list[ChatCompletionMessageParam] | None = None
    response_format: ResponseFormat | None = None


def make_groq_response(content: str | None) -> FakeResponse:
    return FakeResponse(choices=[FakeChoice(message=FakeMessage(content))])


def make_candidate_json(**overrides: object) -> str:
    data: dict[str, object] = {
        "name": "John Doe",
        "email": "john@example.com",
        "skills": ["Python", "SQL"],
        "professional_experience_years": 2.0,
        "internship_experience_years": 0.5,
        "experience_summary": "Worked as a Python developer.",
    }

    data.update(overrides)
    return json.dumps(data)


def test_extract_candidate_returns_candidate(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Valid API response should return a Candidate object."""

    response_content = make_candidate_json()

    class FakeCompletions:
        def create(
            self,
            *,
            model: str,
            messages: Iterable[ChatCompletionMessageParam],
            response_format: ResponseFormat,
        ) -> FakeResponse:
            return make_groq_response(response_content)

    class FakeClient:
        chat = FakeChat(FakeCompletions())

    monkeypatch.setattr(
        ai_extractor,
        "get_groq_client",
        lambda: FakeClient(),
    )

    result = ai_extractor.extract_candidate("Python developer resume")

    assert isinstance(result, Candidate)
    assert result.name == "John Doe"
    assert result.skills == ["Python", "SQL"]


def test_extract_candidate_uses_correct_model_and_schema(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """API request should use the configured model and JSON schema."""

    captured = CapturedRequest()

    class FakeCompletions:
        def create(
            self,
            *,
            model: str,
            messages: Iterable[ChatCompletionMessageParam],
            response_format: ResponseFormat,
        ) -> FakeResponse:
            captured.model = model
            captured.messages = list(messages)
            captured.response_format = response_format
            return make_groq_response(make_candidate_json())

    class FakeClient:
        chat = FakeChat(FakeCompletions())

    monkeypatch.setattr(
        ai_extractor,
        "get_groq_client",
        lambda: FakeClient(),
    )

    ai_extractor.extract_candidate("Python developer resume")

    assert captured.model == ai_extractor.model
    assert captured.response_format == ai_extractor.response_format
    assert captured.messages is not None
    assert captured.messages[0]["role"] == "system"
    assert captured.messages[1]["role"] == "user"


def test_extract_candidate_passes_resume_text_to_api(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Original resume text should be included in the user message."""

    resume_text = "Experienced Python developer with SQL skills."
    captured = CapturedRequest()

    class FakeCompletions:
        def create(
            self,
            *,
            model: str,
            messages: Iterable[ChatCompletionMessageParam],
            response_format: ResponseFormat,
        ) -> FakeResponse:
            captured.model = model
            captured.messages = list(messages)
            captured.response_format = response_format
            return make_groq_response(make_candidate_json())

    class FakeClient:
        chat = FakeChat(FakeCompletions())

    monkeypatch.setattr(
        ai_extractor,
        "get_groq_client",
        lambda: FakeClient(),
    )

    ai_extractor.extract_candidate(resume_text)

    assert captured.messages is not None
    user_message = captured.messages[1]
    assert user_message["role"] == "user"
    assert isinstance(user_message["content"], str)
    assert resume_text in user_message["content"]


def test_missing_api_key_raises_value_error(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Missing API key should produce a clear configuration error."""

    monkeypatch.delenv("GROQ_API_KEY", raising=False)

    with pytest.raises(ai_extractor.ConfigurationError, match="GROQ_API_KEY"):
        ai_extractor.get_groq_client()


def test_groq_client_uses_api_key(monkeypatch: pytest.MonkeyPatch) -> None:
    """Groq client should receive the configured API key."""

    captured: dict[str, str] = {}

    def fake_groq_client(*, api_key: str) -> str:
        captured["api_key"] = api_key
        return "fake-client"

    monkeypatch.setenv("GROQ_API_KEY", "test-api-key")

    monkeypatch.setattr(
        ai_extractor,
        "Groq",
        fake_groq_client,
    )

    result = ai_extractor.get_groq_client()

    assert result == "fake-client"
    assert captured["api_key"] == "test-api-key"


def test_api_exception_propagates(monkeypatch: pytest.MonkeyPatch) -> None:
    """API failures should not silently become successful extractions."""

    class FakeCompletions:
        def create(
            self,
            *,
            model: str,
            messages: Iterable[ChatCompletionMessageParam],
            response_format: ResponseFormat,
        ) -> FakeResponse:
            raise RuntimeError("API unavailable")

    class FakeClient:
        chat = FakeChat(FakeCompletions())

    monkeypatch.setattr(
        ai_extractor,
        "get_groq_client",
        lambda: FakeClient(),
    )

    with pytest.raises(RuntimeError, match="API unavailable"):
        ai_extractor.extract_candidate("Python developer resume")


def test_invalid_json_raises_validation_error(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Invalid JSON should fail Pydantic validation."""

    class FakeCompletions:
        def create(
            self,
            *,
            model: str,
            messages: Iterable[ChatCompletionMessageParam],
            response_format: ResponseFormat,
        ) -> FakeResponse:
            return make_groq_response("{invalid json}")

    class FakeClient:
        chat = FakeChat(FakeCompletions())

    monkeypatch.setattr(
        ai_extractor,
        "get_groq_client",
        lambda: FakeClient(),
    )

    with pytest.raises(ValidationError):
        ai_extractor.extract_candidate("Python developer resume")


def test_invalid_email_is_rejected(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Invalid email should fail Candidate validation."""

    invalid_response = make_candidate_json(email="not-an-email")

    class FakeCompletions:
        def create(
            self,
            *,
            model: str,
            messages: Iterable[ChatCompletionMessageParam],
            response_format: ResponseFormat,
        ) -> FakeResponse:
            return make_groq_response(invalid_response)

    class FakeClient:
        chat = FakeChat(FakeCompletions())

    monkeypatch.setattr(
        ai_extractor,
        "get_groq_client",
        lambda: FakeClient(),
    )

    with pytest.raises(ValidationError):
        ai_extractor.extract_candidate("Python developer resume")


def test_negative_experience_is_rejected(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Negative experience should fail Candidate validation."""

    invalid_response = make_candidate_json(professional_experience_years=-2)

    class FakeCompletions:
        def create(
            self,
            *,
            model: str,
            messages: Iterable[ChatCompletionMessageParam],
            response_format: ResponseFormat,
        ) -> FakeResponse:
            return make_groq_response(invalid_response)

    class FakeClient:
        chat = FakeChat(FakeCompletions())

    monkeypatch.setattr(
        ai_extractor,
        "get_groq_client",
        lambda: FakeClient(),
    )

    with pytest.raises(ValidationError):
        ai_extractor.extract_candidate("Python developer resume")


def test_unexpected_extra_field_is_rejected(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Unexpected fields should fail Candidate validation."""

    invalid_response = make_candidate_json(invented_field="unexpected")

    class FakeCompletions:
        def create(
            self,
            *,
            model: str,
            messages: Iterable[ChatCompletionMessageParam],
            response_format: ResponseFormat,
        ) -> FakeResponse:
            return make_groq_response(invalid_response)

    class FakeClient:
        chat = FakeChat(FakeCompletions())

    monkeypatch.setattr(
        ai_extractor,
        "get_groq_client",
        lambda: FakeClient(),
    )

    with pytest.raises(ValidationError):
        ai_extractor.extract_candidate("Python developer resume")


def test_empty_choices_raise_value_error(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    class FakeCompletions:
        def create(
            self,
            *,
            model: str,
            messages: Iterable[ChatCompletionMessageParam],
            response_format: ResponseFormat,
        ) -> FakeResponse:
            return FakeResponse(choices=[])

    class FakeClient:
        chat = FakeChat(FakeCompletions())

    monkeypatch.setattr(ai_extractor, "get_groq_client", lambda: FakeClient())

    with pytest.raises(ValueError, match="empty response"):
        ai_extractor.extract_candidate("Python developer resume")


def test_none_content_raises_value_error(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    class FakeCompletions:
        def create(
            self,
            *,
            model: str,
            messages: Iterable[ChatCompletionMessageParam],
            response_format: ResponseFormat,
        ) -> FakeResponse:
            return make_groq_response(None)

    class FakeClient:
        chat = FakeChat(FakeCompletions())

    monkeypatch.setattr(ai_extractor, "get_groq_client", lambda: FakeClient())

    with pytest.raises(ValueError, match="empty response content"):
        ai_extractor.extract_candidate("Python developer resume")


def test_empty_resume_text_is_rejected_before_api_call(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def unexpected_client_call() -> NoReturn:
        pytest.fail("Groq client should not be initialized")

    monkeypatch.setattr(ai_extractor, "get_groq_client", unexpected_client_call)

    with pytest.raises(ValueError, match="Resume text cannot be empty"):
        ai_extractor.extract_candidate("   ")


def test_get_groq_client_missing_api_key(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.delenv("GROQ_API_KEY", raising=False)

    with pytest.raises(ai_extractor.ConfigurationError, match="GROQ_API_KEY"):
        ai_extractor.get_groq_client()


def test_api_timeout_exception_propagates(monkeypatch: pytest.MonkeyPatch):
    mock_client = MagicMock()

    def mock_create(*args: object, **kwargs: object) -> None:
        raise APITimeoutError(request=MagicMock())

    mock_client.chat.completions.create.side_effect = mock_create

    monkeypatch.setattr(
        "ai_extractor.get_groq_client",
        lambda: mock_client,
    )

    with pytest.raises(APITimeoutError):
        ai_extractor.extract_candidate("Python developer with 2 years of experience")


def test_api_connection_error_propagates(monkeypatch: pytest.MonkeyPatch):
    mock_client = MagicMock()
    mock_client.chat.completions.create.side_effect = APIConnectionError(
        request=MagicMock()
    )

    monkeypatch.setattr(
        "ai_extractor.get_groq_client",
        lambda: mock_client,
    )

    with pytest.raises(APIConnectionError):
        ai_extractor.extract_candidate("Python developer with 2 years of experience")


def test_rate_limit_error_propagates(monkeypatch: pytest.MonkeyPatch):
    mock_client = MagicMock()
    response = httpx.Response(
        429,
        request=httpx.Request("POST", "https://api.groq.com"),
    )

    mock_client.chat.completions.create.side_effect = RateLimitError(
        message="Rate Limit exceeded",
        response=response,
        body=None,
    )

    monkeypatch.setattr(
        "ai_extractor.get_groq_client",
        lambda: mock_client,
    )

    with pytest.raises(RateLimitError):
        ai_extractor.extract_candidate("Python developer with 2 years of experience")


def test_permission_error_propagates(monkeypatch: pytest.MonkeyPatch):
    mock_client = MagicMock()
    response = httpx.Response(
        403,
        request=httpx.Request("POST", "https://api.groq.com"),
    )

    mock_client.chat.completions.create.side_effect = PermissionDeniedError(
        message="Permission denied",
        response=response,
        body=None,
    )

    monkeypatch.setattr(
        "ai_extractor.get_groq_client",
        lambda: mock_client,
    )

    with pytest.raises(PermissionDeniedError):
        ai_extractor.extract_candidate("Python developer with 2 years of experience")
