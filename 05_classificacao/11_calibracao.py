"""Calibração da probabilidade do mapa e escolha do limiar (XGBoost binário trigo × demais).

Mesmo modelo e mesma tabela de treino do mapa (08_mapa_piloto.py: glebas do SICOR + fundo do MapBiomas,
janela municipal, faltantes = −999, pesos balanceados). Probabilidades fora da dobra pelas 5 dobras
espaciais de blocos de 50 km (esquema "blocos"), arredondadas a 0–100 como no asset (uint8).

  - calibração: regressão isotônica de p (0–100) -> frequência observada de trigo, na composição da
    amostra (sem pesos); vira uma tabela de 101 valores aplicável no GEE (remap de p_trigo);
  - limiares: (a) máximo F1; (b) precisão = revocação (comissão = omissão, área do trigo sem viés na amostra);
    estabilidade por safra; métricas com 0,5 (o limiar dos pilotos) para comparação;
  - confiabilidade: Brier e ECE (10 faixas) antes e depois, com a calibração ajustada fora da dobra
    (isotônica ajustada nas outras 4 dobras) para não avaliar no próprio ajuste.

Saídas (dados/intermediarios/classificacao/):
  calibracao_<versao>_oof.parquet  (p fora da dobra por amostra)
  calibracao_<versao>_tabela.csv   (p bruto 0–100 -> p calibrado 0–100)
  calibracao_limiares.csv          (métricas por versão, limiar e safra)
Uso:   python 05_classificacao/11_calibracao.py
"""

from __future__ import annotations

import importlib.util
from pathlib import Path

import numpy as np
import pandas as pd
from joblib import Parallel, delayed
from sklearn.isotonic import IsotonicRegression
from sklearn.metrics import f1_score, precision_score, recall_score
from sklearn.utils.class_weight import compute_sample_weight
from xgboost import XGBClassifier

RAIZ = Path(__file__).resolve().parents[1]
_s = importlib.util.spec_from_file_location("mp", RAIZ / "05_classificacao" / "08_mapa_piloto.py")
mp = importlib.util.module_from_spec(_s)
_s.loader.exec_module(mp)
c1, xg, jf = mp.c1, mp.xg, mp.jf


def ajustar_prever(tr: pd.DataFrame, te: pd.DataFrame, cols: list[str]) -> np.ndarray:
    X = tr[cols].fillna(xg.FALTANTE).astype("float32").to_numpy()
    y = tr["classe"].eq("trigo").astype(int).to_numpy()
    m = XGBClassifier(n_estimators=300, max_depth=6, learning_rate=0.1, subsample=0.8, colsample_bytree=0.6,
                      tree_method="hist", n_jobs=1, random_state=42)
    m.fit(X, y, sample_weight=compute_sample_weight("balanced", y))
    return m.predict_proba(te[cols].fillna(xg.FALTANTE).astype("float32").to_numpy())[:, 1]


def oof(w: pd.DataFrame, cols: list[str]) -> np.ndarray:
    ks = range(c1.N_DOBRAS)
    saidas = Parallel(n_jobs=c1.PROCESSOS)(
        delayed(ajustar_prever)(w[w["dobra"] != k], w[w["dobra"] == k], cols) for k in ks)
    p = np.empty(len(w))
    for k, s in zip(ks, saidas):
        p[(w["dobra"] == k).values] = s
    return np.round(p * 100)


def tabela_isotonica(p: np.ndarray, y: np.ndarray) -> np.ndarray:
    iso = IsotonicRegression(y_min=0, y_max=1, out_of_bounds="clip").fit(p, y)
    return np.round(iso.predict(np.arange(101)) * 100)


def confiabilidade(p01: np.ndarray, y: np.ndarray) -> tuple[float, float]:
    brier = float(np.mean((p01 - y) ** 2))
    faixa = np.minimum((p01 * 10).astype(int), 9)
    ece = sum(abs(p01[faixa == b].mean() - y[faixa == b].mean()) * (faixa == b).mean()
              for b in range(10) if (faixa == b).any())
    return brier, float(ece)


def met(y: np.ndarray, pred: np.ndarray) -> dict:
    return {"F1": f1_score(y, pred), "precisao": precision_score(y, pred, zero_division=0),
            "revocacao": recall_score(y, pred), "razao_area": pred.sum() / y.sum()}


def main() -> None:
    linhas = []
    for versao, radar in (("s2", False), ("s2r", True)):
        anos = sorted(c1.ANOS_RADAR) if radar else jf.ANOS_S2
        w, cols = mp.tabela_treino(anos, radar)
        w = w.reset_index(drop=True)
        y = w["classe"].eq("trigo").astype(int).to_numpy()
        p = oof(w, cols)
        w[["classe", "bloco_50km", "ano", "dobra"]].assign(p_oof=p).to_parquet(
            c1.SAIDA / f"calibracao_{versao}_oof.parquet")

        tab = tabela_isotonica(p, y)
        pd.DataFrame({"p_bruto": np.arange(101), "p_calibrado": tab.astype(int)}).to_csv(
            c1.SAIDA / f"calibracao_{versao}_tabela.csv", index=False)
        # calibração avaliada fora da dobra
        pc = np.empty(len(w))
        for k in range(c1.N_DOBRAS):
            te = (w["dobra"] == k).values
            pc[te] = tabela_isotonica(p[~te], y[~te])[p[te].astype(int)]
        b0, e0 = confiabilidade(p / 100, y)
        b1, e1 = confiabilidade(pc / 100, y)
        print(f"\n[{versao}] {len(w)} amostras, {y.mean():.1%} trigo | Brier {b0:.3f} -> {b1:.3f}; "
              f"ECE {e0:.3f} -> {e1:.3f}")

        # limiares no p bruto (a calibração é monotônica: limiar no bruto equivale a limiar no calibrado)
        grade = np.arange(5, 96)
        f1s = np.array([f1_score(y, p >= t) for t in grade])
        t_f1 = int(grade[f1s.argmax()])
        dif = np.array([precision_score(y, p >= t, zero_division=0) - recall_score(y, p >= t) for t in grade])
        t_pr = int(grade[np.abs(dif).argmin()])
        print(f"limiar máx. F1 = {t_f1} (calibrado {tab[t_f1]:.0f}); precisão = revocação em {t_pr} "
              f"(calibrado {tab[t_pr]:.0f})")
        for nome, t in (("0,5", 50), ("max_F1", t_f1), ("prec=rev", t_pr)):
            for ano, idx in list(w.groupby("ano").indices.items()) + [("todas", np.arange(len(w)))]:
                linhas.append({"versao": versao, "criterio": nome, "limiar_bruto": t,
                               "limiar_calibrado": int(tab[t]), "ano": ano, **met(y[idx], p[idx] >= t)})
        # limiar ótimo por safra (estabilidade)
        por_safra = {a: int(grade[np.argmax([f1_score(y[i], p[i] >= t) for t in grade])])
                     for a, i in w.groupby("ano").indices.items()}
        print("limiar máx. F1 por safra:", por_safra)

    r = pd.DataFrame(linhas)
    r.to_csv(c1.SAIDA / "calibracao_limiares.csv", index=False)
    print("\n" + r[r["ano"] == "todas"].drop(columns="ano").round(3).to_string(index=False))
    print("\nF1 por safra:")
    print(r.pivot_table(index="ano", columns=["versao", "criterio"], values="F1").round(3).to_string())


if __name__ == "__main__":
    main()
