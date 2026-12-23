// App "Wheat in southern Brazil": annual 10-m wheat maps, 2017 to 2025 (Sentinel-2 + Sentinel-1, rural credit labels).
// GEE Code Editor -> Apps -> New App, with this script.
// Assets: product tiles of each season read from TRIGO/mapa_<year> (p_trigo_<version>_<year>_<tile>) and
// TRIGO/app/municipios (mapped and PAM area per season). PRODUTO and LIMIAR are written by 10_app/01_preparar_assets.py.

var BASE = 'projects/fcoliveira/assets/TRIGO';
var PRODUTO = {2017: 's2r', 2018: 's2r', 2019: 's2r', 2020: 's2r', 2021: 's2r', 2022: 's2', 2023: 's2', 2024: 's2', 2025: 's2r'};
var LIMIAR = {2017: 58, 2018: 40, 2019: 74, 2020: 76, 2021: 72, 2022: 77, 2023: 78, 2024: 72, 2025: 55};
var SENSORES = {s2r: 'Sentinel-2 + Sentinel-1', s2: 'Sentinel-2 only'};
var COLS = {};  // season -> ImageCollection of the product tiles (built when the app loads)
var MUN = ee.FeatureCollection('projects/fcoliveira/assets/TRIGO/app/municipios');
var UFS = ['PR', 'RS', 'SC'];

var COR_TRIGO = 'e0a526';
var VIS = {
  'Wheat': {palette: [COR_TRIGO]},
  'Wheat probability': {min: 0, max: 100, palette: ['f7f4e9', 'c9d9a3', '7fb77e', '2f7d4f', '0b3d2e']},
  'Emergence date': {min: 120, max: 210, palette: ['2c7bb6', 'abd9e9', 'ffffbf', 'fdae61', 'd7191c']},
  'Peak date': {min: 170, max: 260, palette: ['2c7bb6', 'abd9e9', 'ffffbf', 'fdae61', 'd7191c']},
  'Maturity date': {min: 230, max: 320, palette: ['2c7bb6', 'abd9e9', 'ffffbf', 'fdae61', 'd7191c']}
};
var BANDA = {'Emergence date': 't_emergencia_doy', 'Peak date': 't_pico_doy', 'Maturity date': 't_maturacao_doy'};
var MESES = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];

var estado = {ano: 2019, camada: 'Wheat', opacidade: 0.9};
var ANOS_TAB = [];  // seasons with municipal area in the table (columns mapa_<year>)
var TEM_TAB = false;  // the municipal table may not exist yet
var AVISO_TAB = 'Municipal table being prepared: the charts appear when it is ready.';

// ---------- layers ----------
function trigo(ano) {
  var limiar = LIMIAR[ano];
  return COLS[ano].map(function (im) {
    var p = im.select('p_trigo');
    return p.gte(limiar).selfMask().rename('trigo')
      .addBands(p).addBands(im.select(['t_emergencia_doy', 't_pico_doy', 't_maturacao_doy']));
  }).mosaic();
}

function atualizarMapa() {
  var im = trigo(estado.ano);
  var camada;
  if (estado.camada === 'Wheat') { camada = im.select('trigo'); }
  else if (estado.camada === 'Wheat probability') { camada = im.select('p_trigo').updateMask(im.select('p_trigo').gte(20)); }
  else { camada = im.select(BANDA[estado.camada]).updateMask(im.select('trigo')); }
  mapa.layers().reset();
  mapa.addLayer(TEM_TAB ? MUN.style({color: '55555580', fillColor: '00000000', width: 0.5}) : ee.Image(),
    {}, 'Municipalities', TEM_TAB);
  mapa.addLayer(camada, VIS[estado.camada], estado.camada + ' ' + estado.ano, true, estado.opacidade);
  legenda(estado.camada);
  infoSafra.setValue('Season ' + estado.ano + ': ' + SENSORES[PRODUTO[estado.ano]] +
    ', wheat where probability ≥ ' + LIMIAR[estado.ano] + ' (threshold set from the season\'s SICOR fields).');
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

painel.add(ui.Label('Wheat in southern Brazil', T));
painel.add(ui.Label('Annual 10-m wheat maps for Paraná (PR), Santa Catarina (SC) and Rio Grande do Sul (RS) ' +
  'from 2017 to 2025, trained on field polygons declared in the Brazilian rural credit system ' +
  '(SICOR, Central Bank of Brazil).', S));

var selAno = ui.Select({items: [], placeholder: 'loading…', onChange: function (v) {
  estado.ano = Number(v); atualizarMapa(); serieUF();
}});
var selCamada = ui.Select({items: Object.keys(VIS), value: estado.camada, onChange: function (v) {
  estado.camada = v; atualizarMapa();
}});
var opac = ui.Slider({min: 0, max: 1, value: estado.opacidade, step: 0.05, style: {stretch: 'horizontal'},
  onChange: function (v) { estado.opacidade = v; if (mapa.layers().length() > 1) { mapa.layers().get(1).setOpacity(v); } }});
painel.add(ui.Panel([ui.Label('Season', {margin: '8px'}), selAno, ui.Label('Layer', {margin: '8px'}), selCamada],
  ui.Panel.Layout.flow('horizontal', true)));
painel.add(ui.Panel([ui.Label('Opacity', {margin: '8px'}), opac], ui.Panel.Layout.flow('horizontal')));
var infoSafra = ui.Label('', S);
painel.add(infoSafra);

var painelLegenda = ui.Panel({style: {margin: '0 8px'}});
painel.add(painelLegenda);

function legenda(nome) {
  painelLegenda.clear();
  var v = VIS[nome];
  if (nome === 'Wheat') {
    painelLegenda.add(ui.Panel([ui.Label('', {backgroundColor: COR_TRIGO, padding: '8px', margin: '4px'}),
      ui.Label('mapped wheat', {margin: '6px 4px'})], ui.Panel.Layout.flow('horizontal')));
    return;
  }
  var barra = ui.Thumbnail({image: ee.Image.pixelLonLat().select(0), params: {
    bbox: [0, 0, 1, 0.1], dimensions: '200x10', format: 'png', min: 0, max: 1, palette: v.palette}});
  var rot = nome === 'Wheat probability' ? ['0', '50', '100'] :
    [doyData(v.min), doyData((v.min + v.max) / 2), doyData(v.max)];
  painelLegenda.add(barra);
  painelLegenda.add(ui.Panel(rot.map(function (r) { return ui.Label(r, {fontSize: '11px', margin: '0 40px 0 0'}); }),
    ui.Panel.Layout.flow('horizontal')));
}

function doyData(doy) {
  var d = new Date(estado.ano, 0, Math.round(doy));
  return MESES[d.getMonth()] + ' ' + d.getDate();
}

// ---------- click: pixel and municipality ----------
painel.add(ui.Label('Click on the map', H));
var infoPixel = ui.Label('Pixel probability and phenological dates; municipal wheat area, map vs. IBGE.', S);
var graficoMun = ui.Panel();
painel.add(infoPixel).add(graficoMun);

mapa.onClick(function (c) {
  var pt = ee.Geometry.Point([c.lon, c.lat]);
  infoPixel.setValue('querying…');
  trigo(estado.ano).reduceRegion(ee.Reducer.first(), pt, 10).evaluate(function (r) {
    if (!r || r.p_trigo === null || r.p_trigo === undefined) { infoPixel.setValue('Outside the cropland mask or no data.'); return; }
    var txt = 'Season ' + estado.ano + ': wheat probability ' + r.p_trigo + (r.trigo ? ' (wheat)' : ' (not wheat)');
    if (r.trigo && r.t_emergencia_doy) {
      txt += ' · emergence ' + doyData(r.t_emergencia_doy) + ', peak ' + doyData(r.t_pico_doy) +
        ', maturity ' + doyData(r.t_maturacao_doy);
    }
    infoPixel.setValue(txt);
  });
  graficoMun.clear();
  if (!TEM_TAB) { graficoMun.add(ui.Label(AVISO_TAB, S)); return; }
  var f = MUN.filterBounds(pt).first();
  ee.Algorithms.If(f, true, false).evaluate(function (ok) {
    if (!ok) { graficoMun.add(ui.Label('Outside the mapping domain.', S)); return; }
    var fc = ee.FeatureCollection(ee.List(ANOS_TAB).map(function (a) {
      var s = ee.Number(a).format('%d');
      return ee.Feature(null, {season: s, 'Map': f.get(ee.String('mapa_').cat(s)), 'IBGE (PAM)': f.get(ee.String('pam_').cat(s))});
    }));
    f.get('nome_mun').evaluate(function (nome) {
      f.get('uf').evaluate(function (uf) {
        graficoMun.add(ui.Chart.feature.byFeature(fc, 'season', ['Map', 'IBGE (PAM)'])
          .setChartType('ColumnChart')
          .setOptions({title: nome + ' (' + uf + '): wheat area (ha)', colors: [COR_TRIGO, '6b7b8c'],
            legend: {position: 'bottom'}, height: 220}));
      });
    });
    var destaque = ui.Map.Layer(ee.FeatureCollection([f]).style({color: 'ffffff', fillColor: '00000000', width: 2}), {}, 'Municipality');
    if (mapa.layers().length() > 2) { mapa.layers().set(2, destaque); } else { mapa.layers().add(destaque); }
  });
});

// ---------- area by state ----------
painel.add(ui.Label('Area by state: map vs. IBGE', H));
var graficoUF = ui.Panel();
painel.add(graficoUF);

function serieUF() {
  graficoUF.clear();
  if (!ANOS_TAB.length) { return; }
  var fc = ee.FeatureCollection(ee.List(ANOS_TAB).map(function (a) {
    var s = ee.Number(a).format('%d');
    var props = ee.Dictionary({season: s});
    UFS.forEach(function (uf) {
      var m = MUN.filter(ee.Filter.eq('uf', uf));
      props = props.set(uf + ' map', m.aggregate_sum(ee.String('mapa_').cat(s)).divide(1000))
                   .set(uf + ' IBGE', m.aggregate_sum(ee.String('pam_').cat(s)).divide(1000));
    });
    return ee.Feature(null, props);
  }));
  var series = [];
  UFS.forEach(function (uf) { series.push(uf + ' map', uf + ' IBGE'); });
  graficoUF.add(ui.Chart.feature.byFeature(fc, 'season', series)
    .setChartType('LineChart')
    .setOptions({title: 'Wheat area (thousand ha)', height: 260, legend: {position: 'bottom', maxLines: 3},
      colors: ['1b7837', '1b7837', '2166ac', '2166ac', 'b2182b', 'b2182b'],
      series: {1: {lineDashStyle: [4, 3]}, 3: {lineDashStyle: [4, 3]}, 5: {lineDashStyle: [4, 3]}},
      pointSize: 3}));
}

painel.add(ui.Label('Highlights', H));
[
  'Annual wheat maps at 10 m for the three southern states, which hold 84% to 90% of the wheat area of Brazil.',
  'Training labels: 294,493 wheat fields declared in the rural credit system (SICOR), with no borrower data.',
  'Probability sample of the 2019 map (n = 442): user\'s accuracy of 0.987 for harvested winter cereal and about 0.93 for wheat.',
  'The threshold of each season is set from that season\'s SICOR fields, without official statistics. The mapped area stayed between 0.92 and 1.07 of the IBGE survey (PAM).',
  'From 2022 to 2024 Sentinel-1 acquired almost no winter images of the region, and those seasons were mapped with Sentinel-2 only.',
  'Oats, barley and triticale are the main crops confused with wheat.'
].forEach(function (t) { painel.add(ui.Label('• ' + t, {fontSize: '12px', margin: '2px 8px'})); });

painel.add(ui.Label('Method and data', H));
painel.add(ui.Label('XGBoost classifier on Sentinel-2 indices and Sentinel-1 backscatter averaged over six phenological phases ' +
  'counted from the detected emergence, restricted to the MapBiomas cropland mask (Collection 10). Validation with ' +
  '50-km spatial blocks, a stratified probability sample and the municipal area of the IBGE survey (PAM). ' +
  'A 30-m Landsat map of 2017 to 2019 is available in the same asset folders.', S));
painel.add(ui.Label('Code: github.com/fcoliveira-utfpr/trigo_mask', S, 'https://github.com/fcoliveira-utfpr/trigo_mask'));
painel.add(ui.Label('GAMBI-TEC · UTFPR, Santa Helena campus', S));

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

// list the season folders (asynchronous) and build one collection per season with the product tiles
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
      if (!anos.length) { selAno.setPlaceholder('maps unavailable'); return; }
      selAno.items().reset(anos.map(String));
      var ult = anos.indexOf(2019) >= 0 ? 2019 : anos[anos.length - 1];
      selAno.setValue(String(ult));
    }
  });
});
