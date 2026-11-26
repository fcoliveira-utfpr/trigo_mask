"""Fenologia sem o SICOR: custo de trocar a janela ancorada no plantio previsto por uma janela fixa.

As variáveis do C1 (fases alinhadas à emergência + datas fenológicas) usavam a busca do pico do NDVI
ancorada no plantio previsto da gleba (SICOR). No mapa por pixel e na retroação não há essa data, e a
fenologia precisa ser calculada com uma janela fixa (pico de 1/abr a 30/nov; colheita do radar após a
emergência). Este script refaz as métricas com a janela fixa e compara o F1 do trigo (XGBoost C1c).

Rótulos: os mesmos (coerência da eq. 8 calculada com o plantio previsto, que é curadoria).

Janelas: ancorada no plantio previsto (referência), fixa (1/abr–30/nov) e municipal (climatologia do
plantio do trigo, 01_sicor_glebas/04_climatologia_plantio.py).
Versões: S2 só óptico, S2 + radar (safras com Sentinel-1) e Landsat (retroação; 2016–2025).
Saída: dados/intermediarios/classificacao/c1_janela_fixa.csv e
       dados/intermediarios/series/<ano>_S1/metricas_glebas_fixa.parquet

Uso:
  python 05_classificacao/05_c1_janela_fixa.py
"""

from __future__ import annotations

import importlib.util
from pathlib import Path

import pandas as pd

RAIZ = Path(__file__).resolve().parents[1]
_s = importlib.util.spec_from_file_location("c1l", RAIZ / "05_classificacao" / "03_c1_landsat.py")
c1l = importlib.util.module_from_spec(_s)
_s.loader.exec_module(c1l)
c1, an = c1l.c1, c1l.an

ANOS_S2 = list(range(2017, 2026))
ANOS_LS = list(range(2016, 2026))


def metricas_fixas(ano: int) -> pd.DataFrame:
    d = c1.SERIES / f"{ano}_S1"
    arq = d / "metricas_glebas_fixa.parquet"
    if arq.exists():
        return pd.read_parquet(arq)
    amostra = pd.read_parquet(d / "amostra.parquet")
    s2 = an.indices(pd.read_parquet(d / "s2.parquet"))
    s1 = pd.read_parquet(d / "s1_preparado.parquet")
    m, _ = an.metricas(amostra, s2, s1, ano, janela_fixa=True)
    orig = pd.read_parquet(d / "metricas_glebas.parquet", columns=["gid", "coerente"])
    m = m.drop(columns="coerente").merge(orig, on="gid")
    m.to_parquet(arq, index=False)
    return m


CLIMA = c1.RAIZ / "dados" / "intermediarios" / "sicor" / "climatologia_plantio_municipio.parquet"


def plantio_municipal(ano: int, amostra: pd.DataFrame) -> dict:
    """Plantio da climatologia municipal (01_sicor_glebas/04_climatologia_plantio.py) para cada gleba."""
    clima = pd.read_parquet(CLIMA).set_index("cod_mun")["doy_plantio"]
    doy = amostra["cod_mun"].astype(int).map(clima)
    datas = pd.Timestamp(f"{ano}-01-01") + pd.to_timedelta(doy - 1, unit="D")
    return dict(zip(amostra["gid"], datas))


def metricas_municipais(ano: int) -> pd.DataFrame:
    d = c1.SERIES / f"{ano}_S1"
    arq = d / "metricas_glebas_mun.parquet"
    if arq.exists():
        return pd.read_parquet(arq)
    amostra = pd.read_parquet(d / "amostra.parquet")
    s2 = an.indices(pd.read_parquet(d / "s2.parquet"))
    s1 = pd.read_parquet(d / "s1_preparado.parquet")
    m, _ = an.metricas(amostra, s2, s1, ano, plantio_janela=plantio_municipal(ano, amostra))
    orig = pd.read_parquet(d / "metricas_glebas.parquet", columns=["gid", "coerente"])
    m = m.drop(columns="coerente").merge(orig, on="gid")
    m.to_parquet(arq, index=False)
    return m


def tabela_landsat_mun(ano: int) -> pd.DataFrame:
    amostra = pd.read_parquet(c1.SERIES / f"{ano}_S1" / "amostra.parquet")
    return c1l.tabela_ano(ano, None, plantio_janela=plantio_municipal(ano, amostra))


def avaliar(w: pd.DataFrame, cols: list[str], nome: str) -> list[pd.DataFrame]:
    w = w.reset_index(drop=True)
    w["dobra"] = w["bloco_50km"].map(c1.dobra_do_bloco)
    res = []
    for esquema in ("blocos", "safra+blocos"):
        r = c1.metricas(w, c1.validar(w, cols, "XGB", c1l.CFG["XGB"], esquema)).assign(versao=nome, esquema=esquema)
        res.append(r)
        print(f"{nome:28s} {esquema:13s} F1 = {r.iloc[-1]['F1']:.3f} ({len(w)} glebas)", flush=True)
    return res


def main() -> None:
    """Versões: "ancorada" (plantio previsto da gleba), "fixa" (1/abr–30/nov) e "municipal" (climatologia).
    Uso: python 05_classificacao/05_c1_janela_fixa.py [ancorada fixa municipal]"""
    import sys
    versoes = sys.argv[1:] or ["ancorada", "fixa", "municipal"]
    opt = [f"{v}|{f}" for v in c1.rf_mod.OPTICO for f in c1.rf_mod.FASES] + c1.FEN_OPT
    rad = opt + [f"{v}|{f}" for v in c1.rf_mod.RADAR for f in c1.rf_mod.FASES] + c1.FEN_RAD
    cols_ls = [f"{v}|{f}" for v in c1l.VARS_LS for f in c1l.FASES] + c1.FEN_OPT
    carga = {
        "ancorada": (lambda a: c1.carregar(a), lambda a: c1l.tabela_ano(a, None)),
        "fixa": (lambda a: c1.carregar(a, metricas_fixas(a)), lambda a: c1l.tabela_ano(a, None, janela_fixa=True)),
        "municipal": (lambda a: c1.carregar(a, metricas_municipais(a)), tabela_landsat_mun),
    }
    arq = c1.SAIDA / "c1_janela_fixa.csv"
    ant = pd.read_csv(arq) if arq.exists() else pd.DataFrame(columns=["versao"])
    res = [ant[~ant["versao"].str.split(" \\| ").str[-1].isin(versoes)]] if len(ant) else []
    for v in versoes:
        f_s2, f_ls = carga[v]
        s2 = pd.concat([f_s2(a) for a in ANOS_S2], ignore_index=True)
        ls = pd.concat([f_ls(a) for a in ANOS_LS], ignore_index=True)
        res += avaliar(s2, opt, f"S2 só óptico | {v}")
        res += avaliar(s2[s2["ano"].isin(c1.ANOS_RADAR)], rad, f"S2 + radar | {v}")
        res += avaliar(ls, cols_ls, f"Landsat | {v}")
    r = pd.concat(res, ignore_index=True)
    r.to_csv(arq, index=False)
    print(r.pivot_table(index="ano", columns=["versao", "esquema"], values="F1").round(3).to_string())


if __name__ == "__main__":
    main()
