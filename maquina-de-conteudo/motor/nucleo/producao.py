"""Monta as peças: escolhe as fotos, renderiza, gera as folhas de conferência e chama o revisor."""
import shutil
from PIL import Image, ImageDraw
from . import artes
from .editor import CORTES, FOTOS, FORMATO, NOMES, _lista, aplicar, prompt
from .ia import perguntar
from .rosto import amostrar, melhores
from .util import PARA_FOTO, log, rodar_ffmpeg, video_do_projeto
from .video import fazer_corte, segmentos

def vagas(p):
    if p["modelo"] == "carrossel_tweet": return ["foto"] if p.get("capa_com_foto") else []
    return FOTOS.get(p["modelo"], [])

def ativas(mapa): return [p for p in mapa["pecas"] if p.get("estado") != "descartada"]

def usar_banco(marca, mapa, cfg):
    """Vídeo de baixa resolução não rende foto boa: usa o banco da marca, se ela tiver."""
    modo = cfg.get("fotos", "auto"); i = mapa["info"]
    return modo == "banco" or modo == "auto" and min(i["largura"], i["altura"]) < 1000 and len(marca.fotos()) >= 6

def fotos_do_banco(marca, mapa, pend):
    """Roda o banco: a foto menos usada primeiro, sem repetir roupa em peças vizinhas. No print duplo, as duas fotos são da mesma roupa."""
    banco = marca.fotos(); roupa = lambda f: f.split("-")[0]; uso = {f: 0 for f in banco}; ultimas, sobra = [], []
    for p in mapa["pecas"]:
        for f in (p.get("fotos") or {}).values():
            if f in uso: uso[f] += 1
    for p in pend:
        ruins = set(p.get("fotos_ruins", [])); n = len(vagas(p)); livres = [f for f in banco if f not in ruins]; por = {}
        serve = {"print_duplo": lambda r: r["w"] < 252, "carrossel_tweet": lambda r: not r.get("legenda")}.get(p["modelo"])  # rosto muito perto não cabe no print; foto que tinha legenda não tem onde escondê-la na moldura
        if serve and len(ok := [f for f in livres if serve(banco[f])]) >= 4: livres = ok
        for f in livres: por.setdefault(roupa(f), []).append(f)
        ops = [sorted(fs, key=lambda f: uso[f])[:n] for fs in por.values() if len(fs) >= n]
        if not ops: sobra.append(p); continue
        peso = lambda fs: (sum(uso[f] for f in fs) / n, roupa(fs[0]) in ultimas[-2:], sum(uso[f] for f in por[roupa(fs[0])]) / len(por[roupa(fs[0])]))
        fs = min(ops, key=peso); ultimas.append(roupa(fs[0]))
        for f in fs: uso[f] += 1
        p["fotos"] = dict(zip(vagas(p), fs)); p["rostos"] = {v: banco[f] for v, f in p["fotos"].items()}
    return sobra

def escolher_fotos(proj, marca, cfg, mapa, frases, rodada):
    pend = [p for p in ativas(mapa) if vagas(p) and not p.get("fotos")]
    if pend and usar_banco(marca, mapa, cfg): pend = fotos_do_banco(marca, mapa, pend)
    if not pend: return
    tr = {t["id"]: t for t in mapa["trechos"]}; video = video_do_projeto(proj); folhas, cands, cache, ofertados = [], {}, {}, set()
    pasta = proj / "trabalho" / "folhas"; pasta.mkdir(parents=True, exist_ok=True); usadas = {round(t, 3) for p in mapa["pecas"] for t in (p.get("fotos") or {}).values() if not isinstance(t, str)}
    log(f"Procurando bons quadros para {len(pend)} artes com foto...")
    for p in pend:
        t = tr[p["trecho"]]
        if t["id"] not in cache:
            segs, _ = segmentos(frases, t); cache[t["id"]] = amostrar(video, [(s["a"], s["b"]) for s in segs], .4)
        ruins = {r for r in p.get("fotos_ruins", []) if not isinstance(r, str)} | usadas; livres = lambda evitar: [a for a in cache[t["id"]] if all(abs(a["t"] - r) > .8 for r in evitar)]
        bons = melhores(livres(ruins | ofertados), 6 * len(vagas(p)))  # duas peças do mesmo assunto não disputam a mesma foto
        if len(bons) < 2 * len(vagas(p)): bons = melhores(livres(ruins), 6 * len(vagas(p)))
        ofertados |= {a["t"] for a in bons}
        if len(bons) < len(vagas(p)): p["estado"] = "descartada"; p["motivo"] = "sem quadro bom para foto"; continue
        for k, v in enumerate(vagas(p)):
            nome = f"{p['id']}-{v}"; cs = bons[k::len(vagas(p))][:6]; cands[nome] = cs; folha = Image.new("RGB", (3 * 440, ((len(cs) + 2) // 3) * 460), (40, 40, 40)); d = ImageDraw.Draw(folha)
            for n, c in enumerate(cs):
                im, _ = artes.enquadrar(artes.quadro(proj, video, c["t"]), c["rosto"], 430, 450, .5, .5, .45); x, y = (n % 3) * 440, (n // 3) * 460; folha.paste(im, (x, y))
                d.rectangle((x, y, x + 62, y + 62), fill=(255, 255, 255)); d.text((x + 18, y - 2), str(n + 1), font=artes.F("Titulo", 46), fill="black")
            arq = pasta / f"foto-{nome}.jpg"; folha.save(arq, quality=88); folhas.append((nome, arq))
    pend = [p for p in pend if p.get("estado") != "descartada"]
    if not folhas: return
    esc = {}
    for i in range(0, len(folhas), 12):
        lote = folhas[i:i + 12]; nomes = {n for n, _ in lote}; desc = "\n".join(f"- {p['id']}-{v}: {p.get(v) or p.get('titulo') or p.get('abertura') or (p.get('paginas') or [''])[0]}" for p in pend for v in vagas(p) if f"{p['id']}-{v}" in nomes)
        valida = lambda d, nomes=nomes: [f"escolha inválida em {n}" for n in nomes if d["escolhas"].get(n) not in range(0, len(cands[n]) + 1)]
        esc.update(perguntar(proj, f"3-fotos-r{rodada}-{i // 12 + 1}", prompt("fotos", marca, "## Folhas e textos\n" + desc), cfg, valida, lote)["escolhas"])
    for p in pend:
        ns = [(v, esc[f"{p['id']}-{v}"]) for v in vagas(p)]
        if any(n == 0 for _, n in ns): p["estado"] = "descartada"; p["motivo"] = "nenhum quadro ficou bom para a foto"; continue
        p["fotos"] = {v: cands[f"{p['id']}-{v}"][n - 1]["t"] for v, n in ns}; p["rostos"] = {v: cands[f"{p['id']}-{v}"][n - 1]["rosto"] for v, n in ns}

def pasta_peca(proj, p): return proj / "pecas" / f"{p['id']}-{p['tema']}-{p['modelo'].replace('_', '-')}"

def renderizar(proj, marca, mapa, frases, forcar=()):
    tr = {t["id"]: t for t in mapa["trechos"]}; video = video_do_projeto(proj); lista = ativas(mapa)
    for k, p in enumerate(lista, 1):
        pasta = pasta_peca(proj, p); feito = pasta / f".v{p['versao']}"
        if feito.exists() and p["id"] not in forcar: continue
        log(f"[{k}/{len(lista)}] {NOMES[p['modelo']]}: {p['tema']}")
        for velha in (proj / "pecas").glob(f"{p['id']}-*"): shutil.rmtree(velha)
        pasta.mkdir(parents=True); foto = {v: (artes.quadro(proj, video, t, marca), p["rostos"][v]) for v, t in (p.get("fotos") or {}).items()}; ims = []
        try:
            m = p["modelo"]
            if m in CORTES:
                p["video"] = fazer_corte(proj, p, tr[p["trecho"]], frases, mapa["info"], marca, pasta / "corte.mp4"); boas = melhores(amostrar(pasta / "corte.mp4", [(.3, 4.2)], .3), 1); rodar_ffmpeg(["-ss", boas[0]["t"] if boas else .3, "-i", pasta / "corte.mp4", "-frames:v", 1, "-vf", "scale=in_color_matrix=bt709:out_color_matrix=bt601:out_range=pc,format=yuvj420p", "-q:v", 2, pasta / "capa.jpg"]); p["arquivos"] = ["corte.mp4"]
            elif m == "carrossel_tweet":
                n = len(p["paginas"]); ims = [artes.pagina_tweet(marca, t, i, n, p.get("escuro", True), foto.get("foto") if i == 1 else None) for i, t in enumerate(p["paginas"], 1)]
            elif m == "carrossel_editorial":
                n = len(p["paginas"]) + 1; ims = [artes.capa_editorial(marca, p["capa"]["linha"], p["capa"]["palavra"], 1, n)] + [artes.pagina_editorial(marca, x["titulo"], x.get("texto", ""), i + 1, n, i if p.get("numerado") else None) for i, x in enumerate(p["paginas"], 1)]
            elif m == "frase_duas_cores": ims = [artes.frase_duas_cores(marca, p["preto"], p["destaque"])]
            elif m == "foto_titulo": ims = [artes.foto_titulo(marca, p["titulo"], foto["foto"])]
            elif m == "print_duplo": ims = [artes.print_duplo(marca, foto["cima"], p["cima"], foto["baixo"], p["baixo"], p.get("estilo", "contorno"))]
            elif m == "stories": ims = artes.stories(marca, p, foto["foto"])
            elif m == "texto": (pasta / "texto.txt").write_text(p["texto"], encoding="utf-8"); p["arquivos"] = ["texto.txt"]
            if ims:
                p["arquivos"] = [f"{i:02d}.png" for i in range(1, len(ims) + 1)]
                for a, im in zip(p["arquivos"], ims): im.save(pasta / a)
            feito.touch(); p["pasta"] = str(pasta.relative_to(proj)); p.pop("erro", None)
        except (RuntimeError, artes.NaoCabe, ValueError) as x:
            p["erro"] = str(x); log(f"  problema em {p['id']}: {x}")
    (proj / "pecas").mkdir(exist_ok=True); vivas = {pasta_peca(proj, p).name for p in lista}
    for v in (proj / "pecas").iterdir():
        if v.is_dir() and v.name not in vivas: shutil.rmtree(v)

def folha(proj, p):
    """Uma imagem para conferir a peça: 4 momentos do corte, ou todas as páginas."""
    pasta = proj / p["pasta"]; ims = []
    if p["modelo"] in CORTES:
        dur = p["video"]["duracao_s"]; tmp = proj / "trabalho" / "folhas" / "_q.png"; tmp.parent.mkdir(parents=True, exist_ok=True)
        for t in (.6, dur * .3, dur * .65, max(0, dur - .7)):
            rodar_ffmpeg(["-ss", f"{t:.2f}", "-i", pasta / "corte.mp4", "-frames:v", 1, "-vf", PARA_FOTO, tmp])
            if tmp.exists(): ims.append(Image.open(tmp).convert("RGB").resize((486, 864), Image.LANCZOS)); tmp.unlink()
    elif p["modelo"] == "texto": ims = [Image.new("RGB", (540, 675), "white")]; d = ImageDraw.Draw(ims[0]); ls, lh, _ = artes.caber_rico(p["texto"], 480, 640, 34, 20); artes.pintar_rico(d, ls, lh, 30, 16, (20, 20, 20))
    elif p["modelo"] == "stories": ims = [Image.open(pasta / a).convert("RGB").resize((486, 864), Image.LANCZOS) for a in p["arquivos"]]
    else: ims = [Image.open(pasta / a).convert("RGB").resize((540, 675), Image.LANCZOS) for a in p["arquivos"]]
    por = 5 if p["modelo"] == "stories" else 4; w, h = ims[0].size; f = Image.new("RGB", (min(por, len(ims)) * (w + 8), ((len(ims) + por - 1) // por) * (h + 8)), (128, 128, 128))
    for i, im in enumerate(ims): f.paste(im, ((i % por) * (w + 8), (i // por) * (h + 8)))
    arq = proj / "trabalho" / "folhas" / f"peca-{p['id']}.jpg"; arq.parent.mkdir(parents=True, exist_ok=True); f.save(arq, quality=86); return arq

def revisar(proj, marca, cfg, mapa, frases, rodada, so=None):
    feitas = mapa.setdefault("revisoes_feitas", {})  # retomando no meio: não aplica a mesma revisão duas vezes
    if str(rodada) in feitas: return feitas[str(rodada)]
    alvo = [p for p in ativas(mapa) if not p.get("erro") and (so is None or p["id"] in so)]; resp = {}
    for i in range(0, len(alvo), 10):
        lote = alvo[i:i + 10]; ids = {p["id"] for p in lote}; valida = lambda d, ids=ids: [f"falta a revisão de {x}" for x in sorted(ids - set(d["pecas"]))]
        resp.update(perguntar(proj, f"4-revisao-r{rodada}-{i // 10 + 1}", prompt("revisor", marca, "## Peças\n" + _lista(lote, mapa, frases)), cfg, valida, [(p["id"], folha(proj, p)) for p in lote])["pecas"])
    for p in alvo:
        r = resp.get(p["id"], {}); p["revisao"] = "ok" if r.get("ok") else r.get("problema", "")
    mud, avisos = aplicar(mapa, frases, marca, resp)
    for a in avisos: log("  " + a)
    feitas[str(rodada)] = mud; return mud
