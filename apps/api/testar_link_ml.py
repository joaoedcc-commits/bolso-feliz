"""Abre um link de produto do Mercado Livre e mostra o que da para ler dele.

So le a pagina publica do produto que o dono escolheu. Nao usa login nem chaves.
"""
import json
import os
import re
import sys
import urllib.error
import urllib.request

UA = ("Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) "
      "Chrome/124.0 Safari/537.36")


def main():
    urls = os.environ.get("ML_URL", "").split()
    if not urls or not all(u.startswith("https://") for u in urls):
        print("ML_URL ausente ou invalida")
        sys.exit(1)
    for u in urls:
        print("=== link:", u)
        ler(u)


def ler(url):
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept-Language": "pt-BR,pt;q=0.9",
                                               "Accept": "text/html,application/xhtml+xml"})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            final, status, html = r.geturl(), r.status, r.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        print("HTTP", e.code, "ao abrir o link")
        print(e.read().decode("utf-8", "replace")[:300])
        return
    print("status:", status)
    print("url final:", final[:200])
    print("tamanho da pagina:", len(html))

    def meta(prop):
        m = re.search(r'<meta[^>]+(?:property|name)="%s"[^>]+content="([^"]*)"' % re.escape(prop), html)
        return m.group(1) if m else None

    print("og:title:", meta("og:title"))
    print("og:image:", meta("og:image"))
    print("og:description:", (meta("og:description") or "")[:160])
    achou = False
    for bloco in re.findall(r'<script type="application/ld\+json">(.*?)</script>', html, re.S):
        try:
            dado = json.loads(bloco)
        except ValueError:
            continue
        for d in (dado if isinstance(dado, list) else [dado]):
            if isinstance(d, dict) and d.get("@type") == "Product":
                achou = True
                oferta = d.get("offers") or {}
                if isinstance(oferta, list):
                    oferta = oferta[0] if oferta else {}
                print("ld+json Product:", json.dumps({
                    "name": d.get("name"), "image": d.get("image"),
                    "price": oferta.get("price"), "currency": oferta.get("priceCurrency"),
                    "availability": oferta.get("availability"),
                    "rating": (d.get("aggregateRating") or {}).get("ratingValue"),
                    "reviews": (d.get("aggregateRating") or {}).get("reviewCount"),
                }, ensure_ascii=False)[:500])
    if not achou:
        print("sem JSON-LD de produto na pagina")
        m = re.search(r'andes-money-amount__fraction[^>]*>([\d.]+)<', html)
        print("preco no HTML (fracao):", m.group(1) if m else None)


if __name__ == "__main__":
    main()
