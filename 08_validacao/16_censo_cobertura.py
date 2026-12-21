"""Âncora externa da cobertura de inverno (T4): Censo Agropecuário 2017 (IBGE/SIDRA) para PR, SC e RS.

A amostra de 2019 acha ciclos de inverno do tipo cereal em 7,8 ± 1,8 Mha, contra 2,38 Mha de cereais de grão
na PAM; a diferença (~5,4 Mha) seria cobertura e pastejo de inverno (aveia-preta, azevém) no plantio direto.
O Censo não registra a cobertura não colhida, mas dá: área com plantio direto na palha (tabela 6855) e área
colhida de trigo, aveia branca, cevada e forrageiras para corte (tabela 6959).
Saída: dados/intermediarios/validacao/censo2017_cobertura.csv
Uso: python 08_validacao/16_censo_cobertura.py
"""

from __future__ import annotations

import json
import urllib.request
from pathlib import Path

import pandas as pd

RAIZ = Path(__file__).resolve().parents[1]
VAL = RAIZ / "dados" / "intermediarios" / "validacao"
API = "https://servicodados.ibge.gov.br/api/v3/agregados"
CONSULTAS = {
    "6959": "/6959/periodos/2017/variaveis/10089?localidades=N3[41,42,43]"
            "&classificacao=829[46302]|226[111673,4862,4901,111683]|220[110085]",
    "6855": "/6855/periodos/2017/variaveis/2018?localidades=N3[41,42,43]"
            "&classificacao=829[46302]|12564[41145]|12771[45951]|218[46502]",
}


def main() -> None:
    linhas = []
    for tab, q in CONSULTAS.items():
        url = API + q.replace("[", "%5B").replace("]", "%5D").replace("|", "%7C")
        for v in json.load(urllib.request.urlopen(url, timeout=120)):
            for r in v["resultados"]:
                cl = {c["id"]: next(iter(c["categoria"].values())) for c in r["classificacoes"]}
                item = cl.get("226", v["variavel"])
                for s in r["series"]:
                    linhas.append({"tabela": tab, "item": item, "uf": s["localidade"]["nome"],
                                   "ha": float(s["serie"]["2017"])})
    d = pd.DataFrame(linhas)
    t = d.pivot_table(index="item", columns="uf", values="ha", aggfunc="sum")
    t["Sul"] = t.sum(axis=1)
    t.to_csv(VAL / "censo2017_cobertura.csv")
    print((t / 1e6).round(3).to_string())
    pd_ = t.loc["Área com plantio direto na palha", "Sul"]
    print(f"\ncobertura estimada (T4, 2019) ≈ 5,4 Mha = {5.4e6 / pd_:.0%} da área com plantio direto (Censo 2017)")


if __name__ == "__main__":
    main()
