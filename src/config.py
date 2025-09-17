import os
from dataclasses import dataclass
from dotenv import load_dotenv, find_dotenv

# Carrega .env de múltiplas origens, priorizando CWD
_paths = []
_found = find_dotenv(usecwd=True)
if _found:
    _paths.append(_found)

_here = os.path.abspath(os.path.dirname(__file__))
_project_env = os.path.abspath(os.path.join(_here, "..", ".env"))
if os.path.isfile(_project_env):
    _paths.append(_project_env)

for p in _paths:
    try:
        load_dotenv(p)
    except Exception:
        pass


@dataclass
class AppConfig:
    gemini_api_key: str = os.getenv("GEMINI_API_KEY", "")
    gemini_model: str = os.getenv("GEMINI_MODEL", "gemini-2.5-pro")
    pdf_base_dir: str = os.getenv("PDF_BASE_DIR", "/home/roandocket/Refactor/SomentePDFs")
    output_dir: str = os.getenv("OUTPUT_DIR", "/home/roandocket/Refactor/outputs")
    request_timeout: int = int(os.getenv("GEMINI_REQUEST_TIMEOUT", "120"))

    # preços por 1M tokens (USD)
    price_per_million_input_tokens: float = float(os.getenv("PRICE_PER_MILLION_INPUT_TOKENS", "3.50"))
    price_per_million_output_tokens: float = float(os.getenv("PRICE_PER_MILLION_OUTPUT_TOKENS", "10.50"))


config = AppConfig()

# Garantir que output_dir exista
os.makedirs(config.output_dir, exist_ok=True)
