"""XGBoost multiclasse (referência, agregado em trigo / não trigo) × binário trigo × demais com faltantes
= −999 (a configuração que vai para o GEE, 06_xgb_gee.py). Variáveis com a janela da climatologia
municipal (05_c1_janela_fixa.py). Esquemas "blocos" e "safra+blocos".

Saída: dados/intermediarios/classificacao/c1_binario_multiclasse.csv
Uso:   python 05_classificacao/07_binario_multiclasse.py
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
FALTANTE = -999.0


def main() -> None:
    opt = [f"{v}|{f}" for v in c1.rf_mod.OPTICO for f in c1.rf_mod.FASES] + c1.FEN_OPT
    rad = opt + [f"{v}|{f}" for v in c1.rf_mod.RADAR for f in c1.rf_mod.FASES] + c1.FEN_RAD
    cols_ls = [f"{v}|{f}" for v in c1l.VARS_LS for f in c1l.FASES] + c1.FEN_OPT
    s2 = pd.concat([c1.carregar(a, jf.metricas_municipais(a)) for a in jf.ANOS_S2], ignore_index=True)
    ls = pd.concat([jf.tabela_landsat_mun(a) for a in jf.ANOS_LS], ignore_index=True)
    versoes = {"S2 só óptico": (s2, opt), "S2 + radar": (s2[s2["ano"].isin(c1.ANOS_RADAR)], rad),
               "Landsat": (ls, cols_ls)}
    res = []
    for nome, (w, cols) in versoes.items():
        w = w.reset_index(drop=True)
        w["dobra"] = w["bloco_50km"].map(c1.dobra_do_bloco)
        wb = w.assign(classe=np.where(w["classe"].eq("trigo"), "trigo", "outro"))
        wb[cols] = wb[cols].fillna(FALTANTE)
        for modo, ww in (("multiclasse", w), ("binario_-999", wb)):
            for esquema in ("blocos", "safra+blocos"):
                r = c1.metricas(ww, c1.validar(ww, cols, "XGB", c1l.CFG["XGB"], esquema)).assign(
                    versao=nome, modo=modo, esquema=esquema)
                res.append(r)
                print(f"{nome:13s} {modo:13s} {esquema:13s} F1 = {r.iloc[-1]['F1']:.3f}", flush=True)
    r = pd.concat(res)
    r.to_csv(c1.SAIDA / "c1_binario_multiclasse.csv", index=False)
    print(r[r["ano"] == "todas"].pivot_table(index=["versao", "modo"], columns="esquema",
                                             values=["F1", "precisao", "revocacao"]).round(3).to_string())


if __name__ == "__main__":
    main()
