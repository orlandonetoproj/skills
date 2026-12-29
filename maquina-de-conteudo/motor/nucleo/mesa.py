"""O que a IA da conversa usa no lugar do painel: criar a marca, mostrar, aprovar, pedir mudança e montar a agenda."""
import base64, csv, html, io, re, shutil
from pathlib import Path
from PIL import Image, ImageDraw
from . import artes
from .util import MARCAS, RAIZ, apelido, ler_json, log, salvar_json

CINZA = (128, 128, 128)

# ---------- marca ----------
def _iniciais(nome, fundo, sobre, destino):
    im = Image.new("RGB", (600, 600), fundo); d = ImageDraw.Draw(im); t = "".join(p[0] for p in [x for x in re.findall(r"\w+", nome) if len(x) > 2 or x[0].isupper()][:2]).upper(); f = artes.F("Inter-Bold", 240); c = d.textbbox((0, 0), t, font=f)
    d.text(((600 - c[0] - c[2]) / 2, (600 - c[1] - c[3]) / 2), t, font=f, fill=sobre); im.save(destino)

def _perfil(d):
    p = d["perfil"]; lista = lambda v: "\n".join(f"- {x}" for x in v) if isinstance(v, list) else str(v)
    partes = [("Quem fala.", "quem_fala"), ("Com quem fala.", "com_quem"), ("A pergunta na cabeça dessa pessoa.", "pergunta"), ("Tom.", "tom"), ("Palavras.", "palavras"), ("Ponte com o negócio.", "ponte"), ("Chamadas que podem ser usadas.", "chamadas"), ("Não fazer.", "nao_fazer")]
    return f"# Perfil da marca: {d['nome']}\n\n" + "\n\n".join(f"**{t}** " + ("\n" if isinstance(p[k], list) else "") + lista(p[k]) for t, k in partes if p.get(k)) + "\n"

def criar_marca(arq):
    d = ler_json(arq); erros = [f"falta {c}" for c in ("nome", "arroba", "cores", "perfil") if not d.get(c)]
    for k in ("destaque",): erros += [] if re.fullmatch(r"#?[0-9a-fA-F]{6}", str((d.get("cores") or {}).get(k, ""))) else [f"cores.{k} precisa ser uma cor como #1238E0"]
    erros += [f"perfil sem {k}" for k in ("quem_fala", "com_quem", "tom", "chamadas", "nao_fazer") if not (d.get("perfil") or {}).get(k)]
    if d.get("letra") and d["letra"] not in artes.LETRAS: erros.append("letra precisa ser uma destas: " + ", ".join(artes.LETRAS))
    foto = Path(d["foto"]).expanduser() if d.get("foto") else None
    if foto and not foto.exists(): erros.append(f"não achei a foto {foto}")
    if erros: raise SystemExit("A marca não foi criada:\n- " + "\n- ".join(erros))
    nome = apelido(d.get("id") or d["nome"]); pasta = MARCAS / nome; (pasta / "fotos").mkdir(parents=True, exist_ok=True)
    cores = {"destaque": d["cores"]["destaque"], "legenda_chave": d["cores"].get("legenda_chave") or d["cores"]["destaque"], "fundo_editorial": d["cores"].get("fundo_editorial") or "#EFEDE8"}
    cores = {k: v if v.startswith("#") else "#" + v for k, v in cores.items()}; arroba = "@" + d["arroba"].lstrip("@")
    if foto: Image.open(foto).convert("RGB").save(pasta / "perfil.png")
    elif not (pasta / "perfil.png").exists():
        c = artes.cor(cores["destaque"]); _iniciais(d["nome"], c, artes.BRANCO if artes.contraste(artes.BRANCO, c) >= 2.9 else artes.PRETO, pasta / "perfil.png")
    for f in d.get("fotos", []):
        for x in (sorted(Path(f).expanduser().iterdir()) if Path(f).expanduser().is_dir() else [Path(f).expanduser()]):
            if x.suffix.lower() in (".jpg", ".jpeg", ".png"): shutil.copy2(x, pasta / "fotos" / f"{apelido(x.stem)}{x.suffix.lower()}")
    salvar_json(pasta / "marca.json", {"id": nome, "nome": d["nome"], "arroba": arroba, "assinatura": d.get("assinatura", ""), "hashtag": d.get("hashtag", ""), "verificado": bool(d.get("verificado")), "foto_perfil": "perfil.png", "idioma": d.get("idioma", "pt"), "letra": d.get("letra", "impacto"), "cores": cores, "areas": d.get("areas", []), "termos": d.get("termos", []), "correcoes": d.get("correcoes", [])})
    (pasta / "perfil.md").write_text(d["perfil_md"] if d.get("perfil_md") else _perfil(d), encoding="utf-8")
    print(f"Marca “{nome}” pronta em {pasta}\nVeja como fica: maquina.py amostra {nome}")

# ---------- mostrar ----------
def _grade(ims, por, larg, vao=16):
    ims = [i.resize((larg, round(i.height * larg / i.width)), Image.LANCZOS) for i in ims]; lins = [ims[i:i + por] for i in range(0, len(ims), por)]
    f = Image.new("RGB", (por * larg + (por + 1) * vao, sum(max(i.height for i in l) + vao for l in lins) + vao), CINZA); y = vao
    for l in lins:
        for k, i in enumerate(l): f.paste(i, (vao + k * (larg + vao), y))
        y += max(i.height for i in l) + vao
    return f

def amostra(marca):
    """Todos os modelos com texto de exemplo, para a pessoa aprovar a cara antes de gastar tempo com o vídeo."""
    import cv2
    from .rosto import medir
    en = marca.d.get("idioma") == "en"; T = (lambda a, b: b if en else a)
    p1 = T("Este é o **gancho** do carrossel: a frase que faz a pessoa parar.", "This is the **hook**: the line that makes people stop."); p2 = T("Aqui vem a explicação, com o que importa em **negrito** e uma ideia por página.", "Here comes the explanation, with what matters in **bold** and one idea per page.")
    ims = [artes.pagina_tweet(marca, p1, 1, 4, True), artes.pagina_tweet(marca, p2, 2, 4, False), artes.capa_editorial(marca, T("O erro que mais custa", "The mistake that costs"), T("caro", "most"), 1, 4), artes.pagina_editorial(marca, T("Um passo por vez", "One step at a time"), T("Lista e passo a passo saem assim, com **número** e texto curto.", "Lists and how-tos look like this, with a **number** and short text."), 2, 4, 1),
           artes.frase_duas_cores(marca, T("Você não precisa de mais ideias.", "You don’t need more ideas."), T("Precisa terminar a primeira.", "You need to finish the first one."))]
    rosto = None
    for f in [*(marca.pasta / "fotos").glob("*.[jp][pn]*g"), marca.pasta / marca.d["foto_perfil"]]:
        img = cv2.imread(str(f)); r = medir(img) if img is not None else None
        if r and min(img.shape[:2]) >= 500: rosto = (Image.open(f).convert("RGB"), r); break
    st = []
    if rosto:
        ims += [artes.foto_titulo(marca, T("Uma afirmação forte com o rosto", "A strong claim with the face"), rosto), artes.print_duplo(marca, rosto, T("A pergunta que todo mundo faz", "The question everyone asks"), rosto, T("E a resposta em uma frase", "And the answer in one line"), "cor")]; st = [artes.story_abertura(marca, T("Isso já aconteceu com você?", "Has this happened to you?"), rosto)]
    st += [artes.story_miolo(marca, T("Conversa rápida", "Quick chat"), T("Stories falam com quem já segue, em poucas telas.", "Stories talk to people who already follow you, in a few screens."), "claro"), artes.story_fecho(marca, T("Me responde aqui: qual foi a sua vez?", "Reply here: what was yours?"))]
    corte = Image.new("RGB", (1080, 1920), (52, 58, 70))
    if rosto: corte = artes.enquadrar(rosto[0], rosto[1], 1080, 1920, .15, .5, .36)[0]
    fx = artes.faixa(marca, T("Título do corte nos primeiros segundos", "The clip title in the first seconds")); lg = artes.legenda([artes.alta(x) for x in T(["legenda", "palavra", "forte"], ["captions", "strong", "word"])], artes.alta(T("palavra", "strong")), marca.chave); corte.paste(fx, (0, 1330), fx); corte.paste(lg, (0, 1120), lg); st.insert(0, corte)
    destino = MARCAS / marca.pasta.name / "amostra.jpg"; a, b = _grade(ims, 4, 420), _grade(st, 4, 420); f = Image.new("RGB", (a.width, a.height + b.height), CINZA); f.paste(a, (0, 0)); f.paste(b, (0, a.height)); f.save(destino, quality=88)
    print(f"Amostra em {destino}" + ("" if rosto else "\nSem foto com rosto grande: os modelos com foto não aparecem aqui, mas saem do vídeo."))

def folha(proj, marca):
    """Folhas para conferir (e mostrar) e uma galeria.html que abre em qualquer lugar."""
    from .editor import FORMATO, FORMATOS, NOMES
    from .producao import ativas, folha as uma
    m = ler_json(proj / "mapa.json"); dec = ler_json(proj / "decisoes.json") if (proj / "decisoes.json").exists() else {}; saida = proj / "conferencia"; shutil.rmtree(saida, ignore_errors=True); saida.mkdir(); tr = {t["id"]: t for t in m["trechos"]}; ordem = list(FORMATOS); blocos = {}
    pecas = sorted((p for p in ativas(m) if p.get("arquivos") and not p.get("erro")), key=lambda p: (tr[p["trecho"].split("@")[0]]["frase_inicio"], ordem.index(FORMATO[p["modelo"]])))
    for p in pecas:
        a = p["trecho"].split("@")[0]; im = Image.open(uma(proj, p)).convert("RGB"); b = io.BytesIO(); w = min(im.width, 1500); im.resize((w, round(im.height * w / im.width)), Image.LANCZOS).save(b, "JPEG", quality=78); blocos.setdefault(a, []).append((p, im, base64.b64encode(b.getvalue()).decode()))
    for n, (a, l) in enumerate(blocos.items(), 1):
        larg = 1500; ims = [i.resize((round(i.width * 430 / i.height), 430), Image.LANCZOS) for _, i, _ in l]; lins, x = [[]], 0
        for (p, _, _), i in zip(l, ims):
            if x and x + i.width > larg: lins.append([]); x = 0
            lins[-1].append((p["id"], i)); x += i.width + 16
        f = Image.new("RGB", (larg, len(lins) * 480 + 16), (236, 238, 243)); d = ImageDraw.Draw(f); y = 8
        for lin in lins:
            x = 8
            for i, im in lin: d.text((x, y), i, font=artes.F("Inter-Bold", 26), fill=(20, 24, 34)); f.paste(im, (x, y + 36)); x += im.width + 16
            y += 480
        f.save(saida / f"{n:02d}-{tr[a]['tema'][:40]}.jpg", quality=85)
    e = html.escape; corpo = "".join(f"<section><h2>{e(tr[a].get('assunto', a))}</h2>" + "".join(f"<article><h3>{p['id']} <span>{e(NOMES[p['modelo']])}{' · ' + dec[p['id']]['estado'] if dec.get(p['id'], {}).get('estado') else ''}</span></h3><img alt='' src='data:image/jpeg;base64,{b}'>" + (f"<details><summary>Legenda</summary><p>{e(p.get('legenda', ''))}</p></details>" if p.get("legenda") and p["modelo"] != "texto" else "") + "</article>" for p, _, b in l) + "</section>" for a, l in blocos.items())
    (saida / "galeria.html").write_text(f"<!doctype html><html lang='{marca.d.get('idioma', 'pt')}'><meta charset='utf-8'><meta name='viewport' content='width=device-width,initial-scale=1'><title>{e(m.get('titulo_video') or proj.name)}</title><style>body{{margin:0;padding:32px 20px 80px;font:17px/1.5 system-ui,sans-serif;background:#eef0f4;color:#0b0e16}}main{{max-width:1100px;margin:auto}}h1{{font-size:34px;line-height:1.1}}h2{{margin:56px 0 0;font-size:26px}}h3{{margin:28px 0 8px;font-size:17px}}h3 span{{font-weight:400;color:#5b6374}}img{{max-width:100%;display:block;border-radius:6px}}p{{white-space:pre-line;max-width:65ch}}summary{{cursor:pointer;margin-top:8px}}</style><main><h1>{e(m.get('titulo_video') or proj.name)}</h1><p>{len(pecas)} peças, {len(blocos)} assuntos. Para mudar uma, diga o número dela e o que quer.</p>{corpo}</main></html>", encoding="utf-8")
    print(f"{len(pecas)} peças de {len(blocos)} assuntos em {saida}\nMostre galeria.html (ou as folhas .jpg) e espere a resposta da pessoa.")

# ---------- decidir ----------
def decidir(proj, quais, estado, nota=""):
    from .painel import decisoes, exportar, salvar_decisoes
    m = ler_json(proj / "mapa.json"); todas = {p["id"]: p for p in m["pecas"] if p.get("estado") != "descartada" and p.get("arquivos")}
    if (m.get("longo") or {}).get("pronto"): todas["longo"] = {**m["longo"], "id": "longo"}
    dec = decisoes(proj); ids = [i for i in re.split(r"[,\s]+", quais or "") if i] or [i for i in todas if dec.get(i, {}).get("estado") in (None, "")]; ruins = [i for i in ids if i not in todas]
    if ruins: raise SystemExit("Não existe: " + ", ".join(ruins) + ". Existem: " + ", ".join(todas))
    if estado == "ajustar" and (not quais or not nota.strip()): raise SystemExit('Diga a peça e o pedido: maquina.py pedir projeto p05 "título mais curto"')
    for i in ids: dec.setdefault(i, {}).update({"estado": estado, "nota": nota})
    salvar_decisoes(proj, dec)
    for i in ids: exportar(proj, todas[i], dec[i])
    n = sum(dec.get(i, {}).get("estado") == "aprovada" for i in todas); print(f"{n} de {len(todas)} aprovadas, em {proj / 'prontas'}" if estado == "aprovada" else f"Pedido anotado em {', '.join(ids)}. Agora rode: maquina.py ajustar {proj.name}")

def agendar(marca, ritmo=None, inicio=None):
    from . import agenda as ag
    from .painel import calendario, mexer
    a = ag.ler(marca); c = calendario(marca, mexer({"acao": "plano", "inicio": inicio or a["inicio"], "ritmo": ritmo or a["ritmo"]})); arq = RAIZ / "agenda" / f"{marca}.csv"; itens = [i for i in c["itens"] if i["peca"]["estado"] == "aprovada"]
    if not itens: raise SystemExit("Nenhuma peça aprovada ainda. Rode: maquina.py aprovar projeto")
    with open(arq, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f); w.writerow(["data", "hora", "redes", "assunto", "formato", "pasta", "legenda"])
        for i in itens:
            p = i["peca"]; pr = RAIZ / "projetos" / p["projeto"] / "prontas"; pasta = pr / "video-longo" if p["id"] == "longo" else next(iter(pr.glob(f"*-{p['id']}")), pr)
            w.writerow([i["quando"][:10], i["quando"][11:], ", ".join(ag.NOMES[r] for r in i["redes"]), p["assunto"], p["modelo"], str(pasta.relative_to(RAIZ)), p["legenda"]])
    print(f"{len(itens)} publicações de {itens[0]['quando'][:10]} a {itens[-1]['quando'][:10]}, em {arq}")
