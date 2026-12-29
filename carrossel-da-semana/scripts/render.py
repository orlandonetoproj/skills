#!/usr/bin/env python3
"""Monta o carrossel a partir do roteiro e confere cada slide.

Uso: python3 render.py <pasta-do-post>/roteiro.json [--marca caminho/marca.json] [--so 2,3] [--sem-vertical]

Sai na pasta do post:
  feed/01.jpg ...      4:5, 2160x2700 (Instagram, LinkedIn, X)
  vertical/01.jpg ...  9:16, 2160x3840 (TikTok, Stories), com o texto longe dos botões do aplicativo
  folha.jpg            todos os slides lado a lado, para aprovar de uma vez
Avisos começam com "AVISO". Corrija o roteiro e rode de novo até não sobrar nenhum."""
import argparse, json, re, subprocess, sys
from pathlib import Path

AQUI = Path(__file__).resolve().parent
MOLDE = AQUI.parent / "assets" / "molde.html"


def navegador(p):
    """Tenta o Chromium do Playwright; se não houver, usa o Chrome ou o Edge do computador."""
    erros = []
    for op in ({}, {"channel": "chrome"}, {"channel": "msedge"}, {"executable_path": "/usr/bin/google-chrome"}, {"executable_path": "/usr/bin/chromium"}):
        try: return p.chromium.launch(**op)
        except Exception as e: erros.append(str(e).splitlines()[0])
    sys.exit("Não achei navegador para montar os slides. Rode: python3 -m playwright install chromium\n" + erros[0])


def acha(base, nome):
    for d in (base, base / "fotos", base.parent, base.parent.parent):
        if (d / nome).is_file(): return (d / nome).resolve().as_uri()


def bordas(uri):
    """Cor da primeira e da última faixa da cena, para o fundo do slide continuar a imagem sem emenda. Recorte transparente não tem borda."""
    from urllib.parse import unquote, urlparse
    from PIL import Image
    im = Image.open(unquote(urlparse(uri).path))
    if im.mode == "RGBA" and im.getpixel((2, 2))[3] < 250: return {}
    im = im.convert("RGB"); w, h = im.size
    def cor(y0, y1):  # só os cantos: no meio costuma ter personagem
        a, b = (im.crop((x, y0, x + w // 25, y1)).resize((1, 1), Image.BOX).getpixel((0, 0)) for x in (0, w - w // 25))
        return "#%02x%02x%02x" % tuple((p + q) // 2 for p, q in zip(a, b))
    base, meio = cor(h - h // 40, h), im.crop((w * 3 // 10, h - h // 60, w * 7 // 10, h)).resize((1, 1), Image.BOX).getpixel((0, 0))
    solta = all(abs(int(base[i * 2 + 1:i * 2 + 3], 16) - meio[i]) < 14 for i in range(3))  # nada encosta na borda de baixo: não precisa esfumar
    return {"topo": cor(0, h // 40), "base": base, "fim": "99%" if solta else "90%"}


def confere_texto(r):
    """Regras de texto que dá para medir. O resto é olho."""
    a, S = [], r["slides"]; pal = lambda t: len(re.findall(r"[\wÀ-ÿ$%]+", t or ""))
    if not 3 <= len(S) <= 12: a.append(f"carrossel com {len(S)} slides (o comum é 5 a 8)")
    if S[-1].get("tipo") != "fecho" and not S[-1].get("botao"): a.append("o último slide não é um fecho com chamada para ação")
    if S[0].get("tipo") not in ("capa", "cena"): a.append("o primeiro slide não é capa")
    for i, s in enumerate(S, 1):
        t, ap = s.get("titulo", ""), s.get("apoio", "")
        if (s.get("tipo") == "capa" or i == 1) and pal(t) > 7: a.append(f"slide {i}: gancho com {pal(t)} palavras (até 7)")
        elif pal(t) > 12: a.append(f"slide {i}: título com {pal(t)} palavras (até 12)")
        if len(ap) > 140: a.append(f"slide {i}: apoio com {len(ap)} letras (até 140)")
        if t.count("*") % 2: a.append(f"slide {i}: destaque sem fechar (falta um *)")
        if len(re.findall(r"\*.+?\*", t)) > 1: a.append(f"slide {i}: mais de um destaque no título")
        if any(pal(d) > 3 for d in re.findall(r"\*(.+?)\*", t)): a.append(f"slide {i}: destaque com mais de 3 palavras (destacar tudo é não destacar nada)")
        if i > 2 and s.get("tipo") != "cena" and s.get("tipo") == S[i - 2].get("tipo") == S[i - 3].get("tipo"): a.append(f"slide {i}: três slides seguidos do mesmo tipo ({s.get('tipo')})")
    return a


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("roteiro"); ap.add_argument("--marca"); ap.add_argument("--so", default=""); ap.add_argument("--sem-vertical", action="store_true"); x = ap.parse_args()
    arq = Path(x.roteiro).resolve(); base = arq.parent; r = json.loads(arq.read_text(encoding="utf-8")); r.setdefault("post", base.name)
    mp = Path(x.marca).resolve() if x.marca else next((d / "marca.json" for d in (base, *base.parents) if (d / "marca.json").is_file()), None)
    if not mp or not mp.is_file(): sys.exit("Falta a marca.json. Faça a entrevista de configuração primeiro.")
    m = json.loads(mp.read_text(encoding="utf-8"))
    for k in ("claro", "escuro", "destaque"):
        if not re.fullmatch(r"#[0-9a-fA-F]{6}", m.get("cores", {}).get(k, "")): sys.exit(f"marca.json: cores.{k} tem que ser no formato #RRGGBB")
    if m.get("logo"):
        m["logoSrc"] = acha(mp.parent, m["logo"])
        if not m["logoSrc"]: print(f"AVISO logo não encontrado: {m['logo']}")
    avisos = confere_texto(r)
    for i, s in enumerate(r["slides"], 1):
        if s.get("foto"):
            s["src"] = acha(base, s["foto"])
            if not s["src"]: avisos.append(f"slide {i}: não achei a foto {s['foto']}")
            elif s.get("tipo") == "cena": s.update(bordas(s["src"]))
    try: from playwright.sync_api import sync_playwright
    except ImportError:
        subprocess.run([sys.executable, "-m", "pip", "install", "-q", "playwright", "pillow", *(["--break-system-packages"] if sys.platform == "linux" else [])], check=True); from playwright.sync_api import sync_playwright
    from PIL import Image
    quais = [int(n) - 1 for n in x.so.split(",") if n] or range(len(r["slides"]))
    with sync_playwright() as p:
        b = navegador(p)
        for nome, alt, vert in (("feed", 1350, False), ("vertical", 1920, True)):
            if vert and x.sem_vertical: continue
            d = base / nome; d.mkdir(exist_ok=True); g = b.new_page(viewport={"width": 1080, "height": alt}, device_scale_factor=2); g.goto(MOLDE.as_uri())
            if not x.so:
                for v in d.glob("*.jpg"): v.unlink()
            for i in quais:
                av = g.evaluate("([d, m, i, v]) => monta(d, m, i, v)", [r, m, i, vert]); g.screenshot(path=str(d / f"{i + 1:02d}.jpg"), type="jpeg", quality=94)
                avisos += [f"slide {i + 1}{' (vertical)' if vert else ''}: {t}" for t in av]
        b.close()
    im = [Image.open(f).convert("RGB").resize((540, 675), Image.LANCZOS) for f in sorted((base / "feed").glob("*.jpg"))]; c = min(4, len(im)); W = Image.new("RGB", (c * 556 + 16, -(-len(im) // c) * 691 + 16), "#d9dbe0")
    for i, z in enumerate(im): W.paste(z, (16 + i % c * 556, 16 + i // c * 691))
    W.save(base / "folha.jpg", quality=90)
    print(f"{len(im)} slides em {base}"); [print("AVISO", a) for a in dict.fromkeys(avisos)]
    if not avisos: print("Nenhum aviso. Agora olhe a folha.jpg antes de mostrar.")


if __name__ == "__main__": main()
