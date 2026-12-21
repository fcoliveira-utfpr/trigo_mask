"""Acurácia e área do trigo com IC 95% a partir da amostra de referência interpretada.

Estimadores de Stehman (2014) para amostragem estratificada em que os estratos (trigo, borda, não trigo,
fora da máscara) não coincidem com as classes do mapa (trigo × não trigo): totais estratificados de
indicadores e estimador de razão para as acurácias do usuário e do produtor.

Entrada: ref_<versao>_<ano>_chave.csv (03_amostra_referencia.py) e ref_<versao>_<ano>_interpretacao.csv
preenchida (protocolo em 08_validacao/protocolo_interpretacao.md), com `referencia` =
cereal_colhido | cobertura | sem_inverno | nao_agricola | indefinido. Pontos "indefinido" são excluídos
(registrar o número no artigo).

A interpretação visual não separa trigo, cevada, aveia de grão e triticale. Dois níveis:
  --nivel cereal  (principal) referência positiva = cereal_colhido; mede a comissão sobre cobertura,
                  pousio e áreas não agrícolas e a omissão de cereais de inverno.
  --nivel trigo   (complementar) referência positiva = cereal_colhido E gleba do SICOR de trigo no ponto;
                  cereal_colhido sem gleba de cereal de inverno no ponto é excluído (subconjunto não
                  aleatório: interpretar como indicativo; a separação entre cereais vem da validação por
                  blocos com as glebas).

Saída: dados/intermediarios/validacao/ref_<versao>_<ano>_estimativas_<nivel>.csv
Uso:   python 08_validacao/04_estimativas_olofsson.py --ano 2019 --versao s2r [--nivel trigo] [--simular]
"""

from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np
import pandas as pd

RAIZ = Path(__file__).resolve().parents[1]
PASTA = RAIZ / "dados" / "intermediarios" / "validacao"
Z = 1.96


def total(d: pd.DataFrame, y: str) -> tuple[float, float]:
    """Total estratificado de y (em ha) e sua variância."""
    g = d.groupby("estrato")
    A = g["area_estrato_ha"].first()
    n = g.size()
    m = g[y].mean()
    s2 = g[y].var(ddof=1).fillna(0)
    return float((A * m).sum()), float((A ** 2 * s2 / n).sum())


def razao(d: pd.DataFrame, y: str, x: str) -> tuple[float, float]:
    """R = Y/X e sua variância (Stehman, 2014, eq. 28)."""
    Y, _ = total(d, y)
    X, _ = total(d, x)
    R = Y / X
    v = 0.0
    for _, g in d.groupby("estrato"):
        A, n = g["area_estrato_ha"].iloc[0], len(g)
        if n < 2:
            continue
        sy2, sx2 = g[y].var(ddof=1), g[x].var(ddof=1)
        sxy = np.cov(g[y], g[x], ddof=1)[0, 1]
        v += A ** 2 * (sy2 + R ** 2 * sx2 - 2 * R * sxy) / n
    return R, v / X ** 2


CEREAIS_SICOR = {"trigo", "cevada", "aveia", "triticale", "outras_inverno"}


def estimar(d: pd.DataFrame, nivel: str = "cereal") -> pd.DataFrame:
    d = d[d["referencia"].ne("indefinido")].copy()
    cereal = d["referencia"].eq("cereal_colhido")
    if nivel == "trigo":
        sicor = d.get("sicor", pd.Series("sem gleba", index=d.index)).fillna("sem gleba")
        d = d[~cereal | sicor.isin(CEREAIS_SICOR)]
        cereal, sicor = cereal[d.index], sicor[d.index]
        d["ref_t"] = (cereal & sicor.eq("trigo")).astype(float)
    else:
        d["ref_t"] = cereal.astype(float)
    d["mapa_t"] = d["estrato"].eq(1).astype(float)
    d["acerto"] = (d["mapa_t"] == d["ref_t"]).astype(float)
    d["tt"] = d["mapa_t"] * d["ref_t"]
    d["um"] = 1.0
    A_tot = d.groupby("estrato")["area_estrato_ha"].first().sum()
    linhas = []
    oa, v = razao(d, "acerto", "um")
    linhas.append(("acurácia global", oa, v))
    ua, v = razao(d, "tt", "mapa_t")
    linhas.append(("acurácia do usuário (trigo)", ua, v))
    pa, v = razao(d, "tt", "ref_t")
    linhas.append(("acurácia do produtor (trigo)", pa, v))
    f1 = 2 * ua * pa / (ua + pa)
    linhas.append(("F1 (trigo)", f1, np.nan))
    area, v = total(d, "ref_t")
    linhas.append(("área de trigo estimada (ha)", area, v))
    mapa, _ = total(d, "mapa_t")
    linhas.append(("área de trigo mapeada (ha)", mapa, 0.0))
    linhas.append(("fração de trigo no domínio", area / A_tot, v / A_tot ** 2))
    r = pd.DataFrame(linhas, columns=["medida", "estimativa", "variancia"])
    r["ic95"] = Z * np.sqrt(r["variancia"])
    r["n_pontos"] = len(d)
    return r.drop(columns="variancia")


def simular(chave: pd.DataFrame, semente: int = 1) -> pd.DataFrame:
    """Rótulos fictícios só para testar o código (não usar em resultados)."""
    rng = np.random.default_rng(semente)
    acerto = {1: 0.85, 2: 0.70, 3: 0.97, 4: 0.995}
    ref = [("cereal_colhido" if rng.random() < acerto[e] else "cobertura") if e == 1 else
           ("sem_inverno" if rng.random() < acerto[e] else "cereal_colhido") for e in chave["estrato"]]
    return chave.assign(referencia=ref)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--ano", type=int, default=2019)
    ap.add_argument("--versao", default="s2r", choices=["s2", "s2r"])
    ap.add_argument("--nivel", default="cereal", choices=["cereal", "trigo"])
    ap.add_argument("--simular", action="store_true", help="testa o código com rótulos fictícios")
    args = ap.parse_args()
    base = f"ref_{args.versao}_{args.ano}"
    chave = pd.read_csv(PASTA / f"{base}_chave.csv")
    if args.simular:
        d = simular(chave)
    else:
        rot = pd.read_csv(PASTA / f"{base}_interpretacao.csv")[["id", "referencia"]]
        d = chave.merge(rot, on="id")
        falta = d["referencia"].isna() | d["referencia"].astype(str).str.strip().eq("")
        if falta.any():
            print(f"{falta.sum()} pontos sem interpretação; estimativa só com os {(~falta).sum()} interpretados")
            d = d[~falta]
    r = estimar(d, args.nivel)
    if not args.simular:
        r.to_csv(PASTA / f"{base}_estimativas_{args.nivel}.csv", index=False)
    print(("SIMULAÇÃO (rótulos fictícios)\n" if args.simular else "") + r.round(4).to_string(index=False))


if __name__ == "__main__":
    main()
