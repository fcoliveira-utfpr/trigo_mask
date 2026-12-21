"""Validação do artigo (caminho A): cada pergunta respondida pela fonte que consegue respondê-la.

  T1 Comissão (acurácia do usuário do trigo mapeado), na amostra probabilística de 2019 (estrato 1 = pixels
     mapeados como trigo; amostra aleatória simples dentro dele, logo a proporção é o estimador de Stehman).
     Referência = regra fenológica calibrada no SICOR (10_regra_referencia.py); a interpretação visual é a
     segunda opinião e as divergências vão para o intérprete humano (ref_<v>_<ano>_adjudicar.csv).
     Mede "o pixel mapeado tem ciclo de cereal de inverno colhido". A troca entre cereais (cevada ou aveia
     mapeadas como trigo) vem da T2.
  T2 Omissão e confusão entre culturas, por gleba, fora da dobra espacial (5 dobras de blocos de 50 km;
     calibracao_<v>_oof.parquet): fração de cada classe do SICOR e do fundo mapeada como trigo no limiar
     do produto, por safra e no conjunto. Revocação do trigo = 1 − omissão.
  T3 Área: mapa × PAM por município, RGI e UF em todas as safras (serie_pam_metricas.csv, limiar fixo de 2019).
  T4 Achado: área com ciclo de inverno do tipo cereal estimada pela amostra (regra), comparada com os
     cereais de grão da PAM; a diferença estima a cobertura de inverno (aveia preta, azevém), que as
     imagens não separam de cereal de grão. Por isso a amostra não é usada para omissão nem área.
Saídas: dados/intermediarios/validacao/artigo_T1_comissao.csv, artigo_T2_oof.csv, artigo_T3_pam.csv,
        artigo_T4_cobertura.csv
Uso:   python 08_validacao/11_validacao_artigo.py [--ano 2019] [--versao s2r]
"""

from __future__ import annotations

import argparse
import importlib.util
import json
from pathlib import Path

import numpy as np
import pandas as pd

RAIZ = Path(__file__).resolve().parents[1]
VALID = RAIZ / "dados" / "intermediarios" / "validacao"
CLASS = RAIZ / "dados" / "intermediarios" / "classificacao"
Z = 1.96
PRODUTO = {2017: "s2r", 2018: "s2r", 2019: "s2r", 2020: "s2r", 2021: "s2r", 2022: "s2", 2023: "s2", 2024: "s2",
           2025: "s2r"}
CEREAIS_GRAO_PAM = ["trigo", "aveia", "cevada", "triticale", "centeio"]
_s = importlib.util.spec_from_file_location("olof", RAIZ / "08_validacao" / "04_estimativas_olofsson.py")
olof = importlib.util.module_from_spec(_s)
_s.loader.exec_module(olof)


def proporcao(k: int, n: int) -> tuple[float, float]:
    """Proporção e meia-largura do IC 95%: normal; Clopper-Pearson (exato) quando k está perto de 0 ou n."""
    from scipy.stats import beta
    p = k / n
    if min(k, n - k) >= 10:
        return p, Z * np.sqrt(p * (1 - p) / (n - 1))
    lo = beta.ppf(0.025, k, n - k + 1) if k > 0 else 0.0
    hi = beta.ppf(0.975, k + 1, n - k) if k < n else 1.0
    return p, max(p - lo, hi - p)


def amostra(ano: int, v: str) -> pd.DataFrame:
    k = pd.read_csv(VALID / f"ref_{v}_{ano}_chave.csv")
    ia = pd.read_csv(VALID / f"ref_{v}_{ano}_interpretacao.csv")[["id", "referencia", "confianca"]]
    rg = pd.read_csv(VALID / f"ref_{v}_{ano}_regra.csv")[["id", "regra"]]
    d = k.merge(ia, on="id").merge(rg, on="id")
    d["visual"] = np.select([d["referencia"].eq("indefinido"), d["referencia"].eq("cereal_colhido")],
                            ["indefinido", "cereal"], "nao_cereal")
    adj = VALID / f"ref_{v}_{ano}_adjudicacao.csv"   # decisões do intérprete humano, quando existirem
    d["final"] = np.where(d["visual"].eq(d["regra"]), d["regra"], "divergente")
    if adj.exists():
        a = pd.read_csv(adj).dropna(subset=["decisao"]).set_index("id")["decisao"]
        d.loc[d["id"].isin(a.index), "final"] = d["id"].map(a)
    return d


def t1(d: pd.DataFrame) -> pd.DataFrame:
    e1 = d[d["estrato"].eq(1)]
    linhas = []
    for nome, col in (("regra", "regra"), ("visual", "visual"), ("final (consenso + adjudicação)", "final")):
        ok = e1[~e1[col].isin(["indefinido", "divergente"])]
        p, ic = proporcao(int(ok[col].eq("cereal").sum()), len(ok))
        linhas.append({"referencia": nome, "n": len(ok), "excluidos": len(e1) - len(ok),
                       "acuracia_usuario": p, "ic95": ic})
    return pd.DataFrame(linhas)


def t2() -> pd.DataFrame:
    lim = json.loads((CLASS / "limiares.json").read_text())
    linhas = []
    for v in ("s2r", "s2"):
        o = pd.read_parquet(CLASS / f"calibracao_{v}_oof.parquet")
        o["mapeado"] = o["p_oof"].ge(lim[v])
        for ano, g in [("todas", o), *o.groupby("ano")]:
            for c, h in g.groupby("classe"):
                linhas.append({"versao": v, "limiar": lim[v], "safra": ano, "classe": c, "n": len(h),
                               "frac_mapeada_trigo": h["mapeado"].mean()})
    r = pd.DataFrame(linhas)
    return r


def t3() -> pd.DataFrame:
    m = pd.read_csv(CLASS / "serie_pam_metricas.csv")
    m = m[[PRODUTO.get(a) == v for a, v in zip(m["ano"], m["versao"])]]
    m["nota"] = np.where(m["ano"].isin([2017, 2018]), "S2 SR escasso (<20 cenas mai–nov)",
                         np.where(m["ano"].eq(2019), "safra de calibração do limiar", ""))
    return m


def t4(d: pd.DataFrame, ano: int) -> pd.DataFrame:
    x = d[~d["regra"].eq("indefinido")].copy()
    x["referencia"] = np.where(x["regra"].eq("cereal"), "cereal_colhido", "sem_inverno")
    r = olof.estimar(x).set_index("medida")
    area, ic = r.loc["área de trigo estimada (ha)", ["estimativa", "ic95"]]
    p = pd.read_parquet(RAIZ / "dados" / "brutos" / "pam" / "pam_1612_municipios.parquet")
    dom = pd.read_csv(RAIZ / "dados" / "intermediarios" / "pam" / "dominio.csv")
    dom = dom.loc[dom["estrato"].eq("S1"), "cod_mun"]
    p = p[p["ano"].eq(ano) & p["variavel"].eq("area_plantada_ha") & p["cod_mun"].isin(dom)]
    grao = p[p["produto"].isin(CEREAIS_GRAO_PAM)].groupby("produto", observed=True)["valor"].sum()
    linhas = [{"item": "ciclo de inverno tipo cereal (amostra + regra)", "ha": area, "ic95": ic}]
    linhas += [{"item": f"PAM {c}", "ha": a, "ic95": np.nan} for c, a in grao.items()]
    linhas.append({"item": "cereais de grão (PAM)", "ha": grao.sum(), "ic95": np.nan})
    linhas.append({"item": "diferença ≈ cobertura de inverno", "ha": area - grao.sum(), "ic95": ic})
    return pd.DataFrame(linhas)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--ano", type=int, default=2019)
    ap.add_argument("--versao", default="s2r")
    args = ap.parse_args()
    pd.set_option("display.width", 200)
    d = amostra(args.ano, args.versao)

    a = t1(d)
    a.to_csv(VALID / "artigo_T1_comissao.csv", index=False)
    print("T1 — acurácia do usuário (cereal de inverno colhido) no estrato mapeado como trigo:")
    print(a.round(3).to_string(index=False))
    # comissão por outros cereais (não separáveis na imagem): taxa fora da dobra × área do cereal na PAM
    b0 = t2()
    fp = b0[b0["safra"].eq("todas") & b0["versao"].eq(args.versao)].set_index("classe")["frac_mapeada_trigo"]
    pam = pd.read_parquet(RAIZ / "dados" / "brutos" / "pam" / "pam_1612_municipios.parquet")
    dom = pd.read_csv(RAIZ / "dados" / "intermediarios" / "pam" / "dominio.csv")
    pam = pam[pam["ano"].eq(args.ano) & pam["variavel"].eq("area_plantada_ha")
              & pam["cod_mun"].isin(dom.loc[dom["estrato"].eq("S1"), "cod_mun"])]
    pam = pam.groupby("produto", observed=True)["valor"].sum()
    outros = sum(fp.get(c, 0) * pam.get(c, 0) for c in ("aveia", "cevada", "triticale"))
    mapa = d.groupby("estrato")["area_estrato_ha"].first()[1]
    frac = outros / mapa
    linhas = []
    for _, r in a.iterrows():
        linhas.append({**r, "referencia": r["referencia"] + " → trigo", "acuracia_usuario": r["acuracia_usuario"] * (1 - frac)})
    a = pd.concat([a, pd.DataFrame(linhas)], ignore_index=True)
    a.to_csv(VALID / "artigo_T1_comissao.csv", index=False)
    print(f"  outros cereais mapeados como trigo: {outros/1e3:.0f} mil ha = {frac:.1%} da área mapeada "
          f"(aveia, cevada, triticale; taxa fora da dobra × PAM); linhas '→ trigo' descontam essa fração")
    div = d[d["estrato"].eq(1) & d["final"].eq("divergente")][["id", "lon", "lat"]].assign(
        decisao="", painel=lambda x: "paineis_" + args.versao + "_" + str(args.ano) + "/" + x["id"] + ".png")
    arq_div = VALID / f"ref_{args.versao}_{args.ano}_adjudicar.csv"
    if not (VALID / f"ref_{args.versao}_{args.ano}_adjudicacao.csv").exists():  # não apaga decisões já feitas
        div.to_csv(arq_div, index=False)
    print(f"  {len(div)} pontos do estrato 1 ainda sem adjudicação")

    b = t2()
    b.to_csv(VALID / "artigo_T2_oof.csv", index=False)
    print("\nT2 — fração mapeada como trigo, fora da dobra (todas as safras):")
    print(b[b["safra"].eq("todas")].pivot(index="classe", columns="versao", values="frac_mapeada_trigo")
          .round(3).to_string())
    rec = b[b["classe"].eq("trigo") & b["safra"].ne("todas")].pivot(index="safra", columns="versao",
                                                                       values="frac_mapeada_trigo")
    print("revocação do trigo por safra:\n" + rec.round(3).to_string())

    c = t3()
    c.to_csv(VALID / "artigo_T3_pam.csv", index=False)
    print("\nT3 — área × PAM (produto de cada safra):")
    print(c[c["nivel"].ne("UF")][["ano", "versao", "nivel", "razao_total", "R2", "erro_rel_mediano_500ha", "nota"]]
          .round(3).to_string(index=False))

    e = t4(d, args.ano)
    e.to_csv(VALID / "artigo_T4_cobertura.csv", index=False)
    print("\nT4 — ciclo de inverno × cereais de grão:")
    print(e.assign(Mha=e["ha"] / 1e6, ic95_Mha=e["ic95"] / 1e6)[["item", "Mha", "ic95_Mha"]].round(2)
          .to_string(index=False))


if __name__ == "__main__":
    main()
