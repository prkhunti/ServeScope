"""Validated workloads and portable benchmark reports."""

from __future__ import annotations

import hashlib
from typing import Literal
from urllib.parse import urlsplit

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


class _Contract(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, allow_inf_nan=False)


class BenchConfig(_Contract):
    """A bounded OpenAI-compatible chat-completion workload.

    Parameters
    ----------
    base_url, model : str
        Endpoint prefix, normally ending in /v1, and target model identifier.
    prompt : str
        Repeated user prompt; reports store its hash rather than its text.
    concurrency : list[int]
        Distinct worker counts, benchmarked sequentially.
    requests : int
        Total requests per concurrency level, not per worker.
    max_tokens : int
        Requested output token limit, not guaranteed output length.
    stream : bool
        Use streaming to measure first nonempty text latency.
    timeout : float
        Total deadline per request in seconds, excluding local queue wait.
    """

    base_url: str
    model: str = Field(min_length=1)
    prompt: str = Field(default="Say hello in one short sentence.", min_length=1)
    concurrency: list[int] = Field(default_factory=lambda: [1, 5, 10], min_length=1)
    requests: int = Field(default=20, ge=1, le=10000)
    max_tokens: int = Field(default=128, ge=1, le=100000)
    stream: bool = True
    timeout: float = Field(default=60.0, gt=0, le=3600)

    @field_validator("base_url")
    @classmethod
    def _endpoint(cls, value: str) -> str:
        parsed = urlsplit(value)
        if parsed.scheme not in {"http", "https"} or not parsed.hostname:
            raise ValueError("Expected an HTTP(S) endpoint")
        _ = parsed.port  # Validate malformed or out-of-range ports before sending requests.
        if parsed.username or parsed.password or parsed.query or parsed.fragment:
            raise ValueError("Credentials, query strings and fragments are not allowed in the URL")
        return value.rstrip("/")

    @model_validator(mode="after")
    def _levels(self) -> BenchConfig:
        if len(set(self.concurrency)) != len(self.concurrency):
            raise ValueError("Concurrency levels must be unique")
        if any(
            type(level) is not int or not 1 <= level <= min(256, self.requests)
            for level in self.concurrency
        ):
            raise ValueError("Concurrency must be 1..256 and no greater than requests")
        if not self.model.strip() or not self.prompt.strip():
            raise ValueError("Model and prompt must not be blank")
        return self

    def workload(self) -> Workload:
        """Describe comparability without storing the prompt.

        Returns
        -------
        Workload
            Workload identity, excluding the model and endpoint under comparison.
        """
        return Workload(
            prompt_sha256=hashlib.sha256(self.prompt.encode()).hexdigest(),
            requests=self.requests,
            max_tokens=self.max_tokens,
            stream=self.stream,
            timeout=self.timeout,
        )


class Workload(_Contract):
    """Workload identity used to reject incomparable reports.

    Notes
    -----
    Model/endpoint may differ; prompt, request count, limits and mode must match.
    Sampling uses temperature zero, without warmups or automatic retries.
    """

    prompt_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    requests: int = Field(ge=1, le=10000)
    max_tokens: int = Field(ge=1, le=100000)
    stream: bool
    timeout: float = Field(gt=0, le=3600)
    temperature: Literal[0] = 0


class Sample(_Contract):
    """One measured request, with no generated text or response bodies.

    Notes
    -----
    Missing TTFT or completion usage is represented by null, never estimated.
    """

    success: bool
    latency_ms: float = Field(ge=0)
    ttft_ms: float | None = Field(default=None, ge=0)
    completion_tokens: int | None = Field(default=None, ge=0)
    error: str | None = None

    @model_validator(mode="after")
    def _consistent(self) -> Sample:
        if self.success == (self.error is not None):
            raise ValueError("Success and error fields disagree")
        if self.ttft_ms is not None and self.ttft_ms > self.latency_ms:
            raise ValueError("TTFT exceeds total latency")
        if not self.success and (self.ttft_ms is not None or self.completion_tokens is not None):
            raise ValueError("Failed samples must not contribute token or TTFT metrics")
        return self


class LevelResult(_Contract):
    """Raw measurements for one worker count.

    Notes
    -----
    Statistics are recomputed from samples when reports are compared.
    """

    concurrency: int = Field(ge=1, le=256)
    wall_time_sec: float = Field(gt=0)
    samples: list[Sample] = Field(min_length=1)


class BenchReport(_Contract):
    """Versioned raw evidence sufficient to recalculate benchmark statistics.

    Notes
    -----
    Reports do not authenticate measurements or describe hardware/network state.
    """

    schema_version: Literal["1.0"] = "1.0"
    model: str = Field(min_length=1)
    base_url: str
    workload: Workload
    levels: list[LevelResult] = Field(min_length=1)

    @model_validator(mode="after")
    def _complete(self) -> BenchReport:
        levels = [level.concurrency for level in self.levels]
        if len(set(levels)) != len(levels):
            raise ValueError("Duplicate concurrency levels")
        for level in self.levels:
            if len(level.samples) != self.workload.requests or level.concurrency > len(
                level.samples
            ):
                raise ValueError("Request count does not match workload")
            for sample in level.samples:
                if sample.success and self.workload.stream != (sample.ttft_ms is not None):
                    raise ValueError("TTFT availability does not match streaming mode")
                if sample.latency_ms > level.wall_time_sec * 1000 + 1:
                    raise ValueError("Request latency exceeds measured wall time")
        return self
