"""Le os CSV de cliques exportados do painel da Shopee e resume por nicho.

O painel limita cada export a 7 dias, entao o agente que baixa o relatorio grava
varias janelas (cliques_1.csv ate cliques_4.csv) e este script junta todas,
sem contar o mesmo clique duas vezes (dedupe pelo ID do clique).

Colunas do relatorio (em portugues, com BOM):
  ID dos Cliques | Tempo dos Cliques | Regiao dos Cliques | Sub_id | Referenciador

O Sub_id vem como "cozinha----" (subId + separadores vazios). Clique em link
antigo, sem subId, aparece como "----" e nao da para atribuir a nicho.

  python importar_cliques.py PASTA
  python importar_cliques.py arquivo1.csv arquivo2.csv

Grava data/cliques.json, que o checar_visitas.py usa para pesar o rodizio.
Grava so o resumo (contagem por nicho), nunca os IDs dos cliques.
"""
import csv
import json
import re
import sys
import unicodedata
from collections import Counter
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(Path(__file__).resolve().parent))

import rodizio  # noqa: E402

SAIDA = ROOT / "data" / "cliques.json"
NICHO_POR_SUB = {"".join(c for c in n if c.isalnum()): n for n in rodizio.ORDEM}


def _sem_acento(texto: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFKD", str(texto or ""))
                   if not unicodedata.combining(c)).lower()


def _coluna(campos: list, *pedacos: str) -> str | None:
    for campo in campos:
        nome = _sem_acento(campo)
        if all(p in nome for p in pedacos):
            return campo
    return None


def nicho_do_sub(valor: str) -> str | None:
    token = re.split(r"-{2,}", (valor or "").strip())[0].strip("- ").strip()
    if not token:
        return None
    return NICHO_POR_SUB.get(token) or (token if token in rodizio.ORDEM else None)


def _arquivos(caminhos: list) -> list:
    saida = []
    for caminho in caminhos:
        p = Path(caminho)
        if p.is_dir():
            saida += sorted(x for x in p.glob("*.csv") if x.is_file())
        elif p.is_file():
            saida.append(p)
    return saida


def resumir(caminhos: list) -> dict:
    arquivos = _arquivos(caminhos)
    if not arquivos:
        raise SystemExit("nenhum CSV encontrado nos caminhos informados")
    por_nicho, sem_sub, total = Counter(), 0, 0
    vistos, dias, lidos = set(), [], []
    for caminho in arquivos:
        with caminho.open(encoding="utf-8-sig", newline="") as f:
            leitor = csv.DictReader(f)
            campos = leitor.fieldnames or []
            col_sub = _coluna(campos, "sub")
            col_id = _coluna(campos, "id")
            col_data = _coluna(campos, "tempo") or _coluna(campos, "data")
            if not col_sub:
                raise SystemExit(f"CSV sem coluna de Sub_id ({caminho.name}): {campos}")
            lidos.append(caminho.name)
            for linha in leitor:
                # as janelas de 7 dias se sobrepoem: o mesmo clique pode vir em
                # dois arquivos e so pode contar uma vez
                chave = (linha.get(col_id) or "").strip() if col_id else str(sorted(linha.items()))
                if chave in vistos:
                    continue
                vistos.add(chave)
                total += 1
                nicho = nicho_do_sub(linha.get(col_sub, ""))
                if nicho:
                    por_nicho[nicho] += 1
                else:
                    sem_sub += 1
                if col_data and linha.get(col_data):
                    dias.append(str(linha[col_data])[:10])
    return {
        "total": total,
        "atribuidos": sum(por_nicho.values()),
        "sem_subid": sem_sub,
        "por_nicho": dict(por_nicho.most_common()),
        "periodo": [min(dias), max(dias)] if dias else [],
        "atualizado": datetime.now().isoformat(timespec="seconds"),
        "arquivos": lidos,
    }


def main():
    if len(sys.argv) < 2:
        raise SystemExit("uso: python importar_cliques.py PASTA [ou arquivos .csv]")
    dados = resumir(sys.argv[1:])
    SAIDA.parent.mkdir(parents=True, exist_ok=True)
    SAIDA.write_text(json.dumps(dados, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(dados, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
