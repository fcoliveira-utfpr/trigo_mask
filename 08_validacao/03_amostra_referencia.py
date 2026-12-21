"""Amostra de referência probabilística (Olofsson et al., 2014; Stehman, 2014) para um mapa de trigo.

Estratos no domínio S1 (municípios da PAM), definidos pelo próprio mapa com o limiar definitivo T:
  1 trigo        p_trigo ≥ T
  2 borda        dentro da máscara agrícola, não trigo, com p ≥ 30 ou a até 20 m de um pixel de trigo
                 (onde se concentra a omissão)
  3 não trigo    restante da máscara agrícola
  4 fora         fora da máscara agrícola (omissão causada pela máscara)

  --exportar  área de cada estrato por município (30 m) e sobreamostra aleatória de 1.000 pontos por estrato
              (grade de 30 m) -> TRIGO/mapa_<ano>/ref_areas_<versao>, ref_sobreamostra_<versao>
  (padrão)    tamanho da amostra pela eq. 13 de Olofsson et al. (2014) e alocação (proporcional à área, com
              mínimo por estrato); seleção aleatória dentro da sobreamostra (uma subamostra aleatória de uma
              amostra aleatória continua aleatória). Grava duas tabelas:
                dados/intermediarios/validacao/ref_<versao>_<ano>_interpretacao.csv  (cega: id, lon, lat)
                dados/intermediarios/validacao/ref_<versao>_<ano>_chave.csv          (id, estrato, p, W)

Uso:   python 08_validacao/03_amostra_referencia.py --ano 2019 --versao s2r --limiar 74 [--exportar]
"""

from __future__ import annotations

import argparse
from pathlib import Path

import ee
import geopandas as gpd
import numpy as np
import pandas as pd

RAIZ = Path(__file__).resolve().parents[1]
CLIMA = "projects/fcoliveira/assets/TRIGO/climatologia_plantio_municipio"
SAIDA = RAIZ / "dados" / "intermediarios" / "validacao"
NOMES = {1: "trigo", 2: "borda", 3: "não trigo", 4: "fora da máscara"}
U_ESPERADA = {1: 0.85, 2: 0.70, 3: 0.97, 4: 0.995}  # acurácia do usuário esperada por estrato (conservadora)
N_MIN = {1: 150, 2: 100, 3: 100, 4: 50}
SE_ALVO = 0.01  # erro-padrão desejado da acurácia global


def municipios_s1() -> list[int]:
    d = pd.read_csv(RAIZ / "dados" / "intermediarios" / "pam" / "dominio.csv")
    return d.loc[d["estrato"].eq("S1"), "cod_mun"].astype(int).tolist()


def pasta(ano: int) -> str:
    return f"projects/fcoliveira/assets/TRIGO/mapa_{ano}"


def estratos(ano: int, versao: str, limiar: int) -> ee.Image:
    ids = [a["id"] for a in ee.data.listAssets({"parent": pasta(ano)})["assets"]
           if a["type"] == "IMAGE" and a["name"].split("/")[-1].startswith(f"p_trigo_{versao}_{ano}_")]
    col = ee.ImageCollection([ee.Image(i) for i in ids])
    p = col.select("p_trigo").mosaic().unmask(0)
    masc = col.select("mascara_agricola").mosaic().unmask(0).eq(1)
    trigo = p.gte(limiar).And(masc)
    perto = trigo.focalMax(radius=20, kernelType="circle", units="meters")
    borda = masc.And(trigo.Not()).And(p.gte(30).Or(perto))
    e = (ee.Image(4).where(masc, 3).where(borda, 2).where(trigo, 1)).toInt8().rename("estrato")
    return e.addBands(p.toInt16().rename("p_trigo"))


def exportar(ano: int, versao: str, limiar: int) -> None:
    mun = ee.FeatureCollection(CLIMA).filter(ee.Filter.inList("cod_mun", municipios_s1())).select(["cod_mun"])
    img = estratos(ano, versao, limiar)
    ha = ee.Image.pixelArea().divide(1e4)
    areas = ee.Image.cat([ha.updateMask(img.select("estrato").eq(k)).rename(f"area_e{k}") for k in NOMES])
    red = areas.reduceRegions(collection=mun, reducer=ee.Reducer.sum(), scale=30, tileScale=8)
    red = red.map(lambda f: f.setGeometry(f.geometry().centroid(100)))
    t1 = ee.batch.Export.table.toAsset(collection=red, description=f"trigo_ref_areas_{versao}_{ano}",
                                       assetId=f"{pasta(ano)}/ref_areas_{versao}")
    am = img.stratifiedSample(numPoints=1000, classBand="estrato", region=mun.geometry(maxError=100),
                              scale=30, seed=2026, geometries=True, tileScale=16)
    am = am.randomColumn("ordem", 7)
    t2 = ee.batch.Export.table.toAsset(collection=am, description=f"trigo_ref_sobreamostra_{versao}_{ano}",
                                       assetId=f"{pasta(ano)}/ref_sobreamostra_{versao}")
    t1.start()
    t2.start()
    print(f"tarefas {t1.id} (áreas) e {t2.id} (sobreamostra)")


def alocar(W: pd.Series) -> pd.Series:
    s = np.sqrt([U_ESPERADA[k] * (1 - U_ESPERADA[k]) for k in W.index])
    n = int(np.ceil((W.to_numpy() @ s / SE_ALVO) ** 2))  # Olofsson et al. (2014), eq. 13
    n_k = pd.Series({k: max(N_MIN[k], int(round(n * W[k]))) for k in W.index})
    return n_k


def sortear(ano: int, versao: str, limiar: int) -> None:
    a = pd.DataFrame([f["properties"] for f in
                      ee.FeatureCollection(f"{pasta(ano)}/ref_areas_{versao}").getInfo()["features"]])
    A = pd.Series({k: a[f"area_e{k}"].sum() for k in NOMES})
    W = A / A.sum()
    n_k = alocar(W)
    fc = ee.FeatureCollection(f"{pasta(ano)}/ref_sobreamostra_{versao}").getInfo()["features"]
    s = pd.DataFrame([{**f["properties"], "lon": f["geometry"]["coordinates"][0],
                       "lat": f["geometry"]["coordinates"][1]} for f in fc])
    sel = (s.sort_values("ordem").groupby("estrato", group_keys=False)
           .apply(lambda g: g.head(n_k[int(g.name)])))
    sel = sel.sample(frac=1, random_state=2026).reset_index(drop=True)  # ordem aleatória: o intérprete não vê o estrato
    sel["id"] = [f"{ano}_{i + 1:04d}" for i in range(len(sel))]
    sel["W"] = sel["estrato"].map(W)
    sel["area_estrato_ha"] = sel["estrato"].map(A)
    sel["n_estrato"] = sel["estrato"].map(n_k)
    # cultura da gleba do SICOR que contém o ponto (fica na chave; o intérprete não a vê)
    g = gpd.GeoDataFrame(sel, geometry=gpd.points_from_xy(sel["lon"], sel["lat"]), crs=4326)
    rot = gpd.read_parquet(RAIZ / "dados" / "intermediarios" / "sicor" / "rotulos" / f"rotulos_sicor_{ano}.parquet")
    j = gpd.sjoin(g, rot[["classe", "geometry"]].to_crs(4326), how="left", predicate="within")
    sel["sicor"] = j.groupby(level=0)["classe"].first().reindex(sel.index).fillna("sem gleba")
    SAIDA.mkdir(parents=True, exist_ok=True)
    sel[["id", "estrato", "p_trigo", "sicor", "W", "area_estrato_ha", "n_estrato", "lon", "lat"]].to_csv(
        SAIDA / f"ref_{versao}_{ano}_chave.csv", index=False)
    cega = sel[["id", "lon", "lat"]].round({"lon": 6, "lat": 6}).assign(
        referencia="", confianca="", interprete="", observacao="")
    cega.to_csv(SAIDA / f"ref_{versao}_{ano}_interpretacao.csv", index=False)
    # pontos cegos (só o id) para a ferramenta de interpretação no GEE
    fc = ee.FeatureCollection([ee.Feature(ee.Geometry.Point([r.lon, r.lat]), {"id": r.id})
                               for r in cega.itertuples()])
    t = ee.batch.Export.table.toAsset(collection=fc, description=f"trigo_ref_pontos_{versao}_{ano}",
                                      assetId=f"{pasta(ano)}/ref_pontos_{versao}")
    t.start()
    print(f"pontos cegos -> {pasta(ano)}/ref_pontos_{versao} (tarefa {t.id})")
    print(pd.DataFrame({"estrato": [NOMES[k] for k in NOMES], "area_ha": A.round(0).to_numpy(),
                        "W": W.round(4).to_numpy(), "n": n_k.to_numpy(),
                        "disponiveis": [int((s["estrato"] == k).sum()) for k in NOMES]}).to_string(index=False))
    print(f"total: {len(sel)} pontos (limiar {limiar})")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--ano", type=int, default=2019)
    ap.add_argument("--versao", default="s2r", choices=["s2", "s2r"])
    ap.add_argument("--limiar", type=int, default=74)
    ap.add_argument("--exportar", action="store_true")
    args = ap.parse_args()
    ee.Initialize(project="mapbiomas-brazil")
    (exportar if args.exportar else sortear)(args.ano, args.versao, args.limiar)


if __name__ == "__main__":
    main()
