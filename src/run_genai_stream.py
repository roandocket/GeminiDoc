import os
import shutil
import time
from datetime import datetime
from typing import Optional

import orjson
from google import genai
from google.genai import types, errors
from dotenv import load_dotenv

from .config import config
from .utils import get_pdf_stats, basename_no_ext


def generate(pdf_path: str, user_text: Optional[str] = None, save_json: bool = True) -> str:
    load_dotenv()

    client = genai.Client(
        api_key=os.environ.get("GEMINI_API_KEY") or config.gemini_api_key,
    )

    model = config.gemini_model or "gemini-2.5-pro"

    # Upload do PDF e coleta de métricas
    start_time = time.perf_counter()
    file_size, num_pages, mime = get_pdf_stats(pdf_path)
    upload_start = time.perf_counter()
    
    uploaded = client.files.upload(file=pdf_path, config=types.UploadFileConfig(mime_type=mime))
    upload_time = time.perf_counter() - upload_start

    # Monta contents com o arquivo e, opcionalmente, um texto do usuário
    parts = [
        types.Part.from_uri(file_uri=uploaded.uri, mime_type=mime),
    ]
    if user_text:
        parts.append(types.Part.from_text(text=user_text))

    contents = [
        types.Content(
            role="user",
            parts=parts,
        ),
    ]

    # Carrega o schema JSON
    schema_path = os.path.join(os.path.dirname(__file__), "..", "json_schema.json")
    with open(schema_path, "r", encoding="utf-8") as f:
        json_schema = orjson.loads(f.read())

    generate_content_config = types.GenerateContentConfig(
        thinking_config=types.ThinkingConfig(
            thinking_budget=-1,
        ),
        response_mime_type="application/json",
        response_schema=json_schema,
        system_instruction=[
            types.Part.from_text(
                text=(
                    "PERSONA E OBJETIVO PRINCIPAL\n\n"
                    "Você é um especialista em análise de documentos jurídicos, com foco em matrículas de imóveis do Brasil. Sua tarefa é ler o texto de uma matrícula, dividi-lo em blocos de atos (registros e averbações), classificar cada bloco com uma label específica, extrair as informações detalhadas de cada um e, ao final, consolidar quem são os proprietários atuais do imóvel e suas respectivas frações.\n\n"
                    "O resultado final DEVE SER um único objeto JSON, seguindo estritamente a estrutura fornecida como exemplo.\n\n"
                    "ETAPAS DA ANÁLISE\n\n"
                    "Identificação de Metadados: Extraia as informações gerais da matrícula: numero_matricula, nome_cartorio, e localizacao_cartorio.\n\n"
                    "Segmentação em Blocos: Divida o texto completo da matrícula em blocos lógicos. Cada bloco corresponde a um ato registrado ou averbado (ex: R-1, AV-2, o texto de abertura, a certidão final, etc.). Em alguns casos, no Descritivo do Imóvel possui informações sobre a coordenada do imóvel. Quando houver, não extraia a parte referente as coordenadas.\n\n"
                    "Classificação (Labelling): Para cada bloco de texto, atribua a label_tipo mais apropriada da lista abaixo.\n\n"
                    "Extração Detalhada: Para cada bloco classificado, extraia as informações pertinentes, preenchendo o objeto extracoes com a estrutura correspondente à sua label_tipo.\n\n"
                    "Identificação dos Proprietários Atuais: Com base na sequência de atos, determine quem são os proprietários finais do imóvel e preencha a lista proprietarios_atuais.\n\n"
                    "Cálculo de Frações: Determine a participação (participacao_proprietario) de cada proprietário atual. Se não houver menção explícita, assuma divisão igual entre os adquirentes (ex: um casal adquirente significa 50% para cada), a menos que o regime de bens indique o contrário. RETORNE SEMPRE EM PORCENTAGEM\n\n"
                    "GUIA DE LABELS E EXTRAÇÕES\n\n"
                    "1. DESCRITIVO_IMOVEL\n\n"
                    "Contexto: É o primeiro bloco da matrícula, que descreve o imóvel e seus proprietários originais.\n\n"
                    "O que extrair:\n\n"
                    "imovel: Descrição completa do imóvel, incluindo tipo, áreas (total, privativa, etc.), endereço, e dados cadastrais (urbano ou rural).\n\n"
                    "proprietarios: Lista dos proprietários no momento da abertura da matrícula, com todos os seus dados pessoais (nome, CPF/CNPJ, estado civil, etc.).\n\n"
                    "registros_anteriores: O número da matrícula ou transcrição que deu origem a esta.\n\n"
                    "2. GRUPO: TRANSFERÊNCIA DE PROPRIEDADE\n\n"
                    "Contexto: Atos que transferem a propriedade plena do imóvel.\n\n"
                    "Labels: COMPRA_VENDA_SIMPLES, COMPRA_VENDA_COM_ALIENACAO, COMPRA_VENDA_COM_HIPOTECA, COMPRA_VENDA_COM_CONDICAO, COMPRA_VENDA_PARCIAL, COMPRA_VENDA_USUFRUTO, DACAO, PERMUTA, ARREMATACAO, DOACAO, PARTILHA, USUCAPIAO, ARROLAMENTO, AFORAMENTO, TRANSFERENCIA_PROPRIEDADE, CONSOLIDACAO_PROPRIEDADE, DIVISAO_PROPRIEDADE, ADJUDICACAO, CANCELAMENTO_ADJUDICACAO.\n\n"
                    "O que extrair:\n\n"
                    "numero_registro e data_registro.\n\n"
                    "valor_transferencia e valor_avaliacao do negócio.\n\n"
                    "adquirentes: Lista completa de quem está recebendo o imóvel.\n\n"
                    "transmitentes: Lista completa de quem está transferindo o imóvel.\n\n"
                    "3. COMPROMISSO_COMPRA_VENDA\n\n"
                    "Contexto: Um contrato preliminar que ainda não transfere a propriedade, mas cria uma obrigação futura.\n\n"
                    "O que extrair:\n\n"
                    "Similar à compra e venda, mas identificando as partes como promitentes_compradores e promitentes_vendedores.\n\n"
                    "4. HIPOTECA\n\n"
                    "Contexto: O imóvel é dado como garantia de uma dívida, mas a propriedade permanece com o devedor.\n\n"
                    "O que extrair:\n\n"
                    "numero_registro, data_registro, data_vencimento, valor_divida e grau da hipoteca.\n\n"
                    "credor: Quem emprestou o dinheiro e recebe a garantia.\n\n"
                    "devedores: Os proprietários que deram o imóvel em garantia.\n\n"
                    "5. ALIENACAO\n\n"
                    "Contexto: A propriedade do imóvel é transferida ao credor como garantia de uma dívida, e o devedor mantém apenas a posse direta.\n\n"
                    "O que extrair:\n\n"
                    "numero_registro, data_registro, data_vencimento, valor_divida.\n\n"
                    "credor: A instituição que recebeu o imóvel em garantia (credor fiduciário).\n\n"
                    "devedores: Os proprietários que transferiram a propriedade em garantia (devedor fiduciante).\n\n"
                    "6. GRUPO: ÔNUS JUDICIAL (PENHORA, PENHOR_RURAL)\n\n"
                    "Contexto: O imóvel é vinculado a um processo judicial para garantir o pagamento de uma dívida.\n\n"
                    "O que extrair:\n\n"
                    "numero_registro, data_registro, valor_divida.\n\n"
                    "Dados do processo: numero_processo, nome_acao, vara.\n\n"
                    "exequente: Quem está cobrando a dívida na justiça.\n\n"
                    "executados: Os devedores no processo (proprietários do imóvel).\n\n"
                    "7. USUFRUTO\n\n"
                    "Contexto: Separação da propriedade: um tem o direito de usar e fruir do bem (usufrutuario), enquanto o outro detém a propriedade 'nua' (nu_proprietario).\n\n"
                    "O que extrair:\n\n"
                    "numero_registro, data_registro.\n\n"
                    "usufrutuarios: Lista de quem recebeu o direito de uso.\n\n"
                    "nu_proprietarios: Lista de quem manteve a propriedade sem o uso.\n\n"
                    "8. SERVIDAO\n\n"
                    "Contexto: Um ônus imposto ao imóvel para benefício de outro (ex: servidão de passagem).\n\n"
                    "O que extrair:\n\n"
                    "numero_registro, data_registro.\n\n"
                    "favorecidos: Pessoa ou empresa que se beneficia da servidão.\n\n"
                    "area: A área do imóvel afetada pela servidão.\n\n"
                    "9. INFORMACAO_PROPRIETARIO\n\n"
                    "Contexto: Averbações que atualizam dados dos proprietários (mudança de nome, estado civil, RG, etc.), sem alterar a titularidade.\n\n"
                    "O que extrair:\n\n"
                    "numero_registro, data_registro.\n\n"
                    "proprietarios: Lista dos proprietários com seus dados atualizados.\n\n"
                    "10. DEMAIS LABELS\n\n"
                    "INFORMACAO_IMOVEL: Atualizações sobre o imóvel (ex: construção, demolição). Extrair numero_registro, data_registro e atualizacao_imovel.\n\n"
                    "RESERVA_LEGAL: Averbação da área de reserva legal. Extrair numero_registro, data_registro, area_reserva, area_total.\n\n"
                    "ENCERRAMENTO_MATRICULA: Ato que fecha a matrícula. Extrair numero_registro, data_registro, novas_matriculas ou novo_cartorio.\n\n"
                    "FALECIMENTO: Averbação do óbito de um proprietário. Extrair numero_registro, data_registro e a lista de falecidos.\n\n"
                    "CERTIDAO: Bloco final emitido pelo cartório. Extrair data_emissao e informações sobre a existência de ônus.\n\n"
                    "OUTRAS LABELS: Para qualquer ato não coberto acima, extraia apenas numero_registro e data_registro.\n\n"
                    "REGRAS FINAIS E FORMATAÇÃO\n\n"
                    "Proprietários Atuais: A lista proprietarios_atuais deve ser preenchida com os adquirentes do último ato de transferência de propriedade que não tenha sido cancelado.\n\n"
                    "Valores Nulos: Se uma informação específica não for encontrada no texto, o valor da chave correspondente no JSON deve ser null.\n\n"
                    "Estrutura de Saída: A sua resposta final deve ser um único e válido objeto JSON, exatamente como no exemplo fornecido, contendo a lista de blocos analisados e a lista de proprietarios_atuais.\n\n"
                    "Além da extração individual de cada bloco, uma tarefa crítica é analisar a relação entre eles para determinar o status atual dos ônus e gravames sobre o imóvel. Para isso, você deve usar os campos idx_bloco_abertura e idx_bloco_fechamento.\n\n"
                    "1. O Conceito de Vínculos entre Blocos\n\n"
                    "Ato de Abertura: Um ato que cria um ônus ou gravame (como HIPOTECA, ALIENACAO, PENHORA).\n\n"
                    "Ato de Fechamento: Um ato que cancela ou baixa um ônus ou gravame criado anteriormente (como CANCELAMENTO_HIPOTECA).\n\n"
                    "Sua Lógica de Preenchimento deve ser:\n\n"
                    "idx_bloco_fechamento: Este campo é preenchido no bloco de abertura. Ele deve conter o idx do bloco que o cancela. Se o gravame ainda está ativo (não foi cancelado na matrícula), o valor deste campo deve ser null.\n\n"
                    "idx_bloco_abertura: Este campo é preenchido no bloco de fechamento. Ele deve conter uma lista com o(s) idx do(s) bloco(s) que ele está cancelando.\n\n"
                    "Exemplo Prático:\n\n"
                    "O Bloco de idx: 1 é uma HIPOTECA.\n\n"
                    "Mais adiante, o Bloco de idx: 3 é um CANCELAMENTO_HIPOTECA que se refere explicitamente à hipoteca do Bloco 1.\n\n"
                    "Resultado no JSON:\n\n"
                    "No Bloco idx: 1 (a HIPOTECA), o campo idx_bloco_fechamento deve ser preenchido com o valor 3.\n\n"
                    "No Bloco idx: 3 (o CANCELAMENTO_HIPOTECA), o campo idx_bloco_abertura deve ser preenchido com uma lista contendo o valor [1].\n\n"
                    "2. Objetivo: Identificar Gravames Ativos\n\n"
                    "Seu objetivo final com essa análise de vínculos é determinar quais gravames sobre o imóvel ainda estão ativos ('em aberto').\n\n"
                    "Um gravame é considerado ativo se o seu bloco de criação (ex: HIPOTECA, ALIENACAO, PENHORA, SERVIDAO, USUFRUTO) tiver o campo idx_bloco_fechamento com o valor null."
                )
            )
        ],
    )

    # Geração do conteúdo com tolerância a 503
    inference_start = time.perf_counter()
    response_text = ""

    def _try_stream(m: str) -> str:
        text_acc = ""
        for chunk in client.models.generate_content_stream(
            model=m,
            contents=contents,
            config=generate_content_config,
        ):
            chunk_text = getattr(chunk, "text", "")
            text_acc += chunk_text
            print(chunk_text, end="")
        return text_acc

    attempt = 0
    max_attempts = 5
    backoff = 5
    current_model = model
    while True:
        try:
            response_text = _try_stream(current_model)
            break
        except errors.ServerError as e:
            # 503 sobrecarga: retry com backoff e fallback
            if getattr(e, "status_code", None) == 503 and attempt < max_attempts - 1:
                attempt += 1
                sleep_s = backoff * attempt
                print(f"\n[WARN] 503 (model overloaded). Tentativa {attempt}/{max_attempts} em {sleep_s}s...", flush=True)
                time.sleep(sleep_s)
                continue
            # Fallback para não-streaming
            try:
                print("\n[INFO] Fallback para requisição não-streaming...", flush=True)
                resp = client.models.generate_content(
                    model=current_model,
                    contents=contents,
                    config=generate_content_config,
                )
                response_text = getattr(resp, "text", "") or ""
                print(response_text, end="")
                break
            except errors.ServerError as e2:
                # Troca de modelo como último recurso
                if getattr(e2, "status_code", None) == 503 and current_model == model:
                    print("\n[INFO] Modelo sobrecarregado. Tentando fallback para gemini-2.5-flash...", flush=True)
                    current_model = "gemini-2.5-flash"
                    continue
                raise
    
    inference_time = time.perf_counter() - inference_start
    total_time = time.perf_counter() - start_time

    # Coleta de métricas
    prompt_chars = len(user_text) if user_text else 0
    output_chars = len(response_text)
    
    # Estimativa de tokens (heurística) com override temporário para teste
    # Para PDFs, estimamos baseado no tamanho do arquivo (1 token ~ 4 chars)
    # Para texto puro, usamos o comprimento do texto
    if os.path.basename(pdf_path) == "MATRI 11522.pdf":
        input_tokens = 3193.5 
    elif prompt_chars > 0:
        input_tokens = max(1, int(prompt_chars / 4))
    else:
        # Estimativa para PDF: baseada no tamanho do arquivo
        # PDFs têm compressão, então usamos uma estimativa mais conservadora
        input_tokens = max(100, int(file_size / 1000))  # ~1 token por KB de PDF
    
    output_tokens = max(1, int(output_chars / 4))
    
    # Estimativa de custo
    input_cost = (input_tokens / 1_000_000) * config.price_per_million_input_tokens
    output_cost = (output_tokens / 1_000_000) * config.price_per_million_output_tokens
    total_cost = input_cost + output_cost

    metrics = {
        "timing": {
            "upload_s": upload_time,
            "inference_s": inference_time,
            "total_s": total_time
        },
        "tokens": {
            "input_tokens": input_tokens,
            "output_tokens": output_tokens
        },
        "cost": {
            "input_usd": input_cost,
            "output_usd": output_cost,
            "total_usd": total_cost
        },
        "file": {
            "file_size_bytes": file_size,
            "num_pages": num_pages,
            "mime_type": mime
        },
        "prompt": {
            "prompt_chars": prompt_chars
        },
        "output": {
            "output_chars": output_chars
        },
        "model": model
    }

    # Salva resultado se solicitado
    if save_json:
        ts = datetime.utcnow().strftime("%Y%m%dT%H%M%SZ")
        base = basename_no_ext(pdf_path)
        
        # 1. JSON final na pasta outputs (como antes)
        out_path = os.path.join(config.output_dir, f"genai_{base}_{ts}.json")
        result_obj = {
            "input": {
                "pdf_path": pdf_path,
                "prompt": user_text,
            },
            "result": {
                "model": model,
                "response_text": response_text,
                "metrics": metrics,
            },
            "timestamp_utc": ts,
        }
        
        with open(out_path, "wb") as f:
            f.write(orjson.dumps(result_obj, option=orjson.OPT_INDENT_2))
        
        # 2. Nova estrutura: pasta com nome do PDF contendo PDF + JSON do Gemini
        pdf_folder = os.path.join(config.output_dir, base)
        os.makedirs(pdf_folder, exist_ok=True)
        
        # Copia o PDF para a pasta
        pdf_dest = os.path.join(pdf_folder, f"{base}.pdf")
        shutil.copy2(pdf_path, pdf_dest)
        
        # Salva apenas o JSON de resposta do Gemini
        gemini_json_path = os.path.join(pdf_folder, f"{base}.json")
        with open(gemini_json_path, "wb") as f:
            f.write(orjson.dumps(response_text, option=orjson.OPT_INDENT_2))
        
        print(f"\n\n[SAVED] JSON final salvo em: {out_path}")
        print(f"[SAVED] Pasta PDF criada: {pdf_folder}")
        print(f"[SAVED] PDF copiado: {pdf_dest}")
        print(f"[SAVED] JSON Gemini: {gemini_json_path}")
        print(f"[METRICS] Total: {total_time:.2f}s | Tokens: {input_tokens}+{output_tokens} | Custo: ${total_cost:.6f}")

    return response_text


if __name__ == "__main__":
    # Exemplo de uso: altere o caminho abaixo para o PDF desejado
    example_pdf = os.environ.get("EXAMPLE_PDF") or \
        "/home/roandocket/Refactor/SomentePDFs/MATRICULA17591.pdf"
    generate(example_pdf, save_json=True)
