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

# Casa e beleza alternadas, para nao sair dois nichos parecidos seguidos.
ORDEM = [
    "cozinha", "eletrodomesticos", "natal", "moveis",
    "skincare", "cama_mesa_banho", "maquiagem", "organizacao",
    "acessorios", "iluminacao", "jardim", "decoracao",
]


def main():
    estado = ROOT / "data" / "last_keyword.txt"
    try:
        anterior = estado.read_text(encoding="utf-8").strip()
    except FileNotFoundError:
        anterior = ""
    if anterior in ORDEM:
        proximo = ORDEM[(ORDEM.index(anterior) + 1) % len(ORDEM)]
    else:
        proximo = ORDEM[0]

    cfg_path = ROOT / "settings.json"
    cfg = json.loads(cfg_path.read_text(encoding="utf-8-sig"))
    cfg["palavras_de_busca"] = NICHOS[proximo]
    cfg_path.write_text(json.dumps(cfg, ensure_ascii=False, indent=4), encoding="utf-8")

    estado.parent.mkdir(parents=True, exist_ok=True)
    estado.write_text(proximo, encoding="utf-8")
    print(f"nicho do ciclo: {proximo}")


if __name__ == "__main__":
    main()
