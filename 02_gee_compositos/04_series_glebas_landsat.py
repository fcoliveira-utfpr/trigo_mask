"""Etapa 3 (retroação) - Séries Landsat por gleba do SICOR no GEE, nas mesmas amostras do Sentinel-2.

Objetivo: treinar e avaliar, em 2017–2025, o classificador só com Landsat (30 m) que será aplicado às
safras sem glebas (2000–2016, etapa viii), e comparar Landsat × Sentinel-2 nas mesmas glebas (E1).

Landsat Coleção 2, nível 2, Tier 1 (LT05, LE07, LC08, LC09):
  reflectância = DN · 0,0000275 − 0,2; bandas harmonizadas com nomes comuns
  (blue, green, red, nir, swir1, swir2), sem ajuste entre sensores nesta etapa (avaliado no E1).
  Pixel válido: QA_PIXEL sem preenchimento (bit 0), nuvem dilatada (1), cirro (2), nuvem (3),
  sombra (4) e neve (5); QA_RADSAT = 0. `frac_valida` = fração de pixels válidos na gleba
  (inclui as faixas sem dados do Landsat 7 SLC-off).

Entrada:  dados/intermediarios/series/<ano>_<estrato>/amostra.parquet (gerada pelo script 01; criada aqui
          com a mesma amostragem nas safras sem Sentinel-2, como 2016)
Saída:    dados/intermediarios/series/<ano>_<estrato>/landsat.parquet (+ cache em lotes/ls_*.parquet)

Uso:
  python 02_gee_compositos/04_series_glebas_landsat.py --anos 2017-2025 [--estrato S1] [--workers 6]
"""

from __future__ import annotations

import argparse
import importlib.util
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

import ee
import geopandas as gpd
import pandas as pd

RAIZ = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location("series_s2", RAIZ / "02_gee_compositos" / "01_series_glebas_piloto.py")
base = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(base)

COLECOES = {
    "LT05": ("LANDSAT/LT05/C02/T1_L2", ["SR_B1", "SR_B2", "SR_B3", "SR_B4", "SR_B5", "SR_B7"]),
    "LE07": ("LANDSAT/LE07/C02/T1_L2", ["SR_B1", "SR_B2", "SR_B3", "SR_B4", "SR_B5", "SR_B7"]),
    "LC08": ("LANDSAT/LC08/C02/T1_L2", ["SR_B2", "SR_B3", "SR_B4", "SR_B5", "SR_B6", "SR_B7"]),
    "LC09": ("LANDSAT/LC09/C02/T1_L2", ["SR_B2", "SR_B3", "SR_B4", "SR_B5", "SR_B6", "SR_B7"]),
}
BANDAS = ["blue", "green", "red", "nir", "swir1", "swir2"]
QA_INVALIDO = (1 << 0) | (1 << 1) | (1 << 2) | (1 << 3) | (1 << 4) | (1 << 5)


def colecao_landsat(regiao, inicio, fim) -> ee.ImageCollection:
    partes = []
    for sensor, (cid, bandas) in COLECOES.items():
        def prep(img, sensor=sensor, bandas=bandas):
            valido = (img.select("QA_PIXEL").bitwiseAnd(QA_INVALIDO).eq(0)
                      .And(img.select("QA_RADSAT").eq(0)))
            refl = img.select(bandas, BANDAS).multiply(0.0000275).add(-0.2).updateMask(valido)
            return (refl.addBands(valido.rename("frac_valida"))
                    .set({"data": img.date().format("YYYY-MM-dd"), "sensor": sensor,
                          "path_row": ee.String(ee.Number(img.get("WRS_PATH")).format("%03d"))
                          .cat(ee.Number(img.get("WRS_ROW")).format("%03d"))}))

        partes.append(ee.ImageCollection(cid).filterBounds(regiao).filterDate(inicio, fim).map(prep))
    col = partes[0]
    for p in partes[1:]:
        col = col.merge(p)
    return col


def processar_lote(i: int, lote: gpd.GeoDataFrame, inicio: str, fim: str, dir_lotes: Path) -> str:
    arq = dir_lotes / f"ls_{i:04d}.parquet"
    if arq.exists():
        return f"lote {i}: cache"
    fc = base.fc_lote(lote)
    regiao = fc.geometry().bounds()
    ultimo = None
    for tentativa in range(1, 5):
        try:
            base.extrair(colecao_landsat(regiao, inicio, fim), fc, 30, ["data", "sensor", "path_row"],
                         "red").to_parquet(arq)
            return f"lote {i}: ok"
        except ee.EEException as erro:
            time.sleep(20 * tentativa)
            ultimo = erro
    return f"lote {i}: FALHOU ({ultimo})"


def anos_arg(txt: str) -> list[int]:
    if "-" in txt:
        a, b = map(int, txt.split("-"))
        return list(range(a, b + 1))
    return [int(x) for x in txt.split(",")]


def rodar_ano(ano: int, estrato: str, workers: int, max_lotes: int | None) -> None:
    saida = RAIZ / "dados" / "intermediarios" / "series" / f"{ano}_{estrato}"
    arq_amostra = saida / "amostra.parquet"
    if arq_amostra.exists():
        amostra = gpd.read_parquet(arq_amostra)
    else:  # safras sem Sentinel-2 (2016): mesma amostragem do script 01
        saida.mkdir(parents=True, exist_ok=True)
        amostra = base.amostrar(ano, estrato)
        amostra.to_parquet(arq_amostra)
    print(f"{ano}: {len(amostra)} glebas na amostra", flush=True)
    dir_lotes = saida / "lotes"
    dir_lotes.mkdir(parents=True, exist_ok=True)
    inicio, fim = f"{ano}-03-01", f"{ano + 1}-01-15"
    lotes = [amostra.iloc[i:i + base.LOTE] for i in range(0, len(amostra), base.LOTE)]
    if max_lotes:
        lotes = lotes[:max_lotes]
    t0 = time.time()
    with ThreadPoolExecutor(max_workers=workers) as ex:
        futuros = [ex.submit(processar_lote, i, l, inicio, fim, dir_lotes) for i, l in enumerate(lotes)]
        for n, f in enumerate(as_completed(futuros), 1):
            msg = f.result()
            if "FALHOU" in msg or n % 20 == 0 or n == len(lotes):
                print(f"[{ano} {n}/{len(lotes)} {time.time() - t0:.0f}s] {msg}", flush=True)
    arqs = sorted(dir_lotes.glob("ls_*.parquet"))
    df = pd.concat([pd.read_parquet(a) for a in arqs], ignore_index=True)
    df.to_parquet(saida / "landsat.parquet", index=False)
    val = df[df["frac_valida"] >= 0.8]
    print(f"{ano}: {len(df)} observações, {df['gid'].nunique()} glebas; válidas (≥0,8): {len(val)}; "
          f"por sensor: {val['sensor'].value_counts().to_dict()}", flush=True)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--anos", default="2019")
    ap.add_argument("--estrato", default="S1")
    ap.add_argument("--workers", type=int, default=6)
    ap.add_argument("--max-lotes", type=int, default=None, help="para teste")
    args = ap.parse_args()
    ee.Initialize(project=base.PROJETO)
    for ano in anos_arg(args.anos):
        rodar_ano(ano, args.estrato, args.workers, args.max_lotes)


if __name__ == "__main__":
    main()
