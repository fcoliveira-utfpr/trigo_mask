"""Clima do inverno por safra nas lavouras de trigo (ERA5-Land mensal), para a discussão da deriva entre safras.

Locais fixos: centróides das glebas de trigo do SICOR de 2019 (amostra de 1.500), para que a diferença entre
safras seja só do clima. Por safra (2017–2025) e mês (mai–nov): temperatura média do ar a 2 m, precipitação,
radiação solar incidente; e graus-dia (base 0 °C) acumulados de jun a out. Anomalia de cada safra em relação
à média de 2017–2025, por UF.

Saídas: clima_safras.csv (safra × UF × mês) e clima_safras_resumo.csv (safra × UF).
Uso: python 08_validacao/14_clima_safras.py
"""

from __future__ import annotations

from pathlib import Path

import ee
import geopandas as gpd
import pandas as pd

RAIZ = Path(__file__).resolve().parents[1]
VAL = RAIZ / "dados" / "intermediarios" / "validacao"
SERIES = RAIZ / "dados" / "intermediarios" / "series"
ANOS = range(2017, 2026)
MESES = range(5, 12)


def main() -> None:
    ee.Initialize(project="mapbiomas-brazil")
    a = gpd.read_parquet(SERIES / "2019_S1" / "amostra.parquet")
    a = a[a["classe"] == "trigo"].to_crs(5880)
    pts = a.representative_point().to_crs(4326)
    fc = ee.FeatureCollection([ee.Feature(ee.Geometry.Point([p.x, p.y]), {"uf": u})
                               for p, u in zip(pts, a["uf_gleba"])])
    col = ee.ImageCollection("ECMWF/ERA5_LAND/MONTHLY_AGGR").select(
        ["temperature_2m", "total_precipitation_sum", "surface_solar_radiation_downwards_sum"])
    linhas = []
    for ano in ANOS:
        for mes in MESES:
            ini = ee.Date.fromYMD(ano, mes, 1)
            img = col.filterDate(ini, ini.advance(1, "month")).first()
            r = img.reduceRegions(fc, ee.Reducer.first(), scale=11132).getInfo()
            d = pd.DataFrame([f["properties"] for f in r["features"]])
            g = d.groupby("uf")[["temperature_2m", "total_precipitation_sum",
                                 "surface_solar_radiation_downwards_sum"]].mean().reset_index()
            linhas.append(g.assign(ano=ano, mes=mes))
        print(ano, "ok")
    c = pd.concat(linhas, ignore_index=True)
    c["t_c"] = c["temperature_2m"] - 273.15
    c["prec_mm"] = c["total_precipitation_sum"] * 1000
    c["rad_MJ"] = c["surface_solar_radiation_downwards_sum"] / 1e6
    dias = pd.to_datetime(dict(year=c["ano"], month=c["mes"], day=1)).dt.days_in_month
    c["gd"] = c["t_c"].clip(lower=0) * dias
    c = c[["ano", "mes", "uf", "t_c", "prec_mm", "rad_MJ", "gd"]]
    c.to_csv(VAL / "clima_safras.csv", index=False)
    jo = c[c["mes"].between(6, 10)]
    r = jo.groupby(["ano", "uf"]).agg(t_jun_out=("t_c", "mean"), gd_jun_out=("gd", "sum"),
                                      prec_jun_out=("prec_mm", "sum"), rad_jun_out=("rad_MJ", "sum")).reset_index()
    for v in ("t_jun_out", "gd_jun_out", "prec_jun_out", "rad_jun_out"):
        r[f"anom_{v}"] = r[v] - r.groupby("uf")[v].transform("mean")
    r.to_csv(VAL / "clima_safras_resumo.csv", index=False)
    pd.set_option("display.width", 200)
    print(r.round(2).to_string(index=False))


if __name__ == "__main__":
    main()
