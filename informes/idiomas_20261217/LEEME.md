# Respuestas en inglés, francés y portugués

17-dic-2026. Estado: **en la copia candidata (1d8baf1 + a030e1e + ajuste del traductor), probado con el modelo real, sin desplegar.**

## Diseño: el español es el eje

    pregunta (en/fr/pt) -> español -> [circuito de siempre, sin cambios] -> respuesta en español
                                                                         -> traducción verificada

- `comun/idiomas.py`. La pregunta se pasa al español (una llamada al modelo barato), corre el
  circuito de siempre y la respuesta pública ya armada —con sus notas de ponderación, fuente,
  supresión y criterio— se traduce al final (otra llamada). En español no cambia nada: ni una
  llamada más.
- **Las cifras no las toca el modelo.** Se le pide que copie cada número como está; después el
  código comprueba que los números del original y de la traducción sean los mismos y en el mismo
  orden, y que las tablas tengan las mismas filas. Si no, o si el proveedor falla, la respuesta
  se entrega en español con un aviso fijo. El formato del idioma (13.709 -> 13,709 en inglés,
  espacio fino en francés) lo aplica el código.
- No se traducen: nombres de lugares, SQL, nombres de columnas ni las filas de datos (tabla,
  mapa, gráfico, Excel).
- Las repreguntas (opciones, sugerencias, ejemplos) viajan en español con `origen: "es"`: llevan
  las marcas con que el circuito reconoce el criterio elegido.
- `app/main.py`: `Pregunta.idioma` y `Pregunta.origen`; todo pasa por `_responder`. El adelanto
  del redactor (en español) no se muestra en otro idioma; hay una etapa «traduciendo».
- Página: selector de idioma en el encabezado (se recuerda), `lang` en el texto traducido.

## Verificado (sin modelo)

`tests/test_idiomas.py` (25 casos): traducción fiel pasa; cifra cambiada, quitada, agregada o
reformateada por el modelo NO se entrega; salida mal formada; formato de números por idioma;
caída a español; el circuito recibe español; en español no se llama al traductor. pytest 669,
capa A 255, accesibilidad 129/129 (`../accesibilidad_20261217/corrida_idioma.txt`).

## Probado con el modelo real

`prueba_idiomas.py`: 12 preguntas (4 censos x en/fr/pt) por `app.main._responder`.

- Primera corrida (`corrida1_*`): 12 de 12, pero al leerla: la línea de fuente volvió una vez sin
  traducir y dos en portugués dentro de un texto en francés; un error de tipeo en la nota de
  ponderación («Ciffres»); un «approximately» delante de una cifra. Arreglo (a030e1e): fuente y
  ponderación por tabla fija, vocabulario fijo, prohibición de atenuadores.
- Segunda corrida (`salida.txt`, `prueba_idiomas.json` con el original en español al lado):
  12 de 12, sin esos defectos. Quedan dos frases poco naturales («In Paso de los Toros live
  13,709 people», «Au Uruguay»): es calidad de redacción del modelo barato, no de cifras.
- Batería AB en español sobre 1d8baf1 (`bateria_AB.txt`): VERDE, 340 controles.

## Ajuste de la instrucción del traductor

Pedido de Carlos: «ajustá la instrucción hasta que quede bien». `prueba_traductor.py` prueba SOLO
el traductor sobre 15 textos como los que arma el circuito (cifras, tablas, criterio, supresión,
no relevado, notas de universo, opciones), en los tres idiomas; `traductor_v2..v4.json` y
`traductor_final.json` son las vueltas. Lo que se corrigió leyendo las salidas:

- frases calcadas del español («In Paso de los Toros live…», «Au Uruguay») -> ejemplos de orden
  natural por idioma;
- «persons»/«people» alternados, «Ignored» por Ignorado, «censused» -> vocabulario fijo;
- «Montevidéu», «Treinta y Três» -> los lugares de Uruguay no se traducen, y los 19 departamentos
  se VERIFICAN por código (si cambia uno, la traducción no se entrega);
- etiquetas en inglés dentro de un texto en francés -> la instrucción se arma POR IDIOMA: cada
  idioma ve solo sus ejemplos y su vocabulario;
- una traducción que no pasa la verificación se pide UNA vez más antes de caer a español.

Vuelta final: 45 de 45 entregadas y, repitiendo dos textos difíciles 4 veces por idioma, 0
defectos en 24. Costo de todas las vueltas: 252 llamadas al modelo barato, unos USD 0,29.
La prueba de punta a punta de 12 preguntas NO se repitió con la instrucción final.

## Interfaz en los tres idiomas

Carlos, tras el primer despliegue: «cambié a inglés, todo sigue en español». Solo se habían
traducido las respuestas. `app/static/i18n.js` traduce la INTERFAZ en el navegador, como en el
Observatorio: la página se mantiene en español y cada texto se reemplaza por su traducción,
buscándolo por su forma en español (137 textos fijos + patrones para los que llevan una parte
variable). Cubre encabezado, portada, selector de censo, ejemplos, tarjeta de respuesta, mapa,
gráfico, ayuda «Cómo funciona», pie, anuncios para lector de pantalla, mensajes de error y de
tope de consultas. Las cifras de la tarjeta toman el formato del idioma (13,709 / 13 709).

Verificación sin modelo, en navegador: `verificar_interfaz.js` (salida en `corrida_interfaz.txt`
e `interfaz.json`). Recorre portada, seis preguntas, ayuda, diccionario y documentación en los
cuatro idiomas. Resultado: en inglés y francés, 0 textos de interfaz iguales al español; ida y
vuelta a español exacta; sin errores de JavaScript. En portugués se listan 6 textos iguales
porque se escriben igual («Censo», «Copiar»). Accesibilidad: 129 controles, 0 fallas
(`../accesibilidad_20261217/corrida_interfaz_idiomas.txt`). pytest 679; capa A 255.

Documentación de cada censo: traducida después (`datos/i18n_documentacion.py`, 46 textos de los
cuatro censos, escritos dentro de `i18n.js`; hay un test que falla si un texto de la
documentación queda sin traducción). El verificador abre la documentación de los cuatro censos
en cada idioma. De ella solo queda en español el nombre oficial del censo, que es nombre propio.

Sigue en español, a propósito y declarado con `lang="es"`: el diccionario de variables, los
nombres de columna (tabla de datos, título del gráfico) y el Excel. Una tarjeta ya respondida no cambia sus cifras ni su texto al cambiar de idioma.

## Falta

- La interfaz (botones, ayuda, pie, documentación, diccionario) sigue en español:
  `inventario.json` tiene los textos relevados para la etapa siguiente.
- Los mensajes de error de conexión y de tope de gasto salen en español.

## Diccionarios de variables traducidos (17-dic-2026, tarde)

`datos/i18n_diccionarios.py` tradujo los textos de los cuatro diccionarios (1996: 2.553,
2004: 111, 2011: 493, 2023: 785) a inglés, francés y portugués: 302 llamadas al modelo
chico, USD 0,93 (`usage_diccionarios.jsonl`, tarifas de septiembre). Las 11.826
traducciones pasaron la verificación por código (no vacías, mismos números); ninguna quedó
sin traducir (`diccionarios_corrida.txt`). Dos se corrigieron a mano por vocabulario
(1996: «people» → «persons»; «Domicílios privados» → «Agregados familiares privados»).
Recorrido en navegador de los doce diccionarios: `diccionarios_navegador.txt` (los «rastros
de español» que marca en francés son falsos: «de la» también es francés).
No se cotejó contra las versiones oficiales en inglés y francés de las clasificaciones
internacionales (CIUO-88, CIIU): son traducciones del texto en español del INE.

## Revisión completa de los diccionarios traducidos (17-dic-2026, noche)

La primera traducción (hecha por el modelo chico, censo por censo) pasó el control automático
pero NO estaba bien: una auditoría mostró 289 textos con dos o tres traducciones distintas
según el censo y errores de sentido. Se revisó entera:

- **Quién revisó:** nueve revisores (tres por idioma), cada uno leyó línea por línea un tercio
  de los 3.631 textos distintos con su contexto (variable, papel, censo) y todas las
  traducciones existentes. No se usó el modelo de traducción para revisar.
- **Material:** `revision_diccionarios/revisar_<idioma>_<n>.tsv` (lo que leyeron) y
  `correcciones_<idioma>_<n>.tsv` (lo que corrigieron, con el motivo de cada cambio).
- **Resultado:** 2.634 líneas de corrección (inglés 1.097, francés 928, portugués 609);
  93 marcadas como duda, leídas una por una. 0 rechazadas por el control automático.
  En las tablas publicadas cambian 3.050 de las 11.826 traducciones.
- **Coherencia entre tramos** (`ajustes_finales.py`): valores literales de la base sin
  traducir, instituciones uruguayas con su nombre, una sola sigla por idioma para «no
  clasificado bajo otros epígrafes», «Posição na ocupação» en portugués.
- **Estructura nueva:** una tabla común por idioma (`datos/i18n/diccionario_<idioma>.json`),
  de la que salen las cuatro tablas de la página: un texto no puede tener dos traducciones.
- **Controles permanentes** (tests): completo, una sola traducción por texto, vocabulario
  fijo, nombres técnicos y valores guardados idénticos al español, mismos números.
- **Lo que NO se hizo:** cotejar contra las ediciones oficiales en inglés y francés de
  CIUO-88 y CIIU Rev. 3 (no están en el servidor); los revisores usaron los títulos oficiales
  de memoria donde correspondía. No hubo revisión por hablantes nativos.
- **Hallazgo en el original:** el clasificador de ocupaciones de 1996 dice «Piloto de
  carretas de automóviles» (por «carreras»); se tradujo por el sentido y el español no se tocó.

## Cambio de idioma con respuestas en pantalla — prueba con el traductor real

`prueba_cambio_idioma.py` / `.txt`: dos respuestas (2023 y 2011 con tabla) pasadas a los tres
idiomas con `origen='es'`: VERDE. No se recalcula la consulta (solo llamadas de traducción),
mismos dígitos, y la vuelta al español no hace ninguna llamada.
