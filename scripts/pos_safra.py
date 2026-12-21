"""Acompanhamento da série de mapas (roda em laço, a cada hora, até tudo terminar).

Para cada (safra, versão) com os 265 blocos prontos:
  1. exporta a área municipal (08_validacao/01_area_pam.py --exportar), se ainda não existe nem está na fila;
  2. calibração: quando existir a área de 2019 de uma versão sem limiar definido, compara com a PAM
     (01_area_pam.py) e fixa o limiar em que a área total do domínio = PAM; grava em
     dados/intermediarios/classificacao/limiares.json (lido por 10_app/01_preparar_assets.py);
  3. atualiza os assets do app (10_app/01_preparar_assets.py) quando há blocos, tabelas ou limiares novos.

Uso: python scripts/pos_safra.py [--uma-vez]
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
import time
from pathlib import Path

import ee
import pandas as pd

RAIZ = Path(__file__).resolve().parents[1]
BASE = "projects/fcoliveira/assets/TRIGO"
NBLOCOS = 265
LIMIARES = RAIZ / "dados" / "intermediarios" / "classificacao" / "limiares.json"
SERIE = ([(a, "s2r") for a in (2017, 2018, 2019, 2020, 2021, 2025)] +
         [(a, "s2") for a in (2019, 2022, 2023, 2024)] +
         [(a, "ls") for a in (2017, 2018, 2019)])  # Landsat: ponte para 2017–2018 e comparação em 2019


def log(msg: str) -> None:
    print(f"{time.strftime('%m-%d %H:%M')} {msg}", flush=True)


def nomes(pasta: str) -> set[str]:
    out, pagina = set(), None
    try:
        while True:
            r = ee.data.listAssets({"parent": pasta, **({"pageToken": pagina} if pagina else {})})
            out |= {a["name"].split("/")[-1] for a in r.get("assets", [])}
            pagina = r.get("nextPageToken")
            if not pagina:
                return out
    except ee.EEException:
        return out


def rodar(*args: str) -> str:
    r = subprocess.run([sys.executable, *args], cwd=RAIZ, capture_output=True, text=True)
    if r.returncode:
        log(f"ERRO em {' '.join(args)}: {r.stderr.strip().splitlines()[-1] if r.stderr else ''}")
    return r.stdout


def ciclo() -> bool:
    ativas = {t["description"] for t in ee.data.getTaskList() if t["state"] in ("READY", "RUNNING")}
    lim = json.loads(LIMIARES.read_text()) if LIMIARES.exists() else {"s2r": 74}
    mudou, pendente = False, False
    for ano, v in SERIE:
        n = nomes(f"{BASE}/mapa_{ano}")
        prontos = sum(x.startswith(f"p_trigo_{v}_{ano}_") for x in n)
        if prontos < NBLOCOS:
            pendente = True
            continue
        tab = f"area_municipal_{v}"
        if tab not in n:
            pendente = True
            if f"trigo_{tab}_{ano}" not in ativas:
                rodar("08_validacao/01_area_pam.py", "--ano", str(ano), "--versao", v, "--exportar")
                log(f"{ano} {v}: área municipal enviada")
            continue
        if ano == 2019 and v not in lim:
            rodar("08_validacao/01_area_pam.py", "--ano", "2019", "--versao", v)
            r = pd.read_csv(RAIZ / "dados" / "intermediarios" / "classificacao" / f"area_pam_{v}_2019_limiares.csv")
            lim[v] = int(r.loc[(r["razao_total"] - 1).abs().idxmin(), "limiar"])
            LIMIARES.write_text(json.dumps(lim, indent=1))
            log(f"limiar {v} calibrado em 2019: {lim[v]}")
            mudou = True
    # amostra de referência de 2019: sorteia uma vez, quando as tabelas exportadas existirem
    chave = RAIZ / "dados" / "intermediarios" / "validacao" / "ref_s2r_2019_chave.csv"
    if not chave.exists():
        if {"ref_areas_s2r", "ref_sobreamostra_s2r"} <= nomes(f"{BASE}/mapa_2019"):
            saida = rodar("08_validacao/03_amostra_referencia.py", "--ano", "2019", "--versao", "s2r", "--limiar", "74")
            log("amostra de referência 2019: " + saida.strip().replace("\n", " | ")[-400:])
        else:
            pendente = True
    marca = RAIZ / "dados" / "intermediarios" / "classificacao" / ".app_estado.json"
    anos = sorted({a for a, _ in SERIE})
    todos = {a: nomes(f"{BASE}/mapa_{a}") for a in anos}
    estado = {"blocos": sum(x.startswith("p_trigo_") for n in todos.values() for x in n),
              "areas": sorted(f"{a}/{x}" for a, n in todos.items() for x in n if x.startswith("area_municipal_")),
              "limiares": lim}
    antes = json.loads(marca.read_text()) if marca.exists() else {}
    if "trigo_app_municipios" in ativas:
        return pendente
    nova_tabela = mudou or antes.get("areas") != estado["areas"] or antes.get("limiares") != estado["limiares"]
    if nova_tabela:
        rodar("08_validacao/06_serie_pam.py")  # teste D: série × PAM com os limiares fixos
        log("série × PAM atualizada (serie_pam_metricas.csv)")
    if nova_tabela or antes.get("blocos") != estado["blocos"]:
        saida = rodar("10_app/01_preparar_assets.py", *([] if nova_tabela else ["--sem-tabela"]))
        log("app: " + saida.strip().replace("\n", " | ")[-300:])
        marca.write_text(json.dumps(estado))
    else:
        rodar("10_app/01_preparar_assets.py", "--sem-copia", "--sem-tabela")  # só troca a tabela nova, se houver
    return pendente


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--uma-vez", action="store_true")
    args = ap.parse_args()
    ee.Initialize(project="mapbiomas-brazil")
    while True:
        try:
            pendente = ciclo()
        except Exception as e:  # queda de rede ou erro passageiro do GEE: tenta de novo no próximo ciclo
            log(f"erro no ciclo ({type(e).__name__}: {str(e)[:200]}); nova tentativa em 1 h")
            pendente = True
        if args.uma_vez or not pendente:
            break
        time.sleep(3600)
    log("série concluída" if not pendente else "ciclo único concluído")


if __name__ == "__main__":
    main()
