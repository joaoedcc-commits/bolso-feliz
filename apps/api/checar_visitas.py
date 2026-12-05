"""Mede o resultado de cada nicho no relatorio da Shopee e ajusta o rodizio.

O que a API entrega: conversoes (pedidos) por subId, nao cliques. O subId do
link e o nome do nicho (ver pipeline.py), entao da para ver de qual nicho veio
cada conversao. O nicho que mais converte ganha mais rodadas no rodizio.

  python checar_visitas.py

Grava data/visitas.txt (relatorio) e data/nichos_peso.json (multiplicadores).
Nao envia nada no WhatsApp.
"""
import json
import sqlite3
import sys
import time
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
# conversoes com subId necessarias para o peso valer por inteiro; com menos, o
# ajuste fica perto de 1 para nao mudar o rodizio com pouca amostra
AMOSTRA_MINIMA = 20


def _consulta(inicio: int, fim: int) -> str:
    return f"""query {{ conversionReport(purchaseTimeStart: {inicio}, purchaseTimeEnd: {fim}, limit: {LIMITE}) {{
        nodes {{ conversionId purchaseTime utmContent totalCommission }}
        pageInfo {{ hasNextPage }} }} }}"""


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


def multiplicadores(contagem: dict, envios: dict, ordem: list) -> dict:
    """Multiplicador de rodadas por nicho: conversao por post / media geral.

    Fica entre 0,5 e 4. Todos os nichos da ordem entram no resultado, inclusive
    os que nao converteram (0,5): antes o nicho zerado saia do arquivo e voltava
    ao peso base, podendo pesar mais que um nicho mediano.
    """
    total_conv = sum(int(v) for v in contagem.values())
    total_env = sum(int(v) for v in envios.values())
    if not total_conv or not total_env:
        return {}
    media = total_conv / total_env
    padrao = total_env / max(1, len(ordem))
    fator = min(1.0, total_conv / AMOSTRA_MINIMA)
    pesos = {}
    for nicho in ordem:
        posts = int(envios.get(nicho) or 0) or padrao
        taxa = int(contagem.get(nicho) or 0) / max(1, posts)
        bruto = max(0.5, min(4.0, taxa / media))
        pesos[nicho] = round(1 + (bruto - 1) * fator, 2)
    return pesos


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
    contagem, comissao = {}, {}
    for n in nodes:
        # "----" e o que a Shopee devolve quando o link nao tem subId
        nicho = (n.get("utmContent") or "").strip()
        if nicho not in rodizio.ORDEM:
            nicho = "sem_marca"
        contagem[nicho] = contagem.get(nicho, 0) + 1
        try:
            comissao[nicho] = comissao.get(nicho, 0.0) + float(n.get("totalCommission") or 0)
        except (TypeError, ValueError):
            comissao.setdefault(nicho, 0.0)

    total = sum(contagem.values())
    linhas.append(f"conversoes: {total}")
    linhas.append("")
    for nicho, qtd in sorted(contagem.items(), key=lambda kv: -kv[1]):
        linhas.append(f"  {nicho}: {qtd} conversoes | R$ {comissao.get(nicho, 0):.2f} de comissao")

    if contagem.get("sem_marca"):
        linhas.append("")
        linhas.append(f"  {contagem['sem_marca']} conversoes vieram de link sem subId "
                      "(antes do link curto com o nicho); nao entram no peso")

    com_nicho = {k: v for k, v in contagem.items() if k != "sem_marca"}
    envios = _envios_por_nicho(datetime.fromtimestamp(inicio).isoformat(timespec="seconds"))
    if envios:
        linhas.append("")
        linhas.append(f"posts enviados no periodo: {sum(envios.values())}")

    pesos = multiplicadores(com_nicho, envios, rodizio.ORDEM)
    if pesos:
        linhas.append("")
        linhas.append("multiplicador do rodizio (conversao por post): " + ", ".join(
            f"{k}={v}" for k, v in sorted(pesos.items(), key=lambda kv: -kv[1])))
    elif com_nicho:
        linhas.append("")
        linhas.append("ha conversoes com subId, mas nenhum post do periodo tem o nicho "
                      "registrado: rodizio segue nos pesos de base ate juntar posts com nicho")
    else:
        linhas.append("")
        linhas.append("sem conversoes com subId no periodo: o rodizio segue igual (pesos de base)")

    (ROOT / "data" / "visitas.txt").write_text("\n".join(linhas) + "\n", encoding="utf-8")
    (ROOT / "data" / "nichos_peso.json").write_text(
        json.dumps(pesos, ensure_ascii=False, indent=2), encoding="utf-8")
    print("\n".join(linhas))


if __name__ == "__main__":
    main()
