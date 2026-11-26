"""Quanto valem as datas do radar (eq. 28: colheita e máximo de R_pol) no C1 com radar?

Por pixel, os compósitos do radar reproduzem os da gleba (r ~0,98), mas as datas não (speckle: o máximo de
R_pol sai ~13–25 dias depois e a colheita é detectada em poucos pixels). Compara o XGBoost binário
(faltantes = −999) S2 + radar com e sem FEN_RAD, janela municipal, safras com Sentinel-1.

Saída: dados/intermediarios/classificacao/c1_radar_sem_datas.csv
Uso:   python 05_classificacao/10_radar_sem_datas.py
"""

from __future__ import annotations

import importlib.util
from pathlib import Path

import numpy as np
import pandas as pd

RAIZ = Path(__file__).resolve().parents[1]
_s = importlib.util.spec_from_file_location("jf", RAIZ / "05_classificacao" / "05_c1_janela_fixa.py")
jf = importlib.util.module_from_spec(_s)
_s.loader.exec_module(jf)
c1, c1l = jf.c1, jf.c1l


def main() -> None:
    opt = [f"{v}|{f}" for v in c1.rf_mod.OPTICO for f in c1.rf_mod.FASES] + c1.FEN_OPT
    comp_rad = [f"{v}|{f}" for v in c1.rf_mod.RADAR for f in c1.rf_mod.FASES]
    w = pd.concat([c1.carregar(a, jf.metricas_municipais(a)) for a in sorted(c1.ANOS_RADAR)], ignore_index=True)
    w["dobra"] = w["bloco_50km"].map(c1.dobra_do_bloco)
    w["classe"] = np.where(w["classe"].eq("trigo"), "trigo", "outro")
    res = []
    for nome, cols in (("S2", opt), ("S2 + radar (compósitos)", opt + comp_rad),
                       ("S2 + radar (compósitos + datas)", opt + comp_rad + c1.FEN_RAD)):
        ww = w.copy()
        ww[cols] = ww[cols].fillna(-999.0)
        for esquema in ("blocos", "safra+blocos"):
            r = c1.metricas(ww, c1.validar(ww, cols, "XGB", c1l.CFG["XGB"], esquema)).assign(versao=nome, esquema=esquema)
            res.append(r)
            print(f"{nome:34s} {esquema:13s} F1 = {r.iloc[-1]['F1']:.3f}", flush=True)
    pd.concat(res).to_csv(c1.SAIDA / "c1_radar_sem_datas.csv", index=False)


if __name__ == "__main__":
    main()
