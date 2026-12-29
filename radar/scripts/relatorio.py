#!/usr/bin/env python3
"""Gera a página do radar. Uso: python3 relatorio.py radar/<data>/radar.json [--anterior radar/<data anterior>/radar.json]"""
import argparse, html, json, re, statistics as st, sys
from datetime import date
from pathlib import Path

E = lambda t: html.escape(str(t or ""), quote=True)
def link(u, t="ver"): return f'<a href="{E(u)}" target="_blank" rel="noopener">{E(t)}</a>' if re.match(r"https?://", u or "") else ""
def data(t):
    try: return date.fromisoformat(t).strftime("%d/%m/%Y")
    except (ValueError, TypeError): return str(t or "")
def milhar(n): return f"{n:,.0f}".replace(",", ".")

CSS = """:root{--cor:%s;--t:#14161c;--t2:#565c69;--f:#dfe2e8;--p:#fff;--p2:#f5f6f8}@media(prefers-color-scheme:dark){:root{--t:#eef0f4;--t2:#a7aebd;--f:#31353f;--p:#14161b;--p2:#1c1f26}}*{box-sizing:border-box}body{margin:0;background:var(--p);color:var(--t);font:17px/1.55 system-ui,-apple-system,"Segoe UI",Roboto,sans-serif}main{max-width:980px;margin:0 auto;padding:56px 22px 90px}h1{font-size:clamp(32px,5.6vw,58px);line-height:1.04;letter-spacing:-.035em;margin:10px 0 0;text-wrap:balance}h2{font-size:clamp(25px,3.4vw,36px);letter-spacing:-.03em;line-height:1.1;margin:72px 0 18px}h3{font-size:20px;letter-spacing:-.015em;margin:0;line-height:1.25}p{margin:8px 0 0}.q{color:var(--t2)}a{color:inherit;text-decoration-color:var(--cor);text-decoration-thickness:2px;text-underline-offset:3px}
.testes{list-style:none;counter-reset:n;margin:0;padding:0;border-top:2px solid var(--t)}.testes li{counter-increment:n;display:grid;grid-template-columns:64px 1fr;gap:4px 14px;padding:22px 0;border-bottom:1px solid var(--f)}.testes li::before{content:counter(n);font-size:46px;font-weight:750;letter-spacing:-.05em;line-height:.95;color:var(--cor);grid-row:1/9}.testes p{margin:4px 0 0}.testes b{font-weight:640}
.rola{overflow-x:auto}table{width:100%%;border-collapse:collapse;font-size:15.5px;line-height:1.42;min-width:640px}th{text-align:left;font-weight:620;padding:10px 12px 10px 0;border-bottom:2px solid var(--t);vertical-align:bottom}td{padding:13px 12px 13px 0;border-bottom:1px solid var(--f);vertical-align:top}td.n,th.n{text-align:right;font-variant-numeric:tabular-nums;white-space:nowrap}
.barra{display:grid;grid-template-columns:minmax(120px,240px) 1fr 40px;gap:14px;align-items:center;padding:7px 0}.barra i{display:block;height:22px;background:var(--cor);border-radius:0 4px 4px 0;min-width:3px}.barra span:last-child{font-variant-numeric:tabular-nums;font-weight:620}
.vazio{border-left:5px solid var(--cor);background:var(--p2);padding:18px 22px;margin-top:26px}.dois{display:grid;grid-template-columns:1fr 1fr;gap:8px 44px;margin-top:22px}@media(max-width:680px){.testes li{grid-template-columns:36px 1fr}.testes li::before{font-size:36px}.dois{grid-template-columns:1fr}.barra{grid-template-columns:1fr 34px}.barra span:first-child{grid-column:1/-1}}ul{padding-left:20px;margin:10px 0 0}li{margin:5px 0}.testes li{margin:0}
svg{display:block;width:100%%;height:auto;margin-top:14px}svg text{fill:var(--t2);font-size:12.5px}.leg{display:flex;flex-wrap:wrap;gap:6px 20px;margin-top:12px;font-size:15px}.leg i{display:inline-block;width:12px;height:12px;border-radius:3px;margin-right:7px}@media print{main{padding:0}h2{break-after:avoid}.testes li,tr{break-inside:avoid}}"""
TONS = ["var(--cor)", "#8a93a6", "#2f6f8f", "#b9a26a"]


def grafico(P, med):
    """Barras por post em escala de raiz, para o campeão não esmagar o resto. A linha é a mediana."""
    P = sorted([p for p in P if p.get("valor") is not None], key=lambda p: p["data"]); W, H, B = 960, 280, 34; mx = max(p["valor"] for p in P) or 1; y = lambda v: (v / mx) ** .5 * (H - 26); l = W / len(P)
    G = list(dict.fromkeys(p.get("grupo") or "" for p in P)); s = [f'<svg viewBox="0 0 {W} {H + B}" role="img" aria-label="Cada barra é um post, da esquerda para a direita no tempo">']
    for i, p in enumerate(P):
        h = max(2, y(p["valor"])); s.append(f'<a href="{E(p.get("link"))}" target="_blank" rel="noopener"><rect x="{i * l + l * .12:.1f}" y="{H - h:.1f}" width="{l * .76:.1f}" height="{h:.1f}" rx="2" fill="{TONS[G.index(p.get("grupo") or "") % 4]}"><title>{data(p["data"])}: {milhar(p["valor"])} · {E(p.get("tema"))}</title></rect></a>')
        if p["valor"] >= 2 * med and l > 17: s.append(f'<text x="{i * l + l / 2:.1f}" y="{H - h - 6:.1f}" text-anchor="middle">{milhar(p["valor"])}</text>')
    s.append(f'<line x1="0" x2="{W}" y1="{H - y(med):.1f}" y2="{H - y(med):.1f}" stroke="var(--t)" stroke-dasharray="5 5"/><text x="0" y="{H + 22}">{data(P[0]["data"])}</text><text x="{W / 2}" y="{H + 22}" text-anchor="middle" style="fill:var(--t);font-weight:600">linha tracejada: mediana de {milhar(med)}</text><text x="{W}" y="{H + 22}" text-anchor="end">{data(P[-1]["data"])}</text></svg>')
    if len(G) > 1: s.append('<div class="leg">' + "".join(f'<span><i style="background:{TONS[i % 4]}"></i>{E(g)}: mediana {milhar(st.median([p["valor"] for p in P if (p.get("grupo") or "") == g]))} em {sum((p.get("grupo") or "") == g for p in P)} posts</span>' for i, g in enumerate(G)) + "</div>")
    return "".join(s)


def confere(r):
    a = []; T = r.get("testes", [])
    if not r.get("manchete"): a.append("falta a manchete")
    if len(T) != 3: a.append(f"são {len(T)} testes; o combinado é três")
    for i, t in enumerate(T, 1):
        for k in ("fazer", "porque", "medir", "certeza"):
            if not t.get(k): a.append(f"teste {i}: falta '{k}'")
        if not t.get("links") and t.get("certeza") != "aposta": a.append(f"teste {i}: sem link de evidência (ou marque como aposta)")
    for d in r.get("anuncios", {}).get("destaques", []):
        if not re.search(r"ads/library/\?id=\d+", d.get("link", "")): a.append(f"anúncio de {d.get('quem')}: falta o link direto")
        if d.get("dias") is None: a.append(f"anúncio de {d.get('quem')}: faltam os dias no ar")
    for c in r.get("concorrentes", []):
        if not c.get("site") and c.get("grupo") != "o que usa hoje": a.append(f"{c.get('nome')}: falta o site")
    n = len([p for p in r.get("perfil", {}).get("posts", []) if p.get("valor") is not None])
    if r.get("perfil") and 0 < n < 12: a.append(f"só {n} posts com número: trate como pista, não como conclusão")
    if not r.get("nao_vi"): a.append("diga o que não deu para ver (nao_vi)")
    return a


def mudou(r, v):
    ids = lambda x: {re.search(r"id=(\d+)", d["link"]).group(1): d for d in x.get("anuncios", {}).get("destaques", []) if re.search(r"id=(\d+)", d.get("link", ""))}; a, b = ids(r), ids(v); nomes = lambda x: {c["nome"] for c in x.get("concorrentes", [])}
    L = [f"Entrou: {E(a[i]['quem'])}, {E(a[i].get('gancho'))} {link(a[i]['link'])}" for i in a if i not in b] + [f"Não apareceu mais: {E(b[i]['quem'])}, {E(b[i].get('gancho'))}" for i in b if i not in a] + [f"Concorrente novo: {E(n)}" for n in sorted(nomes(r) - nomes(v))]
    return f"<h2>O que mudou desde {data(v.get('data'))}</h2>" + ("<ul>" + "".join(f"<li>{x}</li>" for x in L) + "</ul>" if L else "<p>Nada mudou nos anúncios e concorrentes acompanhados.</p>")


def pagina(r, v=None):
    h = [f"<p class='q'>Radar de {E(r.get('marca'))}, {data(r.get('data'))}</p><h1>{E(r.get('manchete'))}</h1>"]
    h.append("<h2>O que testar primeiro</h2><ol class='testes'>" + "".join(f"<li><h3>{E(t.get('fazer'))}</h3><p>{E(t.get('porque'))} {' '.join(link(u, 'evidência') for u in t.get('links', []))}</p><p><b>Como medir:</b> {E(t.get('medir'))}</p><p class='q'>Certeza: {E(t.get('certeza'))}</p></li>" for t in r.get("testes", [])) + "</ol>")
    if v: h.append(mudou(r, v))
    P = r.get("perfil")
    if P:
        vis = [p["valor"] for p in P.get("posts", []) if p.get("valor") is not None]; h.append(f"<h2>O seu perfil</h2><p><b>{E(P.get('conta'))}</b> {E(P.get('resumo'))}</p>")
        if len(vis) > 2: h.append(f"<p class='q'>{E((P.get('medida') or 'número').capitalize())} por post. A altura das barras é comprimida para caber o campeão; passe o mouse para ver o número.</p>" + grafico(P["posts"], st.median(vis)))
        bl = lambda t, l: f"<div><h3>{t}</h3><ul>{''.join(f'<li>{E(x)}</li>' for x in l)}</ul></div>" if l else ""; h.append(f"<div class='dois'>{bl('Passa da mediana', P.get('funciona'))}{bl('Fica para trás', P.get('nao_funciona'))}{bl('Arrumar no perfil', P.get('arrumar'))}</div>")
    A = r.get("anuncios")
    if A:
        h.append(f"<h2>Quem está pagando para aparecer</h2><p class='q'>{E(A.get('lidos'))} anúncios ativos de {E(A.get('anunciantes'))} anunciantes, nas buscas: {E(', '.join(A.get('buscas', [])))}.</p>"); G = A.get("angulos", []); mx = max([g["anunciantes"] for g in G] or [1])
        h.append("<div style='margin-top:18px'>" + "".join(f"<div class='barra'><span>{E(g['nome'])}</span><i style='width:{g['anunciantes'] / mx * 100:.0f}%' title='{E(g.get('exemplo'))}'></i><span>{g['anunciantes']}</span></div>" for g in sorted(G, key=lambda g: -g["anunciantes"])) + "</div><p class='q'>Número de anunciantes que usam cada ângulo, entre os que foram lidos um a um.</p>" if G else "")
        if A.get("vazio"): h.append(f"<div class='vazio'><h3>O espaço vazio</h3><p>{E(A['vazio'])}</p></div>")
        h.append("<div class='rola' style='margin-top:30px'><table><thead><tr><th>Quem</th><th class='n'>Dias no ar</th><th>Gancho</th><th>Oferta</th><th>Por que importa</th><th></th></tr></thead><tbody>" + "".join(f"<tr><td><b>{E(d.get('quem'))}</b><br><span class='q'>{E(d.get('formato'))}</span></td><td class='n'>{E(d.get('dias'))}</td><td>{E(d.get('gancho'))}</td><td>{E(d.get('oferta'))}</td><td>{E(d.get('leitura'))}</td><td>{link(d.get('link'))}</td></tr>" for d in sorted(A.get("destaques", []), key=lambda d: -(d.get("dias") or 0))) + "</tbody></table></div>")
    if r.get("concorrentes"): h.append("<h2>Concorrentes</h2><div class='rola'><table><thead><tr><th>Nome</th><th>Promete</th><th>Preço público</th><th>Prova</th><th>O que ele tem e você não</th></tr></thead><tbody>" + "".join(f"<tr><td><b>{link(c.get('site'), c.get('nome')) or E(c.get('nome'))}</b><br><span class='q'>{E(c.get('grupo'))}</span></td><td>{E(c.get('promessa'))}</td><td>{E(c.get('preco'))}</td><td>{E(c.get('prova'))}</td><td>{E(c.get('falta'))}</td></tr>" for c in r["concorrentes"]) + "</tbody></table></div>")
    if r.get("nao_vi"): h.append("<h2>O que eu não consegui ver</h2><ul>" + "".join(f"<li>{E(x)}</li>" for x in r["nao_vi"]) + "</ul>")
    cor = r.get("cor") if re.fullmatch(r"#[0-9a-fA-F]{6}", r.get("cor") or "") else "#d9482b"
    return f"<!doctype html><html lang='pt-BR'><meta charset='utf-8'><meta name='viewport' content='width=device-width,initial-scale=1'><title>Radar: {E(r.get('marca'))}</title><style>{CSS % cor}</style><main>{''.join(h)}</main></html>"


if __name__ == "__main__":
    a = argparse.ArgumentParser(description=__doc__); a.add_argument("json"); a.add_argument("--anterior"); x = a.parse_args(); p = Path(x.json); r = json.loads(p.read_text(encoding="utf-8")); v = json.loads(Path(x.anterior).read_text(encoding="utf-8")) if x.anterior else None
    s = p.with_suffix(".html"); s.write_text(pagina(r, v), encoding="utf-8"); print("Relatório:", s)
    for t in confere(r): print("AVISO", t)
