"""Transcreve o vídeo com tempo por palavra e corrige os termos do dicionário da marca."""
import json, os, re, unicodedata
from pathlib import Path
from .util import log, extrair_audio, salvar_json, ler_json

def _norm(p):
    p = unicodedata.normalize("NFC", p).lower()
    return re.sub(r"^[^\wÀ-ÿ]+|[^\wÀ-ÿ]+$", "", p)

def _ler_wav(caminho):
    import wave, numpy as np
    with wave.open(str(caminho)) as w:
        return np.frombuffer(w.readframes(w.getnframes()), np.int16).astype(np.float32) / 32768.0

def corrigir(palavras, correcoes):
    """Troca sequências erradas pelas certas, mantendo a pontuação e o tempo."""
    regras = [([_norm(x) for x in c["de"].split()], c["para"].split()) for c in correcoes]
    regras.sort(key=lambda r: -len(r[0]))
    saida, i = [], 0
    while i < len(palavras):
        for errado, certo in regras:
            trecho = palavras[i:i + len(errado)]
            if len(trecho) == len(errado) and [_norm(w["p"]) for w in trecho] == errado:
                ini, fim = trecho[0]["i"], trecho[-1]["f"]
                rabo = re.search(r"[^\wÀ-ÿ]*$", trecho[-1]["p"]).group(0)
                for k, c in enumerate(certo):
                    if k == 0 and trecho[0]["p"][:1].isupper():
                        c = c[:1].upper() + c[1:]
                    saida.append({"p": c + (rabo if k == len(certo) - 1 else ""),
                                  "i": round(ini + (fim - ini) * k / len(certo), 2),
                                  "f": round(ini + (fim - ini) * (k + 1) / len(certo), 2)})
                i += len(errado)
                break
        else:
            saida.append(palavras[i]); i += 1
    return saida

def modelo_certo(nome):
    """O modelo bom é pesado. Em computador com poucos núcleos ele leva mais tempo que o vídeo; aí vale o médio."""
    return nome if nome != "auto" else "large-v3-turbo" if (os.cpu_count() or 1) >= 6 else "small"

def de_legenda(arq, proj, desde=0.0):
    """Plano B: aproveita uma legenda pronta (.srt ou .vtt). O tempo de cada fala é dividido entre as palavras pelo tamanho delas."""
    seg = lambda t: sum(float(x) * 60 ** k for k, x in enumerate(reversed(t.replace(",", ".").split(":")))); segs = []
    for m in re.finditer(r"((?:\d+:)?\d+:\d+[.,]\d+)\s*-->\s*((?:\d+:)?\d+:\d+[.,]\d+)[^\n]*\n((?:.+\n?)+)", arq.read_text(encoding="utf-8-sig").replace("\r", "")):
        a, b = seg(m[1]) - desde, seg(m[2]) - desde; ps = re.sub(r"<[^>]+>", "", m[3]).split()
        if a < 0 or not ps or b <= a: continue
        pesos = [len(p) + 2 for p in ps]; t, tot, linha = a, sum(pesos), []
        for p, k in zip(ps, pesos): linha.append({"p": p, "i": round(t, 2), "f": round(t + (b - a) * k / tot, 2)}); t += (b - a) * k / tot
        segs.append(linha)
    if not segs: raise SystemExit(f"Não achei falas com tempo em {arq.name}. Use um .srt ou .vtt.")
    salvar_json(proj / "trabalho" / "transcricao_bruta.json", segs); log(f"Legenda aproveitada: {len(segs)} falas.")

def transcrever(proj, marca, cfg):
    destino = proj / "transcricao.json"
    if destino.exists():
        log("Transcrição já existe, reaproveitando."); return ler_json(destino)
    bruto = proj / "trabalho" / "transcricao_bruta.json"
    if bruto.exists():
        segs = ler_json(bruto)
    else:
        from faster_whisper import WhisperModel
        audio = extrair_audio(proj)
        escolhido = modelo_certo(cfg["modelo_transcricao"]); log(f"Transcrevendo com o modelo {escolhido} (na primeira vez ele é baixado)...")
        parcial = proj / "trabalho" / "transcricao_parcial.json"; segs = ler_json(parcial) if parcial.exists() else []
        som = _ler_wav(audio); total = len(som) / 16000; ja = segs[-1][-1]["f"] if segs else 0.0
        if ja: log(f"  continuando do minuto {ja / 60:.1f}")
        modelo = WhisperModel(escolhido, device="cpu", compute_type="int8", cpu_threads=cfg.get("nucleos", 0))
        gerador, info = modelo.transcribe(som[int(ja * 16000):], language=marca.get("idioma", "pt"), word_timestamps=True,
                                          vad_filter=True, beam_size=5, condition_on_previous_text=False,
                                          hotwords=", ".join(marca.get("termos", [])) or None)
        prox = 5
        for s in gerador:
            if not s.words: continue
            segs.append([{"p": w.word.strip(), "i": round(w.start + ja, 2), "f": round(w.end + ja, 2)} for w in s.words]); salvar_json(parcial, segs)
            pct = 100 * (s.end + ja) / max(total, 1)
            if pct >= prox:
                log(f"  transcrição {pct:.0f}%"); prox = pct + 5
        salvar_json(bruto, segs)
    soltas = []
    for s in segs:
        for k, w in enumerate(s):
            if not w["p"]: continue
            if soltas and (re.match(r"^[,.\-]\w", w["p"]) or (soltas[-1]["p"] == "R" and w["p"].startswith("$"))): soltas[-1]["p"] += w["p"]; soltas[-1]["f"] = w["f"]; continue  # "pré" + "-existente"
            soltas.append({**w, "_s": 1} if k == 0 else dict(w))
    palavras = corrigir(soltas, marca.get("correcoes", []))
    # frases: quebram em pontuação final ou em pausa longa
    frases, atual = [], []
    for k, w in enumerate(palavras):
        atual.append(w)
        prox_w = palavras[k + 1] if k + 1 < len(palavras) else None
        emenda = prox_w and prox_w.get("_s") and prox_w["p"][:1].isupper() and len(atual) > 4
        if prox_w is None or emenda or re.search(r"[.?!…]$", w["p"]) or prox_w["i"] - w["f"] > 0.9 or (len(atual) > 45 and w["p"].endswith(",")):
            frases.append({"id": len(frases), "inicio_s": atual[0]["i"], "fim_s": atual[-1]["f"],
                           "texto": " ".join(x["p"] for x in atual), "palavras": [{c: x[c] for c in "pif"} for x in atual]}); atual = []
    dados = {"video": proj.name, "modelo": cfg["modelo_transcricao"], "frases": frases}
    salvar_json(destino, dados)
    (proj / "transcricao.txt").write_text("\n".join(f"[{f['id']:03d} {f['inicio_s']:.1f}-{f['fim_s']:.1f}] {f['texto']}" for f in frases), encoding="utf-8")
    log(f"Transcrição pronta: {len(frases)} frases.")
    return dados
