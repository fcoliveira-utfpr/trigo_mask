"""Figura 3 do artigo: mapa do trigo de 2019 (s2r, limiar 74) no domínio e dois zooms a 10 m.

(a) fração de trigo em células de 1 km (média de p ≥ limiar dos pixels de 10 m), no domínio S1;
(b, c) zooms de 8 × 8 km: compósito Sentinel-2 (mediana ago–set, Cloud Score+) em falsa cor (NIR, vermelho, verde)
com o trigo mapeado em contorno. Elementos cartográficos de cartografia.py; projeção EPSG:5880.
Lê os blocos p_trigo_s2r_2019_* do GEE (ee.data.computePixels) e guarda os arrays em cache
(09_figuras/artigo/cache_fig03.npz). Saída: 09_figuras/artigo/fig03_map_2019.png
Uso: python 09_figuras/figura03_mapa.py [--refazer | --zooms]
"""

from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

import ee
import matplotlib
import matplotlib.patheffects

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.colors import BoundaryNorm, ListedColormap
from matplotlib.patches import Patch, Rectangle

RAIZ = Path(__file__).resolve().parents[1]
_s = importlib.util.spec_from_file_location("fa", RAIZ / "09_figuras" / "figuras_artigo.py")
fa = importlib.util.module_from_spec(_s)
_s.loader.exec_module(fa)
gf = fa.gf
ca = fa.ca
BASE = "projects/fcoliveira/assets/TRIGO"
ANO, VERSAO = 2019, "s2r"
CACHE = fa.SAIDA / "cache_fig03.npz"
CRS = "EPSG:5880"                 # SIRGAS 2000 / Brazil Polyconic (m)
CEL = 1000                        # célula da visão geral (m)
# janelas de 8 km com mais trigo num raio de 60 km de Cascavel (PR) e de Cruz Alta (RS)
ZOOMS = {"b": (-53.168, -24.952, "Western Paraná"), "c": (-53.919, -28.113, "NW Rio Grande do Sul")}
LADO = 8000                       # lado do zoom (m)


def colecao() -> ee.Image:
    nomes, tok = [], None
    while True:
        r = ee.data.listAssets({"parent": f"{BASE}/mapa_{ANO}", "pageSize": 1000, **({"pageToken": tok} if tok else {})})
        nomes += [a["name"] for a in r.get("assets", []) if a["name"].split("/")[-1].startswith(f"p_trigo_{VERSAO}_{ANO}_")]
        tok = r.get("nextPageToken")
        if not tok:
            break
    print(len(nomes), "blocos", flush=True)
    return ee.ImageCollection(nomes).mosaic().select("p_trigo")


def pixels(img: ee.Image, x0: float, y1: float, escala: float, nx: int, ny: int, bandas: list[str]) -> np.ndarray:
    grade = {"dimensions": {"width": nx, "height": ny},
             "affineTransform": {"scaleX": escala, "shearX": 0, "translateX": x0,
                                 "shearY": 0, "scaleY": -escala, "translateY": y1},
             "crsCode": CRS}
    a = ee.data.computePixels({"expression": img.select(bandas), "fileFormat": "NUMPY_NDARRAY", "grid": grade})
    return np.stack([a[b].astype("float32") for b in bandas], axis=-1)


def s2_compositos() -> ee.Image:
    cs = ee.ImageCollection("GOOGLE/CLOUD_SCORE_PLUS/V1/S2_HARMONIZED")
    s2 = (ee.ImageCollection("COPERNICUS/S2_SR_HARMONIZED").filterDate(f"{ANO}-08-01", f"{ANO}-09-30")
          .linkCollection(cs, ["cs_cdf"]).map(lambda i: i.updateMask(i.select("cs_cdf").gte(0.6))))
    return s2.select(["B8", "B4", "B3"]).median()


def baixar() -> dict:
    ee.Initialize(project="mapbiomas-brazil")
    lim = json.loads((fa.CLS / "limiares.json").read_text())[VERSAO]
    p = colecao()
    trigo = p.gte(lim).unmask(0).rename("trigo")
    # visão geral: fração de trigo por célula
    mun = gf.municipios()
    mun = mun[mun["uf"].isin(fa.UFS)].to_crs(5880)
    x0, y0, x1, y1 = mun.total_bounds
    x0, y1 = np.floor(x0 / CEL) * CEL, np.ceil(y1 / CEL) * CEL
    nx, ny = int(np.ceil((x1 - x0) / CEL)), int(np.ceil((y1 - y0) / CEL))
    frac = (trigo.setDefaultProjection(CRS, None, 10)
            .reduceResolution(ee.Reducer.mean(), maxPixels=65536).reproject(crs=CRS, scale=CEL))
    # ladrilhos de 50 × 50 células (50 km); só os que tocam o domínio
    from concurrent.futures import ThreadPoolExecutor

    from shapely.geometry import box
    passo = 50
    dom = mun.union_all()
    tarefas = [(i, j) for i in range(0, ny, passo) for j in range(0, nx, passo)
               if dom.intersects(box(x0 + j * CEL, y1 - (i + passo) * CEL, x0 + (j + passo) * CEL, y1 - i * CEL))]
    total = np.zeros((ny, nx), "float32")

    def um(ij):
        i, j = ij
        h, w = min(passo, ny - i), min(passo, nx - j)
        for _ in range(4):
            try:
                return i, j, pixels(frac, x0 + j * CEL, y1 - i * CEL, CEL, w, h, ["trigo"])[..., 0]
            except Exception as e:                       # noqa: BLE001 (repete erros transitórios do GEE)
                err = e
                print("  erro, repetindo:", str(e)[:120], flush=True)
        raise err

    with ThreadPoolExecutor(8) as ex:
        for k, (i, j, a) in enumerate(ex.map(um, tarefas)):
            total[i:i + a.shape[0], j:j + a.shape[1]] = a
            print(f"  visão geral: ladrilho {k + 1} de {len(tarefas)}", flush=True)
    out = {"frac": total, "geo": np.array([x0, y1, CEL])}
    out.update(baixar_zooms(trigo))
    np.savez_compressed(CACHE, **out)
    return out


def baixar_zooms(trigo: ee.Image) -> dict:
    out = {}
    s2 = s2_compositos()
    for k, (lon, lat, _) in ZOOMS.items():
        c = ee.Geometry.Point([lon, lat]).transform(CRS, 1).coordinates().getInfo()
        zx0, zy1 = c[0] - LADO / 2, c[1] + LADO / 2
        n = int(LADO / 10)
        out[f"rgb_{k}"] = pixels(s2, zx0, zy1, 10, n, n, ["B8", "B4", "B3"])
        out[f"tr_{k}"] = pixels(trigo, zx0, zy1, 10, n, n, ["trigo"])[..., 0]
        out[f"xy_{k}"] = np.array(c)
        print("  zoom", k, flush=True)
    return out


def estica(rgb: np.ndarray) -> np.ndarray:
    o = np.empty_like(rgb)
    for b in range(3):
        lo, hi = np.nanpercentile(rgb[..., b], [2, 98])
        o[..., b] = np.clip((rgb[..., b] - lo) / (hi - lo), 0, 1)
    return o


def main() -> None:
    d = dict(np.load(CACHE)) if CACHE.exists() and "--refazer" not in sys.argv else baixar()
    if "--zooms" in sys.argv:                          # refaz só os detalhes, mantendo a visão geral
        ee.Initialize(project="mapbiomas-brazil")
        lim = json.loads((fa.CLS / "limiares.json").read_text())[VERSAO]
        d.update(baixar_zooms(colecao().gte(lim).unmask(0).rename("trigo")))
        np.savez_compressed(CACHE, **d)
    x0, y1, cel = d["geo"]
    f = d["frac"] * 100
    ny, nx = f.shape
    ext_r = (x0, x0 + nx * cel, y1 - ny * cel, y1)
    ufs = gf.ufs().to_crs(CRS)
    us = ufs[ufs["uf"].isin(fa.UFS)]
    b = us.total_bounds
    dx, dy = (b[2] - b[0]) * 0.04, (b[3] - b[1]) * 0.03
    ext = (b[0] - dx, b[1] - dy, b[2] + dx, b[3] + dy)
    fig = plt.figure(figsize=(fa.W2, fa.W2 * 0.74))
    gs = fig.add_gridspec(2, 2, width_ratios=[1.32, 1], wspace=0.06, hspace=0.16, left=0.06, right=0.99,
                          top=0.96, bottom=0.16)
    ax = fig.add_subplot(gs[:, 0])
    ca.fundo(ax, CRS, ext, fa.VIZINHOS, fs=6.5)
    ufs[~ufs["uf"].isin(fa.UFS)].plot(ax=ax, color=ca.TERRA, edgecolor=ca.LIMITE, lw=0.4, zorder=1)
    us.plot(ax=ax, color="#ffffff", edgecolor="none", zorder=1)
    lims = [0.5, 2, 5, 10, 20, 40, 100]
    im = ax.imshow(np.ma.masked_less(f, lims[0]), extent=ext_r, cmap=ListedColormap(fa.TRIGO),
                   norm=BoundaryNorm(lims, len(fa.TRIGO)), interpolation="nearest", zorder=2)
    us.boundary.plot(ax=ax, color=fa.TINTA, lw=0.6, zorder=3)
    ca.graticulado(ax, CRS, ext, passo=2, fs=6.5)
    for k, (lon, lat, nome) in ZOOMS.items():
        cx, cy = d[f"xy_{k}"]
        ax.add_patch(Rectangle((cx - 12e3, cy - 12e3), 24e3, 24e3, fill=False, ec="#c0362c", lw=1.1, zorder=6))
        ax.text(cx + 18e3, cy, f"({k})", color="#c0362c", fontsize=7.5, fontweight="bold", va="center", zorder=6,
                path_effects=[matplotlib.patheffects.withStroke(linewidth=2, foreground="white")])
    ca.norte(ax, 0.93, 0.96, 0.06)
    ca.escala(ax, 200, x=0.6, y=0.04, fundo_branco=True)
    cax = fig.add_axes([0.08, 0.085, 0.44, 0.018])
    cb = fig.colorbar(im, cax=cax, orientation="horizontal")
    cb.set_ticks(lims, labels=[f"{t:g}" for t in lims])
    cb.ax.tick_params(labelsize=6.5, length=2)
    cb.outline.set_linewidth(0.4)
    cb.set_label(f"Share of each {int(cel / 1000)}-km cell mapped as wheat in {ANO} (%)", fontsize=7)
    fa.letra(ax, "a")
    for i, (k, (lon, lat, nome)) in enumerate(ZOOMS.items()):
        a2 = fig.add_subplot(gs[i, 1])
        n = d[f"tr_{k}"].shape[0]
        rgb = estica(d[f"rgb_{k}"])
        rgb = 0.55 * rgb + 0.45 * rgb.mean(axis=-1, keepdims=True)     # falsa cor meio dessaturada
        a2.imshow(rgb, interpolation="nearest", extent=(0, n, n, 0))
        a2.imshow(np.ma.masked_less(d[f"tr_{k}"], 0.5), cmap=ListedColormap(["#ffd400"]), alpha=0.7,
                  interpolation="nearest", extent=(0, n, n, 0))
        a2.set_xlim(0, n)
        a2.set_ylim(n, 0)
        a2.set_xticks([])
        a2.set_yticks([])
        for s_ in a2.spines.values():
            s_.set_visible(True)
            s_.set_linewidth(0.6)
        a2.set_title(f"({k}) {nome} · {abs(lat):.2f}°S, {abs(lon):.2f}°W", loc="left", fontsize=7.5,
                     fontweight="bold")
        a2.add_patch(Rectangle((n - 250, n - 70), 200, 14, fc="white", ec="white", lw=0.5))
        a2.text(n - 150, n - 82, "2 km", color="white", ha="center", va="bottom", fontsize=6.5,
                fontweight="bold")
        if i == 0:
            a2.annotate("N", xy=(n - 40, 60), xytext=(n - 40, 150), ha="center", va="center", color="white",
                        fontsize=7, fontweight="bold",
                        arrowprops=dict(arrowstyle="-|>", color="white", lw=1.2))
    fig.legend([Patch(fc="#ffd400", ec="none", alpha=0.7)],
               ["Mapped wheat (10-m pixels)\nBackground: Sentinel-2 Aug–Sep median,\nfalse colour (NIR, red, green), desaturated"],
               loc="lower right", bbox_to_anchor=(0.99, 0.04), fontsize=6.5, frameon=False)
    fig.text(0.06, 0.0, "SIRGAS 2000 / Brazil Polyconic (EPSG:5880). Base maps: IBGE, Natural Earth.",
             fontsize=6.3, color=fa.TINTA2)
    fa.salvar(fig, "fig03_map_2019")


if __name__ == "__main__":
    main()
