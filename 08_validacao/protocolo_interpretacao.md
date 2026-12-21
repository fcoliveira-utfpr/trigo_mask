# Protocolo de interpretação da amostra de referência

Ferramenta: `10_app/interpretacao.js` no Code Editor do GEE. Planilha: `dados/intermediarios/validacao/ref_<versao>_<ano>_interpretacao.csv`, com uma linha por ponto. A planilha é cega: o intérprete não vê o estrato, a probabilidade do mapa nem a gleba do SICOR. **Não abrir o mapa de trigo durante a interpretação.**

Unidade: o pixel de 10 m no ponto. Se o ponto cai numa borda entre talhões, vale o talhão que contém o centro do pixel.

## Classes (`referencia`)

| Classe | Critério na série do ano-safra (mar–dez) |
|---|---|
| `cereal_colhido` | Ciclo de inverno com emergência entre abr e jul e pico do NDVI entre jul e set, seguido de senescência gradual (o NDVI cai ao longo de 3 a 6 semanas; o dossel amarela na cor verdadeira) e de colheita: queda abrupta do NDVI e do VH, com restolho claro na imagem seguinte. Inclui trigo, cevada, aveia de grão e triticale, que não se distinguem visualmente. |
| `cobertura` | Ciclo de inverno encerrado sem maturação: o NDVI cai de forma abrupta com o dossel ainda verde (dessecação) ou o dossel verde permanece até a semeadura do verão; não há o amarelamento da maturação. Inclui aveia preta, azevém e nabo. |
| `sem_inverno` | Área agrícola sem ciclo de inverno: pousio, palhada ou solo exposto entre mai e set (NDVI < 0,4), ou cultura de ciclo diferente (milho segunda safra colhido até jul sem novo ciclo, hortaliças, fumo). |
| `nao_agricola` | Pastagem, campo nativo, floresta, silvicultura, água ou área construída. |
| `indefinido` | Série sem observações suficientes no inverno ou padrão ambíguo depois da consulta ao segundo intérprete. |

## Campos

- `confianca`: 1 (baixa), 2 (média) ou 3 (alta).
- `interprete`: iniciais.
- `observacao`: texto livre (por exemplo, "pivô", "borda", "geada?").

## Controle de qualidade

- Dois intérpretes. Os 10% iniciais da planilha, já em ordem aleatória, são interpretados pelos dois, e a concordância é medida pelo kappa e pela concordância simples.
- Os pontos com confiança 1 são revistos pelo segundo intérprete. As divergências são resolvidas em consenso, e a decisão é registrada em `observacao`.
- O número de pontos `indefinido` por estrato é reportado no artigo.

## Registro (2019, s2r)

Intérprete 1: modelo de linguagem multimodal (IA), com os painéis de `08_paineis_interpretacao.py`. Intérprete 2 (humano): os pontos de `ref_s2r_2019_revisao.csv`, que reúne os 10% iniciais, os pontos com confiança 1 e outros pontos misturados a eles, sem o estrato.
