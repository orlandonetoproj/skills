import json, os, re, shutil, subprocess, sys, time, unicodedata
from functools import lru_cache
from pathlib import Path

RAIZ_MOTOR = Path(__file__).resolve().parents[1]
# a skill pode estar numa pasta só de leitura: vídeos, marcas e peças ficam na pasta de trabalho da pessoa
RAIZ = Path(os.environ.get("MAQUINA_PASTA") or Path.cwd() / "maquina-de-conteudo").resolve()
MARCAS = RAIZ / "marcas"

def log(msg):
    print(time.strftime("%H:%M:%S"), msg, flush=True)

def apelido(texto):
    """Nome seguro para pasta: sem acento, sem espaço."""
    return re.sub(r"[^a-z0-9]+", "-", unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode().lower()).strip("-")[:60].strip("-") or "assunto"

def ler_json(p):
    return json.loads(Path(p).read_text(encoding="utf-8"))

def salvar_json(p, dados):
    p = Path(p); p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_suffix(p.suffix + ".tmp")
    tmp.write_text(json.dumps(dados, ensure_ascii=False, indent=1), encoding="utf-8")
    tmp.replace(p)

@lru_cache
def ffmpeg():
    achou = shutil.which("ffmpeg")
    if achou: return achou
    for p in ("/opt/homebrew/bin/ffmpeg", "/usr/local/bin/ffmpeg"):
        if Path(p).exists(): return p
    import imageio_ffmpeg
    return imageio_ffmpeg.get_ffmpeg_exe()

def rodar_ffmpeg(args):
    r = subprocess.run([ffmpeg(), "-hide_banner", "-loglevel", "error", "-nostdin", "-y", *map(str, args)], capture_output=True, text=True)
    if r.returncode:
        raise RuntimeError("ffmpeg falhou: " + (r.stderr.strip()[-800:] or "sem detalhes"))

def info_video(caminho):
    import av
    with av.open(str(caminho)) as c:
        v = c.streams.video[0]
        larg, alt = v.codec_context.width, v.codec_context.height
        dur = float(c.duration / 1_000_000) if c.duration else float(v.duration * v.time_base)
        fps = float(v.average_rate or 30)
        rot = 0
        for q in c.decode(v):
            rot = int(getattr(q, "rotation", 0) or 0); break
        tem_audio = bool(c.streams.audio)
    if abs(rot) % 180 == 90: larg, alt = alt, larg
    return {"largura": larg, "altura": alt, "duracao_s": round(dur, 2), "fps": round(fps, 3), "audio": tem_audio}

@lru_cache
def _tem(filtro):
    return f" {filtro} " in subprocess.run([ffmpeg(), "-hide_banner", "-filters"], capture_output=True, text=True).stdout

@lru_cache
def cor_certa(video):
    """Filtro que leva qualquer gravação para a cor comum da internet (BT.709). Sem isto a faixa da marca muda de tom, e vídeo HDR de celular sai lavado."""
    import av
    with av.open(str(video)) as c:
        x = c.streams.video[0].codec_context; matriz, curva, alt = int(x.colorspace or 2), int(x.color_trc or 2), x.height
    if curva in (16, 18):
        if _tem("zscale") and _tem("tonemap"): return "zscale=t=linear:npl=203,format=gbrpf32le,zscale=p=bt709,tonemap=mobius:param=0.6:desat=0:peak=4,zscale=t=bt709:m=bt709:r=tv,format=yuv420p,"
        log("  o vídeo está em HDR e este ffmpeg não converte: a cor pode sair lavada")
    m = {1: "bt709", 5: "bt601", 6: "bt601", 9: "bt2020"}.get(matriz, "bt709" if alt >= 720 else "bt601")
    return "" if m == "bt709" else f"scale=in_color_matrix={m}:out_color_matrix=bt709:out_range=tv,"

MARCA_COR = ["-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709", "-color_range", "tv"]
PARA_FOTO = "scale=in_color_matrix=bt709:out_color_matrix=bt601:out_range=pc,format=rgb24"

def video_do_projeto(proj):
    d = ler_json(proj / "projeto.json"); aqui = proj / "trabalho" / "parte.mp4" if d.get("de") is not None or d.get("ate") is not None else RAIZ / "entrada" / d.get("origem", "")
    return aqui if aqui.is_file() else Path(d["video"])  # a pasta pode ter mudado de lugar

def extrair_audio(proj):
    destino = proj / "trabalho" / "audio.wav"
    if not destino.exists():
        destino.parent.mkdir(parents=True, exist_ok=True)
        rodar_ffmpeg(["-i", video_do_projeto(proj), "-vn", "-ac", 1, "-ar", 16000, destino])
    return destino
