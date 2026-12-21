"""Diagnóstico da comissão do mapa nos municípios com pouco trigo na PAM.

Pixels mapeados como trigo (p_trigo ≥ limiar) amostrados por estratos de município segundo a área plantada
da PAM: 1 = sem trigo, 2 = 1–499 ha, 3 = ≥ 5.000 ha (referência). Para cada ponto: classe do MapBiomas no
ano, p_trigo, datas fenológicas do mapa e UF; localmente, a gleba do SICOR do mesmo ano que contém o ponto
(qualquer cultura do arquivo de rótulos), se houver.

  --exportar  amostra estratificada (1.500 pontos por estrato, 30 m) -> TRIGO/mapa_<ano>/fp_amostra_<versao>
  (padrão)    tabelas: classe do MapBiomas, cultura do SICOR e datas por estrato e UF

Saída: dados/intermediarios/classificacao/fp_<versao>_<ano>.csv
Uso:   python 08_validacao/02_falsos_positivos.py --ano 2019 --versao s2r --limiar 74 [--exportar]
"""

from __future__ import annotations

import argparse
from pathlib import Path

import ee
import geopandas as gpd
import pandas as pd

RAIZ = Path(__file__).resolve().parents[1]
CLIMA = "projects/fcoliveira/assets/TRIGO/climatologia_plantio_municipio"
COBERTURA = "projects/mapbiomas-public/assets/brazil/lulc/collection10/mapbiomas_brazil_collection10_coverage_v2"
SAIDA = RAIZ / "dados" / "intermediarios" / "classificacao"
MB = {39: "soja", 40: "arroz", 41: "outras temporárias", 62: "algodão", 21: "mosaico de usos", 15: "pastagem",
      3: "floresta", 4: "savana", 12: "campo", 9: "silvicultura", 20: "cana", 46: "café", 48: "outras perenes",
      24: "área urbana", 33: "água", 11: "área úmida", 25: "outras não vegetadas"}
ESTRATOS = {1: "sem trigo", 2: "< 500 ha", 3: "≥ 5.000 ha"}


def estratos_municipios(ano: int) -> pd.DataFrame:
    d = pd.read_csv(RAIZ / "dados" / "intermediarios" / "pam" / "dominio.csv")
    s1 = d.loc[d["estrato"].eq("S1"), "cod_mun"].astype(int)
    pam = pd.read_parquet(RAIZ / "dados" / "intermediarios" / "pam" / "painel_trigo.parquet")
    pam = pam[(pam["ano"] == ano) & pam["cod_mun"].isin(s1)][["cod_mun", "uf", "area_plantada_ha"]]
    a = pam["area_plantada_ha"].fillna(0)
    pam["estrato_pam"] = 0
    pam.loc[a == 0, "estrato_pam"] = 1
    pam.loc[(a > 0) & (a < 500), "estrato_pam"] = 2
    pam.loc[a >= 5000, "estrato_pam"] = 3
    return pam


def exportar(ano: int, versao: str, limiar: int) -> None:
    pasta = f"projects/fcoliveira/assets/TRIGO/mapa_{ano}"
    ids = [a["id"] for a in ee.data.listAssets({"parent": pasta})["assets"]
           if a["type"] == "IMAGE" and a["name"].split("/")[-1].startswith(f"p_trigo_{versao}_{ano}_")]
    col = ee.ImageCollection([ee.Image(i) for i in ids])
    p = col.select("p_trigo").mosaic()
    fen = col.select(["t_emergencia_doy", "t_pico_doy", "t_maturacao_doy"]).mosaic()
    e = estratos_municipios(ano)
    e = e[e["estrato_pam"] > 0]
    mun = ee.FeatureCollection(CLIMA).filter(ee.Filter.inList("cod_mun", e["cod_mun"].tolist()))
    tab = ee.Dictionary.fromLists([str(c) for c in e["cod_mun"]], e["estrato_pam"].tolist())
    mun = mun.map(lambda f: f.set("estrato_pam", tab.get(ee.Number(f.get("cod_mun")).format("%d"))))
    est = mun.reduceToImage(["estrato_pam"], ee.Reducer.first()).toInt().rename("estrato_pam")
    cod = mun.reduceToImage(["cod_mun"], ee.Reducer.first()).toInt().rename("cod_mun")
    mb = ee.Image(COBERTURA).select(f"classification_{min(ano, 2024)}").rename("mapbiomas")
    img = est.updateMask(p.gte(limiar)).addBands([cod, p.rename("p_trigo"), mb, fen])
    am = img.stratifiedSample(numPoints=1500, classBand="estrato_pam", region=mun.geometry(maxError=100),
                              scale=30, seed=42, geometries=True, tileScale=16)
    t = ee.batch.Export.table.toAsset(collection=am, description=f"trigo_fp_amostra_{versao}_{ano}",
                                      assetId=f"{pasta}/fp_amostra_{versao}")
    t.start()
    print(f"tarefa {t.id}")


def analisar(ano: int, versao: str) -> None:
    fc = ee.FeatureCollection(f"projects/fcoliveira/assets/TRIGO/mapa_{ano}/fp_amostra_{versao}")
    g = gpd.GeoDataFrame.from_features(fc.getInfo()["features"], crs=4326)
    e = estratos_municipios(ano)[["cod_mun", "uf"]]
    g = g.merge(e, on="cod_mun", how="left")
    rot = gpd.read_parquet(RAIZ / "dados" / "intermediarios" / "sicor" / "rotulos" / f"rotulos_sicor_{ano}.parquet")
    rot = rot[["classe", "geometry"]].to_crs(4326)
    j = gpd.sjoin(g, rot, how="left", predicate="within").drop_duplicates(subset=["geometry"]) \
        .rename(columns={"classe": "sicor"})
    j["sicor"] = j["sicor"].fillna("sem gleba")
    j["mapbiomas"] = j["mapbiomas"].map(MB).fillna("outra")
    j["estrato"] = j["estrato_pam"].map(ESTRATOS)
    j.drop(columns="geometry").to_csv(SAIDA / f"fp_{versao}_{ano}.csv", index=False)

    print(f"{len(j)} pontos com p ≥ limiar\n")
    print("Classe do MapBiomas (fração por estrato):")
    print(pd.crosstab(j["mapbiomas"], j["estrato"], normalize="columns").round(3).to_string())
    print("\nGleba do SICOR que contém o ponto (fração por estrato):")
    print(pd.crosstab(j["sicor"], j["estrato"], normalize="columns").round(3).to_string())
    print("\nPontos por UF e estrato:")
    print(pd.crosstab(j["uf"], j["estrato"]).to_string())
    print("\nDatas do mapa (mediana DOY) e p mediano por estrato:")
    print(j.groupby("estrato")[["p_trigo", "t_emergencia_doy", "t_pico_doy", "t_maturacao_doy"]].median().to_string())
    for u in ("SC", "RS", "PR"):
        x = j[(j["uf"] == u) & (j["estrato_pam"] < 3)]
        if len(x):
            print(f"\n{u}, municípios com pouco ou nenhum trigo ({len(x)} pontos): MapBiomas",
                  x["mapbiomas"].value_counts(normalize=True).round(2).head(4).to_dict(),
                  "| emergência mediana DOY", x["t_emergencia_doy"].median())


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--ano", type=int, default=2019)
    ap.add_argument("--versao", default="s2r", choices=["s2", "s2r"])
    ap.add_argument("--limiar", type=int, default=74)
    ap.add_argument("--exportar", action="store_true")
    args = ap.parse_args()
    ee.Initialize(project="mapbiomas-brazil")
    if args.exportar:
        exportar(args.ano, args.versao, args.limiar)
    else:
        analisar(args.ano, args.versao)


if __name__ == "__main__":
    main()
