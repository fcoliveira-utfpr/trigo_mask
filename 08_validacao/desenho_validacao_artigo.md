# Desenho da validação do artigo (domínio S1, 2017–2025)

Script único: `08_validacao/11_validacao_artigo.py`. Saídas em `dados/intermediarios/validacao/artigo_T*.csv`.

Cada pergunta de acurácia é respondida pela fonte que consegue respondê-la sem viés conhecido.

| Pergunta | Fonte | Métrica | Tabela |
|---|---|---|---|
| O pixel mapeado como trigo é cereal de inverno colhido? (comissão) | Amostra probabilística estratificada de 2019 (Olofsson et al., 2014), estrato "trigo" (150 pontos) | Acurácia do usuário com IC 95% | T1 |
| Quanto de cevada, aveia e triticale entra como trigo? | Glebas do SICOR fora da dobra espacial (5 dobras de blocos de 50 km) × área desses cereais na PAM | Fração mapeada como trigo, por classe; desconto na acurácia do usuário | T1, T2 |
| Quanto trigo o mapa deixa de fora? (omissão) | Glebas de trigo do SICOR fora da dobra espacial, por safra | Revocação = 1 − omissão | T2 |
| A área está certa? | PAM/IBGE por município, RGI e UF, com o limiar fixo calibrado em 2019 | Razão da área total, R², erro relativo mediano | T3 |

## Referência da amostra (T1)

1. **Regra fenológica explícita** (`10_regra_referencia.py`), calibrada em 4.598 pontos de cultura declarada no SICOR (trigo, aveia de grão, cevada, triticale e centeio × milho safrinha, hortaliças irrigadas e outras culturas de inverno) e em pontos estáveis do MapBiomas (pastagem, campo, floresta). Árvore de profundidade 3 sobre métricas da série do NDVI (Sentinel-2 SR, Cloud Score+). A regra rotula como cereal o ponto em que a amplitude desde a emergência passa de 0,44, o pico vem até ~9/out e a queda da colheita ocorre depois de ~27/jul. Validação em blocos de 50 km: acerto 0,87, kappa 0,74; sensibilidade 0,85 no trigo e 0,93 na cevada; especificidade 0,90 no milho safrinha e ~1,0 em vegetação natural e pastagem.
2. **Interpretação visual** dos mesmos pontos (série do NDVI e do VH, mais compósitos mensais em cor verdadeira e falsa cor), às cegas quanto ao estrato e ao mapa. Concordância com a regra: 0,90 (kappa 0,80).
3. **Adjudicação humana** dos pontos em que regra e interpretação divergem (`ref_s2r_2019_adjudicar.csv`, 15 pontos do estrato 1), feita por agrônomo, às cegas quanto ao estrato.

Declaração no artigo: a interpretação visual inicial foi feita com apoio de um modelo de IA multimodal (modelo de linguagem). A referência de registro é a regra calibrada em dados de campo declarados, com adjudicação humana dos desacordos. A concordância entre as fontes é reportada.

**Resultado final (após a adjudicação):** acurácia do usuário para cereal de inverno colhido de 0,987 (147/149; IC 95% exato 0,952–0,998; 1 ponto indefinido). Descontando os outros cereais mapeados como trigo (5,7% da área mapeada), a do trigo fica em ~0,93 (0,90–0,94). Na adjudicação, o agrônomo decidiu 12 dos 15 pontos como cereal, 2 como não cereal e 1 como indefinido.

## Por que a amostra não estima omissão nem área (T4)

Nas imagens, regra e interpretação visual não separam cereal de grão de cobertura de inverno (aveia preta, azevém). Nos estratos fora do trigo mapeado, a amostra encontra ciclos de inverno do tipo cereal em 7,8 ± 1,8 Mha, contra 2,38 Mha de cereais de grão na PAM. A diferença, ~5,4 Mha, é compatível com a cobertura de inverno do plantio direto. Usada para omissão, essa cobertura entraria como trigo omitido e levaria a acurácia do produtor a ~0,2. Por isso a omissão vem das glebas do SICOR (T2) e a área, da PAM (T3). A estimativa da cobertura é apresentada como resultado e como limitação dos mapas de cereais de inverno feitos só com imagens.

A canola é indistinguível dos cereais no NDVI, e sua área no domínio é pequena; a metodologia declara que ela foi desconsiderada.

## Resultados-chave (2026-12-20)

- **T2, fora da dobra, todas as safras (s2r, limiar 74):** revocação do trigo 0,84 (0,72 a 0,88 por safra). Mapeadas como trigo: aveia 20%, cevada 12%, triticale 26%, milho safrinha 1,6%, demais ≤ 1%. Versão só óptica (limiar 84): revocação 0,68.
- **T3:** razão área/PAM de 1,01 em 2019 (calibração), 1,11 em 2020 e 1,02 em 2021. Nas safras só ópticas, de 0,77 a 0,88; em 2025, 0,80. R² por município de 0,73 a 0,85 e por RGI de 0,85 a 0,95. 2017 e 2018 (0,72 e 0,62) ficam marcadas pela escassez do Sentinel-2 SR antes de 2019 (Landsat cobre essas safras).
- **Coerência:** com acurácia do usuário ~0,93, a razão de área esperada é 0,93/r. A razão observada em 2019 (1,005) implica revocação r ≈ 0,93, acima até do limite superior medido nas glebas coerentes (0,87; todas as declaradas: 0,75, `13_omissao_glebas.py`). Há duas explicações compatíveis, não exclusivas: (a) a validação em blocos espaciais é pessimista para o mapa final, treinado com todos os blocos; (b) a acurácia do usuário do trigo é menor que 0,93 (com 0,87, r = 0,87). Declarar no artigo.

## Análises complementares (2026-12-20)

| Análise | Script | Resultado |
|---|---|---|
| Recalibração anual do limiar pelo SICOR (sem a PAM) | `12_recalibracao_anual.py` | Desvio mediano da área em relação à PAM de 20,5% (limiar fixo) para 6,0% |
| Omissão em todas as glebas declaradas, por tamanho e por UF, com IC de Wilson | `13_omissao_glebas.py` | Revocação entre 0,75 (todas) e 0,87 (coerentes) em 2019; efeito do tamanho pequeno |
| Clima das safras (ERA5-Land) | `14_clima_safras.py` | 2025 foi o inverno mais frio da série (−1,1 a −1,2 °C) |
| PAM × Conab por UF | `15_conab.py` | Diferença de 1–3% no Sul: a referência não explica a deriva |
| Censo 2017: plantio direto | `16_censo_cobertura.py` | Cobertura (~5,4 Mha) = 45% dos 11,9 Mha em plantio direto |
| Importância das variáveis | `05_classificacao/14_importancia_variaveis.py` | `delta_NDVI` é a variável de maior ganho (mesma métrica da regra; dependência declarada) |
| Sentinel × Landsat em 2019 | pendente | Aguarda o limiar do Landsat (`pos_safra`) |
