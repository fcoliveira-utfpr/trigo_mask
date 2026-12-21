"""C1 só Landsat (30 m) por gleba, 2017–2025: base do classificador da ponte Landsat (safras 2017–2018).

Mesmas glebas, rótulos e protocolo do C1 multissafra (01_c1_multissafra.py), trocando o Sentinel-2 pelo Landsat:
  - índices Landsat: NDVI, EVI, NDPI (vermelho/SWIR1, α = 0,74), LSWI, PSRI_nir = (vermelho − azul)/NIR
    (sem borda do vermelho) e NBR2 = (SWIR1 − SWIR2)/(SWIR1 + SWIR2), que substitui o NDRE;
    observação válida: frac_valida ≥ 0,8; datas repetidas (cenas sobrepostas) agregadas pela média;
  - emergência, pico e maturação calculados na série Landsat (o classificador Landsat não usa o Sentinel-2);
  - rótulos: os mesmos do C1 (classes de inverno só coerentes pela eq. 8 do Sentinel-2/Sentinel-1),
    porque o filtro é curadoria dos rótulos de treino e não depende do sensor que será classificado;
  - compósitos das 6 fases alinhados à emergência + datas fenológicas; XGBoost (C1c) e RF (C1a)
    com as configurações escolhidas no C1; esquemas "blocos" e "safra+blocos".

Variantes:
  landsat           todas as plataformas disponíveis (L7 + L8 + L9; revisita ~8 dias)
  landsat_1plat     só Landsat 8 (16 dias), análogo às safras com uma plataforma (2012; L7 SLC-off isolado)
  s2                referência: Sentinel-2 só óptico nas mesmas glebas

Saídas (dados/intermediarios/classificacao/):
  c1_landsat.csv (F1/precisão/revocação do trigo por safra, variante, modelo e esquema)
  dados/intermediarios/series/<ano>_S1/metricas_landsat.parquet

Uso:
  python 05_classificacao/03_c1_landsat.py
"""

from __future__ import annotations

import importlib.util
from pathlib import Path

import numpy as np
import pandas as pd

RAIZ = Path(__file__).resolve().parents[1]


def _mod(nome: str, rel: str):
    s = importlib.util.spec_from_file_location(nome, RAIZ / rel)
    m = importlib.util.module_from_spec(s)
    s.loader.exec_module(m)
    return m


an = _mod("analise", "02_gee_compositos/02_analise_series_piloto.py")
c1 = _mod("c1", "05_classificacao/01_c1_multissafra.py")

SERIES = c1.SERIES
VARS_LS = ("NDVI", "EVI", "NDPI", "PSRI", "LSWI", "NBR2")
FASES = {"estabelecimento": (0, 20), "perfilhamento": (20, 40), "alongamento": (40, 55),
         "espigamento": (55, 75), "enchimento": (75, 95), "maturacao": (95, 125)}
CFG = {"RF": {"min_samples_leaf": 2, "max_features": 0.3}, "XGB": {"max_depth": 6, "learning_rate": 0.1}}
VAZIO_S1 = pd.DataFrame(columns=["gid", "data", "Rpol", "passagem", "orbita"])
# Roy et al. (2016), tabela 2: regressão OLS ETM+ -> OLI (reflectância de superfície), por banda:
# OLI = a + b · ETM+. Aplicada também ao TM (Landsat 5), que é radiometricamente próximo do ETM+.
ROY_A = {"blue": 0.0003, "green": 0.0088, "red": 0.0061, "nir": 0.0412, "swir1": 0.0254, "swir2": 0.0172}
ROY_B = {"blue": 0.8474, "green": 0.8483, "red": 0.9047, "nir": 0.8462, "swir1": 0.8937, "swir2": 0.9071}
BANDAS = list(ROY_A)


def indices_landsat(ls: pd.DataFrame, sensores: set[str] | None = None, harmonizar: bool = False) -> pd.DataFrame:
    ls = ls[ls["frac_valida"] >= an.FRAC_VALIDA_MIN].copy()
    if sensores:
        ls = ls[ls["sensor"].isin(sensores)]
    if harmonizar:  # TM/ETM+ -> OLI; linear, logo vale também para a média da gleba
        tm_etm = ls["sensor"].isin(["LT05", "LE07"])
        for bd in BANDAS:
            ls.loc[tm_etm, bd] = ROY_A[bd] + ROY_B[bd] * ls.loc[tm_etm, bd]
    ls["data"] = pd.to_datetime(ls["data"])
    ls = ls.groupby(["gid", "data"], as_index=False)[["blue", "green", "red", "nir", "swir1", "swir2"]].mean()
    b, r, n, s1, s2 = ls["blue"], ls["red"], ls["nir"], ls["swir1"], ls["swir2"]
    ls["NDVI"] = (n - r) / (n + r)
    ls["EVI"] = 2.5 * (n - r) / (n + 6 * r - 7.5 * b + 1)
    mix = an.ALFA_NDPI * r + (1 - an.ALFA_NDPI) * s1
    ls["NDPI"] = (n - mix) / (n + mix)
    ls["PSRI"] = (r - b) / n
    ls["LSWI"] = (n - s1) / (n + s1)
    ls["NBR2"] = (s1 - s2) / (s1 + s2)
    return ls


def tabela_ano(ano: int, sensores: set[str] | None, harmonizar: bool = False,
               janela_fixa: bool = False, plantio_janela: dict | None = None) -> pd.DataFrame:
    """Tabela por gleba. Rótulos filtrados pela coerência do Sentinel-2/Sentinel-1 quando existe
    (2017+); nas safras sem Sentinel-2 (2016), pela coerência óptica da série Landsat completa."""
    d = SERIES / f"{ano}_S1"
    amostra = pd.read_parquet(d / "amostra.parquet")
    ls = indices_landsat(pd.read_parquet(d / "landsat.parquet"), sensores, harmonizar)
    m, c = an.metricas(amostra, ls, VAZIO_S1, ano, VARS_LS, janela_fixa, plantio_janela)
    if sensores is None and not harmonizar and not janela_fixa and plantio_janela is None:
        m.to_parquet(d / "metricas_landsat.parquet", index=False)
    if (d / "metricas_glebas.parquet").exists():
        rot = pd.read_parquet(d / "metricas_glebas.parquet", columns=["gid", "coerente"])
    else:
        rot = pd.read_parquet(d / "metricas_landsat.parquet", columns=["gid", "coerente"])
    m = m.drop(columns="coerente").merge(rot, on="gid")
    m = m[m["t_emergencia"].notna() & (~m["classe"].isin(c1.INVERNO) | m["coerente"]) & m["classe"].isin(c1.CLASSES)]

    reg = pd.concat([pd.DataFrame({"gid": gid, "data": c["grade"], **{v: c[v][gid] for v in VARS_LS}})
                     for gid in m["gid"]], ignore_index=True)
    reg = reg.merge(m[["gid", "t_emergencia"]], on="gid")
    reg["dae"] = (reg["data"] - reg["t_emergencia"]).dt.days
    partes = []
    for fase, (a, b) in FASES.items():
        o = reg[(reg["dae"] >= a) & (reg["dae"] < b)].groupby("gid")[list(VARS_LS)].mean()
        o.columns = [f"{v}|{fase}" for v in o.columns]
        partes.append(o)
    w = pd.concat(partes, axis=1).reset_index()
    f = m[["gid", "classe", "bloco_50km", "t_emergencia", "t_pico", "t_maturacao", "delta_NDVI", "NDVI_max"]].copy()
    for col in ("t_emergencia", "t_pico", "t_maturacao"):
        f[f"{col}_doy"] = f[col].dt.dayofyear
    f["dur"] = (f["t_maturacao"] - f["t_emergencia"]).dt.days
    return f[["gid", "classe", "bloco_50km"] + c1.FEN_OPT].merge(w, on="gid").assign(ano=ano)


def avaliar(w: pd.DataFrame, cols: list[str], nome: str) -> list[pd.DataFrame]:
    w = w.reset_index(drop=True)
    w["dobra"] = w["bloco_50km"].map(c1.dobra_do_bloco)
    res = []
    for tipo, cfg in CFG.items():
        for esquema in ("blocos", "safra+blocos"):
            r = c1.metricas(w, c1.validar(w, cols, tipo, cfg, esquema)).assign(
                variante=nome, modelo=tipo, esquema=esquema, n_glebas=len(w))
            res.append(r)
            print(f"{nome:14s} {tipo:3s} {esquema:13s} F1 = {r.iloc[-1]['F1']:.3f} ({len(w)} glebas)", flush=True)
    return res


def main() -> None:
    c1.SAIDA.mkdir(parents=True, exist_ok=True)
    anos = sorted(int(p.name[:4]) for p in SERIES.glob("*_S1")
                  if (p / "landsat.parquet").exists() and (p / "metricas_glebas.parquet").exists())
    print(f"Safras com Landsat: {anos}")
    cols_ls = [f"{v}|{f}" for v in VARS_LS for f in FASES] + c1.FEN_OPT

    wl = pd.concat([tabela_ano(a, None) for a in anos], ignore_index=True)
    wl1 = pd.concat([tabela_ano(a, {"LC08"}) for a in anos], ignore_index=True)
    ws2 = pd.concat([c1.carregar(a) for a in anos], ignore_index=True)
    cols_s2 = [f"{v}|{f}" for v in c1.rf_mod.OPTICO for f in c1.rf_mod.FASES] + c1.FEN_OPT

    # comparação justa: mesmas glebas nas três variantes
    comuns = set(wl["gid"]) & set(wl1["gid"]) & set(ws2["gid"])
    print(f"Glebas: Landsat {len(wl)}, só L8 {len(wl1)}, S2 {len(ws2)}; comuns {len(comuns)}")
    res = []
    for nome, w, cols in (("landsat", wl, cols_ls), ("landsat_1plat", wl1, cols_ls), ("s2", ws2, cols_s2)):
        res += avaliar(w[w["gid"].isin(comuns)], cols, nome)
    res += avaliar(wl, cols_ls, "landsat_todas")  # todas as glebas com fenologia Landsat
    r = pd.concat(res)
    r.to_csv(c1.SAIDA / "c1_landsat.csv", index=False)
    print(r.pivot_table(index="ano", columns=["variante", "modelo", "esquema"], values="F1").round(3).to_string())


if __name__ == "__main__":
    main()
