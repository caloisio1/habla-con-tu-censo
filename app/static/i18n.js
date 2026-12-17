// i18n.js — La interfaz en inglés, francés y portugués.
//
// La página se escribe y se mantiene en español. Este archivo la traduce en el navegador:
// recorre el documento y reemplaza cada texto de la INTERFAZ por su traducción, buscándolo
// por su forma en español. En español no hace nada.
//
//   · T: textos fijos, por coincidencia exacta (botones, títulos, ayuda, pie, avisos).
//   · R: textos con una parte variable («Ver tabla de datos (62 filas)»), por patrón.
//
// Lo que NO traduce: el texto de la respuesta (lo traduce el servidor, con las cifras
// verificadas: comun/idiomas.py), los datos (tabla, mapa, gráfico), el diccionario de
// variables y la pregunta que escribió la persona. Como un texto solo se cambia si
// coincide entero con una entrada, lo que no está acá queda como está.
//
// Cada nodo guarda su texto original en español: al cambiar de idioma se parte siempre
// de ahí, nunca de una traducción anterior (pasar por inglés no deja nada trabado).
(function(){
'use strict';
const IDIOMAS = ['es', 'en', 'fr', 'pt'];
const I = {en: 0, fr: 1, pt: 2};

// español: [inglés, francés, portugués]
const T = {
  // ── encabezado y portada
  'Saltar al contenido': ['Skip to content', 'Aller au contenu', 'Ir para o conteúdo'],
  'Cómo funciona': ['How it works', 'Comment ça marche', 'Como funciona'],
  'Idioma de las respuestas': ['Language', 'Langue', 'Idioma'],
  'Censos de Uruguay · Microdatos oficiales del INE': ['Censuses of Uruguay · Official INE microdata', 'Recensements de l’Uruguay · Microdonnées officielles de l’INE', 'Censos do Uruguai · Microdados oficiais do INE'],
  'Preguntá. El Censo responde con datos reales.': ['Ask. The Census answers with real data.', 'Posez votre question. Le recensement répond avec des données réelles.', 'Pergunte. O Censo responde com dados reais.'],
  'Elegí el censo —1996, 2004, 2011 o 2023— y preguntá en español. Cada respuesta cita su fuente y muestra la consulta exacta que la generó.': [
    'Choose a census —1996, 2004, 2011 or 2023— and ask in English. Every answer cites its source and shows the exact query that produced it.',
    'Choisissez le recensement —1996, 2004, 2011 ou 2023— et posez votre question en français. Chaque réponse cite sa source et montre la requête exacte qui l’a produite.',
    'Escolha o censo —1996, 2004, 2011 ou 2023— e pergunte em português. Cada resposta cita a fonte e mostra a consulta exata que a gerou.'],
  'Hacé tu pregunta': ['Ask your question', 'Posez votre question', 'Faça a sua pergunta'],
  'Censo a consultar': ['Census to query', 'Recensement à consulter', 'Censo a consultar'],
  'Censo': ['Census', 'Recensement', 'Censo'],
  'Preguntar': ['Ask', 'Demander', 'Perguntar'],
  'Por ejemplo: ¿Cuánta gente vive en Salto?': ['For example: How many people live in Salto?', 'Par exemple : Combien de personnes vivent à Salto ?', 'Por exemplo: Quantas pessoas vivem em Salto?'],
  'Diccionario de variables': ['Variable dictionary', 'Dictionnaire des variables', 'Dicionário de variáveis'],
  'Buscar en el diccionario': ['Search the dictionary', 'Chercher dans le dictionnaire', 'Buscar no dicionário'],
  'Variable, etiqueta o valor…': ['Variable, label or value…', 'Variable, libellé ou valeur…', 'Variável, rótulo ou valor…'],
  'Probá con un ejemplo': ['Try an example', 'Essayez avec un exemple', 'Experimente com um exemplo'],
  'Documentación': ['Documentation', 'Documentation', 'Documentação'],
  'Presentación': ['Introduction', 'Présentation', 'Apresentação'],
  'Pregunta al censo': ['Question to the census', 'Question au recensement', 'Pergunta ao censo'],
  'Escribí tu pregunta al Censo': ['Type your question to the Census', 'Écrivez votre question au recensement', 'Escreva a sua pergunta ao Censo'],
  'Escribí tu pregunta': ['Type your question', 'Écrivez votre question', 'Escreva a sua pergunta'],
  'Tu pregunta': ['Your question', 'Votre question', 'A sua pergunta'],
  'Respuestas': ['Answers', 'Réponses', 'Respostas'],
  'Referencia del censo': ['Census reference', 'Référence du recensement', 'Referência do censo'],
  'Cerrar': ['Close', 'Fermer', 'Fechar'],
  'Habla con tu Censo — Censos de Uruguay de 1996, 2004, 2011 y 2023': ['Habla con tu Censo — Censuses of Uruguay: 1996, 2004, 2011 and 2023', 'Habla con tu Censo — Recensements de l’Uruguay : 1996, 2004, 2011 et 2023', 'Habla con tu Censo — Censos do Uruguai de 1996, 2004, 2011 e 2023'],
  'Instituto Nacional de Estadística — Uruguay': ['National Institute of Statistics (INE) — Uruguay', 'Institut national de statistique (INE) — Uruguay', 'Instituto Nacional de Estatística (INE) — Uruguai'],
  'UNFPA — Fondo de Población de las Naciones Unidas': ['UNFPA — United Nations Population Fund', 'UNFPA — Fonds des Nations Unies pour la population', 'UNFPA — Fundo de População das Nações Unidas'],
  'Habla con tu Censo — el Censo de Uruguay en lenguaje natural': ['Habla con tu Censo — the Census of Uruguay in natural language', 'Habla con tu Censo — le recensement de l’Uruguay en langage naturel', 'Habla con tu Censo — o Censo do Uruguai em linguagem natural'],
  'Código abierto en GitHub (se abre en una pestaña nueva)': ['Open source on GitHub (opens in a new tab)', 'Code ouvert sur GitHub (s’ouvre dans un nouvel onglet)', 'Código aberto no GitHub (abre em uma nova aba)'],

  // ── pie
  'Fuente de los datos': ['Data source', 'Source des données', 'Fonte dos dados'],
  'Microdatos publicados por el Instituto Nacional de Estadística.': ['Microdata published by the National Institute of Statistics (INE).', 'Microdonnées publiées par l’Institut national de statistique (INE).', 'Microdados publicados pelo Instituto Nacional de Estatística (INE).'],
  'Resguardo estadístico': ['Statistical safeguards', 'Protection statistique', 'Proteção estatística'],
  'Solo se publican resultados agregados. Las celdas de 1 a 4 casos se suprimen automáticamente, en tablas y en mapas.': [
    'Only aggregate results are published. Cells with 1 to 4 cases are suppressed automatically, in tables and maps.',
    'Seuls des résultats agrégés sont publiés. Les cellules de 1 à 4 cas sont supprimées automatiquement, dans les tableaux et les cartes.',
    'Só são publicados resultados agregados. As células de 1 a 4 casos são suprimidas automaticamente, em tabelas e mapas.'],
  'Transparencia': ['Transparency', 'Transparence', 'Transparência'],
  'Cada respuesta muestra la consulta SQL ejecutada.': ['Every answer shows the SQL query that was run.', 'Chaque réponse montre la requête SQL exécutée.', 'Cada resposta mostra a consulta SQL executada.'],
  'Código abierto en GitHub': ['Open source on GitHub', 'Code ouvert sur GitHub', 'Código aberto no GitHub'],
  '(se abre en una pestaña nueva)': ['(opens in a new tab)', '(s’ouvre dans un nouvel onglet)', '(abre em uma nova aba)'],
  'Responsable de la herramienta': ['Responsible for the tool', 'Responsable de l’outil', 'Responsável pela ferramenta'],
  'Fondo de Población de las Naciones Unidas': ['United Nations Population Fund', 'Fonds des Nations Unies pour la population', 'Fundo de População das Nações Unidas'],
  'Dirección: Luis Piera 1992, oficinas 212 a 214, Edificio Mercosur': ['Address: Luis Piera 1992, offices 212 to 214, Edificio Mercosur', 'Adresse : Luis Piera 1992, bureaux 212 à 214, Edificio Mercosur', 'Endereço: Luis Piera 1992, salas 212 a 214, Edificio Mercosur'],
  'Teléfono: +598 2418 6380 al 82': ['Phone: +598 2418 6380 to 82', 'Téléphone : +598 2418 6380 à 82', 'Telefone: +598 2418 6380 a 82'],
  'Horario de atención: lunes a jueves de 9:00 a 17:00 y viernes de 9:00 a 13:00': ['Opening hours: Monday to Thursday 9:00 to 17:00, Friday 9:00 to 13:00', 'Horaires : du lundi au jeudi de 9 h à 17 h et le vendredi de 9 h à 13 h', 'Horário de atendimento: segunda a quinta das 9:00 às 17:00 e sexta das 9:00 às 13:00'],
  'Organismo productor de los datos': ['Producer of the data', 'Organisme producteur des données', 'Órgão produtor dos dados'],
  'Instituto Nacional de Estadística': ['National Institute of Statistics', 'Institut national de statistique', 'Instituto Nacional de Estatística'],
  'Dirección: Santiago de Liniers 1280': ['Address: Santiago de Liniers 1280', 'Adresse : Santiago de Liniers 1280', 'Endereço: Santiago de Liniers 1280'],
  'Teléfono: +598 2902 7303': ['Phone: +598 2902 7303', 'Téléphone : +598 2902 7303', 'Telefone: +598 2902 7303'],
  'Horario de atención: lunes a viernes de 9:00 a 17:00': ['Opening hours: Monday to Friday 9:00 to 17:00', 'Horaires : du lundi au vendredi de 9 h à 17 h', 'Horário de atendimento: segunda a sexta das 9:00 às 17:00'],
  'Instagram de UNFPA Uruguay (se abre en una pestaña nueva)': ['UNFPA Uruguay on Instagram (opens in a new tab)', 'Instagram de l’UNFPA Uruguay (s’ouvre dans un nouvel onglet)', 'Instagram do UNFPA Uruguai (abre em uma nova aba)'],
  'X de UNFPA Uruguay (se abre en una pestaña nueva)': ['UNFPA Uruguay on X (opens in a new tab)', 'X de l’UNFPA Uruguay (s’ouvre dans un nouvel onglet)', 'X do UNFPA Uruguai (abre em uma nova aba)'],
  'Instagram del INE Uruguay (se abre en una pestaña nueva)': ['INE Uruguay on Instagram (opens in a new tab)', 'Instagram de l’INE Uruguay (s’ouvre dans un nouvel onglet)', 'Instagram do INE Uruguai (abre em uma nova aba)'],
  'X del INE Uruguay (se abre en una pestaña nueva)': ['INE Uruguay on X (opens in a new tab)', 'X de l’INE Uruguay (s’ouvre dans un nouvel onglet)', 'X do INE Uruguai (abre em uma nova aba)'],
  'En el Censo 2023, los totales estimados de personas y hogares usan los pesos del INE. Las cifras de la tabla de viviendas corresponden a recuentos sin ponderar.': [
    'In the 2023 Census, the estimated totals of people and households use INE’s weights. The figures in the dwellings table are unweighted counts.',
    'Dans le Recensement de 2023, les totaux estimés de personnes et de ménages utilisent les poids de l’INE. Les chiffres du tableau des logements sont des dénombrements non pondérés.',
    'No Censo de 2023, os totais estimados de pessoas e de lares usam os pesos do INE. Os números da tabela de moradias correspondem a contagens não ponderadas.'],

  // ── ayuda «Cómo funciona»
  'Una respuesta que podés verificar, en cuatro pasos.': ['An answer you can verify, in four steps.', 'Une réponse que vous pouvez vérifier, en quatre étapes.', 'Uma resposta que você pode verificar, em quatro passos.'],
  '— la escribís en español, como hablarías con una persona, y elegís el censo (1996, 2004, 2011 o 2023).': [
    '— you write it in English, as you would talk to a person, and choose the census (1996, 2004, 2011 or 2023).',
    '— vous l’écrivez en français, comme vous parleriez à une personne, et vous choisissez le recensement (1996, 2004, 2011 ou 2023).',
    '— você escreve em português, como falaria com uma pessoa, e escolhe o censo (1996, 2004, 2011 ou 2023).'],
  'Verificamos la consulta': ['We check the query', 'Nous vérifions la requête', 'Verificamos a consulta'],
  '— un sistema de inteligencia artificial convierte tu pregunta en una consulta a los datos. No ve los datos de las personas y puede interpretar mal lo que preguntaste. Antes de ejecutarla, comprobamos automáticamente que la consulta sea segura.': [
    '— an artificial intelligence system turns your question into a query on the data. It does not see people’s data and may misinterpret what you asked. Before running it, we automatically check that the query is safe.',
    '— un système d’intelligence artificielle transforme votre question en une requête sur les données. Il ne voit pas les données des personnes et peut mal interpréter votre question. Avant de l’exécuter, nous vérifions automatiquement que la requête est sûre.',
    '— um sistema de inteligência artificial converte a sua pergunta em uma consulta aos dados. Ele não vê os dados das pessoas e pode interpretar mal o que você perguntou. Antes de executá-la, verificamos automaticamente que a consulta é segura.'],
  'Datos reales': ['Real data', 'Données réelles', 'Dados reais'],
  '— la consulta se corre sobre los microdatos del censo elegido y las cifras salen de ahí. La inteligencia artificial no las calcula: solo redacta el texto a partir del resultado. Las celdas de 1 a 4 casos se suprimen.': [
    '— the query runs on the microdata of the chosen census and the figures come from there. The artificial intelligence does not calculate them: it only writes the text from the result. Cells with 1 to 4 cases are suppressed.',
    '— la requête est exécutée sur les microdonnées du recensement choisi et les chiffres en proviennent. L’intelligence artificielle ne les calcule pas : elle rédige seulement le texte à partir du résultat. Les cellules de 1 à 4 cas sont supprimées.',
    '— a consulta é executada sobre os microdados do censo escolhido e os números saem daí. A inteligência artificial não os calcula: apenas redige o texto a partir do resultado. As células de 1 a 4 casos são suprimidas.'],
  'Podés verificar la respuesta': ['You can verify the answer', 'Vous pouvez vérifier la réponse', 'Você pode verificar a resposta'],
  '— te mostramos la fuente y, cuando la respuesta trae cifras, la consulta exacta que se ejecutó para obtenerlas.': [
    '— we show you the source and, when the answer includes figures, the exact query that was run to obtain them.',
    '— nous vous montrons la source et, lorsque la réponse contient des chiffres, la requête exacte exécutée pour les obtenir.',
    '— mostramos a fonte e, quando a resposta traz números, a consulta exata que foi executada para obtê-los.'],
  '¿Qué significa «estimación ponderada»?': ['What does “weighted estimate” mean?', 'Que signifie « estimation pondérée » ?', 'O que significa «estimativa ponderada»?'],
  'El Censo 2023 no llegó a todas las personas y hogares. Para tener en cuenta a quienes quedaron fuera del relevamiento, el INE asignó un peso a cada registro. Ese peso indica cuánto representa en el total estimado.': [
    'The 2023 Census did not reach every person and household. To account for those left out of the enumeration, INE assigned a weight to each record. That weight indicates how much the record represents in the estimated total.',
    'Le Recensement de 2023 n’a pas atteint toutes les personnes ni tous les ménages. Pour tenir compte de ceux qui n’ont pas été recensés, l’INE a attribué un poids à chaque enregistrement. Ce poids indique ce que l’enregistrement représente dans le total estimé.',
    'O Censo de 2023 não alcançou todas as pessoas e lares. Para levar em conta quem ficou fora do levantamento, o INE atribuiu um peso a cada registro. Esse peso indica quanto o registro representa no total estimado.'],
  'Por ejemplo, en Uruguay se registraron 1.255.062 hogares. Al aplicar los pesos del INE, se estima que había 1.376.921 hogares. Ambas cifras incluyen los hogares en viviendas particulares y en viviendas colectivas.': [
    'For example, 1,255,062 households were recorded in Uruguay. Applying INE’s weights, there were an estimated 1,376,921 households. Both figures include households in private dwellings and in collective dwellings.',
    'Par exemple, 1 255 062 ménages ont été enregistrés en Uruguay. En appliquant les poids de l’INE, on estime qu’il y avait 1 376 921 ménages. Les deux chiffres incluent les ménages des logements particuliers et des logements collectifs.',
    'Por exemplo, no Uruguai foram registrados 1.255.062 lares. Ao aplicar os pesos do INE, estima-se que havia 1.376.921 lares. Os dois números incluem os lares em moradias particulares e em moradias coletivas.'],

  // ── tarjeta de respuesta
  'Generando la consulta…': ['Generating the query…', 'Génération de la requête…', 'Gerando a consulta…'],
  'Validando la consulta…': ['Checking the query…', 'Vérification de la requête…', 'Validando a consulta…'],
  'Consultando los microdatos del censo…': ['Querying the census microdata…', 'Interrogation des microdonnées du recensement…', 'Consultando os microdados do censo…'],
  'Redactando la respuesta…': ['Writing the answer…', 'Rédaction de la réponse…', 'Redigindo a resposta…'],
  'Traduciendo la respuesta…': ['Translating the answer…', 'Traduction de la réponse…', 'Traduzindo a resposta…'],
  'Aviso:': ['Notice:', 'Avis :', 'Aviso:'],
  'personas': ['people', 'personnes', 'pessoas'],
  'hogares': ['households', 'ménages', 'lares'],
  'viviendas': ['dwellings', 'logements', 'moradias'],
  'Estimación ponderada': ['Weighted estimate', 'Estimation pondérée', 'Estimativa ponderada'],
  'Recuento sin ponderar': ['Unweighted count', 'Dénombrement non pondéré', 'Contagem não ponderada'],
  'Conteo exacto': ['Exact count', 'Dénombrement exact', 'Contagem exata'],
  'Copiar respuesta': ['Copy answer', 'Copier la réponse', 'Copiar resposta'],
  'Copiado': ['Copied', 'Copié', 'Copiado'],
  'Copiado.': ['Copied.', 'Copié.', 'Copiado.'],
  'No se pudo copiar': ['Could not copy', 'Copie impossible', 'Não foi possível copiar'],
  'No se pudo copiar.': ['Could not copy.', 'Copie impossible.', 'Não foi possível copiar.'],
  'Ver SQL ejecutado': ['View the SQL that was run', 'Voir le SQL exécuté', 'Ver o SQL executado'],
  'Copiar': ['Copy', 'Copier', 'Copiar'],
  'Copiar el SQL': ['Copy the SQL', 'Copier le SQL', 'Copiar o SQL'],
  'Descargar la tabla en Excel': ['Download the table as Excel', 'Télécharger le tableau en Excel', 'Baixar a tabela em Excel'],
  'Descargado': ['Downloaded', 'Téléchargé', 'Baixado'],
  'Excel descargado.': ['Excel downloaded.', 'Excel téléchargé.', 'Excel baixado.'],
  'No se pudo generar': ['Could not generate', 'Génération impossible', 'Não foi possível gerar'],
  'No se pudo generar el Excel.': ['The Excel file could not be generated.', 'Le fichier Excel n’a pas pu être généré.', 'Não foi possível gerar o Excel.'],
  'Opciones para precisar la consulta': ['Options to refine the question', 'Options pour préciser la question', 'Opções para precisar a consulta'],
  'Sugerencias': ['Suggestions', 'Suggestions', 'Sugestões'],
  'Saltar el mapa': ['Skip the map', 'Passer la carte', 'Pular o mapa'],
  'Ver tabla de datos': ['View data table', 'Voir le tableau de données', 'Ver tabela de dados'],
  'sin dato publicable': ['no publishable data', 'pas de donnée publiable', 'sem dado publicável'],
  'sin dato': ['no data', 'sans donnée', 'sem dado'],
  'Pasá el cursor por una zona del mapa, tocala o llegá con Tab para ver su valor.': ['Hover over an area of the map, tap it or reach it with Tab to see its value.', 'Survolez une zone de la carte, touchez-la ou atteignez-la avec Tab pour voir sa valeur.', 'Passe o cursor por uma área do mapa, toque nela ou chegue com Tab para ver o valor.'],
  'Suprimido por confidencialidad: de 1 a 4 casos.': ['Suppressed for confidentiality: 1 to 4 cases.', 'Supprimé par confidentialité : de 1 à 4 cas.', 'Suprimido por confidencialidade: de 1 a 4 casos.'],
  'Acercar el mapa': ['Zoom in', 'Zoom avant', 'Aproximar o mapa'],
  'Alejar el mapa': ['Zoom out', 'Zoom arrière', 'Afastar o mapa'],
  'Mover el mapa': ['Move the map', 'Déplacer la carte', 'Mover o mapa'],
  'Mover el mapa hacia arriba': ['Move the map up', 'Déplacer la carte vers le haut', 'Mover o mapa para cima'],
  'Mover el mapa hacia la izquierda': ['Move the map left', 'Déplacer la carte vers la gauche', 'Mover o mapa para a esquerda'],
  'Mover el mapa hacia abajo': ['Move the map down', 'Déplacer la carte vers le bas', 'Mover o mapa para baixo'],
  'Mover el mapa hacia la derecha': ['Move the map right', 'Déplacer la carte vers la droite', 'Mover o mapa para a direita'],
  'Tabla de la respuesta': ['Table in the answer', 'Tableau de la réponse', 'Tabela da resposta'],
  'No se pudo cargar el diccionario.': ['The dictionary could not be loaded.', 'Le dictionnaire n’a pas pu être chargé.', 'Não foi possível carregar o dicionário.'],
  'No se pudo cargar la documentación.': ['The documentation could not be loaded.', 'La documentation n’a pas pu être chargée.', 'Não foi possível carregar a documentação.'],
  'No se pudo responder la consulta.': ['The question could not be answered.', 'Il n’a pas été possible de répondre à la question.', 'Não foi possível responder à consulta.'],
  'Hubo un problema de conexión. Probá de nuevo en unos segundos.': ['There was a connection problem. Try again in a few seconds.', 'Un problème de connexion est survenu. Réessayez dans quelques secondes.', 'Houve um problema de conexão. Tente de novo em alguns segundos.'],
  'Hay demasiadas consultas desde esta conexión. Esperá un minuto y volvé a preguntar. Si estás en una red compartida (un liceo, una oficina), el límite se cuenta para toda la red.': [
    'There are too many questions from this connection. Wait a minute and ask again. If you are on a shared network (a school, an office), the limit counts for the whole network.',
    'Il y a trop de questions depuis cette connexion. Attendez une minute et reposez votre question. Si vous êtes sur un réseau partagé (un lycée, un bureau), la limite s’applique à tout le réseau.',
    'Há consultas demais a partir desta conexão. Espere um minuto e pergunte de novo. Se você está em uma rede compartilhada (uma escola, um escritório), o limite conta para toda a rede.'],
  // mensajes que arma el servidor cuando algo falla (app/main.py, _error_publico)
  'La consulta tardó demasiado y se cortó. Suele pasar con preguntas muy abiertas: probá acotarla (un departamento, una localidad, un año) y volvé a intentar.': [
    'The query took too long and was cut off. This usually happens with very open questions: try narrowing it (a department, a locality, a year) and ask again.',
    'La requête a pris trop de temps et a été interrompue. Cela arrive avec des questions très ouvertes : essayez de la restreindre (un département, une localité, une année) et réessayez.',
    'A consulta demorou demais e foi interrompida. Costuma acontecer com perguntas muito abertas: tente delimitá-la (um departamento, uma localidade, um ano) e tente de novo.'],
  'Esta pregunta pide demasiadas cosas a la vez y no pudimos armarla. Probá dividirla en partes: por ejemplo, pedí primero dos o tres de los indicadores y después el resto.': [
    'This question asks for too many things at once and we could not build it. Try splitting it: for example, ask first for two or three of the indicators and then for the rest.',
    'Cette question demande trop de choses à la fois et nous n’avons pas pu la construire. Essayez de la diviser : par exemple, demandez d’abord deux ou trois indicateurs, puis le reste.',
    'Esta pergunta pede coisas demais de uma vez e não conseguimos montá-la. Tente dividi-la: por exemplo, peça primeiro dois ou três dos indicadores e depois o resto.'],
  'El servicio de IA que usa esta herramienta no está respondiendo. No es un problema de tu pregunta.': [
    'The AI service this tool uses is not responding. It is not a problem with your question.',
    'Le service d’IA utilisé par cet outil ne répond pas. Ce n’est pas un problème lié à votre question.',
    'O serviço de IA que esta ferramenta usa não está respondendo. Não é um problema da sua pergunta.'],
  'No se pudo completar la consulta. Probá reformular la pregunta o intentar de nuevo en unos segundos.': [
    'The query could not be completed. Try rephrasing the question or try again in a few seconds.',
    'La requête n’a pas pu aboutir. Essayez de reformuler la question ou réessayez dans quelques secondes.',
    'Não foi possível concluir a consulta. Tente reformular a pergunta ou tente de novo em alguns segundos.'],

  // ── documentación y diccionario
  'Cómo se cuenta': ['How things are counted', 'Comment on compte', 'Como se conta'],
  'Mapas disponibles': ['Available maps', 'Cartes disponibles', 'Mapas disponíveis'],
  'Advertencias de este censo': ['Notes on this census', 'Avertissements sur ce recensement', 'Advertências deste censo'],
  'Consideraciones importantes': ['Important considerations', 'Considérations importantes', 'Considerações importantes'],
  'Códigos de la variable': ['Codes of the variable', 'Codes de la variable', 'Códigos da variável'],
  'perdido': ['missing', 'manquant', 'ausente'],
  'variables': ['variables', 'variables', 'variáveis'],
  'Sin lista de códigos: es un valor numérico o de texto libre.': ['No code list: it is a numeric or free-text value.', 'Pas de liste de codes : c’est une valeur numérique ou de texte libre.', 'Sem lista de códigos: é um valor numérico ou de texto livre.'],
  'Ninguna variable coincide con la búsqueda.': ['No variable matches the search.', 'Aucune variable ne correspond à la recherche.', 'Nenhuma variável coincide com a busca.'],

  // ── ejemplos (al tocarlos se envía la pregunta en español, que es como está probada)
  '¿Cómo se distribuye la población por nivel educativo?': ['How is the population distributed by educational level?', 'Comment la population se répartit-elle par niveau d’éducation ?', 'Como a população se distribui por nível educacional?'],
  '¿Qué porcentaje de hogares tenía computadora?': ['What percentage of households had a computer?', 'Quel pourcentage de ménages avait un ordinateur ?', 'Que porcentagem de lares tinha computador?'],
  '¿Cuántas viviendas estaban desocupadas?': ['How many dwellings were vacant?', 'Combien de logements étaient vacants ?', 'Quantas moradias estavam desocupadas?'],
  '¿Cuántas personas vivían en cada departamento?': ['How many people lived in each department?', 'Combien de personnes vivaient dans chaque département ?', 'Quantas pessoas viviam em cada departamento?'],
  '¿Cuántas personas vivían en asentamientos irregulares?': ['How many people lived in informal settlements?', 'Combien de personnes vivaient dans des quartiers informels ?', 'Quantas pessoas viviam em assentamentos irregulares?'],
  '¿Cuántas viviendas estaban desocupadas y por qué motivo?': ['How many dwellings were vacant, and why?', 'Combien de logements étaient vacants, et pour quelle raison ?', 'Quantas moradias estavam desocupadas e por qual motivo?'],
  '¿Cuál es la distribución de la población por sexo?': ['What is the distribution of the population by sex?', 'Quelle est la répartition de la population par sexe ?', 'Qual é a distribuição da população por sexo?'],
  '¿Cuánta gente vive en Paso de los Toros?': ['How many people live in Paso de los Toros?', 'Combien de personnes vivent à Paso de los Toros ?', 'Quantas pessoas vivem em Paso de los Toros?'],
  'Porcentaje de afrodescendientes por departamento': ['Percentage of Afro-descendants by department', 'Pourcentage d’afrodescendants par département', 'Porcentagem de afrodescendentes por departamento'],
  'Porcentaje de niños de 5 años o menos por barrio de Montevideo': ['Percentage of children aged 5 or under by neighbourhood of Montevideo', 'Pourcentage d’enfants de 5 ans ou moins par quartier de Montevideo', 'Porcentagem de crianças de 5 anos ou menos por bairro de Montevideo'],
  'Cantidad de hogares con 2 o más NBI por sección censal': ['Number of households with 2 or more unmet basic needs (NBI) by census section', 'Nombre de ménages avec 2 besoins essentiels non satisfaits (NBI) ou plus par section de recensement', 'Quantidade de lares com 2 ou mais NBI por seção censitária'],
  '¿Cuántas personas viven en Paso de los Toros?': ['How many people live in Paso de los Toros?', 'Combien de personnes vivent à Paso de los Toros ?', 'Quantas pessoas vivem em Paso de los Toros?'],
  '¿Qué porcentaje de la población es afrodescendiente?': ['What percentage of the population is Afro-descendant?', 'Quel pourcentage de la population est afrodescendant ?', 'Que porcentagem da população é afrodescendente?'],
  '¿Cuántas viviendas desocupadas hay?': ['How many vacant dwellings are there?', 'Combien de logements vacants y a-t-il ?', 'Quantas moradias desocupadas há?'],
  'Porcentaje de afrodescendientes por barrio de Montevideo': ['Percentage of Afro-descendants by neighbourhood of Montevideo', 'Pourcentage d’afrodescendants par quartier de Montevideo', 'Porcentagem de afrodescendentes por bairro de Montevideo'],
};

// Nombre de un censo en cada idioma: «Censo 2004 Fase 1» -> «2004 Census, Phase 1».
function censo(a, fase, l){
  const f = fase ? {en: ', Phase 1', fr: ', phase 1', pt: ', Fase 1'}[l] : '';
  return ({en: `${a} Census`, fr: `Recensement de ${a}`, pt: `Censo de ${a}`}[l]) + f;
}
const n = (v, l) => l === 'en' ? v.replace(/\./g, ',') : l === 'fr' ? v.replace(/\./g, '\u202f') : v;   // miles
const q = (s, l) => tr(s, l) || s;    // una parte que a su vez puede tener traducción

// Textos con una parte variable. Cada regla: patrón sobre el español + cómo se escribe.
const R = [
  [/^Censo (\d{4})( Fase 1)?$/, (m, l) => censo(m[1], m[2], l)],
  [/^Censo (\d{4})( Fase 1)?, INE Uruguay$/, (m, l) => censo(m[1], m[2], l) + ', INE Uruguay'],
  [/^Censo (\d{4})( Fase 1)? · INE$/, (m, l) => censo(m[1], m[2], l) + ' · INE'],
  [/^([\d.]+) de ([\d.]+)$/, (m, l) => ({en: `${n(m[1], l)} of ${n(m[2], l)}`, fr: `${n(m[1], l)} sur ${n(m[2], l)}`, pt: `${m[1]} de ${m[2]}`}[l])],
  [/^([\d.]+) de ([\d.]+) variables$/, (m, l) => ({en: `${n(m[1], l)} of ${n(m[2], l)} variables`, fr: `${n(m[1], l)} variables sur ${n(m[2], l)}`, pt: `${m[1]} de ${m[2]} variáveis`}[l])],
  [/^([\d.]+) filas?$/, (m, l) => { const u = m[1] === '1'; return {en: `${n(m[1], l)} ${u ? 'row' : 'rows'}`, fr: `${n(m[1], l)} ${u ? 'ligne' : 'lignes'}`, pt: `${m[1]} ${u ? 'linha' : 'linhas'}`}[l]; }],
  [/^Ver tabla de datos \(([\d.]+) filas?\)$/, (m, l) => { const u = m[1] === '1'; return {en: `View data table (${n(m[1], l)} ${u ? 'row' : 'rows'})`, fr: `Voir le tableau de données (${n(m[1], l)} ${u ? 'ligne' : 'lignes'})`, pt: `Ver tabela de dados (${m[1]} ${u ? 'linha' : 'linhas'})`}[l]; }],
  [/^([\d.]+) celdas? suprimidas?$/, (m, l) => { const u = m[1] === '1'; return {en: `${n(m[1], l)} suppressed ${u ? 'cell' : 'cells'}`, fr: `${n(m[1], l)} ${u ? 'cellule supprimée' : 'cellules supprimées'}`, pt: `${m[1]} ${u ? 'célula suprimida' : 'células suprimidas'}`}[l]; }],
  [/^Se muestran las primeras ([\d.]+) filas de ([\d.]+)\. El Excel las trae todas\.$/, (m, l) => ({en: `Showing the first ${n(m[1], l)} rows of ${n(m[2], l)}. The Excel file has all of them.`, fr: `Les ${n(m[1], l)} premières lignes sur ${n(m[2], l)} sont affichées. Le fichier Excel les contient toutes.`, pt: `São mostradas as primeiras ${m[1]} linhas de ${m[2]}. O Excel traz todas.`}[l])],
  [/^Mapa de ([\s\S]+)\. Los mismos datos están en la tabla que sigue al mapa\.$/, (m, l) => ({en: `Map of ${q(m[1], l)}. The same data is in the table that follows the map.`, fr: `Carte de ${q(m[1], l)}. Les mêmes données figurent dans le tableau qui suit la carte.`, pt: `Mapa de ${q(m[1], l)}. Os mesmos dados estão na tabela que segue o mapa.`}[l])],
  [/^Tabla de datos de «([\s\S]+)»( \(\d+\))?$/, (m, l) => ({en: `Data table for «${q(m[1], l)}»`, fr: `Tableau de données de «${q(m[1], l)}»`, pt: `Tabela de dados de «${q(m[1], l)}»`}[l]) + (m[2] || '')],
  [/^Tabla de la respuesta a «([\s\S]+)»( \(\d+\))?$/, (m, l) => ({en: `Table in the answer to «${q(m[1], l)}»`, fr: `Tableau de la réponse à «${q(m[1], l)}»`, pt: `Tabela da resposta a «${q(m[1], l)}»`}[l]) + (m[2] || '')],
  [/^SQL ejecutado para «([\s\S]+)»( \(\d+\))?$/, (m, l) => ({en: `SQL run for «${q(m[1], l)}»`, fr: `SQL exécuté pour «${q(m[1], l)}»`, pt: `SQL executado para «${q(m[1], l)}»`}[l]) + (m[2] || '')],
  [/^Códigos de la variable( \(\d+\))$/, (m, l) => T['Códigos de la variable'][I[l]] + m[1]],
  [/^([\s\S]+)\. ([\d.]+) categorías, máximo ([\d.,]+)\.$/, (m, l) => ({en: `${m[1]}. ${n(m[2], l)} categories, maximum ${m[3]}.`, fr: `${m[1]}. ${n(m[2], l)} catégories, maximum ${m[3]}.`, pt: `${m[1]}. ${m[2]} categorias, máximo ${m[3]}.`}[l])],
  [/^([\s\S]+): sin dato publicable$/, (m, l) => `${m[1]}: ${T['sin dato publicable'][I[l]]}`],
  [/^máx\. (.*) · (.*)$/, (m, l) => `${l === 'pt' ? 'máx.' : 'max.'} ${m[1]} · ${m[2]}`],
  [/^· sin dato publicable$/, (m, l) => `· ${T['sin dato publicable'][I[l]]}`],
  [/^([\s\S]+), sin dato publicable$/, (m, l) => `${m[1]}, ${T['sin dato publicable'][I[l]]}`],
  [/^(.+), ([\d.,]+ ?%?) (personas|hogares|viviendas)$/, (m, l) => `${m[1]}, ${m[2]} ${T[m[3]][I[l]]}`],
  // anuncios para lectores de pantalla
  [/^Respuesta a «([\s\S]*?)»: ([\s\S]*?)( Sigue un mapa y la tabla con los mismos datos\.| Sigue un gráfico y la tabla con los mismos datos\.)?$/, (m, l) => {
    const sigue = !m[3] ? '' : /mapa/.test(m[3])
      ? {en: ' A map and the table with the same data follow.', fr: ' Suivent une carte et le tableau avec les mêmes données.', pt: ' Seguem um mapa e a tabela com os mesmos dados.'}[l]
      : {en: ' A chart and the table with the same data follow.', fr: ' Suivent un graphique et le tableau avec les mêmes données.', pt: ' Seguem um gráfico e a tabela com os mesmos dados.'}[l];
    return ({en: `Answer to «${q(m[1], l)}»: `, fr: `Réponse à «${q(m[1], l)}» : `, pt: `Resposta a «${q(m[1], l)}»: `}[l]) + m[2] + sigue; }],
  [/^Aviso sobre «([\s\S]*?)»: ([\s\S]*)$/, (m, l) => ({en: `Notice about «${q(m[1], l)}»: `, fr: `Avis sur «${q(m[1], l)}» : `, pt: `Aviso sobre «${q(m[1], l)}»: `}[l]) + m[2]],
];

// Mensaje del tope de consultas (comun/presupuesto.py): trae el día o el mes de renovación.
const MESES = {enero: ['January', 'janvier', 'janeiro'], febrero: ['February', 'février', 'fevereiro'], marzo: ['March', 'mars', 'março'],
  abril: ['April', 'avril', 'abril'], mayo: ['May', 'mai', 'maio'], junio: ['June', 'juin', 'junho'], julio: ['July', 'juillet', 'julho'],
  agosto: ['August', 'août', 'agosto'], setiembre: ['September', 'septembre', 'setembro'], septiembre: ['September', 'septembre', 'setembro'],
  octubre: ['October', 'octobre', 'outubro'], noviembre: ['November', 'novembre', 'novembro'], diciembre: ['December', 'décembre', 'dezembro']};
const TOPE = /^Se agotó la cuota de consultas de este (día|mes)\. El servicio vuelve a responder preguntas nuevas (mañana a las 00:00|el (\d+) de (\w+)) \(hora de Uruguay\)\. Mientras tanto, las preguntas que ya se hicieron antes siguen contestándose al instante\.$/;
function tope(m, l){
  const dia = m[1] === 'día', mes = m[4] && MESES[m[4]] ? MESES[m[4]][I[l]] : m[4];
  const cuando = m[3]
    ? {en: `on ${mes} ${m[3]}`, fr: `le ${m[3]} ${mes}`, pt: `em ${m[3]} de ${mes}`}[l]
    : {en: 'tomorrow at 00:00', fr: 'demain à 00 h 00', pt: 'amanhã às 00:00'}[l];
  return {
    en: `The question quota for this ${dia ? 'day' : 'month'} has been used up. The service will answer new questions again ${cuando} (Uruguay time). In the meantime, questions that were asked before are still answered instantly.`,
    fr: `Le quota de questions de ce ${dia ? 'jour' : 'mois'} est épuisé. Le service répondra de nouveau aux nouvelles questions ${cuando} (heure de l’Uruguay). En attendant, les questions déjà posées continuent d’obtenir une réponse immédiate.`,
    pt: `A cota de consultas deste ${dia ? 'dia' : 'mês'} se esgotou. O serviço volta a responder perguntas novas ${cuando} (hora do Uruguai). Enquanto isso, as perguntas que já foram feitas antes continuam sendo respondidas na hora.`,
  }[l];
}

function tr(es, l, soloFijos){
  if (!(l in I)) return null;
  const k = es.replace(/\s+/g, ' ').trim();
  if (!k) return null;
  if (Object.prototype.hasOwnProperty.call(T, k)) return T[k][I[l]];
  const t = TOPE.exec(k); if (t) return tope(t, l);
  if (soloFijos) return null;
  for (const [re, f] of R){ const m = re.exec(k); if (m) return f(m, l); }
  return null;
}
// Traduce conservando los espacios de los bordes (separan el texto del ícono de al lado).
function trBordes(es, l, soloFijos){
  const t = tr(es, l, soloFijos);
  if (t === null) return null;
  return es.match(/^\s*/)[0] + t + es.match(/\s*$/)[0];
}

let idioma = 'es';
const ORIG = new WeakMap();   // nodo de texto -> su texto en español
const PUESTO = new WeakMap(); // nodo de texto -> lo último que escribió este traductor
const AORIG = new WeakMap();  // elemento -> {atributo: español}
const APUESTO = new WeakMap();
const ATRIBUTOS = ['aria-label', 'title', 'placeholder', 'alt'];
// Donde no se toca nada: la pregunta de la persona, el SQL, el mapa y lo que se anuncia
// (los anuncios se traducen antes de escribirlos, con CensoI18n.t).
const FUERA = '.qtext, pre, code, .leaflet-pane, #estado, script, style, textarea, [data-no-i18n]';
// Dentro del texto de una respuesta solo se cambia un párrafo ENTERO que sea un mensaje
// fijo de la interfaz (un error de conexión, el tope de consultas): nunca un pedazo.
const SOLO_FIJOS = '.answer';

function texto(nodo){
  const p = nodo.parentElement;
  if (!p || p.closest(FUERA)) return;
  const actual = nodo.nodeValue;
  // Si el texto no es el que dejó el traductor, lo cambió la página: es un original nuevo.
  if (!ORIG.has(nodo) || PUESTO.get(nodo) !== actual) ORIG.set(nodo, actual);
  const es = ORIG.get(nodo);
  const nuevo = idioma === 'es' ? es : (trBordes(es, idioma, !!p.closest(SOLO_FIJOS)) ?? es);
  PUESTO.set(nodo, nuevo);
  if (nuevo !== actual) nodo.nodeValue = nuevo;
}
function atributos(el){
  if (el.closest && el.closest('.leaflet-pane, script, style')) return;
  for (const a of ATRIBUTOS){
    if (!el.hasAttribute(a)) continue;
    const actual = el.getAttribute(a);
    const o = AORIG.get(el) || {}, p = APUESTO.get(el) || {};
    if (!(a in o) || p[a] !== actual) o[a] = actual;
    const nuevo = idioma === 'es' ? o[a] : (tr(o[a], idioma) ?? o[a]);
    p[a] = nuevo; AORIG.set(el, o); APUESTO.set(el, p);
    if (nuevo !== actual) el.setAttribute(a, nuevo);
  }
}
function recorrer(raiz){
  if (raiz.nodeType === 3) { texto(raiz); return; }
  if (raiz.nodeType !== 1) return;
  atributos(raiz);
  raiz.querySelectorAll('[aria-label],[title],[placeholder],[alt]').forEach(atributos);
  const w = document.createTreeWalker(raiz, NodeFilter.SHOW_TEXT);
  let nodo; while ((nodo = w.nextNode())) texto(nodo);
}
let TITULO_ES = null;
// Lo que sigue en español dentro de una página en otro idioma lo dice (WCAG 3.1.2): el
// diccionario de variables, la documentación, las tablas de datos y la pregunta escrita.
const EN_ESPANOL = '#dicc-body, #doc-body, .tablewrap, figure.graf figcaption, .gb-et';
function marcarEspanol(){
  document.querySelectorAll(EN_ESPANOL).forEach(e => {
    if (e.closest('.answer')) return;                    // la respuesta ya declara su idioma
    if (idioma === 'es') { if (e.dataset.langI18n) { e.removeAttribute('lang'); delete e.dataset.langI18n; } }
    else if (e.getAttribute('lang') !== 'es') { e.setAttribute('lang', 'es'); e.dataset.langI18n = '1'; }
  });
}
function aplicar(){
  document.documentElement.lang = idioma;
  if (TITULO_ES === null) TITULO_ES = document.title;
  document.title = idioma === 'es' ? TITULO_ES : (tr(TITULO_ES, idioma) || TITULO_ES);
  recorrer(document.body);
  marcarEspanol();
}

let observador = null;
function observar(){
  if (observador) return;
  observador = new MutationObserver(lista => {
    for (const m of lista){
      if (m.type === 'characterData') texto(m.target);
      else if (m.type === 'attributes') atributos(m.target);
      else m.addedNodes.forEach(recorrer);
    }
    if (idioma !== 'es') marcarEspanol();
  });
  observador.observe(document.body, {childList: true, subtree: true, characterData: true,
                                     attributes: true, attributeFilter: ATRIBUTOS});
}

window.CensoI18n = {
  idiomas: IDIOMAS,
  idioma: () => idioma,
  // Traduce un texto de la interfaz (para lo que se anuncia a un lector de pantalla).
  t: es => idioma === 'es' ? es : (tr(String(es), idioma) ?? es),
  fijar(l){
    idioma = IDIOMAS.includes(l) ? l : 'es';
    aplicar();
    // En español no hace falta mirar los cambios, salvo que haya que deshacer una traducción.
    if (idioma !== 'es' || observador) observar();
  },
  // Para las pruebas: qué entradas hay.
  _T: T,
};
})();
