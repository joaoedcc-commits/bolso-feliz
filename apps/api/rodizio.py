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


PESO_ARQUIVO = "nichos_peso.json"


def _pesos() -> dict:
    """Rodadas de cada nicho = base (2 para prioridade) x multiplicador medido.

    O multiplicador vem de data/nichos_peso.json, escrito pelo checar_visitas.py
    a partir do relatorio da Shopee: o nicho que mais converte ganha mais rodadas.
    Sem o arquivo, tudo fica como antes.
    """
    try:
        extra = json.loads((ROOT / "data" / PESO_ARQUIVO).read_text(encoding="utf-8"))
    except (FileNotFoundError, ValueError):
        extra = {}
    pesos = {}
    for nicho in ORDEM:
        base = 2 if nicho in PRIORIDADE else 1
        try:
            mult = float(extra.get(nicho, 1))
        except (TypeError, ValueError):
            mult = 1
        # o multiplicador so soma rodadas: nicho prioritario nao perde a
        # prioridade por ter saido mais vezes (a taxa por post cai com isso)
        pesos[nicho] = max(1, min(8, round(base * max(1.0, mult))))
    return pesos


def _sequencia(pesos: dict) -> list:
    """Distribui as rodadas sem dois nichos iguais seguidos."""
    fila = []
    for nicho, peso in pesos.items():
        fila += [nicho] * int(peso)
    saida, anterior = [], None
    while fila:
        fila.sort(key=lambda n: -fila.count(n))  # mais pesado primeiro
        escolha = next((n for n in fila if n != anterior), fila[0])
        saida.append(escolha)
        fila.remove(escolha)
        anterior = escolha
    return saida


def main():
    estado = ROOT / "data" / "last_keyword.txt"
    posicao = ROOT / "data" / "posicao_rodizio.txt"
    sequencia = _sequencia(_pesos())
    try:
        anterior = estado.read_text(encoding="utf-8").strip()
    except FileNotFoundError:
        anterior = ""
    try:
        pos = int(posicao.read_text(encoding="utf-8").strip())
    except (FileNotFoundError, ValueError):
        # primeira vez: continua de onde o rodizio antigo parou, se der
        pos = sequencia.index(anterior) if anterior in sequencia else -1

    pos = (pos + 1) % len(sequencia)
    proximo = sequencia[pos]

    cfg_path = ROOT / "settings.json"
    cfg = json.loads(cfg_path.read_text(encoding="utf-8-sig"))
    cfg["palavras_de_busca"] = NICHOS[proximo]
    cfg_path.write_text(json.dumps(cfg, ensure_ascii=False, indent=4), encoding="utf-8")

    estado.parent.mkdir(parents=True, exist_ok=True)
    estado.write_text(proximo, encoding="utf-8")
    posicao.write_text(str(pos), encoding="utf-8")
    print(f"nicho do ciclo: {proximo} ({pos + 1}/{len(sequencia)})")


if __name__ == "__main__":
    main()
