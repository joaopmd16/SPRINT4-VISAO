"""Abordagem A v2 (Sprint 4): Tesseract com pre-processamento e OCR por celula.

Melhorias sobre a Sprint 3, motivadas pela analise de erro (89-100% dos erros
eram campo VAZIO: o OCR da placa inteira perdia separadores e a estrutura):
  1. retificacao: acha o contorno da placa e corrige a perspectiva;
  2. normalizacao de iluminacao: CLAHE forte + correcao gama nas imagens escuras;
  3. OCR por celula: a placa segue o layout padrao do catalogo (cabecalho +
     grade 2x5), entao cada valor e lido isoladamente (PSM 7, uma linha), com
     lista de caracteres permitidos por campo;
  4. varias binarizacoes por celula; fica a 1a leitura que passa na validacao
     de formato (src/methods/validacao.py), senao a de maior confianca;
  5. validacao logica pos-OCR + consistencia do ano entre SN / EQ / data.
"""
import time
from pathlib import Path

import cv2
import numpy as np
import pytesseract

from src.methods.base import ExtractionResult
from src.methods.parsing import _melhor_correspondencia
from src.dataset_gen import FABRICANTES, MODELOS
from src.methods import validacao as V
from src.utils.io_utils import imread_unicode

W, H = 1280, 800                      # placa retificada (2x o tamanho original)
# layout padrao da placa (proporcoes): cabecalho e grade 2 colunas x 5 linhas
TOPO_GRADE, BORDA = 80 / 400, 8 / 640
CAMPOS_GRADE = ["modelo", "num_serie", "tensao", "corrente", "potencia",
                "frequencia", "grau_ip", "data_fab", "cod_equipamento"]
WL = {
    "num_serie": "SN-0123456789", "cod_equipamento": "EQ-0123456789",
    "tensao": "0123456789/V ", "corrente": "0123456789./A ", "potencia": "0123456789.kW ",
    "frequencia": "0123456789Hz ", "grau_ip": "IP0123456789", "data_fab": "0123456789/",
}


def _ordenar(pts):
    s, d = pts.sum(1), np.diff(pts, axis=1).ravel()
    return np.float32([pts[np.argmin(s)], pts[np.argmin(d)], pts[np.argmax(s)], pts[np.argmax(d)]])


def retificar(img):
    """Acha o maior quadrilatero (borda da placa) e corrige a perspectiva."""
    g = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    g = cv2.createCLAHE(3.0, (8, 8)).apply(g)
    bordas = cv2.Canny(cv2.GaussianBlur(g, (5, 5), 0), 30, 90)
    bordas = cv2.dilate(bordas, np.ones((3, 3), np.uint8), 2)
    cnts, _ = cv2.findContours(bordas, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    h, w = img.shape[:2]
    for c in sorted(cnts, key=cv2.contourArea, reverse=True)[:3]:
        if cv2.contourArea(c) < 0.4 * w * h:
            break
        ap = cv2.approxPolyDP(c, 0.02 * cv2.arcLength(c, True), True)
        if len(ap) == 4:
            M = cv2.getPerspectiveTransform(_ordenar(ap.reshape(4, 2).astype(np.float32)),
                                            np.float32([[0, 0], [W, 0], [W, H], [0, H]]))
            return cv2.warpPerspective(img, M, (W, H)), True
    return cv2.resize(img, (W, H), interpolation=cv2.INTER_CUBIC), False


def iluminacao(gray):
    m = gray.mean()
    if m < 90:                                   # subexposta / sombra forte
        gray = np.clip(255 * (gray / 255.0) ** 0.5, 0, 255).astype(np.uint8)
    return cv2.createCLAHE(4.0, (8, 8)).apply(gray)


def _variantes(cel):
    cel = cv2.resize(cel, None, fx=2, fy=2, interpolation=cv2.INTER_CUBIC)
    den = cv2.fastNlMeansDenoising(cel, None, 12, 7, 21)
    _, otsu = cv2.threshold(den, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
    if otsu.mean() < 127:
        otsu = 255 - otsu
    ada = cv2.adaptiveThreshold(den, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C, cv2.THRESH_BINARY, 41, 12)
    # divide pelo fundo borrado: tira sombra e reflexo (iluminacao nao uniforme)
    fundo = cv2.GaussianBlur(den, (0, 0), 25)
    div = cv2.normalize(cv2.divide(den, fundo, scale=255), None, 0, 255, cv2.NORM_MINMAX)
    _, div_b = cv2.threshold(div, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
    return [den, otsu, ada, div, div_b]


def _ler(img, campo):
    cfg = "--oem 3 --psm 7"
    if campo in WL:
        cfg += f" -c tessedit_char_whitelist={WL[campo].replace(' ', '')}"
    if img is None or img.size == 0 or min(img.shape[:2]) < 8:
        return "", 0.0
    try:
        txt = pytesseract.image_to_string(img, config=cfg).strip()
        d = pytesseract.image_to_data(img, config=cfg, output_type=pytesseract.Output.DICT)
    except pytesseract.TesseractError:   # imagem sem nenhum texto legivel
        return "", 0.0
    cf = [float(c) for t, c in zip(d["text"], d["conf"]) if str(t).strip() and float(c) >= 0]
    return txt, (float(np.mean(cf)) if cf else 0.0)


def ler_celula(gray, campo, x0, y0, x1, y1):
    # descarta a faixa do rotulo (canto superior esquerdo) e as linhas da grade
    hh = y1 - y0
    cel = gray[y0 + int(0.30 * hh): y1 - int(0.06 * hh), x0 + 6: x1 - 6]
    melhor, melhor_c = "", -1.0
    for v in _variantes(cel):
        txt, conf = _ler(v, campo)
        norm = V.normalizar_campo(campo, txt) if campo in V.FORMATOS else txt
        if campo in V.FORMATOS and V.valido(campo, norm):
            return norm
        if conf > melhor_c:
            melhor, melhor_c = norm, conf
    return melhor


def extrair_campos(image_path: Path, image_id: str) -> ExtractionResult:
    t0 = time.perf_counter()
    img = imread_unicode(image_path)
    if img is None:
        return ExtractionResult(image_id=image_id, metodo="tesseract_v2", tempo_ms=0.0,
                                texto_bruto="", erro="imagem_nao_encontrada")
    plate, ok = retificar(img)
    gray = iluminacao(cv2.cvtColor(plate, cv2.COLOR_BGR2GRAY))
    b = int(BORDA * W); top = int(TOPO_GRADE * H)
    col_w, row_h = (W - 2 * b) // 2, (H - top - b) // 5
    campos, brutos = {}, []
    for i, campo in enumerate(CAMPOS_GRADE):
        c, r = i % 2, i // 2
        x0, y0 = b + c * col_w, top + r * row_h
        v = ler_celula(gray, campo, x0, y0, x0 + col_w, y0 + row_h)
        campos[campo] = v; brutos.append(f"{campo}={v}")
    # cabecalho: fabricante (texto claro sobre faixa escura -> inverte)
    cab = 255 - gray[b:top - 4, b:W - b]
    txt, _ = _ler(cv2.resize(cab, None, fx=1.5, fy=1.5), "fabricante")
    campos["fabricante"] = _melhor_correspondencia(txt, FABRICANTES)
    campos["modelo"] = _melhor_correspondencia(campos.get("modelo", ""), MODELOS) or ""
    campos = V.validar(campos)
    return ExtractionResult(image_id=image_id, metodo="tesseract_v2",
                            tempo_ms=round((time.perf_counter() - t0) * 1000, 1),
                            texto_bruto=f"retificada={ok}; fabricante_ocr={txt}; " + "; ".join(brutos),
                            campos=campos)
