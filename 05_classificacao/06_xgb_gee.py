"""Conversão de um XGBoost binário (trigo × demais) para ee.Classifier.decisionTreeEnsemble.

O GEE não tem XGBoost. As árvores são reescritas no formato de texto aceito pelo decisionTree
("n) variável<=limiar n perda valor", com " *" nas folhas; filhos de n são 2n e 2n+1). Em modo
REGRESSION, o ensemble devolve a média das folhas; a margem do XGBoost é
    margem = base_margin + n_árvores · média,  probabilidade = 1 / (1 + e^(−margem)).
Folhas são escritas sempre com casa decimal (folhas inteiras são lidas como classe).

Correspondências:
  - XGBoost manda para a esquerda se x < limiar; o GEE, se x <= limiar. Para valores float32,
    x < t  <=>  x <= nextafter(float32(t), −inf).
  - Faltantes: o GEE mascara a saída se uma variável estiver mascarada. O modelo é treinado com os
    faltantes substituídos por FALTANTE e a imagem recebe unmask(FALTANTE) nas variáveis.

Uso como módulo:
  arvores = arvores_gee(modelo, nomes_gee); prob = probabilidade(imagem, arvores, base_margin)
Teste (compara a margem local com a do GEE em 300 glebas):
  python 05_classificacao/06_xgb_gee.py
"""

from __future__ import annotations

import json

import ee
import numpy as np

FALTANTE = -999.0


def _limiar(t: float) -> float:
    return float(np.nextafter(np.float32(t), np.float32(-np.inf)))


def _num(v: float) -> str:
    s = repr(float(v))
    return s if any(c in s for c in ".e") else s + ".0"


def arvores_gee(modelo, nomes: list[str]) -> list[str]:
    """Uma string por árvore. `nomes`: nome da banda no GEE para cada coluna do treino (na ordem)."""
    dump = modelo.get_booster().get_dump(dump_format="json")
    saida = []
    for arv in dump:
        linhas = []

        def visita(no: dict, n: int, prof: int, regra: str) -> None:
            ind = "  " * prof
            if "leaf" in no:
                linhas.append(f"{ind}{n}) {regra} 1 0 {_num(no['leaf'])} *")
                return
            linhas.append(f"{ind}{n}) {regra} 1 0 0.0")
            j = int(no["split"][1:]) if no["split"].startswith("f") else nomes.index(no["split"])
            b, t = nomes[j], _limiar(no["split_condition"])
            filhos = {c["nodeid"]: c for c in no["children"]}
            visita(filhos[no["yes"]], 2 * n, prof + 1, f"{b}<={t!r}")
            visita(filhos[no["no"]], 2 * n + 1, prof + 1, f"{b}>{t!r}")

        raiz = json.loads(arv)
        if "leaf" in raiz:  # árvore com só a raiz
            linhas = ["1) root 1 0 0.0", f"  2) {nomes[0]}<=1e30 1 0 {_num(raiz['leaf'])} *",
                      f"  3) {nomes[0]}>1e30 1 0 {_num(raiz['leaf'])} *"]
        else:
            # a raiz no formato do GEE não tem regra; os filhos da raiz XGBoost viram 2 e 3
            linhas.append("1) root 1 0 0.0")
            j = int(raiz["split"][1:]) if raiz["split"].startswith("f") else nomes.index(raiz["split"])
            b, t = nomes[j], _limiar(raiz["split_condition"])
            filhos = {c["nodeid"]: c for c in raiz["children"]}
            visita(filhos[raiz["yes"]], 2, 1, f"{b}<={t!r}")
            visita(filhos[raiz["no"]], 3, 1, f"{b}>{t!r}")
        saida.append("\n".join(linhas))
    return saida


def base_margin(modelo) -> float:
    cfg = json.loads(modelo.get_booster().save_config())
    p = float(cfg["learner"]["learner_model_param"]["base_score"].strip("[]"))
    return float(np.log(p / (1 - p)))


def margem(imagem: ee.Image, arvores: list[str], base: float, nomes: list[str]) -> ee.Image:
    clf = ee.Classifier.decisionTreeEnsemble(arvores).setOutputMode("REGRESSION")
    x = imagem.select(nomes).unmask(FALTANTE)
    return x.classify(clf).multiply(len(arvores)).add(base).rename("margem")


def probabilidade(imagem: ee.Image, arvores: list[str], base: float, nomes: list[str]) -> ee.Image:
    m = margem(imagem, arvores, base, nomes)
    return ee.Image(1).divide(m.multiply(-1).exp().add(1)).rename("p_trigo")


def main() -> None:
    import importlib.util
    from pathlib import Path

    import pandas as pd
    from sklearn.utils.class_weight import compute_sample_weight
    from xgboost import XGBClassifier

    raiz = Path(__file__).resolve().parents[1]
    s = importlib.util.spec_from_file_location("jf", raiz / "05_classificacao" / "05_c1_janela_fixa.py")
    jf = importlib.util.module_from_spec(s)
    s.loader.exec_module(jf)
    c1 = jf.c1
    ee.Initialize(project="mapbiomas-brazil")

    w = c1.carregar(2019, jf.metricas_fixas(2019))
    cols = [f"{v}|{f}" for v in c1.rf_mod.OPTICO for f in c1.rf_mod.FASES] + c1.FEN_OPT
    nomes = [c.replace("|", "__") for c in cols]
    X, y = w[cols].fillna(FALTANTE).astype("float32"), (w["classe"] == "trigo").astype(int)
    m = XGBClassifier(n_estimators=300, max_depth=6, learning_rate=0.1, subsample=0.8, colsample_bytree=0.6,
                      tree_method="hist", n_jobs=4, random_state=42)
    m.fit(X.to_numpy(), y, sample_weight=compute_sample_weight("balanced", y))  # nomes f0, f1, ...: índice da coluna
    arv = arvores_gee(m, nomes)
    base = base_margin(m)
    print(f"{len(arv)} árvores; {sum(len(a) for a in arv) / 1e6:.2f} MB de texto; base_margin {base:.4f}")

    amostra = X.sample(300, random_state=0)
    local = m.predict(amostra.to_numpy(), output_margin=True)
    feats = [ee.Feature(None, {n: float(v) for n, v in zip(nomes, row)}) for row in amostra.values]
    clf = ee.Classifier.decisionTreeEnsemble(arv).setOutputMode("REGRESSION")
    res = ee.FeatureCollection(feats).classify(clf, "media").aggregate_array("media").getInfo()
    gee = np.array(res) * len(arv) + base
    print(f"margem local × GEE: dif. máx. {np.abs(gee - local).max():.2e}; "
          f"classe diferente em {int(((gee > 0) != (local > 0)).sum())} de {len(local)}")


if __name__ == "__main__":
    main()
