#!/usr/bin/env python3
"""Máquina de Conteúdo.

  maquina.py                     abre o painel no navegador
  maquina.py rodar [video]       processa um vídeo (sem nome: todos os novos em entrada/)
        --marca nome    --de 0 --ate 1200 --transcricao legenda.srt   (segundos, para usar só uma parte)
  maquina.py ajustar projeto     aplica os ajustes pedidos no painel
  maquina.py longo projeto       monta (ou refaz) o vídeo longo para o YouTube
  maquina.py marca respostas.json   cria ou muda uma marca (veja references/entrevista.md)
  maquina.py amostra marca       mostra todos os modelos na cara da marca, sem precisar de vídeo
  maquina.py folha projeto       fotos de conferência e a galeria.html para mostrar à pessoa
  maquina.py aprovar projeto [p01,p05]     sem lista, aprova tudo; copia para prontas/
  maquina.py pedir projeto p05 "o que mudar"     depois rode: ajustar
  maquina.py agenda marca --ritmo 3 --inicio 2027-01-04     espalha as aprovadas e grava agenda/marca.csv
  maquina.py refazer projeto     renderiza tudo de novo com os textos atuais
  maquina.py status              mostra os projetos
  maquina.py checar              confere se está tudo instalado
"""
import argparse, re, sys, traceback
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from nucleo import util
from nucleo.util import MARCAS, RAIZ, RAIZ_MOTOR, apelido, ler_json, log, salvar_json

PROJETOS, ENTRADA = RAIZ / "projetos", RAIZ / "entrada"
VIDEOS = {".mp4", ".mov", ".m4v", ".mkv", ".webm"}

def config():
    c = ler_json(RAIZ_MOTOR / "config.json"); meu = RAIZ / "config.json"
    if meu.exists(): c.update(ler_json(meu))
    if not c["marca_padrao"]: c["marca_padrao"] = next((p.parent.name for p in sorted(MARCAS.glob("*/marca.json"))), "")
    return c

def carregar_marca(nome):
    from nucleo.artes import Marca
    pasta = MARCAS / nome
    if not nome or not (pasta / "marca.json").exists(): raise SystemExit("Falta criar a marca. Faça a entrevista (references/entrevista.md) e rode: maquina.py marca respostas.json")
    return Marca(ler_json(pasta / "marca.json"), pasta)

def videos_novos():
    ENTRADA.mkdir(exist_ok=True); usados = {ler_json(p)["origem"] for p in PROJETOS.glob("*/projeto.json")}
    return [v for v in sorted(ENTRADA.iterdir()) if v.suffix.lower() in VIDEOS and not v.name.startswith((".", "_")) and v.name not in usados]

def criar_projeto(video, marca, de=None, ate=None):
    for p in PROJETOS.glob("*/projeto.json"):
        d = ler_json(p)
        if d["origem"] == video.name and d.get("de") == de and d.get("ate") == ate: return p.parent
    base = apelido(video.stem); nome, n = base, 2
    while (PROJETOS / nome).exists(): nome = f"{base}-{n}"; n += 1
    proj = PROJETOS / nome; (proj / "trabalho").mkdir(parents=True); usado = video.resolve()
    if de is not None or ate is not None: usado = proj / "trabalho" / "parte.mp4"
    salvar_json(proj / "projeto.json", {"id": nome, "origem": video.name, "video": str(usado), "marca": marca, "de": de, "ate": ate}); return proj

def separar(proj, d, parte):
    """Corta só a parte escolhida. Grava com outro nome e troca no fim: se cair no meio, começa de novo sem deixar arquivo quebrado."""
    video = ENTRADA / d["origem"]; de, ate = d.get("de"), d.get("ate"); tmp = parte.with_name("_parte.mp4")
    if not video.exists(): raise SystemExit(f"Não achei o vídeo {d['origem']} em entrada/.")
    log("Separando a parte escolhida do vídeo...")
    util.rodar_ffmpeg([*(["-ss", de] if de else []), "-i", video, *(["-t", ate - (de or 0)] if ate else []), "-c:v", "libx264", "-preset", "veryfast", "-crf", 16, "-c:a", "aac", "-b:a", "192k", tmp]); tmp.replace(parte)

def abrir(proj):
    d = ler_json(proj / "projeto.json"); v = Path(d["video"]); parte = proj / "trabalho" / "parte.mp4"
    if (d.get("de") is not None or d.get("ate") is not None) and not parte.exists(): separar(proj, d, parte)
    if not v.exists():  # a pasta mudou de lugar
        for c in (proj / "trabalho" / "parte.mp4", ENTRADA / d["origem"]):
            if c.exists(): d["video"] = str(c.resolve()); salvar_json(proj / "projeto.json", d); break
        else: raise SystemExit(f"Não achei o vídeo {d['origem']}. Coloque-o de volta em entrada/.")
    return carregar_marca(d["marca"])

def etapa(proj, texto, pct):
    salvar_json(proj / "trabalho" / "andamento.json", {"texto": texto, "pct": pct}); log(texto)

def lapidar(proj, marca, cfg, mapa, frases, grava, nome="", so=None):
    """Fotos, render e revisão, até o revisor aprovar ou acabar o número de rodadas."""
    from nucleo import producao as pr
    total = cfg["revisoes"]
    for r in range(1, total + 2):
        etapa(proj, "Montando as peças" if r == 1 else f"Corrigindo o que o revisor apontou ({r - 1})", 45 + 15 * r)
        pr.escolher_fotos(proj, marca, cfg, mapa, frases, f"{nome}{r}"); grava(); pr.renderizar(proj, marca, mapa, frases); grava()
        if r > total: break
        etapa(proj, "Revisando cada peça", 52 + 15 * r); mudou = pr.revisar(proj, marca, cfg, mapa, frases, f"{nome}{r}", so); grava()
        if not mudou: break
        so = set(mudou)

def rodar(proj, cfg):
    from nucleo import editor
    from nucleo.transcrever import transcrever
    marca = abrir(proj); arq = proj / "mapa.json"; etapa(proj, "Transcrevendo", 5); trans = transcrever(proj, marca.d, cfg); frases = trans["frases"]
    if not frases: raise SystemExit("Não encontrei fala neste vídeo.")
    if arq.exists(): mapa = ler_json(arq); editor.corrigir_frases(frases, mapa.get("correcoes", []))
    else: etapa(proj, "Escolhendo os trechos", 35); mapa = editor.editar(proj, marca, cfg, trans, util.info_video(util.video_do_projeto(proj)))
    grava = lambda: salvar_json(arq, mapa); grava(); etapa(proj, "Desdobrando cada assunto em todos os formatos", 38); editor.desdobrar(proj, marca, cfg, mapa, frases, grava); etapa(proj, "Escrevendo as legendas", 45); editor.escrever_legendas(proj, marca, cfg, mapa, frases, grava)
    if not mapa.get("pronto"): lapidar(proj, marca, cfg, mapa, frases, grava)
    elif mapa.get("leva"): lapidar(proj, marca, cfg, mapa, frases, grava, f"n{mapa['leva']['n']}-", set(mapa["leva"]["ids"]))
    if mapa.get("leva"): mapa["levas"] = mapa.pop("leva")["n"]
    grava(); fazer_longo(proj, marca, cfg, mapa, frases, grava)
    mapa["pronto"] = True; grava(); vivas = [p for p in mapa["pecas"] if p.get("estado") != "descartada"]; com_erro = [p for p in vivas if p.get("erro")]
    etapa(proj, f"Pronto: {len(vivas) - len(com_erro)} peças para aprovar" + (f", {len(com_erro)} com problema" if com_erro else ""), 100)

def fazer_longo(proj, marca, cfg, mapa, frases, grava, nome="6-longo", pedido=""):
    """A gravação inteira editada, com capítulos. Se der errado, não derruba o resto."""
    from nucleo import longo
    if not cfg.get("video_longo", True) or mapa["info"]["duracao_s"] < longo.MINIMO: return
    try:
        if pedido or not mapa.get("longo"): etapa(proj, "Escolhendo o que fica no vídeo longo", 90); longo.planejar(proj, marca, cfg, mapa, frases, nome, pedido); grava()
        longo.montar(proj, marca, mapa, frases, lambda t, p: etapa(proj, t, 90 + p // 11)); grava()
    except (RuntimeError, ValueError, KeyError) as x: log(f"  problema no vídeo longo: {x}"); mapa["erro_longo"] = str(x)[:300]; grava()
    else: mapa.pop("erro_longo", None); grava()

def ajustar(proj, cfg):
    from nucleo import editor
    from nucleo.ia import perguntar
    from nucleo.painel import decisoes, salvar_decisoes
    marca = abrir(proj); mapa = ler_json(proj / "mapa.json"); frases = ler_json(proj / "transcricao.json")["frases"]; editor.corrigir_frases(frases, mapa.get("correcoes", [])); dec = decisoes(proj)
    pedidos = {i: d for i, d in dec.items() if d.get("estado") == "ajustar" and d.get("nota", "").strip()}; do_longo = pedidos.pop("longo", None); alvo = [p for p in mapa["pecas"] if p["id"] in pedidos]
    if do_longo and mapa.get("longo"):
        import json
        n = mapa["longo_aberto"] = mapa.get("longo_aberto") or mapa.get("ajustes_longo", 0) + 1; mapa["ajustes_longo"] = n; atual = {k: mapa["longo"][k] for k in ("titulo", "capa", "descricao", "capitulos")}; atual["descricao"] = (do_longo.get("legenda") or atual["descricao"]).split("\n\nCapítulos\n")[0]
        fazer_longo(proj, marca, cfg, mapa, frases, lambda: salvar_json(proj / "mapa.json", mapa), f"6-longo-ajuste-{n}", f"Pedido: {do_longo['nota']}\n\n" + json.dumps(atual, ensure_ascii=False)); mapa.pop("longo_aberto", None); salvar_json(proj / "mapa.json", mapa); dec["longo"] = {"estado": "", "nota": "", "resposta": mapa.get("erro_longo") or "Refeito com o seu pedido."}; salvar_decisoes(proj, dec)
    if not alvo: etapa(proj, "Ajustes prontos para você conferir", 100) if do_longo else log("Nenhum ajuste pedido."); return
    aberto = mapa.get("ajuste_aberto") or {}; n = aberto.get("n") or mapa.get("ajustes", 0) + 1; grava = lambda: salvar_json(proj / "mapa.json", mapa); etapa(proj, f"Aplicando {len(alvo)} ajustes", 20)
    lin = "\n".join(f"[{f['id']}] {f['texto']}" for f in frases); txt = "\n\n".join(f"### {p['id']}\nPedido: {pedidos[p['id']]['nota']}\nLegenda atual:\n{pedidos[p['id']].get('legenda') or p.get('legenda', '')}\nTrecho atual: {[t for t in mapa['trechos'] if t['id'] == p['trecho']]}" for p in alvo)
    tabela = (RAIZ_MOTOR / "prompts" / "desdobrar.md").read_text(encoding="utf-8").split("## Modelos")[1].split("## Regras fixas")[0]
    r = perguntar(proj, f"5-ajuste-{n}", editor.prompt("ajuste", marca, "## Modelos disponíveis" + tabela, "## Pedidos\n" + txt, "## Peças\n" + editor._lista(alvo, mapa, frases), "## Transcrição\n" + lin), cfg, lambda d: [f"falta a resposta de {i}" for i in pedidos if i not in d["pecas"]])["pecas"]
    if aberto: mud, avisos = aberto["mud"], aberto["avisos"]
    else: mud, avisos = editor.aplicar(mapa, frases, marca, {i: v for i, v in r.items() if i in pedidos}); mapa["ajustes"] = n; mapa["ajuste_aberto"] = {"n": n, "mud": mud, "avisos": avisos}; grava()
    lapidar(proj, marca, {**cfg, "revisoes": min(1, cfg["revisoes"])}, mapa, frases, grava, f"a{n}-", set(mud))
    for i in pedidos:
        dec[i] = {"estado": "", "nota": "", "resposta": next((a for a in avisos if a.startswith(i + ":")), r[i].get("resposta", ""))}
    salvar_decisoes(proj, dec); mapa.pop("ajuste_aberto", None); grava(); etapa(proj, "Ajustes prontos para você conferir", 100)

def checar(cfg):
    from nucleo import ia
    ok = True
    def linha(b, t, dica=""):
        nonlocal ok; ok = ok and b; print(("  ok     " if b else "  FALTA  ") + t + ("" if b else f"  ->  {dica}"))
    print("\nConferindo a máquina:"); linha(sys.version_info >= (3, 9), f"Python {sys.version.split()[0]}", "instale o Python 3.11 ou mais novo")
    for m in ("faster_whisper", "cv2", "PIL", "av"):
        try: __import__(m); linha(True, m)
        except Exception as e: linha(False, m, f"instale com: python -m pip install -r motor/requirements.txt ({e})")
    try: util.rodar_ffmpeg(["-f", "lavfi", "-i", "color=c=red:s=64x64:d=0.2", "-c:v", "libx264", "-f", "null", "-"]); linha(True, "ffmpeg")
    except Exception as e: linha(False, "ffmpeg", str(e)[:150])
    if cfg["ia"] == "claude": linha(bool(ia.achar_claude()), "Claude Code", "instale o Claude Code e entre na sua conta, ou use \"ia\": \"api\" em motor/config.json"); linha(ia.claude_logado(), "conta do Claude Code", "abra o Terminal, digite: claude auth login")
    elif cfg["ia"] == "api": linha(bool(ia.chave_api()), "chave da API", "crie motor/.env com ANTHROPIC_API_KEY=...")
    for p in sorted(MARCAS.glob("*")):
        if (p / "marca.json").exists(): linha((p / ler_json(p / "marca.json")["foto_perfil"]).exists(), f"marca {p.name}", "falta a foto de perfil")
    print("\nTudo certo.\n" if ok else "\nResolva os itens marcados com FALTA.\n"); return ok

def achar_projeto(nome):
    p = PROJETOS / Path(nome).name
    if not (p / "projeto.json").exists(): raise SystemExit(f"Não existe o projeto “{nome}”. Rode: maquina.py status")
    return p

def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); a.add_argument("comando", nargs="?", default="painel", choices=["painel", "rodar", "ajustar", "longo", "refazer", "status", "checar", "marca", "amostra", "folha", "aprovar", "pedir", "agenda"])
    a.add_argument("alvo", nargs="?"); a.add_argument("quais", nargs="?", default=""); a.add_argument("texto", nargs="?", default=""); a.add_argument("--ritmo", type=int); a.add_argument("--inicio"); a.add_argument("--transcricao"); a.add_argument("--marca"); a.add_argument("--de", type=float); a.add_argument("--ate", type=float); a.add_argument("--ia", choices=["claude", "api", "manual"]); a.add_argument("--sem-navegador", action="store_true"); o = a.parse_args()
    cfg = config()
    for x in (PROJETOS, ENTRADA, MARCAS): x.mkdir(parents=True, exist_ok=True)
    if o.ia: cfg["ia"] = o.ia
    if o.comando == "painel":
        from nucleo.painel import servir; return servir(cfg, not o.sem_navegador)
    if o.comando == "checar": raise SystemExit(0 if checar(cfg) else 1)
    if o.comando == "status":
        for p in sorted(PROJETOS.glob("*/projeto.json")):
            an = p.parent / "trabalho" / "andamento.json"; print(f"{p.parent.name:40} {ler_json(an)['texto'] if an.exists() else 'criado'}")
        for v in videos_novos(): print(f"{v.name:40} novo, ainda não processado")
        return
    if o.comando in ("marca", "amostra", "folha", "aprovar", "pedir", "agenda"):
        from nucleo import mesa
        if not o.alvo: raise SystemExit(__doc__)
        if o.comando == "marca": return mesa.criar_marca(Path(o.alvo))
        if o.comando == "amostra": return mesa.amostra(carregar_marca(o.alvo))
        if o.comando == "agenda": return mesa.agendar(o.alvo, o.ritmo, o.inicio)
        proj = achar_projeto(o.alvo)
        if o.comando == "folha": return mesa.folha(proj, abrir(proj))
        if o.comando == "aprovar": return mesa.decidir(proj, o.quais, "aprovada")
        return mesa.decidir(proj, o.quais, "ajustar", o.texto)
    from nucleo.ia import PrecisaDeResposta
    if o.comando == "rodar":
        if o.alvo and (PROJETOS / o.alvo / "projeto.json").exists(): alvos = [PROJETOS / o.alvo]
        else:
            vs = [Path(o.alvo) if Path(o.alvo).exists() else ENTRADA / o.alvo] if o.alvo else videos_novos()
            for k, v in enumerate(vs):  # vídeo de fora vai para entrada/, para o projeto continuar achando depois
                if v.exists() and v.resolve().parent != ENTRADA.resolve(): import shutil; shutil.copy2(v, ENTRADA / v.name); vs[k] = ENTRADA / v.name
            for v in vs:
                if not v.exists(): raise SystemExit(f"Não achei o vídeo {v}")
            marca = o.marca or cfg["marca_padrao"]; carregar_marca(marca); alvos = [criar_projeto(v, marca, o.de, o.ate) for v in vs]
            if o.transcricao and len(alvos) == 1:
                from nucleo.transcrever import de_legenda; de_legenda(Path(o.transcricao), alvos[0], o.de or 0)
        if not alvos: print("Nenhum vídeo novo em entrada/."); return
    else:
        if not o.alvo: raise SystemExit("Diga o nome do projeto. Rode: maquina.py status")
        alvos = [achar_projeto(o.alvo)]
    for proj in alvos:
        try:
            if o.comando == "rodar": rodar(proj, cfg)
            elif o.comando == "ajustar": ajustar(proj, cfg)
            elif o.comando == "longo":
                from nucleo import editor; marca = abrir(proj); mapa = ler_json(proj / "mapa.json"); frases = ler_json(proj / "transcricao.json")["frases"]; editor.corrigir_frases(frases, mapa.get("correcoes", []))
                fazer_longo(proj, marca, cfg, mapa, frases, lambda: salvar_json(proj / "mapa.json", mapa)); etapa(proj, mapa.get("erro_longo") or "Vídeo longo pronto", 100)
            else:
                from nucleo import editor, producao; marca = abrir(proj); mapa = ler_json(proj / "mapa.json"); producao.renderizar(proj, marca, mapa, editor.corrigir_frases(ler_json(proj / "transcricao.json")["frases"], mapa.get("correcoes", [])), {p["id"] for p in mapa["pecas"]}); salvar_json(proj / "mapa.json", mapa); etapa(proj, "Peças refeitas", 100)
        except PrecisaDeResposta as e: etapa(proj, "Esperando resposta da IA", 50); print(f"\n{e}\n"); raise SystemExit(3)
        except Exception as e:
            (proj / "trabalho" / "erro.txt").write_text(traceback.format_exc(), encoding="utf-8"); salvar_json(proj / "trabalho" / "andamento.json", {"texto": f"Parou: {e}", "pct": 0, "erro": True}); log(f"Parou: {e}"); raise SystemExit(1)

if __name__ == "__main__": main()
