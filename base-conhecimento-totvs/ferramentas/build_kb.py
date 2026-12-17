#!/usr/bin/env python3
"""Monta a base de conhecimento em Markdown a partir do que o crawl_tdn.py salvou.

Uso: python3 -I build_kb.py <pasta_crawl> <pasta_destino>
"""
import json, os, re, sys, unicodedata
from bs4 import BeautifulSoup
from markdownify import markdownify as md

BASE = "https://tdn.totvs.com"


def slug(s, maxlen=80):
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode()
    s = re.sub(r"[^A-Za-z0-9]+", "-", s).strip("-").lower()
    return (s[:maxlen].rstrip("-")) or "pagina"


def clean_html(h):
    soup = BeautifulSoup(h or "", "html.parser")
    for t in soup(["script", "style", "noscript"]):
        t.decompose()
    # Remove macros de navegação/sumário que não agregam texto.
    for t in soup.select(".toc-macro, .plugin_pagetree, .confluence-information-macro-icon"):
        t.decompose()
    # Caixas de aviso do Confluence viram citações com título.
    for box in soup.select(".confluence-information-macro"):
        kind = "Nota"
        cls = " ".join(box.get("class", []))
        for k, v in (("warning", "Atenção"), ("note", "Importante"), ("tip", "Dica"), ("information", "Informação")):
            if f"macro-{k}" in cls:
                kind = v
                break
        box.name = "blockquote"
        box.insert(0, soup.new_tag("strong"))
        box.contents[0].string = f"{kind}: "
    for img in soup.select("img.emoticon"):
        img.decompose()
    for a in soup.find_all("a", href=True):
        if a["href"].startswith("/"):
            a["href"] = BASE + a["href"]
    for img in soup.find_all("img", src=True):
        if img["src"].startswith("/"):
            img["src"] = BASE + img["src"]
    return str(soup)


def to_md(h):
    text = md(clean_html(h), heading_style="ATX", bullets="-", strip=["span"])
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip() + "\n"


def main():
    src, dst = sys.argv[1], sys.argv[2]
    tree = json.load(open(os.path.join(src, "tree.json")))
    os.makedirs(dst, exist_ok=True)

    # Caminho de cada página: pasta da raiz + ancestrais abaixo da raiz.
    paths, titles, children = {}, {}, {}
    for root_title, items in tree.items():
        root_id = items[0]["id"]
        root_dir = slug(root_title)
        for it in items:
            if it["id"] in paths:
                continue
            anc = [a for a in it["ancestors"]]
            ids = [a["id"] for a in anc]
            below = anc[ids.index(root_id) + 1:] if root_id in ids else []
            parts = [root_dir] + [slug(a["title"]) for a in below]
            has_kids = any(it["id"] in [a["id"] for a in o["ancestors"]] for o in items)
            name = "README.md" if (has_kids or it["id"] == root_id) else slug(it["title"]) + ".md"
            if has_kids and it["id"] != root_id:
                parts.append(slug(it["title"]))
            paths[it["id"]] = os.path.join(*parts, name)
            titles[it["id"]] = it["title"]
            parent = below[-1]["id"] if below else (root_id if it["id"] != root_id else None)
            if parent:
                children.setdefault(parent, []).append(it["id"])

    missing = []
    for pid, rel in paths.items():
        f = os.path.join(src, "pages", f"{pid}.json")
        if not os.path.exists(f):
            missing.append(pid)
            continue
        p = json.load(open(f))
        url = f"{BASE}/pages/viewpage.action?pageId={pid}"
        labels = [l["name"] for l in p.get("metadata", {}).get("labels", {}).get("results", [])]
        updated = p.get("version", {}).get("when", "")[:10]
        body = to_md(p.get("body", {}).get("export_view", {}).get("value", ""))
        # Links para páginas que também estão na base viram links locais.
        def relink(m):
            target = m.group(2)
            mm = re.search(r"pageId=(\d+)", target)
            if mm and mm.group(1) in paths:
                return f"[{m.group(1)}]({os.path.relpath(paths[mm.group(1)], os.path.dirname(rel))})"
            return m.group(0)
        body = re.sub(r"\[([^\]]*)\]\((https://tdn\.totvs\.com/pages/viewpage\.action\?pageId=\d+)[^)]*\)", relink, body)
        kids = children.get(pid, [])
        kid_list = ""
        if kids:
            kid_list = "\n## Subpáginas\n\n" + "\n".join(
                f"- [{titles[k]}]({os.path.relpath(paths[k], os.path.dirname(rel))})"
                for k in sorted(kids, key=lambda k: titles[k].lower())) + "\n"
        crumbs = " › ".join(a["title"] for a in p.get("ancestors", []))
        head = (f"---\ntitulo: \"{p['title'].replace(chr(34), chr(39))}\"\nfonte: {url}\n"
                f"page_id: {pid}\natualizado_em: {updated}\nrotulos: [{', '.join(labels)}]\n---\n\n"
                f"# {p['title']}\n\n> Caminho no TDN: {crumbs}  \n> Fonte original: {url}\n\n")
        out = os.path.join(dst, rel)
        os.makedirs(os.path.dirname(out), exist_ok=True)
        open(out, "w", encoding="utf-8").write(head + body + kid_list)

    # Índice geral.
    lines = ["# Índice geral\n"]
    for root_title, items in tree.items():
        lines.append(f"\n## {root_title}\n")
        def walk(pid, depth):
            lines.append(f"{'  ' * depth}- [{titles[pid]}]({paths[pid]})")
            for k in sorted(children.get(pid, []), key=lambda k: titles[k].lower()):
                walk(k, depth + 1)
        walk(items[0]["id"], 0)
    open(os.path.join(dst, "INDICE.md"), "w", encoding="utf-8").write("\n".join(lines) + "\n")
    print(f"{len(paths) - len(missing)} páginas convertidas; {len(missing)} sem conteúdo baixado")


if __name__ == "__main__":
    main()
