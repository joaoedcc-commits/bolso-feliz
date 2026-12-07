"""Le o CSV de cliques exportado do painel da Shopee e resume por nicho.

O relatorio de cliques do painel tem as colunas (em portugues, com BOM):
  ID dos Cliques | Tempo dos Cliques | Regiao dos Cliques | Sub_id | Referenciador

O Sub_id vem no formato "cozinha----" (subId + separadores vazios). Clicou em
link antigo, sem subId, aparece como "----" e nao da para atribuir a nicho.

  python importar_cliques.py CAMINHO.csv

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


def resumir(caminho: Path) -> dict:
    with caminho.open(encoding="utf-8-sig", newline="") as f:
        leitor = csv.DictReader(f)
        campos = leitor.fieldnames or []
        col_sub = _coluna(campos, "sub")
        col_data = _coluna(campos, "tempo") or _coluna(campos, "data")
        if not col_sub:
            raise SystemExit(f"CSV sem coluna de Sub_id: {campos}")
        por_nicho, sem_sub, total = Counter(), 0, 0
        dias = []
        for linha in leitor:
            total += 1
            nicho = nicho_do_sub(linha.get(col_sub, ""))
            if nicho:
                por_nicho[nicho] += 1
            else:
                sem_sub += 1
            if col_data and linha.get(col_data):
                dias.append(str(linha[col_data])[:10])
    atribuidos = sum(por_nicho.values())
    return {
        "total": total,
        "atribuidos": atribuidos,
        "sem_subid": sem_sub,
        "por_nicho": dict(por_nicho.most_common()),
        "periodo": [min(dias), max(dias)] if dias else [],
        "atualizado": datetime.now().isoformat(timespec="seconds"),
        "arquivo": caminho.name,
    }


def main():
    if len(sys.argv) < 2:
        raise SystemExit("uso: python importar_cliques.py CAMINHO.csv")
    dados = resumir(Path(sys.argv[1]))
    SAIDA.parent.mkdir(parents=True, exist_ok=True)
    SAIDA.write_text(json.dumps(dados, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(dados, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
