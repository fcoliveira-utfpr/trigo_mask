# Escopo do artigo (único produto do projeto)

Decisão de 2026-12-20: o projeto tem um só artigo. O que era de outras ideias foi apagado: escopo nacional, SP e MG, Cerrado, série Landsat 1985–2016, retroação, testes A e B da série longa, transferência entre sensores, estresse (H4/E7), TWDTW, produtividade. O histórico das decisões continua em `docs/decisoes.md`.

**Revista-alvo:** Environmental Monitoring and Assessment (Springer). Modelo LaTeX `sn-jnl` com referências em APA, em `artigo/manuscrito/`. Regras da revista: resumo de 150–250 palavras, 4–6 palavras-chave, Conclusões em seção própria, declarações (financiamento, conflitos, dados e código, uso de IA). Figuras: 84 mm (uma coluna) ou 174 mm (duas), fonte Arial.

**Pergunta:** registros de crédito rural (SICOR) bastam para mapear o trigo todo ano no Sul do Brasil, e o que limita esse mapa?

**Recorte:**
- domínio S1 (PR, RS, SC; 100% da área de trigo dos três estados);
- safras 2017–2025;
- Sentinel-2 SR + Cloud Score+, com Sentinel-1 nas safras com radar (2017–2021 e 2025), a 10 m;
- Landsat (30 m) só como ponte em 2017–2018, onde o S2 SR é escasso, e como comparação em 2019.

## Método (scripts)

| Etapa | Scripts |
|---|---|
| PAM e domínio | `00_pam_sidra/` |
| Curadoria das glebas do SICOR | `01_sicor_glebas/` |
| Séries, compósitos por fase e variáveis | `02_gee_compositos/` |
| Separabilidade por fase (J-M) e seleção (suplementar) | `03_separabilidade/`, `04_selecao/` |
| Classificador (XGBoost binário por pixel), calibração e limiar, mapas | `05_classificacao/` (01, 05–11, 14) |
| Validação | `08_validacao/` (ver `desenho_validacao_artigo.md`) |
| Figuras | `09_figuras/` |
| App de visualização | `10_app/` |

## Resultados e onde estão

| Resultado | Fonte |
|---|---|
| T1: comissão (acurácia do usuário) pela amostra probabilística de 2019 | `11_validacao_artigo.py` → `artigo_T1_comissao.csv` |
| T2: omissão e confusão por classe, fora da dobra, com IC de Wilson | `11_validacao_artigo.py`, `13_omissao_glebas.py` → `artigo_T2_oof_ic.csv`, `omissao_glebas_*.csv` |
| T3: área × PAM por município, RGI e UF | `06_serie_pam.py`, `11_validacao_artigo.py` → `artigo_T3_pam.csv` |
| T4: ciclo de inverno × cereais de grão (cobertura) | `11_validacao_artigo.py`, `16_censo_cobertura.py` |
| Recalibração anual do limiar pelo SICOR (sem a PAM) | `12_recalibracao_anual.py` → `recalibracao_anual*.csv` |
| Clima das safras (ERA5-Land) | `14_clima_safras.py` → `clima_safras*.csv` |
| Referência de área: PAM × Conab | `15_conab.py` → `conab_pam_mapa_uf.csv` |
| Importância das variáveis do modelo final | `05_classificacao/14_importancia_variaveis.py` |
| Sentinel × Landsat em 2019 | pendente: limiar do Landsat calibrado pelo `pos_safra` |
| Diagnóstico da subestimação | `07_diagnostico_subestimacao.py` |

As notas para a Discussão ficam em `notas_discussao.md`.
