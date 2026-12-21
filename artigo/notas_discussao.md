# Notas para a Discussão

Rascunho dos argumentos, com as evidências do repositório (2026-12-20). Os scripts estão em `08_validacao/` e as tabelas em `dados/intermediarios/validacao/`.

## 1. Deriva entre safras e recalibração anual pelo SICOR

Com o limiar fixo calibrado em 2019, a razão mapa/PAM fica entre 0,62 e 0,88 em seis das oito outras safras (T3). A referência não explica a diferença: PAM e Conab diferem de 1% a 3% no total do Sul, em todas as safras (`15_conab.py`). A deriva está no mapa.

O remédio testado está em `12_recalibracao_anual.py`. Em cada safra, escolhe-se o maior limiar com o qual a revocação do trigo, medida fora da dobra espacial nas glebas do SICOR da própria safra, iguala a de 2019 (0,87 com radar; 0,765 só óptico). A PAM não entra na escolha.

| | Limiar fixo (2019) | Recalibrado pelo SICOR |
|---|---|---|
| Desvio mediano da área em relação à PAM (8 safras de validação) | 20,5% | 6,0% |
| R² municipal mediano | 0,79 | 0,80 |
| Faixa da razão mapa/PAM | 0,62–1,11 | 0,92–1,07 |

- O custo é mais confusão com outros cereais. A fração de aveia mapeada como trigo sobe de 0,12–0,24 para 0,18–0,34, e a de cevada, de 0,02–0,18 para 0,07–0,25.
- O viés entre UFs continua: SC sai superestimada (1,0 a 1,5) e o PR subestimado em 2017.
- Em 2018, o limiar chega ao piso testado (40) sem atingir a revocação-alvo (0,855).

Implicação: o SICOR publica glebas todo ano, então o limiar pode ser recalibrado na própria safra, sem esperar a PAM, que sai cerca de um ano depois. Essa é a forma operacional do método.

## 2. Causas da deriva, por safra

| Safras | Causa | Evidência |
|---|---|---|
| 2017–2018 | Falta de dados: S2 SR com 5–20 cenas (mai–nov), contra ~85 da L1C | `07_diagnostico_subestimacao.py`; 59–63% das glebas de trigo sem ciclo "coerente", contra 18–28% nas demais safras |
| 2022–2024 | Sem radar: modelo só óptico, com a área muito sensível ao limiar | Baixar o limiar de 84 para 60 aumenta a área em 50–67% (só óptico), contra ~20% com radar |
| 2025 | Inverno frio e chuvoso: ciclo mais lento que a janela climatológica | Ver abaixo |

### 2025 (razão 0,80; limiar que igualaria a área à PAM: 58)

| Indicador | 2019–2021 | 2025 |
|---|---|---|
| Temperatura média jun–out nas lavouras (anomalia em relação a 2017–2025, ERA5-Land) | −0,7 a +0,9 °C | **−1,1 a −1,2 °C** (a mais fria da série nas três UFs) |
| Graus-dia jun–out, base 0 °C (anomalia) | −107 a +135 | **−169 a −185** |
| Precipitação jun–out (anomalia, RS / SC) | −179 a +5 mm | **+222 / +181 mm** |
| NDVI mediano das glebas de trigo em jul / out | 0,59–0,77 / 0,23–0,46 | 0,52 / 0,50 |
| Plantio e colheita declarados no SICOR (mediana, dia do ano) | 145–153 / 303–304 | 152 / 305 |
| Revocação fora da dobra, com radar / só óptico (limiar fixo) | 0,86–0,88 / 0,77–0,79 | 0,815 / 0,47 |
| Razão mapa/PAM (PR / RS / SC) | 0,91–1,03 / 1,04–1,18 / 1,15–1,56 | 0,73 / 0,85 / 0,83 |

Causas, da mais à menos sustentada:

1. **Inverno frio, chuvoso no RS e em SC, e ciclo lento** (`14_clima_safras.py`).
   - Mecanismo: o dossel ficou atrasado em julho e ainda verde em outubro, embora as datas declaradas de plantio e colheita sejam normais. As variáveis são agregadas por fase numa janela fixada pela climatologia municipal do plantio. Um ciclo alongado põe dossel verde onde o modelo espera maturação.
   - A queda aparece nas três UFs, assim como o frio.
   - 2022, o outro inverno frio da série (−1,0 °C), também ficou abaixo da PAM (0,77). Mas 2024, quente, ficou em 0,79: nas safras só ópticas, o clima não explica tudo.
   - A emergência detectada em 2025 (mediana de 19 dias após o plantio) é igual à de 2017, 2021 e 2022 (18 dias). O atraso está no desenvolvimento, não na emergência.
2. **A perda está no óptico, não no radar.**
   - Com radar, a revocação de 2025 cai pouco (0,815); só com o óptico, cai para 0,47. O radar segurou o mapa, mesmo com o S1C no lugar do S1B e com passagens ascendentes.
   - A entrada do S2C não deve pesar, dada a harmonização entre os sensores.
3. **Limiar fixo diante de uma probabilidade deslocada.** O 1º quartil da probabilidade nas glebas de trigo cai de 87–90 para 82. Com a recalibração pelo SICOR (limiar 55), a razão vai a 1,04.
4. **A referência não explica.** PAM e Conab concordam em 2025 (Conab/PAM = 0,98 no Sul).

Implicação para o método: além da recalibração anual do limiar, uma janela de fases ajustada ao desenvolvimento detectado na safra (por exemplo, por graus-dia desde a emergência), em vez da climatologia, deve reduzir a sensibilidade a invernos atípicos. Fica como trabalho futuro.

## 3. Omissão: quanto trigo declarado o mapa deixa de fora

Análise em `13_omissao_glebas.py`, com 1.500 glebas de trigo declaradas por safra.
- **Glebas coerentes** (ciclo visível; as mesmas da T2): revocação de 0,81 a 0,88 nas safras com radar (0,72 em 2018).
- **Glebas não coerentes** (18–28% das declaradas; 59–63% em 2017–2018): revocação de 0,26 a 0,59. Parte delas não foi semeada com trigo, ou foi semeada em outro talhão (ruído do rótulo administrativo). A revocação nelas é, portanto, um limite inferior.
- **Todas as declaradas:** 0,75 em 2019 e 0,71–0,81 nas safras com radar de 2019 em diante. É o limite inferior da revocação; a das glebas coerentes é o superior.
- **Tamanho do talhão:** efeito pequeno. Com radar, 0,82 abaixo de 10 ha, contra 0,84–0,85 nas demais classes.
- **Ponderação pela área da PAM por UF:** muda a revocação em menos de 0,01.

Coerência com a área: com acurácia do usuário de ~0,93 (T1) e revocação r, a razão esperada mapa/PAM é 0,93/r. A razão observada em 2019 (1,005) implica r ≈ 0,93, acima até do limite superior (0,87, glebas coerentes). Há duas explicações compatíveis e não exclusivas: (a) a validação em blocos espaciais de 50 km é pessimista para o mapa final, cujo modelo foi treinado com todos os blocos, de modo que a revocação real no mapa é maior que a fora da dobra; (b) a acurácia do usuário do trigo é menor que 0,93 (com 0,87, a conta fecha com r = 0,87). As duas devem ser declaradas; nenhuma das fontes sozinha fecha o balanço.

## 4. Cobertura de inverno (T4)

A amostra acha ciclos de inverno do tipo cereal em 7,8 ± 1,8 Mha (2019), contra 2,38 Mha de cereais de grão na PAM. A diferença, ~5,4 Mha, equivale a 45% dos 11,9 Mha com plantio direto na palha no PR, RS e SC (Censo Agropecuário 2017, tabela 6855; `16_censo_cobertura.py`).

O Censo não registra a cobertura nem o pastejo de inverno não colhidos (aveia-preta, azevém); as forrageiras de corte somam só 0,06 Mha. A estimativa da amostra é, portanto, a única medida dessa área. A ordem de grandeza é plausível para o plantio direto do Sul, mas o IC é largo (~22 pontos no estrato 3), e o número exato não deve ir ao resumo.

## 5. Dependência entre o mapa e a referência

A regra de referência da T1 usa a amplitude do NDVI desde a emergência (limiar 0,44). A mesma métrica (`delta_NDVI`) é a variável de maior ganho no classificador: 23% com radar e 27% só óptico (`14_importancia_variaveis.py`). Mapa e regra compartilham o critério principal e a fonte dos rótulos (o SICOR).

Por isso, a T1 é reportada com as três referências: regra 0,93, interpretação visual 0,98 e final adjudicado 0,99. A conclusão (acurácia do usuário ≥ 0,93) não depende da escolha. O radar pesa 33% no modelo com radar, sobretudo o VV no espigamento e no enchimento, e a regra não o usa.

## 6. Limites a declarar

- Rótulos só de lavouras com crédito rural.
- Canola desconsiderada: indistinguível no NDVI e com área pequena.
- Confusão residual com aveia, cevada e triticale (5,7% da área mapeada).
- Interpretação visual inicial com apoio de IA (declarada) e adjudicação por um único agrônomo.
- Amostra probabilística só em 2019.
