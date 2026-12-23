"""Concordância espacial entre o mapa Sentinel e o mapa Landsat da mesma safra.

Para cada município do domínio S1, soma (ha, grade de 30 m) os pixels classificados como trigo
nos dois mapas, só no Sentinel e só no Landsat, com os limiares de limiares.json. Só entram pixels
dentro da máscara agrícola dos dois produtos.
  --exportar  inicia a tarefa (tabela em TRIGO/mapa_<ano>/concordancia_<v>_ls)
  sem opção   lê as tabelas prontas e grava sentinel_landsat.csv (UF e total S1): Dice,
              proporção de concordância do trigo e R² municipal entre as duas áreas
Uso: python 08_validacao/17_sentinel_landsat.py [--exportar] [--anos 2017 2018 2019]
"""

from __future__ import annotations

import argparse
import importlib.util
import json
from pathlib import Path

import ee
import numpy as np
import pandas as pd

RAIZ = Path(__file__).resolve().parents[1]
_s = importlib.util.spec_from_file_location("area", RAIZ / "08_validacao" / "01_area_pam.py")
area = importlib.util.module_from_spec(_s)
_s.loader.exec_module(area)
BASE = "projects/fcoliveira/assets/TRIGO"
SAIDA = area.SAIDA
SENTINEL = {2017: "s2r", 2018: "s2r", 2019: "s2r"}


def mosaico(ano: int, v: str) -> tuple[ee.Image, ee.Image]:
    ids = [a["id"] for a in area.listar(f"{BASE}/mapa_{ano}")
           if a["type"] == "IMAGE" and a["name"].split("/")[-1].startswith(f"p_trigo_{v}_{ano}_")]
    if len(ids) < 265:
        raise SystemExit(f"{ano} {v}: só {len(ids)} blocos")
    col = ee.ImageCollection([ee.Image(i) for i in ids])
    return col.select("p_trigo").mosaic(), col.select("mascara_agricola").mosaic()


def exportar(ano: int, lim: dict) -> None:
    v = SENTINEL[ano]
    ps, ms = mosaico(ano, v)
    pl, ml = mosaico(ano, "ls")
    s, l = ps.gte(lim[v]), pl.gte(lim["ls"])
    ha = ee.Image.pixelArea().divide(1e4).updateMask(ms.eq(1).And(ml.eq(1)))
    img = ee.Image.cat(ha.rename("area_comum"), ha.updateMask(s.And(l)).rename("ambos"),
                       ha.updateMask(s.And(l.Not())).rename("so_sentinel"),
                       ha.updateMask(l.And(s.Not())).rename("so_landsat"))
    mun = ee.FeatureCollection(area.CLIMA).filter(ee.Filter.inList("cod_mun", area.municipios_s1())).select(["cod_mun"])
    red = img.reduceRegions(collection=mun, reducer=ee.Reducer.sum(), scale=30, tileScale=8)
    red = red.map(lambda f: f.setGeometry(f.geometry().centroid(100)))
    t = ee.batch.Export.table.toAsset(collection=red, description=f"trigo_concordancia_{v}_ls_{ano}",
                                      assetId=f"{BASE}/mapa_{ano}/concordancia_{v}_ls")
    t.start()
    print(f"{ano}: tarefa {t.id}")


def analisar(anos: list[int]) -> None:
    uf = pd.read_parquet(RAIZ / "dados" / "brutos" / "ibge" / "municipios.parquet")[["cod_mun", "uf"]]
    linhas = []
    for ano in anos:
        v = SENTINEL[ano]
        try:
            fc = ee.FeatureCollection(f"{BASE}/mapa_{ano}/concordancia_{v}_ls").getInfo()
        except ee.EEException:
            print(f"{ano}: tabela ainda não existe")
            continue
        d = pd.DataFrame([f["properties"] for f in fc["features"]]).fillna(0).merge(uf, on="cod_mun")
        d.to_csv(area.SAIDA / "area_municipal" / f"concordancia_{v}_ls_{ano}.csv", index=False)
        s = d["ambos"] + d["so_sentinel"]
        l = d["ambos"] + d["so_landsat"]
        r2 = np.corrcoef(s, l)[0, 1] ** 2
        for nome, g in [("S1", d)] + list(d.groupby("uf")):
            a, bs, bl = g["ambos"].sum(), g["so_sentinel"].sum(), g["so_landsat"].sum()
            linhas.append({"ano": ano, "sentinel": v, "regiao": nome, "sentinel_ha": a + bs, "landsat_ha": a + bl,
                           "ambos_ha": a, "dice": 2 * a / (2 * a + bs + bl),
                           "frac_sentinel_no_landsat": a / (a + bs), "frac_landsat_no_sentinel": a / (a + bl),
                           "R2_municipal": r2 if nome == "S1" else np.nan})
    if linhas:
        r = pd.DataFrame(linhas)
        r.to_csv(SAIDA / "sentinel_landsat.csv", index=False)
        print(r.round(3).to_string(index=False))


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--exportar", action="store_true")
    ap.add_argument("--anos", type=int, nargs="+", default=[2017, 2018, 2019])
    a = ap.parse_args()
    ee.Initialize(project="mapbiomas-brazil")
    lim = json.loads((SAIDA / "limiares.json").read_text())
    if a.exportar:
        for ano in a.anos:
            exportar(ano, lim)
    else:
        analisar(a.anos)


if __name__ == "__main__":
    main()
