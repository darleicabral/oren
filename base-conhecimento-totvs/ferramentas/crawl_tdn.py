#!/usr/bin/env python3
"""Baixa, com calma, a árvore de páginas do TDN (Confluence) a partir de páginas-raiz.

Uso: python3 -I crawl_tdn.py <pasta_saida> <spaceKey> "<Título raiz 1>" ["<Título raiz 2>" ...]

- Usa a API REST pública do Confluence (somente leitura, sem login).
- 1 requisição por vez, com pausa entre elas.
- Retoma de onde parou (pula páginas já salvas).
- Para na hora se o site responder 403/429 (não tenta contornar).
"""
import json, os, subprocess, sys, time, urllib.parse

BASE = "https://tdn.totvs.com"
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36"
DELAY = 1.0


def get(path):
    time.sleep(DELAY)
    r = subprocess.run(
        ["curl", "-sS", "--max-time", "60", "-A", UA, "-H", "Accept: application/json",
         "-H", "Accept-Language: pt-BR,pt;q=0.9", "-w", "\n%{http_code}", BASE + path],
        capture_output=True, text=True)
    body, _, code = r.stdout.rpartition("\n")
    if code != "200":
        print(f"PARADO: HTTP {code} em {path}", file=sys.stderr)
        if code in ("403", "429", "503"):
            sys.exit(2)
        return None
    return json.loads(body)


def main():
    out, space, titles = sys.argv[1], sys.argv[2], sys.argv[3:]
    pages_dir = os.path.join(out, "pages")
    os.makedirs(pages_dir, exist_ok=True)
    tree_path = os.path.join(out, "tree.json")
    tree = json.load(open(tree_path)) if os.path.exists(tree_path) else {}

    for title in titles:
        if title in tree:
            continue
        q = urllib.parse.urlencode({"spaceKey": space, "title": title})
        res = get(f"/rest/api/content?{q}")
        if not res or not res.get("results"):
            print(f"Raiz não encontrada: {title}", file=sys.stderr)
            continue
        root = res["results"][0]
        items = [{"id": root["id"], "title": root["title"], "ancestors": []}]
        start = 0
        while True:
            d = get(f"/rest/api/content/{root['id']}/descendant/page?limit=100&start={start}&expand=ancestors")
            if not d:
                break
            for p in d["results"]:
                items.append({"id": p["id"], "title": p["title"],
                              "ancestors": [{"id": a["id"], "title": a["title"]} for a in p.get("ancestors", [])]})
            print(f"[{title}] {len(items)} páginas listadas", flush=True)
            if d.get("size", 0) < d.get("limit", 100):
                break
            start += d["limit"]
        tree[title] = items
        json.dump(tree, open(tree_path, "w"), ensure_ascii=False, indent=1)

    ids = []
    for items in tree.values():
        for it in items:
            if it["id"] not in ids:
                ids.append(it["id"])
    print(f"Total de páginas únicas: {len(ids)}", flush=True)
    for n, pid in enumerate(ids, 1):
        f = os.path.join(pages_dir, f"{pid}.json")
        if os.path.exists(f):
            continue
        p = get(f"/rest/api/content/{pid}?expand=body.export_view,ancestors,version,metadata.labels")
        if p:
            json.dump(p, open(f, "w"), ensure_ascii=False)
        if n % 25 == 0:
            print(f"{n}/{len(ids)} baixadas", flush=True)
    print("FIM", flush=True)


if __name__ == "__main__":
    main()
