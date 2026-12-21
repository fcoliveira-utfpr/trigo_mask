"""Área mapeada × PAM em todas as safras prontas, com o limiar fixo de 2019.

Os limiares vêm de dados/intermediarios/classificacao/limiares.json (calibrados só em 2019; as demais
safras são validação independente). Para cada (safra, versão) com TRIGO/mapa_<ano>/area_municipal_<v>,
compara com a PAM (área plantada; colhida em 1985–87) no domínio S1, em três níveis:
  município  (sujeito a desmembramentos: municípios criados depois da safra aparecem com PAM 0)
  RGI        Região Geográfica Imediata do IBGE (absorve os desmembramentos e o erro de localização)
  UF         PR, RS, SC
Métricas: razão da área total, R², inclinação pela origem, erro relativo mediano (unidades com ≥ 500 ha).
As tabelas do GEE ficam em cache em dados/intermediarios/classificacao/area_municipal/.
Saída: serie_pam_metricas.csv (safra × versão × nível) e serie_pam_uf.csv (área por UF e safra).
Uso:   python 08_validacao/06_serie_pam.py [--refazer-cache]
"""

from __future__ import annotations

import argparse
import importlib.util
import json
from pathlib import Path

import ee
import numpy as np
import pandas as pd

RAIZ = Path(__file__).resolve().parents[1]
_s = importlib.util.spec_from_file_location("area", RAIZ / "08_validacao" / "01_area_pam.py")
area = importlib.util.module_from_spec(_s)
_s.loader.exec_module(area)
BASE = "projects/fcoliveira/assets/TRIGO"
SAIDA = area.SAIDA
CACHE = SAIDA / "area_municipal"
VERSOES = ("s2r", "s2", "ls")


def tabela(ano: int, v: str, refazer: bool) -> pd.DataFrame | None:
    arq = CACHE / f"area_municipal_{v}_{ano}.csv"
    if arq.exists() and not refazer:
        return pd.read_csv(arq)
    try:
        fc = ee.FeatureCollection(f"{BASE}/mapa_{ano}/area_municipal_{v}").getInfo()
    except ee.EEException:
        return None
    d = pd.DataFrame([f["properties"] for f in fc["features"]])
    CACHE.mkdir(parents=True, exist_ok=True)
    d.to_csv(arq, index=False)
    return d


def metricas(x: np.ndarray, y: np.ndarray) -> dict:
    sel = x >= 500
    return {"n": len(x), "pam_ha": x.sum(), "mapa_ha": y.sum(), "razao_total": y.sum() / x.sum(),
            "R2": np.corrcoef(x, y)[0, 1] ** 2, "inclinacao": (x @ y) / (x @ x),
            "erro_rel_mediano_500ha": float(np.median(np.abs(y[sel] - x[sel]) / x[sel])) if sel.any() else np.nan}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--refazer-cache", action="store_true")
    args = ap.parse_args()
    ee.Initialize(project="mapbiomas-brazil")
    arq_lim = SAIDA / "limiares.json"
    lim = json.loads(arq_lim.read_text()) if arq_lim.exists() else {"s2r": 74}
    pam = area.pam_trigo()
    s1 = area.municipios_s1()
    pam = pam[pam["cod_mun"].isin(s1)]
    linhas, ufs = [], []
    for ano in range(1985, 2026):
        for v in VERSOES:
            if v not in lim:
                continue
            m = tabela(ano, v, args.refazer_cache)
            if m is None:
                continue
            col = f"area_p{lim[v]}"
            d = pam[pam["ano"] == ano].merge(m[["cod_mun", col]], on="cod_mun", how="left").fillna({col: 0})
            for nivel, chave in (("municipio", "cod_mun"), ("RGI", "cod_rgi"), ("UF", "uf")):
                g = d.groupby(chave)[["area_plantada_ha", col]].sum()
                linhas.append({"ano": ano, "versao": v, "limiar": lim[v], "nivel": nivel,
                               **metricas(g["area_plantada_ha"].to_numpy(), g[col].to_numpy())})
            u = d.groupby("uf")[["area_plantada_ha", col]].sum().rename(columns={col: "mapa_ha"}).reset_index()
            ufs.append(u.assign(ano=ano, versao=v))
    if not linhas:
        print("nenhuma safra com área municipal pronta")
        return
    r = pd.DataFrame(linhas)
    r.to_csv(SAIDA / "serie_pam_metricas.csv", index=False)
    pd.concat(ufs).to_csv(SAIDA / "serie_pam_uf.csv", index=False)
    cols = ["ano", "versao", "pam_ha", "mapa_ha", "razao_total", "R2", "inclinacao", "erro_rel_mediano_500ha"]
    for nivel in ("municipio", "RGI"):
        print(f"\n— {nivel} —")
        print(r.loc[r["nivel"] == nivel, cols].round(3).to_string(index=False))
    # resumo das safras de validação (todas menos 2019, usada para calibrar)
    val = r[(r["ano"] != 2019) & (r["nivel"] == "RGI")]
    print("\nRGI, safras de validação:")
    print(val.groupby("versao")[["R2", "razao_total", "erro_rel_mediano_500ha"]].median().round(3).to_string())


if __name__ == "__main__":
    main()
