"""Sobe a climatologia municipal do plantio do trigo para o GEE (tabela de municípios com doy_plantio).

Municípios de PR, RS, SC, SP e MG (escopo), geometria simplificada (500 m) e coordenadas com 4 casas
(~10 m): a janela da fenologia não depende da precisão do limite, e o envio tem limite de 10 MB. Asset: projects/mapbiomas-brazil/assets/TRIGO/climatologia_plantio_municipio

Uso: python 01_sicor_glebas/05_climatologia_para_gee.py
"""

from __future__ import annotations

import json
from pathlib import Path

import ee
import geopandas as gpd
import pandas as pd

RAIZ = Path(__file__).resolve().parents[1]
PASTA = "projects/mapbiomas-brazil/assets/TRIGO"
ASSET = f"{PASTA}/climatologia_plantio_municipio"
UFS = {"41", "42", "43", "35", "31"}  # PR, SC, RS, SP, MG


def main() -> None:
    ee.Initialize(project="mapbiomas-brazil")
    try:
        ee.data.getAsset(PASTA)
    except ee.EEException:
        ee.data.createAsset({"type": "FOLDER"}, PASTA)
        print(f"pasta criada: {PASTA}")
    malha = gpd.read_file(RAIZ / "dados" / "brutos" / "ibge" / "malha_municipios.geojson")
    malha = malha[malha["codarea"].str[:2].isin(UFS)].copy()
    malha["cod_mun"] = malha["codarea"].astype(int)
    malha = malha.merge(pd.read_parquet(RAIZ / "dados" / "intermediarios" / "sicor" /
                                        "climatologia_plantio_municipio.parquet"), on="cod_mun")
    malha["geometry"] = malha.to_crs(5880).simplify(500).to_crs(4326).set_precision(1e-4)
    gj = json.loads(malha[["cod_mun", "doy_plantio", "n_glebas", "origem", "geometry"]].to_json())
    fc = ee.FeatureCollection([ee.Feature(f["geometry"], f["properties"]) for f in gj["features"]])
    print(f"{len(malha)} municípios; {len(json.dumps(gj)) / 1e6:.1f} MB")
    t = ee.batch.Export.table.toAsset(collection=fc, description="trigo_climatologia_plantio", assetId=ASSET)
    t.start()
    print(f"tarefa {t.id} -> {ASSET}")


if __name__ == "__main__":
    main()
