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
        "cafeteira", "sanduicheira", "mixer de cozinha",
        "batedeira", "chaleira elétrica",
    ],
    "decoracao": [
        "decoração casa", "decoração sala", "quadro decorativo",
        "luminária decorativa", "vaso decorativo", "almofada decorativa",
        "tapete sala", "cortina", "espelho decorativo", "espelho de parede",
        "vaso pequeno decorativo", "vaso de cerâmica pequeno", "vaso de mesa",
    ],
    "moveis": [
        "rack para sala", "mesa de jantar", "cadeira de jantar",
        "estante", "cômoda", "escrivaninha", "guarda-roupa", "sofá",
        "criado mudo", "mesa de cabeceira",
    ],
    "skincare": [
        "protetor solar principia", "principia protetor facial",
        "principia fps 50", "principia protetor solar corpo",
        "skincare", "creme facial", "sérum facial", "produtos de beleza",
        "protetor solar",  # so por atribuicao de vendas; o filtro exige Principia
    ],
    "cama_mesa_banho": [
        "jogo de lençol", "edredom", "toalha de banho",
        "jogo de cama", "travesseiro", "manta",
        "jogo de lençol casal 400 fios", "lençol 400 fios", "jogo de lençol 400 fios",
    ],
    # Maquiagem so das marcas pedidas pelo dono (24/12/2026): o pipeline
    # descarta qualquer produto que nao seja delas (MARCAS_MAQUIAGEM).
    "maquiagem": [
        "avon maquiagem", "batom o boticário", "make b boticário",
        "eudora maquiagem", "bruna tavares", "vult maquiagem",
        "boca rosa beauty", "quem disse berenice",
    ],
    "organizacao": [
        "organizador de armário", "caixa organizadora", "cabide",
        "sapateira", "prateleira", "organizador de gaveta",
    ],
    "acessorios": [
        "produtos para mulheres", "bolsa feminina", "perfume feminino",
        "relógio feminino", "óculos de sol", "brinco",
        "capa de celular", "película de celular", "carregador de celular",
    ],
    "iluminacao": [
        "luminária", "lâmpada decorativa", "abajur", "abajur de mesa",
        "fita led quarto", "lustre", "luminária de mesa", "luminária pendente",
        "luminária de parede",
    ],
    "jardim": [
        "vaso de planta", "jardim vertical", "mangueira de jardim",
        "ferramentas de jardim", "suporte de plantas", "regador",
    ],
    # Pedido do dono (24/12/2026): sai todo o nicho de Natal; entram roupas
    # femininas e perfumes.
    "roupas_femininas": [
        "vestido feminino", "blusa feminina", "calça feminina",
        "conjunto feminino", "saia feminina", "cropped feminino",
        "pijama feminino", "moda feminina",
    ],
    "perfumes": [
        "perfume feminino", "perfume masculino", "perfume importado",
        "body splash", "colônia", "kit perfume",
        "perfume árabe", "perfume 100ml",
    ],
    # Cabelo so das marcas pedidas pelo dono (25/12/2026): o pipeline descarta
    # o que nao for delas (MARCAS_CABELO).
    # Cabelo so das marcas pedidas pelo dono (25/12/2026): o pipeline descarta
    # o que nao for delas (MARCAS_CABELO). Shampoo e condicionador tem lista
    # propria (MARCAS_SHAMPOO), valida em qualquer nicho.
    "cabelo": [
        "shampoo l'oréal professionnel", "wella professionals",
        "truss professional", "kérastase", "lola cosmetics",
        "eudora siàge", "salon line", "redken", "joico",
        "elseve", "pantene",
    ],
    "casa": [
        "produtos para casa", "utilidades domésticas", "artigos para casa",
        "utensílios domésticos", "acessórios para casa", "itens para casa",
        "kit para casa", "organizador multiuso",
    ],
    # Presentes uteis (16/12/2026): itens de uso diario que servem de presente
    # sem precisar ter "presente" no nome. Termos escolhidos a partir de
    # pesquisa de mercado e com pouca sobreposicao com os nichos acima.
    "presentes_uteis": [
        "air fryer", "liquidificador", "ferro de passar", "copo térmico",
        "pipoqueira elétrica", "purificador de água", "aspirador robô",
        "lixeira com sensor",
    ],
}

# Rodadas de base de cada nicho, antes do multiplicador medido; quem nao
# esta aqui entra com 1. Enfase pedida pelo dono (15/12/2026): presentes e
# produtos para casa em geral saem mais vezes, sem tirar
# nenhum dos nichos que ja existiam.
BASE = {
    "roupas_femininas": 4,
    "perfumes": 4,
    "casa": 4,
    "eletrodomesticos": 2,
    "cozinha": 2,
    "decoracao": 2,
}

# Nichos sem base propria: entram entre os demais, um a um.
OUTROS = [
    "moveis", "skincare", "cama_mesa_banho", "maquiagem",
    "organizacao", "acessorios", "iluminacao", "jardim", "cabelo",
    "presentes_uteis",
]

# Ordem unica (para relatorios e para saber quais nichos existem).
ORDEM = list(BASE) + OUTROS


PESO_ARQUIVO = "nichos_peso.json"

# Enfase em produtos para casa (pedido do dono em 21/12/2026): rodadas por
# volta que vencem o peso medido e o ritmo.json. O maximo por nicho e 8.
CASA_RODADAS = {
    "casa": 8, "cozinha": 9, "decoracao": 10, "organizacao": 4,
    "cama_mesa_banho": 1, "moveis": 3, "iluminacao": 3,
}

# Nota minima pedida pelo dono (15/12/2026) para todos os nichos. O
# settings.json do repositorio nao e editado: com o plantao rodando, um commit
# nesse arquivo gera conflito no pull do bot. O rodizio reaplica o valor em
# cada ciclo, antes de gravar o arquivo que o ciclo le em seguida.
NOTA_MINIMA = 4.7


def _pesos() -> dict:
    """Rodadas de cada nicho = base (BASE, 1 para os demais) x multiplicador medido.

    O multiplicador vem de data/nichos_peso.json, escrito pelo checar_visitas.py
    a partir dos cliques (ou, sem cliques recentes, das conversoes) da Shopee.
    O multiplicador so soma rodadas: a enfase de um nicho nao some por ter
    saido mais vezes.

    Como cada rodada e um numero inteiro, a sobra do arredondamento vai para
    quem tem a maior fracao: um nicho com 1,47x nao perde o ganho por causa do
    round().
    """
    try:
        extra = json.loads((ROOT / "data" / PESO_ARQUIVO).read_text(encoding="utf-8"))
    except (FileNotFoundError, ValueError):
        extra = {}
    # Pesos fixos pedidos pelo dono (15/12/2026): jardim 1,0 e cabelo 1,3.
    # Vencem a medicion de data/nichos_peso.json, que o checar_visitas reescreve
    # a cada 6h. Leitura protegida: um ritmo.json ausente ou invalido nao pode
    # derrubar o rodizio em silencio.
    try:
        fixos = json.loads((ROOT / "data" / "ritmo.json").read_text(encoding="utf-8")).get("pesos_fixos", {})
    except (FileNotFoundError, ValueError):
        fixos = {}
    extra.update(fixos)
    bruto = {}
    for nicho in ORDEM:
        base = int(BASE.get(nicho, 1))
        try:
            mult = float(extra.get(nicho, 1))
        except (TypeError, ValueError):
            mult = 1
        bruto[nicho] = min(12.0, base * max(1.0, mult))
    pesos = {n: max(1, int(v)) for n, v in bruto.items()}
    alvo = max(len(ORDEM), round(sum(bruto.values())))
    sobra = alvo - sum(pesos.values())
    fracao = sorted(ORDEM, key=lambda n: -(bruto[n] - int(bruto[n])))
    for nicho in fracao[:max(0, sobra)]:
        pesos[nicho] = min(12, pesos[nicho] + 1)
    # Rodadas fixas pedidas pelo dono (15/12/2026): cabelo sai exatamente 2
    # vezes por volta, sem depender do arredondamento da sobra. Aplicado depois
    # da distribuicao para nao alterar nenhum outro nicho. Leitura protegida
    # para um ritmo.json ausente ou invalido nao derrubar o rodizio em silencio.
    try:
        rodadas = json.loads((ROOT / "data" / "ritmo.json").read_text(encoding="utf-8")).get("rodadas_fixas", {})
    except (FileNotFoundError, ValueError):
        rodadas = {}
    for nicho, qtd in rodadas.items():
        if nicho in pesos:
            try:
                pesos[nicho] = max(1, min(12, int(qtd)))
            except (TypeError, ValueError):
                # Valor invalido: mantem o peso medido em vez de derrubar o
                # rodizio em silencio e deixar o plantao com keyword velha.
                pass
    for nicho, qtd in CASA_RODADAS.items():
        pesos[nicho] = max(1, min(12, int(qtd)))
    return pesos


def _sequencia(pesos: dict) -> list:
    """Distribui as rodadas espalhadas, sem dois nichos iguais seguidos.

    Round-robin ponderado suave: cada nicho acumula seu peso a cada passo e o
    maior saldo sai, pagando o total. Nichos pesados ficam bem espalhados, sem
    sobrar um bloco repetido no fim da volta.
    """
    total = sum(int(v) for v in pesos.values())
    saldo = {n: 0 for n in pesos}
    saida = []
    for _ in range(total):
        for n, v in pesos.items():
            saldo[n] += int(v)
        escolha = max((n for n in pesos if int(pesos[n]) > 0 and n != (saida[-1] if saida else None)),
                      key=lambda n: saldo[n])
        saldo[escolha] -= total
        saida.append(escolha)
    # Fim da volta emenda com o inicio da proxima: troca o ultimo por um
    # item do meio que nao repita vizinho, se os dois pontas forem iguais.
    if len(saida) > 3 and saida[0] == saida[-1]:
        for k in range(len(saida) // 2, len(saida) - 2):
            a, b = saida[k - 1], saida[k + 1]
            if saida[-1] not in (a, b) and saida[k] not in (saida[-2], saida[0]):
                saida[k], saida[-1] = saida[-1], saida[k]
                break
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
    cfg["nota_minima"] = max(float(cfg.get("nota_minima", 0)), NOTA_MINIMA)
    # Ritmo e janela pedidos pelo dono (15/12/2026): 10 por hora ate 00:00.
    # "24:00" e a meia-noite na conta de slots do schedule.py; gravar "00:00"
    # daria um unico slot por dia. O valor mora em data/ritmo.json para poder
    # ser revertido sem mexer no settings.json versionado: o plantao reescreve
    # esse arquivo a cada ciclo e um commit nele causa conflito no pull.
    try:
        ritmo_cfg = json.loads((ROOT / "data" / "ritmo.json").read_text(encoding="utf-8"))
    except (FileNotFoundError, ValueError):
        ritmo_cfg = {}
    # Comissao minima pedida pelo dono (01/01/2027): so acima de 10%. Vem do
    # ritmo.json porque o settings.json e reescrito a cada ciclo.
    if "comissao_minima" in ritmo_cfg:
        cfg["comissao_minima"] = max(float(cfg.get("comissao_minima", 0)), float(ritmo_cfg["comissao_minima"]))
    cfg["mensagens_por_hora"] = int(ritmo_cfg.get("mensagens_por_hora", 9))
    cfg["janela_fim"] = ritmo_cfg.get("janela_fim", "22:00")
    # Espacamento tambem vem do ritmo.json (settings.json nao recebe commits).
    for chave in ("intervalo_minimo_minutos", "tolerancia_minutos", "variacao_minutos"):
        if chave in ritmo_cfg:
            cfg[chave] = int(ritmo_cfg[chave])
    cfg_path.write_text(json.dumps(cfg, ensure_ascii=False, indent=4), encoding="utf-8")

    estado.parent.mkdir(parents=True, exist_ok=True)
    estado.write_text(proximo, encoding="utf-8")
    posicao.write_text(str(pos), encoding="utf-8")
    print(f"nicho do ciclo: {proximo} ({pos + 1}/{len(sequencia)})")


if __name__ == "__main__":
    main()
