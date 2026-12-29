#!/usr/bin/env python3
"""Desenha cenas de papel recortado, para usar em slides do tipo "cena".

Uso: python3 papel.py <pasta-do-post>/papel.js [--so s1,s3]

O papel.js diz as cenas, com os ajudantes de assets/papel.html (folha, vaso, gota, onda, papel, peca, tom):
  cenas = { s1: { fundo: '#f6c9c4', desenho: () => vaso(540, 1000, 420, 330, '#d9573f') + folha(540, 980, 420, 170, -14, '#2f7d57') } }
Quadro de 1080 x 1440. Deixe o terço de cima (0 a 480) livre: é o lugar do título. Sai em fotos/s1.png."""
import argparse, sys
from pathlib import Path
from playwright.sync_api import sync_playwright
from render import AQUI, navegador

ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); ap.add_argument("arquivo"); ap.add_argument("--so", default=""); x = ap.parse_args()
arq = Path(x.arquivo).resolve(); sai = arq.parent / "fotos"; sai.mkdir(exist_ok=True)
with sync_playwright() as p:
    b = navegador(p); g = b.new_page(viewport={"width": 1080, "height": 1440}, device_scale_factor=1.5); erros = []; g.on("pageerror", lambda e: erros.append(str(e)))
    g.goto((AQUI.parent / "assets" / "papel.html").as_uri()); g.add_script_tag(content="var cenas;\n" + arq.read_text(encoding="utf-8"))
    if erros: sys.exit("O papel.js tem erro: " + erros[0])
    for n in x.so.split(",") if x.so else g.evaluate("Object.keys(cenas)"):
        g.evaluate("n => desenha(cenas[n])", n); g.screenshot(path=str(sai / f"{n}.png")); print(f"fotos/{n}.png")
    b.close()
