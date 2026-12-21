// Ferramenta de interpretação da amostra de referência (protocolo: 08_validacao/protocolo_interpretacao.md).
// Cole no Code Editor do GEE (projeto mapbiomas-brazil). Ajuste ANO e VERSAO.
// Mostra, para cada ponto cego: série do NDVI (Sentinel-2, Cloud Score+) e de VV, VH (Sentinel-1) de mar a dez,
// compósitos mensais em cor verdadeira e falsa cor e a imagem de alta resolução do Google (data não controlada).
// As classes clicadas ficam numa tabela CSV no painel: copie e cole em ref_<versao>_<ano>_interpretacao.csv.

var ANO = 2019;
var VERSAO = 's2r';
var PONTOS = ee.FeatureCollection('projects/fcoliveira/assets/TRIGO/mapa_' + ANO + '/ref_pontos_' + VERSAO);
var CLASSES = ['cereal_colhido', 'cobertura', 'sem_inverno', 'nao_agricola', 'indefinido'];
var MESES = [5, 6, 7, 8, 9, 10, 11];

var ini = ee.Date.fromYMD(ANO, 3, 1), fim = ee.Date.fromYMD(ANO, 12, 31);
var csp = ee.ImageCollection('GOOGLE_CLOUD_SCORE_PLUS/V1/S2_HARMONIZED');
var s2 = ee.ImageCollection('COPERNICUS/S2_SR_HARMONIZED').filterDate(ini, fim)
  .linkCollection(csp, ['cs_cdf'])
  .map(function (im) {
    var m = im.updateMask(im.select('cs_cdf').gte(0.6)).divide(10000);
    return m.addBands(m.normalizedDifference(['B8', 'B4']).rename('NDVI'))
      .copyProperties(im, ['system:time_start']);
  });
var s1 = ee.ImageCollection('COPERNICUS/S1_GRD').filterDate(ini, fim)
  .filter(ee.Filter.eq('instrumentMode', 'IW'))
  .filter(ee.Filter.listContains('transmitterReceiverPolarisation', 'VH'))
  .select(['VV', 'VH']);

Map.setOptions('SATELLITE');
var lista = [], rotulos = {}, atual = 0;

var painel = ui.Panel({style: {width: '430px'}});
ui.root.insert(0, painel);
var titulo = ui.Label('', {fontWeight: 'bold', fontSize: '16px'});
var graficos = ui.Panel();
var saida = ui.Textbox({placeholder: 'CSV', style: {stretch: 'horizontal'}});
var conf = ui.Select({items: ['3', '2', '1'], value: '3'});
var interprete = ui.Textbox({placeholder: 'iniciais', style: {width: '80px'}});

function csv() {
  var linhas = ['id,referencia,confianca,interprete'];
  Object.keys(rotulos).sort().forEach(function (k) { linhas.push(k + ',' + rotulos[k]); });
  saida.setValue(linhas.join('\n'));
}

function mostrar(i) {
  atual = (i + lista.length) % lista.length;
  var id = lista[atual];
  titulo.setValue('Ponto ' + id + '  (' + (atual + 1) + ' de ' + lista.length + ')' +
                  (rotulos[id] ? '  → ' + rotulos[id].split(',')[0] : ''));
  var pt = PONTOS.filter(ee.Filter.eq('id', id)).geometry();
  Map.layers().reset();
  MESES.forEach(function (m) {
    var d0 = ee.Date.fromYMD(ANO, m, 1);
    var c = s2.filterDate(d0, d0.advance(1, 'month')).filterBounds(pt).median();
    Map.addLayer(c, {bands: ['B4', 'B3', 'B2'], min: 0, max: 0.18}, 'S2 cor ' + m + '/' + ANO, m === 8);
    Map.addLayer(c, {bands: ['B8', 'B11', 'B4'], min: 0, max: 0.45}, 'S2 falsa cor ' + m + '/' + ANO, false);
  });
  Map.addLayer(ee.FeatureCollection([ee.Feature(pt.buffer(5).bounds())]).style({color: 'ff00ff', fillColor: '00000000', width: 2}), {}, 'ponto');
  Map.centerObject(pt, 16);
  var reg = pt.buffer(5);
  graficos.clear();
  graficos.add(ui.Chart.image.series(s2.select('NDVI'), reg, ee.Reducer.mean(), 10)
    .setOptions({title: 'NDVI (Sentinel-2)', vAxis: {viewWindow: {min: 0, max: 1}}, lineWidth: 1, pointSize: 3, legend: {position: 'none'}}));
  graficos.add(ui.Chart.image.series(s1.filterBounds(pt), pt.buffer(15), ee.Reducer.mean(), 10)
    .setOptions({title: 'Sentinel-1 (dB)', lineWidth: 1, pointSize: 2}));
}

var botoes = ui.Panel({layout: ui.Panel.Layout.flow('horizontal', true)});
CLASSES.forEach(function (c) {
  botoes.add(ui.Button(c, function () {
    rotulos[lista[atual]] = c + ',' + conf.getValue() + ',' + interprete.getValue();
    csv();
    mostrar(atual + 1);
  }));
});
var nav = ui.Panel([
  ui.Button('◀', function () { mostrar(atual - 1); }),
  ui.Button('▶', function () { mostrar(atual + 1); }),
  ui.Textbox({placeholder: 'ir para id', onChange: function (v) {
    var k = lista.indexOf(v); if (k >= 0) { mostrar(k); }
  }})
], ui.Panel.Layout.flow('horizontal'));

painel.add(ui.Label('Interpretação: trigo ' + ANO, {fontWeight: 'bold', fontSize: '18px'}));
painel.add(ui.Label('Não abra o mapa de trigo. Classifique o pixel central pela série e pelas imagens.'));
painel.add(titulo).add(nav);
painel.add(ui.Panel([ui.Label('confiança'), conf, ui.Label('intérprete'), interprete], ui.Panel.Layout.flow('horizontal')));
painel.add(botoes).add(graficos);
painel.add(ui.Label('Rótulos (copie para a planilha):')).add(saida);

PONTOS.aggregate_array('id').sort().evaluate(function (ids) { lista = ids; mostrar(0); });
