import time
from dataclasses import dataclass, asdict
from typing import Optional, Dict, Any

from .config import config


@dataclass
class Timing:
    upload_s: Optional[float] = None
    inference_s: Optional[float] = None
    total_s: Optional[float] = None


@dataclass
class TokenUsage:
    input_tokens: Optional[int] = None
    output_tokens: Optional[int] = None


@dataclass
class CostEstimate:
    input_usd: Optional[float] = None
    output_usd: Optional[float] = None
    total_usd: Optional[float] = None


@dataclass
class FileStats:
    file_size_bytes: Optional[int] = None
    num_pages: Optional[int] = None
    mime_type: Optional[str] = None


@dataclass
class PromptStats:
    prompt_chars: Optional[int] = None


@dataclass
class OutputStats:
    output_chars: Optional[int] = None


@dataclass
class Metrics:
    timing: Timing
    tokens: TokenUsage
    cost: CostEstimate
    file: FileStats
    prompt: PromptStats
    output: OutputStats
    model: str

    def as_dict(self) -> Dict[str, Any]:
        d = asdict(self)
        return d


def estimate_tokens_from_text_length(text: str) -> int:
    if not text:
        return 0
    # Heurística grosseira: 1 token ~ 4 chars para PT-BR/EN
    return max(1, int(len(text) / 4))


def estimate_cost(token_usage: TokenUsage) -> CostEstimate:
    input_cost = None
    output_cost = None

    if token_usage.input_tokens is not None:
        input_cost = (token_usage.input_tokens / 1_000_000) * config.price_per_million_input_tokens
    if token_usage.output_tokens is not None:
        output_cost = (token_usage.output_tokens / 1_000_000) * config.price_per_million_output_tokens

    total = None
    if input_cost is not None or output_cost is not None:
        total = (input_cost or 0.0) + (output_cost or 0.0)

    return CostEstimate(input_usd=input_cost, output_usd=output_cost, total_usd=total)


class Stopwatch:
    def __init__(self) -> None:
        self._marks: Dict[str, float] = {}
        self._elapsed: Dict[str, float] = {}

    def start(self, name: str) -> None:
        self._marks[name] = time.perf_counter()

    def stop(self, name: str) -> None:
        start_ts = self._marks.get(name)
        if start_ts is None:
            return
        self._elapsed[name] = time.perf_counter() - start_ts

    def elapsed(self, name: str) -> Optional[float]:
        return self._elapsed.get(name)

    def to_timing(self) -> Timing:
        return Timing(
            upload_s=self._elapsed.get("upload"),
            inference_s=self._elapsed.get("inference"),
            total_s=self._elapsed.get("total"),
        )
