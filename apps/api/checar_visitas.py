"""Mede o resultado de cada nicho no relatorio da Shopee e ajusta o rodizio.

O que a API de afiliados entrega: conversoes (pedidos). Cliques nao existem no
schema da API (conferido na conta: so conversionReport/validatedReport e as
ofertas), por isso o peso usa conversao por post.

O subId do link curto e o nome do nicho sem "_" (a Shopee recusa underline com
"invalid sub id"), entao da para ver de qual nicho veio cada conversao. A
Shopee devolve o subId com separadores vazios ("cozinha----"): o parse corta
nisso. Quando a conversao vem de link antigo sem subId, o nicho e deduzido pelo
nome do produto.

  python checar_visitas.py

Grava data/visitas.txt (relatorio) e data/nichos_peso.json (multiplicadores).
Nao envia nada no WhatsApp.
"""
import json
import re
import sqlite3
import sys
import time
import unicodedata
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(Path(__file__).resolve().parent))

from modules.config import load_env  # noqa: E402

load_env()
from modules.shopee.client import ShopeeClient  # noqa: E402
import rodizio  # noqa: E402

DIAS = 30
LIMITE = 200
# posts de um nicho necessarios para o peso dele valer por inteiro; com menos, o
# ajuste fica perto de 1 para uma venda sorteada nao virar 4x
AMOSTRA_POSTS = 20
# o resumo de cliques (data/cliques.json) so vale por 7 dias; mais velho que
# isso, o rodizio volta a usar venda por post
DIAS_CLIQUES = 7
CLIQUES = ROOT / "data" / "cliques.json"
# encolhimento do peso por clique: 3 cliques num nicho nao pesam como 30
CLIQUES_SUAVIZA = 5

# a Shopee so aceita letras e numeros no subId; o mesmo corte feito no pipeline
NICHO_POR_SUB = {"".join(c for c in n if c.isalnum()): n for n in rodizio.ORDEM}


def _consulta(inicio: int, fim: int) -> str:
    return f"""query {{ conversionReport(purchaseTimeStart: {inicio}, purchaseTimeEnd: {fim}, limit: {LIMITE}) {{
        nodes {{ conversionId purchaseTime utmContent totalCommission
                 orders {{ items {{ itemName }} }} }}
        pageInfo {{ hasNextPage }} }} }}"""


def _sem_acento(texto: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFKD", str(texto or ""))
                   if not unicodedata.combining(c)).lower()


def _nicho_por_nome(nomes: list) -> str | None:
    """Deduz o nicho pelo nome do produto, para venda de link antigo sem subId.

    Usa as palavras de busca de cada nicho (rodizio.NICHOS). E o caso do
    protetor solar vendido em 05/12: o link era de antes do subId e a venda
    ficava como "sem marca", sem dar peso ao skincare.
    """
    pontos = {}
    for nome in nomes:
        texto = _sem_acento(nome)
        for nicho in rodizio.ORDEM:
            if any(_sem_acento(kw) in texto for kw in rodizio.NICHOS[nicho]):
                pontos[nicho] = pontos.get(nicho, 0) + 1
                break
    return max(pontos, key=pontos.get) if pontos else None


def partes_do_sub(valor: str) -> list:
    """Pedacos preenchidos do Sub_id, na ordem: [nicho, item, ...].

    A Shopee junta os subIds com "-" e deixa os separadores vazios no fim
    ("cozinha----"), por isso os pedacos vazios saem fora.
    """
    return [p.strip() for p in re.split(r"[-_]", (valor or "").strip()) if p.strip()]


def nicho_da_conversao(utm: str, nomes: list) -> tuple[str, str]:
    """Devolve (nicho, origem), com origem 'subId' ou 'nome'.

    O utmContent chega como "cozinha----" (subId + 4 separadores vazios) ou, nos
    links novos, "cozinha-1234567890----" (nicho + ID do anuncio).
    """
    partes = partes_do_sub(utm)
    token = partes[0] if partes else ""
    nicho = NICHO_POR_SUB.get(token) or (token if token in rodizio.ORDEM else None)
    if nicho:
        return nicho, "subId"
    deduzido = _nicho_por_nome(nomes)
    if deduzido:
        return deduzido, "nome"
    return "sem_marca", "sem_marca"


def _envios_por_nicho(inicio: str) -> dict:
    """Posts realmente enviados por nicho no periodo (coluna nicho do banco).

    Sem isso o peso olhava conversao absoluta: um nicho que sai 2x mais teria
    o dobro de conversoes sem ser melhor. O que importa e conversao por post.
    """
    try:
        arquivo = ROOT / "data" / "bolsofeliz.db"
        if not arquivo.exists():
            return {}
        db = sqlite3.connect(str(arquivo))
        try:
            linhas = db.execute(
                "SELECT nicho, COUNT(*) FROM posts WHERE status='enviado' "
                "AND nicho IS NOT NULL AND created_at>=? GROUP BY nicho", (inicio,)).fetchall()
        finally:
            db.close()
        return {str(n): int(c) for n, c in linhas}
    except sqlite3.Error:
        return {}


def _nomes_por_item() -> dict:
    """Nome do anuncio por itemId, lido do nosso banco (posts ja enviados).

    O relatorio de cliques so traz o itemId no subId; o nome sai daqui para o
    relatorio dizer qual produto teve o clique.
    """
    try:
        arquivo = ROOT / "data" / "bolsofeliz.db"
        if not arquivo.exists():
            return {}
        db = sqlite3.connect(str(arquivo))
        try:
            linhas = db.execute(
                "SELECT item_id, name FROM posts WHERE item_id IS NOT NULL "
                "AND name IS NOT NULL ORDER BY created_at DESC").fetchall()
        finally:
            db.close()
        nomes = {}
        for item, nome in linhas:
            nomes.setdefault(str(item), str(nome))
        return nomes
    except sqlite3.Error:
        return {}


def multiplicadores(contagem: dict, envios: dict, ordem: list) -> dict:
    """Multiplicador de rodadas por nicho: conversao por post / media geral.

    Fica entre 0,5 e 4. Todos os nichos da ordem entram no resultado, inclusive
    os que nao converteram (0,5): antes o nicho zerado saia do arquivo e voltava
    ao peso base, podendo pesar mais que um nicho mediano.

    A amostra e encolhida por nicho, nao pelo total: com posts/(posts+20), um
    nicho com 2 posts e 1 venda nao vira 4x por causa de uma venda sorteada,
    enquanto um nicho com 47 posts e 1 venda nao desaba. Nicho sem post no
    periodo fica com peso 1 (sem evidencia), nao com o peso de quem vendeu mal.
    """
    total_conv = sum(int(v) for v in contagem.values())
    total_env = sum(int(v) for v in envios.values())
    if not total_conv or not total_env:
        return {}
    media = total_conv / total_env
    pesos = {}
    for nicho in ordem:
        posts = int(envios.get(nicho) or 0)
        taxa = int(contagem.get(nicho) or 0) / posts if posts else 0.0
        bruto = max(0.5, min(4.0, taxa / media))
        fator = posts / (posts + AMOSTRA_POSTS) if posts else 0.0
        pesos[nicho] = round(1 + (bruto - 1) * fator, 2)
    return pesos


def multiplicadores_cliques(cliques: dict, envios: dict, ordem: list) -> dict:
    """Multiplicador por clique por post: interesse medido, nao volume bruto.

    Clique por post compara nichos que saem mais vezes com os que saem menos.
    A amostra e encolhida por posts e por cliques: 3 cliques num nicho nao
    pesam como 30. Nicho sem clique nenhum fica no peso base (1), para nao
    derrubar quem tem venda mas ainda nao teve clique atribuido.
    """
    total_cliques = sum(int(v) for v in cliques.values())
    total_posts = sum(int(v) for v in envios.values())
    if not total_cliques or not total_posts:
        return {}
    media = total_cliques / total_posts
    pesos = {}
    for nicho in ordem:
        posts = int(envios.get(nicho) or 0)
        n = int(cliques.get(nicho) or 0)
        taxa = n / posts if posts else 0.0
        bruto = max(0.5, min(4.0, taxa / media))
        fator = (posts / (posts + AMOSTRA_POSTS)) * (n / (n + CLIQUES_SUAVIZA))
        pesos[nicho] = round(1 + (bruto - 1) * fator, 2)
    return pesos


def cliques_recentes() -> dict | None:
    """Resumo de cliques do painel, se o arquivo existir e for dos ultimos dias."""
    try:
        dados = json.loads(CLIQUES.read_text(encoding="utf-8"))
        quando = datetime.fromisoformat(str(dados.get("atualizado") or ""))
    except (FileNotFoundError, ValueError):
        return None
    if (datetime.now() - quando).days > DIAS_CLIQUES:
        return None
    if not dados.get("por_nicho"):
        return None
    return dados


def main():
    cliente = ShopeeClient()
    fim = int(time.time())
    inicio = fim - DIAS * 24 * 3600
    linhas = [f"periodo: ultimos {DIAS} dias", ""]
    pesos = {}

    try:
        dados = cliente.query(_consulta(inicio, fim))["conversionReport"]
    except Exception as e:
        linhas.append(f"consulta falhou: {str(e)[:300]}")
        linhas.append("")
        linhas.append("nada foi alterado no rodizio")
        (ROOT / "data" / "visitas.txt").write_text("\n".join(linhas) + "\n", encoding="utf-8")
        print("\n".join(linhas))
        return

    nodes = dados.get("nodes") or []
    contagem, comissao, origem = {}, {}, {}
    for n in nodes:
        nomes = [i.get("itemName") for o in (n.get("orders") or [])
                 for i in (o.get("items") or [])]
        nicho, de_onde = nicho_da_conversao(n.get("utmContent"), nomes)
        contagem[nicho] = contagem.get(nicho, 0) + 1
        if de_onde == "nome":
            origem[nicho] = origem.get(nicho, 0) + 1
        try:
            comissao[nicho] = comissao.get(nicho, 0.0) + float(n.get("totalCommission") or 0)
        except (TypeError, ValueError):
            comissao.setdefault(nicho, 0.0)

    total = sum(contagem.values())
    linhas.append(f"conversoes: {total}")
    linhas.append("")
    for nicho, qtd in sorted(contagem.items(), key=lambda kv: -kv[1]):
        det = f"  {nicho}: {qtd} conversoes | R$ {comissao.get(nicho, 0):.2f} de comissao"
        if origem.get(nicho):
            det += f" | {origem[nicho]} deduzida(s) pelo nome do produto"
        linhas.append(det)

    if contagem.get("sem_marca"):
        linhas.append("")
        linhas.append(f"  {contagem['sem_marca']} conversoes vieram de link sem subId "
                      "e produto nao reconhecido; nao entram no peso")

    com_nicho = {k: v for k, v in contagem.items() if k != "sem_marca"}
    envios = _envios_por_nicho(datetime.fromtimestamp(inicio).isoformat(timespec="seconds"))
    if envios:
        linhas.append("")
        linhas.append(f"posts enviados no periodo: {sum(envios.values())}")

    pesos = {}
    fonte = ""
    cliques = cliques_recentes()
    if cliques:
        por = {k: int(v) for k, v in cliques["por_nicho"].items()}
        periodo = " a ".join(cliques.get("periodo") or [])
        linhas.append("")
        linhas.append(f"cliques do painel ({periodo}, resumo de "
                      f"{str(cliques.get('atualizado') or '')[:16]}): "
                      f"{cliques.get('total')} no total, {cliques.get('atribuidos')} com subId")
        linhas.append("  " + ", ".join(f"{k}={v}" for k, v in por.items()))
        if cliques.get("sem_subid"):
            linhas.append(f"  {cliques['sem_subid']} cliques de link sem subId nao entram no peso")
        por_item = {str(k): int(v) for k, v in (cliques.get("por_item") or {}).items()}
        if por_item:
            nomes = _nomes_por_item()
            linhas.append("")
            linhas.append("produtos com mais cliques:")
            for item, qtd in sorted(por_item.items(), key=lambda kv: -kv[1])[:10]:
                linhas.append(f"  {qtd:>3}x  {nomes.get(item) or 'item ' + item}")
        pesos = multiplicadores_cliques(por, envios, rodizio.ORDEM)
        fonte = "clique por post"
    else:
        pesos = multiplicadores(com_nicho, envios, rodizio.ORDEM)
        fonte = "conversao por post"

    # Mesmos pesos fixos aplicados pelo rodizio: o relatorio e o JSON gravado
    # passam a mostrar o peso efetivo, nao so o medido bruto.
    try:
        fixos = json.loads((ROOT / "data" / "ritmo.json").read_text(encoding="utf-8")).get("pesos_fixos", {})
    except (FileNotFoundError, ValueError):
        fixos = {}
    pesos.update(fixos)

    if pesos:
        linhas.append("")
        linhas.append(f"multiplicador do rodizio ({fonte}): " + ", ".join(
            f"{k}={v}" for k, v in sorted(pesos.items(), key=lambda kv: -kv[1])))
    elif com_nicho:
        linhas.append("")
        linhas.append("ha resultado por nicho, mas nenhum post do periodo tem o nicho "
                      "registrado: rodizio segue nos pesos de base ate juntar posts com nicho")
    else:
        linhas.append("")
        linhas.append("sem conversoes com nicho no periodo: o rodizio segue igual (pesos de base)")

    if not cliques:
        linhas.append("")
        linhas.append(f"sem resumo de cliques recente (data/cliques.json ate {DIAS_CLIQUES} dias): "
                      "o peso usa conversao por post")

    (ROOT / "data" / "visitas.txt").write_text("\n".join(linhas) + "\n", encoding="utf-8")
    (ROOT / "data" / "nichos_peso.json").write_text(
        json.dumps(pesos, ensure_ascii=False, indent=2), encoding="utf-8")
    print("\n".join(linhas))


if __name__ == "__main__":
    main()
