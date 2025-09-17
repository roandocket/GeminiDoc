# Pipeline Gemini 2.5 PRO com PDF

Este projeto executa chamadas ao Gemini 2.5 PRO com um PDF (Matrícula de Imóvel) e coleta métricas detalhadas (tokens, custo estimado, latências, tamanhos, páginas etc.).

## Pré-requisitos
- Python 3.10+
- Conta com acesso ao Gemini e chave de API

## Instalação
```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
# Edite .env e preencha GEMINI_API_KEY e demais configs
```

## Uso
```bash
python -m src.run_gemini --pdf-path "/home/roandocket/Refactor/SomentePDFs/MATRICULA17591.pdf" \
  --prompt "Extraia os dados principais da matrícula." \
  --output-json
```

Ou passe o prompt por arquivo:
```bash
python -m src.run_gemini --pdf-path "/home/roandocket/Refactor/SomentePDFs/MATRICULA17591.pdf" \
  --prompt-file prompt.txt \
  --output-json
```

Saída: um JSON salvo em `OUTPUT_DIR` e impresso no stdout se `--output-json` for usado.

## Configuração
- `GEMINI_MODEL`: modelo, ex.: `gemini-2.5-pro`
- `PDF_BASE_DIR`: diretório padrão de PDFs
- `OUTPUT_DIR`: diretório para saídas
- Preços por 1M tokens controlam estimativa de custo

## Métricas coletadas
- Contagem de tokens de entrada/saída (quando disponível via SDK)
- Estimativa de custo (entrada/saída)
- Latência total e por etapa (upload, inferência)
- Tamanho do arquivo (bytes), páginas do PDF, mimetype
- Comprimento de texto do prompt e do output

## Observações
- A estrutura permite definir o formato de JSON final posteriormente, mantendo os campos de métricas padronizados.



# GeminiDoc
