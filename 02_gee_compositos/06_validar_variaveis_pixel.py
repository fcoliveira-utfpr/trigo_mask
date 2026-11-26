"""Validação de 05_variaveis_pixel.py: variáveis por pixel (GEE), em média por gleba, contra as variáveis
por gleba calculadas localmente com a mesma janela (05_classificacao/05_c1_janela_fixa.py): climatologia
municipal do plantio (padrão) ou fixa.

As duas não são idênticas por construção: a gleba usa a série da reflectância média da gleba
(frac_valida ≥ 0,8) e o pixel usa a série do próprio pixel. Espera-se correlação alta nos compósitos e
diferença mediana pequena nas datas (≤ 10 dias, um intervalo da grade).

Saída: dados/intermediarios/classificacao/validacao_pixel_<ano>_<bloco>.csv

Uso:
  python 02_gee_compositos/06_validar_variaveis_pixel.py [--ano 2019] [--sensor s2] [--janela municipal|fixa]
         [--bloco <bloco_50km>]
"""

from __future__ import annotations

import argparse
import importlib.util
import json
from pathlib import Path

import ee
import geopandas as gpd
import numpy as np
import pandas as pd

RAIZ = Path(__file__).resolve().parents[1]


def _mod(nome: str, rel: str):
    s = importlib.util.spec_from_file_location(nome, RAIZ / rel)
    m = importlib.util.module_from_spec(s)
    s.loader.exec_module(m)
    return m


vp = _mod("vp", "02_gee_compositos/05_variaveis_pixel.py")
jf = _mod("jf", "05_classificacao/05_c1_janela_fixa.py")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--ano", type=int, default=2019)
    ap.add_argument("--sensor", default="s2", choices=["s2", "landsat"])
    ap.add_argument("--bloco", default=None)
    ap.add_argument("--max-glebas", type=int, default=150)
    ap.add_argument("--janela", default="municipal", choices=["municipal", "fixa"])
    ap.add_argument("--radar", action="store_true", help="inclui as variáveis do Sentinel-1 (só s2)")
    ap.add_argument("--boxcar", type=float, default=25, help="raio do boxcar do radar (m); 0 = sem filtro")
    args = ap.parse_args()
    ee.Initialize(project=vp.s2mod.PROJETO)

    d = jf.c1.SERIES / f"{args.ano}_S1"
    amostra = gpd.read_parquet(d / "amostra.parquet")
    mun = args.janela == "municipal"
    if args.sensor == "s2":
        local = jf.c1.carregar(args.ano, jf.metricas_municipais(args.ano) if mun else jf.metricas_fixas(args.ano))
    else:
        local = jf.tabela_landsat_mun(args.ano) if mun else jf.c1l.tabela_ano(args.ano, None, janela_fixa=True)
    local.columns = [c.replace("|", "__") for c in local.columns]
    bloco = args.bloco or local.loc[local["classe"] == "trigo", "bloco_50km"].value_counts().index[0]
    g = amostra[amostra["gid"].isin(local.loc[local["bloco_50km"] == bloco, "gid"])]
    g = g.sample(min(len(g), args.max_glebas), random_state=42)
    print(f"Bloco {bloco}: {len(g)} glebas ({g['classe'].value_counts().to_dict()})")

    gj = json.loads(g[["gid", "geometry"]].to_json())
    fc = ee.FeatureCollection([ee.Feature(f["geometry"], {"gid": f["properties"]["gid"]}) for f in gj["features"]])
    plantio = None
    if mun:  # municípios que tocam a região, com o dia do plantio climatológico
        malha = gpd.read_file(RAIZ / "dados" / "brutos" / "ibge" / "malha_municipios.geojson")
        malha["cod_mun"] = malha["codarea"].astype(int)
        malha = malha[malha.intersects(g.to_crs(malha.crs).union_all().envelope)]
        malha = malha.merge(pd.read_parquet(jf.CLIMA), on="cod_mun")
        mj = json.loads(malha[["doy_plantio", "geometry"]].to_json())
        fc_mun = ee.FeatureCollection([ee.Feature(f["geometry"], {"doy_plantio": f["properties"]["doy_plantio"]})
                                       for f in mj["features"]])
        plantio = vp.imagem_plantio(fc_mun)
    img = vp.variaveis(args.ano, fc.geometry().bounds(), args.sensor, plantio_doy=plantio, radar=args.radar,
                       raio_boxcar_m=args.boxcar)
    escala = 10 if args.sensor == "s2" else 30
    red = img.reduceRegions(collection=fc, reducer=ee.Reducer.mean(), scale=escala, tileScale=16)
    px = pd.DataFrame([f["properties"] for f in red.getInfo()["features"]])

    cols = vp.nomes_variaveis(args.sensor) + (vp.nomes_radar() if args.radar else [])
    x = local[["gid", "classe"] + cols].merge(px[["gid"] + [c for c in cols if c in px]], on="gid",
                                               suffixes=("_gleba", "_pixel"))
    linhas = []
    for c in cols:
        a, b = x[f"{c}_gleba"], x.get(f"{c}_pixel")
        if b is None:
            continue
        ok = a.notna() & b.notna()
        linhas.append({"variavel": c, "n": int(ok.sum()), "r": np.corrcoef(a[ok], b[ok])[0, 1] if ok.sum() > 2 else np.nan,
                       "dif_mediana": float((b[ok] - a[ok]).median()), "dif_abs_mediana": float((b[ok] - a[ok]).abs().median())})
    r = pd.DataFrame(linhas)
    sufixo = f"_radar{int(args.boxcar)}" if args.radar else ""
    saida = jf.c1.SAIDA / f"validacao_pixel_{args.sensor}_{args.janela}{sufixo}_{args.ano}_{bloco}.csv"
    r.to_csv(saida, index=False)
    print(r.round(3).to_string(index=False))
    print(f"\nCorrelação mediana dos compósitos: {r[r['variavel'].str.contains('__')]['r'].median():.3f}")


if __name__ == "__main__":
    main()
