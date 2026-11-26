"""Classes de fundo do §6 por pixel, amostradas no MapBiomas (Coleção 10), com as variáveis por pixel.

A máscara do mapa (lavoura temporária + mosaico de usos) inclui pixels que não são de nenhuma classe
do SICOR: pousio/palhada de inverno e pastagem ou vegetação dentro do mosaico. Classes amostradas por
safra, em pontos aleatórios nos municípios do domínio do estrato S1 (Etapa 1), pela classe do MapBiomas
no ano (2025: 2024), com cotas por classe:

  pousio        lavoura temporária (39 soja, 41 outras) SEM ciclo de inverno: delta_NDVI < 0,15 ou
                pico fora da janela (sem emergência detectada); pixels com ciclo são descartados
                (podem ser trigo, aveia ou cobertura sem rótulo)
  pastagem      15
  campo         12 (formação campestre)
  floresta      3  (formação florestal)

Variáveis: 05_variaveis_pixel.variaveis com a janela da climatologia municipal; pixels sem fenologia
(máscara) entram com as variáveis faltantes e emergência ausente, como no mapa.

Saída: dados/intermediarios/series/<ano>_S1/fundo_<sensor>.parquet (fundo_s2_radar.parquet com --radar)
       (classe, lon, lat, bloco_50km, variáveis com "|" no lugar de "__")

Uso:
  python 02_gee_compositos/07_amostras_fundo.py --anos 2017-2025 [--sensor s2|landsat] [--workers 6]
"""

from __future__ import annotations

import argparse
import importlib.util
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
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
cur = _mod("cur", "01_sicor_glebas/03_curadoria.py")

COBERTURA = "projects/mapbiomas-public/assets/brazil/lulc/collection10/mapbiomas_brazil_collection10_coverage_v2"
CLIMA = "projects/mapbiomas-brazil/assets/TRIGO/climatologia_plantio_municipio"
CLASSES = {"pousio": ([39, 41], 1500), "pastagem": ([15], 400), "campo": ([12], 250), "floresta": ([3], 250)}
DELTA_POUSIO = 0.15
LOTE = 40
N_CANDIDATOS = 30000
SEMENTE = 42


def dominio_s1() -> list[int]:
    d = pd.read_csv(RAIZ / "dados" / "intermediarios" / "pam" / "dominio.csv")
    return d.loc[d["estrato"].eq("S1"), "cod_mun"].astype(int).tolist()


def pontos(ano: int) -> gpd.GeoDataFrame:
    """Pontos aleatórios uniformes nos municípios do domínio S1, classe do MapBiomas consultada só nos
    pontos (a amostragem estratificada sobre o domínio inteiro estoura o tempo), cotas por classe."""
    malha = gpd.read_file(RAIZ / "dados" / "brutos" / "ibge" / "malha_municipios.geojson")
    malha = malha[malha["codarea"].astype(int).isin(dominio_s1())].to_crs(cur.ALBERS)
    rng = np.random.default_rng(SEMENTE + ano)
    cand = malha.union_all().buffer(0)
    xmin, ymin, xmax, ymax = cand.bounds
    n_cand = N_CANDIDATOS
    xy = np.column_stack([rng.uniform(xmin, xmax, n_cand * 3), rng.uniform(ymin, ymax, n_cand * 3)])
    p = gpd.GeoSeries(gpd.points_from_xy(xy[:, 0], xy[:, 1]), crs=cur.ALBERS)
    p = p[p.within(cand)].iloc[:n_cand].to_crs(4326)
    cls = ee.Image(COBERTURA).select(f"classification_{min(ano, 2024)}").rename("mb")
    feats = []
    for k in range(0, len(p), 5000):
        fc = ee.FeatureCollection([ee.Feature(ee.Geometry.Point([q.x, q.y]), {"i": int(i)})
                                   for i, q in zip(p.index[k:k + 5000], p.iloc[k:k + 5000])])
        feats += cls.sampleRegions(collection=fc, scale=30).getInfo()["features"]
    mb = pd.Series({f["properties"]["i"]: f["properties"]["mb"] for f in feats})
    g = gpd.GeoDataFrame({"mb": mb.reindex(p.index).values}, geometry=p.values, crs=4326)
    partes = []
    for nome, (cods, n) in CLASSES.items():
        c = g[g["mb"].isin(cods)]
        partes.append(c.sample(min(n, len(c)), random_state=SEMENTE).assign(classe=nome))
    g = pd.concat(partes)
    alb = g.to_crs(cur.ALBERS).geometry
    g["bloco_50km"] = (alb.x // 50000).astype(int).astype(str) + "_" + (alb.y // 50000).astype(int).astype(str)
    g["lon"], g["lat"] = g.geometry.x, g.geometry.y
    g = g.sort_values(["bloco_50km"]).reset_index(drop=True)
    g["pid"] = [f"fundo_{ano}_{i:05d}" for i in range(len(g))]
    return g.drop(columns="mb")


def extrair_lote(lote: gpd.GeoDataFrame, ano: int, sensor: str, plantio: ee.Image, radar: bool = False) -> pd.DataFrame:
    fc = ee.FeatureCollection([ee.Feature(ee.Geometry.Point([r.lon, r.lat]), {"pid": r.pid}) for r in lote.itertuples()])
    img = vp.variaveis(ano, fc.geometry().bounds(), sensor, plantio_doy=plantio, radar=radar)
    nomes = vp.nomes_variaveis(sensor) + ["n_intervalos_validos"] + (vp.nomes_radar() if radar else [])
    # unmask: pixels sem fenologia voltam com as variáveis nulas em vez de sumirem da amostra
    r = img.select(nomes).unmask(-9999).sampleRegions(collection=fc, scale=10 if sensor == "s2" else 30,
                                                      tileScale=8, geometries=False)
    df = pd.DataFrame([f["properties"] for f in r.getInfo()["features"]])
    return df.replace(-9999, np.nan)


def rodar_ano(ano: int, sensor: str, workers: int, radar: bool = False) -> None:
    saida = RAIZ / "dados" / "intermediarios" / "series" / f"{ano}_S1"
    rotulo = f"{sensor}_radar" if radar else sensor
    arq = saida / f"fundo_{rotulo}.parquet"
    if arq.exists():
        print(f"{ano}: já existe {arq.name}")
        return
    dir_lotes = saida / "lotes_fundo"
    dir_lotes.mkdir(parents=True, exist_ok=True)
    clima = ee.FeatureCollection(CLIMA)
    arq_pts = saida / "fundo_pontos.parquet"
    if arq_pts.exists():
        pts = gpd.read_parquet(arq_pts)
    else:
        pts = pontos(ano)
        pts.to_parquet(arq_pts)
    print(f"{ano}: {pts['classe'].value_counts().to_dict()}", flush=True)
    plantio = vp.imagem_plantio(clima)

    def tarefa(i: int, lote: gpd.GeoDataFrame) -> str:
        a = dir_lotes / f"{rotulo}_{i:04d}.parquet"
        if a.exists():
            return "cache"
        for tentativa in range(1, 5):
            try:
                if tentativa == 1:
                    df = extrair_lote(lote, ano, sensor, plantio, radar)
                else:  # memória estourada: retângulo envolvente menor, um bloco de 50 km por vez
                    df = pd.concat([extrair_lote(s, ano, sensor, plantio, radar)
                                    for _, s in lote.groupby("bloco_50km")], ignore_index=True)
                df.to_parquet(a)
                return "ok" if tentativa == 1 else "ok (por bloco)"
            except ee.EEException as erro:
                ultimo = erro
                time.sleep(15 * tentativa)
        return f"FALHOU ({ultimo})"

    lotes = [pts.iloc[i:i + LOTE] for i in range(0, len(pts), LOTE)]
    t0 = time.time()
    with ThreadPoolExecutor(max_workers=workers) as ex:
        fut = {ex.submit(tarefa, i, l): i for i, l in enumerate(lotes)}
        for n, f in enumerate(as_completed(fut), 1):
            msg = f.result()
            if "FALHOU" in msg or n % 10 == 0 or n == len(lotes):
                print(f"[{ano} {rotulo} {n}/{len(lotes)} {time.time() - t0:.0f}s] lote {fut[f]}: {msg}", flush=True)
    arqs = sorted(dir_lotes.glob(f"{rotulo}_[0-9]*.parquet"))
    if len(arqs) < len(lotes):
        print(f"{ano}: {len(lotes) - len(arqs)} lotes faltando; rode de novo")
        return
    x = pd.concat([pd.read_parquet(a) for a in arqs], ignore_index=True)
    df = pts.drop(columns="geometry").merge(x, on="pid")
    df.columns = [c.replace("__", "|") for c in df.columns]
    # pousio: só pixels de lavoura sem ciclo de inverno
    sem_ciclo = df["t_emergencia_doy"].isna() | (df["delta_NDVI"] < DELTA_POUSIO)
    descart = df["classe"].eq("pousio") & ~sem_ciclo
    df = df[~descart].reset_index(drop=True)
    df.to_parquet(arq, index=False)
    print(f"{ano}: {len(df)} pixels de fundo ({descart.sum()} de lavoura com ciclo de inverno descartados); "
          f"{df['classe'].value_counts().to_dict()}", flush=True)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--anos", default="2019")
    ap.add_argument("--sensor", default="s2", choices=["s2", "landsat"])
    ap.add_argument("--workers", type=int, default=6)
    ap.add_argument("--radar", action="store_true", help="acrescenta as variáveis do Sentinel-1 (só s2)")
    args = ap.parse_args()
    ee.Initialize(project="mapbiomas-brazil")
    a = args.anos
    anos = list(range(int(a.split("-")[0]), int(a.split("-")[1]) + 1)) if "-" in a else [int(x) for x in a.split(",")]
    for ano in anos:
        rodar_ano(ano, args.sensor, args.workers, args.radar)


if __name__ == "__main__":
    main()
