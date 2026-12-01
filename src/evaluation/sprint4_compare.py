"""Sprint 4: compara Sprint 3 x Sprint 4 (acuracia, precisao e recusas).
Precisao = dos campos que o metodo PREENCHEU, quantos estao certos (dado errado
no cadastro e pior do que campo vazio para revisao humana)."""
import json, sys
import pandas as pd
from src.evaluation.metrics import exact_match
from src.methods.validacao import validar
from src.utils.config import GROUND_TRUTH_CSV, RAW_RESULTS_DIR, METRICS_DIR, CAMPOS_AVALIADOS

gt = pd.read_csv(GROUND_TRUTH_CSV).set_index("image_id")


def avaliar(nome, campos_por_img):
    linhas = []
    for iid, g in gt.iterrows():
        c = campos_por_img.get(iid, {}) or {}
        for f in CAMPOS_AVALIADOS:
            p = c.get(f) or ""
            linhas.append({"cenario": nome, "difficulty": g.difficulty, "campo": f,
                           "preenchido": bool(p), "acerto": exact_match(p, str(g[f]))})
    d = pd.DataFrame(linhas)
    r = {"cenario": nome, "exact_match_pct": 100 * d.acerto.mean(),
         "precisao_pct": 100 * d[d.preenchido].acerto.mean() if d.preenchido.any() else 0,
         "campos_vazios_pct": 100 * (~d.preenchido).mean()}
    for k in ("easy", "medium", "hard"):
        r[f"{k}_pct"] = 100 * d[d.difficulty == k].acerto.mean()
    return r, d


def carregar(arq):
    return {r["image_id"]: r.get("campos") or {} for r in json.load(open(RAW_RESULTS_DIR / arq))}


cen = [("Tesseract (Sprint 3, re-executado)", carregar("tesseract.json")),
       ("Tesseract (Sprint 3) + so validacao", {k: validar(v) for k, v in carregar("tesseract.json").items()}),
       ("Tesseract v2 (Sprint 4)", carregar("tesseract_v2.json")),
       ("Multimodal (Sprint 3)", carregar("multimodal_vision.json")),
       ("Multimodal (Sprint 3) + validacao", {k: validar(v) for k, v in carregar("multimodal_vision.json").items()})]
res, det = zip(*[avaliar(n, c) for n, c in cen])
tab = pd.DataFrame(res).round(1)
METRICS_DIR.mkdir(parents=True, exist_ok=True)
tab.to_csv(METRICS_DIR / "sprint4_comparativo.csv", index=False)
pd.concat(det).groupby(["cenario", "campo"]).acerto.mean().mul(100).round(1).unstack(0).to_csv(METRICS_DIR / "sprint4_por_campo.csv")
print(tab.to_string(index=False))
