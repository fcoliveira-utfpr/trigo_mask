"""Figuras do artigo (Environmental Monitoring and Assessment, Springer; em inglês), a partir dos resultados
salvos. Saída: 09_figuras/artigo/*.png (300 dpi).

Figuras sem GEE (a fig03, mapa de 2019 com zooms, está em figura03_mapa.py):
  fig01 study area          fig02 workflow             fig04 accuracy (UA, recall, confusion)
  fig05 area × PAM          fig06 area by state        fig07 2025 diagnosis
  fig08 winter cover        fig09 feature importance   fig10 municipal wheat share 2017–2025
  figS1 omission by field size
Paleta: a de gerar_figuras.py (validada para daltonismo); rampa sequencial "trigo" para área e divergente
(azul–cinza–laranja) para razões. Elementos cartográficos em cartografia.py.
Largura Springer: 84 mm (1 coluna), 174 mm (2 colunas); fonte Arial.
Uso: python 09_figuras/figuras_artigo.py [prefixos...]
"""

from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

import geopandas as gpd
import matplotlib
import matplotlib.patches
import matplotlib.patheffects

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.colors import BoundaryNorm, ListedColormap
from matplotlib.lines import Line2D
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch, Patch
from statsmodels.stats.proportion import proportion_confint

RAIZ = Path(__file__).resolve().parents[1]
_s = importlib.util.spec_from_file_location("gf", RAIZ / "09_figuras" / "gerar_figuras.py")
gf = importlib.util.module_from_spec(_s)
_s.loader.exec_module(gf)
_s = importlib.util.spec_from_file_location("area", RAIZ / "08_validacao" / "01_area_pam.py")
area = importlib.util.module_from_spec(_s)
_s.loader.exec_module(area)
_s = importlib.util.spec_from_file_location("ca", RAIZ / "09_figuras" / "cartografia.py")
ca = importlib.util.module_from_spec(_s)
_s.loader.exec_module(ca)

INT, VAL, CLS = gf.INT, RAIZ / "dados" / "intermediarios" / "validacao", RAIZ / "dados" / "intermediarios" / "classificacao"
SAIDA = RAIZ / "09_figuras" / "artigo"
UFS = ["PR", "SC", "RS"]
UF_COR = {k: gf.UF_COR[k] for k in UFS}
TINTA, TINTA2, MUDO, GRADE, EIXO, FUNDO = gf.TINTA, gf.TINTA2, gf.MUDO, gf.GRADE, gf.EIXO, "#ffffff"
AZUL, VERMELHO = gf.AZUL, gf.VERMELHO
W1, W2 = 84 / 25.4, 174 / 25.4
# rampa sequencial (área de trigo; claro → escuro) e divergente (razão mapa/PAM; neutro em 1)
TRIGO = ["#fbf3d5", "#f5dc92", "#ebbb54", "#d58f2a", "#a8641a", "#6f3d10"]
DIVERG = ["#184f95", "#3987e5", "#9ec5f4", "#e4e3dd", "#f4b896", "#de7446", "#a8381c"]
DIVERG_LIM = [0, 0.5, 2 / 3, 0.8, 1.25, 1.5, 2, 1e9]
DIVERG_ROT = ["< 0.5", "0.5–0.67", "0.67–0.8", "0.8–1.25", "1.25–1.5", "1.5–2", "> 2"]
VIZINHOS = {"PARAGUAY": (-56.2, -24.6), "ARGENTINA": (-57.8, -29.0), "URUGUAY": (-55.9, -32.3)}
PRODUTO = {2017: "s2r", 2018: "s2r", 2019: "s2r", 2020: "s2r", 2021: "s2r",
           2022: "s2", 2023: "s2", 2024: "s2", 2025: "s2r"}
SAFRAS = list(PRODUTO)
CLASSE_EN = {"aveia": "Oats", "cevada": "Barley", "triticale": "Triticale", "outras_inverno": "Other winter crops",
             "milho_2safra": "Second-season maize", "irrigada_inverno": "Irrigated winter crops",
             "canola": "Canola", "pousio": "Fallow (MapBiomas)", "pastagem": "Pasture", "campo": "Grassland",
             "floresta": "Forest", "trigo": "Wheat"}
FASE_EN = {"estabelecimento": "Establish.", "perfilhamento": "Tillering", "alongamento": "Stem elong.",
           "espigamento": "Heading", "enchimento": "Grain fill", "maturacao": "Maturity"}

plt.rcParams.update({"font.family": "Arial", "font.size": 7.5, "axes.titlesize": 8, "axes.labelsize": 7.5,
                     "xtick.labelsize": 7, "ytick.labelsize": 7, "legend.fontsize": 7,
                     "figure.facecolor": FUNDO, "axes.facecolor": FUNDO, "savefig.facecolor": FUNDO})


def salvar(fig, nome: str) -> None:
    SAIDA.mkdir(parents=True, exist_ok=True)
    fig.savefig(SAIDA / f"{nome}.png", dpi=300, bbox_inches="tight")
    plt.close(fig)


def letra(ax, s: str) -> None:
    ax.set_title(f"({s})", loc="left", fontweight="bold", fontsize=8)


def grade_y(ax) -> None:
    ax.yaxis.grid(True, color=GRADE, lw=0.5)
    ax.set_axisbelow(True)


def wilson(k, n):
    return proportion_confint(k, n, method="wilson")


def pam_s1() -> pd.DataFrame:
    p = area.pam_trigo()
    return p[p["cod_mun"].isin(area.municipios_s1())]


# ------------------------------------------------------------------------------------------------ fig01
def dominio_ext(m, margem=0.04) -> tuple:
    x0, y0, x1, y1 = m.total_bounds
    dx, dy = (x1 - x0) * margem, (y1 - y0) * margem
    return x0 - dx, y0 - dy, x1 + dx, y1 + dy


def rotulos_uf(ax, u, fs=8) -> None:
    nomes = {"PR": "PARANÁ", "SC": "SANTA\nCATARINA", "RS": "RIO GRANDE\nDO SUL"}
    desloc = {"PR": (40e3, 60e3), "SC": (110e3, -10e3), "RS": (60e3, -40e3)}
    for uf, nome in nomes.items():
        g = u.set_index("uf").loc[uf, "geometry"].representative_point()
        ax.text(g.x + desloc[uf][0], g.y + desloc[uf][1], nome, ha="center", va="center", fontsize=fs,
                color=TINTA, fontweight="bold", linespacing=0.95, zorder=12,
                path_effects=[matplotlib.patheffects.withStroke(linewidth=2, foreground="white")])


def fig01_area_estudo() -> None:
    import matplotlib.patheffects  # noqa: F401
    mun = gf.municipios()
    mun = mun[mun["uf"].isin(UFS)]
    p = pam_s1()
    media = p[p["ano"].between(2017, 2025)].groupby("cod_mun")["area_plantada_ha"].mean()
    m = mun.merge(media.rename("ha"), left_on="cod_mun", right_index=True, how="left").fillna({"ha": 0})
    lim = [0, 100, 1000, 3000, 6000, 12000, 1e9]
    rot = ["< 0.1", "0.1–1", "1–3", "3–6", "6–12", "> 12"]
    cmap, norm = ListedColormap(TRIGO), BoundaryNorm(lim, len(TRIGO))
    u = gf.ufs()
    us = u[u["uf"].isin(UFS)]
    ext = dominio_ext(m, 0.05)
    fig = plt.figure(figsize=(W2, W2 * 0.62))
    ax = fig.add_axes([0.06, 0.06, 0.62, 0.9])
    ca.fundo(ax, gf.ALBERS, ext, {**VIZINHOS, "Atlantic\nOcean": (-48.3, -30.6), "BRAZIL": (-49.2, -22.6)}, fs=7)
    u[~u["uf"].isin(UFS)].plot(ax=ax, color=ca.TERRA, edgecolor=ca.LIMITE, lw=0.4, zorder=1)
    m.plot(ax=ax, column="ha", cmap=cmap, norm=norm, linewidth=0.08, edgecolor="#ffffff", zorder=2)
    us.boundary.plot(ax=ax, color=TINTA, lw=0.7, zorder=3)
    a = gpd.read_parquet(INT / "series" / "2019_S1" / "amostra.parquet")
    a = a[a["classe"] == "trigo"].to_crs(gf.ALBERS)
    pts = a.representative_point()
    ax.scatter(pts.x, pts.y, s=0.8, color="#1f3f8a", lw=0, alpha=0.7, zorder=4)
    rotulos_uf(ax, us)
    ca.graticulado(ax, gf.ALBERS, ext, passo=2, fs=7)
    ca.norte(ax, 0.95, 0.95, 0.065)
    ca.escala(ax, 200, x=0.62, y=0.04, fundo_branco=True)
    # legenda à direita do mapa
    hs = [Patch(fc=c, ec=EIXO, lw=0.3) for c in TRIGO]
    lg = fig.legend(hs, rot, title="Mean wheat area per\nmunicipality, PAM\n2017–2025 (kha)", loc="upper left",
                    bbox_to_anchor=(0.7, 0.62), title_fontsize=7.5, alignment="left", frameon=False)
    fig.legend([Line2D([], [], marker="o", ls="", ms=3, color="#1f3f8a")],
               ["SICOR wheat fields,\n2019 season (n = 1,500)"], loc="upper left", bbox_to_anchor=(0.7, 0.3),
               frameon=False)
    fig.add_artist(lg)
    # mapa de localização: América do Sul, Brasil e área de estudo
    ins = fig.add_axes([0.72, 0.64, 0.26, 0.33])
    sa = ca.paises(gf.ALBERS)
    ins.set_facecolor(ca.OCEANO)
    sa.plot(ax=ins, color=ca.TERRA, edgecolor=ca.LIMITE, lw=0.3)
    sa[sa["NAME"] == "Brazil"].plot(ax=ins, color="#dddbd2", edgecolor="#8a8980", lw=0.4)
    us.plot(ax=ins, color=TRIGO[3], edgecolor="none")
    bx = sa.total_bounds
    ins.set_xlim(bx[0] + 4e5, bx[2] - 1e5)
    ins.set_ylim(bx[1] + 1.2e6, bx[3] + 1e5)
    ins.set_xticks([])
    ins.set_yticks([])
    for s_ in ins.spines.values():
        s_.set_linewidth(0.6)
    ins.add_patch(matplotlib.patches.Rectangle((ext[0], ext[1]), ext[2] - ext[0], ext[3] - ext[1], fill=False,
                                               ec=TINTA, lw=0.8))
    ins.text(0.5, 0.97, "South America", transform=ins.transAxes, ha="center", va="top", fontsize=6.5,
             color=TINTA2)
    fig.text(0.7, 0.04, "Datum SIRGAS 2000; Albers equal-area\nconic projection, central meridian 54°W.\n"
             "Base maps: IBGE, Natural Earth.", fontsize=6.5, color=TINTA2, va="bottom")
    salvar(fig, "fig01_study_area")


# ------------------------------------------------------------------------------------------------ fig02
def fig02_fluxo() -> None:
    fig, ax = plt.subplots(figsize=(W2, 4.8))
    ax.set_xlim(0, 100)
    ax.set_ylim(0, 100)
    ax.set_axis_off()

    def caixa(x, y, w, h, txt, cor="#ffffff", borda=EIXO, peso="normal"):
        ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.3,rounding_size=1.2", fc=cor, ec=borda,
                                    lw=0.8))
        ax.text(x + w / 2, y + h / 2, txt, ha="center", va="center", fontsize=6.1, color=TINTA, fontweight=peso,
                linespacing=1.25)

    def seta(x0, y0, x1, y1):
        ax.add_patch(FancyArrowPatch((x0, y0), (x1, y1), arrowstyle="-|>", mutation_scale=8, color=TINTA2, lw=0.8))

    for x, t in ((2, "Inputs"), (36, "Mapping"), (70, "Validation")):
        ax.text(x, 97, t, fontsize=8, fontweight="bold", color=TINTA, va="top")
    # entradas
    caixa(2, 74, 26, 15, "SICOR rural credit records\nwheat, oats, barley, triticale,\nmaize, canola, vegetables\n(field polygons, 2017–2025)")
    caixa(2, 54, 26, 14, "Sentinel-2 SR + Cloud Score+\nSentinel-1 GRD (VV, VH)\n2017–2021, 2025")
    caixa(2, 36, 26, 12, "MapBiomas Col. 10\nbackground + cropland mask")
    caixa(2, 18, 26, 12, "IBGE PAM (municipal area)\nConab, Census 2017")
    caixa(2, 2, 26, 11, "ERA5-Land (winter climate)")
    # mapeamento
    caixa(33, 76, 31, 13, "Label curation: temporal coherence\nof the winter cycle (Eq. 2)")
    caixa(33, 58, 31, 13, "Phenology: emergence, peak, maturity;\nsix phase composites in days\nafter the detected emergence")
    caixa(33, 40, 31, 13, "XGBoost wheat vs. other, per pixel\n(10 m); 5-fold 50-km spatial blocks")
    caixa(33, 20, 31, 15, "Threshold\n(a) fixed: calibrated vs. PAM 2019\n(b) annual: recall on SICOR fields\nof the season (no PAM)",
          cor="#eef4fc", borda=AZUL[4])
    caixa(33, 2, 31, 12, "Annual wheat maps 2017–2025\n(S2 + S1 where available)", cor=AZUL[4], borda=AZUL[4])
    ax.texts[-1].set_color("white")
    for y0, y1 in ((76, 71.5), (58, 53.5), (40, 35.5), (20, 14.5)):
        seta(48.5, y0, 48.5, y1)
    for y in (81.5, 61, 42, 24):
        seta(28.8, y, 32.4, y)
    caixa(69, 74, 29, 15, "Commission: stratified random\nsample 2019 (n = 442);\nphenological rule from SICOR,\nvisual check, agronomist adjudication")
    caixa(69, 54, 29, 14, "Omission and crop confusion:\nSICOR fields outside the\nspatial fold, per season")
    caixa(69, 36, 29, 12, "Area: municipality, RGI, state\nvs. PAM and Conab")
    caixa(69, 18, 29, 12, "Drivers of between-season\ndrift (data, radar, climate)")
    caixa(69, 2, 29, 11, "Winter cover crops: sample\ncycles vs. grain cereals")
    for y in (81.5, 61, 42, 24, 7.5):
        seta(64.8, 8, 68.4, y)
    salvar(fig, "fig02_workflow")


# ------------------------------------------------------------------------------------------------ fig04
def fig04_acuracia() -> None:
    fig = plt.figure(figsize=(W2, 5.2))
    gs = fig.add_gridspec(2, 2, width_ratios=[0.7, 1.6], height_ratios=[1.3, 0.9], wspace=0.3, hspace=0.8)
    # (a) acurácia do usuário por referência
    ax = fig.add_subplot(gs[0, 0])
    t1 = pd.read_csv(VAL / "artigo_T1_comissao.csv")
    nomes = {"regra": "Rule", "visual": "Visual", "final (consenso + adjudicação)": "Final"}
    desc = 0.057                                     # outros cereais mapeados como trigo (5,7% da área)
    for i, (ref, rot) in enumerate(nomes.items()):
        r = t1[t1["referencia"] == ref].iloc[0]
        k = int(round(r["acuracia_usuario"] * r["n"]))
        lo, hi = proportion_confint(k, r["n"], method="beta")
        ax.errorbar(i - 0.12, k / r["n"], yerr=[[k / r["n"] - lo], [hi - k / r["n"]]], fmt="o", ms=4.5,
                    color=AZUL[5], capsize=2, lw=1)
        w = k / r["n"] * (1 - desc)
        ax.errorbar(i + 0.12, w, yerr=[[(k / r["n"] - lo) * (1 - desc)], [(hi - k / r["n"]) * (1 - desc)]],
                    fmt="s", ms=4, mfc="white", color=AZUL[5], capsize=2, lw=1)
    ax.set_xticks(range(3), list(nomes.values()))
    ax.set_xlim(-0.5, 2.5)
    ax.set_ylim(0.78, 1.005)
    ax.set_ylabel("User's accuracy (2019 sample, stratum 1)")
    ax.legend([Line2D([], [], marker="o", ls="", color=AZUL[5]),
               Line2D([], [], marker="s", ls="", mfc="white", color=AZUL[5])],
              ["Winter cereal", "Wheat"], loc="lower right", fontsize=6.5)
    grade_y(ax)
    letra(ax, "a")
    # (b) revocação por safra
    ax = fig.add_subplot(gs[0, 1])
    o = pd.read_csv(VAL / "omissao_glebas_ano.csv").set_index("ano")
    g = pd.read_parquet(VAL / "omissao_glebas.parquet")
    x = np.arange(len(SAFRAS))
    for j, (col, rot, mk, mfc, dx) in enumerate((
            ("acerto_fixo", "Coherent fields, fixed threshold", "o", AZUL[5], -0.18),
            ("acerto_rec", "Coherent fields, annual threshold", "o", "white", 0.0),
            ("todas_fixo", "All declared fields, fixed (lower bound)", "v", MUDO, 0.18))):
        ys, lo, hi = [], [], []
        for a in SAFRAS:
            d = g[g["ano"] == a]
            if col == "todas_fixo":
                n = o.loc[a, "declaradas"]
                k = int(d["acerto_fixo"].sum())
            else:
                d = d[d["grupo"] == "coerente"]
                n, k = len(d), int(d[col].sum())
            l, h = wilson(k, n)
            ys.append(k / n); lo.append(k / n - l); hi.append(h - k / n)
        cor = MUDO if mk == "v" else AZUL[5]
        ax.errorbar(x + dx, ys, yerr=[lo, hi], fmt=mk, ms=4, mfc=mfc, color=cor, capsize=1.5, lw=0.8, label=rot)
    ax.axvspan(4.5, 7.5, color="#f1f0ec", zorder=0)
    ax.text(6, 0.405, "optical only", ha="center", fontsize=6.5, color=TINTA2)
    ax.set_xticks(x, [str(a) for a in SAFRAS], rotation=45)
    ax.set_ylim(0.4, 0.95)
    ax.set_ylabel("Wheat recall (SICOR, out-of-fold)")
    ax.legend(loc="upper center", ncol=3, fontsize=6, bbox_to_anchor=(0.45, -0.22), columnspacing=0.8,
              handletextpad=0.3)
    grade_y(ax)
    letra(ax, "b")
    # (c) outras classes mapeadas como trigo (com radar, todas as safras)
    ax = fig.add_subplot(gs[1, :])
    t2 = pd.read_csv(VAL / "artigo_T2_oof_ic.csv")
    t2 = t2[(t2["versao"] == "s2r") & (t2["safra"] == "todas") & (t2["classe"] != "trigo")]
    t2 = t2.sort_values("frac_mapeada_trigo")
    y = np.arange(len(t2))
    ax.barh(y, t2["frac_mapeada_trigo"], color=AZUL[3], height=0.6)
    ax.errorbar(t2["frac_mapeada_trigo"], y, xerr=[t2["frac_mapeada_trigo"] - t2["ic_lo"],
                                                   t2["ic_hi"] - t2["frac_mapeada_trigo"]],
                fmt="none", color=TINTA2, lw=0.8, capsize=1.5)
    ax.set_yticks(y, [f"{CLASSE_EN[c]} ({n:,})" for c, n in zip(t2["classe"], t2["n"])])
    ax.set_xlabel("Fraction mapped as wheat")
    ax.xaxis.grid(True, color=GRADE, lw=0.5)
    ax.set_axisbelow(True)
    letra(ax, "c")
    salvar(fig, "fig04_accuracy")


# ------------------------------------------------------------------------------------------------ fig05
def area_ls(lim: dict) -> pd.DataFrame:
    """Área Landsat (limiar fixo) por UF e no Sul, nas safras com tabela pronta (2017–2019)."""
    p, linhas = pam_s1(), []
    for a in (2017, 2018, 2019):
        arq = CLS / "area_municipal" / f"area_municipal_ls_{a}.csv"
        if not arq.exists():
            continue
        m = pd.read_csv(arq)[["cod_mun", f"area_p{lim['ls']}"]].rename(columns={f"area_p{lim['ls']}": "ls"})
        g = p[p["ano"] == a].merge(m, on="cod_mun", how="left").fillna(0).groupby("uf")[["area_plantada_ha", "ls"]].sum()
        g.loc["South"] = g.sum()
        linhas.append(g.assign(ano=a))
    return pd.concat(linhas).reset_index().rename(columns={"index": "uf"}) if linhas else pd.DataFrame()


def fig05_area_pam() -> None:
    lim = json.loads((CLS / "limiares.json").read_text())
    p = pam_s1()
    fig = plt.figure(figsize=(W2, W2 * 0.68))
    gs = fig.add_gridspec(2, 2, width_ratios=[1, 1.45], height_ratios=[1, 1], wspace=0.22, hspace=0.62)
    # (a) dispersão municipal 2019
    ax = fig.add_subplot(gs[0, 0])
    m = pd.read_csv(CLS / "area_municipal" / "area_municipal_s2r_2019.csv")
    d = p[p["ano"] == 2019].merge(m[["cod_mun", f"area_p{lim['s2r']}"]], on="cod_mun", how="left").fillna(0)
    d = d.rename(columns={f"area_p{lim['s2r']}": "mapa"})
    for uf in UFS:
        e = d[d["uf"] == uf]
        ax.scatter(e["area_plantada_ha"] / 1e3, e["mapa"] / 1e3, s=6, color=UF_COR[uf], lw=0, alpha=0.75,
                   label=uf)
    mx = max(d["area_plantada_ha"].max(), d["mapa"].max()) / 1e3 * 1.05
    ax.plot([0, mx], [0, mx], color=TINTA2, lw=0.8, ls="--")
    r2 = np.corrcoef(d["area_plantada_ha"], d["mapa"])[0, 1] ** 2
    ax.text(0.04, 0.96, f"2019 (calibration season)\nR² = {r2:.2f}, n = {len(d):,} municipalities",
            transform=ax.transAxes, va="top", fontsize=7)
    ax.set_xlim(0, mx)
    ax.set_ylim(0, mx)
    ax.set_aspect("equal")
    ax.set_xlabel("PAM wheat area (kha)")
    ax.set_ylabel("Mapped wheat area (kha)")
    ax.legend(loc="lower right", markerscale=1.8, handletextpad=0.2)
    letra(ax, "a")
    # (b) razão por safra, limiar fixo e anual
    ax = fig.add_subplot(gs[1, 0])
    r = pd.read_csv(VAL / "recalibracao_anual.csv")
    c = pd.read_csv(VAL / "conab_pam_mapa_uf.csv")
    c = c[c["uf"] == "Sul"].set_index("ano")["conab_sobre_pam"]
    x = np.arange(len(SAFRAS))
    ax.axvspan(4.5, 7.5, color="#f3f2ee", zorder=0)
    ax.fill_between(x, c.reindex(SAFRAS).values, 1, color="#dcdbd4", lw=0, label="Conab / PAM", zorder=1)
    ax.axhline(1, color=TINTA2, lw=0.8)
    f = r[r["regra"] == "fixo_2019"].set_index("ano")["razao_mun"].reindex(SAFRAS)
    a = r[r["regra"] == "recalibrado_sicor"].set_index("ano")["razao_mun"].reindex(SAFRAS)
    for i in x:
        ax.plot([i, i], [f.iloc[i], a.iloc[i]], color=EIXO, lw=0.8, zorder=2)
    ax.scatter(x, f, s=22, color=AZUL[5], zorder=3, label="Sentinel, fixed threshold (2019 vs. PAM)")
    ax.scatter(x, a, s=22, facecolor="white", edgecolor=AZUL[5], lw=1.1, zorder=3,
               label="Sentinel, annual threshold (SICOR, no PAM)")
    ls_ = area_ls(lim)
    if len(ls_):
        e = ls_[ls_["uf"] == "South"]
        xi = [SAFRAS.index(a) for a in e["ano"]]
        ax.scatter(np.array(xi) + 0.22, e["ls"] / e["area_plantada_ha"], s=20, marker="^", color=VERMELHO[2],
                   zorder=3, label="Landsat 30 m, fixed threshold")
    ax.text(6, 0.57, "optical only", ha="center", fontsize=6.5, color=TINTA2)
    ax.set_xticks(x, [str(s_) for s_ in SAFRAS], rotation=45)
    ax.set_ylim(0.55, 1.2)
    ax.set_ylabel("Mapped / PAM area")
    ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.3), fontsize=6.8, ncol=1, frameon=False)
    grade_y(ax)
    letra(ax, "b")
    # (c) razão municipal 2019 (viés espacial)
    ax = fig.add_subplot(gs[:, 1])
    mun = gf.municipios()
    mun = mun[mun["uf"].isin(UFS)]
    d["razao"] = np.where(d["area_plantada_ha"] >= 500, d["mapa"] / d["area_plantada_ha"].clip(lower=1), np.nan)
    mm = mun.merge(d[["cod_mun", "razao"]], on="cod_mun", how="left")
    ext = dominio_ext(mm, 0.03)
    u = gf.ufs()
    ca.fundo(ax, gf.ALBERS, ext, VIZINHOS, fs=6.5)
    u[~u["uf"].isin(UFS)].plot(ax=ax, color=ca.TERRA, edgecolor=ca.LIMITE, lw=0.4, zorder=1)
    mm[mm["razao"].isna()].plot(ax=ax, color="#ffffff", edgecolor="#e2e1db", lw=0.1, zorder=2)
    mm[mm["razao"].notna()].plot(ax=ax, column="razao", cmap=ListedColormap(DIVERG),
                                 norm=BoundaryNorm(DIVERG_LIM, len(DIVERG)), edgecolor="white", lw=0.1, zorder=2)
    u[u["uf"].isin(UFS)].boundary.plot(ax=ax, color=TINTA, lw=0.6, zorder=3)
    ca.graticulado(ax, gf.ALBERS, ext, passo=2, fs=6.5)
    ca.norte(ax, 0.93, 0.95, 0.06)
    ca.escala(ax, 200, x=0.6, y=0.04, fundo_branco=True)
    hs = [Patch(fc=c_, ec="none") for c_ in DIVERG] + [Patch(fc="#ffffff", ec="#b9b8b0", lw=0.4)]
    ax.legend(hs, DIVERG_ROT + ["PAM < 500 ha"], title="Mapped / PAM area, 2019", loc="upper center",
              bbox_to_anchor=(0.5, -0.06), fontsize=6.5, title_fontsize=7, ncol=4, frameon=False,
              edgecolor="none", columnspacing=0.8, handlelength=1.4)
    letra(ax, "c")
    salvar(fig, "fig05_area_vs_pam")


# ------------------------------------------------------------------------------------------------ fig06
def fig06_area_uf() -> None:
    lim = json.loads((CLS / "limiares.json").read_text())
    rec = pd.read_csv(VAL / "recalibracao_anual.csv")
    lr = rec[rec["regra"] == "recalibrado_sicor"].set_index("ano")["limiar"]
    p = pam_s1()
    c = pd.read_csv(VAL / "conab_pam_mapa_uf.csv")
    linhas = []
    for a, v in PRODUTO.items():
        m = pd.read_csv(CLS / "area_municipal" / f"area_municipal_{v}_{a}.csv")
        mm = pd.DataFrame({"cod_mun": m["cod_mun"], "fixo": m[f"area_p{lim[v]}"], "anual": m[f"area_p{int(lr[a])}"]})
        d = p[p["ano"] == a].merge(mm, on="cod_mun", how="left").fillna(0)
        g = d.groupby("uf")[["area_plantada_ha", "fixo", "anual"]].sum()
        g.columns = ["pam", "fixo", "anual"]
        g.loc["South"] = g.sum()
        linhas.append(g.assign(ano=a))
    t = pd.concat(linhas).reset_index().rename(columns={"index": "uf"})
    cs = c.replace({"uf": {"Sul": "South"}}).set_index(["uf", "ano"])["conab_ha"]
    ls_ = area_ls(lim)
    fig, axs = plt.subplots(1, 4, figsize=(W2, 2.4), sharex=True)
    for ax, uf in zip(axs, ["PR", "SC", "RS", "South"]):
        e = t[t["uf"] == uf].set_index("ano").reindex(SAFRAS)
        cor = UF_COR.get(uf, TINTA)
        ax.plot(SAFRAS, e["pam"] / 1e3, color=TINTA, lw=1.4, label="PAM")
        ax.plot(SAFRAS, [cs.get((uf, a), np.nan) / 1e3 for a in SAFRAS], color=TINTA2, lw=1, ls="--",
                label="Conab")
        ax.plot(SAFRAS, e["fixo"] / 1e3, color=cor, lw=0, marker="o", ms=4, label="Map, fixed threshold")
        ax.plot(SAFRAS, e["anual"] / 1e3, color=cor, lw=0, marker="o", ms=4, mfc="white",
                label="Map, annual threshold")
        if len(ls_):
            e = ls_[ls_["uf"] == uf]
            ax.plot(e["ano"], e["ls"] / 1e3, color=TINTA, lw=0, marker="^", ms=4, mfc="none", mew=0.9,
                    label="Landsat, fixed threshold")
        ax.set_title(uf, fontsize=8, color=TINTA)
        ax.set_ylim(0, None)
        ax.set_xticks([2017, 2019, 2021, 2023, 2025])
        ax.tick_params(axis="x", rotation=45)
        grade_y(ax)
    axs[0].set_ylabel("Wheat area (kha)")
    hs = [Line2D([], [], color=TINTA, lw=1.4), Line2D([], [], color=TINTA2, lw=1, ls="--"),
          Line2D([], [], color=TINTA2, marker="o", lw=0, ms=4),
          Line2D([], [], color=TINTA2, marker="o", lw=0, ms=4, mfc="white"),
          Line2D([], [], color=TINTA, marker="^", lw=0, ms=4, mfc="none", mew=0.9)]
    fig.legend(hs, ["PAM", "Conab", "Sentinel, fixed threshold", "Sentinel, annual threshold",
                    "Landsat, fixed threshold"], loc="lower center", ncol=5, bbox_to_anchor=(0.5, -0.2))
    fig.subplots_adjust(wspace=0.35)
    salvar(fig, "fig06_area_by_state")


# ------------------------------------------------------------------------------------------------ fig07
def ndvi_mediana(ano: int) -> pd.Series:
    d = INT / "series" / f"{ano}_S1"
    m = pd.read_parquet(d / "metricas_glebas_mun.parquet", columns=["gid", "classe", "coerente"])
    gids = m.loc[(m["classe"] == "trigo"), "gid"]
    s = pd.read_parquet(d / "series_regulares_s2.parquet", columns=["gid", "data", "NDVI"])
    s = s[s["gid"].isin(gids)]
    s = s.groupby("data")["NDVI"].median()
    s.index = pd.to_datetime(s.index).dayofyear
    return s


def fig07_2025() -> None:
    fig = plt.figure(figsize=(W2, 2.7))
    gs = fig.add_gridspec(1, 3, width_ratios=[1.1, 1.2, 1], wspace=0.42)
    # (a) anomalia de temperatura jun–out
    ax = fig.add_subplot(gs[0])
    c = pd.read_csv(VAL / "clima_safras_resumo.csv")
    x = np.arange(len(SAFRAS))
    for j, uf in enumerate(UFS):
        e = c[c["uf"] == uf].set_index("ano").reindex(SAFRAS)
        ax.bar(x + (j - 1) * 0.26, e["anom_t_jun_out"], width=0.24, color=UF_COR[uf], label=uf)
    ax.axhline(0, color=TINTA2, lw=0.8)
    ax.set_xticks(x, [str(s) for s in SAFRAS], rotation=90)
    ax.set_ylabel("Jun–Oct air temperature anomaly (°C)")
    ax.set_ylim(-1.75, 1.25)
    ax.legend(loc="lower left", ncol=3, fontsize=6.5)
    grade_y(ax)
    letra(ax, "a")
    # (b) NDVI mediano das glebas de trigo
    ax = fig.add_subplot(gs[1])
    for a in range(2019, 2026):
        s = ndvi_mediana(a)
        s = s[(s.index >= 140) & (s.index <= 335)]
        if a == 2025:
            ax.plot(s.index, s.values, color=AZUL[5], lw=2, zorder=3)
            ax.text(s.index[-1] + 2, s.values[-1], "2025", color=TINTA, fontsize=7, va="center")
        else:
            ax.plot(s.index, s.values, color="#b9b8b0", lw=0.9)
    ax.text(0.03, 0.04, "2019–2024 (grey)", transform=ax.transAxes, fontsize=6.5, color=TINTA2, va="bottom")
    meses = {152: "Jun", 182: "Jul", 213: "Aug", 244: "Sep", 274: "Oct", 305: "Nov"}
    ax.set_xticks(list(meses), list(meses.values()))
    ax.set_ylabel("Median NDVI, SICOR wheat fields")
    grade_y(ax)
    letra(ax, "b")
    # (c) revocação só óptica × com radar
    ax = fig.add_subplot(gs[2])
    t2 = pd.read_csv(VAL / "artigo_T2_oof_ic.csv")
    t2 = t2[(t2["classe"] == "trigo") & (t2["safra"] != "todas")]
    t2["safra"] = t2["safra"].astype(int)
    for v, rot, mfc in (("s2", "Optical only (thr. 84)", "white"), ("s2r", "Optical + radar (thr. 74)", AZUL[5])):
        e = t2[t2["versao"] == v].set_index("safra").reindex(SAFRAS)
        ax.errorbar(x, e["frac_mapeada_trigo"], yerr=[e["frac_mapeada_trigo"] - e["ic_lo"],
                                                      e["ic_hi"] - e["frac_mapeada_trigo"]],
                    fmt="o", ms=4, mfc=mfc, color=AZUL[5], capsize=1.5, lw=0.8, label=rot)
    ax.set_xticks(x, [str(s) for s in SAFRAS], rotation=90)
    ax.set_ylim(0.4, 0.95)
    ax.set_ylabel("Wheat recall (out-of-fold)")
    ax.legend(loc="upper center", fontsize=6.3, ncol=1, bbox_to_anchor=(0.5, -0.25), handletextpad=0.3)
    grade_y(ax)
    letra(ax, "c")
    salvar(fig, "fig07_2025_drivers")


# ------------------------------------------------------------------------------------------------ fig08
def fig08_cobertura() -> None:
    t4 = pd.read_csv(VAL / "artigo_T4_cobertura.csv").set_index("item")
    censo = pd.read_csv(VAL / "censo2017_cobertura.csv").set_index("item")
    fig, ax = plt.subplots(figsize=(W1, 2.0))
    ciclo = t4.loc["ciclo de inverno tipo cereal (amostra + regra)"]
    graos = [("Wheat", t4.loc["PAM trigo", "ha"], AZUL[5]), ("Oats", t4.loc["PAM aveia", "ha"], AZUL[3]),
             ("Barley + other", t4.loc["PAM cevada", "ha"] + t4.loc["PAM triticale", "ha"]
              + t4.loc["PAM centeio", "ha"], AZUL[1])]
    y0 = 2
    esq = 0
    for nome, ha, cor in graos:
        ax.barh(y0, ha / 1e6, left=esq, color=cor, height=0.55, edgecolor="white", lw=1)
        esq += ha / 1e6
    ax.text(esq + 0.1, y0, f"{esq:.2f}", va="center", fontsize=7)
    ax.barh(1, ciclo["ha"] / 1e6, color=VERMELHO[1], height=0.55)
    ax.errorbar(ciclo["ha"] / 1e6, 1, xerr=ciclo["ic95"] / 1e6, color=TINTA2, capsize=2, lw=0.9)
    ax.text(ciclo["ha"] / 1e6 + ciclo["ic95"] / 1e6 + 0.15, 1, f"{ciclo['ha'] / 1e6:.1f} ± {ciclo['ic95'] / 1e6:.1f}",
            va="center", fontsize=7)
    nt = censo.loc["Área com plantio direto na palha", "Sul"] / 1e6
    ax.barh(0, nt, color="#d4d3cc", height=0.55)
    ax.text(nt + 0.1, 0, f"{nt:.1f}", va="center", fontsize=7)
    ax.set_yticks([2, 1, 0], ["Grain winter cereals\n(PAM 2019)", "Cereal-like winter cycles\n(2019 sample)",
                              "No-till area\n(Census 2017)"])
    ax.set_xlabel("Area in PR, SC and RS (Mha)")
    ax.set_xlim(0, 14)
    ax.legend([Patch(fc=c) for _, _, c in graos], [n for n, _, _ in graos], loc="upper right", fontsize=6.3,
              ncol=1)
    ax.xaxis.grid(True, color=GRADE, lw=0.5)
    ax.set_axisbelow(True)
    salvar(fig, "fig08_winter_cover")


# ------------------------------------------------------------------------------------------------ fig09
def fig09_importancia() -> None:
    imp = pd.read_csv(CLS / "importancia_s2r.csv")
    fases = list(FASE_EN)
    v = imp[imp["fase"] != "-"].pivot_table(index="indice", columns="fase", values="ganho_rel", aggfunc="sum")
    v = v.reindex(columns=fases)
    ordem = ["NDVI", "EVI", "NDRE", "NDPI", "PSRI", "LSWI", "VV", "VH", "Rpol", "RVI"]
    v = v.reindex(ordem) * 100
    datas = imp[imp["fase"] == "-"].set_index("indice")["ganho_rel"] * 100
    nomes_d = {"delta_NDVI": "NDVI amplitude", "t_pico_doy": "Peak date", "t_maturacao_doy": "Maturity date",
               "t_emergencia_doy": "Emergence date", "dur": "Cycle length", "NDVI_max": "NDVI max"}
    datas = datas.rename(nomes_d).sort_values()
    fig = plt.figure(figsize=(W2, 2.8))
    gs = fig.add_gridspec(1, 2, width_ratios=[1.5, 1], wspace=0.75)
    ax = fig.add_subplot(gs[0])
    lims = [0, 0.5, 1, 2, 3, 5, 10]
    cm = ListedColormap(["#f4f3ef"] + AZUL[1:6])
    im = ax.imshow(v.values, cmap=cm, norm=BoundaryNorm(lims, 6), aspect="auto")
    for i in range(v.shape[0]):
        for j in range(v.shape[1]):
            val = v.values[i, j]
            ax.text(j, i, f"{val:.1f}", ha="center", va="center", fontsize=6,
                    color="white" if val >= 3 else TINTA)
    ax.set_xticks(range(len(fases)), [FASE_EN[f] for f in fases], rotation=35, ha="right")
    ax.set_yticks(range(len(ordem)), ordem)
    ax.axhline(5.5, color=TINTA, lw=0.8)
    tr = matplotlib.transforms.blended_transform_factory(ax.transAxes, ax.transData)
    ax.text(-0.2, 2.5, "Sentinel-2", rotation=90, va="center", ha="center", fontsize=7, color=TINTA2, transform=tr)
    ax.text(-0.2, 7.5, "Sentinel-1", rotation=90, va="center", ha="center", fontsize=7, color=TINTA2, transform=tr)
    for s in ax.spines.values():
        s.set_visible(False)
    cb = fig.colorbar(im, ax=ax, fraction=0.04, pad=0.02)
    cb.set_label("Gain (%)", fontsize=7)
    cb.set_ticks(lims, labels=[f"{t:g}" for t in lims])
    letra(ax, "a")
    ax = fig.add_subplot(gs[1])
    ax.barh(range(len(datas)), datas.values, color=AZUL[4], height=0.6)
    ax.set_yticks(range(len(datas)), datas.index)
    for i, val in enumerate(datas.values):
        ax.text(val + 0.4, i, f"{val:.1f}", va="center", fontsize=6.5)
    ax.set_xlabel("Gain (%), phenological metrics")
    ax.set_xlim(0, datas.max() * 1.2)
    ax.xaxis.grid(True, color=GRADE, lw=0.5)
    ax.set_axisbelow(True)
    letra(ax, "b")
    salvar(fig, "fig09_feature_importance")


# ------------------------------------------------------------------------------------------------ fig10
def fig10_mapas_safras() -> None:
    """Fração da área municipal mapeada como trigo, 2017–2025 (limiar anual), com totais e razão vs. PAM."""
    rec = pd.read_csv(VAL / "recalibracao_anual.csv")
    lr = rec[rec["regra"] == "recalibrado_sicor"].set_index("ano")["limiar"]
    rz = rec[rec["regra"] == "recalibrado_sicor"].set_index("ano")["razao_mun"]
    mun = gf.municipios()
    mun = mun[mun["uf"].isin(UFS)].copy()
    mun["area_mun_ha"] = mun.area / 1e4
    lim = [0, 0.5, 2, 5, 10, 20, 100]
    rot = ["< 0.5", "0.5–2", "2–5", "5–10", "10–20", "> 20"]
    cmap, norm = ListedColormap(TRIGO), BoundaryNorm(lim, len(TRIGO))
    u = gf.ufs()
    us = u[u["uf"].isin(UFS)]
    ext = dominio_ext(mun, 0.02)
    razao = (ext[3] - ext[1]) / (ext[2] - ext[0])
    alt = W2 * razao * 1.02 + 0.55                     # painéis justos + faixa da legenda (pol.)
    fig, axs = plt.subplots(3, 3, figsize=(W2, alt))
    fig.subplots_adjust(wspace=0.02, hspace=0.02, left=0.005, right=0.995, top=0.997, bottom=0.55 / alt)
    for k, (ax, (a, v)) in enumerate(zip(axs.flat, PRODUTO.items())):
        m = pd.read_csv(CLS / "area_municipal" / f"area_municipal_{v}_{a}.csv")
        mm = mun.merge(m[["cod_mun", f"area_p{int(lr[a])}"]], on="cod_mun", how="left").fillna(0)
        mm["pct"] = 100 * mm[f"area_p{int(lr[a])}"] / mm["area_mun_ha"]
        ax.set_facecolor(ca.OCEANO)
        ca.paises(gf.ALBERS).plot(ax=ax, color=ca.TERRA, edgecolor=ca.LIMITE, lw=0.3, zorder=0)
        u[~u["uf"].isin(UFS)].plot(ax=ax, color=ca.TERRA, edgecolor=ca.LIMITE, lw=0.3, zorder=1)
        mm.plot(ax=ax, column="pct", cmap=cmap, norm=norm, lw=0, zorder=2)
        us.boundary.plot(ax=ax, color=TINTA, lw=0.45, zorder=3)
        ax.set_xlim(ext[0], ext[2])
        ax.set_ylim(ext[1], ext[3])
        ax.set_xticks([])
        ax.set_yticks([])
        ax.set_aspect("equal")
        for s_ in ax.spines.values():
            s_.set_visible(True)
            s_.set_linewidth(0.5)
        tot = mm[f"area_p{int(lr[a])}"].sum() / 1e6
        sens = "S2 + S1" if v == "s2r" else "S2 only"
        ax.text(0.03, 0.97, str(a), transform=ax.transAxes, fontsize=9, fontweight="bold", va="top", color=TINTA)
        ax.text(0.03, 0.03, f"{tot:.2f} Mha · map/PAM {rz[a]:.2f}\n{sens}, threshold {int(lr[a])}",
                transform=ax.transAxes, fontsize=6.3, va="bottom", color=TINTA, linespacing=1.15)
        if k == 0:
            ca.norte(ax, 0.92, 0.95, 0.08, fs=6.5)
        if k == 8:
            ca.escala(ax, 200, x=0.64, y=0.07, partes=2, fs=6)
    hs = [Patch(fc=c, ec=EIXO, lw=0.3) for c in TRIGO]
    fig.legend(hs, rot, title="Municipal area mapped as wheat (%), annual threshold", loc="lower center",
               bbox_to_anchor=(0.5, 0.005), ncol=6, title_fontsize=7.5, frameon=False, columnspacing=1.2)
    salvar(fig, "fig10_wheat_share_2017_2025")



# ------------------------------------------------------------------------------------------------ figS1
def figS1_tamanho() -> None:
    t = pd.read_csv(VAL / "omissao_glebas_tamanho.csv")
    fig, ax = plt.subplots(figsize=(W1, 2.2))
    ordem = ["<10", "10–25", "25–50", "50–100", "≥100"]
    x = np.arange(len(ordem))
    for v, rot, mfc, dx in (("s2r", "Optical + radar", AZUL[5], -0.1), ("s2", "Optical only", "white", 0.1)):
        e = t[t["versao"] == v].set_index("tamanho_ha").reindex(ordem)
        ax.errorbar(x + dx, e["revocacao_fixo"], yerr=[e["revocacao_fixo"] - e["ic_lo_fixo"],
                                                       e["ic_hi_fixo"] - e["revocacao_fixo"]],
                    fmt="o", ms=4, mfc=mfc, color=AZUL[5], capsize=1.5, lw=0.8, label=rot)
    ax.set_xticks(x, [f"{o}\n(n={int(t[(t['versao'] == 's2r') & (t['tamanho_ha'] == o)]['n'].iloc[0]):,})"
                      for o in ordem])
    ax.set_xlabel("Field size (ha)")
    ax.set_ylabel("Wheat recall, fixed threshold")
    ax.set_ylim(0.55, 0.95)
    ax.legend(loc="lower right", fontsize=6.5)
    grade_y(ax)
    salvar(fig, "figS1_recall_field_size")


FIGURAS = [fig01_area_estudo, fig02_fluxo, fig04_acuracia, fig05_area_pam, fig06_area_uf, fig07_2025,
           fig08_cobertura, fig09_importancia, fig10_mapas_safras, figS1_tamanho]


def main() -> None:
    filtro = sys.argv[1:]
    for f in FIGURAS:
        if filtro and not any(f.__name__.startswith(p) for p in filtro):
            continue
        print(f.__name__)
        f()


if __name__ == "__main__":
    main()
