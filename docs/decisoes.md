# Registro de decisões

Registro cronológico das escolhas de execução do projeto, desde o planejamento inicial (que previa um escopo nacional,
retroação Landsat 1985–2016 e outras frentes) até o escopo final do artigo (domínio S1, 2017–2025; ver
`artigo/escopo.md`). As entradas antigas ficam como histórico: as frentes abandonadas aparecem aqui, mas o código
delas foi retirado do repositório. Cada decisão traz a justificativa e, quando cabe, a análise de sensibilidade.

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

### Falsos positivos nos municípios com pouco trigo (2019, S2 + radar, limiar 74)

`08_validacao/02_falsos_positivos.py`: 1.500 pixels mapeados como trigo por estrato de município segundo a PAM (sem trigo, < 500 ha, ≥ 5.000 ha), em `TRIGO/mapa_2019/fp_amostra_s2r`; tabela em `dados/intermediarios/classificacao/fp_s2r_2019.csv`.

| | Sem trigo | < 500 ha | ≥ 5.000 ha (referência) |
|---|---|---|---|
| MapBiomas soja | 0,67 | 0,85 | 0,98 |
| MapBiomas outras temporárias + mosaico | 0,28 | 0,14 | 0,02 |
| Gleba SICOR de trigo / sem gleba | 0,06 / 0,92 | 0,15 / 0,84 | 0,25 / 0,73 |
| p mediano | 87 | 92 | 94 |
| Fração com p ≥ 85 | 0,57 | 0,70 | 0,80 |
| Emergência mediana (DOY) | 165 | 175 | 156 |

- A comissão fica quase toda em lavoura anual (soja de verão ou outras temporárias) e não em pastagem ou vegetação nativa (≤ 1%). São culturas de inverno sobre a lavoura de verão: aveia de cobertura, cevada ou trigo sem financiamento no SICOR (mais de 90% dos pontos caem fora de gleba, então o SICOR não diz qual cultura é).
- Em SC (590 pontos) 27% caem em "outras temporárias" do MapBiomas (fumo e hortaliças no verão) e a emergência mediana é o DOY 195 (meados de julho), cerca de 40 dias depois da referência. Isso indica cereal de cobertura semeado tarde.
- Em PR a emergência mediana fica no DOY 135, mais cedo que a referência. Esse padrão bate com o trigo do norte do estado e não com comissão óbvia.
- Subir o limiar não separa bem os dois casos: com 85 restam 57% dos pontos dos municípios sem trigo e 80% dos da referência. Isso reduz a área de todos e repete a omissão nos grandes produtores.

**Decisão:** o limiar 74 fica. A comissão restante é de outras culturas de inverno sobre lavoura. Ela vai documentada como limitação, e parte dela pode ser trigo que a PAM não registra. Um filtro de data de emergência tardia (> DOY 200) por UF fica como opção a testar contra a PAM em SC, sem entrar no produto agora.

**Próximo passo:** mapa só óptico de 2023 (264 de 265 blocos prontos em 2026-11-29) → `01_area_pam.py --exportar` para 2023 e comparação com a PAM.

## Rumo ao artigo e produtos — 2026-11-29

Avaliação para submissão à *Remote Sensing Applications: Society and Environment*: o método está pronto, mas faltam (1) a acurácia e a área por amostra probabilística, (2) a validação do limiar fora da safra em que foi calibrado e (3) mais de uma safra mapeada. Escopo do artigo 1: domínio S1 (PR, RS, SC), 2017–2025. A retroação com Landsat, SP e MG, o TWDTW e a produtividade ficam para artigos seguintes; a retroação é processada desde já como produto.

### Série de mapas 2017–2025

`scripts/lancar_serie_mapas.sh`: uma safra na fila por vez, porque o projeto GEE é compartilhado e não aceita prioridade personalizada ("only in registered commercial projects"). Ordem: 2021 s2r, 2025 s2r, **2019 s2** (só óptico), 2017, 2018 e 2020 s2r, 2022 e 2024 s2 (2019 s2r e 2023 s2 já estavam prontos). Log em `dados/intermediarios/classificacao/lancar_serie.log`. O bloco 2023 103_163 travou 15 h; relançado, terminou em 12 min.

**Limiar (decisão):** os dois modelos são calibrados na mesma safra, 2019, contra a PAM (s2r = 74; s2 a fixar com o mapa só óptico de 2019). Todas as outras safras, com o limiar fixo, são validação independente da área. O mapa só óptico de 2019 dá também a comparação radar × óptico no domínio inteiro.

### Amostra de referência probabilística

`08_validacao/03_amostra_referencia.py` e `04_estimativas_olofsson.py`. Estratos do mapa: trigo (p ≥ T), borda (não trigo com p ≥ 30 ou a até 20 m do trigo), não trigo dentro da máscara, fora da máscara. Tamanho pela eq. 13 de Olofsson et al. (2014), com SE alvo de 0,01 na acurácia global e mínimos por estrato (150, 100, 100, 50). Sobreamostra de 1.000 pontos por estrato a 30 m, da qual se sorteiam os n_h. Estimadores de Stehman (2014), porque os estratos não coincidem com as classes do mapa; o código reproduz o exemplo de Olofsson et al. (2014): 235.086 ± 68.418 ha, UA 0,88 ± 0,07, PA 0,75 ± 0,21.

**Nível da referência (decisão):** a interpretação visual não separa trigo, cevada, aveia de grão e triticale. A referência principal é "cereal de inverno colhido" × cobertura × sem inverno × não agrícola (`08_validacao/protocolo_interpretacao.md`). A separação entre os cereais vem da validação por blocos com as glebas e, como complemento, da gleba do SICOR que contém o ponto (guardada na chave e cega para o intérprete). Ferramenta de interpretação: `10_app/interpretacao.js`.

### Retroação com Landsat (2000–2016)

`08_mapa_piloto.py --sensor landsat`: XGBoost binário com as glebas e o fundo de 2016–2025 na série Landsat (41.887 amostras, 9.104 de trigo), saída `p_trigo_ls_<ano>_<bloco>` a 30 m; em 2012 só o L7. Correção em `02_analise_series_piloto.metricas`: datas de plantio do SICOR com ano < 1900 (digitação, ex.: 0001, em 2016–2017) passam a faltantes. Antes da série, piloto nos blocos 98_164 e 101_169 em 2019 contra as glebas (`09_avaliar_piloto.py --versao ls`).

### App no GEE

`10_app/01_preparar_assets.py` (coleção `TRIGO/app/mapas_trigo` com os blocos do produto de cada safra e tabela `TRIGO/app/municipios` com área mapeada e PAM por safra) e `10_app/app_trigo.js`: mapa de trigo, probabilidade e datas de emergência, pico e maturação por safra; clique mostra o pixel e a série do município (mapa × PAM); série por UF e destaques. Para publicar: assets legíveis pelo app (compartilhamento público) e publicação pelo Code Editor.

### Assets movidos para projects/fcoliveira (2026-11-29)

Toda a pasta `TRIGO` (1.084 imagens e tabelas, 7 contêineres) foi movida de `projects/mapbiomas-brazil/assets/TRIGO` para `projects/fcoliveira/assets/TRIGO` com `scripts/mover_trigo.py`: cópia com as propriedades, conferência asset a asset (contagem, bandas, tamanho e número de feições) e só depois a remoção da origem. O processamento continua no projeto `mapbiomas-brazil` (`ee.Initialize`). As tarefas ativas foram canceladas antes da cópia e relançadas com o novo caminho: série 2017–2025, piloto do Landsat, amostra de referência de 2019 e tabela do app. O compartilhamento público dos assets do app precisa ser refeito no novo caminho.

### Série longa 1985–2025 com Landsat (2026-11-29)

- **Piloto por pixel do Landsat** (2019, blocos 98_164 e 101_169, 3.220 glebas, dobras fora do treino): F1 0,952 (P 0,965, R 0,940), igual ao Sentinel-2 só óptico (0,952), com ~8 min por bloco (S2: ~20 min). Ponto fraco: 73% das 22 glebas de aveia saem como trigo (S2: 41%).
- **Arquivo Landsat de inverno** (cenas mai–nov com nuvem < 60% sobre PR/RS/SC): 1985–1998 só o L5 (167 a 441 cenas; 1998 é o pior ano); 1999–2011 L5 + L7 (508 a 1.020); 2012 só o L7 (519); 2013–2025 duas a três plataformas (894 a 1.545).
- **Decisões:** série Landsat de 1985 a 2025 a 30 m com um único modelo (produto da série longa; a sobreposição com o Sentinel em 2017–2025 mede a concordância entre produtos). Nas safras com uma só plataforma (≤ 1998 e 2012), o modelo é treinado com as séries só do L8 das glebas (41.617 amostras), para igualar a densidade da série. Máscara do MapBiomas restrita a 1985–2024. Limiar do Landsat calibrado em 2019 × PAM, como os demais.
- **PAM de 1985–1999** baixada (`01_download_pam.py --inicio 1985 --fim 2025`; o script grava o período pedido no mesmo arquivo, por isso o arquivo bruto foi remontado de 1985 a 2025 a partir do cache JSON). O painel `painel_trigo.parquet` (2000–2025) e o domínio não mudaram. Em 1985–1987 só existe a área colhida. O domínio S1 cobre 100% da área de trigo de PR, RS e SC em todos os anos de 1985 a 2025; a Região Sul concentra de 82% a 96% da área nacional (de 14% a 18% fora do Sul nos anos 1980).
- **Orquestração:** `scripts/lancar_serie_mapas.sh` com `ano:ls` (log `lancar_serie_landsat.log`, em paralelo com a série Sentinel) e `scripts/pos_safra.py` (log `pos_safra.log`), que a cada hora exporta a área municipal das safras prontas, calibra os limiares em 2019 (`limiares.json`) e atualiza a coleção e a tabela do app. A tabela é exportada como `municipios_novo` e só substitui a anterior quando fica pronta.
- **Pendente para a validação antes de 2000:** compatibilizar os municípios da PAM (municípios criados depois de 1985) por áreas mínimas comparáveis ou microrregião antes de comparar a área.

### Desenho do artigo com a série longa (2026-11-29)

**Decisão do usuário:** a série 1985–2025 entra no artigo 1. Eixo: *quatro décadas de trigo no Sul do Brasil mapeadas a partir de registros de crédito rural*. RQ1: os rótulos de 2016–2025 transferem 40 anos para trás? RQ2: o produto é consistente entre sensores e no tempo? RQ3: o que os mapas revelam além da PAM (persistência, deslocamento, rupturas, calendário)?

Testes de confiabilidade da série:
- A, decaimento com a distância temporal: `05_classificacao/13_distancia_temporal.py`; cortes 2018–2024, para trás e para frente, blocos espaciais; regressão do F1 na distância e no nº de safras de treino.
- B, TM × ETM+ no mesmo ano: `08_mapa_piloto.py --so-plataforma LT05|LE07 --n-blocos 40` em 2001, 2005 e 2009 (versões `ls-lt05` e `ls-le07`; treino só L8, de uma plataforma).
- C, Landsat × Sentinel em 2017–2025.
- D, PAM nas 41 safras com limiar fixo, agregando os municípios por região geográfica imediata.
- E, amostra probabilística em 2019, 2005 e 1995; a de 2019 avalia também o mapa Landsat (estimador de Stehman).

Resultados a explorar: trajetória e ruptura dos anos 1990, frequência de trigo por pixel em 41 anos, tendência e quebras por município, deslocamento do centro de gravidade, emergência por década (variação dentro da janela climatológica), safras de choque e relação com importação e preço.

**Resultado do teste A** (`distancia_temporal_landsat.csv`): com a safra de teste fixa, afastar o treino de 1 para 5 anos custa de 0,01 a 0,03 de F1 (2017: 0,79 → 0,76; 2019: 0,78 → 0,76). A queda maior aparece só com 2 safras de treino (2017: 0,73). O efeito da safra domina (0,56 a 0,79; 2016 sempre a pior, com 57 glebas de trigo; 2021–2023 ≈ 0,66). A inclinação "F1 por ano de distância" troca de sinal conforme o subconjunto (−0,033 a +0,014), portanto não há decaimento robusto até 8 anos. Conclusão: a retroação é apoiada no intervalo testado, mas a confiança em 1985–2000 depende da PAM (teste D) e das amostras de 1995 e 2005 (teste E). O mapa de produção mantém o treino com todas as safras (2016–2025).

**Scripts dos testes B e D (2026-11-29).**
- B: `08_validacao/05_teste_b_plataformas.py`. Nos blocos com os dois mapas, compara a área de L5 e de L7, a da interseção (Dice) nos limiares 40–70 e a correlação das probabilidades. Saída `teste_b_plataformas.csv`. Roda sozinho quando as 240 tarefas terminam.
- D: `08_validacao/06_serie_pam.py`, com limiar fixo de `limiares.json`, níveis município, RGI e UF. Saídas `serie_pam_metricas.csv` e `serie_pam_uf.csv`. O `pos_safra` o refaz a cada área nova. Em 2019 (s2r 74), o R² sobe de 0,84 por município para 0,93 por RGI.
- `01_area_pam.py` passa a ler a PAM bruta 1985–2025 (`pam_trigo()`: área plantada, ou colhida em 1985–87; igual ao painel a partir de 2000), aceita `--versao ls` e pagina a listagem dos blocos.

**Retomada após desligar o PC (2026-11-29).** `scripts/retomar.sh` (atalho `retomar` no shell) reinicia os lançadores e o `pos_safra` só se não estiverem rodando. O lançador agora espera as tarefas da safra que já estão na fila antes de reenviar, e a espera da amostra de 2019 e a do teste B passaram para o `pos_safra` (uma vez cada, pelo arquivo de saída). As ordens das séries ficam em `lancar_serie.anos` e `lancar_serie_landsat.anos`. O `caffeinate` impede o Mac de dormir enquanto o `pos_safra` roda.

**Processamento movido para a nuvem (2026-11-30).** A VM `trigo-vigia` (projeto GCP `trigo-mask`, e2-micro gratuita, us-central1-a, Debian 12) roda os lançadores e o `pos_safra`, com `cron` no boot e a cada hora (`scripts/nuvem/preparar_vm.sh`). O código e os dados foram copiados via `gs://trigo-mask-transfer`, sem o SICOR bruto. A VM usa a credencial do GEE do usuário e o projeto mapbiomas-brazil. No Mac, `scripts/.na_nuvem` faz o `retomar` só mostrar o estado da VM; para voltar ao Mac, apagar esse arquivo.
- A tabela de treino levava 56 min na VM. Agora fica em cache por safra (`series/<ano>_S1/cache_{s2,landsat_todos,landsat_LC08}.parquet`). Ao mudar rótulos ou variáveis, apagar os caches.
- Robustez: o `pos_safra` sobrevive a erros de rede. As consultas do lançador repetem até o GEE responder, para que uma queda de rede não leve a reenviar uma safra inteira.
- Ambiente da VM: Python 3.11, ee 1.4.3, xgboost 2.1.1, sklearn 1.4.2, pandas 2.2.1, numpy 1.26.4, pyarrow 17, matplotlib 3.9.2.

**Cota de assets e fim da cópia dos mapas para o app (2026-12-19).** A cota de assets de `projects/fcoliveira` (250 GiB) estourou, e 155 exportações dos blocos de 2024 (s2) falharam com "Exceeded quota for total asset size". Ocupavam o espaço os blocos originais em `TRIGO/mapa_<ano>` (~100 GiB), as cópias desses blocos na coleção `TRIGO/app/mapas_trigo` (2.240 imagens, ~92 GiB) e outros assets do usuário (~60 GiB). A cópia não tinha função além de reunir os blocos numa coleção. Por isso, com a aprovação do usuário, a coleção foi apagada (uso: 250 → 158 GiB). O `app_trigo.js` passou a montar a coleção de cada safra a partir da pasta `mapa_<ano>`, com `ee.data.listAssets`. O `01_preparar_assets.py` deixou de copiar blocos: agora só grava no `app_trigo.js` o produto de cada safra (`PRODUTO`) e os limiares calibrados (`LIMIAR`). Para publicar o app, as pastas `mapa_<ano>` (e não mais a coleção) precisarão ser legíveis pelo app. A série Landsat 1985–2016 em 30 m cabe no espaço restante (~92 GiB), mas convém acompanhar o uso com `ee.data.getAssetRootQuota`.

**Série Sentinel concluída e Landsat retomado (2026-12-20).** As nove safras Sentinel 2017–2025 estão completas (265/265 blocos cada; 2019 com s2r e s2). Área × PAM por município (`serie_pam_metricas.csv`): razão total de 0,62 (2018) a 1,11 (2020) e R² de 0,71 a 0,85. A razão fica abaixo de 0,8 em 2017, 2018, 2022 e 2024, o que indica subestimação fora da safra de calibração. Com isso, a pausa do Landsat (2026-12-01) perdeu o motivo e foi desfeita (apagado `landsat.pausado`). Cota medida antes de retomar: um bloco Landsat ocupa ~0,0055 GiB, ou seja, ~1,5 GiB por safra e ~60 GiB para 1985–2025, contra 85 GiB livres (uso 165 de 250 GiB). O lançador reenviou os 155 blocos que faltavam de ls 2019.

**Diagnóstico da subestimação (2026-12-20).** Script `08_validacao/07_diagnostico_subestimacao.py`, saídas `diagnostico_subestimacao.csv` e `diagnostico_subestimacao_uf.csv`. Pergunta: por que a área mapeada fica abaixo da PAM em 2017, 2018, 2022, 2024 e 2025.
- **2017–2018: falta de dados.** A coleção `COPERNICUS/S2_SR_HARMONIZED` tem de 5 a 20 cenas entre maio e novembro em Cascavel, Ponta Grossa e Cruz Alta, contra 82–86 cenas da L1C. A partir de 2019 as duas coleções têm o mesmo número de cenas. Antes de dez./2018 a ESA não processava o nível L2A para todo o globo. Com compósitos ralos, o limiar que igualaria a área à da PAM cai para 53 (2017) e 44 (2018), contra 74. A omissão é maior no PR (razão 0,64 e 0,55). Decisão: no artigo, o produto Sentinel fica em 2019–2025, e 2017–2018 entram como limitação documentada. Para essas safras, o mapa vem do Landsat (30 m): `lancar_serie_landsat.anos` foi reordenado para 2019 → 2017 → 2018 → 2023 → 2016…1985 → demais. Alternativa descartada por ora: refazer 2017–2018 com a L1C (TOA), o que exigiria treinar outro modelo, porque o atual foi treinado com reflectância de superfície.
- **2022–2024 (só óptico): deriva moderada do limiar.** O limiar igualador fica entre 73 e 79, contra 84 calibrado em 2019. A área do modelo só óptico é muito sensível ao limiar: baixar o limiar de 84 para 60 aumenta a área em 50% a 67%, contra ~20% no modelo com radar.
- **2025 (s2r): razão 0,80, limiar igualador 58.** Primeira safra com Sentinel-1C e S2C. A causa ainda não foi isolada.
- **Perdas de lavoura não explicam a subestimação:** na PAM, a área colhida é praticamente igual à plantada (perda < 1% em quase todas as UFs e safras), portanto a PAM não registra frustrações de safra.
- **Padrão espacial estrutural:** em todas as safras, a razão nos municípios com PAM ≥ 10 mil ha (0,56–0,94) é menor que nos demais (0,65–1,20). O mapa omite trigo nos polos produtores e superestima nos municípios com pouco trigo, sobretudo em SC (razão de 1,15 a 1,56 nas safras com radar), o que é coerente com os falsos positivos já analisados em `02_falsos_positivos.py`. É a regressão à média típica de mapas por limiar, e as estimativas por amostra (Olofsson) devem corrigir isso na área.

**Interpretação da amostra de referência de 2019 feita pela IA (2026-12-20).** O primeiro intérprete foi um modelo de linguagem multimodal (campo `interprete` = "IA"), seguindo o protocolo e sem ver o estrato, a probabilidade nem o SICOR. A interpretação usou painéis gerados por `08_validacao/08_paineis_interpretacao.py`: série do NDVI (S2 SR + Cloud Score+), série do VH e compósitos mensais de mai a nov em cor verdadeira e falsa cor, numa janela de 640 m (`paineis_s2r_2019/`, `series_s2r_2019.parquet`). Rótulos com notas em `ref_s2r_2019_interpretacao_ia.csv`, copiados para `ref_s2r_2019_interpretacao.csv`. Contagem: 241 cereal_colhido, 125 nao_agricola, 37 cobertura, 24 sem_inverno, 15 indefinido. Confiança: 79 pontos com 1, 194 com 2 e 169 com 3.
- **Nível trigo** (cereal colhido E gleba de trigo do SICOR no ponto; subconjunto não aleatório, n = 224): área estimada de 1,83 ± 0,34 Mha (PAM: 1,85 Mha; mapa: 1,70 Mha), acurácia do usuário 0,89 ± 0,11, do produtor 0,82 ± 0,13, acurácia global 0,99.
- **Nível cereal (principal), por ora implausível:** acurácia do usuário 0,98 ± 0,02, mas acurácia do produtor 0,28 ± 0,07 e área de cereal colhido de 5,9 ± 1,5 Mha, contra cerca de 2,4 Mha somando trigo, aveia branca, cevada e triticale no domínio. Causa: 14 pontos rotulados como cereal_colhido caíram nos estratos 3 (13 pontos) e 4 (1 ponto). Cada um pesa 0,2–0,3 Mha, quase todos têm p_trigo < 25 e nenhum tem gleba. O mais provável é que sejam aveia de cobertura ou pastejo confundidos com cereal colhido, o limite da interpretação visual já previsto no protocolo. Sensibilidade: só confiança 3 → área 3,0 Mha e acurácia do produtor 0,56.
- **Falha de desenho exposta:** os estratos 3 (19,8 Mha) e 4 (29 Mha) têm 100 e 92 pontos, então cada erro de rótulo neles move a área em 0,2–0,3 Mha. Para o artigo, convém aumentar a amostra do estrato 3 (≥ 300 pontos), ou subdividi-lo pela probabilidade (p 10–29 × p < 10), antes da revisão final.
- **Pendente (segundo intérprete humano):** `ref_s2r_2019_revisao.csv` reúne 128 pontos, todos sem o estrato: os 44 iniciais (controle de qualidade de 10% para o kappa), os 79 com confiança 1 e os 14 cereais fora do estrato de trigo, misturados aos demais para não revelar o estrato. As divergências serão resolvidas em consenso antes das estimativas finais. No artigo, declarar que o intérprete 1 foi um modelo de IA e reportar a concordância com o intérprete humano.

**Regra fenológica calibrada nas glebas do SICOR para a referência (2026-12-20).** Scripts `08_validacao/09_series_pontos_regra.py` (séries por ponto, iguais às dos painéis, para 4.225 glebas de 2019, 2.400 pontos de fundo e 442 pontos da amostra) e `10_regra_referencia.py` (métricas fenológicas e árvore de profundidade 3, validada em blocos de 50 km). Saídas `regra_2019_*.parquet/csv/txt` e `ref_s2r_2019_regra.csv`.
- Fora do ajuste: o pousio do MapBiomas, que mostra ciclo de inverno no ponto (rótulo não confiável; a regra o chama de cereal em 49% dos casos), e a canola, igual aos cereais no NDVI (a regra a chama de cereal em 96% dos casos; área pequena, declarada).
- Regra: cereal se a amplitude desde a emergência é > 0,44, o pico vem até ~9/out e a queda ocorre depois de ~27/jul. Validação por blocos: acerto 0,87, kappa 0,74, F1 0,89; sensibilidade 0,85 no trigo, 0,93 na cevada e 0,75 na aveia; especificidade 0,90 no milho safrinha, 0,79 nas hortaliças irrigadas e ~1,0 em pastagem, campo e floresta.
- Concordância com a interpretação visual (IA) nos 442 pontos: 0,90 (kappa 0,80).
- **A cobertura não é desprezível na amostra:** a regra (e a IA) acha ciclo de inverno do tipo cereal em 22 dos 100 pontos do estrato 3. Com a regra como referência, a área de "cereal" fica em 7,8 ± 1,8 Mha, contra 2,38 Mha de cereais de grão na PAM (trigo 1,85, aveia 0,40, cevada 0,11, triticale e centeio 0,02). A diferença, ~5 Mha, é compatível com aveia preta e azevém de cobertura no sistema de plantio direto. Ignorar a cobertura derruba a acurácia do produtor para ~0,2. O teste da velocidade da queda do NDVI (maturação gradual × dessecação) não separou as classes, porque a revisita útil do S2 com nuvens dá resolução de 15–25 dias.
- Conclusão: as imagens (regra ou olho) separam bem "trigo mapeado × ciclo sem cereal" nos estratos 1 e 2 (comissão), mas não separam cereal de grão de cobertura nos estratos 3 e 4 (omissão e área). Opções em decisão com o usuário.

**Validação do artigo reorganizada: caminho A (2026-12-20, aprovado pelo usuário).** Desenho em `08_validacao/desenho_validacao_artigo.md`; script único `08_validacao/11_validacao_artigo.py` (tabelas `artigo_T1..T4`).
- A comissão vem da amostra probabilística (estrato 1), com a regra do SICOR como referência e a interpretação visual como segunda opinião; os 15 pontos divergentes vão para a adjudicação humana. A outros cereais mapeados como trigo cabem 5,7% da área mapeada (taxa fora da dobra × PAM).
- A omissão e a confusão entre culturas vêm das glebas do SICOR fora da dobra espacial; a área, da PAM.
- A amostra não estima omissão nem área, porque as imagens não separam cereal de grão de cobertura (~5,4 Mha de diferença), o que é apresentado como achado.
- A canola fica declarada como desconsiderada. O uso de IA na interpretação inicial é declarado.

**Adjudicação humana concluída (2026-12-20).** O usuário (agrônomo) decidiu os 15 pontos do estrato 1 em que a regra e a interpretação visual divergiam (`ref_s2r_2019_adjudicacao.csv`): 12 cereal, 2 não cereal (0220, região de arroz; 0336, outra cultura) e 1 indefinido (0372). A maioria das divergências vinha de pontos com subida do NDVI desde a emergência de 0,34–0,43, logo abaixo do limiar da regra (0,44), em talhões que não estavam em solo nu antes do plantio. Resultado final (T1): acurácia do usuário para cereal de inverno colhido de 0,987 (147/149; IC 95% exato de Clopper-Pearson 0,952–0,998). Descontados os outros cereais mapeados como trigo (5,7% da área), a acurácia do usuário do trigo fica em ~0,93 (0,90–0,94). O `11_validacao_artigo.py` deixou de regravar a lista de adjudicação quando o arquivo de decisões existe.

**2025 e Landsat (2026-12-20).** O usuário decidiu esperar a série Landsat para 2017–2018 antes de fechar o artigo. A subestimação de 2025 (razão 0,80) não será corrigida: ela entra na Discussão com as causas possíveis (rascunho em `artigo/notas_discussao.md`). Evidências: o calendário declarado no SICOR é normal; o NDVI das glebas de trigo ficou mais baixo em jul e mais alto em out (fenologia lenta frente à janela climatológica); a revocação fora da dobra caiu para 0,815 (com radar) e 0,47 (só óptico); o radar passou do S1B para o S1C, com passagens ascendentes; houve três S2; o limiar que igualaria a área à da PAM é 58; a queda ocorre nas três UFs.

**Escopo final: um único artigo (2026-12-20, decisão do usuário).** O projeto tem um só artigo: domínio S1 (PR, RS, SC), safras 2017–2025, com Sentinel-2 e Sentinel-1 e o Landsat só como ponte em 2017–2018 e comparação em 2019 (`artigo/escopo.md`). Foram apagados os itens de outras ideias:
- arquivos: `planejamento.md` (proposta nacional; recuperável no git), `05_classificacao/02_teste_centragem_safra.py`, `04_transferencia_sensores.py`, `13_distancia_temporal.py` (teste A), `08_validacao/05_teste_b_plataformas.py` (teste B) e as saídas deles;
- pastas e figuras: `06_retroacao/`, `07_fenologia/` e as figuras de escopo nacional, SP e MG (fig02 a fig05, fig08, `etapa1_anomalias_estrato`).
- execução: a série Landsat ficou restrita a 2017–2019 (`lancar_serie_landsat.anos` = 2017, 2018), e o `pos_safra` deixou de fazer o teste B e o Landsat 1985–2016.
- O registro acima é mantido como histórico.

**Análises complementares para o artigo (2026-12-20)**, a partir da revisão simulada (`artigo/revisao_simulada/`):
- **Recalibração anual do limiar pelo SICOR** (`12_recalibracao_anual.py`): o limiar de cada safra é o que dá, nas glebas da própria safra fora da dobra, a mesma revocação de 2019. Sem usar a PAM, o desvio mediano da área cai de 20,5% para 6,0% (razão 0,92–1,07), com mais aveia e cevada mapeadas como trigo.
- **Omissão em todas as glebas declaradas** (`13_omissao_glebas.py`):
  - revocação de 0,75 (todas) a 0,87 (coerentes) em 2019;
  - 59–63% das glebas de 2017–2018 não são coerentes (dados escassos);
  - o tamanho do talhão pesa pouco;
  - IC de Wilson na T2 (`artigo_T2_oof_ic.csv`).
- **Clima** (`14_clima_safras.py`, ERA5-Land): 2025 foi o inverno mais frio da série nas lavouras (−1,1 a −1,2 °C jun–out; −170 a −185 graus-dia) e chuvoso no RS e em SC, o que sustenta a causa "ciclo lento". A emergência de 2025 não é atípica.
- **PAM × Conab** (`15_conab.py`): diferem 1–3% no Sul, logo a referência não explica a deriva.
- **Censo 2017** (`16_censo_cobertura.py`): a cobertura de ~5,4 Mha equivale a 45% dos 11,9 Mha em plantio direto.
- **Importância das variáveis** (`05_classificacao/14_importancia_variaveis.py`): `delta_NDVI` é a de maior ganho, a mesma métrica da regra de referência (dependência a declarar); o radar soma 33% do ganho no modelo com radar.
- **Correções:**
  - a troca do radar não é causa principal em 2025: com radar a revocação cai pouco, só óptico cai para 0,47;
  - a conta de coerência UA/r × razão de área não fecha com a revocação fora da dobra (implica r ≈ 0,93 > 0,87). Explicações: validação em blocos pessimista para o mapa final, ou UA do trigo menor.
- Rascunho da Discussão em `artigo/notas_discussao.md`.
- Assets GEE `mapa_2001`, `mapa_2005` e `mapa_2009` (240 imagens do teste B) apagados com a aprovação do usuário; cota: 164,6/250 GiB.

**Figuras do artigo (2026-12-20).** `09_figuras/figuras_artigo.py` e `figura03_mapa.py` geram em `09_figuras/artigo/` as nove figuras do texto e uma suplementar, em inglês (RSASE), só PNG a 300 dpi (pedido do usuário). Paleta validada da fase anterior. Lista no `09_figuras/README.md`. As figuras do RF por gleba (fig06–fig16 da raiz) ficam como material de desenvolvimento ou suplementar. O fluxograma antigo (fig01, em português e com o escopo nacional) foi apagado. Falta incluir o Landsat de 2017–2018 nas fig05b e fig06.

**Revista e manuscrito (2026-12-21, decisão do usuário).** A revista-alvo passou a ser a Environmental Monitoring and Assessment (Springer). O manuscrito está em `artigo/manuscrito/` (classe `sn-jnl`, referências em APA; `latexmk -pdf main.tex`), com a estrutura, as legendas das figuras e as declarações exigidas. As figuras foram refeitas para a Springer (84 e 174 mm, Arial). Os mapas ganharam graticulado, seta do norte, escala gráfica, países vizinhos e mapa de localização (`09_figuras/cartografia.py`), além de uma rampa sequencial própria para a área de trigo e de uma divergente centrada em 1 para a razão mapa/PAM. A nova fig10 mostra a fração da área municipal mapeada como trigo nas nove safras (limiar anual). A fig03 passou a usar células de 1 km. As figuras da fase de desenvolvimento foram para `09_figuras/desenvolvimento/`, e o mapa do escopo antigo (com SP e MG) foi retirado.

**Landsat como ponte em 2017–2018 (2026-12-22).** As safras Landsat 2017, 2018 e 2019 (30 m, modelo LS com 42 variáveis, treino em 2016–2025 com 41.887 amostras e 9.104 de trigo, limiar fixo 85 calibrado em 2019) estão completas. Com o limiar fixo, a razão mapa/PAM foi 0,83 (2017), 0,89 (2018) e 1,04 (2019), contra 0,72 e 0,62 do Sentinel no limiar fixo; o R² municipal foi 0,75 nas três. Isso confirma a escassez do S2 SR como causa da deriva de 2017–2018, mas o limiar anual do Sentinel fica mais perto da PAM (0,94 e 1,06), então o produto principal continua sendo o Sentinel. O Landsat não tem probabilidades fora da dobra no SICOR, por isso fica só com o limiar fixo. Concordância Sentinel × Landsat na grade de 30 m (`08_validacao/17_sentinel_landsat.py`, saída `sentinel_landsat.csv`): Dice 0,62 em 2019 (PR 0,72), 0,48 em 2017 e 0,41 em 2018; R² entre as áreas municipais 0,86, 0,81 e 0,65. O PR fica subestimado em 2017 pelos dois sensores (Landsat 0,66). As fig05b e fig06 mostram o Landsat; o manuscrito (Métodos, Resultados, Tabela 2, Limitações, Conclusões e resumo), a cover letter e o zip do Overleaf foram atualizados. Referência nova: crawford2023 (Landsat Coleção 2), conferida no Crossref.
- Blocos Landsat `p_trigo_ls_*` de 2017–2019 (795) tornados públicos com a aprovação do usuário (2026-12-22) e citados na Data availability.
- App do GEE (2026-12-22): interface traduzida para o inglês e textos alinhados ao artigo (2017–2025); mapa e tabela municipal passam a usar o limiar anual de cada safra (recalibracao_anual.csv), gravado por 10_app/01_preparar_assets.py. Tabela TRIGO/app/municipios refeita e mantida pública. Falta o usuário publicar o app no Code Editor.
