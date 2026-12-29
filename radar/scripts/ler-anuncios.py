#!/usr/bin/env python3
"""Lê o texto que a pessoa copiou da Biblioteca de Anúncios (selecionar tudo, copiar, colar num .txt) e devolve a tabela por anunciante e os anúncios há mais tempo no ar, com link.
Uso: python3 ler-anuncios.py radar/<data>/copiado-*.txt [--json saida.json] [--hoje 2027-01-05]
Não abre site nenhum: só lê o arquivo."""
import argparse, json, re, sys
from datetime import date
from pathlib import Path

MES = {"jan": 1, "ene": 1, "fev": 2, "feb": 2, "mar": 3, "abr": 4, "apr": 4, "mai": 5, "may": 5, "jun": 6, "jul": 7, "ago": 8, "aug": 8, "set": 9, "sep": 9, "out": 10, "oct": 10, "nov": 11, "dez": 12, "dec": 12, "dic": 12}
ID = re.compile(r"(?:Identificação da biblioteca|Library ID|Identificador de la biblioteca): ?(?=\d)")
INI = re.compile(r"Veiculação iniciada|Started running|En circulación", re.I)
PAT = re.compile(r"^(Patrocinado|Sponsored|Publicidad)$", re.I)
LIXO = re.compile(r"^(Plataformas|Platforms|Transparência por localização|EU transparency|Abrir menu suspenso|Open Drop-down|Ver detalhes do anúncio|Ver resumo|See ad details|See summary details|Patrocinado|Sponsored|Ativo|Active|Inativo|Inactive|\d+:\d+ ?/ ?\d+:\d+|.{0,2})$", re.I)
SITE = re.compile(r"^(?=.*[A-Z])[A-Z0-9.\-]+\.[A-Z]{2,}(\.[A-Z]{2})?$")


def quando(t):
    ano, mes = re.search(r"\d{4}", t), next((x for x in re.findall(r"[a-zç]{3,}", t.lower().split("em ")[-1]) if x[:3] in MES), None)
    if not (ano and mes): return None
    dia = re.search(r"\d{1,2}", t.replace(ano[0], ""))
    try: return date(int(ano[0]), MES[mes[:3]], int(dia[0]) if dia else 1)
    except ValueError: return None


def le(texto, hoje):
    A = []
    for p in ID.split(texto.replace("\u200b", ""))[1:]:
        L = [x.strip() for x in p.split("\n") if x.strip()]
        n = re.match(r"\d+", L[0]) if L else None
        if not n: continue
        d = quando(next((x for x in L if INI.search(x)), "")); k = next((i for i, x in enumerate(L) if PAT.match(x)), None)
        corpo = [x for x in L[(k + 1 if k is not None else 1):] if not LIXO.match(x)]; vezes = re.search(r"(\d+) (?:anúncios usam|ads use)", p)
        A.append({"id": n[0], "quem": L[k - 1] if k else "?", "dias": (hoje - d).days if d else None, "vezes": int(vezes[1]) if vezes else 1, "fraco": bool(re.search(r"impressões baixa|low impression", p, re.I)),
                  "formato": "vídeo" if re.search(r"\d+:\d+ ?/ ?\d+:\d+", p) else "imagem", "site": next((x.lower() for x in corpo if SITE.match(x)), ""), "texto": " ".join(corpo)[:220], "link": f"https://www.facebook.com/ads/library/?id={n[0]}"})
    return A


def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); a.add_argument("arquivos", nargs="+", type=Path); a.add_argument("--json", type=Path); a.add_argument("--hoje", type=date.fromisoformat, default=date.today()); o = a.parse_args()
    A = list({x["id"]: x for f in o.arquivos for x in le(f.read_text(encoding="utf-8", errors="ignore"), o.hoje)}.values())
    if not A: sys.exit("Não achei nenhum anúncio neste texto. Confira se a pessoa copiou a página inteira (selecionar tudo) com os anúncios já carregados, e não só o endereço. Se copiou, a página mudou: leia o texto você mesmo.")
    G = {}
    for x in A: G.setdefault(x["quem"], []).append(x)
    dias = lambda x: x["dias"] if x["dias"] is not None else -1
    T = sorted(({"quem": q, "lidos": len(l), "mais_velho": max(map(dias, l)), "acima_30": sum(dias(x) > 30 for x in l), "novos_14": sum(0 <= dias(x) <= 14 for x in l), "poucas_impressoes": sum(x["fraco"] for x in l), "sites": sorted({x["site"] for x in l if x["site"]})[:2]} for q, l in G.items()), key=lambda t: (-t["acima_30"], -t["lidos"]))
    print(f"lidos: {len(A)} | anunciantes: {len(T)}\n\nANUNCIANTES (lidos | mais velho | +30 dias | novos em 14 dias | poucas impressões | site)")
    for t in T[:25]: print(f"{t['quem']} | {t['lidos']} | {t['mais_velho'] if t['mais_velho'] >= 0 else '?'}d | {t['acima_30']} | {t['novos_14']} | {t['poucas_impressoes']} | {', '.join(t['sites'])}")
    print("\nHÁ MAIS TEMPO NO AR"); visto = set()
    for x in sorted(A, key=dias, reverse=True):
        c = (x["quem"], x["texto"][:60])
        if c in visto: continue
        visto.add(c); print(f"{x['quem']} | {x['dias'] if x['dias'] is not None else '?'}d | x{x['vezes']} | {x['formato']}{' | poucas impressões' if x['fraco'] else ''} | {x['link']} | {x['texto']}")
        if len(visto) == 18: break
    sem = sum(x["dias"] is None for x in A)
    if sem: print(f"\naviso: {sem} sem data legível. Confira na tela antes de usar.")
    if o.json: o.json.write_text(json.dumps({"anuncios": A, "anunciantes": T}, ensure_ascii=False, indent=1), encoding="utf-8")


if __name__ == "__main__": main()
