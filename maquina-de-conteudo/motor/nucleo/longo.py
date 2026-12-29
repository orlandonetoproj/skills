"""Vídeo longo: a gravação inteira editada, com capítulos, em 1920x1080 para o YouTube."""
import json, shutil
import numpy as np
from PIL import Image, ImageDraw
from . import artes
from .ia import perguntar
from .rosto import amostrar, melhores
from .util import MARCA_COR, cor_certa, info_video, log, rodar_ffmpeg, video_do_projeto
from .video import COR, FPS, segmentos

LW, LH, PAINEL = 1920, 1080, 1160  # vídeo em pé: texto à esquerda, vídeo à direita
MINIMO = 480                       # gravação com menos de 8 minutos não vira vídeo longo
LIMITE_MB = 460

def _trecho(i, c): return {"id": f"cap{i + 1}", "frase_inicio": c["frase_inicio"], "frase_fim": c["frase_fim"], "remover_frases": c.get("remover_frases", []), "remover_textos": c.get("remover_textos", [])}

def planejar(proj, marca, cfg, mapa, frases, nome="6-longo", pedido=""):
    from .editor import prompt
    lin = "\n".join(f"[{f['id']}] {f['texto']}" for f in frases)
    def valida(d):
        e = []
        if not 3 <= len(d.get("capitulos", [])) <= 24: e.append("precisa de 3 a 24 capítulos")
        if not 10 <= len(d.get("titulo", "")) <= 100: e.append("o titulo precisa ter entre 10 e 100 letras")
        if not d.get("capa") or not d.get("descricao"): e.append("faltam capa ou descricao")
        for i, c in enumerate(d.get("capitulos", [])):
            try:
                if not 0 <= c["frase_inicio"] <= c["frase_fim"] < len(frases): raise ValueError("frase fora da transcrição")
                _, dur = segmentos(frases, _trecho(i, c), .9)
                if dur < 12: raise ValueError("capítulo com menos de 12 segundos")
                artes.caber(artes.alta(c["tela"]), "Titulo", 900, 470, 150, 74, 1.2, 4)
            except (KeyError, ValueError, artes.NaoCabe) as x: e.append(f"capítulo {i + 1}: {x}")
        return e
    r = perguntar(proj, nome, prompt("longo", marca, *(["## Versão atual e pedido de mudança\n" + pedido] if pedido else []), "## Transcrição\n" + lin), cfg, valida)
    mapa["longo"] = {**{k: r[k] for k in ("titulo", "capa", "descricao", "capitulos")}, "versao": (mapa.get("longo") or {}).get("versao", 0) + 1, **{k: v for k, v in (mapa.get("longo") or {}).items() if k in ("assinatura", "inicios")}}

def _quadro_em_pe(marca, cap, i, n):
    im = Image.new("RGBA", (LW, LH), (0, 0, 0, 0)); base = Image.new("RGB", (PAINEL, LH), marca.creme); d = ImageDraw.Draw(base); artes.cabecalho(base, marca, 110, 96, False, 116)
    f, ls, lh = artes.caber(artes.alta(cap["tela"]), "Titulo", PAINEL - 220, 470, 150, 74, 1.2, 4); y = 590 - len(ls) * lh // 2; d.rectangle((110, y - 52, 220, y - 42), fill=marca.no_creme)
    for l in ls: d.text((110, y), l, font=f, fill=artes.PRETO); y += lh
    larg = (PAINEL - 220 - 8 * (n - 1)) / n
    for k in range(n): x = 110 + k * (larg + 8); d.rectangle((x, 968, x + larg, 975), fill=marca.no_creme if k <= i else (205, 201, 192))
    im.paste(base, (0, 0)); return im

def _tarja_deitada(marca, cap):
    f = artes.F("Titulo", 76); im = Image.new("RGBA", (LW, LH), (0, 0, 0, 0)); d = ImageDraw.Draw(im); t = artes.alta(cap["tela"]); w = d.textlength(t, font=f)
    d.rectangle((96, 850, 96 + w + 76, 980), fill=(*marca.destaque, 255)); d.text((134, 862), t, font=f, fill=marca.sobre); return im

def capa(marca, titulo, foto=None):
    W, H = 1280, 720; im = Image.new("RGB", (W, H), marca.creme); d = ImageDraw.Draw(im); lx = W
    if foto: lx = 660; q, _ = artes.enquadrar(foto[0], foto[1], W - lx, H, .42, .5, .42); im.paste(q, (lx, 0))
    f, ls, lh = artes.caber(artes.alta(titulo), "Titulo", lx - 110, 500, 150, 70, 1.16, 4); y = (H - len(ls) * lh) // 2 + 6; d.rectangle((56, y - 40, 156, y - 28), fill=marca.no_creme)
    for l in ls: d.text((56, y), l, font=f, fill=artes.PRETO); y += lh
    return im

def relogio(s): s = int(s); return f"{s // 3600}:{s % 3600 // 60:02d}:{s % 60:02d}" if s >= 3600 else f"{s // 60}:{s % 60:02d}"

def montar(proj, marca, mapa, frases, avisa=lambda t, p: None):
    L, video, info = mapa["longo"], video_do_projeto(proj), mapa["info"]; pasta = proj / "longo"; trab = proj / "trabalho" / "longo"; caps = L["capitulos"]
    if L.get("pronto") == L["versao"] and (pasta / "video.mp4").exists(): return
    assinatura = json.dumps([[c["tela"], c["frase_inicio"], c["frase_fim"], c.get("remover_frases"), c.get("remover_textos")] for c in caps], ensure_ascii=False)
    if L.get("assinatura") == assinatura and (pasta / "video.mp4").exists():  # mudou só título, descrição ou capa: o vídeo é o mesmo
        for c, t in zip(caps, L["inicios"]): c["inicio_s"] = t
        return _fechar(proj, marca, L, video, frases)
    shutil.rmtree(trab, ignore_errors=True); trab.mkdir(parents=True); pasta.mkdir(exist_ok=True); partes = [segmentos(frases, _trecho(i, c), .9) for i, c in enumerate(caps)]; total = sum(d for _, d in partes)
    deitado = info["largura"] > info["altura"]; W, H = info["largura"], info["altura"]; vw = LW if deitado else LW - PAINEL; prop = vw / LH; ch0 = min(H, W / prop); teto = int(min(9000, LIMITE_MB * 8192 / total - 170)); t = 0.0
    for i, (c, (segs, dur)) in enumerate(zip(caps, partes)):
        avisa(f"Montando o vídeo longo: capítulo {i + 1} de {len(caps)}", int(100 * i / len(caps))); com = [a["rosto"] for a in amostrar(video, [(s["a"], s["b"]) for s in segs], 8) if a["rosto"]]; ch = int(ch0 // 2 * 2); cw = int(min(W, ch0 * prop) // 2 * 2)
        mx = float(np.median([r["x"] + r["w"] / 2 for r in com])) if com else W / 2; my = float(np.median([r["y"] + r["h"] / 2 for r in com])) if com else H * .42
        x, y = min(max(0, mx - cw / 2), W - cw), min(max(0, my - ch * .4), H - ch); arte = trab / f"{i:02d}.png"; (_tarja_deitada(marca, c) if deitado else _quadro_em_pe(marca, c, i, len(caps))).save(arte)
        ini = max(0, min(s["a"] for s in segs) - 2); n = len(segs); g = [f"[0:v]fps={FPS},{cor_certa(video)}crop={cw}:{ch}:{x:.0f}:{y:.0f},split={n}" + "".join(f"[v{k}]" for k in range(n)), f"[0:a]aresample=48000,asplit={n}" + "".join(f"[a{k}]" for k in range(n))]
        for k, s in enumerate(segs):
            a, b = s["a"] - ini, s["b"] - ini; g.append(f"[v{k}]trim={a:.4f}:{b:.4f},setpts=PTS-STARTPTS[c{k}]"); g.append(f"[a{k}]atrim={a:.4f}:{b:.4f},asetpts=PTS-STARTPTS,afade=t=in:d=0.012,afade=t=out:st={max(0, b - a - .012):.4f}:d=0.012[d{k}]")
        g.append("".join(f"[c{k}][d{k}]" for k in range(n)) + f"concat=n={n}:v=1:a=1[vb][ao]"); nit = ",unsharp=5:5:0.4" if ch < LH * .8 else ""
        g.append(f"[vb]scale={vw}:{LH}:flags=lanczos,setsar=1{nit}" + ("" if deitado else f",pad={LW}:{LH}:{PAINEL}:0:black") + "[f]"); g.append(f"[1:v]{COR}[t];[f][t]overlay=0:0" + (":enable='between(t,0.4,6)'" if deitado else "") + ",format=yuv420p[vo]")
        rodar_ffmpeg(["-ss", f"{ini:.3f}", "-t", f"{segs[-1]['b'] - ini + .5:.3f}", "-i", video, "-i", arte, "-filter_complex", ";".join(g), "-map", "[vo]", "-map", "[ao]", "-t", f"{dur:.3f}", "-r", FPS, "-c:v", "libx264", "-preset", "veryfast", "-crf", 21, *MARCA_COR, "-maxrate", f"{teto}k", "-bufsize", f"{teto * 2}k",
                      "-g", FPS * 2, "-c:a", "pcm_s16le", trab / f"{i:02d}.mkv"])
        c["inicio_s"] = round(t, 1); t += dur
    avisa("Fechando o vídeo longo", 97); (trab / "lista.txt").write_text("ffconcat version 1.0\n" + "".join(f"file '{i:02d}.mkv'\n" for i in range(len(caps))))
    tmp = pasta / "_video.mp4"; rodar_ffmpeg(["-f", "concat", "-safe", 0, "-i", trab / "lista.txt", "-c:v", "copy", "-af", "highpass=f=70,loudnorm=I=-14:TP=-1.5:LRA=11,aresample=48000", "-c:a", "aac", "-b:a", "160k", "-movflags", "+faststart", tmp]); tmp.replace(pasta / "video.mp4")
    shutil.rmtree(trab, ignore_errors=True); L["assinatura"] = assinatura; L["inicios"] = [c["inicio_s"] for c in caps]; _fechar(proj, marca, L, video, frases)

def _fechar(proj, marca, L, video, frases):
    """Capa, descrição com os capítulos e duração."""
    caps, pasta = L["capitulos"], proj / "longo"; fotos = marca.fotos(); foto = None
    if not fotos:  # sem banco de fotos, o rosto da capa sai do próprio vídeo
        for i, c in enumerate(caps[:3]):
            boa = melhores(amostrar(video, [(s["a"], s["b"]) for s in segmentos(frases, _trecho(i, c), .9)[0]], .5), 1)
            if boa: foto = (artes.quadro(proj, video, boa[0]["t"]), boa[0]["rosto"]); break
    if fotos:
        k = sorted((f for f in fotos if not fotos[f].get("legenda")), key=lambda f: -fotos[f]["nitidez"] * fotos[f]["frente"])[:1] or [next(iter(fotos))]; foto = (Image.open(marca.pasta / "fotos" / k[0]).convert("RGB"), fotos[k[0]])
    capa(marca, L["capa"], foto).save(pasta / "capa.jpg", quality=92)
    L["duracao_s"] = round(info_video(pasta / "video.mp4")["duracao_s"], 1); L["legenda"] = L["descricao"].strip() + "\n\nCapítulos\n" + "\n".join(f"{relogio(c['inicio_s'])} {c['titulo']}" for c in caps); L["pronto"] = L["versao"]
    log(f"Vídeo longo pronto: {relogio(L['duracao_s'])}, {len(caps)} capítulos")
