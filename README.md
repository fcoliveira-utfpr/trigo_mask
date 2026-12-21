# trigo_mask — mapas anuais do trigo no Sul do Brasil (2017–2025)

> **Annual 10-m wheat maps for Paraná, Santa Catarina and Rio Grande do Sul (2017–2025), trained on field polygons
> declared in Brazil's rural credit system (SICOR) and Sentinel-2/Sentinel-1 time series, with design-based accuracy
> assessment and an annual threshold recalibrated without official statistics.**
> Code and manuscript of the paper submitted to *Environmental Monitoring and Assessment* (Springer).

Este repositório reúne o código, as figuras e o manuscrito de um único artigo. A pergunta do artigo é a seguinte:
**os registros de crédito rural (SICOR) bastam para mapear o trigo todo ano no Sul do Brasil, e o que limita esse
mapa?**

<p align="center">
  <img src="09_figuras/artigo/fig10_wheat_share_2017_2025.png" width="720"
       alt="Fração da área municipal mapeada como trigo, 2017–2025">
</p>

## Principais resultados

| Pergunta | Resultado | Fonte |
|---|---|---|
| Comissão (o que o mapa chama de trigo é trigo?) | Acurácia do usuário de 0,987 para cereal de inverno colhido (IC 95% exato 0,952–0,998), estimada numa amostra probabilística estratificada de 2019 (n = 442). Para o trigo, o valor é ~0,93 depois de descontar outros cereais | `08_validacao/11_validacao_artigo.py` |
| Omissão (o trigo declarado aparece no mapa?) | A revocação fora da dobra espacial, nas glebas coerentes do SICOR, ficou entre 0,81 e 0,88 nas safras com radar (2018: 0,72) | `08_validacao/13_omissao_glebas.py` |
| Confusão entre culturas | O que mais se confunde com o trigo são triticale, aveia e cevada (10–26% das glebas mapeadas como trigo). Milho safrinha, canola e vegetação natural ficam abaixo de 2% | `artigo_T2_oof_ic.csv` |
| Área × estatística oficial | No município, o R² foi de 0,84 em 2019. Com o limiar recalibrado a cada safra só com o SICOR, a razão mapa/PAM no domínio fica entre 0,92 e 1,07 (desvio mediano de 6%, contra 21% com o limiar fixo) | `08_validacao/12_recalibracao_anual.py` |
| Deriva entre safras | 2025 teve o inverno mais frio da série (−1,1 a −1,2 °C em jun–out). A perda de sinal veio do óptico, não do radar. A PAM e a Conab concordam entre si (0,98–1,03) | `08_validacao/14_clima_safras.py`, `15_conab.py` |
| Cobertura de inverno | Os ciclos de inverno do tipo cereal somam ~5,4 Mha a mais que os cereais de grão (45% do plantio direto no Censo 2017). Por isso a amostra não estima área nem omissão | `08_validacao/16_censo_cobertura.py` |

## Método em uma figura

<p align="center">
  <img src="09_figuras/artigo/fig02_workflow.png" width="720" alt="Fluxo do método">
</p>

1. **Rótulos:** as glebas do SICOR (trigo, aveia, cevada, triticale, canola, milho safrinha, culturas irrigadas)
   passam por um filtro de coerência temporal do ciclo de inverno. As classes de fundo vêm do MapBiomas (Coleção 10).
2. **Variáveis:** compósitos do Sentinel-2 SR (com Cloud Score+) e do Sentinel-1 (VV, VH) em seis fases fenológicas,
   alinhadas à janela de semeadura de cada município, e métricas fenológicas (emergência, pico, maturação, amplitude
   do NDVI).
3. **Classificador:** XGBoost binário (trigo × demais) por pixel de 10 m, com validação cruzada em blocos espaciais
   de 50 km e calibração isotônica.
4. **Limiar:** (a) fixo, calibrado contra a PAM de 2019; (b) anual, escolhido para dar a mesma revocação nas glebas
   do SICOR da safra, sem usar a PAM.
5. **Validação:**
   - comissão por amostra probabilística (Olofsson et al., 2014; Stehman, 2014), com referência por regra
     fenológica, interpretação visual e adjudicação por agrônomo;
   - omissão e confusão nas glebas fora da dobra;
   - área contra a PAM e a Conab.

## Estrutura do repositório

| Pasta | Conteúdo |
|---|---|
| [`00_pam_sidra/`](00_pam_sidra) | Download da PAM/IBGE (SIDRA 1612) e da malha municipal; delimitação do domínio |
| [`01_sicor_glebas/`](01_sicor_glebas) | Download do SICOR (Banco Central), seleção das operações, curadoria das glebas e climatologia da semeadura |
| [`02_gee_compositos/`](02_gee_compositos) | Séries por gleba e variáveis por pixel no Google Earth Engine; amostras de fundo do MapBiomas |
| [`03_separabilidade/`](03_separabilidade), [`04_selecao/`](04_selecao) | Separabilidade de Jeffries-Matusita por fase e seleção de fases (material suplementar) |
| [`05_classificacao/`](05_classificacao) | Classificador, conversão do XGBoost para o GEE, mapas por blocos, calibração, limiar e importância das variáveis |
| [`08_validacao/`](08_validacao) | Desenho da validação ([`desenho_validacao_artigo.md`](08_validacao/desenho_validacao_artigo.md)), amostra de referência, estimativas, omissão, área × PAM/Conab, clima e Censo |
| [`09_figuras/`](09_figuras) | Figuras do artigo ([`artigo/`](09_figuras/artigo)) e da fase de desenvolvimento ([`desenvolvimento/`](09_figuras/desenvolvimento)) |
| [`10_app/`](10_app) | Aplicativo do GEE para navegar pelos mapas e painel de interpretação da amostra |
| [`artigo/`](artigo) | Manuscrito LaTeX ([`manuscrito/`](artigo/manuscrito)), escopo e notas da Discussão |
| [`docs/`](docs) | Registro cronológico das decisões ([`decisoes.md`](docs/decisoes.md)) e figuras de diagnóstico das etapas |
| [`scripts/`](scripts) | Orquestração da série de mapas no GEE (lançamento por safra, acompanhamento e retomada) |

Os scripts são numerados na ordem de execução, e cada um traz no cabeçalho o que lê, o que grava e como rodar.

## Como reproduzir

```bash
conda env create -f environment.yml --solver=libmamba
conda activate trigo
earthengine authenticate          # processamento no Google Earth Engine
```

Ordem de execução:

1. **PAM e domínio:** `00_pam_sidra/01…03`.
2. **Glebas do SICOR:** `01_sicor_glebas/01…05`.
3. **Variáveis e amostras no GEE:** `02_gee_compositos/05…07`.
4. **Classificador, calibração e mapas:**
   - `05_classificacao/01`, `06`, `08`, `11` e `14`;
   - a série completa de mapas é lançada por `scripts/lancar_serie_mapas.sh`.
5. **Validação:**
   - `08_validacao/01`, `03`, `09`–`16`;
   - a tabela final do artigo sai de `11_validacao_artigo.py`.
6. **Figuras:** `python 09_figuras/figuras_artigo.py` e `python 09_figuras/figura03_mapa.py`.
7. **Manuscrito:** `cd artigo/manuscrito && latexmk -pdf main.tex`.

### Dados

Os dados brutos e intermediários não ficam no git (`dados/` está no `.gitignore`). As entradas públicas estão nos
[Releases](https://github.com/fcoliveira-utfpr/trigo_mask/releases):

| Tag | Conteúdo |
|---|---|
| `dados-etapa1-v1` | PAM/IBGE (tabela 1612, 2000–2025: trigo, aveia, cevada, triticale, centeio), localidades e malha municipal do IBGE, domínio |
| `dados-etapa2-v1` | Glebas curadas do SICOR por ano-safra, operações selecionadas e resumos da curadoria |

Para reproduzir localmente, extraia os assets em `dados/` mantendo os caminhos, ou rode os scripts.

Todas as fontes são públicas:

| Fonte | Origem |
|---|---|
| SICOR | Banco Central do Brasil |
| PAM e Censo Agropecuário 2017 | IBGE/SIDRA |
| Série histórica do trigo | Conab |
| Sentinel-1 e Sentinel-2 | Copernicus, via Google Earth Engine |
| Uso e cobertura da terra | MapBiomas |
| Clima (ERA5-Land) | ECMWF |
| Países (base cartográfica) | Natural Earth |

Os mapas anuais de 2017 a 2025 serão depositados com DOI quando o artigo for aceito.

## Estado

As análises e as figuras do artigo estão prontas, e o manuscrito está em redação. Faltam dois pontos:

- incluir a ponte Landsat de 2017–2018, safras com pouco Sentinel-2 SR;
- comparar Sentinel com Landsat em 2019.

## Autor

Fabrício Correia de Oliveira — Universidade Tecnológica Federal do Paraná (UTFPR).
