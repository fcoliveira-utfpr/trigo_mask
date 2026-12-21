"""Importância das variáveis do classificador final (XGBoost binário trigo × demais, mesma tabela do mapa).

Importância por ganho (gain) do modelo ajustado com todas as amostras, agregada por fase, por índice e por
grupo (óptico, radar, datas fenológicas). Liga a separabilidade por fase (J-M) e a acumulação de fases ao
modelo que gera o produto.
Saída: dados/intermediarios/classificacao/importancia_<versao>.csv (variável) e importancia_grupos.csv.
Uso: python 05_classificacao/14_importancia_variaveis.py
"""

from __future__ import annotations

import importlib.util
from pathlib import Path

import pandas as pd
from sklearn.utils.class_weight import compute_sample_weight
from xgboost import XGBClassifier

RAIZ = Path(__file__).resolve().parents[1]
_s = importlib.util.spec_from_file_location("cal", RAIZ / "05_classificacao" / "11_calibracao.py")
cal = importlib.util.module_from_spec(_s)
_s.loader.exec_module(cal)
mp, c1, jf = cal.mp, cal.c1, cal.jf


def grupo(v: str) -> tuple[str, str, str]:
    if "|" not in v:
        return "datas fenológicas", v, "-"
    ind, fase = v.split("|")
    return ("radar" if ind in c1.rf_mod.RADAR else "óptico"), ind, fase


def main() -> None:
    grupos = []
    for versao, radar in (("s2r", True), ("s2", False)):
        anos = sorted(c1.ANOS_RADAR) if radar else jf.ANOS_S2
        w, cols = mp.tabela_treino(anos, radar)
        X = w[cols].fillna(cal.xg.FALTANTE).astype("float32").to_numpy()
        y = w["classe"].eq("trigo").astype(int).to_numpy()
        m = XGBClassifier(n_estimators=300, max_depth=6, learning_rate=0.1, subsample=0.8, colsample_bytree=0.6,
                          tree_method="hist", n_jobs=4, random_state=42)
        m.fit(X, y, sample_weight=compute_sample_weight("balanced", y))
        g = m.get_booster().get_score(importance_type="gain")
        imp = pd.DataFrame({"variavel": cols,
                            "ganho": [g.get(f"f{i}", 0.0) for i in range(len(cols))]})
        imp["ganho_rel"] = imp["ganho"] / imp["ganho"].sum()
        imp[["grupo", "indice", "fase"]] = imp["variavel"].apply(lambda v: pd.Series(grupo(v)))
        imp.sort_values("ganho_rel", ascending=False).to_csv(c1.SAIDA / f"importancia_{versao}.csv", index=False)
        for por in ("grupo", "indice", "fase"):
            s = imp.groupby(por)["ganho_rel"].sum().sort_values(ascending=False)
            grupos.append(s.rename("ganho_rel").reset_index().rename(columns={por: "nivel"}).assign(
                versao=versao, agregacao=por))
        print(f"\n[{versao}] top 10:")
        print(imp.sort_values("ganho_rel", ascending=False).head(10)[["variavel", "ganho_rel"]].round(3)
              .to_string(index=False))
    r = pd.concat(grupos, ignore_index=True)
    r.to_csv(c1.SAIDA / "importancia_grupos.csv", index=False)
    print(r.pivot_table(index=["agregacao", "nivel"], columns="versao", values="ganho_rel").round(3).to_string())


if __name__ == "__main__":
    main()
