"""Regra fenológica explícita para rotular a amostra de referência (cereal de inverno colhido × demais).

A referência da avaliação por amostra (Olofsson et al., 2014) não vem da interpretação visual livre. Ela vem
de uma regra com poucos limiares, calibrada em pontos de cultura conhecida e aplicada a todos os pontos da
amostra. Os casos que a regra não resolve vão para o intérprete humano.

Dados: séries por ponto de 09_series_pontos_regra.py (NDVI do S2 com Cloud Score+, como nos painéis).
Métricas fenológicas da série do NDVI (sem picos espúrios, interpolada a cada 5 dias e suavizada):
  pico          NDVI máximo entre 1/jun e 31/out          data_pico   dia do ano do pico
  amp_antes     pico − mínimo nos 120 dias antes do pico   (emergência: solo ou palhada antes do ciclo)
  amp_depois    pico − mínimo do pico até 20/dez           (colheita: volta ao solo/restolho)
  ciclo         dias com NDVI acima da metade da amplitude em torno do pico
  data_queda    dia do ano em que o NDVI cai abaixo da metade da amplitude depois do pico
  n_inverno     observações válidas entre 1/jun e 31/out (qualidade)
Rótulo positivo (cereal): glebas do SICOR de trigo, aveia (grão), cevada, triticale e centeio.
Negativo: glebas de milho 2ª safra, hortaliças irrigadas e outras culturas de inverno; pontos de fundo do
MapBiomas (pastagem, campo, floresta). Fora do ajuste e avaliados à parte: canola (indistinguível dos cereais
no NDVI; área pequena) e o pousio do MapBiomas (mostra ciclo de inverno no ponto: rótulo não confiável). A aveia de cobertura não tem rótulo de campo e foi
desconsiderada (área pequena frente aos cereais de grão; ver decisoes.md).
Regra: árvore de decisão de profundidade 3, ajustada em todas as safras disponíveis e avaliada por
validação cruzada em blocos de 50 km (nenhum bloco de teste no ajuste). Pontos com n_inverno < 4 ficam
"indefinido".
Saídas: dados/intermediarios/validacao/regra_<ano>_metricas.parquet, regra_<ano>_avaliacao.csv,
        regra_<ano>.txt (a regra em texto), ref_<versao>_<ano>_regra.csv (rótulo da regra na amostra)
Uso:   python 08_validacao/10_regra_referencia.py --ano 2019
"""

from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.metrics import cohen_kappa_score, confusion_matrix, f1_score
from sklearn.model_selection import GroupKFold
from sklearn.tree import DecisionTreeClassifier, export_text

RAIZ = Path(__file__).resolve().parents[1]
VALID = RAIZ / "dados" / "intermediarios" / "validacao"
CEREAIS = {"trigo", "aveia", "cevada", "triticale", "centeio"}
NEGATIVOS = {"milho_2safra", "irrigada_inverno", "outras_inverno", "pastagem", "campo", "floresta"}
# fora do ajuste (avaliados à parte): pousio do MapBiomas tem ciclo de inverno no ponto (rótulo não confiável:
# cobertura ou cereal sem gleba); canola é indistinguível dos cereais no NDVI (área pequena, declarada)
FORA_DO_AJUSTE = {"pousio", "canola"}
METRICAS = ["pico", "data_pico", "amp_antes", "amp_depois", "ciclo", "data_queda"]
N_MIN = 4


def metricas_ponto(s: pd.DataFrame, ano: int) -> dict:
    s = s.sort_values("data").drop_duplicates("data")
    t = s["data"].to_numpy()
    v = s["v"].to_numpy(float)
    # picos espúrios (nuvem residual): ponto muito abaixo dos dois vizinhos
    if len(v) >= 3:
        viz = np.minimum(np.r_[v[1:], np.inf], np.r_[np.inf, v[:-1]])
        ok = ~(v < viz - 0.2)
        t, v = t[ok], v[ok]
    inv = (t >= np.datetime64(f"{ano}-06-01")) & (t <= np.datetime64(f"{ano}-10-31"))
    out = {"n_inverno": int(inv.sum())}
    if out["n_inverno"] < N_MIN or len(v) < 6:
        return out
    grade = pd.date_range(f"{ano}-03-01", f"{ano}-12-20", freq="5D")
    x = np.interp(grade.values.astype("int64"), t.astype("datetime64[ns]").astype("int64"), v)
    x = pd.Series(x).rolling(3, center=True, min_periods=1).median().rolling(3, center=True, min_periods=1).mean().to_numpy()
    doy = grade.dayofyear.to_numpy()
    jan = (grade >= f"{ano}-06-01") & (grade <= f"{ano}-10-31")
    i = np.flatnonzero(jan)[np.argmax(x[jan])]
    pico = x[i]
    antes = x[max(0, i - 24):i + 1]
    depois = x[i:]
    a0, a1 = pico - antes.min(), pico - depois.min()
    meio0, meio1 = pico - a0 / 2, pico - a1 / 2
    j0 = i
    while j0 > 0 and x[j0 - 1] >= meio0:
        j0 -= 1
    j1 = i
    while j1 < len(x) - 1 and x[j1 + 1] >= meio1:
        j1 += 1
    out.update(pico=pico, data_pico=doy[i], amp_antes=a0, amp_depois=a1, ciclo=5 * (j1 - j0),
               data_queda=doy[min(j1 + 1, len(x) - 1)])
    return out


def tabela(ano: int) -> pd.DataFrame:
    p = pd.read_parquet(VALID / f"regra_{ano}_pontos.parquet")
    s = pd.read_parquet(VALID / f"regra_{ano}_series.parquet")
    s = s[s["var"] == "NDVI"]
    m = pd.DataFrame([{"id": k, **metricas_ponto(g, ano)} for k, g in s.groupby("id")])
    d = p.merge(m, on="id", how="left")
    d["n_inverno"] = d["n_inverno"].fillna(0)
    d["y"] = d["classe"].isin(CEREAIS).astype(int)
    return d


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--ano", type=int, default=2019)
    ap.add_argument("--versao", default="s2r")
    args = ap.parse_args()
    d = tabela(args.ano)
    d.to_parquet(VALID / f"regra_{args.ano}_metricas.parquet")
    usa = d["origem"].ne("ref") & d["n_inverno"].ge(N_MIN) & d["pico"].notna()
    cal = d[usa & d["classe"].isin(CEREAIS | NEGATIVOS)].reset_index(drop=True)
    extra = d[usa & d["classe"].isin(FORA_DO_AJUSTE)].copy()
    print(f"calibração: {len(cal)} pontos ({cal['y'].sum()} cereal); "
          f"sem dados no inverno: {(d['origem'].ne('ref') & ~d['id'].isin(cal['id'])).sum()}")
    X, y, grupos = cal[METRICAS].to_numpy(), cal["y"].to_numpy(), cal["bloco_50km"].astype(str).to_numpy()
    arv = lambda: DecisionTreeClassifier(max_depth=3, min_samples_leaf=30, class_weight="balanced", random_state=0)

    # validação cruzada espacial
    prev = np.zeros(len(cal), int)
    for tr, te in GroupKFold(5).split(X, y, grupos):
        prev[te] = arv().fit(X[tr], y[tr]).predict(X[te])
    cal["prev"] = prev
    linhas = [{"grupo": "todos", "n": len(cal), "acerto": (prev == y).mean(), "F1_cereal": f1_score(y, prev),
               "kappa": cohen_kappa_score(y, prev)}]
    for c, g in cal.groupby("classe"):
        linhas.append({"grupo": c, "n": len(g), "acerto": (g["prev"] == g["y"]).mean()})
    av = pd.DataFrame(linhas)
    av.to_csv(VALID / f"regra_{args.ano}_avaliacao.csv", index=False)
    print("\nvalidação em blocos de 50 km (acerto por classe = sensibilidade nos cereais, especificidade nos demais):")
    print(av.round(3).to_string(index=False))
    print("matriz [real × regra]:\n", confusion_matrix(y, prev))

    # regra final: ajustada com todos os pontos de calibração
    final = arv().fit(X, y)
    extra["prev"] = final.predict(extra[METRICAS].to_numpy())
    print("\nfora do ajuste (fração rotulada como cereal pela regra):")
    print(extra.groupby("classe")["prev"].mean().round(3).to_string())
    txt = export_text(final, feature_names=METRICAS, decimals=2)
    (VALID / f"regra_{args.ano}.txt").write_text(txt)
    print("\nregra final:\n" + txt)

    ref = d[d["origem"].eq("ref")].copy()
    okr = ref["n_inverno"].ge(N_MIN) & ref["pico"].notna()
    ref["regra"] = "indefinido"
    ref.loc[okr, "regra"] = np.where(final.predict(ref.loc[okr, METRICAS].to_numpy()) == 1, "cereal", "nao_cereal")
    ref[["id", "regra", "n_inverno", *METRICAS]].to_csv(VALID / f"ref_{args.versao}_{args.ano}_regra.csv", index=False)
    print(ref["regra"].value_counts().to_string())


if __name__ == "__main__":
    main()
