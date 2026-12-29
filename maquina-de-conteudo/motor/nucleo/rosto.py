"""Acha o rosto, mede nitidez, olhos abertos e se está de frente. Serve para enquadrar e para escolher fotos."""
import cv2, numpy as np
from .util import RAIZ_MOTOR

_det = None
def detector(w, h):
    global _det
    if _det is None:
        _det = cv2.FaceDetectorYN.create(str(RAIZ_MOTOR / "modelos" / "rosto.onnx"), "", (w, h), 0.7, 0.3, 50)
    _det.setInputSize((w, h)); return _det

def _olho(cinza, c, d):
    x, y = c; r = max(3, d * 0.24); rv = max(2, d * 0.17)
    p = cinza[max(0, int(y - rv)):int(y + rv) + 1, max(0, int(x - r)):int(x + r) + 1]
    if p.size < 20: return 0.0
    p = cv2.resize(p, (36, 24), interpolation=cv2.INTER_CUBIC).astype(np.float32)
    p = (p - p.mean()) / (p.std() + 1e-3)
    sx = np.abs(cv2.Sobel(p, cv2.CV_32F, 1, 0)).mean(); sy = np.abs(cv2.Sobel(p, cv2.CV_32F, 0, 1)).mean()
    return float(sx / (sy + 1e-3))

def medir(img):
    """Devolve o rosto principal da imagem (ou None), em pixels da imagem."""
    H, W = img.shape[:2]; k = min(1.0, 960 / max(H, W))
    peq = cv2.resize(img, (int(W * k), int(H * k)), interpolation=cv2.INTER_AREA) if k < 1 else img
    _, f = detector(peq.shape[1], peq.shape[0]).detect(peq)
    if f is None or not len(f): return None
    r = max(f, key=lambda r: r[2] * r[3] * r[-1]) / np.array([k] * 14 + [1])
    x, y, w, h = r[:4]; od, oe, nariz = r[4:6], r[6:8], r[8:10]
    cinza = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    face = cinza[max(0, int(y)):int(y + h), max(0, int(x)):int(x + w)]
    if face.size < 100: return None
    d = float(np.hypot(*(oe - od)))
    nit = float(cv2.Laplacian(cv2.resize(face, (96, 120)), cv2.CV_32F).var())
    meio = (od + oe) / 2
    bc = (r[10:12] + r[12:14]) / 2; bl = max(4, float(np.hypot(*(r[12:14] - r[10:12]))))
    boca = cinza[max(0, int(bc[1] - bl * .35)):int(bc[1] + bl * .45), max(0, int(bc[0] - bl * .4)):int(bc[0] + bl * .4)]
    aberta = float((boca < np.median(face) * 0.42).mean()) if boca.size else 0.0
    frente = 1 - min(1.0, abs(float(nariz[0] - meio[0])) / (d * 0.5 + 1e-3))
    return {"x": float(x), "y": float(y), "w": float(w), "h": float(h), "conf": float(r[-1]), "nitidez": nit,
            "olhos": min(_olho(cinza, od, d), _olho(cinza, oe, d)), "frente": frente, "boca": aberta}

def amostrar(video, trechos, passo=0.5):
    """trechos: lista de (inicio, fim) em segundos. Devolve [{t, W, H, rosto}]."""
    cap = cv2.VideoCapture(str(video)); fps = cap.get(cv2.CAP_PROP_FPS) or 30; saida = []
    for ini, fim in trechos:
        cap.set(cv2.CAP_PROP_POS_MSEC, ini * 1000); prox = ini; t = ini; n = 0
        while t <= fim:
            if not cap.grab(): break
            t = ini + n / fps; n += 1
            if t + 1e-6 >= prox:
                ok, img = cap.retrieve(); prox += passo
                if ok: saida.append({"t": round(t, 3), "W": img.shape[1], "H": img.shape[0], "rosto": medir(img)})
    cap.release(); return saida

def melhores(amostras, n=6, distancia=1.0):
    """Os melhores instantes para virar foto, espaçados no tempo."""
    com = [a for a in amostras if a["rosto"] and a["rosto"]["conf"] >= .75]
    if not com: return []
    def pos(chave):
        v = np.array([a["rosto"][chave] for a in com]); return v.argsort().argsort() / max(1, len(v) - 1)
    nota = 0.35 * pos("olhos") + 0.3 * pos("nitidez") + 0.35 * pos("frente") - 0.8 * np.array([a["rosto"]["boca"] for a in com])
    nota = nota - 1.0 * (pos("olhos") < 0.4)  # olho fechado ou quase: só em último caso
    ordem, escolhidos = sorted(range(len(com)), key=lambda i: -nota[i]), []
    for i in ordem:
        if all(abs(com[i]["t"] - e["t"]) >= distancia for e in escolhidos):
            escolhidos.append({**com[i], "nota": round(float(nota[i]), 3)})
        if len(escolhidos) == n: break
    return escolhidos
