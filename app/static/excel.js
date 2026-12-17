/* excel.js — descarga del resultado de una consulta como libro de Excel (.xlsx).

   Se arma EN EL NAVEGADOR con lo que /preguntar ya devolvió (j.datos, j.sql,
   j.respuesta): no hay endpoint nuevo ni biblioteca externa. Un .xlsx es un ZIP
   con XML adentro; acá se escriben los dos a mano.

   Qué lleva el libro:
   - Hoja "Datos": una fila de encabezados y una fila por fila del resultado, con
     los números como NÚMEROS (no como texto con puntos). Debajo, separadas por
     una fila en blanco, las notas que la respuesta trae al pie (fuente,
     ponderación, equivalencias) y el aviso de celdas suprimidas: quien se lleva
     la tabla se lleva también de dónde sale y qué le falta.
   - Hoja "Consulta": la pregunta, el censo, la fecha y el SQL ejecutado.

   Lo que NO lleva: fila de total. La hoja son los datos tal como salieron de la
   consulta; un total sumado acá sería falso cada vez que la columna es un
   porcentaje o un promedio.

   Sin DOM hasta descargarExcel(): el resto son funciones puras y se prueban con
   node (tests/test_excel.py). */
(function (raiz) {
  'use strict';

  // ── ZIP ────────────────────────────────────────────────────────────────
  const TABLA_CRC = (() => {
    const t = new Uint32Array(256);
    for (let n = 0; n < 256; n++) {
      let c = n;
      for (let k = 0; k < 8; k++) c = (c & 1) ? (0xEDB88320 ^ (c >>> 1)) : (c >>> 1);
      t[n] = c >>> 0;
    }
    return t;
  })();

  function crc32(u8) {
    let c = 0xFFFFFFFF;
    for (let i = 0; i < u8.length; i++) c = TABLA_CRC[(c ^ u8[i]) & 0xFF] ^ (c >>> 8);
    return (c ^ 0xFFFFFFFF) >>> 0;
  }

  // Comprime si el navegador sabe; si no, el archivo va sin comprimir (método 0),
  // que Excel abre igual. Un desglose de 50.000 filas pesa ~10 veces menos comprimido.
  async function comprimir(u8) {
    if (typeof CompressionStream === 'undefined') return null;
    try {
      const flujo = new Blob([u8]).stream().pipeThrough(new CompressionStream('deflate-raw'));
      return new Uint8Array(await new Response(flujo).arrayBuffer());
    } catch (_) { return null; }
  }

  async function zip(archivos) {
    const enc = new TextEncoder();
    const partes = [], central = [];
    let pos = 0;
    for (const a of archivos) {
      const nombre = enc.encode(a.nombre);
      const crudo = typeof a.datos === 'string' ? enc.encode(a.datos) : a.datos;
      const comp = await comprimir(crudo);
      const usarComp = !!comp && comp.length < crudo.length;
      const cuerpo = usarComp ? comp : crudo;
      const metodo = usarComp ? 8 : 0;
      const crc = crc32(crudo);

      const l = new DataView(new ArrayBuffer(30));
      l.setUint32(0, 0x04034b50, true); l.setUint16(4, 20, true);
      l.setUint16(6, 0x0800, true);                 // nombres en UTF-8
      l.setUint16(8, metodo, true);
      l.setUint16(10, 0, true); l.setUint16(12, 0x21, true);   // 1-ene-1980
      l.setUint32(14, crc, true);
      l.setUint32(18, cuerpo.length, true); l.setUint32(22, crudo.length, true);
      l.setUint16(26, nombre.length, true); l.setUint16(28, 0, true);
      partes.push(new Uint8Array(l.buffer), nombre, cuerpo);

      const c = new DataView(new ArrayBuffer(46));
      c.setUint32(0, 0x02014b50, true); c.setUint16(4, 20, true); c.setUint16(6, 20, true);
      c.setUint16(8, 0x0800, true); c.setUint16(10, metodo, true);
      c.setUint16(12, 0, true); c.setUint16(14, 0x21, true);
      c.setUint32(16, crc, true);
      c.setUint32(20, cuerpo.length, true); c.setUint32(24, crudo.length, true);
      c.setUint16(28, nombre.length, true);
      c.setUint32(42, pos, true);
      central.push(new Uint8Array(c.buffer), nombre);
      pos += 30 + nombre.length + cuerpo.length;
    }
    const tamCentral = central.reduce((s, p) => s + p.length, 0);
    const f = new DataView(new ArrayBuffer(22));
    f.setUint32(0, 0x06054b50, true);
    f.setUint16(8, archivos.length, true); f.setUint16(10, archivos.length, true);
    f.setUint32(12, tamCentral, true); f.setUint32(16, pos, true);
    return new Blob([...partes, ...central, new Uint8Array(f.buffer)],
      { type: 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet' });
  }

  // ── XML ────────────────────────────────────────────────────────────────
  // Fuera los caracteres de control que XML 1.0 no admite: un solo \x0B en una
  // celda y Excel declara el archivo dañado.
  function xml(s) {
    return String(s)
      .replace(/[\u0000-\u0008\u000B\u000C\u000E-\u001F￾￿]/g, '')
      .replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;');
  }

  function letraCol(i) {            // 0 -> A, 25 -> Z, 26 -> AA
    let s = '';
    for (i += 1; i > 0; i = Math.floor((i - 1) / 26)) s = String.fromCharCode(65 + (i - 1) % 26) + s;
    return s;
  }

  // ── encabezados y tipos ────────────────────────────────────────────────
  // Siglas que el alias del SQL trae en minúscula y pegadas.
  const SIGLAS = {
    ciuo08: 'CIUO-08', ciuo88: 'CIUO-88', cnuo95: 'CNUO-95', cota70: 'COTA-70',
    ciiu3: 'CIIU Rev.3', ciiu4: 'CIIU Rev.4', ine: 'INE', nbi: 'NBI', ccz: 'CCZ',
    pea: 'PEA', pet: 'PET', pct: '%', porc: '%',
  };

  // Los alias del SQL no llevan tildes: se reponen las de las palabras corrientes.
  const TILDES = { anio: 'año', anios: 'años', pais: 'país', paises: 'países', codigo: 'código',
    numero: 'número', categoria: 'categoría', categorias: 'categorías', area: 'área',
    genero: 'género', indigena: 'indígena', asistio: 'asistió', rotulo: 'rótulo' };
  function conTilde(p) {
    const m = p.toLowerCase();
    if (TILDES[m]) return TILDES[m];
    return /[a-z]cion$/.test(m) ? m.slice(0, -4) + 'ción' : p;   // ocupacion, seccion, educacion
  }

  // Columnas con nombre de máquina que el modelo usa para el mapa.
  const ROTULOS_FIJOS = { geo_codigo: 'Código', geo_nombre: 'Nombre' };
  function rotulo(columna) {
    const fijo = ROTULOS_FIJOS[String(columna).toLowerCase()];
    if (fijo) return fijo;
    const palabras = String(columna).split(/[_\s]+/).filter(Boolean)
      .map(p => SIGLAS[p.toLowerCase()] || conTilde(p));
    if (!palabras.length) return String(columna);
    const t = palabras.join(' ');
    return t.charAt(0).toUpperCase() + t.slice(1);
  }

  // Misma lista que comun/formato.py: una columna de CÓDIGO no lleva separador
  // de miles aunque sea numérica (la sección 1203 no es "1.203").
  const PISTAS_CODIGO = ['cod', 'geo_', 'clave', '_id', 'perid', 'hogid', 'vivid', 'direccion',
    'ccz', 'secc', 'seccion', 'segmento', 'localidad', 'departamento', 'barrio85', 'region',
    'universo', '_key', 'codloc', 'codsec', 'anio', 'año'];
  function esColumnaCodigo(col) {
    const c = String(col).toLowerCase();
    if (['id', 'geo_codigo', 'codigo', 'area'].includes(c)) return true;
    return PISTAS_CODIGO.some(p => c.includes(p));
  }

  function columnasDe(filas) {       // unión, en orden de aparición
    const cols = [];
    const vistas = new Set();
    for (const f of filas) {
      if (!f || typeof f !== 'object') continue;
      for (const k of Object.keys(f)) if (!vistas.has(k)) { vistas.add(k); cols.push(k); }
    }
    return cols;
  }

  // Las notas al pie de la respuesta son las líneas enteras en cursiva (_..._):
  // las agrega el código, no el redactor (ver respuesta_publica en app/main.py).
  function notasDe(respuesta) {
    return String(respuesta || '').split(/\n+/).map(l => l.trim())
      .filter(l => /^_[^_].*_$/.test(l))
      .map(l => l.slice(1, -1).trim());
  }

  // Estilos: 0 general · 1 encabezado · 2 entero con miles · 3 decimal · 4 nota
  const ESTILOS =
    '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>' +
    '<styleSheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">' +
    '<fonts count="3"><font><sz val="11"/><name val="Calibri"/></font>' +
    '<font><b/><sz val="11"/><name val="Calibri"/></font>' +
    '<font><i/><sz val="10"/><color rgb="FF48525E"/><name val="Calibri"/></font></fonts>' +
    '<fills count="3"><fill><patternFill patternType="none"/></fill>' +
    '<fill><patternFill patternType="gray125"/></fill>' +
    '<fill><patternFill patternType="solid"><fgColor rgb="FFEEF2F7"/><bgColor indexed="64"/></patternFill></fill></fills>' +
    '<borders count="2"><border><left/><right/><top/><bottom/><diagonal/></border>' +
    '<border><left/><right/><top/><bottom style="thin"><color rgb="FFCCD6E2"/></bottom><diagonal/></border></borders>' +
    '<cellStyleXfs count="1"><xf numFmtId="0" fontId="0" fillId="0" borderId="0"/></cellStyleXfs>' +
    '<cellXfs count="5">' +
    '<xf numFmtId="0" fontId="0" fillId="0" borderId="0" xfId="0"/>' +
    '<xf numFmtId="0" fontId="1" fillId="2" borderId="1" xfId="0" applyFont="1" applyFill="1" applyBorder="1"/>' +
    '<xf numFmtId="3" fontId="0" fillId="0" borderId="0" xfId="0" applyNumberFormat="1"/>' +
    '<xf numFmtId="4" fontId="0" fillId="0" borderId="0" xfId="0" applyNumberFormat="1"/>' +
    '<xf numFmtId="0" fontId="2" fillId="0" borderId="0" xfId="0" applyFont="1"/>' +
    '</cellXfs><cellStyles count="1"><cellStyle name="Normal" xfId="0" builtinId="0"/></cellStyles></styleSheet>';

  function celdaTexto(ref, texto, estilo) {
    if (texto === '') return '';
    return '<c r="' + ref + '"' + (estilo ? ' s="' + estilo + '"' : '') +
      ' t="inlineStr"><is><t xml:space="preserve">' + xml(texto) + '</t></is></c>';
  }

  // Un porcentaje, una tasa o un promedio llevan siempre dos decimales, también cuando
  // el valor es entero: 3,00 % no se muestra como 3.
  function esColumnaDecimal(col) {
    return /(^|_)(pct|porc|porcentaje|porcentual|tasa|proporcion|promedio|media)(_|$)/
      .test(String(col).toLowerCase());
  }

  function celdaValor(ref, v, esCodigo, texto, esDecimal) {
    if (v === null || v === undefined) return '';
    if (typeof v === 'number' && Number.isFinite(v)) {
      const estilo = esCodigo ? 0 : (esDecimal ? 3 : (Number.isInteger(v) ? 2 : 3));
      return '<c r="' + ref + '"' + (estilo ? ' s="' + estilo + '"' : '') + '><v>' + v + '</v></c>';
    }
    if (typeof v === 'boolean') return celdaTexto(ref, v ? 'Sí' : 'No', 0);
    const s = typeof v === 'object' ? JSON.stringify(v) : String(v);
    return celdaTexto(ref, texto ? texto(s) : s, 0);
  }

  function hoja(filasXml, anchos, congelar) {
    return '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>' +
      '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">' +
      (congelar ? '<sheetViews><sheetView workbookViewId="0"><pane ySplit="1" topLeftCell="A2" ' +
        'activePane="bottomLeft" state="frozen"/></sheetView></sheetViews>' : '') +
      '<cols>' + anchos.map((a, i) => '<col min="' + (i + 1) + '" max="' + (i + 1) +
        '" width="' + a + '" customWidth="1"/>').join('') + '</cols>' +
      '<sheetData>' + filasXml.join('') + '</sheetData></worksheet>';
  }

  /* Arma las partes del libro. `j` es la respuesta de /preguntar; `opciones`:
       pregunta, censo, fecha (Date), texto (función opcional para normalizar el
       texto de las celdas igual que la tabla de la página). */
  function partesLibro(j, opciones) {
    const o = opciones || {};
    const filas = Array.isArray(j && j.datos) ? j.datos.filter(f => f && typeof f === 'object') : [];
    const cols = columnasDe(filas);
    const codigo = cols.map(esColumnaCodigo);
    const decimal = cols.map(esColumnaDecimal);
    const rot = typeof o.rotulo === 'function' ? o.rotulo : rotulo;   // en otro idioma, el rótulo traducido
    const anchos = cols.map(c => rot(c).length);

    const xmlFilas = [];
    xmlFilas.push('<row r="1">' + cols.map((c, i) =>
      celdaTexto(letraCol(i) + '1', rot(c), 1)).join('') + '</row>');
    filas.forEach((f, n) => {
      const r = n + 2;
      let celdas = '';
      cols.forEach((c, i) => {
        const v = f[c];
        celdas += celdaValor(letraCol(i) + r, v, codigo[i], o.texto, decimal[i]);
        if (v !== null && v !== undefined) {
          const largo = typeof v === 'number'
            ? (Number.isInteger(v) ? String(v).length + Math.floor(String(Math.abs(v)).length / 3) : 12)
            : String(v).length;
          if (largo > anchos[i]) anchos[i] = largo;
        }
      });
      xmlFilas.push('<row r="' + r + '">' + celdas + '</row>');
    });

    // Notas: debajo de los datos, tras una fila en blanco.
    const notas = notasDe(j && j.respuesta);
    // El criterio metodológico de la respuesta va primero: quien baja la tabla tiene
    // que saber qué se contó sin volver a la pantalla.
    if (j && j.criterio) notas.unshift(String(j.criterio));
    const supr = (j && j.celdas_suprimidas) || 0;
    if (supr) {
      notas.unshift(supr + (supr === 1 ? ' celda' : ' celdas') +
        ' de 1 a 4 casos no se ' + (supr === 1 ? 'incluye' : 'incluyen') +
        ' (confidencialidad estadística).');
    }
    let r = filas.length + 3;
    for (const nota of notas) {
      xmlFilas.push('<row r="' + r + '">' + celdaTexto('A' + r, nota, 4) + '</row>');
      r++;
    }

    const fecha = o.fecha || new Date();
    const dd = n => String(n).padStart(2, '0');
    const fechaTxt = dd(fecha.getDate()) + '/' + dd(fecha.getMonth() + 1) + '/' + fecha.getFullYear() +
      ' ' + dd(fecha.getHours()) + ':' + dd(fecha.getMinutes());
    const ficha = [
      ['Pregunta', o.pregunta || ''],
      ['Censo', o.censo ? 'Censo ' + o.censo + ', INE Uruguay' : ''],
      ['Descargado', fechaTxt],
      ['Filas', String(filas.length)],
    ];
    if (supr) ficha.push(['Celdas suprimidas', String(supr)]);
    notas.slice(supr ? 1 : 0).forEach((n, i) => ficha.push([i ? '' : 'Notas', n]));
    if (j && j.sql) ficha.push(['Consulta SQL', j.sql]);
    const xmlFicha = ficha.map((par, i) => '<row r="' + (i + 1) + '">' +
      celdaTexto('A' + (i + 1), par[0], 1) + celdaTexto('B' + (i + 1), par[1], 0) + '</row>');

    const cab = '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>';
    return [
      { nombre: '[Content_Types].xml', datos: cab +
        '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">' +
        '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>' +
        '<Default Extension="xml" ContentType="application/xml"/>' +
        '<Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>' +
        '<Override PartName="/xl/worksheets/sheet1.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>' +
        '<Override PartName="/xl/worksheets/sheet2.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>' +
        '<Override PartName="/xl/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.styles+xml"/>' +
        '</Types>' },
      { nombre: '_rels/.rels', datos: cab +
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">' +
        '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="xl/workbook.xml"/>' +
        '</Relationships>' },
      { nombre: 'xl/workbook.xml', datos: cab +
        '<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" ' +
        'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">' +
        '<sheets><sheet name="Datos" sheetId="1" r:id="rId1"/>' +
        '<sheet name="Consulta" sheetId="2" r:id="rId2"/></sheets></workbook>' },
      { nombre: 'xl/_rels/workbook.xml.rels', datos: cab +
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">' +
        '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet1.xml"/>' +
        '<Relationship Id="rId2" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet2.xml"/>' +
        '<Relationship Id="rId3" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" Target="styles.xml"/>' +
        '</Relationships>' },
      { nombre: 'xl/styles.xml', datos: ESTILOS },
      { nombre: 'xl/worksheets/sheet1.xml',
        datos: hoja(xmlFilas, anchos.map(a => Math.min(Math.max(a + 2, 8), 60)), true) },
      { nombre: 'xl/worksheets/sheet2.xml', datos: hoja(xmlFicha, [20, 100], false) },
    ];
  }

  function nombreArchivo(pregunta, censo) {
    const base = String(pregunta || '').normalize('NFD').replace(/[̀-ͯ]/g, '')
      .toLowerCase().replace(/[^a-z0-9]+/g, '_').replace(/^_+|_+$/g, '').slice(0, 50)
      .replace(/_+$/, '');
    return 'censo_' + (censo || '') + (base ? '_' + base : '') + '.xlsx';
  }

  function libroExcel(j, opciones) { return zip(partesLibro(j, opciones)); }

  // Hay algo para descargar solo si la consulta devolvió filas.
  function hayDatos(j) {
    return !!j && Array.isArray(j.datos) && j.datos.some(f => f && typeof f === 'object' && Object.keys(f).length);
  }

  async function descargarExcel(j, opciones) {
    const blob = await libroExcel(j, opciones);
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = nombreArchivo(opciones && opciones.pregunta, opciones && opciones.censo);
    document.body.appendChild(a);
    a.click();
    a.remove();
    setTimeout(() => URL.revokeObjectURL(url), 4000);
  }

  const api = { libroExcel, partesLibro, descargarExcel, nombreArchivo, rotulo, notasDe,
                esColumnaDecimal, esColumnaCodigo, hayDatos, zip, crc32 };
  if (typeof module !== 'undefined' && module.exports) module.exports = api;
  else raiz.CensoExcel = api;
})(typeof window !== 'undefined' ? window : globalThis);
