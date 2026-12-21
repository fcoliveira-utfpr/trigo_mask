"""Área mapeada do trigo por município × PAM (área plantada) e escolha do limiar de probabilidade.

Mosaico dos blocos de TRIGO/mapa_<ano>/ (08_mapa_piloto.py --dominio). Por município do domínio S1
(polígonos do asset da climatologia municipal): área (ha) com p_trigo ≥ t para t = 40..85 e área da
máscara agrícola, a 10 m. Os limiares ficam como colunas para que a escolha seja feita fora do GEE.

  --parcial   com --exportar: só os municípios inteiramente cobertos pelos blocos já prontos (prévia)
  --exportar  inicia a tarefa (tabela em TRIGO/mapa_<ano>/area_municipal_<versao>)
  (padrão)    lê a tabela e compara com a PAM: razão da área total, R², inclinação, RMSE e erro
              relativo mediano por limiar; limiar escolhido = área total igual à da PAM no domínio.

Saída: dados/intermediarios/classificacao/area_pam_<versao>_<ano>.csv (por município e limiar) e resumo.
Uso:   python 08_validacao/01_area_pam.py --ano 2019 --versao s2r [--exportar]
"""

from __future__ import annotations

import argparse
from pathlib import Path

import ee
import numpy as np
import pandas as pd

RAIZ = Path(__file__).resolve().parents[1]
CLIMA = "projects/fcoliveira/assets/TRIGO/climatologia_plantio_municipio"
SAIDA = RAIZ / "dados" / "intermediarios" / "classificacao"
LIMIARES = list(range(40, 86))


def municipios_s1() -> list[int]:
    d = pd.read_csv(RAIZ / "dados" / "intermediarios" / "pam" / "dominio.csv")
    return d.loc[d["estrato"].eq("S1"), "cod_mun"].astype(int).tolist()


def pam_trigo() -> pd.DataFrame:
    """PAM bruta (tabela 1612, 1985–2025): área plantada do trigo; nas safras sem ela (1985–87), a colhida."""
    p = pd.read_parquet(RAIZ / "dados" / "brutos" / "pam" / "pam_1612_municipios.parquet")
    p = p[p["produto"].eq("trigo") & p["variavel"].isin(["area_plantada_ha", "area_colhida_ha"])]
    p = p.pivot_table(index=["cod_mun", "ano"], columns="variavel", values="valor", observed=True).reset_index()
    p["area_plantada_ha"] = p["area_plantada_ha"].fillna(p["area_colhida_ha"]).fillna(0)
    uf = pd.read_parquet(RAIZ / "dados" / "brutos" / "ibge" / "municipios.parquet")[["cod_mun", "uf", "cod_rgi"]]
    return p.merge(uf, on="cod_mun", how="left")[["cod_mun", "ano", "uf", "cod_rgi", "area_plantada_ha"]]


def listar(pasta: str) -> list[dict]:
    out, pagina = [], None
    while True:
        r = ee.data.listAssets({"parent": pasta, **({"pageToken": pagina} if pagina else {})})
        out += r.get("assets", [])
        pagina = r.get("nextPageToken")
        if not pagina:
            return out


def exportar(ano: int, versao: str, parcial: bool = False) -> None:
    pasta = f"projects/fcoliveira/assets/TRIGO/mapa_{ano}"
    ids = [a["id"] for a in listar(pasta)
           if a["type"] == "IMAGE" and a["name"].split("/")[-1].startswith(f"p_trigo_{versao}_{ano}_")]
    print(f"{len(ids)} blocos")
    col = ee.ImageCollection([ee.Image(i) for i in ids])
    p = col.select("p_trigo").mosaic()
    masc = col.select("mascara_agricola").mosaic()
    ha = ee.Image.pixelArea().divide(1e4)
    img = ha.updateMask(masc.eq(1)).rename("area_mascara")
    for t in LIMIARES:
        img = img.addBands(ha.updateMask(p.gte(t)).rename(f"area_p{t}"))
    mun = ee.FeatureCollection(CLIMA).filter(ee.Filter.inList("cod_mun", municipios_s1())).select(["cod_mun"])
    if parcial:
        pegada = col.geometry().dissolve(maxError=100)
        mun = mun.filter(ee.Filter.isContained(".geo", pegada))
        print(f"prévia: {mun.size().getInfo()} municípios inteiramente cobertos")
    red = img.reduceRegions(collection=mun, reducer=ee.Reducer.sum(), scale=10, tileScale=8)
    red = red.map(lambda f: f.setGeometry(f.geometry().centroid(100)))  # asset de tabela exige geometria
    sufixo = "_previa" if parcial else ""
    t = ee.batch.Export.table.toAsset(collection=red, description=f"trigo_area_municipal_{versao}_{ano}{sufixo}",
                                      assetId=f"{pasta}/area_municipal_{versao}{sufixo}")
    t.start()
    print(f"tarefa {t.id}")


def analisar(ano: int, versao: str, parcial: bool = False) -> None:
    sufixo = "_previa" if parcial else ""
    fc = ee.FeatureCollection(f"projects/fcoliveira/assets/TRIGO/mapa_{ano}/area_municipal_{versao}{sufixo}")
    m = pd.DataFrame([f["properties"] for f in fc.getInfo()["features"]])
    pam = pam_trigo()
    pam = pam[(pam["ano"] == ano) & pam["cod_mun"].isin(municipios_s1())][["cod_mun", "uf", "area_plantada_ha"]]
    d = pam.merge(m, on="cod_mun", how="inner" if parcial else "left").fillna({c: 0 for c in m.columns})
    d.to_csv(SAIDA / f"area_pam_{versao}_{ano}{sufixo}.csv", index=False)
    x = d["area_plantada_ha"].to_numpy()
    linhas = []
    for t in LIMIARES:
        y = d[f"area_p{t}"].to_numpy()
        r2 = np.corrcoef(x, y)[0, 1] ** 2
        incl = (x @ y) / (x @ x)  # pela origem
        sel = x >= 500
        linhas.append({"limiar": t, "razao_total": y.sum() / x.sum(), "R2": r2, "inclinacao": incl,
                       "RMSE_ha": float(np.sqrt(np.mean((y - x) ** 2))),
                       "erro_rel_mediano_500ha": float(np.median(np.abs(y[sel] - x[sel]) / x[sel])),
                       **{f"razao_{u}": d.loc[d["uf"] == u, f"area_p{t}"].sum() /
                          d.loc[d["uf"] == u, "area_plantada_ha"].sum() for u in ("PR", "RS", "SC")}})
    r = pd.DataFrame(linhas)
    r.to_csv(SAIDA / f"area_pam_{versao}_{ano}{sufixo}_limiares.csv", index=False)
    print(f"PAM {ano}, domínio S1: {x.sum():,.0f} ha em {len(d)} municípios; máscara agrícola "
          f"{d['area_mascara'].sum():,.0f} ha")
    print(r.iloc[::5].round(3).to_string(index=False))
    t_area = int(r.loc[(r["razao_total"] - 1).abs().idxmin(), "limiar"])
    t_r2 = int(r.loc[r["R2"].idxmax(), "limiar"])
    print(f"\nlimiar com área total = PAM: {t_area}; maior R²: {t_r2}")
    print(r[r["limiar"].isin([t_area, t_r2, 63])].round(3).to_string(index=False))


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--ano", type=int, default=2019)
    ap.add_argument("--versao", default="s2r", choices=["s2", "s2r", "ls"])
    ap.add_argument("--exportar", action="store_true")
    ap.add_argument("--parcial", action="store_true")
    args = ap.parse_args()
    ee.Initialize(project="mapbiomas-brazil")
    (exportar if args.exportar else analisar)(args.ano, args.versao, args.parcial)


if __name__ == "__main__":
    main()
