"""Omissão do trigo nas glebas do SICOR: todas as glebas declaradas, por tamanho do talhão e por UF.

A revocação da T2 usa só as glebas de trigo "coerentes" (eq. 8: ciclo de inverno visível na série), as
mesmas do treino. Aqui ela é estendida:
  - glebas não coerentes: o modelo de cada dobra (treinado nas outras 4, como no OOF) prevê as glebas de
    trigo não coerentes da dobra. Parte delas não foi semeada com trigo (rótulo errado), então a revocação
    nelas é um limite inferior;
  - glebas sem emergência detectada (sem ciclo na série): contadas à parte, sem probabilidade;
  - por classe de tamanho (área da gleba com o buffer interno) e por UF, com IC 95% de Wilson;
  - revocação ponderada pela área de trigo da PAM em cada UF (o SICOR sobrerrepresenta o RS);
  - IC de Wilson para as frações da T2 (artigo_T2_oof.csv -> artigo_T2_oof_ic.csv).
Limiar: o fixo de 2019 (limiares.json) e o recalibrado com o SICOR (recalibracao_anual.csv).

Saídas (dados/intermediarios/validacao/): omissao_glebas_ano.csv, omissao_glebas_tamanho.csv,
omissao_glebas_uf.csv, artigo_T2_oof_ic.csv.
Uso: python 08_validacao/13_omissao_glebas.py
"""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import numpy as np
import pandas as pd
from joblib import Parallel, delayed
from statsmodels.stats.proportion import proportion_confint

RAIZ = Path(__file__).resolve().parents[1]


def _mod(nome: str, arq: str):
    s = importlib.util.spec_from_file_location(nome, RAIZ / arq)
    m = importlib.util.module_from_spec(s)
    s.loader.exec_module(m)
    return m


cal = _mod("cal", "05_classificacao/11_calibracao.py")
mp, c1, jf = cal.mp, cal.c1, cal.jf
area = _mod("area", "08_validacao/01_area_pam.py")
VAL = RAIZ / "dados" / "intermediarios" / "validacao"
CLS = c1.SAIDA
ANOS = {"s2r": sorted(c1.ANOS_RADAR), "s2": jf.ANOS_S2}
PRODUTO = {2017: "s2r", 2018: "s2r", 2019: "s2r", 2020: "s2r", 2021: "s2r",
           2022: "s2", 2023: "s2", 2024: "s2", 2025: "s2r"}
TAMANHO = [0, 10, 25, 50, 100, np.inf]


def wilson(k: int, n: int) -> tuple[float, float]:
    if n == 0:
        return np.nan, np.nan
    return proportion_confint(k, n, method="wilson")


def gids_treino(anos: list[int], radar: bool) -> pd.DataFrame:
    """gid, classe e ano na mesma ordem de mp.tabela_treino (glebas do cache e depois o fundo)."""
    partes = []
    for a in anos:
        g = pd.read_parquet(c1.SERIES / f"{a}_S1" / "cache_s2.parquet", columns=["gid", "classe", "bloco_50km"])
        f = pd.read_parquet(c1.SERIES / f"{a}_S1" / ("fundo_s2_radar.parquet" if radar else "fundo_s2.parquet"),
                            columns=["classe", "bloco_50km"])
        partes.append(pd.concat([g, f.assign(gid=np.nan)], ignore_index=True).assign(ano=a))
    return pd.concat(partes, ignore_index=True)


def nao_coerentes(a: int, cols: list[str]) -> tuple[pd.DataFrame, int, int]:
    """Glebas de trigo não coerentes com emergência detectada (variáveis como no treino), o nº das que não
    têm emergência e o total de glebas de trigo declaradas na safra."""
    m = jf.metricas_municipais(a)
    tr = m[m["classe"] == "trigo"]
    sem_emerg = int(tr["t_emergencia"].isna().sum())
    inc = tr[tr["t_emergencia"].notna() & ~tr["coerente"].astype(bool)].copy()
    inc["coerente"] = True                     # só para passar no filtro de c1.carregar
    w = c1.carregar(a, inc)
    for c in cols:
        if c not in w:
            w[c] = np.nan
    return w, sem_emerg, len(tr)


def main() -> None:
    lim = json.loads((CLS / "limiares.json").read_text())
    rec = pd.read_csv(VAL / "recalibracao_anual.csv")
    lim_rec = rec[rec["regra"] == "recalibrado_sicor"].set_index("ano")["limiar"].to_dict()
    pam = area.pam_trigo()
    pam = pam[pam["cod_mun"].isin(area.municipios_s1())]
    pam_uf = pam.groupby(["ano", "uf"])["area_plantada_ha"].sum()

    glebas = []
    for v, anos in ANOS.items():
        radar = v == "s2r"
        w, cols = mp.tabela_treino(anos, radar)
        w = w.reset_index(drop=True)
        ids = gids_treino(anos, radar)
        oof = pd.read_parquet(CLS / f"calibracao_{v}_oof.parquet")
        assert len(ids) == len(oof) and (ids["classe"].values == oof["classe"].values).all() \
            and (ids["ano"].values == oof["ano"].values).all(), "ordem do OOF não confere"
        coer = oof.assign(gid=ids["gid"].values).query("classe == 'trigo'")[["gid", "ano", "dobra", "p_oof"]]
        coer["grupo"] = "coerente"
        # glebas não coerentes: previstas pelo modelo da dobra a que pertencem
        incs, extra = [], []
        for a in anos:
            if PRODUTO[a] != v:
                continue
            wi, sem, tot = nao_coerentes(a, cols)
            wi["dobra"] = wi["bloco_50km"].map(c1.dobra_do_bloco)
            incs.append(wi)
            extra.append({"ano": a, "versao": v, "sem_emergencia": sem, "declaradas": tot})
        wi = pd.concat(incs, ignore_index=True)
        ks = sorted(wi["dobra"].unique())
        saidas = Parallel(n_jobs=c1.PROCESSOS)(
            delayed(cal.ajustar_prever)(w[w["dobra"] != k], wi[wi["dobra"] == k], cols) for k in ks)
        p = np.empty(len(wi))
        for k, s in zip(ks, saidas):
            p[(wi["dobra"] == k).values] = s
        inc = wi[["gid", "ano", "dobra"]].assign(p_oof=np.round(p * 100), grupo="nao_coerente")
        g = pd.concat([coer[coer["ano"].map(PRODUTO) == v], inc], ignore_index=True).assign(versao=v)
        glebas.append((g, pd.DataFrame(extra)))

    g = pd.concat([x[0] for x in glebas], ignore_index=True)
    extra = pd.concat([x[1] for x in glebas], ignore_index=True)
    amostra = pd.concat([pd.read_parquet(c1.SERIES / f"{a}_S1" / "amostra.parquet",
                                         columns=["gid", "uf_gleba", "area_buffer_ha"]).assign(ano=a)
                         for a in PRODUTO])
    g = g.merge(amostra, on=["gid", "ano"], how="left")
    g["lim_fixo"] = g["versao"].map(lim)
    g["lim_rec"] = g["ano"].map(lim_rec)
    g["acerto_fixo"] = g["p_oof"] >= g["lim_fixo"]
    g["acerto_rec"] = g["p_oof"] >= g["lim_rec"]
    g.to_parquet(VAL / "omissao_glebas.parquet")

    def resumo(d: pd.DataFrame) -> pd.Series:
        out = {"n": len(d)}
        for r in ("fixo", "rec"):
            k = int(d[f"acerto_{r}"].sum())
            lo, hi = wilson(k, len(d))
            out |= {f"revocacao_{r}": k / len(d) if len(d) else np.nan, f"ic_lo_{r}": lo, f"ic_hi_{r}": hi}
        return pd.Series(out)

    # por safra: coerentes, não coerentes, todas com emergência; e o limite inferior com as sem emergência
    por_ano = []
    for (a, v), d in g.groupby(["ano", "versao"]):
        e = extra.set_index("ano").loc[a]
        lin = {"ano": a, "versao": v, "declaradas": e["declaradas"], "sem_emergencia": e["sem_emergencia"]}
        for grupo, dd in (("coerente", d[d["grupo"] == "coerente"]), ("nao_coerente", d[d["grupo"] == "nao_coerente"]),
                          ("todas_com_emergencia", d)):
            s = resumo(dd)
            lin |= {f"{grupo}_n": s["n"], f"{grupo}_rev_fixo": s["revocacao_fixo"],
                    f"{grupo}_rev_rec": s["revocacao_rec"]}
        # sem emergência = omitidas (limite inferior da revocação sobre todas as declaradas)
        for r in ("fixo", "rec"):
            lin[f"todas_declaradas_rev_{r}"] = d[f"acerto_{r}"].sum() / (len(d) + e["sem_emergencia"])
        # ponderada pela PAM por UF (glebas coerentes, limiar fixo e recalibrado)
        c = d[d["grupo"] == "coerente"]
        ru = c.groupby("uf_gleba")[["acerto_fixo", "acerto_rec"]].mean()
        wts = pam_uf.loc[a].reindex(ru.index)
        for r in ("fixo", "rec"):
            lin[f"coerente_rev_{r}_pond_pam"] = float((ru[f"acerto_{r}"] * wts).sum() / wts.sum())
        por_ano.append(lin)
    por_ano = pd.DataFrame(por_ano)
    por_ano.to_csv(VAL / "omissao_glebas_ano.csv", index=False)

    c = g[g["grupo"] == "coerente"].copy()
    c["tamanho_ha"] = pd.cut(c["area_buffer_ha"], TAMANHO, right=False,
                             labels=["<10", "10–25", "25–50", "50–100", "≥100"])
    tam = c.groupby(["versao", "tamanho_ha"], observed=True).apply(resumo).reset_index()
    tam.to_csv(VAL / "omissao_glebas_tamanho.csv", index=False)
    uf = c.groupby(["ano", "versao", "uf_gleba"]).apply(resumo).reset_index()
    uf.to_csv(VAL / "omissao_glebas_uf.csv", index=False)

    t2 = pd.read_csv(VAL / "artigo_T2_oof.csv")
    k = np.round(t2["frac_mapeada_trigo"] * t2["n"]).astype(int)
    ic = [wilson(int(a), int(b)) for a, b in zip(k, t2["n"])]
    t2.assign(ic_lo=[x[0] for x in ic], ic_hi=[x[1] for x in ic]).to_csv(VAL / "artigo_T2_oof_ic.csv", index=False)

    pd.set_option("display.width", 200)
    print(por_ano.round(3).to_string(index=False))
    print("\npor tamanho (coerentes):")
    print(tam.round(3).to_string(index=False))


if __name__ == "__main__":
    main()
