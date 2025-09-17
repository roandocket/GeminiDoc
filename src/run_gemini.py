import os
import sys
import time
from datetime import datetime
from typing import Optional

import orjson
import typer
from rich import print as rprint
from rich.console import Console
from rich.table import Table

from .config import config
from .gemini_client import GeminiClient
from .utils import read_text_file, basename_no_ext

app = typer.Typer(add_completion=False)
console = Console()


def ensure_file(path: str) -> None:
    if not os.path.isfile(path):
        rprint(f"[red]Arquivo não encontrado:[/red] {path}")
        raise typer.Exit(code=2)


@app.command()
def main(
    pdf_path: str = typer.Option(..., help="Caminho absoluto do PDF"),
    prompt: Optional[str] = typer.Option(None, help="Prompt em texto"),
    prompt_file: Optional[str] = typer.Option(None, help="Arquivo com o prompt"),
    output_json: bool = typer.Option(True, help="Imprimir JSON no stdout"),
    save_json: bool = typer.Option(True, help="Salvar JSON em OUTPUT_DIR"),
) -> None:
    if not prompt and not prompt_file:
        rprint("[red]Forneça --prompt ou --prompt-file[/red]")
        raise typer.Exit(code=2)

    if prompt_file:
        ensure_file(prompt_file)
        prompt = read_text_file(prompt_file)

    assert prompt is not None

    ensure_file(pdf_path)

    client = GeminiClient()

    rprint("[cyan]Iniciando chamada ao Gemini...[/cyan]")
    result = client.generate_from_pdf(pdf_path=pdf_path, prompt=prompt)

    # Tabela rápida de métricas
    metrics = result.get("metrics", {})
    table = Table(title="Métricas")
    table.add_column("Item")
    table.add_column("Valor")

    timing = metrics.get("timing", {})
    tokens = metrics.get("tokens", {})
    cost = metrics.get("cost", {})
    file_stats = metrics.get("file", {})
    prompt_stats = metrics.get("prompt", {})
    output_stats = metrics.get("output", {})

    rows = [
        ("Modelo", result.get("model", "")),
        ("Upload (s)", f"{timing.get('upload_s')}"),
        ("Inferência (s)", f"{timing.get('inference_s')}`".rstrip("`")),
        ("Total (s)", f"{timing.get('total_s')}`".rstrip("`")),
        ("Tokens entrada", f"{tokens.get('input_tokens')}") ,
        ("Tokens saída", f"{tokens.get('output_tokens')}") ,
        ("Custo entrada (USD)", f"{cost.get('input_usd')}") ,
        ("Custo saída (USD)", f"{cost.get('output_usd')}") ,
        ("Custo total (USD)", f"{cost.get('total_usd')}") ,
        ("Tamanho (bytes)", f"{file_stats.get('file_size_bytes')}") ,
        ("Páginas", f"{file_stats.get('num_pages')}") ,
        ("MIME", f"{file_stats.get('mime_type')}") ,
        ("Chars prompt", f"{prompt_stats.get('prompt_chars')}") ,
        ("Chars output", f"{output_stats.get('output_chars')}") ,
    ]
    for k, v in rows:
        table.add_row(k, str(v))
    console.print(table)

    # JSON final
    if save_json or output_json:
        ts = datetime.utcnow().strftime("%Y%m%dT%H%M%SZ")
        base = basename_no_ext(pdf_path)
        out_obj = {
            "input": {
                "pdf_path": pdf_path,
                "prompt": prompt,
            },
            "result": result,
            "timestamp_utc": ts,
        }
        if save_json:
            out_path = os.path.join(config.output_dir, f"gemini_{base}_{ts}.json")
            with open(out_path, "wb") as f:
                f.write(orjson.dumps(out_obj, option=orjson.OPT_INDENT_2))
            rprint(f"[green]JSON salvo em[/green] {out_path}")
        if output_json:
            sys.stdout.buffer.write(orjson.dumps(out_obj, option=orjson.OPT_INDENT_2))
            sys.stdout.buffer.write(b"\n")


if __name__ == "__main__":
    app()
