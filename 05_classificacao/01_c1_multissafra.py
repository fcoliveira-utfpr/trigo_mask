"""Etapa (vii) - C1 multissafra por gleba: RF (C1a) × XGBoost (C1c), com e sem radar.

Decisões de docs/decisoes.md ("Extensão a 2017–2025"):
  - treino com todas as safras juntas; compósitos das 6 fases alinhados à emergência + datas fenológicas;
  - versão só óptico (todas as safras) e versão óptico+radar (safras com Sentinel-1: 2017–2021 e 2025+);
  - classes de inverno só coerentes (eq. 8); multiclasse agregada em trigo / não trigo.

Validação (os blocos de 50 km recebem uma dobra fixa, igual em todas as safras, para que a mesma
área nunca esteja no treino e no teste):
  "blocos"       treino em todas as safras, blocos da dobra k fora  -> mapas das safras com rótulos (2017+)
  "safra+blocos" treino nas outras safras E fora dos blocos da dobra k -> retroação (safras sem rótulos)

Ajuste do RF (min_samples_leaf × max_features) e do XGBoost (profundidade 4 ou 6, taxa 0,1) no esquema "blocos",
só óptico; a melhor configuração de cada um segue para as demais avaliações.

Saídas (dados/intermediarios/classificacao/):
  c1_ajuste.csv, c1_multissafra.csv (F1/precisão/revocação do trigo por safra), c1_confusao_<versao>.csv

Uso:
  python 05_classificacao/01_c1_multissafra.py [--rapido]
"""

from __future__ import annotations

import argparse
import importlib.util
import zlib
from pathlib import Path

import numpy as np
import pandas as pd
from joblib import Parallel, delayed
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import confusion_matrix, f1_score, precision_score, recall_score
from sklearn.preprocessing import LabelEncoder
from sklearn.utils.class_weight import compute_sample_weight
from xgboost import XGBClassifier

RAIZ = Path(__file__).resolve().parents[1]
_s = importlib.util.spec_from_file_location("rf", RAIZ / "04_selecao" / "01_rf_fases_piloto.py")
rf_mod = importlib.util.module_from_spec(_s)
_s.loader.exec_module(rf_mod)

SERIES = RAIZ / "dados" / "intermediarios" / "series"
SAIDA = RAIZ / "dados" / "intermediarios" / "classificacao"
ANOS_RADAR = {2017, 2018, 2019, 2020, 2021, 2025}
INVERNO = ["trigo", "aveia", "cevada", "canola", "triticale", "centeio"]
CLASSES = ["trigo", "aveia", "cevada", "canola", "milho_2safra", "irrigada_inverno", "triticale", "outras_inverno"]
FEN_OPT = ["t_emergencia_doy", "t_pico_doy", "t_maturacao_doy", "dur", "delta_NDVI", "NDVI_max"]
FEN_RAD = ["t_colheita_radar_dae", "t_Rpol_max_dae"]
N_DOBRAS = 5
SEMENTE = 42
PROCESSOS = 4  # paralelismo por dobra; cada modelo usa 1 thread (o XGBoost multithread é mais lento no macOS)


def carregar(ano: int, m: pd.DataFrame | None = None) -> pd.DataFrame:
    """Tabela por gleba. `m`: métricas alternativas (ex.: fenologia com janela fixa); padrão, as do script 02."""
    d = SERIES / f"{ano}_S1"
    if m is None:
        m = pd.read_parquet(d / "metricas_glebas.parquet")
    m = m[m["t_emergencia"].notna() & (~m["classe"].isin(INVERNO) | m["coerente"]) & m["classe"].isin(CLASSES)]
    reg = pd.read_parquet(d / "series_regulares_s2.parquet")
    s1 = pd.read_parquet(d / "s1_preparado.parquet")
    w = rf_mod.tabela(m, reg, s1, m.set_index("gid")["t_emergencia"])
    f = m[["gid", "t_emergencia", "t_pico", "t_maturacao", "t_colheita_radar", "t_Rpol_max",
           "delta_NDVI", "NDVI_max"]].copy()
    for c in ("t_emergencia", "t_pico", "t_maturacao"):
        f[f"{c}_doy"] = f[c].dt.dayofyear
    f["dur"] = (f["t_maturacao"] - f["t_emergencia"]).dt.days
    for c in ("t_colheita_radar", "t_Rpol_max"):
        f[f"{c}_dae"] = (f[c] - f["t_emergencia"]).dt.days
    return w.merge(f[["gid"] + FEN_OPT + FEN_RAD], on="gid").assign(ano=ano)


def dobra_do_bloco(bloco) -> int:
    return zlib.crc32(str(bloco).encode()) % N_DOBRAS


def modelo(tipo: str, cfg: dict):
    if tipo == "RF":
        return RandomForestClassifier(n_estimators=300, class_weight="balanced", n_jobs=1,
                                      random_state=SEMENTE, **cfg)
    return XGBClassifier(n_estimators=300, subsample=0.8, colsample_bytree=0.6, tree_method="hist",
                         n_jobs=1, random_state=SEMENTE, **cfg)


def prever(tipo: str, cfg: dict, treino: pd.DataFrame, teste: pd.DataFrame, cols: list[str]) -> np.ndarray:
    if tipo == "RF":
        med = treino[cols].median()
        m = modelo(tipo, cfg).fit(treino[cols].fillna(med), treino["classe"])
        return m.predict(teste[cols].fillna(med))
    le = LabelEncoder().fit(treino["classe"])
    m = modelo(tipo, cfg).fit(treino[cols], le.transform(treino["classe"]),
                              sample_weight=compute_sample_weight("balanced", treino["classe"]))
    return le.inverse_transform(m.predict(teste[cols]))  # XGBoost trata faltantes nativamente


def validar(w: pd.DataFrame, cols: list[str], tipo: str, cfg: dict, esquema: str) -> np.ndarray:
    pred = np.empty(len(w), dtype=object)
    anos = sorted(w["ano"].unique()) if esquema == "safra+blocos" else [None]
    tarefas = []
    for ano in anos:
        for k in range(N_DOBRAS):
            te = ((w["dobra"] == k) & (True if ano is None else w["ano"] == ano)).values
            tr = ((w["dobra"] != k) & (True if ano is None else w["ano"] != ano)).values
            if te.any():
                tarefas.append((tr, te))
    saidas = Parallel(n_jobs=PROCESSOS)(delayed(prever)(tipo, cfg, w[tr], w[te], cols) for tr, te in tarefas)
    for (_, te), p in zip(tarefas, saidas):
        pred[te] = p
    return pred


def metricas(w: pd.DataFrame, pred: np.ndarray) -> pd.DataFrame:
    linhas = []
    for ano, idx in list(w.groupby("ano").indices.items()) + [("todas", np.arange(len(w)))]:
        y, p = w["classe"].values[idx] == "trigo", pred[idx] == "trigo"
        linhas.append({"ano": ano, "n_trigo": int(y.sum()), "F1": f1_score(y, p),
                       "precisao": precision_score(y, p), "revocacao": recall_score(y, p)})
    return pd.DataFrame(linhas)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--rapido", action="store_true", help="sem ajuste de hiperparâmetros")
    args = ap.parse_args()
    SAIDA.mkdir(parents=True, exist_ok=True)

    anos = sorted(int(p.name[:4]) for p in SERIES.glob("*_S1") if (p / "metricas_glebas.parquet").exists())
    w = pd.concat([carregar(a) for a in anos], ignore_index=True)
    w["dobra"] = w["bloco_50km"].map(dobra_do_bloco)
    print(f"Safras {anos}: {len(w)} glebas")
    print(w.groupby(["ano", "classe"]).size().unstack(fill_value=0).to_string())

    opt = [f"{v}|{f}" for v in rf_mod.OPTICO for f in rf_mod.FASES] + FEN_OPT
    rad = opt + [f"{v}|{f}" for v in rf_mod.RADAR for f in rf_mod.FASES] + FEN_RAD
    versoes = {"optico": (w, opt), "optico+radar": (w[w["ano"].isin(ANOS_RADAR)].reset_index(drop=True), rad)}

    # ajuste (esquema blocos, só óptico)
    grades = {"RF": [{"min_samples_leaf": l, "max_features": f} for l in (1, 2, 5) for f in ("sqrt", 0.3)],
              "XGB": [{"max_depth": d, "learning_rate": 0.1} for d in (4, 6)]}
    if args.rapido:
        grades = {"RF": [{"min_samples_leaf": 2, "max_features": "sqrt"}],
                  "XGB": [{"max_depth": 6, "learning_rate": 0.1}]}
    aj, melhor = [], {}
    for tipo, grade in grades.items():
        for cfg in grade:
            f1 = metricas(w, validar(w, opt, tipo, cfg, "blocos")).query("ano == 'todas'")["F1"].iloc[0]
            aj.append({"modelo": tipo, "cfg": str(cfg), "F1": f1})
            print(f"ajuste {tipo} {cfg}: F1 = {f1:.3f}", flush=True)
        melhor[tipo] = max(grade, key=lambda c: next(a["F1"] for a in aj if a["modelo"] == tipo and a["cfg"] == str(c)))
    pd.DataFrame(aj).to_csv(SAIDA / "c1_ajuste.csv", index=False)

    res = []
    for nome_v, (wv, cols) in versoes.items():
        for tipo, cfg in melhor.items():
            for esquema in ("blocos", "safra+blocos"):
                pred = validar(wv, cols, tipo, cfg, esquema)
                r = metricas(wv, pred).assign(versao=nome_v, modelo=tipo, cfg=str(cfg), esquema=esquema)
                res.append(r)
                print(f"{nome_v:13s} {tipo:3s} {esquema:13s} F1 = {r.iloc[-1]['F1']:.3f}", flush=True)
                if esquema == "blocos" and tipo == "RF":
                    cl = [c for c in CLASSES if c in set(wv["classe"])]
                    cm = pd.DataFrame(confusion_matrix(wv["classe"], pred, labels=cl), index=cl, columns=cl)
                    cm.index.name = "referência \\ predito"
                    cm.to_csv(SAIDA / f"c1_confusao_{nome_v}.csv")
    r = pd.concat(res)
    r.to_csv(SAIDA / "c1_multissafra.csv", index=False)
    print(r.pivot_table(index="ano", columns=["versao", "modelo", "esquema"], values="F1").round(3).to_string())


if __name__ == "__main__":
    main()
