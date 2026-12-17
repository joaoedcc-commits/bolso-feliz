"""Confere o rodizio de nichos: quantos candidatos e quantos produtos aprovados
nos filtros cada nicho traz agora. Nao envia nada no WhatsApp.

  python checar_nichos.py

Grava o relatorio em data/nichos.txt (o workflow faz commit dele).
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(Path(__file__).resolve().parent))

from modules.config import load_env  # noqa: E402

load_env()
from modules.pipeline.pipeline import _filters, collect_candidates, _fora_do_perfil  # noqa: E402
from modules.scoring.scorer import rank  # noqa: E402
from modules.settings import load_settings  # noqa: E402
from modules.shopee.client import ShopeeClient  # noqa: E402
from modules.whatsapp.imagem import baixar  # noqa: E402
import rodizio  # noqa: E402


def main():
    cfg = load_settings()
    # o rodizio reaplica esta nota a cada ciclo; a checagem usa o mesmo valor
    cfg["nota_minima"] = max(float(cfg.get("nota_minima", 0)), rodizio.NOTA_MINIMA)
    shopee = ShopeeClient()
    cap = float(cfg.get("desconto_maximo", 60))
    linhas, vazios = [], []

    for nome in rodizio.ORDEM:
        c = dict(cfg)
        c["palavras_de_busca"] = rodizio.NICHOS[nome]
        c["paginas_por_busca"] = 1  # checagem leve: 12 nichos x 8 palavras ja e muita chamada
        try:
            cands, falhas = collect_candidates(c, shopee)
        except Exception as e:
            linhas.append(f"{nome}: ERRO {e}")
            vazios.append(nome)
            continue
        if falhas and not cands:
            linhas.append(f"{nome}: ERRO busca falhou ({falhas[0]})")
            vazios.append(nome)
            continue
        cands = [p for p in cands if float(p.get("priceDiscountRate") or 0) <= cap]
        cands = [p for p in cands if not _fora_do_perfil(p)]
        aprovados = rank(cands, _filters(cfg), cfg.get("pesos"), top=8)
        if not aprovados:
            vazios.append(nome)
        linhas.append(f"{nome}: candidatos={len(cands)} aprovados={len(aprovados)} | busca: {', '.join(rodizio.NICHOS[nome][:3])}")
        for p in aprovados[:3]:
            linhas.append(
                "    - {} | R$ {} | com {:.0f}% | nota {} | {} vendas".format(
                    str(p.get("productName"))[:55], p.get("price"),
                    float(p.get("commissionRate") or 0) * 100,
                    p.get("ratingStar"), p.get("sales"),
                )
            )
        if aprovados:
            try:
                b64, tipo = baixar(aprovados[0].get("imageUrl") or "")
                linhas.append(f"    foto: OK {tipo} {len(b64) * 3 // 4 // 1024} KB")
            except Exception as e:
                linhas.append(f"    foto: FALHOU ({str(e)[:70]})")

    resumo = [
        f"nichos: {len(rodizio.ORDEM)} | com produto aprovado: {len(rodizio.ORDEM) - len(vazios)}",
        ("sem produto: " + ", ".join(vazios)) if vazios else "todos os nichos com produto",
        "",
    ]
    texto = "\n".join(resumo + linhas)
    print(texto)
    (ROOT / "data").mkdir(exist_ok=True)
    (ROOT / "data" / "nichos.txt").write_text(texto + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
