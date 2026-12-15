"""Pólen: lança em lote, em um portal escolar, os PDFs de planejamento pedagógico.

Lê uma pasta com subpastas por ano, identifica unidade e ano pelo nome do arquivo,
preenche o formulário do portal via Selenium (Edge) e gera um relatório de pendências.
Todos os nomes de unidades e URLs deste repositório são fictícios.
"""
import os
import re
import csv
import time
import logging
from pathlib import Path
from datetime import datetime
from selenium import webdriver
from selenium.webdriver.edge.service import Service as EdgeService
from selenium.webdriver.edge.options import Options as EdgeOptions
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait, Select
from selenium.webdriver.support import expected_conditions as EC
from webdriver_manager.microsoft import EdgeChromiumDriverManager

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
log = logging.getLogger("polen")

# ========================== CONFIGURAÇÃO ===========================
# Valores sensíveis vêm de variáveis de ambiente (veja .env.example).
# Nenhuma credencial é armazenada: o login é feito manualmente no navegador,
# cuja sessão fica salva no perfil local abaixo.
CAMINHO_PERFIL = os.environ.get("POLEN_PERFIL_EDGE", str(Path.home() / ".polen_edge_profile"))
URL_PORTAL = os.environ.get("POLEN_URL_PORTAL", "https://portal.exemplo.edu.br/comunicados/criar")
PREFIXO_TITULO = os.environ.get("POLEN_PREFIXO_TITULO", "COL. EXEMPLO")

# Palavra-chave no nome do arquivo -> nome da unidade no portal.
# Ordem importa: chaves mais específicas primeiro.
# Os nomes abaixo são fictícios; ajuste para a sua rede de ensino.
PALAVRAS_CHAVE = {
    "UNIDADE B II": "Unidade B II", "UNIDADE B I": "Unidade B I",
    "UNIDADE A": "Unidade A",
}

MESES_PT = {
    "01": "JANEIRO", "02": "FEVEREIRO", "03": "MARCO", "04": "ABRIL",
    "05": "MAIO", "06": "JUNHO", "07": "JULHO", "08": "AGOSTO",
    "09": "SETEMBRO", "10": "OUTUBRO", "11": "NOVEMBRO", "12": "DEZEMBRO",
}

# Matriz de turmas existentes por unidade (exemplo fictício).
# Se alguma turma abrir ou fechar, edite aqui.
ESPERADO_POR_UNIDADE = {
    "Unidade A": range(1, 10),
    "Unidade B I": range(1, 6),
    "Unidade B II": range(6, 10),
    "Unidade C I": [1, 2, 3, 4, 5, 6, 8, 9],
}
ESPERADOS = {(u, str(a)) for u, anos in ESPERADO_POR_UNIDADE.items() for a in anos}
# ===================================================================


def identificar_unidade_real(nome_arq, ano_num):
    nome_up = nome_arq.upper()
    # Exemplo de unidade dividida por ano: anos finais e iniciais têm cadastros distintos.
    if "UNIDADE C" in nome_up:
        return "Unidade C II" if int(ano_num) >= 6 else "Unidade C I"
    for k, v in PALAVRAS_CHAVE.items():
        if k in nome_up:
            return v
    return None


def selecionar_sumo_blindado(driver, wait, seletor, termo_busca, eh_ano=False):
    try:
        container = wait.until(EC.presence_of_element_located((By.CSS_SELECTOR, f"{seletor} .CaptionCont")))
        driver.execute_script("arguments[0].scrollIntoView({block: 'center'});", container)
        driver.execute_script("arguments[0].click();", container)
        time.sleep(1.2)

        if termo_busca == "TUDO":
            xpath = f"//div[contains(@class, '{seletor[1:]}')]//p[@class='select-all']"
        elif eh_ano:
            xpath = f"//div[contains(@class, '{seletor[1:]}')]//label[text()='{termo_busca}']"
        else:
            xpath = f"//div[contains(@class, '{seletor[1:]}')]//label[contains(text(), '{termo_busca}')]"

        opcao = wait.until(EC.element_to_be_clickable((By.XPATH, xpath)))
        driver.execute_script("arguments[0].click();", opcao)
        time.sleep(0.4)
        try:
            btn_ok = driver.find_element(By.CSS_SELECTOR, f"{seletor} .btnOk")
            driver.execute_script("arguments[0].click();", btn_ok)
        except Exception:
            driver.execute_script("arguments[0].click();", container)
        return True
    except Exception:
        return False


def gerar_relatorio(pasta_raiz, periodo, resultados):
    pendentes = []
    for (u, a) in sorted(ESPERADOS, key=lambda x: (x[0], int(x[1]))):
        if (u, a) not in resultados:
            pendentes.append((u, a, "NÃO LANÇADO", "sem PDF na pasta"))
        elif resultados[(u, a)][0] != "OK":
            pendentes.append((u, a, "FALHA", resultados[(u, a)][1]))

    print("\n" + "=" * 60)
    print(f"RELATÓRIO FINAL - {periodo}")
    print(f"Esperados: {len(ESPERADOS)} | Pendentes: {len(pendentes)}")
    print("=" * 60)
    for u, a, s, d in pendentes:
        print(f"[{s}] {u} - {a}° ano | {d}")
    if not pendentes:
        print("Nenhuma pendência.")

    caminho = os.path.join(pasta_raiz, f"pendencias_{datetime.now():%Y%m%d_%H%M%S}.csv")
    with open(caminho, "w", newline="", encoding="utf-8-sig") as fh:
        w = csv.writer(fh, delimiter=";")
        w.writerow(["Unidade", "Ano", "Status", "Detalhe"])
        w.writerows(pendentes)
    print(f"\nRelatório salvo em: {caminho}")


def rodar():
    print("\n--- PÓLEN: LANÇAMENTO EM LOTE DE PLANEJAMENTOS (1º ao 9º ANO) ---")
    caminho_bruto = input("Arraste a pasta com as subpastas dos anos e aperte ENTER: ").strip()
    pasta_raiz = caminho_bruto.replace('"', '').replace("'", "")

    if not os.path.exists(pasta_raiz):
        print(f"Pasta não encontrada: {pasta_raiz}")
        input("ENTER para fechar...")
        return

    periodo = input("Digite o período (ex: 24/08 A 28/08): ").strip()
    mes_num = periodo.split('/')[1][:2] if '/' in periodo else "08"
    mes_vigencia = MESES_PT.get(mes_num, "AGOSTO")

    grupos, resultados, driver = {}, {}, None

    try:
        options = EdgeOptions()
        options.add_argument(f"user-data-dir={CAMINHO_PERFIL}")
        driver = webdriver.Edge(service=EdgeService(EdgeChromiumDriverManager().install()), options=options)
        driver.maximize_window()
        wait = WebDriverWait(driver, 25)

        driver.get(URL_PORTAL)
        if "login" in driver.current_url:
            input("\nFaça login no Edge e aperte ENTER aqui...")

        log.info("Vasculhando todas as subpastas em busca de PDFs...")
        for root, dirs, files in os.walk(pasta_raiz):
            for f in files:
                if f.lower().endswith(".pdf"):
                    nome = f.upper()
                    match_ano = re.search(r"(\d+)", nome.split("ANO")[0])
                    if not match_ano:
                        match_ano = re.search(r"(\d+)", os.path.basename(root).upper())

                    ano = match_ano.group(1) if match_ano else "1"
                    if len(ano) > 1:
                        ano = ano[0]

                    unidade = identificar_unidade_real(f, ano)
                    if unidade:
                        grupos.setdefault((unidade, ano), []).append(os.path.join(root, f))

        log.info(f"Total de lançamentos detectados: {len(grupos)}")

        for (unid_termo, ano), caminhos in grupos.items():
            try:
                unid_formatada = unid_termo.upper()
                titulo = f"{periodo} - {PREFIXO_TITULO} {unid_formatada} - {ano}° ANO"
                log.info(f"🚀 Lançando {unid_termo} - {ano}° Ano: {len(caminhos)} arquivos")

                driver.get(URL_PORTAL)
                wait.until(EC.presence_of_element_located((By.ID, "titulo"))).send_keys(titulo)

                curso = "ENSINO FUNDAMENTAL ANOS INICIAIS" if int(ano) <= 5 else "ENSINO FUNDAMENTAL ANOS FINAIS"

                selecionar_sumo_blindado(driver, wait, ".sumo_cursos", curso)
                selecionar_sumo_blindado(driver, wait, ".sumo_series_anos_meses", ano, eh_ano=True)
                selecionar_sumo_blindado(driver, wait, ".sumo_unidades", unid_termo)
                selecionar_sumo_blindado(driver, wait, ".sumo_turnos", "TUDO")

                tipo_el = driver.find_element(By.ID, "tipo")
                Select(tipo_el).select_by_value("PLANEJAMENTO")
                driver.execute_script("$(arguments[0]).trigger('change');", tipo_el)

                selecionar_sumo_blindado(driver, wait, ".sumo_mes_vigencia", mes_vigencia)
                driver.find_element(By.NAME, "attach_files[]").send_keys("\n".join(caminhos))

                fixado_el = driver.find_element(By.ID, "fixado")
                Select(fixado_el).select_by_value("0")
                driver.execute_script("$(arguments[0]).trigger('change');", fixado_el)

                btn = driver.find_element(By.XPATH, "//button[@type='submit' and contains(., 'Salvar')]")
                driver.execute_script("arguments[0].click();", btn)

                wait.until(EC.staleness_of(btn))
                resultados[(unid_termo, ano)] = ("OK", titulo)
                log.info("✅ Sucesso!")

            except Exception as e:
                resultados[(unid_termo, ano)] = ("FALHA", str(e).splitlines()[0][:200])
                log.error(f"❌ Falha: {unid_termo} {ano}: {e}")
                continue

    except Exception as e:
        log.error(f"Erro fatal: {e}")

    finally:
        try:
            gerar_relatorio(pasta_raiz, periodo, resultados)
        except Exception as e:
            print(f"Erro ao gerar relatório: {e}")
        if driver:
            driver.quit()
        input("\nENTER para fechar...")


if __name__ == "__main__":
    rodar()