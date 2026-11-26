"""Climatologia municipal do plantio do trigo (SICOR), usada para ancorar a janela da fenologia por pixel.

A busca do pico do NDVI ancorada no plantio previsto de cada gleba não é reproduzível no mapa nem na
retroação. A alternativa é ancorá-la na mediana municipal do plantio do trigo, uma informação regional e
fixa (desvio entre safras da mediana municipal ~6,5 dias; IQR dentro do município ~13 dias).

Plantio de cada gleba: meio da janela prevista (DT_INIC_PLANTIO a DT_FIM_PLANTIO), só glebas aptas de
trigo, com o plantio no próprio ano-safra e entre março e agosto (descarta datas inválidas).
Municípios com < N_MIN glebas: mediana ponderada pelo nº de glebas dos K_VIZINHOS municípios mais
próximos (centroides) com ≥ N_MIN glebas. Todos os municípios da malha recebem valor.

Saída: dados/intermediarios/sicor/climatologia_plantio_municipio.parquet
       (cod_mun, doy_plantio, n_glebas, origem = "municipio" | "vizinhos")

Uso:
  python 01_sicor_glebas/04_climatologia_plantio.py
"""

from __future__ import annotations

from pathlib import Path

import geopandas as gpd
import numpy as np
import pandas as pd

RAIZ = Path(__file__).resolve().parents[1]
ROTULOS = RAIZ / "dados" / "intermediarios" / "sicor" / "rotulos"
SAIDA = RAIZ / "dados" / "intermediarios" / "sicor" / "climatologia_plantio_municipio.parquet"
N_MIN = 20
K_VIZINHOS = 5


def plantios() -> pd.DataFrame:
    partes = []
    for arq in sorted(ROTULOS.glob("rotulos_sicor_*.parquet")):
        ano = int(arq.stem[-4:])
        g = pd.read_parquet(arq, columns=["apto", "classe", "cod_mun", "DT_INIC_PLANTIO", "DT_FIM_PLANTIO"])
        g = g[g["apto"] & g["classe"].eq("trigo")]
        ini = pd.to_datetime(g["DT_INIC_PLANTIO"], errors="coerce")
        fim = pd.to_datetime(g["DT_FIM_PLANTIO"], errors="coerce")
        meio = (ini + (fim - ini) / 2).fillna(ini)
        ok = meio.dt.year.eq(ano) & meio.dt.month.between(3, 8)
        partes.append(pd.DataFrame({"ano": ano, "cod_mun": g.loc[ok, "cod_mun"].astype(int),
                                    "doy": meio[ok].dt.dayofyear}))
    return pd.concat(partes, ignore_index=True)


def main() -> None:
    d = plantios()
    est = d.groupby("cod_mun")["doy"].agg(doy_plantio="median", n_glebas="size").reset_index()
    malha = gpd.read_file(RAIZ / "dados" / "brutos" / "ibge" / "malha_municipios.geojson")
    malha["cod_mun"] = malha["codarea"].astype(int)
    cent = malha.to_crs(5880).geometry.centroid
    malha["x"], malha["y"] = cent.x.values, cent.y.values
    t = malha[["cod_mun", "x", "y"]].merge(est, on="cod_mun", how="left")
    t["n_glebas"] = t["n_glebas"].fillna(0).astype(int)
    base = t[t["n_glebas"] >= N_MIN]
    t["origem"] = np.where(t["n_glebas"] >= N_MIN, "municipio", "vizinhos")
    xy_b = base[["x", "y"]].to_numpy()
    for i in t.index[t["origem"].eq("vizinhos")]:
        dist = np.hypot(xy_b[:, 0] - t.at[i, "x"], xy_b[:, 1] - t.at[i, "y"])
        viz = base.iloc[np.argsort(dist)[:K_VIZINHOS]]
        rep = np.repeat(viz["doy_plantio"].to_numpy(), viz["n_glebas"].to_numpy())
        t.at[i, "doy_plantio"] = float(np.median(rep))
    t = t[["cod_mun", "doy_plantio", "n_glebas", "origem"]]
    t.to_parquet(SAIDA, index=False)
    print(f"{len(d)} glebas de trigo; {(t['origem'] == 'municipio').sum()} municípios com ≥ {N_MIN} glebas; "
          f"{len(t)} municípios na tabela")
    print(t.describe().round(1).to_string())


if __name__ == "__main__":
    main()
