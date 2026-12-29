"""Painel local: só abre neste computador (127.0.0.1)."""
import json, mimetypes, os, re, shutil, subprocess, sys, threading, time, urllib.parse, urllib.request, webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from . import agenda as ag
from .editor import FORMATO, FORMATOS, NOMES
from .util import MARCAS, RAIZ, RAIZ_MOTOR, ler_json, salvar_json

PROJETOS, ENTRADA = RAIZ / "projetos", RAIZ / "entrada"
trava, tarefas = threading.RLock(), {}

def decisoes(proj):
    p = proj / "decisoes.json"; return ler_json(p) if p.exists() else {}
def salvar_decisoes(proj, d): salvar_json(proj / "decisoes.json", d)

def ocupado(nome): t = tarefas.get(nome); return bool(t and t.poll() is None)

def disparar(nome, *args):
    with trava:
        if ocupado(nome): return False
        log = open(PROJETOS / "ultimo-registro.txt", "a", encoding="utf-8")
        tarefas[nome] = subprocess.Popen([sys.executable, str(RAIZ_MOTOR / "maquina.py"), *args], stdout=log, stderr=subprocess.STDOUT, cwd=str(RAIZ)); return True

def exportar(proj, p, d):
    if p["id"] == "longo":
        destino = proj / "prontas" / "video-longo"; shutil.rmtree(destino, ignore_errors=True)
        if d.get("estado") == "aprovada":
            destino.mkdir(parents=True); shutil.copy2(proj / "longo" / "video.mp4", destino / "video.mp4"); shutil.copy2(proj / "longo" / "capa.jpg", destino / "capa.jpg")
            (destino / "titulo.txt").write_text(p["titulo"], encoding="utf-8"); (destino / "descricao.txt").write_text(d.get("legenda") or p["legenda"], encoding="utf-8")
        return
    destino = proj / "prontas" / f"{p['tema']}-{p['modelo'].replace('_', '-')}-{p['id']}"; shutil.rmtree(destino, ignore_errors=True)
    if d.get("estado") == "aprovada" and p.get("pasta"):
        destino.mkdir(parents=True); leg = d.get("legenda") or p.get("legenda", "")
        if p["modelo"] == "texto": (destino / "texto.txt").write_text(leg, encoding="utf-8"); return
        for a in p["arquivos"] + (["capa.jpg"] if (proj / p["pasta"] / "capa.jpg").exists() else []): shutil.copy2(proj / p["pasta"] / a, destino / a)
        if leg: (destino / "legenda.txt").write_text(leg, encoding="utf-8")

def andamento(proj):
    a = proj / "trabalho" / "andamento.json"; return ler_json(a) if a.exists() else {"texto": "Na fila", "pct": 0}

def resumo():
    ps, usados = [], set()
    for f in sorted(PROJETOS.glob("*/projeto.json"), key=lambda f: -f.stat().st_mtime):
        proj, d = f.parent, ler_json(f); usados.add(d["origem"]); m = proj / "mapa.json"; dec = decisoes(proj); vivas = [p for p in ler_json(m)["pecas"] if p.get("estado") != "descartada" and p.get("arquivos")] if m.exists() else []
        ids = [p["id"] for p in vivas] + (["longo"] if m.exists() and (ler_json(m).get("longo") or {}).get("pronto") else [])
        rodando = ocupado(proj.name) or ocupado("rodar:" + d["origem"]); an = andamento(proj)
        capas = [f"/arquivo/{proj.name}/{urllib.parse.quote(p['pasta'])}/{'capa.jpg' if p['modelo'].startswith('corte') else p['arquivos'][0]}?v={p['versao']}" for f in ("video", "carrossel", "estatico", "stories") for p in [p for p in vivas if FORMATO[p["modelo"]] == f][:1]]
        ps.append({"titulo": ler_json(m).get("titulo_video") if m.exists() else "", "capas": capas, "decididas": sum(bool(dec.get(i, {}).get("estado")) for i in ids), "id": proj.name, "origem": d["origem"], "marca": d["marca"], "rodando": rodando, "andamento": an, "pronto": bool(m.exists() and ler_json(m).get("pronto")), "pecas": len(ids), "aprovadas": sum(dec.get(i, {}).get("estado") == "aprovada" for i in ids)})
    novos = [v.name for v in sorted(ENTRADA.iterdir()) if v.suffix.lower() in {".mp4", ".mov", ".m4v", ".mkv", ".webm"} and not v.name.startswith((".", "_")) and v.name not in usados]
    return {"projetos": ps, "novos": [{"nome": n, "rodando": ocupado("rodar:" + n)} for n in novos], "marcas": sorted(p.parent.name for p in (MARCAS).glob("*/marca.json"))}

def detalhe(proj):
    m, dec = ler_json(proj / "mapa.json"), decisoes(proj); tr = {t["id"]: t for t in m["trechos"]}; pecas = []; ordem = list(FORMATOS)
    base = lambda p: tr.get(p["trecho"].split("@")[0], tr[p["trecho"]])
    for p in m["pecas"]:
        if p.get("estado") == "descartada" or not p.get("arquivos"): continue
        d = dec.get(p["id"], {}); f = FORMATO[p["modelo"]]; raiz = f"/arquivo/{proj.name}/{urllib.parse.quote(p['pasta'])}"
        pecas.append({"id": p["id"], "modelo": NOMES[p["modelo"]], "formato": f, "trecho": base(p)["id"], "assunto": base(p).get("assunto", p["tema"]), "duracao": (p.get("video") or {}).get("duracao_s"),
                      "arquivos": [f"{raiz}/{a}?v={p['versao']}" for a in p["arquivos"]] if f != "texto" else [], "capa": f"{raiz}/capa.jpg?v={p['versao']}" if f == "video" else None,
                      "legenda": d.get("legenda") or p.get("legenda", ""), "estado": d.get("estado", ""), "nota_ajuste": d.get("nota", ""), "resposta": d.get("resposta", ""), "aviso": p.get("aviso") or p.get("erro") or ""})
    pecas.sort(key=lambda p: ordem.index(p["formato"])); L = m.get("longo") or {}
    if L.get("pronto"):
        d = dec.get("longo", {}); raiz = f"/arquivo/{proj.name}/longo"; v = f"?v={L['versao']}"
        pecas.insert(0, {"id": "longo", "modelo": "Vídeo longo", "formato": "longo", "trecho": "geral", "assunto": "Vídeo completo", "titulo": L["titulo"], "capitulos": [{"titulo": c["titulo"], "inicio_s": c["inicio_s"]} for c in L["capitulos"]], "duracao": L["duracao_s"], "arquivos": [f"{raiz}/video.mp4{v}"], "capa": f"{raiz}/capa.jpg{v}",
                         "legenda": d.get("legenda") or L["legenda"], "estado": d.get("estado", ""), "nota_ajuste": d.get("nota", ""), "resposta": d.get("resposta", ""), "aviso": m.get("erro_longo", "")})
    assuntos = [{"id": t["id"], "nome": t.get("assunto", t["tema"]), "ideia": t.get("ideia", "")} for t in sorted(m["trechos"], key=lambda t: t["frase_inicio"]) if "@" not in t["id"] and any(p["trecho"] == t["id"] for p in pecas)]
    if L.get("pronto"): assuntos.insert(0, {"id": "geral", "nome": "Vídeo completo", "ideia": "A gravação inteira, sem enrolação e com capítulos, para o YouTube."})
    fora = [{"assunto": x.get("assunto", ""), "motivo": x.get("motivo", "")} for x in m.get("descartados", [])] + [{"assunto": f"{NOMES[p['modelo']]}: {base(p).get('assunto', p['tema'])}", "motivo": p.get("motivo", "")} for p in m["pecas"] if p.get("estado") == "descartada"]
    mc = ler_json(MARCAS / ler_json(proj / "projeto.json")["marca"] / "marca.json")
    return {"marca": mc["id"], "perfil": {"nome": mc["nome"], "arroba": mc["arroba"], "foto": "/perfil/" + mc["id"]}, "id": proj.name, "titulo": m.get("titulo_video") or proj.name, "assuntos": assuntos, "pecas": pecas, "fora": fora, "rodando": ocupado(proj.name), "andamento": andamento(proj)}

class Painel(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    def log_message(self, *a): pass
    def resp(self, dados, cod=200, tipo="application/json; charset=utf-8"):
        c = dados if isinstance(dados, bytes) else json.dumps(dados, ensure_ascii=False).encode(); self.send_response(cod); self.send_header("Content-Type", tipo); self.send_header("Content-Length", str(len(c))); self.send_header("Cache-Control", "no-store"); self.end_headers(); self.wfile.write(c)
    def local(self): return (self.headers.get("Host") or "").split(":")[0] in ("127.0.0.1", "localhost")
    def projeto(self, nome):
        p = PROJETOS / nome
        if not re.fullmatch(r"[a-z0-9-]+", nome) or not (p / "projeto.json").exists(): raise KeyError("projeto não existe")
        return p
    def arquivo(self, base, rel):
        f = (base / rel).resolve()
        if base.resolve() not in f.parents or not f.is_file(): return self.resp({"erro": "não existe"}, 404)
        tam = f.stat().st_size; tipo = mimetypes.guess_type(f.name)[0] or "application/octet-stream"; ini, fim, cod = 0, tam - 1, 200; r = re.fullmatch(r"bytes=(\d*)-(\d*)", self.headers.get("Range", ""))
        if r and (r[1] or r[2]):  # o Safari só toca vídeo se o servidor aceitar pedaços
            if r[1]: ini = int(r[1]); fim = min(int(r[2]), tam - 1) if r[2] else tam - 1
            else: ini = max(0, tam - int(r[2]))
            cod = 206
            if ini >= tam: self.send_response(416); self.send_header("Content-Range", f"bytes */{tam}"); self.send_header("Content-Length", "0"); return self.end_headers()
        self.send_response(cod); self.send_header("Content-Type", tipo); self.send_header("Accept-Ranges", "bytes"); self.send_header("Content-Length", str(fim - ini + 1)); self.send_header("Cache-Control", "max-age=3600")
        if cod == 206: self.send_header("Content-Range", f"bytes {ini}-{fim}/{tam}")
        self.end_headers()
        with open(f, "rb") as h:
            h.seek(ini); falta = fim - ini + 1
            while falta > 0:
                b = h.read(min(1 << 18, falta))
                if not b: break
                self.wfile.write(b); falta -= len(b)
    def do_GET(self):
        try:
            if not self.local(): return self.resp({"erro": "proibido"}, 403)
            c = urllib.parse.unquote(urllib.parse.urlparse(self.path).path)
            if c == "/": return self.resp((RAIZ_MOTOR / "nucleo" / "painel.html").read_bytes(), tipo="text/html; charset=utf-8")
            if c == "/api/resumo": return self.resp(resumo())
            if c.startswith("/api/projeto/"): return self.resp(detalhe(self.projeto(c.split("/")[3])))
            if c == "/api/versao": return self.resp({"versao": versao(), "raiz": str(RAIZ), "rodando": any(ocupado(n) for n in list(tarefas))})
            if c.startswith("/api/calendario/"): return self.resp(calendario(c.split("/")[3]))
            if c.startswith("/perfil/"): b = MARCAS / Path(c[8:]).name; return self.arquivo(b, ler_json(b / "marca.json")["foto_perfil"])
            if c.startswith("/fontes/"): return self.arquivo(RAIZ_MOTOR / "fontes", c[8:])
            if c.startswith("/arquivo/"): _, _, nome, rel = c.split("/", 3); return self.arquivo(self.projeto(nome) / "longo", rel[6:]) if rel.startswith("longo/") else self.arquivo(self.projeto(nome) / "pecas", rel.removeprefix("pecas/"))
            self.resp({"erro": "não existe"}, 404)
        except (BrokenPipeError, ConnectionResetError): pass
        except Exception as e: self.resp({"erro": str(e)}, 500)
    def do_PUT(self):
        """Recebe o vídeo arrastado para o painel."""
        if not self.local() or self.headers.get("X-Painel") != "1": return self.resp({"erro": "proibido"}, 403)
        nome = Path(urllib.parse.unquote(self.path.removeprefix("/entrada/"))).name; alvo = ENTRADA / nome
        if alvo.suffix.lower() not in {".mp4", ".mov", ".m4v", ".mkv", ".webm"} or nome.startswith((".", "_")): self.close_connection = True; return self.resp({"erro": "use um vídeo mp4 ou mov"}, 400)
        n = 2
        while alvo.exists(): alvo = ENTRADA / f"{Path(nome).stem}-{n}{Path(nome).suffix}"; n += 1
        falta = int(self.headers["Content-Length"]); tmp = ENTRADA / ("_recebendo-" + alvo.name)
        with open(tmp, "wb") as h:
            while falta > 0:
                b = self.rfile.read(min(1 << 20, falta))
                if not b: break
                h.write(b); falta -= len(b)
        if falta: tmp.unlink(); return
        tmp.replace(alvo); self.resp({"nome": alvo.name})
    def do_POST(self):
        try:
            if not self.local() or self.headers.get("X-Painel") != "1": return self.resp({"erro": "proibido"}, 403)
            d = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))) or b"{}"); c = self.path
            if c == "/api/fechar": self.resp({"ok": True}); threading.Thread(target=self.server.shutdown, daemon=True).start(); return
            if c == "/api/rodar":
                if d.get("projeto"): self.projeto(d["projeto"]); return self.resp({"ok": disparar(d["projeto"], "rodar", d["projeto"])})
                v = ENTRADA / Path(d["video"]).name
                if not v.exists(): return self.resp({"erro": "vídeo não existe"}, 404)
                return self.resp({"ok": disparar("rodar:" + v.name, "rodar", str(v), "--marca", re.sub(r"[^\w-]", "", d.get("marca") or ""))})
            if c == "/api/abrir":
                p = {"entrada": ENTRADA}.get(d.get("pasta")) or self.projeto(d["projeto"]) / "prontas"; p.mkdir(exist_ok=True)
                if sys.platform == "win32": os.startfile(str(p))
                else: subprocess.Popen(["open" if sys.platform == "darwin" else "xdg-open", str(p)])
                return self.resp({"ok": True, "caminho": str(p)})
            if c == "/api/calendario": return self.resp(calendario(d["marca"], mexer(d)))
            proj = self.projeto(d["projeto"])
            if ocupado(proj.name): return self.resp({"erro": "espere o processamento terminar"}, 409)
            if c == "/api/ajustar": return self.resp({"ok": disparar(proj.name, "ajustar", proj.name)})
            if c == "/api/decidir":  # uma peça, ou várias de uma vez
                with trava:
                    dec = decisoes(proj); mp = ler_json(proj / "mapa.json"); todas = {p["id"]: p for p in mp["pecas"]}; todas["longo"] = {**(mp.get("longo") or {}), "id": "longo"}; ids = d.get("pecas") or [d["peca"]]
                    for i in ids: todas[i]; dec.setdefault(i, {}).update({k: str(d[k]) for k in ("estado", "nota", "legenda") if k in d})
                    salvar_decisoes(proj, dec)
                    for i in ids: exportar(proj, todas[i], dec[i])
                return self.resp({"ok": True})
            self.resp({"erro": "não existe"}, 404)
        except Exception as e: self.resp({"erro": str(e)}, 500)

def pecas_da_marca(marca):
    """Todas as peças vivas da marca, de todos os vídeos, com a área do assunto."""
    mc = ler_json(MARCAS / marca / "marca.json"); tudo = {}
    for f in sorted(PROJETOS.glob("*/projeto.json")):
        if ler_json(f)["marca"] != marca or not (f.parent / "mapa.json").exists() or not ler_json(f.parent / "mapa.json").get("pronto"): continue
        d = detalhe(f.parent); ideia = {a["id"]: a["ideia"] for a in d["assuntos"]}; cru = {p["id"]: p for p in ler_json(f.parent / "mapa.json")["pecas"]}
        for p in d["pecas"]:
            if p["estado"] == "descartada": continue
            foto = next((x for x in (cru.get(p["id"], {}).get("fotos") or {}).values() if isinstance(x, str)), "")
            tudo[f"{f.parent.name}/{p['id']}"] = {**p, "projeto": f.parent.name, "assunto_id": f"{f.parent.name}/{p['trecho']}", "area": "" if p["formato"] == "longo" else ag.area(mc, p["assunto"], ideia.get(p["trecho"], "")), "assunto": p.get("titulo") if p["formato"] == "longo" else p["assunto"], "roupa": foto.split("-")[0]}
    return mc, tudo

def calendario(marca, mexe=None):
    """Lê o calendário, encaixa peças novas, aplica a mudança pedida e devolve tudo para a tela."""
    if not re.fullmatch(r"[\w-]+", marca) or not (MARCAS / marca / "marca.json").exists(): raise KeyError("marca não existe")
    with trava:
        mc, ps = pecas_da_marca(marca); a = ag.ler(marca); extra = {}
        if a.get("redes_v", 1) < ag.REDES_V:  # redes novas entram em tudo que ainda não foi confirmado
            for k, i in a["itens"].items():
                if k in ps and not i.get("estado"): i["redes"] = list(dict.fromkeys(i["redes"] + ag.REDES[ps[k]["formato"]]))
            a["redes_v"] = ag.REDES_V; ag.salvar(marca, a)
        if a.get("conjunto") != sorted(ps): ag.planejar(a, ps, poucas=True); ag.salvar(marca, a)
        if mexe: extra = mexe(a, ps) or {}; ag.salvar(marca, a)
    itens = [{**i, "chave": k, "peca": ps[k]} for k, i in a["itens"].items() if k in ps and k not in a["fora"]]
    return {"marca": marca, "perfil": {"nome": mc["nome"], "arroba": mc["arroba"], "foto": "/perfil/" + mc["id"]}, "areas": [x[0] for x in mc.get("areas", [])] or ["Geral"], "inicio": a["inicio"], "ritmo": a["ritmo"], "ritmos": list(ag.FEED), "nomes": ag.NOMES,
            "redes": {f: ag.REDES[f] + ag.MAIS[f] for f in ag.REDES}, "itens": sorted(itens, key=lambda i: i["quando"]), "fora": [{"chave": k, "peca": ps[k]} for k in a["fora"] if k in ps], **extra}

def mexer(d):
    """As mudanças que a tela do calendário pode pedir."""
    acao, k = d["acao"], d.get("chave")
    def livre(a, k):
        i = a["itens"][k]
        if i.get("estado") == "enviado": raise ValueError("Esta já foi agendada na rede. Mude por lá.")
        return i
    def f(a, ps):
        if acao == "plano":
            ag.date.fromisoformat(d["inicio"]); a["inicio"] = d["inicio"]; a["ritmo"] = int(d["ritmo"]) if int(d["ritmo"]) in ag.FEED else 2
            if d.get("soltar"): [i.update(fixo=False) for i in a["itens"].values()]
            ag.planejar(a, ps)
        elif acao == "item":
            i = livre(a, k)
            if "quando" in d: ag.datetime.strptime(d["quando"], ag.FMT); i.update(quando=d["quando"], fixo=True, estado="")
            if "redes" in d: i.update(redes=[r for r in d["redes"] if r in ag.NOMES], estado="")
        elif acao == "trocar":
            x, y = livre(a, k), livre(a, d["com"]); x["quando"], y["quando"] = y["quando"], x["quando"]; x.update(fixo=True, estado=""); y.update(fixo=True, estado="")
        elif acao == "tirar": livre(a, k); a["fora"].append(k); a["itens"].pop(k)
        elif acao == "devolver": a["fora"].remove(k); ag.planejar(a, ps)
        elif acao == "confirmar": ok, prob = ag.confirmar(a, ps); return {"confirmadas": len(ok), "problemas": prob}
        elif acao == "reabrir":
            for i in a["itens"].values():
                if i.get("estado") == "confirmado": i["estado"] = ""
        else: raise ValueError("ação desconhecida")
    return f

def versao(): return "-".join(str(int((RAIZ_MOTOR / "nucleo" / a).stat().st_mtime)) for a in ("painel.html", "painel.py", "agenda.py"))

def assumir(cfg):
    """Já existe outra janela desta Máquina? Fecha a antiga, para nunca haver duas. Se ela estiver processando um vídeo, usa a própria."""
    abre = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    for porta in range(cfg["porta"], cfg["porta"] + 20):
        u = f"http://127.0.0.1:{porta}"
        try: v = json.load(abre.open(u + "/api/versao", timeout=1))
        except Exception: continue
        if v.get("raiz") != str(RAIZ): continue
        if v.get("rodando"): return u
        try: abre.open(urllib.request.Request(u + "/api/fechar", b"{}", {"X-Painel": "1"}), timeout=2).read(); time.sleep(.8)
        except Exception: pass

def servir(cfg, navegador=True):
    ja = assumir(cfg)
    if ja:
        print(f"\nA Máquina já está aberta e trabalhando num vídeo: {ja}\n")
        if navegador: webbrowser.open(ja)
        return
    for porta in range(cfg["porta"], cfg["porta"] + 20):
        try: s = ThreadingHTTPServer(("127.0.0.1", porta), Painel); break
        except OSError: continue
    url = f"http://127.0.0.1:{porta}"; print(f"\nMáquina de Conteúdo aberta em {url}\nDeixe esta janela aberta enquanto usa. Para fechar: Control + C.\n", flush=True)
    if navegador: threading.Timer(.6, webbrowser.open, [url]).start()
    try: s.serve_forever()
    except KeyboardInterrupt: pass
    s.server_close(); print("\nFechada.")
