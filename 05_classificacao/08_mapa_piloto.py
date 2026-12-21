"""Mapa piloto por pixel (Sentinel-2 só óptico): probabilidade de trigo em blocos de 50 km de uma safra.

Modelo: XGBoost binário trigo × demais (C1c; 300 árvores, profundidade 6, taxa 0,1; pesos balanceados),
variáveis com a janela da climatologia municipal, faltantes = −999. Treino: glebas do SICOR de todas as
safras (2017–2025) + pixels de fundo do MapBiomas (07_amostras_fundo.py), EXCETO os da dobra espacial dos
blocos-piloto (mesma atribuição de dobras do C1), para que a avaliação seja fora do treino.

No GEE: variáveis por pixel (05_variaveis_pixel.py) -> árvores convertidas (06_xgb_gee.py) ->
probabilidade; máscara agrícola do MapBiomas (lavoura temporária 39/40/41/62 + mosaico 21 em t−1..t+1).

Exporta para projects/fcoliveira/assets/TRIGO/piloto/ a imagem com as bandas
  p_trigo (0–100, uint8), mascara_agricola, t_emergencia_doy, t_pico_doy, t_maturacao_doy.

Com --dominio: todos os blocos de 50 km que tocam os municípios do domínio S1 (PAM), modelo treinado com
TODAS as dobras (a avaliação é a área municipal contra a PAM, independente do treino), saída em
TRIGO/mapa_<ano>/; blocos já exportados ou em andamento são pulados.

Uso:
  python 05_classificacao/08_mapa_piloto.py --ano 2019 --blocos 98_164 101_169 [--radar]
  python 05_classificacao/08_mapa_piloto.py --ano 2019 --dominio --radar
"""

from __future__ import annotations

import argparse
import importlib.util
from pathlib import Path

import ee
import numpy as np
import pandas as pd
from sklearn.utils.class_weight import compute_sample_weight
from xgboost import XGBClassifier

RAIZ = Path(__file__).resolve().parents[1]


def _mod(nome: str, rel: str):
    s = importlib.util.spec_from_file_location(nome, RAIZ / rel)
    m = importlib.util.module_from_spec(s)
    s.loader.exec_module(m)
    return m


jf = _mod("jf", "05_classificacao/05_c1_janela_fixa.py")
xg = _mod("xg", "05_classificacao/06_xgb_gee.py")
vp = _mod("vp", "02_gee_compositos/05_variaveis_pixel.py")
c1 = jf.c1

PASTA = "projects/fcoliveira/assets/TRIGO/piloto"
CLIMA = "projects/fcoliveira/assets/TRIGO/climatologia_plantio_municipio"
COBERTURA = "projects/mapbiomas-public/assets/brazil/lulc/collection10/mapbiomas_brazil_collection10_coverage_v2"
MASCARA_CLASSES = [39, 40, 41, 62, 21]
ALBERS = "+proj=aea +lat_0=-12 +lon_0=-54 +lat_1=-2 +lat_2=-22 +x_0=5000000 +y_0=10000000 +ellps=GRS80 +units=m +no_defs"


def _cache(a: int, nome: str, gerar) -> pd.DataFrame:
    """Tabela de glebas de uma safra guardada em series/<ano>_S1/cache_<nome>.parquet: as entradas não mudam
    durante a série e montá-la de novo leva quase 1 h numa máquina pequena (VM e2-micro)."""
    arq = c1.SERIES / f"{a}_S1" / f"cache_{nome}.parquet"
    if arq.exists():
        return pd.read_parquet(arq)
    g = gerar()
    g.to_parquet(arq, index=False)
    return g


def tabela_treino_landsat(anos: list[int], sensores: set[str] | None = None) -> tuple[pd.DataFrame, list[str]]:
    """Glebas (fenologia e compósitos na série Landsat, janela municipal) + fundo_landsat.
    sensores: restringe a série das glebas (ex.: {"LC08"} para imitar as safras com uma só plataforma)."""
    cols = [f"{v}|{f}" for v in jf.c1l.VARS_LS for f in jf.c1l.FASES] + c1.FEN_OPT
    partes = []
    for a in anos:
        def gerar(a=a):
            if sensores:
                amostra = pd.read_parquet(c1.SERIES / f"{a}_S1" / "amostra.parquet")
                return jf.c1l.tabela_ano(a, set(sensores), plantio_janela=jf.plantio_municipal(a, amostra))
            return jf.tabela_landsat_mun(a)
        nome = "landsat_" + ("-".join(sorted(sensores)) if sensores else "todos")
        g = _cache(a, nome, gerar).assign(ano=a)[["classe", "bloco_50km", "ano"] + cols]
        arq = c1.SERIES / f"{a}_S1" / "fundo_landsat.parquet"
        if arq.exists():
            g = pd.concat([g, pd.read_parquet(arq).assign(ano=a)[["classe", "bloco_50km", "ano"] + cols]],
                          ignore_index=True)
        partes.append(g)
    w = pd.concat(partes, ignore_index=True)
    w["dobra"] = w["bloco_50km"].map(c1.dobra_do_bloco)
    return w, cols


def uma_plataforma(ano: int) -> bool:
    """Safras com um único Landsat em operação: só o L5 (até 1998) ou só o L7 SLC-off (2012)."""
    return ano <= 1998 or ano == 2012


def sensores_landsat(ano: int) -> list[str] | None:
    """2012: só o L7 (SLC-off); demais safras: todas as plataformas em operação (L5, L7, L8, L9)."""
    return ["LE07"] if ano == 2012 else None


def tabela_treino(anos: list[int], radar: bool = False) -> tuple[pd.DataFrame, list[str]]:
    cols = [f"{v}|{f}" for v in c1.rf_mod.OPTICO for f in c1.rf_mod.FASES] + c1.FEN_OPT
    if radar:  # só os compósitos (as datas da eq. 28 não reproduzem por pixel nem acrescentam)
        cols += [f"{v}|{f}" for v in c1.rf_mod.RADAR for f in c1.rf_mod.FASES]
    partes = []
    for a in anos:
        g = _cache(a, "s2", lambda a=a: c1.carregar(a, jf.metricas_municipais(a)))[["classe", "bloco_50km", "ano"] + cols]
        arq = c1.SERIES / f"{a}_S1" / ("fundo_s2_radar.parquet" if radar else "fundo_s2.parquet")
        if arq.exists():
            f = pd.read_parquet(arq).assign(ano=a)[["classe", "bloco_50km", "ano"] + cols]
            g = pd.concat([g, f], ignore_index=True)
        partes.append(g)
    w = pd.concat(partes, ignore_index=True)
    w["dobra"] = w["bloco_50km"].map(c1.dobra_do_bloco)
    return w, cols


def mascara_agricola(ano: int) -> ee.Image:
    cov = ee.Image(COBERTURA)
    anos = [a for a in (ano - 1, ano, ano + 1) if 1985 <= a <= 2024] or [2024]  # MapBiomas Col. 10: 1985–2024
    ims = [cov.select(f"classification_{a}").remap(MASCARA_CLASSES, [1] * len(MASCARA_CLASSES), 0) for a in anos]
    return ee.ImageCollection(ims).max().rename("mascara_agricola")


def regiao_bloco(bloco: str) -> ee.Geometry:
    bx, by = map(int, bloco.split("_"))
    import geopandas as gpd
    from shapely.geometry import box
    g = gpd.GeoSeries([box(bx * 50000, by * 50000, (bx + 1) * 50000, (by + 1) * 50000)], crs=ALBERS).to_crs(4326)
    return ee.Geometry.Polygon(list(g.iloc[0].exterior.coords))


def blocos_dominio() -> list[str]:
    import geopandas as gpd
    from shapely.geometry import box
    d = pd.read_csv(RAIZ / "dados" / "intermediarios" / "pam" / "dominio.csv")
    m = gpd.read_file(RAIZ / "dados" / "brutos" / "ibge" / "malha_municipios.geojson")
    u = m[m["codarea"].astype(int).isin(d.loc[d["estrato"].eq("S1"), "cod_mun"])].to_crs(ALBERS).union_all()
    x0, y0, x1, y1 = (int(v // 50000) for v in u.bounds)
    return [f"{i}_{j}" for i in range(x0, x1 + 1) for j in range(y0, y1 + 1)
            if box(i * 50000, j * 50000, (i + 1) * 50000, (j + 1) * 50000).intersects(u)]


def ja_feitos(pasta: str) -> set[str]:
    try:
        feitos = {a["name"].split("/")[-1] for a in ee.data.listAssets({"parent": pasta})["assets"]}
    except ee.EEException:
        ee.data.createAsset({"type": "FOLDER"}, pasta)
        feitos = set()
    ativos = {t["description"] for t in ee.data.getTaskList() if t["state"] in ("READY", "RUNNING")}
    return feitos | ativos


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--ano", type=int, default=2019)
    ap.add_argument("--blocos", nargs="+")
    ap.add_argument("--dominio", action="store_true", help="todos os blocos do domínio S1, treino com todas as dobras")
    ap.add_argument("--radar", action="store_true", help="S2 + compósitos do Sentinel-1 (safras com S1)")
    ap.add_argument("--sensor", default="s2", choices=["s2", "landsat"], help="landsat: ponte de 2017–2018 a 30 m")
    ap.add_argument("--so-plataforma", choices=["LT05", "LE07", "LC08"],
                    help="Landsat de uma só plataforma (teste de consistência entre sensores); versão ls-<plataforma>")
    ap.add_argument("--n-blocos", type=int, help="com --dominio: só uma amostra aleatória de N blocos")
    args = ap.parse_args()
    ee.Initialize(project="mapbiomas-brazil")
    pasta = f"projects/fcoliveira/assets/TRIGO/mapa_{args.ano}" if args.dominio else PASTA
    if args.dominio:
        args.blocos = blocos_dominio()
        if args.n_blocos:
            args.blocos = sorted(np.random.default_rng(42).choice(args.blocos, args.n_blocos, replace=False).tolist())
    feitos = ja_feitos(pasta)

    landsat = args.sensor == "landsat"
    if landsat:
        # densidade do treino igual à da safra-alvo (decisão da transferência entre sensores)
        um = uma_plataforma(args.ano) or args.so_plataforma is not None
        w, cols = tabela_treino_landsat(jf.ANOS_LS, {"LC08"} if um else None)
    else:
        anos = sorted(c1.ANOS_RADAR) if args.radar else jf.ANOS_S2
        w, cols = tabela_treino(anos, args.radar)
    dobras = set() if args.dominio else {c1.dobra_do_bloco(b) for b in args.blocos}
    tr = w[~w["dobra"].isin(dobras)]
    print(f"treino: {len(tr)} amostras ({(tr['classe'] == 'trigo').sum()} trigo); dobras fora: {sorted(dobras)}")
    X = tr[cols].fillna(xg.FALTANTE).astype("float32").to_numpy()
    y = tr["classe"].eq("trigo").astype(int).to_numpy()
    m = XGBClassifier(n_estimators=300, max_depth=6, learning_rate=0.1, subsample=0.8, colsample_bytree=0.6,
                      tree_method="hist", n_jobs=4, random_state=42)
    m.fit(X, y, sample_weight=compute_sample_weight("balanced", y))
    nomes = [c.replace("|", "__") for c in cols]
    arv, base = xg.arvores_gee(m, nomes), xg.base_margin(m)
    versao = ("ls" + (f"-{args.so_plataforma.lower()}" if args.so_plataforma else "")) if landsat \
        else ("s2r" if args.radar else "s2")
    rotulo = "dominio" if args.dominio else "_".join(args.blocos)
    m.save_model(c1.SAIDA / f"{'mapa' if args.dominio else 'piloto'}_{versao}_{args.ano}_{rotulo}_xgb.json")

    plantio = vp.imagem_plantio(ee.FeatureCollection(CLIMA))
    for bloco in args.blocos:
        nome = f"p_trigo_{versao}_{args.ano}_{bloco}"
        desc = f"trigo_{'mapa' if args.dominio else 'piloto'}_{versao}_{args.ano}_{bloco}"
        if nome in feitos or desc in feitos:
            continue
        reg = regiao_bloco(bloco)
        var = (vp.variaveis(args.ano, reg, "landsat", sensores_landsat=[args.so_plataforma] if args.so_plataforma else sensores_landsat(args.ano), plantio_doy=plantio)
               if landsat else vp.variaveis(args.ano, reg, "s2", plantio_doy=plantio, radar=args.radar))
        p = xg.probabilidade(var, arv, base, nomes)
        masc = mascara_agricola(args.ano)
        img = (p.multiply(100).round().toUint8().updateMask(masc)
               .addBands(masc.toUint8())
               .addBands(var.select(["t_emergencia_doy", "t_pico_doy", "t_maturacao_doy"]).toInt16())
               .set({"ano": args.ano, "bloco_50km": bloco, "modelo": "C1c binario " + ("Landsat" if landsat else "S2 + compositos S1" if args.radar else "S2 so optico") + ", janela municipal",
                     "dobras_fora_do_treino": ",".join(map(str, sorted(dobras)))}))
        asset = f"{pasta}/{nome}"
        t = ee.batch.Export.image.toAsset(image=img, description=desc,
                                          assetId=asset, region=reg, scale=30 if landsat else 10, crs="EPSG:4326",
                                          maxPixels=1e10)
        t.start()
        print(f"bloco {bloco}: tarefa {t.id} -> {asset}")


if __name__ == "__main__":
    main()
