"""Conversa com a IA. Três jeitos, escolhidos em config.json ("ia"):
   claude  = Claude Code instalado no computador (usa o plano da pessoa)
   api     = API da Anthropic (precisa de ANTHROPIC_API_KEY em motor/.env)
   manual  = o padrão da skill: grava o pedido em trabalho/ia/ e a IA da conversa responde no mesmo lugar
"""
import base64, json, os, re, shutil, ssl, subprocess, urllib.request, urllib.error
from pathlib import Path
from .util import RAIZ_MOTOR, log, salvar_json, ler_json

class PrecisaDeResposta(Exception):
    pass

def achar_claude():
    achou = shutil.which("claude")
    if achou: return achou
    casa = Path.home()
    for p in (casa/".local/bin/claude", casa/".claude/local/claude", Path("/opt/homebrew/bin/claude"), Path("/usr/local/bin/claude"), casa/".npm-global/bin/claude"):
        if p.exists(): return str(p)

def claude_logado():
    exe = achar_claude()
    try: return bool(exe) and subprocess.run([exe, "auth", "status"], capture_output=True, timeout=60).returncode == 0
    except (OSError, subprocess.SubprocessError): return False

def chave_api():
    if os.environ.get("ANTHROPIC_API_KEY"): return os.environ["ANTHROPIC_API_KEY"]
    env = RAIZ_MOTOR / ".env"
    if env.exists():
        m = re.search(r"^\s*ANTHROPIC_API_KEY\s*=\s*[\"']?([^\"'\s]+)", env.read_text(), re.M)
        if m: return m.group(1)

def _json_da_resposta(texto):
    texto = texto.strip()
    m = re.search(r"```(?:json)?\s*(\{.*\})\s*```", texto, re.S)
    if m: texto = m.group(1)
    a, b = texto.find("{"), texto.rfind("}")
    if a < 0 or b < 0: raise ValueError("a resposta não tem JSON")
    return json.loads(texto[a:b + 1])

def _via_claude(pedido, imagens, cfg):
    exe = achar_claude()
    if not exe: raise RuntimeError("Não achei o Claude Code neste computador. Instale-o, ou troque \"ia\" para \"api\" em config.json, na pasta de trabalho.")
    if imagens:
        pedido += "\n\nAbra com a ferramenta Read TODAS estas imagens antes de responder:\n" + "\n".join(f"- {n}: {p}" for n, p in imagens)
    cmd = [exe, "-p", "--output-format", "json", "--model", cfg.get("modelo_claude", "opus"), "--tools", "Read", "--allowedTools", "Read", "--strict-mcp-config", "--no-session-persistence"]
    for pasta in sorted({str(Path(p).parent) for _, p in imagens}): cmd += ["--add-dir", pasta]
    amb = {k: v for k, v in os.environ.items() if k != "ANTHROPIC_API_KEY"}
    r = subprocess.run(cmd, input=pedido, capture_output=True, text=True, timeout=1800, env=amb)
    if r.returncode: raise RuntimeError("Claude Code respondeu com erro: " + (r.stderr or r.stdout).strip()[-600:])
    try: env = json.loads(r.stdout)
    except json.JSONDecodeError: return r.stdout
    if env.get("is_error"): raise RuntimeError("Claude Code respondeu com erro: " + str(env.get("result"))[:600])
    return env.get("result", "")

def _certificados():
    try:
        import certifi; return ssl.create_default_context(cafile=certifi.where())
    except ImportError: return None

def _via_api(pedido, imagens, cfg):
    chave = chave_api()
    if not chave: raise RuntimeError("Falta a ANTHROPIC_API_KEY em motor/.env")
    conteudo = []
    for nome, p in imagens:
        tipo = "image/png" if str(p).endswith(".png") else "image/jpeg"
        conteudo += [{"type": "text", "text": f"Imagem {nome}:"}, {"type": "image", "source": {"type": "base64", "media_type": tipo, "data": base64.b64encode(Path(p).read_bytes()).decode()}}]
    conteudo.append({"type": "text", "text": pedido})
    corpo = {"model": cfg.get("modelo_api", "claude-opus-5-6"), "max_tokens": 32000, "messages": [{"role": "user", "content": conteudo}]}
    req = urllib.request.Request("https://api.anthropic.com/v1/messages", json.dumps(corpo).encode(),
                                 {"content-type": "application/json", "x-api-key": chave, "anthropic-version": "2023-06-01"})
    try:
        with urllib.request.urlopen(req, timeout=1200, context=_certificados()) as r: resp = json.load(r)
    except urllib.error.HTTPError as e:
        raise RuntimeError(f"A API recusou o pedido ({e.code}): {e.read().decode(errors='ignore')[:500]}")
    return "".join(b.get("text", "") for b in resp["content"])

def perguntar(proj, nome, pedido, cfg, validar=lambda d: [], imagens=()):
    """Faz o pedido, valida a resposta e devolve o JSON. Se vier com erro, pede correção até 2 vezes."""
    pasta = proj / "trabalho" / "ia"; pasta.mkdir(parents=True, exist_ok=True)
    pronta = pasta / f"{nome}.resposta.json"
    imagens = [(n, str(Path(p).resolve())) for n, p in imagens]
    (pasta / f"{nome}.pedido.md").write_text(pedido + ("\n\nImagens:\n" + "\n".join(f"- {n}: {p}" for n, p in imagens) if imagens else ""), encoding="utf-8")
    if pronta.exists():
        dados = ler_json(pronta); erros = validar(dados)
        if not erros: return dados
        if cfg["ia"] == "manual": raise PrecisaDeResposta(f"A resposta {pronta} tem problemas:\n- " + "\n- ".join(erros))
    if cfg["ia"] == "manual":
        raise PrecisaDeResposta(f"Pedido em {pasta / (nome + '.pedido.md')}. Salve a resposta em {pronta} e rode de novo.")
    motor = _via_api if cfg["ia"] == "api" else _via_claude
    atual = pedido
    for tentativa in range(3):
        log(f"IA: {nome}" + (f" (correção {tentativa})" if tentativa else "") + "...")
        texto = motor(atual, imagens, cfg)
        try: dados = _json_da_resposta(texto); erros = validar(dados)
        except (ValueError, KeyError, TypeError, AttributeError) as e: dados, erros = None, [f"JSON inválido: {e}"]
        if not erros:
            salvar_json(pronta, dados); return dados
        atual = pedido + "\n\n## Sua resposta anterior\n" + texto[:60000] + "\n\n## Problemas a corrigir\n- " + "\n- ".join(erros[:40]) + "\n\nDevolva o JSON completo corrigido."
    raise RuntimeError(f"A IA não conseguiu acertar a etapa {nome}: " + "; ".join(erros[:5]))
