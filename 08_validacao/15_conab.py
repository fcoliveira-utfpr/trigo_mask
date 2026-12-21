"""Área de trigo por UF: mapa × PAM × Conab (série histórica da Conab, área plantada em mil ha).

Mede a incerteza da referência: se PAM e Conab divergem pouco, a diferença mapa/PAM não vem da referência.
Ano-safra da Conab = ano do plantio do trigo (inverno), igual ao ano da PAM.
Entrada: dados/brutos/conab/trigoseriehist.xlsx (baixado de gov.br/conab, séries históricas, grãos, trigo).
Saída: dados/intermediarios/validacao/conab_pam_mapa_uf.csv
Uso: python 08_validacao/15_conab.py
"""

from __future__ import annotations

from pathlib import Path

import pandas as pd

RAIZ = Path(__file__).resolve().parents[1]
URL = ("https://www.gov.br/conab/pt-br/atuacao/informacoes-agropecuarias/safras/series-historicas/graos/trigo/"
       "trigoseriehist.xls/@@download/file")
ARQ = RAIZ / "dados" / "brutos" / "conab" / "trigoseriehist.xlsx"
VAL = RAIZ / "dados" / "intermediarios" / "validacao"
CLS = RAIZ / "dados" / "intermediarios" / "classificacao"


def conab() -> pd.DataFrame:
    if not ARQ.exists():
        import urllib.request
        ARQ.parent.mkdir(parents=True, exist_ok=True)
        urllib.request.urlretrieve(URL, ARQ)
    v = pd.read_excel(ARQ, sheet_name="Área", header=None)
    cab = v.iloc[5]
    anos = {j: int(c) for j, c in cab.items() if isinstance(c, float)}
    linhas = []
    for i in range(6, len(v)):
        uf = str(v.iloc[i, 0]).strip()
        if uf in ("PR", "RS", "SC"):
            linhas += [{"uf": uf, "ano": a, "conab_ha": float(v.iloc[i, j]) * 1000} for j, a in anos.items()]
    return pd.DataFrame(linhas)


def main() -> None:
    c = conab()
    u = pd.read_csv(CLS / "serie_pam_uf.csv")
    prod = {2017: "s2r", 2018: "s2r", 2019: "s2r", 2020: "s2r", 2021: "s2r",
            2022: "s2", 2023: "s2", 2024: "s2", 2025: "s2r"}
    u = u[u.apply(lambda r: prod.get(r["ano"]) == r["versao"], axis=1)]
    d = u.merge(c, on=["uf", "ano"])
    tot = d.groupby("ano")[["area_plantada_ha", "mapa_ha", "conab_ha"]].sum().assign(uf="Sul").reset_index()
    d = pd.concat([d, tot], ignore_index=True)
    d["conab_sobre_pam"] = d["conab_ha"] / d["area_plantada_ha"]
    d["mapa_sobre_pam"] = d["mapa_ha"] / d["area_plantada_ha"]
    d["mapa_sobre_conab"] = d["mapa_ha"] / d["conab_ha"]
    d = d[["ano", "uf", "area_plantada_ha", "conab_ha", "mapa_ha", "conab_sobre_pam", "mapa_sobre_pam",
           "mapa_sobre_conab"]].sort_values(["uf", "ano"])
    d.to_csv(VAL / "conab_pam_mapa_uf.csv", index=False)
    print(d.round(3).to_string(index=False))


if __name__ == "__main__":
    main()
