# Figuras

## Figuras do artigo (`artigo/`, em inglês, PNG 300 dpi)

Normas da Springer (Environmental Monitoring and Assessment): 84 mm (uma coluna) ou 174 mm (duas colunas), fonte Arial. Os mapas usam os elementos de `cartografia.py`: graticulado em graus, seta do norte, escala gráfica, países vizinhos (Natural Earth) e mapa de localização.

Geradas por `figuras_artigo.py` (sem GEE) e `figura03_mapa.py` (lê os mapas no GEE; cache em `artigo/cache_fig03.npz`):

```bash
python 09_figuras/figuras_artigo.py          # todas, ou por prefixo: fig04 fig05
python 09_figuras/figura03_mapa.py [--refazer]
```

| Figura | Conteúdo | Dados |
|---|---|---|
| `fig01_study_area` | Domínio (PR, SC, RS): área média de trigo da PAM 2017–2025 por município, glebas de trigo do SICOR de 2019 e mapa de localização | PAM, SICOR |
| `fig02_workflow` | Entradas → mapeamento → validação, com os dois limiares (fixo e anual) | — |
| `fig03_map_2019` | Fração de trigo em células de 1 km (2019) e zooms a 10 m sobre o Sentinel-2 em falsa cor | GEE |
| `fig04_accuracy` | (a) acurácia do usuário por referência (IC exato); (b) revocação por safra (glebas coerentes, limiar fixo e anual; todas as declaradas); (c) outras classes mapeadas como trigo | T1, `13_omissao_glebas`, T2 |
| `fig05_area_vs_pam` | (a) área municipal × PAM em 2019; (b) razão mapa/PAM por safra, limiar fixo × anual, faixa Conab/PAM; (c) razão municipal em 2019 (viés espacial) | T3, `12_recalibracao_anual`, `15_conab` |
| `fig06_area_by_state` | Área por UF e no Sul, 2017–2025: PAM, Conab, mapa (limiar fixo e anual) | idem |
| `fig07_2025_drivers` | (a) anomalia de temperatura jun–out; (b) NDVI mediano das glebas de trigo, 2019–2025; (c) revocação só óptica × com radar | `14_clima_safras`, séries, T2 |
| `fig08_winter_cover` | Cereais de grão (PAM) × ciclos de inverno do tipo cereal (amostra) × plantio direto (Censo 2017) | T4, `16_censo_cobertura` |
| `fig09_feature_importance` | Ganho do XGBoost por índice e fase, e das métricas fenológicas | `14_importancia_variaveis` |
| `fig10_wheat_share_2017_2025` | Fração da área municipal mapeada como trigo nas nove safras (limiar anual), com o total, a razão mapa/PAM, os sensores e o limiar de cada safra | mapas, `12_recalibracao_anual` |
| `figS1_recall_field_size` | Revocação por tamanho do talhão (suplementar) | `13_omissao_glebas` |

Pendente: incluir o Landsat de 2017–2018 na fig06 e na fig05b quando a série terminar.

## Figuras da fase de desenvolvimento (`desenvolvimento/`, em português)

Geradas por `gerar_figuras.py`, que também guarda a paleta e as malhas do IBGE usadas pelas figuras do artigo. São do RF por gleba (antes do modelo final) e servem de material suplementar (separabilidade J-M, acumulação de fases, transferência entre safras, radar por safra).

| Figura | O que mostra | Para que serve |
|---|---|---|
| `fig07_glebas_sicor_cobertura` | Glebas de trigo aptas por ano e UF; área das glebas / PAM por UF e ano | Etapa (ii): rótulos concentrados no Sul |
| `fig09_curvas_classe_<ano>` | Assinaturas medianas por classe (óptico e radar) | Etapas (iii–iv) |
| `fig10_heatmap_jm_<ano>` | J-M trigo × classe por fase (óptico, radar, ambos) | Etapa (v), H2 |
| `fig11_rf_fases_map_<ano>` | F1 por fase isolada e acumulação progressiva (MAP) | Etapa (vi), E1, E2 |
| `fig12_matriz_confusao_<ano>` | Matriz de confusão do RF por gleba | E9 (cevada, aveia) |
| `fig13_cobertura_sentinel1` | Aquisições Sentinel-1 por safra (mapas e mediana nas glebas) | Lacuna de 2022–2024 |
| `fig14_transferencia_temporal` | F1 dentro da safra × treino nas demais safras (leave-one-year-out, 2017–2025; emergência × calendário) | E5, H3 |
| `fig15_validacao_datas_fenologicas` | Emergência e colheita detectadas × datas previstas no SICOR, por safra (boxplots) | Etapa (ix) |
| `fig16_radar_por_safra` | F1 do trigo por safra: óptico, óptico + radar e só radar | E1, lacuna 2022–2024 |

Paleta validada para daltonismo (validador CVD); cores fixas por entidade: PR azul, RS laranja, SC verde-água. Nos mapas do artigo, a área de trigo usa uma rampa sequencial creme → marrom (do claro ao escuro), e a razão mapa/PAM, uma divergente azul ↔ cinza ↔ laranja centrada em 1, com classes simétricas em escala logarítmica. `fig20_mapa_piloto.py` gera as figuras do mapa piloto de 2019 em `docs/figuras/`.
