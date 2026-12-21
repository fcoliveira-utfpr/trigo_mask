"""Avaliação do mapa piloto (08_mapa_piloto.py) com todas as glebas aptas do SICOR dos blocos-piloto.

Os blocos-piloto estão fora do treino (a dobra espacial inteira foi excluída). Por gleba (geometria após
o buffer negativo): média de p_trigo e fração de pixels com p ≥ 50 dentro da máscara agrícola; a gleba é
mapeada como trigo se a média de p ≥ 50. Métricas do trigo (F1, precisão, revocação) para todas as glebas e
só para as coerentes (eq. 8 não é calculada para glebas fora da amostra; usa-se o filtro de aptidão).
Também: fração das glebas fora da máscara agrícola e glebas sem fenologia (p mascarado).

Saída: dados/intermediarios/classificacao/piloto_<versao>_<ano>_<blocos>_avaliacao.csv (uma linha por gleba)
Uso:   python 05_classificacao/09_avaliar_piloto.py --ano 2019 --blocos 98_164 101_169 [--versao s2|s2r|ls]
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import ee
import geopandas as gpd
import numpy as np
import pandas as pd
from sklearn.metrics import f1_score, precision_score, recall_score

RAIZ = Path(__file__).resolve().parents[1]
PASTA = "projects/fcoliveira/assets/TRIGO/piloto"
SAIDA = RAIZ / "dados" / "intermediarios" / "classificacao"


def reduzir(img: ee.Image, g: gpd.GeoDataFrame) -> pd.DataFrame:
    linhas = []
    for k in range(0, len(g), 400):
        gj = json.loads(g.iloc[k:k + 400][["gid", "geometry"]].to_json())
        fc = ee.FeatureCollection([ee.Feature(f["geometry"], {"gid": f["properties"]["gid"]}) for f in gj["features"]])
        alto = img.select("p_trigo").gte(50).rename("frac_p50")
        im = img.select(["p_trigo", "mascara_agricola"]).addBands(alto)
        red = im.reduceRegions(collection=fc, reducer=ee.Reducer.mean(), scale=10, tileScale=4)
        linhas += [f["properties"] for f in red.getInfo()["features"]]
    return pd.DataFrame(linhas)


def metricas(d: pd.DataFrame) -> dict:
    y, p = d["classe"].eq("trigo"), d["p_trigo"].fillna(0) >= 50
    return {"n": len(d), "n_trigo": int(y.sum()), "F1": f1_score(y, p), "precisao": precision_score(y, p),
            "revocacao": recall_score(y, p)}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--ano", type=int, default=2019)
    ap.add_argument("--blocos", nargs="+", required=True)
    ap.add_argument("--versao", default="s2", choices=["s2", "s2r", "ls"])
    args = ap.parse_args()
    ee.Initialize(project="mapbiomas-brazil")
    rot = gpd.read_parquet(RAIZ / "dados" / "intermediarios" / "sicor" / "rotulos" / f"rotulos_sicor_{args.ano}.parquet")
    rot = rot[rot["apto"] & rot["bloco_50km"].isin(args.blocos) & (rot["area_buffer_ha"] >= 1)].copy()
    rot["gid"] = rot["REF_BACEN"].astype(str) + "_" + rot["NU_ORDEM"].astype(str)
    rot = rot.drop_duplicates("gid").to_crs(4326)
    partes = []
    for bloco in args.blocos:
        img = ee.Image(f"{PASTA}/p_trigo_{args.versao}_{args.ano}_{bloco}")
        g = rot[rot["bloco_50km"] == bloco]
        r = reduzir(img, g).merge(g[["gid", "classe", "bloco_50km", "uf_gleba", "area_buffer_ha"]], on="gid")
        partes.append(r)
        print(f"bloco {bloco}: {len(r)} glebas", flush=True)
    d = pd.concat(partes, ignore_index=True)
    d.to_csv(SAIDA / f"piloto_{args.versao}_{args.ano}_{'_'.join(args.blocos)}_avaliacao.csv", index=False)

    print("\nClasses:", d["classe"].value_counts().to_dict())
    print(f"Glebas sem p (fora da máscara ou sem fenologia): {d['p_trigo'].isna().mean():.1%}; "
          f"fração média dentro da máscara: {d['mascara_agricola'].mean():.3f}")
    res = [{"recorte": f"bloco {b}", **metricas(x)} for b, x in d.groupby("bloco_50km")]
    res.append({"recorte": "todos", **metricas(d)})
    print(pd.DataFrame(res).round(3).to_string(index=False))
    print("\nMédia de p_trigo por classe:")
    print(d.groupby("classe")["p_trigo"].agg(["count", "median", "mean"]).round(1).to_string())
    print("\nGlebas classificadas como trigo, por classe de referência:")
    print(d.assign(mapeado=d["p_trigo"].fillna(0) >= 50).groupby("classe")["mapeado"].mean().round(3).to_string())


if __name__ == "__main__":
    main()
