"""Etapas (iii)-(iv) por pixel no GEE: as mesmas variáveis do C1 por gleba, calculadas em cada pixel.

Reproduz, por pixel, a cadeia de 02_analise_series_piloto.py (com janela_fixa=True) e dos compósitos
por fase alinhados à emergência (03_separabilidade/01_jm_por_fase.compositos):
  1. índices por imagem (Sentinel-2: NDVI, EVI, NDPI, PSRI, LSWI, NDRE; Landsat: NBR2 no lugar do NDRE
     e PSRI com NIR), com as máscaras de nuvem de 01_series_glebas_piloto.py e 04_series_glebas_landsat.py;
  2. grade de 10 dias de 1/mar a 5/jan (32 intervalos), mediana no intervalo;
  3. interpolação linear entre intervalos válidos (em arrays), extrapolação constante nas pontas,\n     mínimo de 4 válidos;
  4. Savitzky–Golay (janela 5, ordem 2, modo "interp" do scipy) como operador linear exato (matriz S);
  5. pico do NDVI na janela da climatologia municipal do plantio (plantio − 15 a plantio + 150 dias;
     mínimo a partir de plantio − 30 dias) ou, sem climatologia, entre 1/abr e 30/nov; emergência
     (eq. 26, p_e = 0,20) e maturação (50% da queda);
  6. média de cada índice nas 6 fases em dias após a emergência + datas fenológicas.

Nomes das bandas: "<índice>__<fase>" e os de FEN_OPT (o GEE não aceita "|" em nomes de banda).

Uso como módulo: variaveis(ano, regiao, sensor="s2" | "landsat") -> ee.Image
"""

from __future__ import annotations

import importlib.util
from pathlib import Path

import ee
import numpy as np
import pandas as pd
from scipy.signal import savgol_filter

RAIZ = Path(__file__).resolve().parents[1]


def _mod(nome: str, rel: str):
    s = importlib.util.spec_from_file_location(nome, RAIZ / rel)
    m = importlib.util.module_from_spec(s)
    s.loader.exec_module(m)
    return m


s2mod = _mod("series_s2", "02_gee_compositos/01_series_glebas_piloto.py")
lsmod = _mod("series_ls", "02_gee_compositos/04_series_glebas_landsat.py")

PASSO = 10
P_E = 0.20
ALFA_NDPI = 0.74
FASES = {"estabelecimento": (0, 20), "perfilhamento": (20, 40), "alongamento": (40, 55),
         "espigamento": (55, 75), "enchimento": (75, 95), "maturacao": (95, 125)}
VARS = {"s2": ["NDVI", "EVI", "NDPI", "PSRI", "LSWI", "NDRE"],
        "landsat": ["NDVI", "EVI", "NDPI", "PSRI", "LSWI", "NBR2"]}
FEN_OPT = ["t_emergencia_doy", "t_pico_doy", "t_maturacao_doy", "dur", "delta_NDVI", "NDVI_max"]


def nome_banda(var: str, fase: str) -> str:
    return f"{var}__{fase}"


def grade(ano: int) -> pd.DatetimeIndex:
    return pd.date_range(f"{ano}-03-01", f"{ano + 1}-01-10", freq=f"{PASSO}D")


def matriz_sg(n: int) -> np.ndarray:
    return np.column_stack([savgol_filter(np.eye(n)[:, j], 5, 2) for j in range(n)])


# ------------------------------------------------------------------ índices por imagem
def indices_s2(regiao, ano: int) -> ee.ImageCollection:
    col = s2mod.colecao_s2(regiao, f"{ano}-03-01", f"{ano + 1}-01-15")

    def f(img):
        valido = img.select("frac_valida")
        b = {k: img.select(k) for k in ["B2", "B4", "B5", "B6", "B8", "B8A", "B11"]}
        ndvi = b["B8"].subtract(b["B4"]).divide(b["B8"].add(b["B4"]))
        evi = b["B8"].subtract(b["B4"]).multiply(2.5).divide(
            b["B8"].add(b["B4"].multiply(6)).subtract(b["B2"].multiply(7.5)).add(1))
        mix = b["B4"].multiply(ALFA_NDPI).add(b["B11"].multiply(1 - ALFA_NDPI))
        ndpi = b["B8"].subtract(mix).divide(b["B8"].add(mix))
        psri = b["B4"].subtract(b["B2"]).divide(b["B6"])
        lswi = b["B8"].subtract(b["B11"]).divide(b["B8"].add(b["B11"]))
        ndre = b["B8A"].subtract(b["B5"]).divide(b["B8A"].add(b["B5"]))
        out = ee.Image.cat([ndvi, evi, ndpi, psri, lswi, ndre]).rename(VARS["s2"])
        # o pré-processamento dos scripts 01/04 perde o system:time_start (divide/multiply); refaz pela "data"
        return out.updateMask(valido).set("system:time_start", ee.Date(img.get("data")).millis())

    return col.map(f)


def indices_landsat(regiao, ano: int, sensores: list[str] | None = None) -> ee.ImageCollection:
    col = lsmod.colecao_landsat(regiao, f"{ano}-03-01", f"{ano + 1}-01-15")
    if sensores:
        col = col.filter(ee.Filter.inList("sensor", sensores))

    def f(img):
        valido = img.select("frac_valida")
        b, r, n, s1, s2 = (img.select(k) for k in ["blue", "red", "nir", "swir1", "swir2"])
        ndvi = n.subtract(r).divide(n.add(r))
        evi = n.subtract(r).multiply(2.5).divide(n.add(r.multiply(6)).subtract(b.multiply(7.5)).add(1))
        mix = r.multiply(ALFA_NDPI).add(s1.multiply(1 - ALFA_NDPI))
        ndpi = n.subtract(mix).divide(n.add(mix))
        psri = r.subtract(b).divide(n)
        lswi = n.subtract(s1).divide(n.add(s1))
        nbr2 = s1.subtract(s2).divide(s1.add(s2))
        out = ee.Image.cat([ndvi, evi, ndpi, psri, lswi, nbr2]).rename(VARS["landsat"])
        # o pré-processamento dos scripts 01/04 perde o system:time_start (divide/multiply); refaz pela "data"
        return out.updateMask(valido).set("system:time_start", ee.Date(img.get("data")).millis())

    return col.map(f)


# ------------------------------------------------------------------ série regular
def series_suavizadas(col: ee.ImageCollection, vars_: list[str], ano: int) -> tuple[ee.Image, ee.Image]:
    """Série regular suavizada como array por pixel [n intervalos × n variáveis], e o nº de intervalos
    válidos. O último intervalo vai até o fim da coleção (15/jan), como no script 02.

    Interpolação em arrays: para cada intervalo k, índice do último válido ≤ k (acumulação do máximo) e
    do primeiro válido ≥ k (acumulação do mínimo na série invertida); os valores são buscados por uma
    matriz one-hot e combinados linearmente; nas pontas, extrapolação constante (como np.interp).
    """
    g = grade(ano)
    n, nv = len(g), len(vars_)
    limites = [d.strftime("%Y-%m-%d") for d in g] + [f"{ano + 1}-01-16"]
    vazio = ee.Image.constant([0] * nv).rename(vars_).toFloat().updateMask(ee.Image(0))
    bins = []
    for k in range(n):
        # a imagem vazia (mascarada) garante as bandas quando o intervalo não tem imagens
        med = ee.ImageCollection([vazio]).merge(col.filterDate(limites[k], limites[k + 1]).select(vars_)).median()
        valido = med.select(vars_[0]).mask().gt(0).toFloat().rename("v")
        bins.append(med.unmask(0).addBands(valido))
    A = ee.ImageCollection(bins).toArray()                      # [n, nv + 1]
    Y = A.arraySlice(1, 0, nv)
    V = A.arraySlice(1, nv, nv + 1)                             # [n, 1]
    n_validos = V.arrayReduce(ee.Reducer.sum(), [0]).arrayGet([0, 0])

    col_idx = ee.Image(ee.Array([[float(k)] for k in range(n)]))
    linha_idx = ee.Image(ee.Array([[float(j) for j in range(n)] for _ in range(n)]))
    inverte = ee.Image(ee.Array([[1.0 if j == n - 1 - k else 0.0 for j in range(n)] for k in range(n)]))
    um = ee.Image(1)
    ant = col_idx.multiply(V).add(V.subtract(1)).arrayAccum(0, ee.Reducer.max())          # −1 se não há
    prox_inv = inverte.matrixMultiply(col_idx.multiply(V).add(um.subtract(V).multiply(n)))
    prox = inverte.matrixMultiply(prox_inv.arrayAccum(0, ee.Reducer.min()))               # n se não há
    sel_ant = ant.arrayRepeat(1, n).eq(linha_idx)
    sel_prox = prox.arrayRepeat(1, n).eq(linha_idx)
    y_ant, y_prox = sel_ant.matrixMultiply(Y), sel_prox.matrixMultiply(Y)
    tem_a, tem_p = ant.gte(0), prox.lt(n)
    w = col_idx.subtract(ant).divide(prox.subtract(ant).max(1))
    w_p = tem_p.multiply(tem_a.multiply(w).add(um.subtract(tem_a)))
    w_a = tem_a.multiply(um.subtract(w_p))
    interp = y_ant.multiply(w_a.arrayRepeat(1, nv)).add(y_prox.multiply(w_p.arrayRepeat(1, nv)))
    S = ee.Image(ee.Array(matriz_sg(n).tolist()))
    suav = S.matrixMultiply(interp)                              # [n, nv]
    return suav, n_validos


# ------------------------------------------------------------------ fenologia e compósitos
def imagem_plantio(fc_clima: ee.FeatureCollection) -> ee.Image:
    """Dia do ano do plantio climatológico (propriedade "doy_plantio" dos municípios) como imagem."""
    return fc_clima.reduceToImage(["doy_plantio"], ee.Reducer.first()).rename("doy_plantio")


def variaveis(ano: int, regiao, sensor: str = "s2", sensores_landsat: list[str] | None = None,
              plantio_doy: ee.Image | None = None) -> ee.Image:
    """plantio_doy: imagem do dia do ano do plantio climatológico (imagem_plantio); None = janela fixa."""
    vars_ = VARS[sensor]
    col = indices_s2(regiao, ano) if sensor == "s2" else indices_landsat(regiao, ano, sensores_landsat)
    suav, n_validos = series_suavizadas(col, vars_, ano)
    g = grade(ano)
    n = len(g)
    idx = ee.Image(ee.Array(list(range(n)), ee.PixelType.float()))
    dias = idx.multiply(PASSO)                       # início de cada intervalo, em dias desde 1/mar
    if plantio_doy is None:
        inv = [1.0 if pd.Timestamp(f"{ano}-04-01") <= d <= pd.Timestamp(f"{ano}-11-30") else 0.0 for d in g]
        inv = ee.Image(ee.Array(inv, ee.PixelType.float()))
        ini_min = ee.Image(-1e3)
    else:
        p = plantio_doy.subtract(g[0].dayofyear)       # dias desde 1/mar
        inv = dias.gte(p.subtract(15)).multiply(dias.lte(p.add(150)))
        ini_min = p.subtract(30)

    arr = {v: suav.arraySlice(1, i, i + 1).arrayProject([0]) for i, v in enumerate(vars_)}
    ndvi = arr["NDVI"]
    cand = ndvi.add(inv.subtract(1).multiply(1e3))
    k_max = cand.arrayArgmax().arrayGet([0])
    x_max = ndvi.arrayGet(k_max)
    antes = idx.lte(k_max)
    antes_min = antes.multiply(dias.gte(ini_min))   # mínimo pré-pico a partir de plantio − 30 dias
    depois = idx.gte(k_max)
    grande = 1e3
    x_min_pre = ndvi.add(ee.Image(1).subtract(antes_min).multiply(grande)).arrayReduce(ee.Reducer.min(), [0]).arrayGet([0])
    x_min_pos = ndvi.add(ee.Image(1).subtract(depois).multiply(grande)).arrayReduce(ee.Reducer.min(), [0]).arrayGet([0])
    lim_e = x_min_pre.add(x_max.subtract(x_min_pre).multiply(P_E))
    lim_m = x_min_pos.add(x_max.subtract(x_min_pos).multiply(0.5))
    ce = antes.multiply(ndvi.lte(lim_e))
    ke = idx.multiply(ce).add(ee.Image(1).subtract(ce).multiply(-1)).arrayReduce(ee.Reducer.max(), [0]).arrayGet([0])
    cm = depois.multiply(ndvi.lte(lim_m))
    km = idx.multiply(cm).add(ee.Image(1).subtract(cm).multiply(grande)).arrayReduce(ee.Reducer.min(), [0]).arrayGet([0])
    ke = ke.updateMask(ke.gte(0))
    km = km.updateMask(km.lt(n))

    t_e = ke.multiply(PASSO).add(PASSO / 2)          # dias desde 1/mar
    t_p = k_max.multiply(PASSO)
    t_m = km.multiply(PASSO)
    doy0 = g[0].dayofyear
    dias_ano = 366 if pd.Timestamp(f"{ano}-12-31").dayofyear == 366 else 365

    def doy(t):
        d = t.add(doy0)  # dayofyear de (1/mar + t dias) = doy0 + t
        return d.where(d.gt(dias_ano), d.subtract(dias_ano))

    fen = ee.Image.cat([doy(t_e).rename("t_emergencia_doy"), doy(t_p).rename("t_pico_doy"),
                        doy(t_m).rename("t_maturacao_doy"), t_m.subtract(t_e).rename("dur"),
                        x_max.subtract(x_min_pre).rename("delta_NDVI"), x_max.rename("NDVI_max")])

    dae = idx.multiply(PASSO).subtract(t_e)
    comp = []
    for fase, (a, b) in FASES.items():
        m = dae.gte(a).multiply(dae.lt(b))
        cnt = m.arrayReduce(ee.Reducer.sum(), [0]).arrayGet([0])
        for v in vars_:
            s = arr[v].multiply(m).arrayReduce(ee.Reducer.sum(), [0]).arrayGet([0])
            comp.append(s.divide(cnt).updateMask(cnt.gt(0)).rename(nome_banda(v, fase)))
    # pixels sem fenologia (emergência não detectada ou < 4 intervalos válidos) ficam mascarados
    return (ee.Image.cat(comp + [fen]).updateMask(ke.mask()).updateMask(n_validos.gte(4))
            .addBands(n_validos.rename("n_intervalos_validos")).toFloat())


def nomes_variaveis(sensor: str) -> list[str]:
    return [nome_banda(v, f) for v in VARS[sensor] for f in FASES] + FEN_OPT
