"""Recalibração anual do limiar com as glebas do SICOR da própria safra, sem usar a PAM.

Com o limiar fixo de 2019, a razão mapa/PAM cai para 0,62–0,88 em várias safras (T3). Regra testada:
na safra y, escolhe-se o maior limiar t (40–85) cuja revocação do trigo fora da dobra (glebas do SICOR,
calibracao_<v>_oof.parquet) é ≥ à revocação da safra de calibração (2019) no limiar fixo. A PAM não entra
na escolha: serve só para avaliar a área resultante. Fora da dobra = 5 dobras de blocos de 50 km.

Saídas: recalibracao_anual.csv (safra × regra: limiar, revocação, fração de aveia/cevada/milho safrinha
mapeada como trigo, razão de área e R² por município e RGI) e recalibracao_anual_uf.csv.
Uso: python 08_validacao/12_recalibracao_anual.py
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
VAL = RAIZ / "dados" / "intermediarios" / "validacao"
CACHE = SAIDA / "area_municipal"
PRODUTO = {2017: "s2r", 2018: "s2r", 2019: "s2r", 2020: "s2r", 2021: "s2r",
           2022: "s2", 2023: "s2", 2024: "s2", 2025: "s2r"}
LIMIARES = range(40, 86)


def revocacao(p: np.ndarray, t: int) -> float:
    return float((p >= t).mean())


def metricas(x: np.ndarray, y: np.ndarray) -> dict:
    return {"razao": y.sum() / x.sum(), "R2": np.corrcoef(x, y)[0, 1] ** 2}


def main() -> None:
    lim = json.loads((SAIDA / "limiares.json").read_text())
    pam = area.pam_trigo()
    pam = pam[pam["cod_mun"].isin(area.municipios_s1())]
    oof = {v: pd.read_parquet(SAIDA / f"calibracao_{v}_oof.parquet") for v in ("s2r", "s2")}
    alvo = {v: revocacao(oof[v].query("classe == 'trigo' and ano == 2019")["p_oof"].to_numpy(), lim[v])
            for v in oof}
    print("revocação-alvo (2019, limiar fixo):", {k: round(a, 3) for k, a in alvo.items()})
    linhas, ufs = [], []
    for ano, v in PRODUTO.items():
        o = oof[v][oof[v]["ano"] == ano]
        p_tr = o.loc[o["classe"] == "trigo", "p_oof"].to_numpy()
        ok = [t for t in LIMIARES if revocacao(p_tr, t) >= alvo[v]]
        t_rec = max(ok) if ok else min(LIMIARES)
        m = pd.read_csv(CACHE / f"area_municipal_{v}_{ano}.csv")
        d0 = pam[pam["ano"] == ano]
        for regra, t in (("fixo_2019", lim[v]), ("recalibrado_sicor", t_rec)):
            col = f"area_p{t}"
            d = d0.merge(m[["cod_mun", col]], on="cod_mun", how="left").fillna({col: 0})
            lin = {"ano": ano, "versao": v, "regra": regra, "limiar": t,
                   "revocacao_trigo": revocacao(p_tr, t), "n_trigo": len(p_tr)}
            for c in ("aveia", "cevada", "triticale", "milho_2safra"):
                pc = o.loc[o["classe"] == c, "p_oof"].to_numpy()
                lin[f"frac_{c}"] = revocacao(pc, t) if len(pc) else np.nan
            for nivel, chave in (("mun", "cod_mun"), ("rgi", "cod_rgi")):
                g = d.groupby(chave)[["area_plantada_ha", col]].sum()
                for k, val in metricas(g["area_plantada_ha"].to_numpy(), g[col].to_numpy()).items():
                    lin[f"{k}_{nivel}"] = val
            linhas.append(lin)
            u = d.groupby("uf")[["area_plantada_ha", col]].sum()
            ufs.append(pd.DataFrame({"ano": ano, "regra": regra, "uf": u.index,
                                     "razao": (u[col] / u["area_plantada_ha"]).to_numpy()}))
    r = pd.DataFrame(linhas)
    r.to_csv(VAL / "recalibracao_anual.csv", index=False)
    pd.concat(ufs).pivot_table(index=["ano", "uf"], columns="regra", values="razao").to_csv(
        VAL / "recalibracao_anual_uf.csv")
    print(r[["ano", "versao", "regra", "limiar", "revocacao_trigo", "frac_aveia", "frac_cevada",
             "razao_mun", "R2_mun", "R2_rgi"]].round(3).to_string(index=False))
    val = r[r["ano"] != 2019]
    print("\nsafras de validação (sem 2019): |1 − razão| mediano")
    print(val.assign(desvio=(val["razao_mun"] - 1).abs()).groupby("regra")[["desvio", "R2_mun"]]
          .median().round(3).to_string())


if __name__ == "__main__":
    main()
