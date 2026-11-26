"""Figura do mapa piloto de 2019 (probabilidade de trigo, Sentinel-2 só óptico) nos blocos-piloto.

Baixa do GEE uma miniatura (1000 px) de p_trigo dentro da máscara agrícola e desenha as glebas de trigo
do SICOR por cima. Saída: docs/figuras/fig20_mapa_piloto_2019_<bloco>.png
Uso: python 09_figuras/fig20_mapa_piloto.py --ano 2019 --blocos 98_164 101_169
"""

from __future__ import annotations

import argparse
import io
from pathlib import Path

import ee
import geopandas as gpd
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import requests
from PIL import Image

RAIZ = Path(__file__).resolve().parents[1]
PASTA = "projects/mapbiomas-brazil/assets/TRIGO/piloto"


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--ano", type=int, default=2019)
    ap.add_argument("--blocos", nargs="+", required=True)
    args = ap.parse_args()
    ee.Initialize(project="mapbiomas-brazil")
    rot = gpd.read_parquet(RAIZ / "dados" / "intermediarios" / "sicor" / "rotulos" / f"rotulos_sicor_{args.ano}.parquet")
    for bloco in args.blocos:
        img = ee.Image(f"{PASTA}/p_trigo_s2_{args.ano}_{bloco}")
        reg = img.geometry().bounds()
        bb = reg.coordinates().getInfo()[0]
        xs, ys = [c[0] for c in bb], [c[1] for c in bb]
        vis = img.select("p_trigo").visualize(min=0, max=100, palette=["f7f4e9", "d9c27a", "8c6d1f", "1b5e20"])
        fundo = ee.Image(1).visualize(palette=["bdbdbd"]).updateMask(img.select("mascara_agricola").Not())
        url = ee.ImageCollection([ee.Image(1).visualize(palette=["ffffff"]), fundo, vis]).mosaic().getThumbURL(
            {"region": reg, "dimensions": 1000, "format": "png"})
        im = Image.open(io.BytesIO(requests.get(url, timeout=300).content))
        fig, ax = plt.subplots(figsize=(8, 8))
        ax.imshow(im, extent=[min(xs), max(xs), min(ys), max(ys)])
        g = rot[rot["apto"] & rot["bloco_50km"].eq(bloco) & rot["classe"].eq("trigo")].to_crs(4326)
        g.boundary.plot(ax=ax, color="#c62828", linewidth=0.3)
        ax.set_xlim(min(xs), max(xs)); ax.set_ylim(min(ys), max(ys))
        ax.set_title(f"Probabilidade de trigo, {args.ano}, bloco {bloco} (S2 só óptico)\n"
                     "verde = alta; cinza = fora da máscara agrícola; contornos = glebas de trigo do SICOR",
                     fontsize=9)
        ax.set_xlabel("longitude"); ax.set_ylabel("latitude")
        saida = RAIZ / "docs" / "figuras" / f"fig20_mapa_piloto_{args.ano}_{bloco}.png"
        fig.savefig(saida, dpi=150, bbox_inches="tight")
        print(saida)


if __name__ == "__main__":
    main()
