"""Todos os modelos de imagem. Cada modelo ajusta o tamanho da letra sozinho e nunca deixa texto sair da margem."""
import re
from functools import lru_cache
from pathlib import Path
from PIL import Image, ImageDraw, ImageFilter, ImageFont
from .util import PARA_FOTO, RAIZ_MOTOR, cor_certa, ler_json, rodar_ffmpeg, salvar_json

W, H, M = 1080, 1350, 96
PRETO, BRANCO = (17, 17, 17), (255, 255, 255)

class NaoCabe(Exception):
    pass

# a letra dos títulos é a da marca; "alta" diz se o título sai todo em maiúsculas; "contorno" só combina com a letra de impacto
LETRAS = {"impacto": ("Anton", True, True), "moderna": ("Archivo-Black", True, False), "limpa": ("Inter-Black", False, False), "amiga": ("Nunito-Black", False, False), "marcante": ("Bricolage-Bold", False, False), "elegante": ("Fraunces-Bold", False, False)}
_letra = LETRAS["impacto"]; _idioma = "pt"

def usar_letra(nome, idioma="pt"):
    global _letra, _idioma
    _idioma = idioma; _letra = LETRAS.get(nome or "impacto", LETRAS["impacto"]); F.cache_clear()

def alta(t): return t.upper() if _letra[1] else t

@lru_cache(maxsize=None)
def F(nome, tam):
    if nome == "Titulo": nome = _letra[0]
    return ImageFont.truetype(str(RAIZ_MOTOR / "fontes" / f"{nome}.ttf"), tam)

def cor(h):
    h = h.lstrip("#"); h = "".join(c * 2 for c in h) if len(h) == 3 else h; return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))

def _luz(c): r = [(v / 255 / 12.92) if v / 255 <= .03928 else ((v / 255 + .055) / 1.055) ** 2.4 for v in c]; return .2126 * r[0] + .7152 * r[1] + .0722 * r[2]
def contraste(a, b): x, y = sorted((_luz(a), _luz(b)), reverse=True); return (x + .05) / (y + .05)
def legivel(c, fundo, minimo=3.2):
    """Escurece (ou clareia) a cor da marca só até dar para ler em cima do fundo."""
    alvo = 0 if _luz(fundo) > .4 else 255
    for k in range(21):
        t = tuple(int(v + (alvo - v) * k / 20) for v in c)
        if contraste(t, fundo) >= minimo: return t
    return (alvo,) * 3

def _d(): return ImageDraw.Draw(Image.new("RGB", (8, 8)))

# ---------- texto ----------
def palavras(t):
    """Separa em palavras, sem deixar “R$” longe do valor."""
    return [w for w in re.split(r"(?<!R\$)\s+", t.strip()) if w]

def _quebra(texto, fonte, larg):
    d = _d(); ls = [""]
    for w in palavras(texto):
        t = (ls[-1] + " " + w).strip()
        if d.textlength(t, font=fonte) > larg and ls[-1]: ls.append(w)
        else: ls[-1] = t
    return ls

def linhas(texto, fonte, larg):
    """Quebra em linhas equilibradas: mesma quantidade de linhas, na menor largura possível."""
    ls = _quebra(texto, fonte, larg)
    if len(ls) < 2: return ls
    a, b = larg * .4, larg
    for _ in range(9):
        m = (a + b) / 2; t = _quebra(texto, fonte, m)
        if len(t) <= len(ls) and all(_d().textlength(l, font=fonte) <= m for l in t): b = m
        else: a = m
    ls = _quebra(texto, fonte, b)
    if " " not in ls[-1] and ls[-2].count(" ") >= 2:  # nada de palavra sozinha na última linha
        k = 2 if len(ls[-2].split()[-1]) <= 3 and ls[-2].count(" ") >= 3 else 1; ps = ls[-2].split()
        novo = " ".join(ps[-k:] + [ls[-1]])
        if _d().textlength(novo, font=fonte) <= larg: ls[-2:] = [" ".join(ps[:-k]), novo]
    return ls

def caber(texto, nome, larg, alt, maior, menor, entre=1.22, max_linhas=99):
    d = _d()
    for t in range(maior, menor - 1, -2):
        f = F(nome, t); ls = linhas(texto, f, larg)
        if len(ls) <= max_linhas and len(ls) * t * entre <= alt and all(d.textlength(l, font=f) <= larg for l in ls):
            return f, ls, int(t * entre)
    raise NaoCabe(f"texto longo demais: “{texto[:60]}…”")

def rico(texto, tam, larg):
    """Texto com **negrito** e parágrafos. Devolve linhas de [(palavra, fonte, x)]."""
    d = _d(); fr, fb = F("Inter-Regular", tam), F("Inter-Bold", tam); sp = d.textlength(" ", font=fr); saida = []
    for par in texto.split("\n"):
        if not par.strip(): saida.append(None); continue
        linha, x = [], 0
        for i, parte in enumerate(par.split("**")):
            cola = bool(parte) and not parte[0].isspace() and i > 0 and bool(linha)
            for k, w in enumerate(palavras(parte)):
                f = fb if i % 2 else fr; l = d.textlength(w, font=f)
                gruda = k == 0 and cola and not par.split("**")[i - 1][-1:].isspace()
                if gruda: x -= sp
                if x and x + l > larg and not gruda: saida.append(linha); linha, x = [], 0
                linha.append((w, f, x)); x += l + sp
        saida.append(linha)
    return saida

def caber_rico(texto, larg, alt, maior, menor):
    for t in range(maior, menor - 1, -2):
        ls = rico(texto, t, larg); lh = int(t * 1.32); h = sum(lh if l else int(lh * .55) for l in ls)
        if h <= alt and all(not l or l[-1][2] + _d().textlength(l[-1][0], font=l[-1][1]) <= larg + 1 for l in ls): return ls, lh, h
    raise NaoCabe(f"texto longo demais: “{texto[:60]}…”")

def pintar_rico(d, ls, lh, x0, y, fg):
    for l in ls:
        if not l: y += int(lh * .55); continue
        for w, f, x in l: d.text((x0 + x, y), w, font=f, fill=fg)
        y += lh
    return y

# ---------- foto ----------
def quadro(proj, video, t, marca=None):
    if isinstance(t, str): return Image.open(marca.pasta / "fotos" / t).convert("RGB")  # foto do banco da marca
    p = proj / "trabalho" / "quadros" / f"{t:.3f}.png"
    if not p.exists():
        p.parent.mkdir(parents=True, exist_ok=True); rodar_ffmpeg(["-ss", t, "-i", video, "-frames:v", 1, "-vf", cor_certa(video) + PARA_FOTO, p])
    return Image.open(p).convert("RGB")

def enquadrar(img, rosto, lw, lh, alt_rosto=.24, cx=.5, cy=.4, esconde=None):
    """Recorta em volta do rosto. alt_rosto = altura do rosto em relação à arte.
    Foto com "legenda" (faixa onde havia texto gravado no vídeo): o recorte joga essa faixa para fora da arte
    ou para dentro de esconde=(y0, y1), o lugar da arte que o título cobre."""
    IW, IH = img.size; prop = lw / lh; maxh = min(IH, IW / prop); fh, meio = rosto["h"], rosto["y"] + rosto["h"] / 2
    ch = min(maxh, max(fh / alt_rosto, maxh * .42)); y = min(max(0, meio - ch * cy), IH - ch); leg = rosto.get("legenda")
    if leg:
        def custo(c, v):
            q = lh / c; a, b, queixo = (leg[0] - v) * q, (leg[1] - v) * q, (rosto["y"] + fh - v) * q
            fora = a >= lh; atras = bool(esconde) and a >= esconde[0] and b <= esconde[1] and queixo < esconde[0]
            return (0 if fora or atras else 100) + abs(fh / c / alt_rosto - 1) + 2.5 * abs((meio - v) / c - cy) + (5 if v > rosto["y"] - fh * .42 else 0)
        base = max(fh / .62, maxh * .34); ops = []
        for n in range(41):
            c = base + (maxh - base) * n / 40; a, b = max(0, meio - c * .75), min(IH - c, meio - c * .2)
            ops += [(c, a + (b - a) * j / 40) for j in range(41)] if b >= a else [(c, max(0, min(IH - c, meio - c * cy)))]
        ch, y = min(ops, key=lambda o: custo(*o))
    cw = min(ch * prop, IW); x = max(0, min(rosto["x"] + rosto["w"] / 2 - cw * cx, IW - cw)); y = max(0, min(y, IH - ch)); k = lh / ch  # rosto que enche a tela não pode empurrar o recorte para fora da foto
    out = img.resize((lw, lh), Image.LANCZOS, box=(x, y, x + cw, y + ch))
    if k > 1.2: out = out.filter(ImageFilter.UnsharpMask(2.2, 70, 2))
    r = {"x": (rosto["x"] - x) * k, "y": (rosto["y"] - y) * k, "w": rosto["w"] * k, "h": rosto["h"] * k}
    if leg: r["legenda"] = [(leg[0] - y) * k, (leg[1] - y) * k]
    return out, r

def _suave(v): v = min(1, max(0, v)); return v * v * (3 - 2 * v)

def sombra(im, textos, forca=.6):
    """Sombra macia só atrás das letras: garante a leitura sem escurecer a foto toda."""
    m = Image.new("L", im.size, 0); d = ImageDraw.Draw(m)
    for x, y, t, f in textos: d.text((x, y + 4), t, font=f, fill=255, stroke_width=10, stroke_fill=255)
    m = m.filter(ImageFilter.GaussianBlur(16)).point(lambda v: int(v * forca)); return Image.composite(Image.new("RGB", im.size, (0, 0, 0)), im, m)

def escurecer(im, y0, forca=.92):
    w, h = im.size; g = Image.new("L", (1, h), 0)
    for y in range(h): g.putpixel((0, y), int(255 * forca * _suave((y - y0) / max(1, h - y0) * 1.5)))
    return Image.composite(Image.new("RGB", im.size, (0, 0, 0)), im, g.resize((w, h)))

# ---------- marca ----------
class Marca:
    def __init__(self, dados, pasta):
        self.d = dados; self.pasta = Path(pasta); self.destaque = cor(dados["cores"]["destaque"])
        self.creme = cor(dados["cores"]["fundo_editorial"]); self._av = {}; usar_letra(dados.get("letra"), dados.get("idioma", "pt"))
        self.sobre = BRANCO if contraste(BRANCO, self.destaque) >= 2.9 else PRETO  # letra em cima da cor da marca
        self.chave = legivel(cor(dados["cores"].get("legenda_chave") or dados["cores"]["destaque"]), (20, 20, 20), 5)
        self.no_creme, self.no_branco = legivel(self.destaque, self.creme), legivel(self.destaque, BRANCO)
    def fotos(self):
        """Banco de fotos em alta da marca (pasta fotos/). O nome até o hífen é a roupa: azul-01.jpg, azul-02.jpg."""
        import cv2
        from .rosto import medir
        pasta = self.pasta / "fotos"; arq = pasta / "rostos.json"; guard = ler_json(arq) if arq.exists() else {}; r = {}
        for f in sorted(p for p in pasta.glob("*") if p.suffix.lower() in (".jpg", ".jpeg", ".png")):
            if f.name not in guard: guard[f.name] = medir(cv2.imread(str(f)))
            if guard[f.name]: r[f.name] = guard[f.name]
        if pasta.exists(): salvar_json(arq, guard)
        return r
    def avatar(self, t):
        if t not in self._av:
            im = Image.open(self.pasta / self.d["foto_perfil"]).convert("RGB"); s = min(im.size)
            im = im.crop(((im.width - s) // 2, (im.height - s) // 2, (im.width + s) // 2, (im.height + s) // 2)).resize((t, t), Image.LANCZOS)
            m = Image.new("L", (t * 4, t * 4), 0); ImageDraw.Draw(m).ellipse((0, 0, t * 4 - 1, t * 4 - 1), fill=255)
            self._av[t] = (im, m.resize((t, t), Image.LANCZOS))
        return self._av[t]

def cabecalho(im, marca, x, y, escuro, t=150):
    d = ImageDraw.Draw(im); a, m = marca.avatar(t); im.paste(a, (x, y), m)
    fn, fa = F("Inter-Bold", int(t * .31)), F("Inter-Regular", int(t * .255)); tx = x + t + int(t * .19)
    d.text((tx, y + t * .14), marca.d["nome"], font=fn, fill=BRANCO if escuro else (15, 20, 25))
    if marca.d.get("verificado"):
        r = t * .15; s = Image.new("RGBA", (int(r * 8), int(r * 8)), (0, 0, 0, 0)); ds = ImageDraw.Draw(s); R = r * 4
        ds.ellipse((0, 0, 2 * R - 1, 2 * R - 1), fill=(29, 155, 240)); ds.line([(R * .56, R * 1.04), (R * .88, R * 1.36), (R * 1.46, R * .68)], fill="white", width=int(R * .24), joint="curve")
        s = s.resize((int(2 * r), int(2 * r)), Image.LANCZOS); im.paste(s, (int(tx + d.textlength(marca.d["nome"], font=fn) + r * .6), int(y + t * .165)), s)
    d.text((tx, y + t * .56), marca.d["arroba"], font=fa, fill=(113, 118, 123) if escuro else (83, 100, 113))

def rodape(im, i, n, cinza):
    d = ImageDraw.Draw(im); f = F("Inter-Regular", 34)
    if i < n: d.text((M, H - 112), {"en": "swipe →", "es": "desliza →"}.get(_idioma, "arraste para o lado →"), font=f, fill=cinza)
    s = f"{i}/{n}"; d.text((W - M - d.textlength(s, font=f), H - 112), s, font=f, fill=cinza)

# ---------- modelos ----------
def pagina_tweet(marca, texto, i, n, escuro, foto=None):
    im = Image.new("RGB", (W, H), (0, 0, 0) if escuro else BRANCO); fg = BRANCO if escuro else (15, 20, 25)
    cz = (125, 130, 136) if escuro else (83, 100, 113); d = ImageDraw.Draw(im)
    if i == 1 and "**" not in texto: texto = "\n".join(f"**{l}**" if l.strip() else l for l in texto.split("\n"))  # o gancho é sempre forte
    if foto:  # texto em cima, foto embaixo
        ls, lh, h = caber_rico(texto, W - 2 * M, 330, 64, 42); cabecalho(im, marca, M, 90, escuro, 130)
        y = pintar_rico(d, ls, lh, M, 268, fg) + 34; alt = H - 160 - y
        f, _ = enquadrar(foto[0], foto[1], W - 2 * M, alt, .36, .5, .44); m = Image.new("L", f.size, 0)
        ImageDraw.Draw(m).rounded_rectangle((0, 0, f.width - 1, f.height - 1), 30, fill=255); im.paste(f, (M, y), m)
    else:
        ls, lh, h = caber_rico(texto, W - 2 * M, 800, 86 if i == 1 else 70, 42)
        y = max(110, (H - (214 + h)) // 2 - 40); cabecalho(im, marca, M, y, escuro); pintar_rico(d, ls, lh, M, y + 214, fg)
    rodape(im, i, n, cz); return im

def _assina(im, marca, fg=PRETO, cz=(110, 110, 110)):
    d = ImageDraw.Draw(im); d.text((M, 1192), alta(marca.d["nome"]), font=F("Inter-Bold", 34), fill=fg)
    d.text((M, 1238), marca.d.get("assinatura") or marca.d["arroba"], font=F("Inter-Regular", 25), fill=cz)

def capa_editorial(marca, linha, palavra, i, n):
    im = Image.new("RGB", (W, H), marca.creme); d = ImageDraw.Draw(im); L = W - 2 * M
    f1, l1, h1 = caber(alta(linha), "Titulo", L, 460, 96, 58, 1.24, 4); f2, l2, h2 = caber(alta(palavra), "Titulo", L, 480, 250, 84, 1.16, 2)
    tot = 50 + len(l1) * h1 + 18 + len(l2) * h2 + 80; y = max(110, (1150 - tot) // 2 + 20)
    d.rectangle((M, y, M + 100, y + 9), fill=marca.no_creme); y += 44
    for l in l1: d.text((M, y), l, font=f1, fill=PRETO); y += h1
    y += 18
    for l in l2: d.text((M - 3, y), l, font=f2, fill=marca.no_creme); y += h2
    if n > 1: y += 74; d.line([(M, y), (M + 104, y)], fill=marca.no_creme, width=8); d.polygon([(M + 100, y - 20), (M + 138, y), (M + 100, y + 20)], fill=marca.no_creme)
    _assina(im, marca); return im

def pagina_editorial(marca, titulo, texto, i, n, numero=None):
    im = Image.new("RGB", (W, H), marca.creme); d = ImageDraw.Draw(im); L = W - 2 * M
    f1, l1, h1 = caber(alta(titulo), "Titulo", L, 420, 108, 60, 1.24, 4); ls, lh, h = caber_rico(texto, L, 430, 54, 38) if texto else ([], 0, 0)
    tn = 230 if numero else 60; tot = tn + len(l1) * h1 + (44 + h if texto else 0); y = max(90, (1150 - tot) // 2)
    if numero: d.text((M - 4, y - 40), str(numero), font=F("Titulo", 190), fill=marca.no_creme); y += tn
    else: d.rectangle((M, y, M + 100, y + 9), fill=marca.no_creme); y += tn
    for l in l1: d.text((M, y), l, font=f1, fill=PRETO); y += h1
    if texto: pintar_rico(d, ls, lh, M, y + 40, (45, 45, 45))
    _assina(im, marca); s = f"{i}/{n}"; f = F("Inter-Regular", 32); d.text((W - M - d.textlength(s, font=f), 1236), s, font=f, fill=(110, 110, 110)); return im

def frase_duas_cores(marca, preto, destaque):
    im = Image.new("RGB", (W, H), BRANCO); d = ImageDraw.Draw(im); L = W - 2 * M
    for t in range(92, 51, -2):
        f = F("Inter-Bold", t); sp = d.textlength(" ", font=f); lh = int(t * 1.24); pos, x, y = [], 0, 0
        for txt, c in ((preto, PRETO), (destaque, marca.no_branco)):
            for w in txt.split():
                l = d.textlength(w, font=f)
                if x and x + l > L: x = 0; y += lh
                pos.append((x, y, w, c)); x += l + sp
        if y + lh <= 760: break
    else: raise NaoCabe("frase longa demais")
    y0 = (H - (y + lh + 80)) // 2 - 10
    for x, yy, w, c in pos: d.text((M + x, y0 + yy), w, font=f, fill=c)
    d.text((M, y0 + y + lh + 34), marca.d["arroba"], font=F("Inter-Regular", 36), fill=(110, 110, 110)); return im

def foto_titulo(marca, titulo, foto):
    f, ls, lh = caber(alta(titulo), "Titulo", W - 2 * 70, 440, 118, 70, 1.2, 4); y = 1236 - len(ls) * lh
    im, r = enquadrar(foto[0], foto[1], W, H, .2, .5, .34, (y + 10, 1236)); im = escurecer(im, max(r["y"] + r["h"], y - 260), .55); im = sombra(im, [((W - _d().textlength(l, font=f)) / 2, y + k * lh, l, f) for k, l in enumerate(ls)]); d = ImageDraw.Draw(im)
    for l in ls: w = d.textlength(l, font=f); d.text(((W - w) / 2, y), l, font=f, fill="white"); y += lh
    fs = F("Inter-SemiBold", 25); a = marca.d["arroba"]; d.text((64, 1284), marca.d.get("hashtag") or "", font=fs, fill="white"); d.text((W - 64 - d.textlength(a, font=fs), 1284), a, font=fs, fill="white"); return im

ESTILOS_PRINT = ("contorno", "caixa", "cor")
def _painel(marca, foto, texto, estilo):
    h = H // 2; im, r = enquadrar(foto[0], foto[1], W, h, .4, .5, .42)
    nome = "Inter-Bold" if estilo == "caixa" else "Inter-SemiBold"; f, ls, lh = caber(texto, nome, W - 150, 190, 58, 40, 1.3, 3)
    y = h - 44 - len(ls) * lh
    if estilo != "caixa": im = sombra(escurecer(im, max(r["y"] + r["h"] * .8, y - 220), .28), [((W - _d().textlength(l, font=f)) / 2, y + k * lh, l, f) for k, l in enumerate(ls)], .55)
    d = ImageDraw.Draw(im)
    for l in ls:
        w = d.textlength(l, font=f); x = (W - w) / 2
        if estilo == "caixa": d.rectangle((x - 20, y - 2, x + w + 20, y + lh - 3), fill=BRANCO); d.text((x, y + 2), l, font=f, fill=PRETO)
        else: d.text((x, y), l, font=f, fill=marca.chave if estilo == "cor" else "white", stroke_width=3, stroke_fill=(0, 0, 0))
        y += lh
    return im

def print_duplo(marca, f1, t1, f2, t2, estilo="contorno"):
    im = Image.new("RGB", (W, H)); im.paste(_painel(marca, f1, t1, estilo), (0, 0)); im.paste(_painel(marca, f2, t2, estilo), (0, H // 2))
    d = ImageDraw.Draw(im); d.rectangle((0, H // 2 - 2, W, H // 2 + 2), fill=(0, 0, 0)); return im

# ---------- peças de vídeo ----------
def faixa(marca, titulo, larg=1080):
    f, ls, lh = caber(alta(titulo), "Titulo", larg - 120, 340, 92, 62, 1.24, 3); h = lh * len(ls) + 64
    im = Image.new("RGBA", (larg, h), marca.destaque + (255,)); d = ImageDraw.Draw(im); y = 24
    for l in ls: w = d.textlength(l, font=f); d.text(((larg - w) / 2, y), l, font=f, fill=marca.sobre, **({"stroke_width": 5, "stroke_fill": "black"} if _letra[2] and marca.sobre == BRANCO else {})); y += lh
    return im

def titulo_barra(titulo, larg=1080, alt=400):
    f, ls, lh = caber(alta(titulo), "Titulo", larg - 120, alt - 40, 96, 60, 1.24, 3); im = Image.new("RGBA", (larg, alt), (0, 0, 0, 0)); d = ImageDraw.Draw(im); y = alt - 36 - lh * len(ls)
    for l in ls: w = d.textlength(l, font=f); d.text(((larg - w) / 2, y), l, font=f, fill="white"); y += lh
    return im

def legenda(palavras, chave, cor_chave, larg=1080, alt=190, tam=112):
    """Uma tela de legenda, transparente. A palavra-chave sai em destaque."""
    im = Image.new("RGBA", (larg, alt), (0, 0, 0, 0)); d = ImageDraw.Draw(im); txt = " ".join(palavras)
    while d.textlength(txt, font=F("Titulo", tam)) > larg - 110 and tam > 60: tam -= 4
    f = F("Titulo", tam); x = (larg - d.textlength(txt, font=f)) / 2; y = (alt - tam * 1.32) / 2; sp = d.textlength(" ", font=f)
    s = Image.new("RGBA", im.size, (0, 0, 0, 0)); ImageDraw.Draw(s).text((x + 3, y + 6), txt, font=f, fill=(0, 0, 0, 170), stroke_width=9, stroke_fill=(0, 0, 0, 170)); im.alpha_composite(s.filter(ImageFilter.GaussianBlur(5)))
    for w in palavras: d.text((x, y), w, font=f, fill=cor_chave if w == chave else "white", stroke_width=7, stroke_fill="black"); x += d.textlength(w, font=f) + sp
    return im

# ---------- stories (9:16) ----------
SW, SH = 1080, 1920  # em cima 250 e embaixo 340 ficam livres: é onde o Instagram põe os botões
TEMAS_STORY = ("claro", "escuro", "branco")

def story_abertura(marca, texto, foto):
    im, r = enquadrar(foto[0], foto[1], SW, SH, .17, .5, .36, (900, 1530))
    f, ls, lh = caber(alta(texto), "Titulo", SW - 150, 420, 116, 70, 1.24, 4); h = lh * len(ls) + 68
    y = min(max(int(r["y"] + r["h"] * 1.75), 1010), 1540 - h)
    if r.get("legenda"): y = min(max(y, int(r["legenda"][1]) + 10 - h), int(r["legenda"][0]) - 10)  # a tarja cobre a faixa da legenda antiga
    d = ImageDraw.Draw(im); d.rectangle((0, y, SW, y + h), fill=marca.destaque); y += 26
    for l in ls: w = d.textlength(l, font=f); d.text(((SW - w) / 2, y), l, font=f, fill=marca.sobre); y += lh
    return im

def story_miolo(marca, titulo, texto, tema):
    bg, fg, corpo = {"claro": (marca.creme, PRETO, (45, 45, 45)), "escuro": ((0, 0, 0), BRANCO, (225, 225, 225)), "branco": (BRANCO, PRETO, (45, 45, 45))}[tema]
    im = Image.new("RGB", (SW, SH), bg); d = ImageDraw.Draw(im); L = SW - 2 * M; cabecalho(im, marca, M, 270, tema == "escuro", 120)
    f1, l1, h1 = caber(alta(titulo), "Titulo", L, 480, 128, 72, 1.24, 4); ls, lh, h = caber_rico(texto, L, 560, 64, 44)
    y = 470 + max(0, (1540 - 470 - (len(l1) * h1 + 60 + h)) // 2 - 40); d.rectangle((M, y, M + 100, y + 9), fill=legivel(marca.destaque, bg, 2.4)); y += 44
    for l in l1: d.text((M, y), l, font=f1, fill=fg); y += h1
    pintar_rico(d, ls, lh, M, y + 40, corpo); return im

def story_fecho(marca, texto):
    im = Image.new("RGB", (SW, SH), marca.destaque); d = ImageDraw.Draw(im); t = 300; a, m = marca.avatar(t)
    f, ls, lh = caber(texto, "Inter-Bold", SW - 2 * M, 560, 84, 52, 1.24, 7); y = 330 + (1540 - 330 - (t + 80 + len(ls) * lh + 90)) // 2
    d.ellipse(((SW - t) // 2 - 9, y - 9, (SW + t) // 2 + 9, y + t + 9), fill=BRANCO); im.paste(a, ((SW - t) // 2, y), m); y += t + 80
    for l in ls: w = d.textlength(l, font=f); d.text(((SW - w) / 2, y), l, font=f, fill=marca.sobre); y += lh
    fa = F("Inter-SemiBold", 38); w = d.textlength(marca.d["arroba"], font=fa); d.text(((SW - w) / 2, y + 44), marca.d["arroba"], font=fa, fill=marca.sobre); return im

def stories(marca, p, foto):
    return [story_abertura(marca, p["abertura"], foto)] + [story_miolo(marca, x["titulo"], x["texto"], p.get("tema_cor", "claro")) for x in p["telas"]] + [story_fecho(marca, p["fecho"])]
