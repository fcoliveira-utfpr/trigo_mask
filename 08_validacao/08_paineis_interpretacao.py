"""Painéis cegos para a interpretação da amostra de referência (uma figura por ponto).

Reproduz, fora do Code Editor, o que `10_app/interpretacao.js` mostra ao intérprete, sem nenhuma informação
do mapa (estrato, probabilidade) nem do SICOR:
  - série do NDVI do Sentinel-2 (SR harmonizado, Cloud Score+ cs_cdf ≥ 0,6), média 3 × 3 pixels no ponto,
    de mar a dez do ano-safra;
  - série do VH do Sentinel-1 (IW, dB), média num raio de 15 m;
  - compósitos medianos mensais (mai–nov) em cor verdadeira e em falsa cor (B8, B11, B4), janela de 640 m,
    com o pixel do ponto marcado.
Saída: dados/intermediarios/validacao/paineis_<versao>_<ano>/<id>.png e series_<versao>_<ano>.parquet.
Uso:   python 08_validacao/08_paineis_interpretacao.py --ano 2019 --versao s2r [--trabalhos 8]
"""

from __future__ import annotations

import argparse
import io
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import ee
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from PIL import Image

RAIZ = Path(__file__).resolve().parents[1]
VALID = RAIZ / "dados" / "intermediarios" / "validacao"
MESES = [5, 6, 7, 8, 9, 10, 11]
NOME_MES = {3: "mar", 4: "abr", 5: "mai", 6: "jun", 7: "jul", 8: "ago", 9: "set", 10: "out", 11: "nov", 12: "dez"}


def colecoes(ano: int):
    ini, fim = ee.Date.fromYMD(ano, 3, 1), ee.Date.fromYMD(ano, 12, 31)
    csp = ee.ImageCollection("GOOGLE/CLOUD_SCORE_PLUS/V1/S2_HARMONIZED")

    def prep(im):
        m = im.updateMask(im.select("cs_cdf").gte(0.6)).select(["B2", "B3", "B4", "B8", "B11"]).divide(10000)
        return m.addBands(m.normalizedDifference(["B8", "B4"]).rename("NDVI")).copyProperties(im, ["system:time_start"])

    s2 = ee.ImageCollection("COPERNICUS/S2_SR_HARMONIZED").filterDate(ini, fim).linkCollection(csp, ["cs_cdf"]).map(prep)
    s1 = (ee.ImageCollection("COPERNICUS/S1_GRD").filterDate(ini, fim)
          .filter(ee.Filter.eq("instrumentMode", "IW"))
          .filter(ee.Filter.listContains("transmitterReceiverPolarisation", "VH")).select("VH"))
    return s2, s1


def series(pt: ee.Geometry, s2, s1) -> pd.DataFrame:
    def red(col, banda, raio, escala):
        def f(im):
            v = im.select(banda).reduceRegion(ee.Reducer.mean(), pt.buffer(raio), escala).get(banda)
            return ee.Feature(None, {"t": im.get("system:time_start"), "v": v})
        fc = col.filterBounds(pt).map(f).filter(ee.Filter.notNull(["v"]))
        return pd.DataFrame(fc.reduceColumns(ee.Reducer.toList(2), ["t", "v"]).get("list").getInfo(), columns=["t", "v"])

    a = red(s2, "NDVI", 15, 10).assign(var="NDVI")
    b = red(s1, "VH", 15, 10).assign(var="VH")
    d = pd.concat([a, b])
    d["data"] = pd.to_datetime(d["t"], unit="ms")
    return d.drop(columns="t")


def chip(img, pt, bandas, vmax) -> np.ndarray:
    reg = pt.buffer(320).bounds()
    vis = img.visualize(bands=bandas, min=0, max=vmax)
    url = vis.getThumbURL({"region": reg, "dimensions": 128, "format": "png"})
    with urllib.request.urlopen(url, timeout=120) as r:
        return np.asarray(Image.open(io.BytesIO(r.read())).convert("RGB"))


def painel(linha, ano, s2, s1, pasta: Path) -> pd.DataFrame | None:
    arq = pasta / f"{linha.id}.png"
    pt = ee.Geometry.Point([linha.lon, linha.lat])
    for tentativa in range(4):
        try:
            d = series(pt, s2, s1)
            chips = {}
            for m in MESES:
                d0 = ee.Date.fromYMD(ano, m, 1)
                c = s2.filterDate(d0, d0.advance(1, "month")).filterBounds(pt).median()
                chips[m] = (chip(c, pt, ["B4", "B3", "B2"], 0.18), chip(c, pt, ["B8", "B11", "B4"], 0.45))
            break
        except Exception as e:  # rede / GEE ocupado
            err = e
    else:
        print(f"{linha.id}: falhou ({err})", flush=True)
        return None

    fig = plt.figure(figsize=(15, 4.2))
    gs = fig.add_gridspec(2, 10, width_ratios=[1.6, 1.6, 0.45] + [1] * 7, hspace=0.08, wspace=0.05)
    ax = fig.add_subplot(gs[:, :2])
    n = d[d["var"] == "NDVI"].sort_values("data")
    v = d[d["var"] == "VH"].sort_values("data")
    ax.plot(n["data"], n["v"], "o-", color="tab:green", ms=4, lw=1.2, label="NDVI")
    ax.set_ylim(-0.1, 1.0)
    ax.set_ylabel("NDVI")
    ax.grid(alpha=0.3)
    ax2 = ax.twinx()
    ax2.plot(v["data"], v["v"], ".-", color="tab:purple", ms=3, lw=0.8, alpha=0.7, label="VH (dB)")
    ax2.set_ylim(-28, -8)
    ax2.set_ylabel("VH (dB)", color="tab:purple")
    meses = pd.date_range(f"{ano}-03-01", f"{ano}-12-01", freq="MS")
    ax.set_xticks(meses)
    ax.set_xticklabels([NOME_MES[m.month] for m in meses], fontsize=8)
    ax.set_xlim(pd.Timestamp(f"{ano}-03-01"), pd.Timestamp(f"{ano}-12-31"))
    ax.set_title(f"{linha.id}  ({linha.lat:.4f}, {linha.lon:.4f})", fontsize=10)
    for j, m in enumerate(MESES):
        for i in range(2):
            a = fig.add_subplot(gs[i, 3 + j])
            im = chips[m][i]
            a.imshow(im)
            h, w = im.shape[:2]
            a.add_patch(plt.Rectangle((w / 2 - 2.5, h / 2 - 2.5), 5, 5, fill=False, ec="magenta", lw=1.2))
            a.set_xticks([]), a.set_yticks([])
            if i == 0:
                a.set_title(NOME_MES[m], fontsize=9)
    fig.savefig(arq, dpi=80, bbox_inches="tight")
    plt.close(fig)
    return d.assign(id=linha.id)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--ano", type=int, default=2019)
    ap.add_argument("--versao", default="s2r")
    ap.add_argument("--trabalhos", type=int, default=8)
    args = ap.parse_args()
    ee.Initialize(project="mapbiomas-brazil")
    pts = pd.read_csv(VALID / f"ref_{args.versao}_{args.ano}_interpretacao.csv")
    pasta = VALID / f"paineis_{args.versao}_{args.ano}"
    pasta.mkdir(exist_ok=True)
    falta = [r for r in pts.itertuples() if not (pasta / f"{r.id}.png").exists()]
    print(f"{len(falta)} painéis a gerar", flush=True)
    s2, s1 = colecoes(args.ano)
    arq_s = VALID / f"series_{args.versao}_{args.ano}.parquet"
    feitas = [pd.read_parquet(arq_s)] if arq_s.exists() else []
    with ThreadPoolExecutor(args.trabalhos) as ex:
        for k, d in enumerate(ex.map(lambda r: painel(r, args.ano, s2, s1, pasta), falta), 1):
            if d is not None:
                feitas.append(d)
            if k % 25 == 0:
                print(f"{k}/{len(falta)}", flush=True)
                pd.concat(feitas).to_parquet(arq_s)
    if feitas:
        pd.concat(feitas).drop_duplicates(["id", "var", "data"]).to_parquet(arq_s)


if __name__ == "__main__":
    main()
