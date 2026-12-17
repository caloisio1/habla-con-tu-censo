// Servidor de prueba para la verificación de accesibilidad. Sirve los estáticos de
// ESTA copia y contesta /preguntar_stream con respuestas FIJAS (no llama al modelo
// ni abre las bases). Las cifras de los barrios son DE PRUEBA, no del censo: lo que
// se verifica acá es la interfaz, no los datos.
const http = require('http'), fs = require('fs'), path = require('path');
const RAIZ = path.resolve(__dirname, '..', '..', 'app', 'static');
const TIPOS = {'.html':'text/html; charset=utf-8','.css':'text/css','.js':'application/javascript','.json':'application/json',
  '.geojson':'application/json','.png':'image/png','.svg':'image/svg+xml','.woff2':'font/woff2'};

const barrios = JSON.parse(fs.readFileSync(path.join(RAIZ,'geo_2023/geo_2023_barrios_mvd.json'))).features
  .map(f => f.properties).filter(p => String(p.codigo) !== '1000000');
function filasBarrios(){
  return barrios.map((p, i) => ({ geo_codigo: p.codigo, barrio: p.nombre,
    porcentaje_afrodescendientes: p.nombre === 'CARRASCO' ? 1.59 : p.nombre === 'CASAVALLE' ? 21.79
      : Math.round((2 + ((i * 37) % 180) / 10) * 100) / 100 }));
}
const sinTilde = t => t.normalize('NFD').replace(/[\u0300-\u036f]/g, '').toUpperCase();
const deptos = JSON.parse(fs.readFileSync(path.join(RAIZ,'departamentos.geojson'))).features.map(f => f.properties.departamento);
const P2004 = { MONTEVIDEO:1325968, ARTIGAS:78019, CANELONES:485240, COLONIA:119266, DURAZNO:58859, FLORIDA:68181, LAVALLEJA:60925,
  PAYSANDU:113244, 'RIO NEGRO':53989, RIVERA:104921, ROCHA:69937, SALTO:123120, 'SAN JOSE':103104, SORIANO:84563,
  'TREINTA Y TRES':49318, TACUAREMBO:90489, FLORES:25104, MALDONADO:140192, 'CERRO LARGO':86564 };
const segs = JSON.parse(fs.readFileSync(path.join(RAIZ,'geo_2023/geo_2023_segmentos_01.json'))).features.map(f => f.properties);
const NOTA = '\n\n_Cifras de personas del Censo 2023: estimaciones basadas en el censo ponderado del INE._\n\n_Fuente: Censo 2023, INE Uruguay._';

function respuesta(texto){
  const t = texto.toLowerCase();
  if (t.includes('salto') && !t.includes('departamento')) return { ok:true, respuesta:'Se interpretó como Salto (departamento). En Salto viven 136.195 personas.'+NOTA,
    datos:[{personas:136195}], sql:'SELECT ROUND(SUM(w)) AS personas FROM personas_2023 WHERE departamento = 15',
    opciones:[{texto:'¿Querías la ciudad o localidad de Salto?', detalle:'112.527 personas', pregunta:'¿Cuánta gente vive en la ciudad de Salto?'}] };
  // Censo 2004 Fase 1 por departamento: las 19 cifras del registro de QA2 (recorrido-2004.txt).
  if (t.includes('departamento')) { const d = deptos.map((n, i) => ({ geo_codigo: i + 1, departamento: n, personas: P2004[sinTilde(n)] }));
    return { ok:true, respuesta:'En total, vivían 3.241.003 personas.\n\n_Fuente: Censo 2004 Fase 1, INE Uruguay._', datos:d,
      sql:'SELECT departamento, COUNT(*) AS personas FROM personas_2004 GROUP BY departamento',
      mapa:{nivel:'departamento', datos:d.map(f=>({clave:f.departamento, valor:f.personas}))} }; }
  // Mapas agregados el 17-dic: CCZ en 2023 y segmento en 2011 (misma forma que manda el servidor real).
  if (t.includes('ccz')) { const d = Array.from({length: 18}, (_, i) => ({ geo_codigo: String(i + 1).padStart(2, '0'), geo_nombre: 'CCZ ' + (i + 1), personas: 30000 + i * 7000 }));
    return { ok:true, respuesta:'Población por CCZ de Montevideo (datos de prueba).'+NOTA, datos:d,
      sql:"SELECT CCZ AS geo_codigo, 'CCZ ' || CCZ AS geo_nombre, ROUND(SUM(W)) AS personas FROM personas_2023 WHERE CCZ IS NOT NULL GROUP BY CCZ",
      mapa:{nivel:'ccz_2023', datos:d.map(f=>({clave:f.geo_codigo, valor:f.personas}))} }; }
  if (t.includes('segmento') && t.includes('2011')) {
    const s11 = JSON.parse(fs.readFileSync(path.join(RAIZ,'segmentos_2011.geojson'))).features.map(f => f.properties).filter(p => p.depto === 'SALTO');
    const d = s11.map((p, i) => ({ codsec: Math.floor(p.codseg / 1000), SEGM: String(p.segm).padStart(3, '0'), personas: 200 + (i * 37) % 900 }));
    return { ok:true, respuesta:'Población por segmento censal de Salto en 2011 (datos de prueba).\n\n_Fuente: Censo 2011, INE Uruguay._', datos:d,
      sql:"SELECT codsec, SEGM, COUNT(*) AS personas FROM personas WHERE departamento='SALTO' GROUP BY codsec, SEGM",
      mapa:{nivel:'segmento_2011', datos:d.map(f=>({clave:f.codsec * 1000 + Number(f.SEGM), valor:f.personas}))} }; }
  if (t.includes('segmento')) { const d = segs.slice(0, 900).map((p,i)=>({geo_codigo:p.codigo, personas: 50 + (i*13)%900}));
    return { ok:true, respuesta:'Población por segmento censal de Montevideo (datos de prueba).'+NOTA, datos:d,
      sql:'SELECT geo_codigo, ROUND(SUM(w)) AS personas FROM personas_2023 GROUP BY geo_codigo',
      mapa:{nivel:'segmento_2023', datos:d.map(f=>({clave:f.geo_codigo, valor:f.personas}))} }; }
  if (t.includes('barrio')) { const d = filasBarrios();
    return { ok:true, respuesta:'En 62 barrios de Montevideo, el porcentaje de afrodescendientes va de 1,59% en Carrasco a 21,79% en Casavalle.'+NOTA,
      datos:d, sql:'SELECT geo_codigo, barrio, ROUND(100.0*SUM(CASE WHEN asc_afro=\'Si\' THEN w END)/SUM(w),2) AS porcentaje_afrodescendientes\nFROM personas_2023 WHERE departamento = 1 GROUP BY geo_codigo, barrio ORDER BY porcentaje_afrodescendientes DESC',
      mapa:{nivel:'barrio_2023', datos:d.map(f=>({clave:f.geo_codigo, valor:f.porcentaje_afrodescendientes}))} }; }
  if (t.includes('edad')) { const d=[]; for(let e=0;e<90;e+=5) d.push({tramo_edad:`${e}-${e+4}`, personas: 260000 - Math.abs(e-35)*4000});
    return { ok:true, respuesta:'## Distribución por edad\n\nLa población se distribuye por tramos de edad como sigue (datos de prueba).\n\n| Tramo | Personas |\n|---|---|\n'+d.map(f=>`| ${f.tramo_edad} | ${f.personas.toLocaleString('es-UY')} |`).join('\n')+NOTA,
      datos:d, sql:'SELECT tramo_edad, ROUND(SUM(w)) AS personas FROM personas_2023 GROUP BY 1 ORDER BY 1' }; }
  if (t.includes('educativo')) { const d=[['SIN INSTRUCCION',41200],['PRIMARIA',812345],['CICLO BASICO',640112],['BACHILLERATO',702210],['TERCIARIA NO UNIVERSITARIA',180455],['UNIVERSIDAD O SIMILAR',391877],['POSGRADO',null]].map(([nivel_educativo,personas])=>({nivel_educativo,personas}));
    return { ok:true, celdas_suprimidas:1, respuesta:'La población por nivel educativo (datos de prueba).\n\n| Nivel educativo | Personas | Porcentaje | Varones | Mujeres | Montevideo | Interior |\n|---|---|---|---|---|---|---|\n'+d.map(f=>`| ${f.nivel_educativo} | ${f.personas??'suprimido'} | 12,34 | 100.000 | 100.000 | 100.000 | 100.000 |`).join('\n')+NOTA,
      datos:d, sql:'SELECT nivel_educativo, ROUND(SUM(w)) AS personas FROM personas_2023 GROUP BY 1' }; }
  return { ok:false, respuesta:'El Censo 2023 no releva ese dato. Podés preguntar por la misma población sin esa condición.',
    sugerencias:['por departamento','por sexo'], sql:null };
}

http.createServer((req, res) => {
  const u = new URL(req.url, 'http://x');
  if (req.method === 'POST' && (u.pathname === '/preguntar_stream' || u.pathname === '/preguntar')) {
    let cuerpo = ''; req.on('data', c => cuerpo += c); req.on('end', () => {
      const { texto, idioma } = JSON.parse(cuerpo);
      // En otro idioma el servidor real manda los rótulos de los datos traducidos; acá se
      // simulan con una tabla fija para poder mirar la tabla, el gráfico y el Excel.
      const EN = { geo_codigo:'Code', geo_nombre:'Name', barrio:'Neighbourhood', departamento:'Department', personas:'Persons',
        porcentaje_afrodescendientes:'Percentage of Afro-descendants', nivel_educativo:'Educational level', tramo_edad:'Age group' };
      const VAL = { 'PRIMARIA':'Primary', 'SIN INSTRUCCION':'No schooling', 'BACHILLERATO':'Upper secondary', 'CICLO BASICO':'Lower secondary',
        'TERCIARIA NO UNIVERSITARIA':'Non-university tertiary', 'UNIVERSIDAD O SIMILAR':'University or similar', 'POSGRADO':'Postgraduate' };
      const conRotulos = r => { if (idioma !== 'en' || !Array.isArray(r.datos)) return r;
        r.idioma = 'en'; r.columnas = {}; r.valores = {};
        r.datos.forEach(f => Object.entries(f).forEach(([k, v]) => { if (EN[k]) r.columnas[k] = EN[k]; if (VAL[v]) r.valores[v] = VAL[v]; }));
        return r; };
      if (u.pathname === '/preguntar') {
        // La página vuelve a pedir una respuesta ya dada cuando se cambia el idioma: se
        // simula la traducción con una marca visible y la pregunta en español de vuelta.
        const r = conRotulos(respuesta(texto));
        if (idioma && idioma !== 'es') { r.idioma = idioma; r.pregunta_es = texto; r.respuesta = '[' + idioma + '] ' + r.respuesta; }
        res.writeHead(200, {'Content-Type':'application/json'}); return res.end(JSON.stringify(r));
      }
      res.writeHead(200, {'Content-Type':'text/event-stream'});
      res.write('event: etapa\ndata: "sql"\n\n');
      setTimeout(() => { res.write('event: etapa\ndata: "consultando"\n\n'); }, 60);
      setTimeout(() => { res.write('event: fin\ndata: ' + JSON.stringify(conRotulos(respuesta(texto))) + '\n\n'); res.end(); }, 160);
    });
    return;
  }
  let rel = u.pathname === '/' ? 'index.html' : u.pathname.replace(/^\/static\//, '');
  const arch = path.join(RAIZ, rel);
  if (!arch.startsWith(RAIZ) || !fs.existsSync(arch)) { res.writeHead(404); return res.end(); }
  let datos = fs.readFileSync(arch);
  if (rel === 'index.html') datos = datos.toString().replace(/__V__/g, 'prueba').replace('__CARTO_KEY__', '""');
  res.writeHead(200, {'Content-Type': TIPOS[path.extname(arch)] || 'application/octet-stream'});
  res.end(datos);
}).listen(process.env.PUERTO || 8097, '127.0.0.1', () => console.log('servidor de prueba listo'));
