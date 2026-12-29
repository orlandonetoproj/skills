"""As etapas de julgamento: escolher trechos, escrever artes e legendas, escolher fotos, revisar e ajustar."""
import copy, json, re
from . import artes
from .ia import perguntar
from .transcrever import corrigir
from .util import RAIZ_MOTOR, apelido, log, ler_json, salvar_json
from .video import segmentos

CORTES = ("corte_faixa", "corte_barra")
FOTOS = {"stories": ["foto"], "foto_titulo": ["foto"], "print_duplo": ["cima", "baixo"]}
CAMPOS = {"corte_faixa": ["titulo"], "corte_barra": ["titulo"], "carrossel_tweet": ["paginas"], "carrossel_editorial": ["capa", "paginas"],
          "frase_duas_cores": ["preto", "destaque"], "foto_titulo": ["titulo"], "print_duplo": ["cima", "baixo"],
          "stories": ["abertura", "telas", "fecho"], "texto": ["texto"]}
NOMES = {"corte_faixa": "Corte com faixa", "corte_barra": "Corte com barra preta", "carrossel_tweet": "Carrossel tweet", "carrossel_editorial": "Carrossel editorial",
         "frase_duas_cores": "Frase em duas cores", "foto_titulo": "Foto com título", "print_duplo": "Print duplo", "stories": "Stories", "texto": "Texto"}
FORMATOS = {"video": CORTES, "carrossel": ("carrossel_tweet", "carrossel_editorial"), "estatico": ("frase_duas_cores", "foto_titulo", "print_duplo"), "stories": ("stories",), "texto": ("texto",)}
FORMATO = {m: f for f, ms in FORMATOS.items() for m in ms}
SEM_LEGENDA = ("stories", "texto")  # story não tem legenda; no texto, o próprio post é a legenda

def prompt(nome, marca, *partes):
    return "\n\n".join([(RAIZ_MOTOR / "prompts" / f"{nome}.md").read_text(encoding="utf-8"), "---", (marca.pasta / "perfil.md").read_text(encoding="utf-8"), "---", *partes])

def fala(frases, tr):
    segs, dur = segmentos(frases, tr); return " […] ".join(" ".join(w["p"] for w in s["ps"]) for s in segs), dur

def _textos(p):
    out = [str(p.get(k, "")) for k in ("titulo", "preto", "destaque", "cima", "baixo", "abertura", "fecho", "texto") if p.get(k)]
    if isinstance(p.get("capa"), dict): out += [p["capa"].get("linha", ""), p["capa"].get("palavra", "")]
    for x in p.get("paginas", []) + p.get("telas", []): out += [x] if isinstance(x, str) else [x.get("titulo", ""), x.get("texto", "")]
    return out

EXTENSO = {"uma": "1", "um": "1", "dois": "2", "duas": "2", "três": "3", "quatro": "4", "cinco": "5", "seis": "6", "sete": "7", "oito": "8", "nove": "9", "dez": "10", "doze": "12", "quinze": "15", "vinte": "20", "trinta": "30", "sessenta": "60", "noventa": "90", "cem": "100", "mil": "1000"}
def numeros(t):
    t = re.sub(r"(?<=\d)[.](?=\d{3})", "", t.lower()); n = set(re.findall(r"\d+", t)); n |= {v for k, v in EXTENSO.items() if re.search(rf"\b{k}\b", t)}
    n |= {str(int(a) * 1000) for a in re.findall(r"(\d+) mil\b", t)}; return n

def testar_arte(marca, p):
    """Monta os textos sem foto, só para saber se cabem."""
    m = p["modelo"]
    if m == "corte_faixa": artes.faixa(marca, p["titulo"])
    elif m == "corte_barra": artes.titulo_barra(p["titulo"], 1080, 440)
    elif m == "carrossel_tweet":
        for i, t in enumerate(p["paginas"]): artes.caber_rico(f"**{t}**" if i == 0 and "**" not in t else t, artes.W - 2 * artes.M, 330 if i == 0 and p.get("capa_com_foto") else 800, 86 if i == 0 else 70, 42)
    elif m == "carrossel_editorial":
        artes.capa_editorial(marca, p["capa"]["linha"], p["capa"]["palavra"], 1, 2)
        for x in p["paginas"]: artes.pagina_editorial(marca, x["titulo"], x.get("texto", ""), 2, 3, 1 if p.get("numerado") else None)
    elif m == "frase_duas_cores": artes.frase_duas_cores(marca, p["preto"], p["destaque"])
    elif m == "foto_titulo": artes.caber(artes.alta(p["titulo"]), "Titulo", artes.W - 140, 440, 118, 70, 1.2, 4)
    elif m == "stories":
        artes.caber(artes.alta(p["abertura"]), "Titulo", artes.SW - 150, 420, 116, 70, 1.24, 4); artes.story_fecho(marca, p["fecho"])
        for x in p["telas"]: artes.story_miolo(marca, x["titulo"], x["texto"], "claro")
    elif m == "print_duplo":
        for k in ("cima", "baixo"): artes.caber(p[k], "Inter-Bold", artes.W - 150, 190, 58, 40, 1.3, 3)

def erros_da_peca(p, trechos, frases, marca):
    e, i = [], p.get("id", "?")
    if p.get("modelo") not in CAMPOS: return [f"{i}: modelo “{p.get('modelo')}” não existe"]
    if p.get("trecho") not in trechos: return [f"{i}: trecho “{p.get('trecho')}” não existe"]
    falta = [c for c in CAMPOS[p["modelo"]] if not p.get(c)]
    if falta: return [f"{i}: faltam os campos {', '.join(falta)}"]
    n = len(p.get("paginas", []))
    if p["modelo"] == "carrossel_tweet" and not 3 <= n <= 8: e.append(f"{i}: carrossel_tweet precisa de 4 a 7 páginas")
    if p["modelo"] == "carrossel_editorial" and not 2 <= n <= 8: e.append(f"{i}: carrossel_editorial precisa de 3 a 6 páginas")
    if p["modelo"] == "stories" and not 1 <= len(p["telas"]) <= 4: e.append(f"{i}: stories precisa de 2 ou 3 telas no meio")
    if p["modelo"] == "texto" and not 80 <= len(p["texto"]) <= 490: e.append(f"{i}: texto com {len(p['texto'])} letras; tem que ter entre 150 e 480")
    if p["modelo"] == "texto" and ("#" in p["texto"] or "**" in p["texto"]): e.append(f"{i}: tire hashtags e asteriscos do texto")
    try: testar_arte(marca, p)
    except artes.NaoCabe as x: e.append(f"{i}: {x} Encurte.")
    except (KeyError, TypeError, AttributeError) as x: e.append(f"{i}: formato errado em {x}")
    if p["modelo"] == "carrossel_editorial" and not p.get("numerado") or p["modelo"] != "carrossel_editorial":
        tr = trechos[p["trecho"]]; dito = numeros(" ".join(f["texto"] for f in frases[max(0, tr["frase_inicio"] - 3):tr["frase_fim"] + 4]))
        novos = {x for t in _textos(p) for x in re.findall(r"\d+", re.sub(r"(?<=\d)[.](?=\d{3})", "", re.sub(r"^\W*\d+[.)]\s", "", t)))} - dito
        if novos: e.append(f"{i}: o número {', '.join(sorted(novos))} não foi dito nesse trecho")
    return e

def erros_do_trecho(t, frases):
    try:
        if not 0 <= t["frase_inicio"] <= t["frase_fim"] < len(frases): return [f"{t['id']}: frases fora do intervalo 0 a {len(frases) - 1}"]
        _, dur = segmentos(frases, t)
    except (KeyError, TypeError) as x: return [f"{t.get('id', '?')}: falta {x}"]
    except (ValueError, IndexError) as x: return [f"{t.get('id', '?')}: {x}"]
    return [] if 12 <= dur <= 100 else [f"{t['id']}: ficou com {dur:.0f} s; tem que ficar entre 20 e 90"]

def corrigir_frases(frases, correcoes):
    """Aplica as correções que o editor fez na transcrição, sem mudar a numeração."""
    for f in frases:
        novo = corrigir(f["palavras"], correcoes)
        if len(novo) != len(f["palavras"]) or any(a["p"] != b["p"] for a, b in zip(novo, f["palavras"])): f["palavras"] = novo; f["texto"] = " ".join(w["p"] for w in novo)
    return frases

def _validar_mapa(d, frases, marca):
    frases = corrigir_frases(copy.deepcopy(frases), d.get("correcoes", [])); e = []; tr = {t.get("id"): t for t in d["trechos"]}
    if not d["trechos"]: return ["faltam os trechos"]
    d.setdefault("pecas", [])
    for t in d["trechos"]: e += erros_do_trecho(t, frases)
    if e: return e
    ids = [p.get("id") for p in d["pecas"]]
    if len(set(ids)) != len(ids): e.append("há peças com id repetido")
    for p in d["pecas"]: e += erros_da_peca(p, tr, frases, marca)
    for t in d["trechos"]:
        if not t.get("sem_corte") and not any(p.get("trecho") == t["id"] and p.get("modelo") in CORTES for p in d["pecas"]): e.append(f"{t['id']}: falta o corte (ou explique em sem_corte)")
    return e

def editar(proj, marca, cfg, trans, info):
    frases = trans["frases"]; lin = "\n".join(f"[{f['id']}] ({int(f['inicio_s'] // 60)}:{int(f['inicio_s'] % 60):02d}) {f['texto']}" for f in frases)
    mins = info["duracao_s"] / 60; meta = "Não há limite: aproveite todos os assuntos que se sustentam sozinhos."
    forma = "horizontal" if info["largura"] > info["altura"] else "vertical"
    ped = prompt("editor", marca, f"## Este vídeo\nFormato {forma}, {mins:.0f} minutos. {meta}", "## Transcrição\n" + lin)
    d = perguntar(proj, "1-editor", ped, cfg, lambda d: _validar_mapa(d, frases, marca)); corrigir_frases(frases, d.get("correcoes", [])); tr = {t["id"]: t for t in d["trechos"]}
    for t in d["trechos"]:
        t["assunto"] = t.get("tema") or t["id"]; t["tema"] = apelido(t["assunto"]); n = t.get("notas", {}); t["nota"] = round((2 * n.get("gancho", 7) + 2 * n.get("autonomia", 7) + n.get("pico", 7) + n.get("conclusao", 7)) / 6, 1)
    d["info"] = info; vestir(d, d["pecas"]); return d

def vestir(mapa, novas):
    """Dá nome, versão e alterna cores e estilos, para o lote não ficar todo igual."""
    tr = {t["id"]: t for t in mapa["trechos"]}; velhas = [p for p in mapa["pecas"] if all(p is not n for n in novas)]; q = lambda m: sum(p["modelo"] == m for p in velhas)
    n = {m: q(m) for m in ("print_duplo", "carrossel_tweet", "stories")}
    for p in novas:
        m = p["modelo"]; p["tema"] = tr[p["trecho"]].get("tema", p["trecho"]); p.setdefault("versao", 1)
        if m == "print_duplo": p.setdefault("estilo", artes.ESTILOS_PRINT[n[m] % 3])
        if m == "carrossel_tweet": p.setdefault("escuro", n[m] % 2 == 0)
        if m == "stories": p.setdefault("tema_cor", artes.TEMAS_STORY[n[m] % 3])
        if m in n: n[m] += 1

def faltando(mapa):
    """Todo assunto rende todos os formatos. Devolve o que ainda falta em cada um."""
    tem = {(p["trecho"].split("@")[0], FORMATO[p["modelo"]]) for p in mapa["pecas"]}
    return {t["id"]: f for t in mapa["trechos"] if "@" not in t["id"] and (f := [f for f in FORMATOS if f != "video" and (t["id"], f) not in tem])}

def desdobrar(proj, marca, cfg, mapa, frases, grava):
    """Transforma cada assunto em carrossel, estático, stories e texto. Devolve os ids das peças novas."""
    falta = faltando(mapa); tr = {t["id"]: t for t in mapa["trechos"]}; ids = list(falta)
    for i in range(0, len(ids), 5):
        lote = ids[i:i + 5]; txt = []
        for t in lote:
            ja = [json.dumps({k: v for k, v in p.items() if k in ("modelo", *sum(CAMPOS.values(), []))}, ensure_ascii=False) for p in mapa["pecas"] if p["trecho"].split("@")[0] == t]; a = tr[t]
            ctx = " ".join(f["texto"] for f in frases[max(0, a["frase_inicio"] - 2):a["frase_fim"] + 3])
            txt.append(f"### {t}: {a.get('assunto', a['tema'])}\nFazer: {', '.join(falta[t])}\nJá existe: {' '.join(ja) or 'nada'}\nIdeia: {a.get('ideia', '')}\nDito no corte: {fala(frases, a)[0]}\nDito em volta (só para contexto): {ctx}")
        def ok(d, lote=lote):
            e = []
            for t in lote:
                for f in falta[t]:
                    n = sum(p.get("trecho") == t and FORMATO.get(p.get("modelo")) == f for p in d["pecas"])
                    if n != 1: e.append(f"{t}: precisa de exatamente 1 peça de {f}, veio {n}")
            for k, p in enumerate(d["pecas"]): e += erros_da_peca({**p, "id": f"peça {k + 1} ({p.get('trecho')}, {p.get('modelo')})"}, tr, frases, marca)
            return e
        d = perguntar(proj, f"1b-formatos-{lote[0]}", prompt("desdobrar", marca, "## Assuntos\n" + "\n\n".join(txt)), cfg, ok)
        novas = [p for p in d["pecas"] if p["trecho"] in lote and FORMATO[p["modelo"]] in falta[p["trecho"]]]; n = max([int(p["id"][1:]) for p in mapa["pecas"]] or [0])
        for k, p in enumerate(novas, 1): p["id"] = f"p{n + k:02d}"; p.pop("versao", None)
        mapa["pecas"] += novas; vestir(mapa, novas); mapa.setdefault("leva", {"n": mapa.get("levas", 0) + 1, "ids": []})["ids"] += [p["id"] for p in novas]; grava()

def _lista(pecas, mapa, frases):
    tr = {t["id"]: t for t in mapa["trechos"]}; out = []
    for p in pecas:
        txt, dur = fala(frases, tr[p["trecho"]]); vis = {k: v for k, v in p.items() if k in ("id", "modelo", "trecho", "capa_com_foto", "numerado", *sum(CAMPOS.values(), []))}
        out.append(json.dumps(vis, ensure_ascii=False) + (f"\nDuração: {dur:.0f} s." if p["modelo"] in CORTES else "") + f"\nDito no vídeo: {txt}")
    return "\n\n".join(out)

def escrever_legendas(proj, marca, cfg, mapa, frases, grava):
    for p in mapa["pecas"]:
        if p["modelo"] == "texto": p.setdefault("legenda", p["texto"])
    abre = lambda t: " ".join(t.split()[:4]).lower()
    while faltam := [p for p in mapa["pecas"] if not p.get("legenda") and p["modelo"] not in SEM_LEGENDA and p.get("estado") != "descartada"][:15]:
        ids = {p["id"] for p in faltam}; usados = {abre(p["legenda"]): p["id"] for p in mapa["pecas"] if p.get("legenda")}
        def ok(d):
            L = d["legendas"]; e = [f"falta a legenda de {i}" for i in sorted(ids - set(L))]; ini = dict(usados)
            for i, t in L.items():
                if i not in ids: continue
                if not 120 <= len(t) <= 1900: e.append(f"{i}: legenda com {len(t)} letras")
                if "#" in t: e.append(f"{i}: tire as hashtags")
                if abre(t) in ini: e.append(f"{i} e {ini[abre(t)]} começam igual")
                ini[abre(t)] = i
            return e
        ja = "\n".join(f"- {p['legenda'].splitlines()[0]}" for p in mapa["pecas"] if p.get("legenda") and p["modelo"] != "texto")
        d = perguntar(proj, f"2-legendas-{faltam[0]['id']}", prompt("redator", marca, "## Aberturas já usadas (não repita)\n" + (ja or "nenhuma"), "## Peças\n" + _lista(faltam, mapa, frases)), cfg, ok)
        for p in faltam: p["legenda"] = d["legendas"][p["id"]].strip()
        grava()

def aplicar(mapa, frases, marca, respostas):
    """Aplica as mudanças pedidas pelo revisor ou por você. Mudança que quebra alguma regra é ignorada e avisada."""
    tr = {t["id"]: t for t in mapa["trechos"]}; mudaram, avisos = [], []
    for p in mapa["pecas"]:
        r = respostas.get(p["id"])
        if not r or r.get("ok"): continue
        novo = {**p, **{k: v for k, v in (r.get("mudar") or {}).items() if k not in ("id", "trecho", "tema", "versao")}}; erros, tn = [], None
        if r.get("mudar_trecho"):
            tn = {**tr[p["trecho"]], **{k: v for k, v in r["mudar_trecho"].items() if k in ("frase_inicio", "frase_fim", "comeca_em", "termina_em", "remover_frases", "remover_textos")}, "id": f"{p['trecho'].split('@')[0]}@{p['id']}"}
            erros += erros_do_trecho(tn, frases); novo["trecho"] = tn["id"]
        erros += erros_da_peca(novo, {**tr, **({tn["id"]: tn} if tn else {})}, frases, marca)
        if erros: avisos.append(f"{p['id']}: ajuste não aplicado ({'; '.join(erros)})"); p["aviso"] = avisos[-1]; continue
        if tn:
            mapa["trechos"] = [t for t in mapa["trechos"] if t["id"] != tn["id"]] + [tn]; tr[tn["id"]] = tn
        so_legenda = bool(r.get("legenda")) and not (r.get("mudar") or r.get("mudar_trecho") or r.get("trocar_foto"))
        if r.get("trocar_foto"): novo["fotos_ruins"] = list(set(p.get("fotos_ruins", [])) | {t if isinstance(t, str) else round(t, 3) for t in (p.get("fotos") or {}).values()}); novo.pop("fotos", None)
        if novo["modelo"] == "texto":  # no texto, arte e legenda são a mesma coisa
            if (r.get("mudar") or {}).get("texto"): novo["legenda"] = novo["texto"]
            elif r.get("legenda"): novo["texto"] = r["legenda"].strip()
        if r.get("legenda"): novo["legenda"] = r["legenda"].strip()
        if r.get("descartar"): novo["estado"] = "descartada"; novo["motivo"] = r.get("problema", "")
        novo.pop("aviso", None); p.clear(); p.update(novo)
        if not so_legenda: p["versao"] = p.get("versao", 1) + 1
        mudaram.append(p["id"])
    return mudaram, avisos
