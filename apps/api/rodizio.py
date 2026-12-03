"""Rodizio de nichos: antes de cada ciclo, troca as palavras de busca
para o proximo nicho da fila e grava o nicho usado em data/last_keyword.txt.

Sem isso o ranking sempre escolhe beleza/skincare, porque tem nota maior.
"""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]

NICHOS = {
    "cozinha": [
        "utilidades cozinha", "organizador cozinha", "panela",
        "utensílios cozinha", "potes cozinha", "escorredor",
        "tábua de corte", "jogo de facas",
    ],
    "eletrodomesticos": [
        "air fryer", "fritadeira elétrica", "liquidificador",
        "cafeteira", "sanduicheira", "mixer",
        "batedeira", "chaleira elétrica",
    ],
    "decoracao": [
        "decoração casa", "decoração sala", "quadro decorativo",
        "luminária decorativa", "vaso decorativo", "almofada decorativa",
        "tapete sala", "cortina",
    ],
    "moveis": [
        "rack para sala", "mesa de jantar", "cadeira de jantar",
        "estante", "cômoda", "escrivaninha", "guarda-roupa", "sofá",
    ],
    "skincare": [
        "skincare", "creme facial", "produtos de beleza",
        "sérum facial", "protetor solar",
    ],
    "cama_mesa_banho": [
        "jogo de lençol", "edredom", "toalha de banho",
        "jogo de cama", "travesseiro", "manta",
    ],
    "maquiagem": [
        "maquiagem", "batom", "paleta de sombras",
        "delineador", "kit maquiagem",
    ],
    "organizacao": [
        "organizador de armário", "caixa organizadora", "cabide",
        "sapateira", "prateleira", "organizador de gaveta",
    ],
    "acessorios": [
        "produtos para mulheres", "bolsa feminina", "perfume feminino",
        "relógio feminino", "óculos de sol", "brinco",
    ],
    "iluminacao": [
        "luminária", "lâmpada led", "abajur",
        "fita led", "lustre", "refletor led",
    ],
    "jardim": [
        "vaso de planta", "jardim vertical", "mangueira de jardim",
        "ferramentas de jardim", "suporte de plantas", "regador",
    ],
    "natal": [
        "decoração de natal", "árvore de natal", "pisca pisca led",
        "guirlanda de natal", "enfeite de natal", "luzes de natal",
        "papai noel", "presépio",
    ],
}

# Nichos com prioridade aparecem duas vezes na fila (o dobro de chance).
PRIORIDADE = ["eletrodomesticos", "natal", "cozinha", "decoracao"]

# Nichos sem prioridade: entram entre os de prioridade, um a um.
OUTROS = [
    "moveis", "skincare", "cama_mesa_banho", "maquiagem",
    "organizacao", "acessorios", "iluminacao", "jardim",
]

# Ordem unica (para relatorios e para saber quais nichos existem).
ORDEM = PRIORIDADE + OUTROS


def _sequencia() -> list[str]:
    """Intercala prioridade e os demais: P, O, P, O... Assim dois nichos
    iguais nunca saem seguidos e a prioridade leva o dobro de rodadas."""
    fila, i, j = [], 0, 0
    while j < len(OUTROS):
        fila.append(PRIORIDADE[i % len(PRIORIDADE)])
        i += 1
        fila.append(OUTROS[j])
        j += 1
    fila += [PRIORIDADE[k % len(PRIORIDADE)] for k in range(i, len(PRIORIDADE) * 2)]
    return fila


SEQUENCIA = _sequencia()


def main():
    estado = ROOT / "data" / "last_keyword.txt"
    posicao = ROOT / "data" / "posicao_rodizio.txt"
    try:
        anterior = estado.read_text(encoding="utf-8").strip()
    except FileNotFoundError:
        anterior = ""
    try:
        pos = int(posicao.read_text(encoding="utf-8").strip())
    except (FileNotFoundError, ValueError):
        # primeira vez: continua de onde o rodizio antigo parou, se der
        pos = SEQUENCIA.index(anterior) if anterior in SEQUENCIA else -1

    pos = (pos + 1) % len(SEQUENCIA)
    proximo = SEQUENCIA[pos]

    cfg_path = ROOT / "settings.json"
    cfg = json.loads(cfg_path.read_text(encoding="utf-8-sig"))
    cfg["palavras_de_busca"] = NICHOS[proximo]
    cfg_path.write_text(json.dumps(cfg, ensure_ascii=False, indent=4), encoding="utf-8")

    estado.parent.mkdir(parents=True, exist_ok=True)
    estado.write_text(proximo, encoding="utf-8")
    posicao.write_text(str(pos), encoding="utf-8")
    print(f"nicho do ciclo: {proximo} ({pos + 1}/{len(SEQUENCIA)})")


if __name__ == "__main__":
    main()
