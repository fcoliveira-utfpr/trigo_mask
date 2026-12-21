"""Séries por ponto (NDVI do S2 e VH do S1) para calibrar e aplicar a regra de rotulagem da referência.

A regra (10_regra_referencia.py) é calibrada em pontos de cultura conhecida e aplicada aos pontos da amostra
probabilística. Para que as duas partes vejam o mesmo dado, as séries são extraídas exatamente como nos
painéis de interpretação (08_paineis_interpretacao.series: S2 SR harmonizado + Cloud Score+ cs_cdf ≥ 0,6,
média num raio de 15 m; VH do S1 IW), de mar a dez do ano-safra.

Pontos:
  gleba   um ponto interior (representative_point) de cada gleba do SICOR da safra
          (series/<ano>_S1/amostra.parquet: classe = cultura declarada no crédito)
  fundo   pontos do MapBiomas (series/<ano>_S1/fundo_pontos.parquet: pousio, pastagem, campo, floresta)
  ref     pontos da amostra de referência (validacao/ref_<versao>_<ano>_interpretacao.csv)
Saída: dados/intermediarios/validacao/regra_<ano>_pontos.parquet (id, origem, classe, lon, lat, bloco_50km)
       dados/intermediarios/validacao/regra_<ano>_series.parquet  (id, var, data, v)
Uso:   python 08_validacao/09_series_pontos_regra.py --ano 2019 [--trabalhos 30]
"""

from __future__ import annotations

import argparse
import importlib.util
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import ee
import geopandas as gpd
import pandas as pd

RAIZ = Path(__file__).resolve().parents[1]
VALID = RAIZ / "dados" / "intermediarios" / "validacao"
_s = importlib.util.spec_from_file_location("paineis", RAIZ / "08_validacao" / "08_paineis_interpretacao.py")
pn = importlib.util.module_from_spec(_s)
_s.loader.exec_module(pn)


def pontos(ano: int, versao: str) -> pd.DataFrame:
    s = RAIZ / "dados" / "intermediarios" / "series" / f"{ano}_S1"
    a = gpd.read_parquet(s / "amostra.parquet")
    pt = a.geometry.to_crs(5880).representative_point().to_crs(4326)
    g = pd.DataFrame({"id": "g_" + a["gid"].astype(str), "origem": "gleba", "classe": a["classe"],
                      "lon": pt.x, "lat": pt.y, "bloco_50km": a["bloco_50km"]})
    f = pd.read_parquet(s / "fundo_pontos.parquet")
    f = pd.DataFrame({"id": f["pid"], "origem": "fundo", "classe": f["classe"], "lon": f["lon"], "lat": f["lat"],
                      "bloco_50km": f["bloco_50km"]})
    r = pd.read_csv(VALID / f"ref_{versao}_{ano}_interpretacao.csv")
    r = pd.DataFrame({"id": r["id"], "origem": "ref", "classe": None, "lon": r["lon"], "lat": r["lat"],
                      "bloco_50km": None})
    return pd.concat([g, f, r], ignore_index=True)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--ano", type=int, default=2019)
    ap.add_argument("--versao", default="s2r")
    ap.add_argument("--trabalhos", type=int, default=30)
    args = ap.parse_args()
    ee.Initialize(project="mapbiomas-brazil")
    p = pontos(args.ano, args.versao)
    p.to_parquet(VALID / f"regra_{args.ano}_pontos.parquet")
    arq = VALID / f"regra_{args.ano}_series.parquet"
    feitas = [pd.read_parquet(arq)] if arq.exists() else []
    ja = set(feitas[0]["id"]) if feitas else set()
    falta = p[~p["id"].isin(ja)]
    print(f"{len(p)} pontos; {len(falta)} a extrair", flush=True)
    s2, s1 = pn.colecoes(args.ano)

    def um(r):
        pt = ee.Geometry.Point([r.lon, r.lat])
        for _ in range(4):
            try:
                return pn.series(pt, s2, s1).assign(id=r.id)
            except Exception as e:
                err = e
        print(f"{r.id}: falhou ({err})", flush=True)
        return None

    with ThreadPoolExecutor(args.trabalhos) as ex:
        for k, d in enumerate(ex.map(um, falta.itertuples()), 1):
            if d is not None:
                feitas.append(d)
            if k % 250 == 0:
                print(f"{k}/{len(falta)}", flush=True)
                pd.concat(feitas).to_parquet(arq)
    pd.concat(feitas).to_parquet(arq)


if __name__ == "__main__":
    main()
