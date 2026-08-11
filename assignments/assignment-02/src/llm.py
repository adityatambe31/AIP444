"""
Shared LLM helper: structured-output calls via OpenRouter, validated against
a Pydantic schema, with retries on transient failures and on schema
validation errors (we feed the validation error back to the model once).

This deliberately does NOT use "JSON mode" / prompt-only JSON — it uses
OpenRouter's response_format={"type": "json_schema", ...} so the provider
enforces the shape, and then we still validate with Pydantic as a second,
independent check (belt and suspenders — some OpenRouter providers only
approximate schema adherence).
"""

from __future__ import annotations

from typing import Type, TypeVar

from openai import APIConnectionError, APIStatusError, OpenAI, RateLimitError
from pydantic import BaseModel, ValidationError
from tenacity import (
    retry,
    retry_if_exception_type,
    stop_after_attempt,
    wait_exponential,
)

from src import logging_utils as log

T = TypeVar("T", bound=BaseModel)


class LLMCallError(RuntimeError):
    """Raised when an LLM call fails after all retries (network, rate limit, etc.)."""


class SchemaValidationError(RuntimeError):
    """Raised when the model's output never validates against the target schema."""


def _pydantic_to_json_schema(model: Type[BaseModel]) -> dict:
    schema = model.model_json_schema()
    # OpenRouter/OpenAI structured outputs require additionalProperties: false
    # at every object level for strict mode. Pydantic doesn't set this by
    # default, so we walk the schema and add it.
    def _tighten(node: dict) -> None:
        if node.get("type") == "object":
            node["additionalProperties"] = False
        for value in node.get("properties", {}).values():
            if isinstance(value, dict):
                _tighten(value)
        for key in ("$defs", "definitions"):
            for value in node.get(key, {}).values():
                if isinstance(value, dict):
                    _tighten(value)
        if "items" in node and isinstance(node["items"], dict):
            _tighten(node["items"])

    _tighten(schema)
    return schema


@retry(
    reraise=True,
    stop=stop_after_attempt(4),
    wait=wait_exponential(multiplier=1, min=2, max=20),
    retry=retry_if_exception_type((APIConnectionError, RateLimitError, APIStatusError)),
)
def _call_with_retry(client: OpenAI, **kwargs):
    return client.chat.completions.create(**kwargs)


def structured_completion(
    client: OpenAI,
    model: str,
    system_prompt: str,
    user_prompt: str,
    schema: Type[T],
    schema_name: str = "extraction",
    max_repair_attempts: int = 1,
) -> T:
    """
    Call the LLM and parse its response into `schema`. Retries the network
    call on transient errors. If the returned JSON fails Pydantic validation,
    sends the validation error back to the model once and asks it to fix it
    before giving up.
    """
    messages = [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": user_prompt},
    ]

    json_schema = _pydantic_to_json_schema(schema)
    attempts_left = max_repair_attempts + 1
    last_error: Exception | None = None

    while attempts_left > 0:
        attempts_left -= 1
        try:
            log.debug(f"LLM call: {model} (schema={schema_name})")
            response = _call_with_retry(
                client,
                model=model,
                messages=messages,
                response_format={
                    "type": "json_schema",
                    "json_schema": {
                        "name": schema_name,
                        "strict": True,
                        "schema": json_schema,
                    },
                },
                temperature=0.2,
            )
        except (APIConnectionError, RateLimitError, APIStatusError) as exc:
            raise LLMCallError(f"OpenRouter call failed after retries: {exc}") from exc

        # OpenRouter sometimes returns HTTP 200 with an error body instead of a normal
        # completion (e.g. the underlying provider rejected strict json_schema mode, hit
        # a quota, or the model doesn't support this feature). The openai SDK doesn't
        # raise for this shape — response.choices is just None — so we check explicitly
        # instead of letting `response.choices[0]` crash with an opaque TypeError.
        if not getattr(response, "choices", None):
            provider_error = getattr(response, "error", None)
            log.error(
                f"OpenRouter returned no choices for {schema_name} "
                f"(model={model}). Provider error: {provider_error}"
            )
            raise LLMCallError(
                f"OpenRouter returned no completion for model '{model}' "
                f"(schema={schema_name}). Provider error: {provider_error}. "
                "This usually means the model doesn't support strict structured "
                "outputs well, or hit a rate limit/quota — check the OpenRouter "
                "activity dashboard for the exact cause."
            )

        raw = response.choices[0].message.content or ""
        try:
            parsed = schema.model_validate_json(raw)
            log.debug(f"Structured output validation: passed ({schema_name})")
            return parsed
        except ValidationError as exc:
            last_error = exc
            log.warn(
                f"Structured output validation failed for {schema_name} "
                f"({attempts_left} repair attempt(s) left): {exc.error_count()} error(s)"
            )
            if attempts_left > 0:
                messages.append({"role": "assistant", "content": raw})
                messages.append(
                    {
                        "role": "user",
                        "content": (
                            "Your last response did not match the required JSON schema. "
                            f"Validation errors:\n{exc}\n\n"
                            "Return ONLY corrected JSON matching the schema, nothing else."
                        ),
                    }
                )

    raise SchemaValidationError(
        f"Model output never validated against {schema_name} after retries: {last_error}"
    )
