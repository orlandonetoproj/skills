"""Corta, tira silêncio e enrolação, enquadra no rosto, põe título e legenda. Uma única codificação por corte."""
import re, shutil
import numpy as np
from . import artes
from .rosto import amostrar
from .util import MARCA_COR, cor_certa, rodar_ffmpeg, video_do_projeto

LW, LH, FPS = 1080, 1920, 30
COMUNS = set("""porque quando também então muito muita sobre exatamente aquele aquela importante mesmo ainda nessa nesse outra outro
coisa gente acontece normalmente assim depois antes sempre alguma algum vocês pessoa pessoas tenho estava estou fazer falando falar precisa""".split())

COR = "scale=out_color_matrix=bt709:out_range=tv,format=yuva444p"  # sem isto a cor da faixa muda de tom
MULETAS = {"tá", "né", "certo", "entende", "sabe", "viu", "ok", "gente", "perfeito"}

def limpa(p): return re.sub(r"^[^\wÀ-ÿ$%]+|[^\wÀ-ÿ$%]+$", "", p)

def palavras_do_trecho(frases, tr):
    """Palavras que ficam no corte, já sem as frases marcadas para sair."""
    fora = set(tr.get("remover_frases", [])); ps = []
    for f in frases[tr["frase_inicio"]:tr["frase_fim"] + 1]:
        ps += [{**w, "frase": f["id"], "fica": f["id"] not in fora} for w in f["palavras"]]
    def achar(txt, fim=False):
        alvo = [limpa(x).lower() for x in txt.split()]; base = [limpa(w["p"]).lower() for w in ps]
        pos = [i for i in range(len(base) - len(alvo) + 1) if base[i:i + len(alvo)] == alvo]
        if not pos: raise ValueError(f"não achei “{txt}” no trecho {tr['id']}")
        return pos[-1] + len(alvo) - 1 if fim else pos[0]
    a = achar(tr["comeca_em"]) if tr.get("comeca_em") else 0
    b = achar(tr["termina_em"], True) if tr.get("termina_em") else len(ps) - 1
    if b < a: raise ValueError(f"trecho {tr['id']} termina antes de começar")
    for i, w in enumerate(ps): w["fica"] = w["fica"] and a <= i <= b
    base = [limpa(w["p"]).lower() for w in ps]
    for txt in tr.get("remover_textos", []):
        i = achar(txt); n = len(txt.split())
        for w in ps[i:i + n]: w["fica"] = False
    vivos = [i for i, w in enumerate(ps) if w["fica"]]  # "tá?", "né?" solto no fim não fecha corte
    while len(vivos) > 8 and base[vivos[-1]] in MULETAS and (ps[vivos[-1] - 1]["p"][-1:] in ",.?!…" or not ps[vivos[-1] - 1]["fica"]): ps[vivos.pop()]["fica"] = False
    if not any(w["fica"] for w in ps): raise ValueError(f"trecho {tr['id']} ficou vazio")
    return ps

def segmentos(frases, tr, folga=.55):
    """Junta as palavras que ficam em pedaços contínuos; pausa maior que a folga vira corte seco."""
    ps = palavras_do_trecho(frases, tr); todas = [w for f in frases for w in f["palavras"]]
    ini = next(i for i, w in enumerate(todas) if w["i"] == ps[0]["i"] and w["p"] == ps[0]["p"]); segs = []
    for k, w in enumerate(ps):
        if not w["fica"]: continue
        g = ini + k
        if segs and segs[-1]["ult"] == g - 1 and w["i"] - segs[-1]["ps"][-1]["f"] <= folga: segs[-1]["ps"].append(w); segs[-1]["ult"] = g
        else: segs.append({"ps": [w], "pri": g, "ult": g})
    for s in segs:
        a, b = s["ps"][0]["i"], s["ps"][-1]["f"]; ant = todas[s["pri"] - 1]["f"] if s["pri"] else 0
        dep = todas[s["ult"] + 1]["i"] if s["ult"] + 1 < len(todas) else b + 1
        s["a"] = max(0, a - min(.14, max(0, a - ant) / 2)); s["b"] = b + min(.24, max(0, dep - b) / 2)
        s["a"] = round(s["a"] * FPS) / FPS; s["b"] = max(s["a"] + 2 / FPS, round(s["b"] * FPS) / FPS)
    segs[-1]["b"] = round((segs[-1]["ps"][-1]["f"] + min(.4, max(0, (todas[segs[-1]["ult"] + 1]["i"] - segs[-1]["ps"][-1]["f"]) * .8 if segs[-1]["ult"] + 1 < len(todas) else .4))) * FPS) / FPS
    t = 0
    for s in segs:
        s["t0"] = t; t += s["b"] - s["a"]
    return segs, t

def telas(segs, maxc=17, maxp=3):
    """Agrupa as palavras em telas de legenda com o tempo já ajustado ao corte."""
    ps = [{"p": w["p"], "i": s["t0"] + w["i"] - s["a"], "f": s["t0"] + w["f"] - s["a"]} for s in segs for w in s["ps"]]
    out, cur = [], []
    for w in ps:
        t = " ".join(limpa(x["p"]) for x in cur + [w])
        if cur and (len(t) > maxc or len(cur) >= maxp or w["i"] - cur[-1]["f"] > .6): out.append(cur); cur = []
        cur.append(w)
        if re.search(r"[.?!,…]$", w["p"]) and (len(cur) > 1 or not w["p"].endswith(",")): out.append(cur); cur = []
    if cur: out.append(cur)
    # palavrinha solta no fim da tela ("de", "que") pula para a próxima
    for a, b in zip(out, out[1:]):
        if len(a) > 1 and len(limpa(a[-1]["p"])) <= 3 and not re.search(r"[.?!,]$", a[-1]["p"]) and len(" ".join(x["p"] for x in [a[-1]] + b)) <= maxc + 3 and b[0]["i"] - a[-1]["f"] < .3: b.insert(0, a.pop())
    return [t for t in out if t and not all(limpa(w["p"]).lower() in MULETAS for w in t)]  # "tá?" sozinho não vira legenda

def enquadramento(proj, segs, info, formato, prop):
    """Recorte por segmento, seguindo o rosto quando ele anda."""
    W, H = info["largura"], info["altura"]; video = video_do_projeto(proj)
    am = amostrar(video, [(s["a"], s["b"]) for s in segs], .5); com = [a for a in am if a["rosto"]]
    ch0 = min(H, W / prop); cw0 = ch0 * prop
    if not com: return [{"w": cw0, "h": ch0, "x": [(0, (W - cw0) / 2)], "y": (H - ch0) / 2} for _ in segs], None
    fh = float(np.median([a["rosto"]["h"] for a in com])); alvo = .15 if formato == "faixa" else .24
    ch = min(ch0, max(ch0 / 1.35, fh / alvo)); cyf = .36 if formato == "faixa" else .42
    cy = float(np.median([a["rosto"]["y"] + a["rosto"]["h"] / 2 for a in com])); medio = float(np.median([a["rosto"]["x"] + a["rosto"]["w"] / 2 for a in com]))
    caixas, perto, desde = [], False, 0
    for s in segs:
        if s["t0"] and s["t0"] - desde >= 2.4: perto = not perto; desde = s["t0"]  # aproxima e afasta a cada corte seco
        h = ch / (1.09 if perto else 1); w = h * prop; dentro = [a for a in com if s["a"] <= a["t"] <= s["b"]]
        pts, ult = [], None
        for a in dentro:
            c = a["rosto"]["x"] + a["rosto"]["w"] / 2
            if ult is None or abs(c - ult) > w * .13:
                if ult is not None: pts.append((max(0, a["t"] - s["a"] - .5), ult))
                pts.append((a["t"] - s["a"], c)); ult = c
        if len(pts) <= 1: pts = [(0, float(np.median([a["rosto"]["x"] + a["rosto"]["w"] / 2 for a in dentro])) if dentro else medio)]
        lim = lambda v, m: float(min(max(0, v), m))
        caixas.append({"w": w, "h": h, "x": [(t, lim(c - w / 2, W - w)) for t, c in pts[:40]], "y": lim(cy - h * cyf, H - h)})
    base = caixas[0]; r = {"cima": (cy - fh / 2 - base["y"]) / base["h"], "baixo": (cy + fh * .62 - base["y"]) / base["h"]}
    return caixas, r

def _expr(pts):
    if len(pts) == 1: return f"{pts[0][1]:.1f}"
    e = f"{pts[-1][1]:.1f}"
    for (t0, v0), (t1, v1) in reversed(list(zip(pts, pts[1:]))):
        e = f"if(lt(t,{t1:.2f}),{v0:.1f}+({v1 - v0:.1f})*clip((t-{t0:.2f})/{max(.01, t1 - t0):.2f},0,1),{e})"
    return e.replace(",", "\\,")

def fazer_corte(proj, peca, trecho, frases, info, marca, destino):
    segs, dur = segmentos(frases, trecho); formato = "barra" if peca["modelo"] == "corte_barra" else "faixa"
    horizontal = info["largura"] > info["altura"]; pasta = proj / "trabalho" / "legendas" / peca["id"]
    shutil.rmtree(pasta, ignore_errors=True); pasta.mkdir(parents=True)
    if formato == "barra": vw, vh, vy = LW, (810 if horizontal else 1080), (590 if horizontal else 480)
    else: vw, vh, vy = LW, LH, 0
    caixas, r = enquadramento(proj, segs, info, formato, vw / vh)
    # legenda: abaixo do rosto, acima da faixa
    alt = 190
    if formato == "barra": ly = vy + vh + 14 if horizontal else vy + vh - 215
    else:
        ty = 1330; ly = int(min(ty - alt - 20, max(960, (r["baixo"] * LH + 24) if r else 1010)))
    chave_cor = marca.chave; vazio = artes.legenda([], None, chave_cor); vazio.save(pasta / "v.png")
    tl = telas(segs); fila, t = [], 0.0
    for k, b in enumerate(tl):
        ini, fim = b[0]["i"], b[-1]["f"] + .12; fim = tl[k + 1][0]["i"] if k + 1 < len(tl) and tl[k + 1][0]["i"] - b[-1]["f"] < .5 else min(fim, tl[k + 1][0]["i"] if k + 1 < len(tl) else dur)
        ws = [limpa(w["p"]) + ("?" if w["p"].endswith("?") else "") for w in b]; cand = [w for w in ws if len(w.strip("?")) >= 6 and w.strip("?").lower() not in COMUNS]
        ws, chave = [artes.alta(w) for w in ws], (artes.alta(max(cand, key=len)) if cand else None)
        artes.legenda(ws, chave, chave_cor).save(pasta / f"{k:03d}.png")
        if ini > t + .01: fila.append(("v.png", ini - t)); t = ini
        if fim > t: fila.append((f"{k:03d}.png", fim - t)); t = fim
    fila.append(("v.png", max(.2, dur - t + .2)))
    (pasta / "lista.txt").write_text("ffconcat version 1.0\n" + "".join(f"file '{n}'\nduration {d:.3f}\n" for n, d in fila) + "file 'v.png'\n")
    ini = max(0, segs[0]["a"] - 2); n = len(segs); g = []
    g.append(f"[0:v]fps={FPS},{cor_certa(video_do_projeto(proj))}split={n}" + "".join(f"[v{i}]" for i in range(n))); g.append(f"[0:a]aresample=48000,asplit={n}" + "".join(f"[a{i}]" for i in range(n)))
    for i, (s, c) in enumerate(zip(segs, caixas)):
        a, b = s["a"] - ini, s["b"] - ini; w, h = int(c["w"] // 2 * 2), int(c["h"] // 2 * 2)
        g.append(f"[v{i}]trim={a:.4f}:{b:.4f},setpts=PTS-STARTPTS,crop={w}:{h}:{_expr(c['x'])}:{c['y']:.1f},scale={vw}:{vh}:flags=lanczos,setsar=1[c{i}]")
        g.append(f"[a{i}]atrim={a:.4f}:{b:.4f},asetpts=PTS-STARTPTS,afade=t=in:d=0.012,afade=t=out:st={max(0, b - a - .012):.4f}:d=0.012[d{i}]")
    g.append("".join(f"[c{i}][d{i}]" for i in range(n)) + f"concat=n={n}:v=1:a=1[vb][ab]")
    nit = ",unsharp=5:5:0.45" if caixas[0]["h"] < vh * .8 else ""
    if formato == "barra":
        artes.titulo_barra(peca["titulo"], LW, vy - 30).save(pasta / "titulo.png"); g.append(f"[vb]null{nit},pad={LW}:{LH}:0:{vy}:black[f]"); g.append(f"[1:v]{COR}[tt];[f][tt]overlay=0:30[g]")
    else:
        artes.faixa(marca, peca["titulo"]).save(pasta / "titulo.png"); g.append(f"[vb]null{nit}[f]"); g.append(f"[1:v]{COR}[tt];[f][tt]overlay=0:{ty}:enable='lt(t,4.5)'[g]")
    g.append(f"[2:v]{COR}[ll];[g][ll]overlay=0:{ly}:eof_action=pass,format=yuv420p[vo]"); g.append("[ab]highpass=f=70,loudnorm=I=-14:TP=-1.5:LRA=11,aresample=48000[ao]")
    destino.parent.mkdir(parents=True, exist_ok=True); tmp = destino.with_name("_" + destino.name)
    rodar_ffmpeg(["-ss", f"{ini:.3f}", "-t", f"{segs[-1]['b'] - ini + .5:.3f}", "-i", video_do_projeto(proj), "-i", pasta / "titulo.png", "-f", "concat", "-safe", 0, "-i", pasta / "lista.txt",
                  "-filter_complex", ";".join(g), "-map", "[vo]", "-map", "[ao]", "-t", f"{dur:.3f}", "-r", FPS, "-c:v", "libx264", "-preset", "veryfast", "-crf", 20, *MARCA_COR, "-c:a", "aac", "-b:a", "160k", "-movflags", "+faststart", tmp])
    tmp.replace(destino); return {"duracao_s": round(dur, 1), "cortes_secos": n - 1, "rosto": bool(r)}
