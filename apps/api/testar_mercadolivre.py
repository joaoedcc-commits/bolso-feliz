"""Teste da API do Mercado Livre: pede acesso e tenta buscar 3 produtos.

Nao imprime chaves nem token. Mostra so status HTTP e dados publicos do produto.
"""
import json
import os
import sys
import urllib.error
import urllib.parse
import urllib.request

BASE = "https://api.mercadolibre.com"


def chamar(url, dados=None, token=None):
    req = urllib.request.Request(url, data=dados, method="POST" if dados else "GET")
    req.add_header("Accept", "application/json")
    if dados:
        req.add_header("Content-Type", "application/x-www-form-urlencoded")
    if token:
        req.add_header("Authorization", f"Bearer {token}")
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return r.status, json.loads(r.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        corpo = e.read().decode("utf-8", "replace")[:500]
        try:
            return e.code, json.loads(corpo)
        except ValueError:
            return e.code, {"corpo": corpo}


def main():
    cid, secret = os.environ.get("ML_CLIENT_ID", ""), os.environ.get("ML_CLIENT_SECRET", "")
    faltando = [n for n, v in (("ML_CLIENT_ID", cid), ("ML_CLIENT_SECRET", secret)) if not v.strip()]
    if faltando:
        print("FALTANDO no GitHub Secrets:", ", ".join(faltando))
        sys.exit(1)
    print("Secrets encontrados: ML_CLIENT_ID, ML_CLIENT_SECRET")

    corpo = urllib.parse.urlencode({"grant_type": "client_credentials",
                                    "client_id": cid.strip(), "client_secret": secret.strip()}).encode()
    st, tok = chamar(f"{BASE}/oauth/token", corpo)
    print("1) pedir acesso (token): HTTP", st)
    if st != 200:
        print("   resposta:", {k: v for k, v in tok.items() if k != "access_token"})
        sys.exit(2)
    token = tok.get("access_token")
    print("   token recebido; expira em", tok.get("expires_in"), "s")

    q = urllib.parse.urlencode({"q": "panela antiaderente", "limit": 3})
    for rotulo, t in (("com token", token), ("sem token", None)):
        st, res = chamar(f"{BASE}/sites/MLB/search?{q}", token=t)
        print(f"2) busca de produtos {rotulo}: HTTP", st)
        if st == 200:
            for it in res.get("results", [])[:3]:
                print("   -", (it.get("title") or "")[:60], "| R$", it.get("price"), "|", it.get("permalink"))
        else:
            print("   resposta:", json.dumps(res, ensure_ascii=False)[:300])
    extras(token)
    detalhes(token)


def extras(token):
    """Outros enderecos, para descobrir se o bloqueio e so da busca ou do app todo."""
    testes = [
        ("site MLB", "/sites/MLB"),
        ("categorias", "/sites/MLB/categories"),
        ("catalogo: busca de produtos", "/products/search?status=active&site_id=MLB&q=panela"),
        ("mais vendidos (casa e jardim)", "/highlights/MLB/category/MLB1574"),
        ("busca por categoria", "/sites/MLB/search?category=MLB1574&limit=3"),
        ("meu usuario", "/users/me"),
    ]
    for rotulo, caminho in testes:
        st, res = chamar(BASE + caminho, token=token)
        resumo = json.dumps(res, ensure_ascii=False)[:160]
        print(f"3) {rotulo}: HTTP {st} | {resumo}")


def detalhes(token):
    st, it = chamar(BASE + "/items/MLB4067526325", token=token)
    print("5) item avulso (id qualquer): HTTP", st, json.dumps(it, ensure_ascii=False)[:160])
    """O catalogo traz preco, foto e link? Mostra so dados publicos de 3 produtos."""
    st, res = chamar(BASE + "/products/search?status=active&site_id=MLB&q=panela%20antiaderente&limit=3", token=token)
    ids = [r.get("id") for r in res.get("results", [])][:3] if st == 200 else []
    for pid in ids:
        st, prod = chamar(f"{BASE}/products/{pid}", token=token)
        print(f"4) produto {pid}: HTTP {st}")
        if st != 200:
            print("   resposta:", json.dumps(prod, ensure_ascii=False)[:200])
            continue
        bb = prod.get("buy_box_winner") or {}
        print("   chaves:", sorted(prod.keys())[:25])
        print("   nome:", (prod.get("name") or "")[:70], "| fotos:", len(prod.get("pictures") or []),
              "| link do catalogo:", prod.get("permalink"))
        print("   buy_box:", json.dumps({k: bb.get(k) for k in ("item_id", "price", "original_price", "currency_id",
              "seller_id", "condition", "shipping", "permalink", "sold_quantity", "available_quantity")},
              ensure_ascii=False)[:400])
        st3, of = chamar(f"{BASE}/products/{pid}/items?limit=2", token=token)
        print(f"   ofertas do produto: HTTP {st3} |", json.dumps(of, ensure_ascii=False)[:500])
        if bb.get("item_id"):
            st2, it = chamar(f"{BASE}/items/{bb['item_id']}", token=token)
            print(f"   item {bb['item_id']}: HTTP {st2}",
                  json.dumps({k: it.get(k) for k in ("title", "price", "original_price", "permalink", "sold_quantity",
                              "available_quantity", "status")}, ensure_ascii=False)[:400] if st2 == 200
                  else json.dumps(it, ensure_ascii=False)[:200])


if __name__ == "__main__":
    main()
