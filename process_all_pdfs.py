#!/usr/bin/env python3
"""
Script para processar todos os PDFs da pasta SomentePDFs
"""
import os
import glob
import time
from pathlib import Path

def process_all_pdfs():
    """Processa todos os PDFs da pasta SomentePDFs"""
    
    # Pasta com os PDFs
    pdf_dir = "/home/roandocket/Refactor/SomentePDFs"
    
    # Busca todos os arquivos PDF
    pdf_files = glob.glob(os.path.join(pdf_dir, "*.pdf"))
    
    print(f"📁 Encontrados {len(pdf_files)} arquivos PDF para processar")
    print("=" * 60)
    
    # Contadores
    processed = 0
    errors = 0
    total_start_time = time.time()
    
    for i, pdf_path in enumerate(pdf_files, 1):
        pdf_name = os.path.basename(pdf_path)
        print(f"\n🔄 [{i}/{len(pdf_files)}] Processando: {pdf_name}")
        print("-" * 40)
        
        try:
            # Executa o processamento
            start_time = time.time()
            
            # Define a variável de ambiente e executa
            cmd = f'EXAMPLE_PDF="{pdf_path}" python -m src.run_genai_stream'
            
            # Executa o comando
            import subprocess
            result = subprocess.run(
                cmd, 
                shell=True, 
                cwd="/home/roandocket/Refactor",
                capture_output=True, 
                text=True,
                timeout=300  # 5 minutos de timeout por PDF
            )
            
            processing_time = time.time() - start_time
            
            if result.returncode == 0:
                print(f"✅ Sucesso! Tempo: {processing_time:.1f}s")
                processed += 1
            else:
                print(f"❌ Erro no processamento:")
                print(f"   Código: {result.returncode}")
                print(f"   Erro: {result.stderr[:200]}...")
                errors += 1
                
        except subprocess.TimeoutExpired:
            print(f"⏰ Timeout! PDF muito grande ou lento")
            errors += 1
        except Exception as e:
            print(f"💥 Erro inesperado: {e}")
            errors += 1
        
        # Pequena pausa entre processamentos
        time.sleep(2)
    
    total_time = time.time() - total_start_time
    
    print("\n" + "=" * 60)
    print("📊 RESUMO DO PROCESSAMENTO")
    print("=" * 60)
    print(f"✅ Processados com sucesso: {processed}")
    print(f"❌ Erros: {errors}")
    print(f"📁 Total de PDFs: {len(pdf_files)}")
    print(f"⏱️  Tempo total: {total_time/60:.1f} minutos")
    print(f"📈 Taxa de sucesso: {(processed/len(pdf_files)*100):.1f}%")

if __name__ == "__main__":
    process_all_pdfs()

