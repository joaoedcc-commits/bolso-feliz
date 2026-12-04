"""Mede o resultado de cada nicho no relatorio da Shopee e ajusta o rodizio.

O que a API entrega: conversoes (pedidos) por subId, nao cliques. O subId do
link e o nome do nicho (ver pipeline.py), entao da para ver de qual nicho veio
cada conversao. O nicho que mais converte ganha mais rodadas no rodizio.

  python checar_visitas.py

Grava data/visitas.txt (relatorio) e data/nichos_peso.json (multiplicadores).
Nao envia nada no WhatsApp.
"""
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(Path(__file__).resolve().parent))

from modules.config import load_env  # noqa: E402

load_env()
from modules.shopee.client import ShopeeClient  # noqa: E402
import rodizio  # noqa: E402

DIAS = 30
LIMITE = 200


def _consulta(inicio: int, fim: int) -> str:
    return f"""query {{ conversionReport(purchaseTimeStart: {inicio}, purchaseTimeEnd: {fim}, limit: {LIMITE}) {{
        nodes {{ conversionId purchaseTime utmContent totalCommission }}
        pageInfo {{ hasNextPage }} }} }}"""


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
    if com_nicho:
        media = sum(com_nicho.values()) / len(com_nicho)
        for nicho, qtd in com_nicho.items():
            # 1.0 = media; o dobro da media leva o dobro de rodadas
            pesos[nicho] = round(max(0.5, min(4.0, qtd / media)), 2)
        linhas.append("")
        linhas.append("multiplicador do rodizio: " + ", ".join(
            f"{k}={v}" for k, v in sorted(pesos.items())))
    else:
        linhas.append("")
        linhas.append("sem conversoes no periodo: o rodizio segue igual (todos com peso 1)")

    (ROOT / "data" / "visitas.txt").write_text("\n".join(linhas) + "\n", encoding="utf-8")
    (ROOT / "data" / "nichos_peso.json").write_text(
        json.dumps(pesos, ensure_ascii=False, indent=2), encoding="utf-8")
    print("\n".join(linhas))


if __name__ == "__main__":
    main()
