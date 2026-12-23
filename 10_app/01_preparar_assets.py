"""Assets do app de trigo no GEE (10_app/app_trigo.js).

1. Mapas: o app lê os blocos direto das pastas TRIGO/mapa_<ano> (sem cópia, para não dobrar o espaço de
   assets; a cota de 250 GiB estourou em 2026-12-19 com a antiga coleção TRIGO/app/mapas_trigo). Este script
   só grava no app_trigo.js o produto (versão) e o limiar de cada safra.
2. Tabela TRIGO/app/municipios: polígonos dos municípios do domínio S1 com nome, UF e, por safra, a área
   mapeada (p ≥ limiar da safra; tabelas area_municipal_<versao>) e a área plantada da PAM (mapa_<ano>, pam_<ano>).

Uso: python 10_app/01_preparar_assets.py [--sem-copia] [--sem-tabela]
"""

from __future__ import annotations

import argparse
import re
from pathlib import Path

import ee
import pandas as pd

RAIZ = Path(__file__).resolve().parents[1]
BASE = "projects/fcoliveira/assets/TRIGO"
CLIMA = f"{BASE}/climatologia_plantio_municipio"
JS = RAIZ / "10_app" / "app_trigo.js"
TAB = f"{BASE}/app/municipios"
# produto do app por safra (o do artigo): Sentinel-2 a 10 m, com Sentinel-1 onde há radar
PRODUTO = {2017: "s2r", 2018: "s2r", 2019: "s2r", 2020: "s2r", 2021: "s2r",
           2022: "s2", 2023: "s2", 2024: "s2", 2025: "s2r"}
# limiar por safra: o anual do artigo (Eq. 4), definido pelas glebas do SICOR da própria safra
# (08_validacao/12_recalibracao_anual.py); sem ele, o limiar fixo calibrado em 2019 (limiares.json)
LIMIAR = {"s2r": 74, "s2": 84}
_CAL = RAIZ / "dados" / "intermediarios" / "classificacao" / "limiares.json"
if _CAL.exists():
    import json
    LIMIAR.update(json.loads(_CAL.read_text()))
LIMIAR_ANO = {a: LIMIAR[v] for a, v in PRODUTO.items()}
_REC = RAIZ / "dados" / "intermediarios" / "validacao" / "recalibracao_anual.csv"
if _REC.exists():
    _r = pd.read_csv(_REC)
    LIMIAR_ANO.update(_r[_r["regra"] == "recalibrado_sicor"].set_index("ano")["limiar"].astype(int).to_dict())


def existe(a: str) -> bool:
    try:
        ee.data.getAsset(a)
        return True
    except ee.EEException:
        return False


def listar(pasta: str) -> list[dict]:
    out, pagina = [], None
    try:
        while True:
            r = ee.data.listAssets({"parent": pasta, **({"pageToken": pagina} if pagina else {})})
            out += r.get("assets", [])
            pagina = r.get("nextPageToken")
            if not pagina:
                return out
    except ee.EEException:
        return out


def copiar() -> None:
    """Grava PRODUTO e LIMIAR (por safra) no app_trigo.js (o app monta a coleção a partir das pastas mapa_<ano>)."""
    txt = JS.read_text()
    prod = "{" + ", ".join(f"{a}: '{v}'" for a, v in PRODUTO.items()) + "}"
    lim = "{" + ", ".join(f"{a}: {LIMIAR_ANO[a]}" for a in PRODUTO) + "}"
    novo = re.sub(r"var PRODUTO = \{.*?\};", f"var PRODUTO = {prod};", txt)
    novo = re.sub(r"var LIMIAR = \{.*?\};", f"var LIMIAR = {lim};", novo)
    if novo != txt:
        JS.write_text(novo)
        print(f"app_trigo.js: produto e limiares atualizados {lim}")


def tabela() -> None:
    d = pd.read_csv(RAIZ / "dados" / "intermediarios" / "pam" / "dominio.csv")
    s1 = d.loc[d["estrato"].eq("S1"), "cod_mun"].astype(int)
    mun = pd.read_parquet(RAIZ / "dados" / "brutos" / "ibge" / "municipios.parquet")
    t = mun[mun["cod_mun"].isin(s1)][["cod_mun", "nome_mun", "uf"]].set_index("cod_mun")
    # PAM bruta 1985–2025: área plantada; em 1985–1987 só existe a área colhida
    bruta = pd.read_parquet(RAIZ / "dados" / "brutos" / "pam" / "pam_1612_municipios.parquet")
    bruta = bruta[bruta["produto"].astype(str).eq("trigo")]
    w = bruta.pivot_table(index=["cod_mun", "ano"], columns="variavel", values="valor", aggfunc="sum",
                          observed=True).reset_index()
    w["area_plantada_ha"] = w["area_plantada_ha"].where(w["area_plantada_ha"] > 0, w["area_colhida_ha"])
    pam = w[["cod_mun", "ano", "area_plantada_ha"]].astype({"cod_mun": int})
    anos = []
    for ano, v in PRODUTO.items():
        a = f"{BASE}/mapa_{ano}/area_municipal_{v}"
        if not existe(a):
            continue
        m = pd.DataFrame([f["properties"] for f in ee.FeatureCollection(a).getInfo()["features"]])
        t[f"mapa_{ano}"] = m.set_index("cod_mun")[f"area_p{LIMIAR_ANO[ano]}"].reindex(t.index).fillna(0).round(1)
        p = pam[pam["ano"] == ano].set_index("cod_mun")["area_plantada_ha"]
        t[f"pam_{ano}"] = p.reindex(t.index).fillna(0)
        anos.append(ano)
    print(f"safras com área municipal: {anos}")
    props = ee.FeatureCollection([ee.Feature(None, {"cod_mun": int(k), **{c: (v if isinstance(v, str) else float(v))
                                                                          for c, v in r.items()}})
                                  for k, r in t.iterrows()])
    pol = ee.FeatureCollection(CLIMA).filter(ee.Filter.inList("cod_mun", t.index.astype(int).tolist()))
    j = ee.Join.inner().apply(pol, props, ee.Filter.equals(leftField="cod_mun", rightField="cod_mun"))
    fc = j.map(lambda f: ee.Feature(ee.Feature(f.get("primary")).geometry().simplify(200),
                                    ee.Feature(f.get("secondary")).toDictionary()))
    fc = fc.set("anos", anos)
    if existe(TAB + "_novo"):
        ee.data.deleteAsset(TAB + "_novo")
    # exporta com outro nome; trocar() substitui a tabela do app só quando a nova estiver pronta
    task = ee.batch.Export.table.toAsset(collection=fc, description="trigo_app_municipios", assetId=TAB + "_novo")
    task.start()
    print(f"tabela -> {TAB} (tarefa {task.id})")


def trocar() -> None:
    """Põe no lugar a tabela exportada por tabela() (o asset só existe depois que a tarefa termina)."""
    if existe(TAB + "_novo"):
        acl = ee.data.getAssetAcl(TAB) if existe(TAB) else None
        if existe(TAB):
            ee.data.deleteAsset(TAB)
        ee.data.renameAsset(TAB + "_novo", TAB)
        if acl and acl.get("all_users_can_read"):
            ee.data.setAssetAcl(TAB, {"all_users_can_read": True})  # mantém pública como a anterior
        print("tabela do app substituída pela versão nova")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--sem-copia", action="store_true")
    ap.add_argument("--sem-tabela", action="store_true")
    args = ap.parse_args()
    ee.Initialize(project="mapbiomas-brazil")
    trocar()
    if not args.sem_copia:
        copiar()
    if not args.sem_tabela:
        tabela()


if __name__ == "__main__":
    main()
