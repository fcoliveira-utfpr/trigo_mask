// App "Trigo no Sul do Brasil": mapas anuais de trigo (Sentinel-2 + Sentinel-1, rótulos do crédito rural).
// Code Editor do GEE (projeto mapbiomas-brazil) -> Apps -> New App, com este script.
// Assets: blocos do produto de cada safra lidos direto de TRIGO/mapa_<ano> (p_trigo_<versao>_<ano>_<bloco>) e
// TRIGO/app/municipios (área mapeada e PAM por safra). PRODUTO e LIMIAR são gravados por 10_app/01_preparar_assets.py.

var BASE = 'projects/fcoliveira/assets/TRIGO';
var PRODUTO = {2017: 's2r', 2018: 's2r', 2019: 's2r', 2020: 's2r', 2021: 's2r', 2022: 's2', 2023: 's2', 2024: 's2', 2025: 's2r'};
var LIMIAR = {s2r: 74, s2: 84, ls: 85};
var COLS = {};  // safra -> ImageCollection dos blocos do produto (montada ao carregar o app)
var MUN = ee.FeatureCollection('projects/fcoliveira/assets/TRIGO/app/municipios');
var UFS = ['PR', 'RS', 'SC'];

var COR_TRIGO = 'e0a526';
var VIS = {
  'Trigo': {palette: [COR_TRIGO]},
  'Probabilidade de trigo': {min: 0, max: 100, palette: ['f7f4e9', 'c9d9a3', '7fb77e', '2f7d4f', '0b3d2e']},
  'Data de emergência': {min: 120, max: 210, palette: ['2c7bb6', 'abd9e9', 'ffffbf', 'fdae61', 'd7191c']},
  'Data do pico': {min: 170, max: 260, palette: ['2c7bb6', 'abd9e9', 'ffffbf', 'fdae61', 'd7191c']},
  'Data de maturação': {min: 230, max: 320, palette: ['2c7bb6', 'abd9e9', 'ffffbf', 'fdae61', 'd7191c']}
};
var BANDA = {'Data de emergência': 't_emergencia_doy', 'Data do pico': 't_pico_doy', 'Data de maturação': 't_maturacao_doy'};

var estado = {ano: 2019, camada: 'Trigo', opacidade: 0.9};
var ANOS_TAB = [];  // safras com área municipal na tabela (colunas mapa_<ano>)
var TEM_TAB = false;  // a tabela de municípios pode ainda não existir (gerada depois dos mapas)
var AVISO_TAB = 'Tabela municipal em preparação: os gráficos aparecem quando ela estiver pronta.';

// ---------- camadas ----------
function trigo(ano) {
  var limiar = LIMIAR[PRODUTO[ano]];
  return COLS[ano].map(function (im) {
    var p = im.select('p_trigo');
    return p.gte(limiar).selfMask().rename('trigo')
      .addBands(p).addBands(im.select(['t_emergencia_doy', 't_pico_doy', 't_maturacao_doy']));
  }).mosaic();
}

function atualizarMapa() {
  var im = trigo(estado.ano);
  var camada;
  if (estado.camada === 'Trigo') { camada = im.select('trigo'); }
  else if (estado.camada === 'Probabilidade de trigo') { camada = im.select('p_trigo').updateMask(im.select('p_trigo').gte(20)); }
  else { camada = im.select(BANDA[estado.camada]).updateMask(im.select('trigo')); }
  mapa.layers().reset();
  mapa.addLayer(TEM_TAB ? MUN.style({color: '55555580', fillColor: '00000000', width: 0.5}) : ee.Image(),
    {}, 'Municípios', TEM_TAB);
  mapa.addLayer(camada, VIS[estado.camada], estado.camada + ' ' + estado.ano, true, estado.opacidade);
  legenda(estado.camada);
}

// ---------- interface ----------
var mapa = ui.Map();
mapa.setOptions('HYBRID');
mapa.setCenter(-52.0, -27.8, 7);
mapa.style().set('cursor', 'crosshair');

var painel = ui.Panel({style: {width: '400px', padding: '8px'}});
var T = {fontSize: '22px', fontWeight: 'bold', margin: '4px 8px 0 8px'};
var S = {fontSize: '12px', color: '555555', margin: '2px 8px'};
var H = {fontSize: '14px', fontWeight: 'bold', margin: '12px 8px 4px 8px'};

painel.add(ui.Label('Trigo no Sul do Brasil', T));
painel.add(ui.Label('Mapas anuais do trigo no PR, RS e SC desde 1985, treinados com as glebas do crédito rural ' +
  '(SICOR/Banco Central): Landsat a 30 m até 2016; Sentinel-2 e Sentinel-1 a 10 m de 2017 em diante.', S));

var selAno = ui.Select({items: [], placeholder: 'carregando…', onChange: function (v) {
  estado.ano = Number(v); atualizarMapa(); serieUF();
}});
var selCamada = ui.Select({items: Object.keys(VIS), value: estado.camada, onChange: function (v) {
  estado.camada = v; atualizarMapa();
}});
var opac = ui.Slider({min: 0, max: 1, value: estado.opacidade, step: 0.05, style: {stretch: 'horizontal'},
  onChange: function (v) { estado.opacidade = v; if (mapa.layers().length() > 1) { mapa.layers().get(1).setOpacity(v); } }});
painel.add(ui.Panel([ui.Label('Safra', {margin: '8px'}), selAno, ui.Label('Camada', {margin: '8px'}), selCamada],
  ui.Panel.Layout.flow('horizontal', true)));
painel.add(ui.Panel([ui.Label('Opacidade', {margin: '8px'}), opac], ui.Panel.Layout.flow('horizontal')));

var painelLegenda = ui.Panel({style: {margin: '0 8px'}});
painel.add(painelLegenda);

function legenda(nome) {
  painelLegenda.clear();
  var v = VIS[nome];
  if (nome === 'Trigo') {
    painelLegenda.add(ui.Panel([ui.Label('', {backgroundColor: COR_TRIGO, padding: '8px', margin: '4px'}),
      ui.Label('trigo mapeado', {margin: '6px 4px'})], ui.Panel.Layout.flow('horizontal')));
    return;
  }
  var barra = ui.Thumbnail({image: ee.Image.pixelLonLat().select(0), params: {
    bbox: [0, 0, 1, 0.1], dimensions: '200x10', format: 'png', min: 0, max: 1, palette: v.palette}});
  var rot = nome === 'Probabilidade de trigo' ? ['0', '50', '100 %'] :
    [doyData(v.min), doyData((v.min + v.max) / 2), doyData(v.max)];
  painelLegenda.add(barra);
  painelLegenda.add(ui.Panel(rot.map(function (r) { return ui.Label(r, {fontSize: '11px', margin: '0 40px 0 0'}); }),
    ui.Panel.Layout.flow('horizontal')));
}

function doyData(doy) {
  var d = new Date(estado.ano, 0, Math.round(doy));
  return ('0' + d.getDate()).slice(-2) + '/' + ('0' + (d.getMonth() + 1)).slice(-2);
}

// ---------- clique: pixel e município ----------
painel.add(ui.Label('Clique no mapa', H));
var infoPixel = ui.Label('Probabilidade e datas do pixel; área de trigo do município, mapa × IBGE.', S);
var graficoMun = ui.Panel();
painel.add(infoPixel).add(graficoMun);

mapa.onClick(function (c) {
  var pt = ee.Geometry.Point([c.lon, c.lat]);
  infoPixel.setValue('consultando…');
  trigo(estado.ano).reduceRegion(ee.Reducer.first(), pt, 10).evaluate(function (r) {
    if (!r || r.p_trigo === null || r.p_trigo === undefined) { infoPixel.setValue('Fora da máscara agrícola ou sem dado.'); return; }
    var txt = 'Safra ' + estado.ano + ': probabilidade de trigo ' + r.p_trigo + '%' + (r.trigo ? ' (trigo)' : ' (não trigo)');
    if (r.trigo && r.t_emergencia_doy) {
      txt += ' · emergência ' + doyData(r.t_emergencia_doy) + ', pico ' + doyData(r.t_pico_doy) +
        ', maturação ' + doyData(r.t_maturacao_doy);
    }
    infoPixel.setValue(txt);
  });
  graficoMun.clear();
  if (!TEM_TAB) { graficoMun.add(ui.Label(AVISO_TAB, S)); return; }
  var f = MUN.filterBounds(pt).first();
  ee.Algorithms.If(f, true, false).evaluate(function (ok) {
    if (!ok) { graficoMun.add(ui.Label('Fora do domínio de mapeamento.', S)); return; }
    var fc = ee.FeatureCollection(ee.List(ANOS_TAB).map(function (a) {
      var s = ee.Number(a).format('%d');
      return ee.Feature(null, {safra: s, 'Mapa': f.get(ee.String('mapa_').cat(s)), 'IBGE (PAM)': f.get(ee.String('pam_').cat(s))});
    }));
    f.get('nome_mun').evaluate(function (nome) {
      f.get('uf').evaluate(function (uf) {
        graficoMun.add(ui.Chart.feature.byFeature(fc, 'safra', ['Mapa', 'IBGE (PAM)'])
          .setChartType('ColumnChart')
          .setOptions({title: nome + ' (' + uf + '): área de trigo (ha)', colors: [COR_TRIGO, '6b7b8c'],
            legend: {position: 'bottom'}, height: 220}));
      });
    });
    var destaque = ui.Map.Layer(ee.FeatureCollection([f]).style({color: 'ffffff', fillColor: '00000000', width: 2}), {}, 'Município');
    if (mapa.layers().length() > 2) { mapa.layers().set(2, destaque); } else { mapa.layers().add(destaque); }
  });
});

// ---------- destaques ----------
painel.add(ui.Label('Área por estado: mapa × IBGE', H));
var graficoUF = ui.Panel();
painel.add(graficoUF);

function serieUF() {
  graficoUF.clear();
  if (!ANOS_TAB.length) { return; }
  var fc = ee.FeatureCollection(ee.List(ANOS_TAB).map(function (a) {
    var s = ee.Number(a).format('%d');
    var props = ee.Dictionary({safra: s});
    UFS.forEach(function (uf) {
      var m = MUN.filter(ee.Filter.eq('uf', uf));
      props = props.set(uf + ' mapa', m.aggregate_sum(ee.String('mapa_').cat(s)).divide(1000))
                   .set(uf + ' IBGE', m.aggregate_sum(ee.String('pam_').cat(s)).divide(1000));
    });
    return ee.Feature(null, props);
  }));
  var series = [];
  UFS.forEach(function (uf) { series.push(uf + ' mapa', uf + ' IBGE'); });
  graficoUF.add(ui.Chart.feature.byFeature(fc, 'safra', series)
    .setChartType('LineChart')
    .setOptions({title: 'Área de trigo (mil ha)', height: 260, legend: {position: 'bottom', maxLines: 3},
      colors: ['1b7837', '1b7837', '2166ac', '2166ac', 'b2182b', 'b2182b'],
      series: {1: {lineDashStyle: [4, 3]}, 3: {lineDashStyle: [4, 3]}, 5: {lineDashStyle: [4, 3]}},
      pointSize: 3}));
}

painel.add(ui.Label('Destaques', H));
[
  'Primeiro mapa anual específico de trigo no Brasil: o MapBiomas agrega as culturas de inverno em "outras lavouras temporárias".',
  'Série de 1985 a 2025: o Brasil colheu 3,9 milhões de ha de trigo em 1986 e 1,0 milhão em 1995 (IBGE); o Sul concentra de 82% a 96% da área.',
  'Rótulos de treino: cerca de 300 mil glebas de trigo do crédito rural (SICOR), sem dados de beneficiários.',
  'O radar Sentinel-1 separa o trigo da cevada: a cevada mapeada como trigo cai de 36% para 7% num bloco de teste com cevada e aveia.',
  'Safra 2019: área municipal mapeada × IBGE com R² = 0,84 nos 1.049 municípios do domínio.',
  'Em 2022–2024 o Sentinel-1 quase não adquiriu imagens do Sul no inverno; essas safras foram mapeadas só com o Sentinel-2.'
].forEach(function (t) { painel.add(ui.Label('• ' + t, {fontSize: '12px', margin: '2px 8px'})); });

painel.add(ui.Label('Método e dados', H));
painel.add(ui.Label('XGBoost com compósitos de 6 fases alinhadas à emergência e janela pela climatologia municipal do plantio; ' +
  'máscara agrícola do MapBiomas (Coleção 10). Validação: blocos espaciais de 50 km, safra fora do treino, ' +
  'amostra de referência probabilística e área municipal da PAM/IBGE. Mapas preliminares, sujeitos a revisão.', S));
painel.add(ui.Label('Código: github.com/fcoliveira-utfpr/trigo_mask', S, 'https://github.com/fcoliveira-utfpr/trigo_mask'));
painel.add(ui.Label('GAMBI-TEC · UTFPR – Campus Santa Helena', S));

ui.root.clear();
ui.root.add(ui.SplitPanel(painel, mapa));

MUN.first().propertyNames().evaluate(function (nomes, erro) {
  if (erro || !nomes) { graficoUF.add(ui.Label(AVISO_TAB, S)); return; }
  TEM_TAB = true;
  ANOS_TAB = nomes.filter(function (n) { return /^mapa_\d{4}$/.test(n); })
    .map(function (n) { return Number(n.slice(5)); }).sort();
  if (mapa.layers().length()) { atualizarMapa(); }
  serieUF();
});

// lista as pastas das safras (assíncrono) e monta uma coleção por safra com os blocos do produto
var SAFRAS = Object.keys(PRODUTO).map(Number);
var faltam = SAFRAS.length;
SAFRAS.forEach(function (ano) {
  var prefixo = 'p_trigo_' + PRODUTO[ano] + '_' + ano + '_';
  ee.data.listAssets(BASE + '/mapa_' + ano, {pageSize: 1000}, function (r, erro) {
    var ids = (!erro && r && r.assets ? r.assets : []).filter(function (a) {
      return a.type === 'IMAGE' && a.id.split('/').pop().indexOf(prefixo) === 0;
    }).map(function (a) { return a.id; });
    if (ids.length) { COLS[ano] = ee.ImageCollection(ids.map(function (id) { return ee.Image(id); })); }
    if (--faltam === 0) {
      var anos = Object.keys(COLS).map(Number).sort();
      if (!anos.length) { selAno.setPlaceholder('mapas indisponíveis'); return; }
      selAno.items().reset(anos.map(String));
      var ult = anos.indexOf(2019) >= 0 ? 2019 : anos[anos.length - 1];
      selAno.setValue(String(ult));
    }
  });
});
