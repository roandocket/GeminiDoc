import os
import time
from typing import Any, Dict, Optional

import google.generativeai as genai

from .config import config
from .metrics import (
    Stopwatch,
    estimate_tokens_from_text_length,
    estimate_cost,
    Metrics,
    Timing,
    TokenUsage,
    FileStats,
    PromptStats,
    OutputStats,
)
from .utils import get_pdf_stats


class GeminiClient:
    def __init__(self, api_key: Optional[str] = None, model_name: Optional[str] = None) -> None:
        self.api_key = api_key or config.gemini_api_key
        self.model_name = model_name or config.gemini_model
        if not self.api_key:
            raise RuntimeError("GEMINI_API_KEY não configurada.")
        genai.configure(api_key=self.api_key)
        self.model = genai.GenerativeModel(self.model_name)

    def generate_from_pdf(self, pdf_path: str, prompt: str) -> Dict[str, Any]:
        sw = Stopwatch()
        sw.start("total")

        # Stats de arquivo
        file_size, num_pages, mime = get_pdf_stats(pdf_path)

        # Upload
        sw.start("upload")
        uploaded = genai.upload_file(path=pdf_path, mime_type=mime)
        sw.stop("upload")

        # Inferência
        sw.start("inference")
        response = self.model.generate_content([
            {"file_data": {"file_uri": uploaded.uri, "mime_type": mime}},
            prompt,
        ], request_options={"timeout": config.request_timeout})
        sw.stop("inference")

        text = response.text if hasattr(response, "text") else None

        # Tokens (quando disponíveis via SDK)
        input_tokens = None
        output_tokens = None
        try:
            usage = getattr(response, "usage_metadata", None)
            if usage:
                input_tokens = getattr(usage, "prompt_token_count", None)
                output_tokens = getattr(usage, "candidates_token_count", None)
        except Exception:
            pass

        # Fallback de tokens se não houver metadata
        if input_tokens is None:
            input_tokens = estimate_tokens_from_text_length(prompt)
        if output_tokens is None and text is not None:
            output_tokens = estimate_tokens_from_text_length(text)

        tokens = TokenUsage(input_tokens=input_tokens, output_tokens=output_tokens)
        cost = estimate_cost(tokens)

        sw.stop("total")
        metrics = Metrics(
            timing=sw.to_timing(),
            tokens=tokens,
            cost=cost,
            file=FileStats(file_size_bytes=file_size, num_pages=num_pages, mime_type=mime),
            prompt=PromptStats(prompt_chars=len(prompt) if prompt else 0),
            output=OutputStats(output_chars=len(text) if text else 0),
            model=self.model_name,
        )

        return {
            "model": self.model_name,
            "prompt": prompt,
            "response_text": text,
            "metrics": metrics.as_dict(),
        }
