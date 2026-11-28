# Registro de decisões

Valores adotados para os campos [INSERIR] do `planejamento.md` e outras escolhas de execução.
Cada decisão pode ser revista; a análise de sensibilidade indicada deve acompanhar a escolha.

| Data | Etapa | Parâmetro | Valor adotado | Justificativa / sensibilidade |
|---|---|---|---|---|
| 2026-11-23 | Infra | Repositório | `trigo_mask` com a estrutura do §12.1 | Evita renomear o repositório existente |
| 2026-11-23 | Infra | Projeto GEE | `mapbiomas-brazil` | Indicado pelo responsável |
| 2026-11-23 | Infra | Armazenamento de dados | GitHub Releases do repositório (tag por etapa) | `dados/` fora do git; repo público, sem dados de beneficiários |
| 2026-11-23 | (i) | $A_{min}$ (eq. 1) | 50 ha | Sensibilidade: 10, 50, 100, 200 ha |
| 2026-11-23 | (i) | Safras mínimas com presença | 2 | Sensibilidade: 1, 2, 3, 5 |
| 2026-11-23 | (i) | Retenção mínima de área do domínio | 99% da área nacional de trigo | Critério do §12.2, passo 1 |
| 2026-11-23 | (i) | Presença recente | safras a partir de 2016 | Captura expansão no Cerrado |
| 2026-11-23 | (i) | Mínimo de safras para tendência (eq. 5) | 8 | — |
| 2026-11-23 | (i) | Limiar de perda de área $L$ (eq. 6) | 0,10 | — |
| 2026-11-23 | (iii) | Safra-piloto (Etapa 3) | 2019 (S1A + S1B, revisita 6 dias) e depois 2022 (só S1A) | Testa primeiro o caso favorável, depois o pessimista |
| 2026-11-23 | (i) | Produtos baixados da PAM | trigo, aveia, cevada, triticale, centeio | Centeio incluído além do plano (classe "outras de inverno") |

| 2026-11-23 | (i) | Nível para identificar safras com estresse (E7) | **UF** (não estrato) | No estrato, anomalias de UFs se compensam (ex.: 2023: RS z = −1,47, SC −1,57, mas S1 −0,89) |
| 2026-11-23 | Infra | Solver do conda | libmamba | O solver clássico travou (>4 h) |

## Resultados da Etapa 1 (A_min = 50 ha, k = 2)

- Núcleo: 1.202 municípios; domínio com vizinhos: 1.894. Retenção da área de trigo: 99,97% no núcleo, ~100% no domínio (mínima por safra 99,97%). Critério ≥ 99% atendido; a escolha é robusta (todas as combinações da sensibilidade retêm ≥ 99,6%).
- 130 municípios do núcleo só têm presença a partir de 2016 (expansão; mantidos pelo critério k = 2).
- Concentração: 50% da área em 109 municípios; 90% em 433; 99% em 813.
- Safras candidatas ao E7 (por UF, z < −1 ou L > 0,10), período com Sentinel (2017–2025): RS 2017, RS 2023, SC 2023, PR 2024, MS 2021, MS 2024, GO 2019, BA 2017. Período anterior: PR/RS 2006, RS 2014, RS/SC 2015, MS 2013, PR/MS/SP 2000.
- Ressalva: a perda de área $L$ da PAM é quase sempre zero (área colhida = plantada), então o indicador de estresse depende sobretudo de $z$. Valores altos de $L$ em 2000 podem ser artefato do levantamento.
- Triticale tem valores só a partir de 2005 na PAM; centeio 2025 está zerado (conferir).

## Decisões da Etapa 2 (SICOR)

| Data | Parâmetro | Valor adotado | Justificativa |
|---|---|---|---|
| 2026-11-23 | Fonte | `htms/sicor/DadosBrutos/SICOR_OPERACAO_BASICA_ESTADO_<ano>.gz` + `SICOR_GLEBAS_WKT_<ano>.gz`, junção por REF_BACEN + NU_ORDEM | Arquivos anuais públicos do BCB |
| 2026-11-23 | Anos | 2015–2026 | Glebas praticamente inexistentes antes de 2015 (2013: 17 kB) |
| 2026-11-23 | Classe trigo | PRODUTO = TRIGO, excluindo variedade SARRACENO/MOURISCO | Trigo-mourisco é outra espécie; "Duplo Propósito" mantido e identificável pela variedade |
| 2026-11-23 | Classes extras | azevém e outras culturas da cesta de inverno (`outras_inverno`); irrigadas com plantio previsto mar–jul (`irrigada_inverno`) | Azevém é confundidor não previsto no plano |
| 2026-11-23 | Ano-safra | ano da data prevista de início do plantio; se diferir mais de 1 ano do arquivo, ano do arquivo | Corrige datas digitadas com erro (ex.: ano 201) |
| 2026-11-23 | Área mínima | 2 ha | Passo 4 |
| 2026-11-23 | $R_g$ (eq. 7) | 0,7–1,3 | Reprova só 2,4% das operações de trigo |
| 2026-11-23 | Buffer negativo | −20 m, cantos em esquadria, simplificação 1 m | Compatível com o pixel de 10 m e a resolução efetiva de ~20 m do Sentinel-1 |
| 2026-11-23 | Sobreposição | conflito = ≥ 10% da menor gleba, classes de inverno diferentes, mesmo ano-safra | Passo 3 |
| 2026-11-23 | S3 × S4 | S4 = estado do Cerrado e `CD_TIPO_IRRIGACAO` irrigado (02–11); pivô (06) marcado à parte | Atributo do próprio SICOR |
| 2026-11-23 | Blocos espaciais | grades de 10, 25 e 50 km pelo ponto representativo (estáveis entre anos) | Tamanho final escolhido pelo semivariograma na Etapa 3 |
| 2026-11-23 | Release | apenas a base curada; brutos do BCB não são republicados | Brutos já públicos na fonte (2,5 GB) |

## Resultados da Etapa 2

- Operações de custeio de trigo com gleba: 9 mil (2017) → 54 mil (2023) → 23 mil (2025). Entre 2019 e 2024, 81–90% das operações de trigo têm gleba.
- **Queda de 2025–2026 é real** (todos os meses de emissão e todos os estados), não arquivo incompleto: área financiada de trigo 1,69 Mha (2023) → 0,80 Mha (2025). 2026 ainda é parcial.
- Glebas de trigo aptas (2016–2026): **S1 306.721; S2 1.039; S3 131; S4 29.** O SICOR resolve os rótulos no Sul, mas não no Cerrado.
- Confundidores no S1: milho 2ª safra 192 mil, aveia 19 mil, canola 7,7 mil, cevada 6,2 mil, triticale 654, centeio 44. Aveia preta de cobertura praticamente ausente (como previsto).
- Cobertura das glebas sobre a área da PAM (2017–2024): RS 48–64%, PR 22–34%, SC 21–32%; SP, MS, MG, GO, DF, BA < 5% (GO e BA ~0).
- Correlação município × safra entre área das glebas e área da PAM: 0,62 (municípios ≥ 500 ha). Em 10% dos municípios a área das glebas supera a da PAM.
- O arquivo de operações traz datas previstas de plantio e colheita, tipo de irrigação, tipo de cultivo, ciclo da cultivar, tipo de solo e **produtividade obtida** (`VL_PRODUTIV_OBTIDA`), útil para os modelos de produtividade.

**Consequência para o plano (recomendação adotada):** no Cerrado (S3/S4) os rótulos virão de (1) interpretação visual de pivôs da ANA com ciclo de inverno e de lavouras de sequeiro, (2) transferência a partir do S1 (E6) e (3) pontos de cooperativas e da Embrapa, se obtidos. A meta de amostras por estrato do passo 11 passa a valer também para trigo em S3 e S4.

## Decisões da Etapa 3 (piloto de séries)

| Data | Parâmetro | Valor adotado | Justificativa |
|---|---|---|---|
| 2026-11-23 | Safras-piloto | 2019 (S1A+S1B) e **2023** (só S1A, inverno muito chuvoso, quebra no RS/SC) em vez de 2022 | 2023 testa ao mesmo tempo H5 (nuvens) e E7 (estresse) |
| 2026-11-23 | Amostra | até 1.500 trigo e 600 por confundidor (todas se houver menos), glebas aptas com ≥ 1 ha após o buffer, peso inverso ao nº de glebas do bloco de 50 km | Espalha a amostra no espaço |
| 2026-11-23 | Cloud Score+ | `cs_cdf` ≥ 0,60; observação da gleba válida se ≥ 80% dos pixels válidos | §(iii) |
| 2026-11-23 | Sentinel-1 no piloto | σ0 com máscara de borda (VV < −30 dB) e ângulo 31–45°, média linear por gleba, órbita dominante da gleba; sem correção de relevo | Variantes ficam para o E1 |
| 2026-11-23 | Janela do ciclo de inverno (eq. 8) | plantio previsto − 15 a + 150 dias; mínimo pré-emergência a partir de plantio − 30 dias | Janela fixa abr–nov capturava o fim da cultura de verão (29% dos "picos" do trigo em abr–jun) |
| 2026-11-23 | $t^{pico}_{ref}$ (eq. 8) | meio da janela de plantio prevista no SICOR + **65 dias**, τ = 30 dias | Pico observado: mediana de 59 dias após o plantio; 65 d maximiza a coerência (75,1% vs 64,1% com 80 d); referência por gleba, não por estrato |
| 2026-11-23 | Fases (DAE), S1 | estabelecimento 0–20, perfilhamento 20–40, alongamento 40–55, espigamento 55–75, enchimento 75–95, maturação 95–125 | Trigo coerente 2019: pico ~50 DAE, maturação (eq. 26) ~105 DAE, colheita pelo radar ~138 DAE |
| 2026-11-23 | κ (eq. 28) | 2 dB no piloto; **a recalibrar** (queda mediana de $R_{pol}$ na colheita ≈ 1,8 dB) | Detecção de só 56% das colheitas do trigo |

## Resultados das Etapas 3 e 4 (piloto 2019, S1)

- Séries de 4.225 glebas (S2: 259 mil observações; S1: 129 mil aquisições).
- Coerência temporal (eq. 8): trigo 75%, cevada 79%, canola 73%, aveia 42%. Logo, cerca de 25% das glebas de trigo do SICOR não mostram o ciclo esperado (ruído de rótulo para o E8).
- Validação independente: emergência detectada (eq. 26) − plantio previsto no SICOR = mediana de 11 dias (IQR −1 a 23).
- A emergência do trigo vai de 5/mai a 14/jul (P10–P90): 70 dias de janela, o que confirma a necessidade de compósitos alinhados à emergência.
- **2019 não foi limitado por nuvens**: 99,5% das glebas de trigo têm ≥ 3 observações ópticas válidas no espigamento e no enchimento.
- Assinaturas do radar confirmadas: atenuação de VV no trigo em ago–set (mínimo ≈ −14,5 dB); canola com VH e $R_{pol}$ altos; queda abrupta de $R_{pol}$ na colheita (início de novembro).
- J-M por fase isolada (óptico+radar, alinhado à emergência): trigo × cevada ≤ 0,62 em todas as fases; trigo × aveia de grão máx. 1,04 (espigamento, **não** a maturação); milho 2ª safra, canola e irrigadas > 1,8.
- J-M com fases empilhadas (óptico+radar, 6 fases), **restrito aos mesmos blocos de 50 km**: cevada 1,69; aveia 1,86. Só óptico, 4 fases: cevada 1,12; aveia 1,51. O radar é decisivo para separar a cevada.
- Alinhamento à emergência > calendário: J-M médio 1,23 vs 1,16 (a favor de H3).
- **Random Forest por gleba (C1a piloto), validação GroupKFold por blocos de 50 km, F1 do trigo:**
  - óptico 6 fases 0,767; óptico+radar 6 fases 0,816 (**ganho do radar +0,05** mesmo em safra pouco nublada);
  - + métricas fenológicas (datas de emergência, pico, maturação, colheita radar, amplitude) 0,823;
  - + filtro de coerência (eq. 8) também nos confundidores de inverno: **0,848** (multiclasse) e 0,838 (binário);
  - ranking das fases (isoladas): espigamento > alongamento > enchimento > perfilhamento > maturação > estabelecimento; a acumulação progressiva (MAP) estabiliza com 3 fases (0,80);
  - com todas as fases, alinhar à emergência perde a informação de época (óptico: 0,767 emergência vs 0,793 calendário). Recomendação: compósitos alinhados **+ datas fenológicas** como variáveis.
  - Confusões residuais: aveia → trigo e cevada → trigo (~120–150 glebas cada).
- **Decisões derivadas:** (1) aplicar a eq. 8 a todas as classes de inverno; (2) treinar multiclasse e agregar em trigo/não trigo; (3) incluir datas fenológicas como variáveis.


## Piloto 2023 e lacuna do Sentinel-1 (2022–2024)

- **Sentinel-1 praticamente ausente no S1 em 2022–2024.** Aquisições IW VV+VH entre abril e novembro nos pontos das glebas de trigo da amostra: mediana 19–21 em 2017–2021, **0–1 em 2022–2024** (80% das glebas com < 5 aquisições) e 28 em 2025 (S1C). Após a falha do S1B, o S1A deixou de adquirir as órbitas 97, 24 e 126 sobre o Sul (2023: só órbitas 68 e 170 regulares).
- **Consequências (decisões adotadas):**
  - versão com radar do C1 apenas para 2017–2021 e 2025 em diante; 2022–2024 mapeados só com o óptico (como a retroação);
  - o E5 "revisita de 6 × 12 dias" passa a ser "com radar × sem radar";
  - a H5 não pode ser testada com nuvens reais em 2023; será testada por remoção artificial de fases ópticas em 2019, 2021 e 2025 (E10);
  - a safra com estresse de 2023 (E7) será avaliada sem radar.
- 2023: coerência do trigo 77%; 92% das glebas com ≥ 3 observações ópticas no espigamento + enchimento (3,1% com 0–1).
- F1 do trigo, só óptico + fenologia: validação por blocos **dentro** de 2023 = 0,754 (2019: ~0,80).
- **Transferência 2019 → 2023 (prévia do E5)**, só óptico + fenologia: emergência 0,693 (perda 0,061) × calendário 0,664 (perda 0,091). O alinhamento à emergência transfere melhor (a favor de H3), mas a perda ainda é > 0,05.
- Recomendação: treinar com várias safras juntas e avaliar deixando uma safra de fora (leave-one-year-out); estender a extração de séries a 2017–2025.

## Extensão a 2017–2025 (S1): RF por safra e transferência entre safras

Séries, J-M e RF por gleba refeitos para as nove safras (mesma amostra e protocolo do piloto 2019). Figuras: `09_figuras/fig14`, `fig15`, `fig16`.

- **Ganho do radar por safra** (F1 do trigo, 6 fases alinhadas à emergência, CV por blocos): óptico → óptico+radar = 2017 0,72→0,73; 2018 0,66→0,73; 2019 0,77→0,82; 2020 0,78→0,82; 2021 0,73→0,79; 2025 0,78→0,82. Em 2022–2024 o ganho é nulo (só radar: F1 0,23–0,35), o que confirma a lacuna do Sentinel-1. O ganho de 2025 (+0,05) confirma o S1C.
- **Ranking das fases estável em todas as safras**: espigamento ≈ alongamento > enchimento > perfilhamento > maturação > estabelecimento (rank médio, óptico e óptico+radar). A seleção de fases do piloto 2019 vale para a série.
- **Transferência temporal (E5), só óptico + fenologia, média das 9 safras de teste:**

| Treino | Emergência | Calendário |
|---|---|---|
| Mesma safra (CV por blocos) | 0,789 | 0,797 |
| Uma única outra safra (média dos pares) | 0,722 | 0,697 |
| Demais 8 safras (leave-one-year-out) | 0,765 | 0,768 |

  - Com treino em uma única safra, o alinhamento à emergência transfere melhor (+0,025; a favor de H3). Com treino em várias safras, os dois alinhamentos se equivalem: a diversidade de anos absorve a variação de calendário.
  - Perda média do leave-one-year-out em relação à validação dentro da safra: **0,024 (emergência) e 0,029 (calendário)**, abaixo do limite de 0,05. A maior perda é em 2025 (0,81 → 0,71 emergência; 0,74 calendário), safra de menor área financiada e com mais confusão aveia → trigo.
- 2025 (óptico+radar): aveia → trigo em 173 glebas; cevada → trigo em 96 glebas. A confusão com as aveias continua a principal fonte de erro.
- Validação das datas (fig15): emergência − plantio previsto no SICOR, mediana de 4 a 19 dias por safra (P10–P90 entre cerca de −10 e +40 dias). Colheita pelo radar − colheita prevista: mediana de 13 a 28 dias, exceto 2017 (−9 dias). κ continua a recalibrar.

**Decisões adotadas:**
1. O classificador de produção (C1) será treinado com **todas as safras juntas** e avaliado por leave-one-year-out, com blocos espaciais dentro de cada safra.
2. Variáveis: compósitos das 6 fases alinhados à emergência **+ datas fenológicas** (mantido). O ganho do alinhamento aparece quando há poucas safras de treino, que é o caso da retroação (2000–2016) e do E6 (SP e MG).
3. Dois modelos por período: **óptico+radar** (2017–2021, 2025 em diante) e **só óptico** (2022–2024 e retroação). O de só óptico é treinado com todas as safras.
4. Próximo passo: estender a extração aos estratos S2/S3 e às safras com Landsat/HLS para a retroação, e montar o classificador multissafra em `05_classificacao/`.

## C1 multissafra por gleba (2017–2025, S1)

Script `05_classificacao/01_c1_multissafra.py`. 26.892 glebas; compósitos das 6 fases alinhados à emergência + datas fenológicas (+ variáveis do radar e datas da colheita e do máximo de $R_{pol}$ na versão com radar). Cada bloco de 50 km tem uma dobra fixa em todas as safras.

- Ajuste (só óptico, validação por blocos): RF com folha mínima 2 e 30% das variáveis por nó (F1 0,789); XGBoost com profundidade 6 e taxa 0,1 (0,809; com profundidade 4, 0,773).

F1 do trigo (todas as safras):

| Versão | Modelo | Blocos (mapas 2017–2025) | Safra + blocos (retroação) |
|---|---|---|---|
| Só óptico (9 safras) | RF (C1a) | 0,789 | 0,754 |
| Só óptico (9 safras) | XGBoost (C1c) | 0,809 | 0,767 |
| Óptico + radar (6 safras) | RF (C1a) | 0,832 | 0,791 |
| Óptico + radar (6 safras) | XGBoost (C1c) | **0,871** | 0,813 |

- **XGBoost > RF** em +0,02 a +0,04 em todos os casos (E4). Com radar e blocos, o F1 por safra fica entre 0,85 e 0,88.
- **Radar com treino multissafra:** +0,04 (RF) e +0,06 (XGBoost) no esquema por blocos.
- **Custo de não ter rótulos da safra** (blocos → safra + blocos): −0,04 a −0,06.
- Confusões (RF, óptico+radar, blocos): aveia → trigo 715 e cevada → trigo 701, contra 5.303 trigos corretos. O triticale é quase todo classificado como trigo (100 de 149) e pode ser agregado ao trigo ou removido do treino.
- **Anomalia de 2025 (só óptico):** XGBoost com a safra fora do treino tem F1 0,588 (precisão 0,92, revocação 0,43); 426 das 1.088 glebas de trigo vão para cevada. Não é geografia (a participação PR/RS/SC é estável) nem duração do ciclo. É um **deslocamento de todas as classes na safra**: EVI e LSWI +0,2 a +0,6 desvio-padrão, PSRI da maturação +0,4 a +0,5, igual no trigo e na cevada. O trigo de 2025 cai na região da cevada das outras safras. Com radar, o efeito é menor (RF 0,827). Correção em teste: centrar as variáveis pela mediana da safra (não exige rótulos, aplicável à retroação).
- **Teste da centragem pela mediana da safra** (XGBoost só óptico, safra + blocos): 2025 passa de 0,588 para 0,698 (+0,11), mas 2017, 2018, 2019 e 2024 perdem de 0,02 a 0,04; média 0,767 → 0,771. A centragem corrige uma safra deslocada e acrescenta ruído nas demais. Além disso, a mediana da safra depende da composição de classes, que no mapa muda com a área de trigo.

**Decisões adotadas:**
1. **C1c (XGBoost, profundidade 6, taxa 0,1) é o classificador de referência**; o RF (C1a) fica como comparação no E4.
2. Mapas de 2017–2025: treino com todas as safras, incluindo a safra mapeada; com radar onde houver (F1 esperado ~0,87) e só óptico em 2022–2024 (~0,79).
3. Retroação: sem centragem por padrão. O efeito de safra é o principal risco: uma safra atípica pode perder ~0,2 de F1. Variantes a avaliar no E5: centragem por uma referência estável (pixels agrícolas do domínio, e não a amostra), adaptação de domínio com pseudo-rótulos de alta confiança da própria safra e uso das curvas por classe como âncora.
4. Triticale: agregar ao trigo no treino ou remover (100 de 149 glebas já são classificadas como trigo). Decidir com o E9.

## H2 revisada

A aveia do SICOR é de grão/forragem e é colhida; a hipótese sobre a maturação vale para a aveia de **cobertura**, que precisa de amostras de interpretação visual.

## Verificações (§12.3)

| Item | Situação | Observação |
|---|---|---|
| PAM 2025 publicada no SIDRA | Confirmado (2026-11-23) | Tabela 1612 com período 1974–2025 |
| Disponibilidade e formato das glebas do SICOR | Confirmado | Arquivos anuais 2013–2026; WKT em SIRGAS 2000, com coordenada Z = 0 |
| Datas de plantio/colheita, irrigação e cultivo no SICOR | Confirmado | Datas são **previstas** (no contrato), não observadas |
| Datas de colheita para calibrar κ (eq. 28) | Parcial | Só a janela prevista; calibração principal pelas quedas de NDVI |
| Comunicações de perda do Proagro por operação | Pendente | |
| Earth Engine | Confirmado | Projeto `mapbiomas-brazil` inicializa |

## Escopo geográfico (decisão revista em 2026-11-23)

**Escopo: PR, RS, SC, SP e MG**, cerca de 97% da área nacional de trigo em 2021–2025 (figuras em `09_figuras/`).

| Recorte | Área de trigo 2021–2025 | Situação |
|---|---|---|
| PR, RS, SC | 88,0% (91,3% em 2000–2025) | Núcleo: rótulos do SICOR (306 mil glebas de trigo); desenvolvimento e experimentos |
| SP, MG | ~9% (SP 177 mil ha, MG 139 mil ha em 2025) | Incluídos: transferência do modelo do Sul (E6) + rótulos por interpretação visual e glebas disponíveis |
| MS, GO, DF, BA e demais | ~3% (MS 29 mil ha em 2025) | Fora do escopo |

- Motivo: SP e MG somam mais área que MS, GO, DF e BA juntos e são onde a área cresce (fora do Sul: 95 mil ha em 2010 → 365 mil ha em 2025). Incluir o MS acrescentaria só 1,2 p.p.
- O trigo de MG (sequeiro e irrigado) mantém no projeto a contribuição sobre o trigo tropical.
- O domínio de mapeamento passa a ser o domínio da Etapa 1 restrito a PR, RS, SC, SP e MG.

## C1 só Landsat por gleba (2017–2025, S1): base da retroação

Scripts `02_gee_compositos/04_series_glebas_landsat.py` (séries Landsat C2 L2 — L7, L8 e L9 — nas mesmas amostras do Sentinel-2, 30 m, máscara QA_PIXEL e QA_RADSAT) e `05_classificacao/03_c1_landsat.py`. Mesmos rótulos e protocolo do C1 multissafra; a emergência, o pico e a maturação são calculados na própria série Landsat. Índices: NDVI, EVI, NDPI (vermelho/SWIR1), LSWI, PSRI com NIR no denominador e NBR2 no lugar do NDRE (o Landsat não tem borda do vermelho).

- Extração: todas as glebas das amostras têm série (3.770 a 4.440 por safra; 26.635 glebas comuns às três variantes). Fenologia Landsat × Sentinel-2 no teste de 2019: diferença mediana de 0 dia na emergência e no pico.

F1 do trigo, mesmas 26.635 glebas (todas as safras):

| Variante | RF blocos | RF safra+blocos | XGB blocos | XGB safra+blocos |
|---|---|---|---|---|
| Sentinel-2 (só óptico) | 0,789 | 0,752 | 0,809 | 0,766 |
| Landsat (L7+L8+L9, ~8 dias) | 0,748 | 0,718 | 0,752 | **0,725** |
| Landsat 8 isolado (16 dias) | 0,731 | 0,695 | 0,728 | 0,702 |

- **Custo de trocar o Sentinel-2 pelo Landsat:** −0,04 a −0,06. A vantagem do XGBoost sobre o RF quase some com o Landsat (+0,004 a +0,007).
- **Custo de ter uma única plataforma:** mais −0,02 a −0,03. Afeta as safras com um só Landsat em operação (2012, só L7 SLC-off) e eventuais lacunas.
- **Retroação esperada (safra+blocos):** F1 ~0,72 com duas plataformas e ~0,70 com uma, antes da harmonização entre sensores.
- 2025 continua a pior safra fora do treino, mas o efeito é menor no Landsat (XGB 0,665) que no Sentinel-2 (0,584). Isso indica que parte do deslocamento de 2025 vem do Sentinel-2 (talvez o S2C ou a mudança de processamento) e não só da safra.

**Decisões adotadas:**
1. Classificador da retroação: **XGBoost (C1c) só Landsat**, treinado com as 9 safras (2017–2025) e com as mesmas variáveis (6 fases alinhadas à emergência + datas fenológicas). O RF segue como comparação.
2. Risco principal ainda não medido: o treino tem só ETM+ e OLI, e a retroação de 2000–2011 usa sobretudo o TM (Landsat 5). Próximo passo (E1/E5): (a) treinar só com OLI e testar só com ETM+ nas mesmas glebas de 2017–2021, para medir a transferência entre sensores; (b) repetir com a harmonização de Roy et al. (2016) entre ETM+ e OLI; (c) extrair as glebas de 2013–2016 do SICOR (L7+L8) para ampliar o treino e aproximar as safras-alvo.
3. Mapas de 2017–2025 continuam com o Sentinel-2 (C1c, com radar onde houver); o Landsat entra só na retroação e no E1.

## Transferência entre sensores (OLI × ETM+) e safra 2016

Scripts `05_classificacao/04_transferencia_sensores.py` (XGBoost C1c, safra+blocos com tabelas diferentes no treino e no teste) e `02_gee_compositos/04_series_glebas_landsat.py --anos 2016`.

- **Glebas do SICOR antes de 2017:** os arquivos começam em 2015 (e não em 2013) e quase não têm glebas aptas no S1: 2015 tem 1 de trigo e 2016 tem 260 (amostra de 745 glebas, das quais 57 de trigo coerentes). 2016 entra como safra de teste anterior ao treino e, no modelo final, como mais uma safra de treino; não amplia o treino de forma relevante.
- Em 2016 os rótulos são filtrados pela coerência óptica da própria série Landsat (eq. 8), porque não há Sentinel-2.

F1 do trigo, mesmas 14.375 glebas de 2016–2021, cada safra fora do treino:

| | Treino → teste | F1 |
|---|---|---|
| A | OLI → OLI | 0,717 |
| B | ETM+ → ETM+ | 0,709 |
| C | OLI → ETM+ | 0,717 |
| D | OLI → ETM+ harmonizado (Roy et al., 2016) | 0,704 |
| E | L7+L8+L9 → ETM+ | 0,705 |
| F | L7+L8+L9 harmonizado → ETM+ harmonizado | 0,696 |
| G | L7+L8+L9 → L7+L8+L9 | 0,750 |
| H | idem, harmonizado | 0,749 |

Modelo de produção (2016–2025, safra+blocos): 0,722 sem harmonização e 0,727 com ela. Safra 2016: 0,691 e 0,696 (só 57 glebas de trigo; entre 0,60 e 0,75 conforme o experimento).

- **Não há perda por troca de sensor:** um modelo treinado só com OLI classifica o ETM+ tão bem quanto o próprio OLI (C = A). Os índices normalizados e as datas fenológicas já absorvem a diferença radiométrica.
- **A harmonização de Roy et al. (2016) não ajuda:** perde de 0,01 a 0,013 nos testes com ETM+ (D × C; F × E) e empata no modelo de produção (+0,005, dentro da variação entre safras). Os interceptos da regressão alteram as razões entre bandas.
- **O que pesa é a densidade da série:** treinar com a série densa (2 a 3 satélites) e classificar uma série de um só satélite perde ~0,01 (E × C), e uma plataforma isolada perde ~0,03 a 0,04 em relação à série densa (A e B × G).
- 2016, safra anterior ao período de treino, fica no mesmo nível das safras de 2017–2025 fora do treino (0,69 contra 0,72 em média), sem sinal de queda por distância temporal, mas com amostra pequena.

**Decisões adotadas:**
1. **Sem harmonização entre sensores** na retroação: reflectância de superfície da Coleção 2 e índices normalizados, como está.
2. **Densidade do treino igual à da safra-alvo:** nas safras com duas plataformas (2000–2011, L5+L7; 2013–2016, L7+L8), treino com a série completa; em 2012 (só L7 SLC-off), treino com a série de uma plataforma (só L8 ou só L7 em cada safra de treino).
3. Classificador da retroação: XGBoost C1c só Landsat treinado com 2016–2025. F1 esperado: ~0,72 com duas plataformas e ~0,70 com uma.
4. O TM (Landsat 5) não pôde ser testado com rótulos (não há glebas antes de 2015). Verificação pendente sem rótulos: comparar, em 2000–2011, os índices e as datas fenológicas do L5 e do L7 nas mesmas glebas e em datas próximas, e a coerência dos mapas retroativos com a PAM por UF (passo 7 da §12.2).

## Do C1 por gleba ao mapa por pixel: janela da fenologia, máscara e classificador no GEE

### Janela da fenologia sem o SICOR

As variáveis do C1 usavam a busca do pico do NDVI ancorada no plantio previsto **da própria gleba** (SICOR), informação que não existe no pixel nem na retroação. Foram comparadas três janelas (`05_classificacao/05_c1_janela_fixa.py`; mesmos rótulos, XGBoost C1c):

| F1 do trigo (blocos / safra+blocos) | Ancorada na gleba | Fixa (1/abr–30/nov) | Climatologia municipal |
|---|---|---|---|
| S2 + radar (6 safras) | 0,871 / 0,813 | 0,841 / 0,784 | **0,868 / 0,810** |
| S2 só óptico (9 safras) | 0,809 / 0,767 | 0,775 / 0,735 | **0,802 / 0,759** |
| Landsat (10 safras) | 0,756 / 0,722 | 0,707 / 0,683 | **0,744 / 0,714** |

- A janela fixa perde de 0,03 a 0,05: parte do desempenho vinha da data de plantio da gleba.
- A **climatologia municipal do plantio do trigo** (`01_sicor_glebas/04_climatologia_plantio.py`: mediana do meio da janela de plantio prevista das 307 mil glebas de trigo de 2015–2026; 686 municípios com ≥ 20 glebas; os demais pela mediana ponderada dos 5 municípios vizinhos) recupera quase tudo (−0,003 a −0,012). A mediana municipal varia ~6,5 dias entre safras, e a dispersão dentro do município é de ~13 dias (IQR).

**Decisão:** a fenologia do mapa (e do treino) usa a janela ancorada na climatologia municipal (pico de plantio − 15 a plantio + 150 dias; mínimo a partir de plantio − 30 dias; colheita pelo radar procurada após o plantio climatológico). O treino passa a usar as mesmas variáveis. Na retroação, a climatologia de 2015–2026 é aplicada a 2000–2016; o risco de mudança do calendário é avaliado pela comparação com a PAM.

### Máscara agrícola (MapBiomas Coleção 10, 1985–2024)

Glebas do SICOR (ponto interior; ~200 por classe) dentro de cada definição:

| Definição | Trigo 2019 | Trigo 2024 | Aveia 2024 | Irrigada 2024 |
|---|---|---|---|---|
| Lavoura temporária (39, 40, 41, 62) no ano | 0,968 | 0,819 | 0,833 | 0,603 |
| Idem, união de t−1 a t+1 | 0,968 | 0,819 | 0,833 | 0,603 |
| Lavoura temporária + mosaico de usos (21), t−1 a t+1 | **0,989** | **0,941** | 0,929 | 0,972 |

**Decisão:** máscara = lavoura temporária ou mosaico de usos em t−1, t ou t+1 (2025: 2023–2024). Como o mosaico inclui pastagem e vegetação, o treino do mapa precisa das classes de fundo do §6 (pastagem, vegetação natural, pousio de inverno), amostradas no MapBiomas.

### Variáveis por pixel e classificador no GEE

- `02_gee_compositos/05_variaveis_pixel.py`: mesma cadeia das glebas, por pixel, com arrays (grade de 10 dias, interpolação linear, Savitzky–Golay como operador linear exato do scipy, pico, emergência, maturação e 6 fases). Validação (`06_validar_variaveis_pixel.py`, bloco 100_168, 2019, 30 glebas): média por gleba das variáveis por pixel contra as variáveis por gleba: diferença mediana ~0 nos compósitos (absoluta de 0,003 a 0,03) e de −0,5 a −1,7 dia nas datas (absoluta ~9 dias, menos que um intervalo da grade).
- `05_classificacao/06_xgb_gee.py`: XGBoost binário (trigo × demais) convertido para `ee.Classifier.decisionTreeEnsemble` (modo REGRESSION devolve a média das folhas; margem = base + n_árvores · média). Teste em 300 glebas: diferença máxima de margem 5 × 10⁻⁶ e nenhuma troca de classe. 300 árvores = 1,1 MB de texto. Faltantes substituídos por −999 no treino e na imagem.

**Próximos passos:** (1) janela municipal no `05_variaveis_pixel.py` (raster da climatologia como asset); (2) modelo binário × multiclasse agregado; (3) classes de fundo do MapBiomas; (4) mapa piloto de 2019 (S2 só óptico) e avaliação por pixel nas glebas fora do treino; (5) variáveis do Sentinel-1 por pixel.

### Binário × multiclasse e classes de fundo

`05_classificacao/07_binario_multiclasse.py` (janela municipal; binário com faltantes = −999, como vai para o GEE):

| F1 (blocos / safra+blocos) | Multiclasse | Binário |
|---|---|---|
| S2 só óptico | 0,802 / 0,759 | 0,806 / 0,764 |
| S2 + radar | 0,868 / 0,810 | 0,864 / 0,814 |
| Landsat | 0,744 / 0,714 | 0,765 / 0,736 |

O binário tem mais revocação e menos precisão (limiar 0,5 com pesos balanceados), o que fica para a calibração. **Decisão:** modelo do mapa = XGBoost binário trigo × demais.

Classes de fundo (`02_gee_compositos/07_amostras_fundo.py`): pontos aleatórios nos municípios do domínio S1, classe do MapBiomas no ano, cotas de 1.500 de lavoura (39/41), 400 de pastagem, 250 de campo e 250 de floresta por safra. Na lavoura, só os pixels **sem** ciclo de inverno entram como pousio (sem emergência ou ΔNDVI < 0,15): de 40% a 60% dos pixels de lavoura do domínio S1 têm ciclo de inverno e foram descartados. Resultado: 1.270 a 1.800 pixels de fundo por safra (S2 2017–2025 e Landsat 2016–2025).

### Radar por pixel

`05_variaveis_pixel.variaveis(..., radar=True)`: órbita relativa dominante por pixel, média diária, boxcar espacial e as mesmas variáveis da gleba. Validação no bloco 100_168 (2019): compósitos de VV, VH, R_pol e RVI com r ≈ 0,98 e viés ~0,1 dB (boxcar de 25 m); as datas da eq. 28 não reproduzem as da gleba (máximo de R_pol +13 a +25 dias; colheita detectada em poucos pixels; com boxcar de 50 m a colheita melhora, r = 0,96, mas o viés do VH sobe para 0,3 dB).

As datas do radar não acrescentam ao classificador (`10_radar_sem_datas.py`, binário, 6 safras): S2 0,825 / 0,760; S2 + compósitos do radar 0,861 / 0,816; S2 + compósitos + datas 0,864 / 0,814.

**Decisão:** o modelo do mapa com radar usa só os compósitos (boxcar de 25 m). A data de colheita pelo radar fica como produto de fenologia, a refazer por segmento (SNIC), como no plano.

### Mapa piloto de 2019

`05_classificacao/08_mapa_piloto.py`: XGBoost binário S2 só óptico, janela municipal, treino com as glebas de 2017–2025 + fundo, **sem as dobras espaciais dos blocos-piloto** (0 e 4); 26.640 amostras. Exportado para `TRIGO/piloto/p_trigo_s2_2019_<bloco>` (10 m; ~20 min por bloco de 50 km). Figuras: `docs/figuras/fig20_mapa_piloto_2019_*.png`.

Avaliação com **todas** as glebas aptas do SICOR dos blocos (`09_avaliar_piloto.py`; gleba = trigo se a média de p ≥ 50):

| Bloco | Glebas | Trigo | F1 | Precisão | Revocação |
|---|---|---|---|---|---|
| 98_164 (RS) | 1.232 | 1.139 | 0,973 | 0,995 | 0,951 |
| 101_169 (PR) | 1.988 | 945 | 0,928 | 0,933 | 0,923 |
| Total | 3.220 | 2.084 | **0,952** | 0,966 | 0,938 |

- 98,9% da área das glebas está dentro da máscara agrícola; nenhuma gleba ficou sem probabilidade.
- p mediano: trigo 86, milho safrinha 1, canola 1, aveia 48. 41% das 22 glebas de aveia são mapeadas como trigo.
- O F1 é maior que o da amostra (0,76–0,81) porque os blocos têm 65% de trigo e quase nenhuma aveia ou cevada; não é comparável ao F1 balanceado e não substitui a validação por amostra de referência (etapa x).

**Próximos passos:** (1) modelo com radar no mapa (S2 + compósitos do radar) e piloto em um bloco com cevada e aveia (Guarapuava / Campos Gerais); (2) calibração da probabilidade (isotônica nos blocos de validação) e escolha do limiar; (3) exportação por bloco de 50 km para o domínio S1 em 2019 e comparação da área com a PAM.

### Piloto difícil: bloco com cevada e aveia, só óptico × óptico + radar

Bloco 103_164 (RS, 2019; dobra 2 fora do treino): 851 glebas aptas, 442 de trigo, 227 de cevada, 181 de aveia. Amostras de fundo com radar (`07_amostras_fundo.py --radar`; lotes que estouram a memória do GEE são refeitos um bloco de 50 km por vez): 1.269–1.800 pixels por safra com S1 (2017–2021, 2025). O modelo com radar treina só nas safras com S1 (18.352 amostras, 3.976 de trigo, contra 27.963 / 6.337 do só óptico).

| Versão | F1 | Precisão | Revocação | Cevada → trigo | Aveia → trigo | p mediano (trigo / cevada / aveia) |
|---|---|---|---|---|---|---|
| S2 só óptico (`p_trigo_s2_2019_103_164`) | 0,842 | 0,772 | 0,925 | 35,7% | 21,5% | 92 / 44 / 15 |
| S2 + compósitos S1 (`p_trigo_s2r_2019_103_164`) | **0,897** | **0,911** | 0,882 | **6,6%** | 12,7% | 82 / 19 / 12 |

O radar separa a cevada (precisão +0,14) com custo de 0,04 de revocação, apesar de treinar com um terço menos de amostras. **Decisão:** nas safras com Sentinel-1 (2017 em diante) o mapa usa S2 + compósitos do radar; o só óptico fica para as safras sem S1 e como contingência de lacunas do S1. O limiar segue para a calibração.

**Próximos passos:** (1) calibração da probabilidade (isotônica nos blocos de validação) e escolha do limiar; (2) exportação por bloco de 50 km para o domínio S1 em 2019 com o modelo S2 + radar e comparação da área com a PAM.

### Calibração da probabilidade e limiar

`05_classificacao/11_calibracao.py`: mesmo modelo e tabela de treino do mapa (glebas + fundo), p fora da dobra pelas 5 dobras espaciais, arredondado a 0–100 como no asset. Regressão isotônica de p → frequência de trigo na composição da amostra (22% de trigo), em tabela de 101 valores (`calibracao_<versao>_tabela.csv`, aplicável no GEE por `remap`).

| Versão | Brier (bruto → calibrado) | ECE | Limiar | F1 | Precisão | Revocação | Área mapeada / área de referência |
|---|---|---|---|---|---|---|---|
| S2 só óptico | 0,073 → 0,066 | 0,049 → 0,007 | 50 | 0,795 | 0,711 | 0,901 | 1,27 |
| | | | 66 (máx. F1) | **0,805** | 0,771 | 0,841 | 1,09 |
| | | | 73 (prec. = rev.; calibrado 50) | 0,800 | 0,799 | 0,800 | 1,00 |
| S2 + radar | 0,050 → 0,048 | 0,031 → 0,006 | 50 | 0,854 | 0,803 | 0,912 | 1,14 |
| | | | 63 (máx. F1) | **0,858** | 0,836 | 0,880 | 1,05 |
| | | | 71 (prec. = rev.; calibrado 53) | 0,855 | 0,856 | 0,854 | 1,00 |

- Os pesos balanceados deslocam o p bruto para cima: com 0,5 a área do trigo sai 14% a 27% maior que a de referência.
- O limiar de máximo F1 varia de 45 a 77 entre safras, e a curva é plana: de 50 a 73 o F1 muda menos de 0,01.
- Nos blocos-piloto, ricos em trigo (52% a 65% das glebas contra 22% na amostra), o limiar alto perde revocação: em 103_164 com radar, F1 por gleba 0,897 com 50, 0,875 com 63 e 0,824 com 71. A probabilidade calibrada vale para a prevalência da amostra; em outra paisagem o limiar que não enviesa a área é outro.

**Decisão:** o asset guarda o p bruto (0–100). A tabela isotônica acompanha o produto como probabilidade calibrada na composição da amostra. Limiar provisório = máximo F1 fora da dobra (63 com radar, 66 só óptico). O limiar definitivo sai da comparação da área municipal com a PAM no domínio S1 em 2019, numa grade de 50 a 75.

### Mapa de 2019 no domínio S1

`08_mapa_piloto.py --ano 2019 --dominio --radar`: 265 blocos de 50 km que tocam os 1.049 municípios do domínio S1 (520 mil km²), modelo S2 + compósitos do radar treinado com todas as dobras (`mapa_s2r_2019_dominio_xgb.json`), saída em `TRIGO/mapa_2019/`. O script pula os blocos já exportados ou na fila, então pode ser relançado. O GEE roda 2 tarefas por vez no projeto, o que dá cerca de 40 horas para o domínio. Situação em 2026-11-27: 265 tarefas enviadas (todas na fila do GEE, que roda sem depender do computador local); 14 blocos concluídos, mediana de 21,5 min por bloco; término previsto por volta de 2026-11-29. Para conferir: contar os assets `p_trigo_s2r_2019_*` em `TRIGO/mapa_2019/` ou os estados das tarefas `trigo_mapa_s2r_2019_*`; se alguma falhar, relançar o mesmo comando (só reenvia o que falta).

**Próximos passos:** (1) ao terminar, `08_validacao/01_area_pam.py --exportar` (área por município para os limiares de 40 a 85, a 10 m) e depois `01_area_pam.py` para comparar com a PAM e fixar o limiar; (2) mapa só óptico das safras sem S1 (2022–2024) e sua comparação com a PAM.

Os 265 blocos foram concluídos em 2026-11-28, sem falhas. Para a tabela de área, `08_validacao/01_area_pam.py` grava o centroide de cada município, porque o GEE não exporta para asset uma tabela sem geometria.

### Área municipal × PAM (2019, domínio S1, S2 + radar) e limiar definitivo

A PAM soma 1.845.095 ha de trigo plantado nos 1.048 municípios do domínio. A máscara agrícola cobre 22,9 milhões de ha.

| Limiar | Área mapeada / PAM | R² municipal | Inclinação (pela origem) | RMSE (ha) | Erro relativo mediano (PAM ≥ 500 ha) | PR | RS | SC |
|---|---|---|---|---|---|---|---|---|
| 50 | 1,328 | 0,831 | 1,13 | 1.826 | 0,42 | 1,19 | 1,47 | 2,15 |
| 63 (provisório) | 1,159 | 0,837 | 1,01 | 1.529 | 0,31 | 1,07 | 1,24 | 1,74 |
| 68 (maior R²) | 1,092 | 0,837 | 0,96 | 1.459 | 0,28 | 1,02 | 1,16 | 1,58 |
| **74** | **1,005** | 0,836 | 0,89 | **1.420** | **0,27** | 0,96 | 1,04 | 1,39 |

- O R² é plano (0,831 a 0,837 entre 50 e 85). O limiar quase não muda a distribuição espacial; muda o nível da área.
- O limiar 74 coincide com o de precisão = revocação fora da dobra (71) e minimiza o RMSE e o erro relativo mediano.
- Com o limiar 74 o erro troca de sinal conforme o tamanho do trigo no município: a área sai maior nos municípios com pouco trigo (303 municípios sem trigo na PAM somam 22,5 mil ha mapeados; 1,74 vezes a PAM abaixo de 500 ha) e menor nos grandes produtores (0,89 acima de 5 mil ha). Isso indica comissão no fundo (pastagem, outras culturas de inverno) e omissão nas áreas de trigo. Em SC, onde o trigo é escasso, a área sai 39% maior que a PAM.

**Decisão:** limiar definitivo = 74 no p bruto (calibrado ≈ 52) para o mapa S2 + radar. A comissão nos municípios com pouco trigo será investigada (classe do MapBiomas e cultura do SICOR nos falsos positivos); depois disso, o limiar do só óptico será fixado da mesma forma, no mapa de uma safra sem S1.

**Próximos passos:** (1) investigar os falsos positivos nos municípios com pouco ou nenhum trigo na PAM (SC e oeste do RS); (2) mapa só óptico de uma safra sem S1 (2023) no domínio e o mesmo teste contra a PAM.
