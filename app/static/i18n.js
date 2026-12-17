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
  'Código abierto en GitHub (se abre en una pestaña nueva)': ['Open-source code on GitHub (opens in a new tab)', 'Code source en libre accès sur GitHub (s’ouvre dans un nouvel onglet)', 'Código aberto no GitHub (abre em uma nova aba)'],

  // ── pie
  'Fuente de los datos': ['Data source', 'Source des données', 'Fonte dos dados'],
  'Microdatos publicados por el Instituto Nacional de Estadística.': ['Microdata published by the Instituto Nacional de Estadística (INE).', 'Microdonnées publiées par l’Instituto Nacional de Estadística (INE).', 'Microdados publicados pelo Instituto Nacional de Estadística (INE).'],
  'Resguardo estadístico': ['Statistical confidentiality', 'Secret statistique', 'Sigilo estatístico'],
  'Solo se publican resultados agregados. Las celdas de 1 a 4 casos se suprimen automáticamente, en tablas y en mapas.': ['Only aggregated results are published. Cells containing 1 to 4 cases are automatically suppressed in both tables and maps.', 'Seuls les résultats agrégés sont publiés. Les cellules contenant de 1 à 4 cas sont automatiquement masquées dans les tableaux et sur les cartes.', 'São publicados apenas resultados agregados. As células que contêm de 1 a 4 casos são automaticamente suprimidas tanto nas tabelas quanto nos mapas.'],
  'Transparencia': ['Transparency', 'Transparence', 'Transparência'],
  'Cada respuesta muestra la consulta SQL ejecutada.': ['Each answer displays the SQL query used to generate it.', 'Chaque réponse affiche la requête SQL exécutée pour obtenir le résultat.', 'Cada resposta exibe a consulta SQL executada para obter o resultado.'],
  'Código abierto en GitHub': ['Open-source code on GitHub', 'Code source en libre accès sur GitHub', 'Código aberto no GitHub'],
  '(se abre en una pestaña nueva)': ['(opens in a new tab)', '(s’ouvre dans un nouvel onglet)', '(abre em uma nova aba)'],
  'Responsable de la herramienta': ['Organisation responsible for the tool', 'Organisme responsable de l’outil', 'Instituição responsável pela ferramenta'],
  'Fondo de Población de las Naciones Unidas': ['United Nations Population Fund', 'Fonds des Nations Unies pour la population', 'Fundo de População das Nações Unidas'],
  'Dirección: Luis Piera 1992, oficinas 212 a 214, Edificio Mercosur': ['Address: Luis Piera 1992, oficinas 212 a 214, Edificio Mercosur', 'Adresse : Luis Piera 1992, oficinas 212 a 214, Edificio Mercosur', 'Endereço: Luis Piera 1992, oficinas 212 a 214, Edificio Mercosur'],
  'Teléfono: +598 2418 6380 al 82': ['Telephone: +598 2418 6380–6382', 'Téléphone : +598 2418 6380 à 6382', 'Telefone: +598 2418 6380 a 6382'],
  'Horario de atención: lunes a jueves de 9:00 a 17:00 y viernes de 9:00 a 13:00': ['Office hours: Monday to Thursday from 9:00 am to 5:00 pm and Friday from 9:00 am to 1:00 pm', 'Horaires d’accueil : du lundi au jeudi de 9 h à 17 h et le vendredi de 9 h à 13 h', 'Horário de atendimento: de segunda a quinta-feira, das 9h às 17h, e às sextas-feiras, das 9h às 13h'],
  'Organismo productor de los datos': ['Data producer', 'Organisme producteur des données', 'Órgão produtor dos dados'],
  'Instituto Nacional de Estadística': ['Instituto Nacional de Estadística (National Institute of Statistics)', 'Instituto Nacional de Estadística (Institut national de statistique)', 'Instituto Nacional de Estadística (Instituto Nacional de Estatística)'],
  'Dirección: Santiago de Liniers 1280': ['Address: Santiago de Liniers 1280', 'Adresse : Santiago de Liniers 1280', 'Endereço: Santiago de Liniers 1280'],
  'Teléfono: +598 2902 7303': ['Telephone: +598 2902 7303', 'Téléphone : +598 2902 7303', 'Telefone: +598 2902 7303'],
  'Horario de atención: lunes a viernes de 9:00 a 17:00': ['Office hours: Monday to Friday from 9:00 am to 5:00 pm', 'Horaires d’accueil : du lundi au vendredi de 9 h à 17 h', 'Horário de atendimento: de segunda a sexta-feira, das 9h às 17h'],
  'Instagram de UNFPA Uruguay (se abre en una pestaña nueva)': ['UNFPA Uruguay on Instagram (opens in a new tab)', 'Instagram de l’UNFPA Uruguay (s’ouvre dans un nouvel onglet)', 'Instagram do UNFPA Uruguai (abre em uma nova aba)'],
  'X de UNFPA Uruguay (se abre en una pestaña nueva)': ['UNFPA Uruguay on X (opens in a new tab)', 'X de l’UNFPA Uruguay (s’ouvre dans un nouvel onglet)', 'X do UNFPA Uruguai (abre em uma nova aba)'],
  'Instagram del INE Uruguay (se abre en una pestaña nueva)': ['INE Uruguay on Instagram (opens in a new tab)', 'Instagram de l’INE Uruguay (s’ouvre dans un nouvel onglet)', 'Instagram do INE Uruguai (abre em uma nova aba)'],
  'X del INE Uruguay (se abre en una pestaña nueva)': ['INE Uruguay on X (opens in a new tab)', 'X de l’INE Uruguay (s’ouvre dans un nouvel onglet)', 'X do INE Uruguai (abre em uma nova aba)'],
  'En el Censo 2023, los totales estimados de personas y hogares usan los pesos del INE. Las cifras de la tabla de viviendas corresponden a recuentos sin ponderar.': [
    'In the 2023 Census, the estimated totals for persons and households are calculated using the weights provided by INE. The figures in the dwellings table correspond to unweighted counts.',
    'Pour le recensement de 2023, les totaux estimés de personnes et de ménages sont calculés à l’aide des coefficients de pondération de l’INE. Les chiffres du tableau des logements correspondent à des effectifs non pondérés.',
    'No Censo de 2023, os totais estimados de pessoas e agregados familiares são calculados com os pesos fornecidos pelo INE. Os valores da tabela de moradias correspondem a contagens não ponderadas.'],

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
    'O Censo de 2023 não alcançou todas as pessoas e agregados familiares. Para levar em conta quem ficou fora do levantamento, o INE atribuiu um peso a cada registro. Esse peso indica quanto o registro representa no total estimado.'],
  'Por ejemplo, en Uruguay se registraron 1.255.062 hogares. Al aplicar los pesos del INE, se estima que había 1.376.921 hogares. Ambas cifras incluyen los hogares en viviendas particulares y en viviendas colectivas.': [
    'For example, 1,255,062 households were recorded in Uruguay. Applying INE’s weights, there were an estimated 1,376,921 households. Both figures include households in private dwellings and in collective dwellings.',
    'Par exemple, 1 255 062 ménages ont été enregistrés en Uruguay. En appliquant les poids de l’INE, on estime qu’il y avait 1 376 921 ménages. Les deux chiffres incluent les ménages des logements particuliers et des logements collectifs.',
    'Por exemplo, no Uruguai foram registrados 1.255.062 agregados familiares. Ao aplicar os pesos do INE, estima-se que havia 1.376.921 agregados familiares. Os dois números incluem os agregados familiares em moradias particulares e em moradias coletivas.'],

  // ── tarjeta de respuesta
  'Generando la consulta…': ['Generating the query…', 'Génération de la requête…', 'Gerando a consulta…'],
  'Validando la consulta…': ['Checking the query…', 'Vérification de la requête…', 'Validando a consulta…'],
  'Consultando los microdatos del censo…': ['Querying the census microdata…', 'Interrogation des microdonnées du recensement…', 'Consultando os microdados do censo…'],
  'Redactando la respuesta…': ['Writing the answer…', 'Rédaction de la réponse…', 'Redigindo a resposta…'],
  'Traduciendo la respuesta…': ['Translating the answer…', 'Traduction de la réponse…', 'Traduzindo a resposta…'],
  'Aviso:': ['Notice:', 'Avis :', 'Aviso:'],
  'personas': ['persons', 'personnes', 'pessoas'],
  'hogares': ['households', 'ménages', 'agregados familiares'],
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

  // ── DOCUMENTACION (generado por datos/i18n_documentacion.py: no editar a mano)
  "Censo completo, sin ponderación: todas las cifras son conteos exactos.": ["Full census, unweighted: all figures are exact counts.", "Recensement complet, sans pondération : tous les chiffres sont des dénombrements exacts.", "Censo completo, sem ponderação: todos os números são contagens exatas."],
  "Personas: COUNT(*) sobre personas_1996. Hogares: COUNT(DISTINCT hogar_key). Viviendas: tabla viviendas_1996.": ["Persons: COUNT(*) on personas_1996. Households: COUNT(DISTINCT hogar_key). Dwellings: table viviendas_1996.", "Personnes : COUNT(*) sur personas_1996. Ménages : COUNT(DISTINCT hogar_key). Logements : table viviendas_1996.", "Pessoas: COUNT(*) sobre personas_1996. Agregados familiares: COUNT(DISTINCT hogar_key). Moradias: tabela viviendas_1996."],
  "Departamento, sección censal y barrio de Montevideo.": ["Department, census section and neighbourhood of Montevideo.", "Département, section de recensement et quartier de Montevideo.", "Departamento, seção censitária e bairro de Montevideo."],
  "No se pueden unir personas_1996 y viviendas_1996: son universos distintos. Las variables de vivienda ya están copiadas en la tabla de personas.": ["personas_1996 and viviendas_1996 cannot be joined: they are different universes. The dwelling variables are already copied into the persons table.", "personas_1996 et viviendas_1996 ne peuvent pas être jointes : ce sont des univers différents. Les variables de logement sont déjà copiées dans la table des personnes.", "Não é possível unir personas_1996 e viviendas_1996: são universos distintos. As variáveis de moradia já estão copiadas na tabela de pessoas."],
  "El código de barrio se guarda sin cero a la izquierda ('1') y el nomenclátor con cero ('01'): el join va con CAST a entero en las dos patas.": ["The neighbourhood code is stored without a leading zero ('1') and the gazetteer with one ('01'): the join uses CAST to integer on both sides.", "Le code de quartier est stocké sans zéro initial ('1') et la nomenclature avec zéro ('01') : la jointure se fait avec CAST en entier des deux côtés.", "O código de bairro é guardado sem zero à esquerda ('1') e o nomenclátor com zero ('01'): o join vai com CAST para inteiro nos dois lados."],
  "edad = 99 es el tope de la variable, no un código de no respuesta.": ["edad = 99 is the top value of the variable, not a non-response code.", "edad = 99 est la valeur maximale de la variable, non un code de non-réponse.", "edad = 99 é o teto da variável, não um código de não resposta."],
  "Solo se publican resultados agregados: nunca registros individuales.": ["Only aggregate results are published: never individual records.", "Seuls des résultats agrégés sont publiés : jamais d’enregistrements individuels.", "Só são publicados resultados agregados: nunca registros individuais."],
  "Las celdas de 1 a 4 casos se suprimen, en tablas y en mapas. En un porcentaje se suprime también cuando el numerador o su complemento es de 1 a 4 casos. Una celda sin casos no se suprime: se informa que no hay casos.": ["Cells with 1 to 4 cases are suppressed, in tables and maps. A percentage is also suppressed when its numerator or its complement has 1 to 4 cases. A cell with no cases is not suppressed: the answer says there are no cases.", "Les cellules de 1 à 4 cas sont supprimées, dans les tableaux et les cartes. Un pourcentage est aussi supprimé lorsque son numérateur ou son complément est de 1 à 4 cas. Une cellule sans cas n’est pas supprimée : la réponse indique qu’il n’y a pas de cas.", "As células de 1 a 4 casos são suprimidas, em tabelas e mapas. Uma porcentagem também é suprimida quando o numerador ou o seu complemento é de 1 a 4 casos. Uma célula sem casos não é suprimida: informa-se que não há casos."],
  "Los códigos marcados como PERDIDOS (Ignorado, No sabe) no entran en los porcentajes, promedios ni tasas de su variable. El total de personas, hogares o viviendas sí los incluye, y cuando una distribución los deja afuera la respuesta avisa cuántos casos quedaron sin dato.": ["Codes marked as MISSING (Unknown, Does not know) are left out of the percentages, averages and rates of their variable. The total of persons, households or dwellings does include them, and when a distribution leaves them out the answer says how many cases had no data.", "Les codes marqués comme MANQUANTS (Inconnu, Ne sait pas) n’entrent pas dans les pourcentages, moyennes ni taux de leur variable. Le total de personnes, de ménages ou de logements les inclut, et lorsqu’une répartition les exclut, la réponse indique combien de cas sont restés sans donnée.", "Os códigos marcados como AUSENTES (Ignorado, Não sabe) não entram nas porcentagens, médias nem taxas da sua variável. O total de pessoas, agregados familiares ou moradias os inclui, e quando uma distribuição os deixa de fora a resposta avisa quantos casos ficaram sem dado."],
  "Personas": ["Persons", "Personnes", "Pessoas"],
  "Hogares": ["Households", "Ménages", "Agregados familiares"],
  "Viviendas": ["Dwellings", "Logements", "Moradias"],
  "1.126.502 (182.708 desocupadas)": ["1,126,502 (182,708 vacant)", "1 126 502 (182 708 vacants)", "1.126.502 (182.708 desocupadas)"],
  "Viviendas ocupadas": ["Occupied dwellings", "Logements occupés", "Moradias ocupadas"],
  "Censo de conteo, sin ponderación: todas las cifras son conteos exactos.": ["Count census, unweighted: all figures are exact counts.", "Recensement de dénombrement, sans pondération : tous les chiffres sont des dénombrements exacts.", "Censo de contagem, sem ponderação: todos os números são contagens exatas."],
  "Una sola tabla (censo2004) con banderas de registro: personas WHERE per=1, hogares WHERE hog=1, viviendas WHERE viv=1.": ["A single table (censo2004) with record flags: persons WHERE per=1, households WHERE hog=1, dwellings WHERE viv=1.", "Une seule table (censo2004) avec des indicateurs d’enregistrement : personnes WHERE per=1, ménages WHERE hog=1, logements WHERE viv=1.", "Uma única tabela (censo2004) com marcadores de registro: pessoas WHERE per=1, agregados familiares WHERE hog=1, moradias WHERE viv=1."],
  "Es un CONTEO: releva solo geografía, vivienda, hogar, sexo y edad. No tiene educación, ocupación, migración ni ascendencia.": ["It is a COUNT: it covers only geography, dwelling, household, sex and age. It has no education, occupation, migration or ancestry.", "C’est un DÉNOMBREMENT : il ne couvre que la géographie, le logement, le ménage, le sexe et l’âge. Il ne contient ni éducation, ni profession, ni migration, ni ascendance.", "É uma CONTAGEM: levanta apenas geografia, moradia, agregado familiar, sexo e idade. Não tem educação, ocupação, migração nem ascendência."],
  "El 0 significa NO APLICA, no una categoría.": ["0 means NOT APPLICABLE, not a category.", "Le 0 signifie SANS OBJET, non une catégorie.", "O 0 significa NÃO SE APLICA, não uma categoria."],
  "Sin filtrar la bandera correspondiente la tabla repite los datos de la vivienda en cada persona y las cifras salen infladas.": ["Without filtering by the corresponding flag, the table repeats the dwelling data for every person and the figures come out inflated.", "Sans filtrer l’indicateur correspondant, la table répète les données du logement pour chaque personne et les chiffres sont gonflés.", "Sem filtrar o marcador correspondente, a tabela repete os dados da moradia em cada pessoa e os números saem inflados."],
  "Los códigos marcados como PERDIDOS (No corresponde, códigos sin etiqueta) no entran en los porcentajes, promedios ni tasas de su variable. El total de personas, hogares o viviendas sí los incluye, y cuando una distribución los deja afuera la respuesta avisa cuántos casos quedaron sin dato.": ["Codes marked as MISSING (Not applicable, codes without a label) are left out of the percentages, averages and rates of their variable. The total of persons, households or dwellings does include them, and when a distribution leaves them out the answer says how many cases had no data.", "Les codes marqués comme MANQUANTS (Sans objet, codes sans libellé) n’entrent pas dans les pourcentages, moyennes ni taux de leur variable. Le total de personnes, de ménages ou de logements les inclut, et lorsqu’une répartition les exclut, la réponse indique combien de cas sont restés sans donnée.", "Os códigos marcados como AUSENTES (Não se aplica, códigos sem rótulo) não entram nas porcentagens, médias nem taxas da sua variável. O total de pessoas, agregados familiares ou moradias os inclui, e quando uma distribuição os deixa de fora a resposta avisa quantos casos ficaram sem dado."],
  "Conteos exactos de los microdatos (sin ponderación).": ["Exact counts from the microdata (unweighted).", "Dénombrements exacts des microdonnées (sans pondération).", "Contagens exatas dos microdados (sem ponderação)."],
  "Personas: COUNT(*). Hogares: COUNT(DISTINCT hogar_key). Viviendas: COUNT(DISTINCT vivienda_key).": ["Persons: COUNT(*). Households: COUNT(DISTINCT hogar_key). Dwellings: COUNT(DISTINCT vivienda_key).", "Personnes : COUNT(*). Ménages : COUNT(DISTINCT hogar_key). Logements : COUNT(DISTINCT vivienda_key).", "Pessoas: COUNT(*). Agregados familiares: COUNT(DISTINCT hogar_key). Moradias: COUNT(DISTINCT vivienda_key)."],
  "Departamento, sección censal, barrio de Montevideo y CCZ.": ["Department, census section, neighbourhood of Montevideo and CCZ.", "Département, section de recensement, quartier de Montevideo et CCZ.", "Departamento, seção censitária, bairro de Montevideo e CCZ."],
  "La cifra oficial del censo es la población CONTABILIZADA: 3.286.314 personas (los 3.252.091 censados más 34.223 imputados en viviendas con moradores ausentes). La base cargada tiene 3.285.877 registros, que son TODAS las filas del archivo público de microdatos, el 99,987% de esa cifra: el archivo publicado por el INE ya trae 437 registros menos que el total contabilizado (ver datos/NOTAS_CALIDAD.md). Las respuestas son conteos sobre los microdatos, no los tabulados oficiales.": ["The official census figure is the COUNTED population: 3,286,314 persons (the 3,252,091 enumerated plus 34,223 imputed in dwellings with absent residents). The loaded database has 3,285,877 records, which are ALL the rows of the public microdata file, 99.987% of that figure: the file published by INE already has 437 fewer records than the counted total (see datos/NOTAS_CALIDAD.md). The answers are counts on the microdata, not the official tabulations.", "Le chiffre officiel du recensement est la population COMPTABILISÉE : 3 286 314 personnes (les 3 252 091 recensées plus 34 223 imputées dans des logements dont les occupants étaient absents). La base chargée contient 3 285 877 enregistrements, soit TOUTES les lignes du fichier public de microdonnées, 99,987 % de ce chiffre : le fichier publié par l’INE compte déjà 437 enregistrements de moins que le total comptabilisé (voir datos/NOTAS_CALIDAD.md). Les réponses sont des dénombrements sur les microdonnées, non les tableaux officiels.", "O número oficial do censo é a população CONTABILIZADA: 3.286.314 pessoas (os 3.252.091 recenseados mais 34.223 imputados em moradias com moradores ausentes). A base carregada tem 3.285.877 registros, que são TODAS as linhas do arquivo público de microdados, 99,987% desse número: o arquivo publicado pelo INE já traz 437 registros a menos que o total contabilizado (ver datos/NOTAS_CALIDAD.md). As respostas são contagens sobre os microdados, não as tabulações oficiais."],
  "53 personas, en 19 hogares, tienen el cuestionario protegido por SECRETO ESTADÍSTICO: de ellas solo constan departamento, sexo y el hogar al que pertenecen. Suman a la población total pero quedan fuera de cualquier otro corte, igual que cualquier dato faltante.": ["53 persons, in 19 households, have their questionnaire protected by STATISTICAL CONFIDENTIALITY: only their department, sex and household are recorded. They count towards the total population but are left out of any other breakdown, like any missing data.", "53 personnes, dans 19 ménages, ont leur questionnaire protégé par le SECRET STATISTIQUE : seuls leur département, leur sexe et leur ménage sont enregistrés. Elles comptent dans la population totale mais sont exclues de toute autre ventilation, comme toute donnée manquante.", "53 pessoas, em 19 agregados familiares, têm o questionário protegido por SEGREDO ESTATÍSTICO: delas constam apenas departamento, sexo e o agregado familiar a que pertencem. Somam à população total, mas ficam fora de qualquer outro recorte, como qualquer dado faltante."],
  "Las variables de hogar y de vivienda se repiten en cada integrante: para contar hogares o viviendas es obligatorio COUNT(DISTINCT ...).": ["Household and dwelling variables are repeated for every member: to count households or dwellings, COUNT(DISTINCT ...) is mandatory.", "Les variables de ménage et de logement sont répétées pour chaque membre : pour compter des ménages ou des logements, COUNT(DISTINCT ...) est obligatoire.", "As variáveis de agregado familiar e de moradia se repetem em cada integrante: para contar agregados familiares ou moradias é obrigatório COUNT(DISTINCT ...)."],
  "Para contar afrodescendientes va asc_afro, que es la MENCIÓN de ascendencia afro. asc_principal es otra variable: la responden todas las personas que declararon al menos una ascendencia, y da menos afrodescendientes porque solo cuenta a quienes eligieron esa como la principal.": ["To count Afro-descendants, asc_afro is used, which is the MENTION of Afro ancestry. asc_principal is a different variable: it is answered by everyone who declared at least one ancestry, and it gives fewer Afro-descendants because it only counts those who chose that one as their main ancestry.", "Pour compter les afrodescendants, on utilise asc_afro, qui est la MENTION d’ascendance afro. asc_principal est une autre variable : y répondent toutes les personnes ayant déclaré au moins une ascendance, et elle donne moins d’afrodescendants car elle ne compte que celles qui l’ont choisie comme ascendance principale.", "Para contar afrodescendentes usa-se asc_afro, que é a MENÇÃO de ascendência afro. asc_principal é outra variável: respondem todas as pessoas que declararam ao menos uma ascendência, e dá menos afrodescendentes porque só conta quem escolheu essa como a principal."],
  "Los códigos marcados como PERDIDOS (No relevado, No corresponde, Ignorado, Sin dato, Secreto estadístico) no entran en los porcentajes, promedios ni tasas de su variable. El total de personas, hogares o viviendas sí los incluye, y cuando una distribución los deja afuera la respuesta avisa cuántos casos quedaron sin dato.": ["Codes marked as MISSING (Not collected, Not applicable, Unknown, No data, Statistical confidentiality) are left out of the percentages, averages and rates of their variable. The total of persons, households or dwellings does include them, and when a distribution leaves them out the answer says how many cases had no data.", "Les codes marqués comme MANQUANTS (Non recueilli, Sans objet, Inconnu, Sans donnée, Secret statistique) n’entrent pas dans les pourcentages, moyennes ni taux de leur variable. Le total de personnes, de ménages ou de logements les inclut, et lorsqu’une répartition les exclut, la réponse indique combien de cas sont restés sans donnée.", "Os códigos marcados como AUSENTES (Não coletado, Não se aplica, Ignorado, Sem dado, Segredo estatístico) não entram nas porcentagens, médias nem taxas da sua variável. O total de pessoas, agregados familiares ou moradias os inclui, e quando uma distribuição os deixa de fora a resposta avisa quantos casos ficaram sem dado."],
  "Población contabilizada (INE)": ["Counted population (INE)", "Population comptabilisée (INE)", "População contabilizada (INE)"],
  "Población censada": ["Enumerated population", "Population recensée", "População recenseada"],
  "Imputadas por moradores ausentes": ["Imputed for absent residents", "Imputées pour occupants absents", "Imputadas por moradores ausentes"],
  "Registros en la base": ["Records in the database", "Enregistrements dans la base", "Registros na base"],
  "Variables": ["Variables", "Variables", "Variáveis"],
  "145 del INE + 10 derivadas": ["145 from INE + 10 derived", "145 de l’INE + 10 dérivées", "145 do INE + 10 derivadas"],
  "Censo PONDERADO: las cifras de personas y de hogares son estimaciones, calculadas con el ponderador W del INE. Las viviendas son recuentos sin ponderar: la tabla de viviendas no tiene ponderador.": ["WEIGHTED census: the figures for persons and households are estimates, calculated with INE’s weight W. Dwellings are unweighted counts: the dwellings table has no weight.", "Recensement PONDÉRÉ : les chiffres de personnes et de ménages sont des estimations, calculées avec le poids W de l’INE. Les logements sont des dénombrements non pondérés : la table des logements n’a pas de poids.", "Censo PONDERADO: os números de pessoas e de agregados familiares são estimativas, calculadas com o ponderador W do INE. As moradias são contagens não ponderadas: a tabela de moradias não tem ponderador."],
  "Personas: SUM(W), nunca COUNT(*). Hogares: se suma el ponderador de cada hogar una sola vez (COUNT(DISTINCT hogar_key) da el recuento sin ponderar). Viviendas: COUNT(*) sobre viviendas_2023.": ["Persons: SUM(W), never COUNT(*). Households: the weight of each household is added only once (COUNT(DISTINCT hogar_key) gives the unweighted count). Dwellings: COUNT(*) on viviendas_2023.", "Personnes : SUM(W), jamais COUNT(*). Ménages : le poids de chaque ménage est additionné une seule fois (COUNT(DISTINCT hogar_key) donne le dénombrement non pondéré). Logements : COUNT(*) sur viviendas_2023.", "Pessoas: SUM(W), nunca COUNT(*). Agregados familiares: soma-se o ponderador de cada agregado familiar uma única vez (COUNT(DISTINCT hogar_key) dá a contagem não ponderada). Moradias: COUNT(*) sobre viviendas_2023."],
  "Departamentos, secciones censales, segmentos censales, localidades, y barrios de Montevideo.": ["Departments, census sections, census segments, localities, and neighbourhoods of Montevideo.", "Départements, sections de recensement, segments de recensement, localités et quartiers de Montevideo.", "Departamentos, seções censitárias, segmentos censitários, localidades e bairros de Montevideo."],
  "No se pueden unir personas_2023 y viviendas_2023: universos distintos (el INE lo desaconseja).": ["personas_2023 and viviendas_2023 cannot be joined: different universes (INE advises against it).", "personas_2023 et viviendas_2023 ne peuvent pas être jointes : univers différents (l’INE le déconseille).", "Não é possível unir personas_2023 e viviendas_2023: universos distintos (o INE desaconselha)."],
  "Las celdas de 1 a 4 casos se suprimen, en tablas y en mapas. En un porcentaje se suprime también cuando el numerador o su complemento es de 1 a 4 casos. Una celda sin casos no se suprime: se informa que no hay casos. (En el censo ponderado, la supresión se evalúa sobre la cantidad de registros relevados, no sobre la cifra ponderada.)": ["Cells with 1 to 4 cases are suppressed, in tables and maps. A percentage is also suppressed when its numerator or its complement has 1 to 4 cases. A cell with no cases is not suppressed: the answer says there are no cases. (In the weighted census, suppression is assessed on the number of enumerated records, not on the weighted figure.)", "Les cellules de 1 à 4 cas sont supprimées, dans les tableaux et les cartes. Un pourcentage est aussi supprimé lorsque son numérateur ou son complément est de 1 à 4 cas. Une cellule sans cas n’est pas supprimée : la réponse indique qu’il n’y a pas de cas. (Dans le recensement pondéré, la suppression est évaluée sur le nombre d’enregistrements recensés, non sur le chiffre pondéré.)", "As células de 1 a 4 casos são suprimidas, em tabelas e mapas. Uma porcentagem também é suprimida quando o numerador ou o seu complemento é de 1 a 4 casos. Uma célula sem casos não é suprimida: informa-se que não há casos. (No censo ponderado, a supressão é avaliada sobre a quantidade de registros levantados, não sobre o número ponderado.)"],
  "Los códigos marcados como PERDIDOS (No corresponde, No relevado, Ignorado, No recuerda) no entran en los porcentajes, promedios ni tasas de su variable. El total de personas, hogares o viviendas sí los incluye, y cuando una distribución los deja afuera la respuesta avisa cuántos casos quedaron sin dato.": ["Codes marked as MISSING (Not applicable, Not collected, Unknown, Does not remember) are left out of the percentages, averages and rates of their variable. The total of persons, households or dwellings does include them, and when a distribution leaves them out the answer says how many cases had no data.", "Les codes marqués comme MANQUANTS (Sans objet, Non recueilli, Inconnu, Ne se souvient pas) n’entrent pas dans les pourcentages, moyennes ni taux de leur variable. Le total de personnes, de ménages ou de logements les inclut, et lorsqu’une répartition les exclut, la réponse indique combien de cas sont restés sans donnée.", "Os códigos marcados como AUSENTES (Não se aplica, Não coletado, Ignorado, Não lembra) não entram nas porcentagens, médias nem taxas da sua variável. O total de pessoas, agregados familiares ou moradias os inclui, e quando uma distribuição os deixa de fora a resposta avisa quantos casos ficaram sem dado."],
  "3.499.451 (estimación ponderada)": ["3,499,451 (weighted estimate)", "3 499 451 (estimation pondérée)", "3.499.451 (estimativa ponderada)"],
  "1.376.921 (estimación ponderada)": ["1,376,921 (weighted estimate)", "1 376 921 (estimation pondérée)", "1.376.921 (estimativa ponderada)"],
  "Hogares registrados": ["Recorded households", "Ménages enregistrés", "Agregados familiares registrados"],
  "1.255.062 (recuento sin ponderar)": ["1,255,062 (unweighted count)", "1 255 062 (dénombrement non pondéré)", "1.255.062 (contagem não ponderada)"],
  "1.659.044 (recuento sin ponderar)": ["1,659,044 (unweighted count)", "1 659 044 (dénombrement non pondéré)", "1.659.044 (contagem não ponderada)"],
  "Registros censados": ["Enumerated records", "Enregistrements recensés", "Registros recenseados"],
  // ── FIN DOCUMENTACION

  // ── ejemplos (al tocarlos se envía la pregunta en español, que es como está probada)
  '¿Cómo se distribuye la población por nivel educativo?': ['How is the population distributed by educational level?', 'Comment la population se répartit-elle par niveau d’éducation ?', 'Como a população se distribui por nível educacional?'],
  '¿Qué porcentaje de hogares tenía computadora?': ['What percentage of households had a computer?', 'Quel pourcentage de ménages avait un ordinateur ?', 'Que porcentagem de agregados familiares tinha computador?'],
  '¿Cuántas viviendas estaban desocupadas?': ['How many dwellings were vacant?', 'Combien de logements étaient vacants ?', 'Quantas moradias estavam desocupadas?'],
  '¿Cuántas personas vivían en cada departamento?': ['How many people lived in each department?', 'Combien de personnes vivaient dans chaque département ?', 'Quantas pessoas viviam em cada departamento?'],
  '¿Cuántas personas vivían en asentamientos irregulares?': ['How many people lived in informal settlements?', 'Combien de personnes vivaient dans des quartiers informels ?', 'Quantas pessoas viviam em assentamentos irregulares?'],
  '¿Cuántas viviendas estaban desocupadas y por qué motivo?': ['How many dwellings were vacant, and why?', 'Combien de logements étaient vacants, et pour quelle raison ?', 'Quantas moradias estavam desocupadas e por qual motivo?'],
  '¿Cuál es la distribución de la población por sexo?': ['What is the distribution of the population by sex?', 'Quelle est la répartition de la population par sexe ?', 'Qual é a distribuição da população por sexo?'],
  '¿Cuánta gente vive en Paso de los Toros?': ['How many people live in Paso de los Toros?', 'Combien de personnes vivent à Paso de los Toros ?', 'Quantas pessoas vivem em Paso de los Toros?'],
  'Porcentaje de afrodescendientes por departamento': ['Percentage of Afro-descendants by department', 'Pourcentage d’afrodescendants par département', 'Porcentagem de afrodescendentes por departamento'],
  'Porcentaje de niños de 5 años o menos por barrio de Montevideo': ['Percentage of children aged 5 or under by neighbourhood of Montevideo', 'Pourcentage d’enfants de 5 ans ou moins par quartier de Montevideo', 'Porcentagem de crianças de 5 anos ou menos por bairro de Montevideo'],
  'Cantidad de hogares con 2 o más NBI por sección censal': ['Number of households with 2 or more unmet basic needs (NBI) by census section', 'Nombre de ménages avec 2 besoins essentiels non satisfaits (NBI) ou plus par section de recensement', 'Quantidade de agregados familiares com 2 ou mais NBI por seção censitária'],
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
  [/^Código (.+)$/, (m, l) => `${{en: 'Code', fr: 'Code', pt: 'Código'}[l]} ${m[1]}`],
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
  let nuevo = idioma === 'es' ? es : (trBordes(es, idioma, !!p.closest(SOLO_FIJOS)) ?? es);
  // Las cifras solas de la tabla de la documentación («3.163.763») toman el formato del idioma.
  if (idioma !== 'es' && nuevo === es && /^\s*\d{1,3}(\.\d{3})+\s*$/.test(es) && p.closest('#doc-body .ref-tab')) nuevo = n(es, idioma);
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
// (la documentación de cada censo se traduce; de ella solo queda en español el nombre oficial)
const EN_ESPANOL = '#dicc-body, #doc-body .ref-lead, .tablewrap, figure.graf figcaption, .gb-et';
function marcarEspanol(){
  document.querySelectorAll(EN_ESPANOL).forEach(e => {
    if (e.closest('.answer, #doc-body')) { if (!e.matches('.ref-lead')) return; }   // la respuesta declara su idioma; la documentación se traduce
    // Si el servidor mandó los rótulos de los datos traducidos, la tabla y el gráfico de esa
    // tarjeta están en el idioma de la respuesta, no en español.
    const tarjeta = e.closest('[data-datos-traducidos]');
    const l = tarjeta ? tarjeta.dataset.datosTraducidos : 'es';
    if (idioma === 'es' && !tarjeta) { if (e.dataset.langI18n) { e.removeAttribute('lang'); delete e.dataset.langI18n; } }
    else if (e.getAttribute('lang') !== l) { e.setAttribute('lang', l); e.dataset.langI18n = '1'; }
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
