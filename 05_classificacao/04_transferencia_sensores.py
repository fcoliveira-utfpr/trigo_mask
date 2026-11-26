"""E1/E5 - Transferência do C1 só Landsat entre sensores (OLI × ETM+) e para uma safra anterior ao treino (2016).

A retroação (2000–2016) classifica sobretudo TM (Landsat 5) e ETM+ (Landsat 7) com um modelo treinado
em 2017–2025, onde predominam OLI (L8/L9). Aqui se mede, nas mesmas glebas, quanto se perde ao classificar
uma série de outro sensor e quanto a harmonização de Roy et al. (2016) recupera.

Tabelas (por safra, mesmas glebas; fenologia calculada na própria série de cada tabela):
  OLI     só L8/L9            ETM     só L7 (16 dias, como o OLI isolado)
  ETM_h   só L7 harmonizado   todos   L7+L8+L9      todos_h   L7 harmonizado + L8 + L9

Esquema: safra+blocos com tabelas diferentes no treino e no teste: para cada safra de teste e dobra k,
treino = tabela A nas outras safras e fora dos blocos da dobra k; teste = tabela B na safra e na dobra k.
Pool de safras com ETM+ sem deriva orbital forte: 2016–2021. 2016 tem rótulos filtrados pela coerência
da série Landsat (não há Sentinel-2).

Experimentos (XGBoost C1c):
  A  OLI -> OLI          B  ETM -> ETM          C  OLI -> ETM          D  OLI -> ETM_h
  E  todos -> ETM        F  todos_h -> ETM_h    G  todos -> todos      H  todos_h -> todos_h
  P  produção: todos_h de 2016–2025 -> todos_h (cada safra fora do treino)

Saída: dados/intermediarios/classificacao/c1_transferencia_sensores.csv

Uso:
  python 05_classificacao/04_transferencia_sensores.py
"""

from __future__ import annotations

import importlib.util
from pathlib import Path

import numpy as np
import pandas as pd
from joblib import Parallel, delayed

RAIZ = Path(__file__).resolve().parents[1]
_s = importlib.util.spec_from_file_location("c1l", RAIZ / "05_classificacao" / "03_c1_landsat.py")
c1l = importlib.util.module_from_spec(_s)
_s.loader.exec_module(c1l)
c1 = c1l.c1

POOL_ETM = list(range(2016, 2022))
ANOS_TODOS = list(range(2016, 2026))
OLI, ETM = {"LC08", "LC09"}, {"LE07"}
EXPERIMENTOS = {"A": ("OLI", "OLI"), "B": ("ETM", "ETM"), "C": ("OLI", "ETM"), "D": ("OLI", "ETM_h"),
                "E": ("todos", "ETM"), "F": ("todos_h", "ETM_h"), "G": ("todos", "todos"),
                "H": ("todos_h", "todos_h")}


def tabelas() -> dict[str, pd.DataFrame]:
    spec = {"todos": (None, False), "todos_h": (None, True), "OLI": (OLI, False), "ETM": (ETM, False),
            "ETM_h": (ETM, True)}
    t = {}
    for nome, (sens, harm) in spec.items():
        anos = ANOS_TODOS if nome.startswith("todos") else POOL_ETM
        t[nome] = pd.concat([c1l.tabela_ano(a, sens, harm) for a in anos], ignore_index=True)
        t[nome]["dobra"] = t[nome]["bloco_50km"].map(c1.dobra_do_bloco)
        print(f"tabela {nome}: {len(t[nome])} glebas", flush=True)
    return t


def cruzar(a: pd.DataFrame, b: pd.DataFrame, cols: list[str], anos_teste: list[int],
           anos_treino: list[int]) -> pd.DataFrame:
    tarefas = []
    for ano in anos_teste:
        for k in range(c1.N_DOBRAS):
            tr = a[a["ano"].isin(anos_treino) & (a["ano"] != ano) & (a["dobra"] != k)]
            te = b[(b["ano"] == ano) & (b["dobra"] == k)]
            if len(te):
                tarefas.append((tr, te))
    preds = Parallel(n_jobs=c1.PROCESSOS)(delayed(c1.prever)("XGB", c1l.CFG["XGB"], tr, te, cols)
                                          for tr, te in tarefas)
    teste = pd.concat([te for _, te in tarefas], ignore_index=True)
    return c1.metricas(teste, np.concatenate(preds))


def main() -> None:
    t = tabelas()
    cols = [f"{v}|{f}" for v in c1l.VARS_LS for f in c1l.FASES] + c1.FEN_OPT
    # mesmas glebas em todas as tabelas do pool 2016–2021
    comuns = set.intersection(*(set(x.loc[x["ano"].isin(POOL_ETM), "gid"]) for x in t.values()))
    print(f"Glebas comuns 2016–2021: {len(comuns)}")
    res = []
    for cod, (na, nb) in EXPERIMENTOS.items():
        a = t[na][t[na]["gid"].isin(comuns)]
        b = t[nb][t[nb]["gid"].isin(comuns)]
        r = cruzar(a, b, cols, POOL_ETM, POOL_ETM).assign(exp=cod, treino=na, teste=nb, pool="2016–2021")
        res.append(r)
        print(f"{cod}: {na:8s} -> {nb:8s} F1 = {r.iloc[-1]['F1']:.3f}", flush=True)
    for nome in ("todos", "todos_h"):
        r = cruzar(t[nome], t[nome], cols, ANOS_TODOS, ANOS_TODOS).assign(
            exp="P" if nome == "todos_h" else "P0", treino=nome, teste=nome, pool="2016–2025")
        res.append(r)
        print(f"produção {nome} (2016–2025): F1 = {r.iloc[-1]['F1']:.3f}", flush=True)
    r = pd.concat(res)
    r.to_csv(c1.SAIDA / "c1_transferencia_sensores.csv", index=False)
    print(r.pivot_table(index="ano", columns="exp", values="F1").round(3).to_string())
    print(r[r["ano"] == 2016][["exp", "n_trigo", "F1", "precisao", "revocacao"]].round(3).to_string(index=False))


if __name__ == "__main__":
    main()
