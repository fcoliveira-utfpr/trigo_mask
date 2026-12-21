"""Diagnóstico das safras em que a área mapeada fica abaixo da PAM (2017, 2018, 2022, 2024).

Com o limiar fixo de 2019, a razão mapa/PAM varia de 0,62 a 1,11 entre as safras. Hipóteses testadas aqui,
só com as tabelas já exportadas (sem GEE):
  H1  deriva do limiar: qual limiar igualaria a área total à da PAM em cada safra, e quanto a área muda
      entre 74 e 60 (sensibilidade);
  H2  perdas de lavoura: a PAM registra a área plantada; nas safras com frustração (geada, seca, excesso de
      chuva) o dossel fraco dá probabilidade baixa. Proxy: 1 − colhida/plantada por município e UF;
  H3  padrão espacial: razão por UF e se a omissão se concentra nos grandes produtores (municípios com
      PAM ≥ 10 mil ha) ou é difusa.
Saída: diagnostico_subestimacao.csv (safra × versão) e diagnostico_subestimacao_uf.csv.
Uso:   python 08_validacao/07_diagnostico_subestimacao.py
"""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import numpy as np
import pandas as pd

RAIZ = Path(__file__).resolve().parents[1]
_s = importlib.util.spec_from_file_location("area", RAIZ / "08_validacao" / "01_area_pam.py")
area = importlib.util.module_from_spec(_s)
_s.loader.exec_module(area)
SAIDA = area.SAIDA
CACHE = SAIDA / "area_municipal"
LIMIARES = range(40, 86)


def pam_completa() -> pd.DataFrame:
    p = pd.read_parquet(RAIZ / "dados" / "brutos" / "pam" / "pam_1612_municipios.parquet")
    p = p[p["produto"].eq("trigo") & p["variavel"].isin(["area_plantada_ha", "area_colhida_ha"])]
    p = p.pivot_table(index=["cod_mun", "ano"], columns="variavel", values="valor", observed=True).reset_index()
    p = p.fillna(0)
    uf = pd.read_parquet(RAIZ / "dados" / "brutos" / "ibge" / "municipios.parquet")[["cod_mun", "uf"]]
    p = p.merge(uf, on="cod_mun", how="left")
    return p[p["cod_mun"].isin(area.municipios_s1())]


def limiar_igualador(tot_mapa: pd.Series, alvo: float) -> float:
    """Limiar (interpolado) em que a área total mapeada iguala a PAM; nan se fora de 40–85."""
    x = np.array(LIMIARES, float)
    y = tot_mapa.to_numpy()          # decrescente com o limiar
    if not (y[-1] <= alvo <= y[0]):
        return np.nan
    return float(np.interp(alvo, y[::-1], x[::-1]))


def main() -> None:
    lim = json.loads((SAIDA / "limiares.json").read_text())
    pam = pam_completa()
    linhas, ufs = [], []
    for arq in sorted(CACHE.glob("area_municipal_*_*.csv")):
        _, _, v, ano = arq.stem.split("_")
        ano = int(ano)
        if v not in lim:
            continue
        m = pd.read_csv(arq)
        cols = [f"area_p{t}" for t in LIMIARES]
        d = pam[pam["ano"] == ano].merge(m[["cod_mun", *cols]], on="cod_mun", how="left").fillna(0)
        plant, colh = d["area_plantada_ha"].sum(), d["area_colhida_ha"].sum()
        tot = d[cols].sum()
        c = f"area_p{lim[v]}"
        grandes = d["area_plantada_ha"] >= 10_000
        linhas.append({
            "ano": ano, "versao": v, "limiar": lim[v], "pam_plantada_ha": plant, "pam_colhida_ha": colh,
            "perda_pam": 1 - colh / plant, "mapa_ha": d[c].sum(), "razao_plantada": d[c].sum() / plant,
            "razao_colhida": d[c].sum() / colh,
            "limiar_igualador": limiar_igualador(tot, plant),
            "ganho_74_para_60": tot["area_p60"] / tot[c] - 1,
            "razao_grandes": d.loc[grandes, c].sum() / d.loc[grandes, "area_plantada_ha"].sum(),
            "razao_demais": d.loc[~grandes, c].sum() / d.loc[~grandes, "area_plantada_ha"].sum(),
            "frac_pam_em_grandes": d.loc[grandes, "area_plantada_ha"].sum() / plant,
        })
        u = d.groupby("uf")[["area_plantada_ha", "area_colhida_ha", c]].sum().rename(columns={c: "mapa_ha"})
        u["razao"] = u["mapa_ha"] / u["area_plantada_ha"]
        u["perda_pam"] = 1 - u["area_colhida_ha"] / u["area_plantada_ha"]
        ufs.append(u.reset_index().assign(ano=ano, versao=v))
    r = pd.DataFrame(linhas).sort_values(["ano", "versao"])
    u = pd.concat(ufs)
    r.to_csv(SAIDA / "diagnostico_subestimacao.csv", index=False)
    u.to_csv(SAIDA / "diagnostico_subestimacao_uf.csv", index=False)
    pd.set_option("display.width", 200)
    print(r.drop(columns=["pam_colhida_ha"]).round(3).to_string(index=False))
    print("\nrazão por UF:")
    print(u.pivot_table(index=["ano", "versao"], columns="uf", values="razao").round(2).to_string())
    print("\nperda (1 − colhida/plantada) por UF:")
    print(u.pivot_table(index="ano", columns="uf", values="perda_pam").round(3).to_string())
    prod = r[~((r["ano"] == 2019) & (r["versao"] == "s2"))]
    print(f"\ncorrelação razão × perda (safras do produto): {prod['razao_plantada'].corr(prod['perda_pam']):.2f}")
    print(f"correlação razão_colhida × ano: {prod['razao_colhida'].corr(prod['ano']):.2f}")


if __name__ == "__main__":
    main()
