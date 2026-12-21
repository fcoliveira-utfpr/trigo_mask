"""Elementos cartográficos dos mapas do artigo: graticulado rotulado, seta do norte, escala gráfica,
países vizinhos e oceano. Funciona para qualquer CRS projetado em metros (Albers do projeto, EPSG:5880).

Países: Natural Earth 1:50 m (dados/brutos/naturalearth/america_sul.parquet, de ne_50m_admin_0_countries).
"""

from __future__ import annotations

from pathlib import Path

import geopandas as gpd
import numpy as np
from matplotlib.patches import Polygon, Rectangle
from shapely.geometry import LineString, box

RAIZ = Path(__file__).resolve().parents[1]
NE = RAIZ / "dados" / "brutos" / "naturalearth" / "america_sul.parquet"
OCEANO = "#e8eef3"
TERRA = "#f2f1ec"
LIMITE = "#b9b8b0"
TINTA = "#232326"


def paises(crs) -> gpd.GeoDataFrame:
    return gpd.read_parquet(NE).to_crs(crs)


def fundo(ax, crs, ext, rotulos: dict | None = None, fs: float = 6.5) -> None:
    """Oceano, países vizinhos (cinza claro) e rótulos opcionais {nome: (lon, lat)}."""
    ax.set_facecolor(OCEANO)
    p = paises(crs)
    p = p[p.intersects(box(*ext))]
    p.plot(ax=ax, color=TERRA, edgecolor=LIMITE, lw=0.4, zorder=0)
    for nome, (lon, lat) in (rotulos or {}).items():
        x, y = gpd.points_from_xy([lon], [lat], crs=4326).to_crs(crs)[0].coords[0]
        ax.text(x, y, nome, fontsize=fs, color="#8a8980", ha="center", va="center", style="italic", zorder=1)


def graticulado(ax, crs, ext, passo: float = 2.0, fs: float = 6.5, cor: str = "#9b9a92") -> None:
    """Paralelos e meridianos a cada `passo` graus, rotulados nas bordas inferior e esquerda."""
    x0, y0, x1, y1 = ext
    ll = gpd.GeoSeries([box(*ext)], crs=crs).to_crs(4326).total_bounds
    lons = np.arange(np.floor(ll[0] / passo) * passo - passo, ll[2] + 2 * passo, passo)
    lats = np.arange(np.floor(ll[1] / passo) * passo - passo, ll[3] + 2 * passo, passo)
    quadro = box(*ext)
    xt, yt = [], []
    for lon in lons:
        g = gpd.GeoSeries([LineString([(lon, la) for la in np.linspace(lats[0], lats[-1], 200)])], crs=4326)
        g = g.to_crs(crs).iloc[0]
        c = g.intersection(quadro)
        if c.is_empty:
            continue
        ax.plot(*np.array(g.coords).T, color=cor, lw=0.35, ls=(0, (4, 3)), zorder=5)
        base = g.intersection(LineString([(x0, y0), (x1, y0)]))
        if not base.is_empty and x0 + 0.04 * (x1 - x0) < base.x < x1 - 0.02 * (x1 - x0):
            xt.append((base.x, f"{abs(lon):g}°W"))
    for lat in lats:
        g = gpd.GeoSeries([LineString([(lo, lat) for lo in np.linspace(lons[0], lons[-1], 200)])], crs=4326)
        g = g.to_crs(crs).iloc[0]
        if g.intersection(quadro).is_empty:
            continue
        ax.plot(*np.array(g.coords).T, color=cor, lw=0.35, ls=(0, (4, 3)), zorder=5)
        esq = g.intersection(LineString([(x0, y0), (x0, y1)]))
        if not esq.is_empty and y0 + 0.04 * (y1 - y0) < esq.y < y1 - 0.02 * (y1 - y0):
            yt.append((esq.y, f"{abs(lat):g}°S"))
    ax.set_xlim(x0, x1)
    ax.set_ylim(y0, y1)
    ax.set_xticks([v for v, _ in xt], [t for _, t in xt])
    ax.set_yticks([v for v, _ in yt], [t for _, t in yt], rotation=90, va="center")
    ax.tick_params(labelsize=fs, length=2, width=0.5, pad=1.5, colors=TINTA)
    for s in ax.spines.values():
        s.set_visible(True)
        s.set_linewidth(0.6)
        s.set_color(TINTA)
        s.set_zorder(10)
    ax.set_aspect("equal")


def norte(ax, x: float = 0.94, y: float = 0.9, tam: float = 0.06, fs: float = 7) -> None:
    """Seta do norte em coordenadas de eixo (metade preta, metade branca)."""
    t = ax.transAxes
    r = ax.get_window_extent()
    w = tam * 0.45 * r.height / r.width
    ax.add_patch(Polygon([(x, y), (x - w, y - tam), (x, y - tam * 0.72)], closed=True, fc=TINTA, ec=TINTA, lw=0.5,
                         transform=t, zorder=20))
    ax.add_patch(Polygon([(x, y), (x + w, y - tam), (x, y - tam * 0.72)], closed=True, fc="white", ec=TINTA, lw=0.5,
                         transform=t, zorder=20))
    ax.text(x, y + 0.012, "N", transform=t, ha="center", va="bottom", fontsize=fs, fontweight="bold", color=TINTA,
            zorder=20)


def escala(ax, km: float, x: float = 0.05, y: float = 0.05, partes: int = 4, fs: float = 6.5,
           cor: str = TINTA, fundo_branco: bool = False) -> None:
    """Escala gráfica de `km` quilômetros, com segmentos alternados, ancorada em (x, y) do eixo."""
    (ex0, ex1), (ey0, ey1) = ax.get_xlim(), ax.get_ylim()
    X = ex0 + x * (ex1 - ex0)
    Y = ey0 + y * (ey1 - ey0)
    L = km * 1000
    h = 0.012 * (ey1 - ey0)
    if fundo_branco:
        ax.add_patch(Rectangle((X - 0.02 * (ex1 - ex0), Y - 0.035 * (ey1 - ey0)), L + 0.04 * (ex1 - ex0),
                               0.085 * (ey1 - ey0), fc="white", ec="none", alpha=0.85, zorder=19))
    for i in range(partes):
        ax.add_patch(Rectangle((X + i * L / partes, Y), L / partes, h, fc=cor if i % 2 == 0 else "white", ec=cor,
                               lw=0.5, zorder=20))
    for v in (0, km / 2, km):
        ax.text(X + v * 1000, Y + 1.8 * h, f"{v:g}", ha="center", va="bottom", fontsize=fs, color=cor, zorder=20)
    ax.text(X + L + 0.012 * (ex1 - ex0), Y + h / 2, "km", ha="left", va="center", fontsize=fs, color=cor, zorder=20)
