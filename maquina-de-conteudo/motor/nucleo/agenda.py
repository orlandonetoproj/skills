"""Calendário: espalha as peças em dias e horários. O mesmo assunto volta dias depois, em outro formato; área e formato se alternam."""
import random
from datetime import date, datetime, timedelta
from .util import RAIZ, ler_json, salvar_json

FEED = {1: "19:00", 2: "12:00 19:00", 3: "07:30 13:30 19:00", 4: "07:30 11:00 16:00 20:00", 6: "07:30 10:00 13:30 16:00 19:00 21:00", 8: "07:00 09:00 11:00 13:30 15:30 17:15 19:00 21:00",
        12: "07:00 08:15 09:30 10:45 13:00 14:15 15:30 16:45 19:00 20:00 21:00 22:00"}
STORIES = {1: "08:40", 2: "08:40", 3: "08:40", 4: "08:40", 6: "08:40 18:15", 8: "08:40 18:15", 12: "07:40 12:30 17:40 20:30"}
TEXTO = {1: "11:40", 2: "09:40", 3: "11:40", 4: "17:30", 6: "11:40 17:30", 8: "11:40 18:20", 12: "10:15 12:15 18:15 21:30"}
LONGO = {r: "18:30" for r in FEED}  # um vídeo longo por semana
REDES_V = 2
REDES = {"video": ["instagram_reels", "facebook_reels", "tiktok", "youtube", "linkedin"], "carrossel": ["instagram", "facebook", "tiktok", "linkedin"], "estatico": ["instagram", "facebook", "linkedin"], "stories": ["instagram_stories", "facebook_stories"], "texto": ["facebook", "linkedin"], "longo": ["youtube_longo"]}
MAIS = {"video": [], "carrossel": [], "estatico": ["tiktok"], "stories": [], "texto": ["twitter"], "longo": ["facebook"]}
NOMES = {"instagram": "Instagram", "instagram_reels": "Reels", "instagram_stories": "Stories", "facebook": "Facebook", "facebook_reels": "Reels do Facebook", "facebook_stories": "Stories do Facebook", "tiktok": "TikTok", "youtube": "YouTube Shorts", "youtube_longo": "YouTube", "linkedin": "LinkedIn", "twitter": "X"}
FMT = "%Y-%m-%dT%H:%M"
tipo = lambda p: p["formato"] if p["formato"] in ("stories", "texto", "longo") else "feed"

def arquivo(marca): return RAIZ / "agenda" / f"{marca}.json"
def ler(marca):
    a = arquivo(marca)
    if a.exists(): return ler_json(a)
    h = date.today(); return {"inicio": str(h + timedelta(days=7 - h.weekday())), "ritmo": 2, "itens": {}, "fora": [], "redes_v": REDES_V}
def salvar(marca, ag): arquivo(marca).parent.mkdir(exist_ok=True); salvar_json(arquivo(marca), ag)

def area(marca, assunto, ideia):
    """Família do assunto (apostas, BPC, plano...), para não vir duas seguidas."""
    areas = marca.get("areas") or []
    for t in (assunto.lower(), ideia.lower()):
        for nome, pistas in areas:
            if any(x in t for x in pistas): return nome
    return areas[-1][0] if areas else "Geral"

def preso(i): return bool(i.get("fixo") or i.get("estado"))

def planejar(ag, pecas, agora=None, poucas=False):
    """pecas: {chave: {assunto_id, area, formato, modelo, roupa}}. Só mexe no que não foi fixado nem confirmado."""
    agora = agora or datetime.now(); itens = ag["itens"]; r = ag["ritmo"]
    guarda = poucas and sum(k not in itens and k not in ag["fora"] for k in pecas) <= 5  # entrou pouca coisa: não embaralha o que ele já viu
    presas = {k: i for k, i in itens.items() if k in pecas and (preso(i) or guarda)}; livres = [k for k in pecas if k not in presas and k not in ag["fora"]]
    novo = {}; base = [(datetime.strptime(i["quando"], FMT), pecas[k]) for k, i in presas.items()]
    for tp, grade in (("feed", FEED), ("stories", STORIES), ("texto", TEXTO), ("longo", LONGO)):
        meus = sorted(k for k in livres if tipo(pecas[k]) == tp); ocup = [q for q, p in base if tipo(p) == tp]; slots = []; d = date.fromisoformat(ag["inicio"]) + timedelta(days=tp == "longo")
        while len(slots) < len(meus):
            for h in grade[r].split():
                q = datetime.strptime(f"{d}T{h}", FMT)
                if q > agora + timedelta(minutes=20) and not any(abs((q - o).total_seconds()) < 1500 for o in ocup): slots.append(q)
            d += timedelta(days=7 if tp == "longo" else 1)
        fixos = sorted(base, key=lambda x: x[0]); slots = slots[:len(meus)]; melhor = None
        for semente in range(60 if meus else 0):
            sorte = random.Random(semente); resta = list(meus); hist = []; total = 0; saida = {}
            for q in slots:
                n = {}; na = {}
                for k in resta: n[pecas[k]["assunto_id"]] = n.get(pecas[k]["assunto_id"], 0) + 1; na[pecas[k]["area"]] = na.get(pecas[k]["area"], 0) + 1
                perto = [(abs((q - o).total_seconds()) / 86400, p) for o, p in hist + fixos]; ant = [p for o, p in hist[-2:]][::-1]; op = []
                for k in resta:
                    p = pecas[k]; g = min([dd for dd, x in perto if x["assunto_id"] == p["assunto_id"]], default=99); c = 100 if g < 1 else 40 if g < 2 else 10 if g < 2.9 else 0
                    for j, x in enumerate(ant):
                        if x["area"] == p["area"]: c += (16, 4)[j]
                        if tp == "feed" and x["formato"] == p["formato"]: c += (10, 2)[j]
                        if x.get("roupa") and x.get("roupa") == p.get("roupa"): c += (5, 1)[j]
                    op.append((c - 4 * n[p["assunto_id"]] - 14 * na[p["area"]] / len(resta) + sorte.random() * 3, c, k))
                _, c, k = min(op); total += c; saida[k] = q; resta.remove(k); hist.append((q, pecas[k]))
            if melhor is None or total < melhor[0]: melhor = (total, saida, hist)
        if melhor: novo.update(melhor[1]); base += melhor[2]
    for k in list(itens):
        if k not in pecas and itens[k].get("estado") != "enviado": del itens[k]
    for k, q in novo.items(): itens[k] = {"redes": itens.get(k, {}).get("redes") or list(REDES[pecas[k]["formato"]]), "quando": q.strftime(FMT), "fixo": False, "estado": ""}
    ag["conjunto"] = sorted(pecas); return ag

def confirmar(ag, pecas, agora=None):
    agora = agora or datetime.now(); ok, problemas = [], []
    for k, i in ag["itens"].items():
        p = pecas.get(k)
        if not p or i.get("estado") or p["estado"] != "aprovada": continue
        if datetime.strptime(i["quando"], FMT) < agora + timedelta(minutes=15): problemas.append(f"{p['assunto']}: o horário já passou"); continue
        if not i["redes"]: problemas.append(f"{p['assunto']}: escolha ao menos uma rede"); continue
        ok.append(k)
    if not problemas:
        for k in ok: ag["itens"][k]["estado"] = "confirmado"
    return ok, problemas
