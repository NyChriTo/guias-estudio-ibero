/* ===================== Datos de demostración ===================== */
const ROL = { maestro: 'Maestro', coordinador: 'Coordinador', jefe_academia: 'Jefe de academia', admin: 'Administrador' };

const PERIODOS = [
  { id: 1, nombre: 'Primavera 2026', ini: '2026-01-15', fin: '2026-06-15', activo: false },
  { id: 2, nombre: 'Otoño 2026', ini: '2026-08-10', fin: '2026-12-15', activo: true },
  { id: 3, nombre: 'Primavera 2027', ini: '2027-01-14', fin: '2027-06-14', activo: true },
  { id: 4, nombre: 'Otoño 2027', ini: '2027-08-09', fin: '2027-12-14', activo: true },
];
const ACADEMIAS = { CB: 'Ciencias Básicas', PRO: 'Programación y Software', ELE: 'Electrónica', HUM: 'Humanidades' };
const COORDS = { SIS: 'Coordinación de Sistemas Computacionales', MEC: 'Coordinación de Mecatrónica', ELE: 'Coordinación de Electrónica' };
const CARRERAS = {
  ISC: { nombre: 'Ingeniería en Sistemas Computacionales', coord: 'SIS' },
  IMT: { nombre: 'Ingeniería Mecatrónica', coord: 'MEC' },
  IE: { nombre: 'Ingeniería Electrónica', coord: 'ELE' },
};
const MATERIAS = {
  FP101: { nombre: 'Fundamentos de Programación', coord: 'SIS', acad: 'PRO', carreras: ['ISC', 'IMT'] },
  PA201: { nombre: 'Programación Aplicada', coord: 'SIS', acad: 'PRO', carreras: ['ISC', 'IMT'] },
  POO301: { nombre: 'Programación Orientada a Objetos', coord: 'SIS', acad: 'PRO', carreras: ['ISC', 'IMT'] },
  '4788928': { nombre: 'Programación Web', coord: 'SIS', acad: 'PRO', carreras: ['ISC', 'IMT'] },
  CAL101: { nombre: 'Cálculo Diferencial', coord: 'MEC', acad: 'CB', carreras: ['ISC', 'IMT', 'IE'] },
  FIS101: { nombre: 'Física I', coord: 'MEC', acad: 'CB', carreras: ['IMT', 'IE'] },
  ETI101: { nombre: 'Ética Profesional', coord: 'ELE', acad: 'HUM', carreras: ['ISC', 'IMT', 'IE'] },
  CIR201: { nombre: 'Circuitos Eléctricos', coord: 'ELE', acad: 'ELE', carreras: ['IE', 'IMT'] },
};
/* [materia, requisito]: el requisito va antes */
const SERIACION = [['PA201', 'FP101'], ['POO301', 'PA201'], ['4788928', 'POO301'], ['FIS101', 'CAL101']];

const USUARIOS = [
  { id: 1, nombre: 'Juan', ap: 'Pérez', am: 'López', clave: 'P-1001', email: 'juan@universidad.edu', rol: 'maestro', nota: 'Programación Aplicada' },
  { id: 2, nombre: 'Laura', ap: 'Gómez', am: 'Ríos', clave: 'P-1002', email: 'laura@universidad.edu', rol: 'maestro', nota: 'Fundamentos de Programación' },
  { id: 3, nombre: 'Carlos', ap: 'Ruiz', am: '', clave: 'P-1003', email: 'carlos@universidad.edu', rol: 'maestro', nota: 'Programación Orientada a Objetos' },
  { id: 4, nombre: 'María', ap: 'Torres', am: 'Vega', clave: 'P-1004', email: 'maria@universidad.edu', rol: 'maestro', nota: 'Cálculo y Física' },
  { id: 5, nombre: 'Sofía', ap: 'Méndez', am: '', clave: 'P-1005', email: 'sofia@universidad.edu', rol: 'maestro', nota: 'Ética Profesional' },
  { id: 6, nombre: 'Pedro', ap: 'Salas', am: 'Núñez', clave: 'P-1006', email: 'pedro@universidad.edu', rol: 'maestro', nota: 'Circuitos Eléctricos' },
  { id: 7, nombre: 'Ana', ap: 'Castillo', am: '', clave: 'P-2001', email: 'coordinador@universidad.edu', rol: 'coordinador', coordinaciones: ['SIS'], nota: 'Coordinación de Sistemas' },
  { id: 8, nombre: 'Roberto', ap: 'Lara', am: '', clave: 'P-2002', email: 'coordinador.mec@universidad.edu', rol: 'coordinador', coordinaciones: ['MEC'], nota: 'Coordinación de Mecatrónica' },
  { id: 9, nombre: 'Elena', ap: 'Ortiz', am: '', clave: 'P-2003', email: 'coordinador.ele@universidad.edu', rol: 'coordinador', coordinaciones: ['ELE'], nota: 'Coordinación de Electrónica' },
  { id: 10, nombre: 'Jorge', ap: 'Herrera', am: '', clave: 'P-3001', email: 'jefe.cb@universidad.edu', rol: 'jefe_academia', academias: ['CB'], nota: 'Academia de Ciencias Básicas' },
  { id: 11, nombre: 'Patricia', ap: 'Navarro', am: '', clave: 'P-3002', email: 'jefe.pro@universidad.edu', rol: 'jefe_academia', academias: ['PRO'], nota: 'Academia de Programación' },
  { id: 12, nombre: 'Admin', ap: 'Sistema', am: '', clave: '', email: 'admin@universidad.edu', rol: 'admin', nota: 'Estadísticas y exportación' },
];

/* Formulario de la guía: misma definición que app/esquema.py */
const ESQUEMA = [
  { clave: 'objetivo_general', titulo: 'Objetivo general', tipo: 'texto', requerido: true, ayuda: 'Qué logrará el alumno al terminar el curso.', placeholder: 'Al finalizar el curso, el alumno será capaz de…',
    instrucciones: 'Escribe en uno o dos enunciados qué será capaz de hacer el alumno al terminar el curso. Empieza con un verbo observable (analizar, diseñar, resolver, implementar) y evita verbos vagos como «conocer» o «entender». Debe ser coherente con el programa oficial de la materia.',
    ejemplo: 'Al finalizar el curso, el alumno diseñará e implementará circuitos digitales combinacionales y secuenciales para resolver problemas de control sencillos.' },
  { clave: 'competencias', titulo: 'Competencias a desarrollar', tipo: 'lista', singular: 'competencia', placeholder: 'Ej. Diseña algoritmos para resolver problemas de ingeniería',
    instrucciones: 'Agrega una competencia por renglón: lo que el alumno sabrá hacer, no los temas. Entre 3 y 6 suele ser suficiente. Usa el botón «Agregar competencia» para cada una.',
    ejemplo: 'Analiza circuitos en corriente directa aplicando las leyes de Kirchhoff.\nTrabaja en equipo para diseñar y documentar un prototipo.' },
  { clave: 'unidades', titulo: 'Unidades temáticas', tipo: 'tabla', singular: 'unidad', campos: [
      { nombre: 'nombre', etiqueta: 'Unidad', tipo: 'texto', requerido: true, ancho: 3, placeholder: 'Nombre de la unidad' },
      { nombre: 'horas', etiqueta: 'Horas', tipo: 'entero', ancho: 1 },
      { nombre: 'temas', etiqueta: 'Temas', tipo: 'texto_largo', ancho: 4, placeholder: 'Temas y subtemas' }],
    instrucciones: 'Una tarjeta por unidad del programa, en el orden en que la impartirás. Indica las horas aproximadas y los temas principales. La suma de horas debería acercarse a las horas totales de la materia.',
    ejemplo: 'Unidad: Leyes de Kirchhoff · Horas: 12 · Temas: ley de corrientes, ley de voltajes, análisis de mallas y nodos.' },
  { clave: 'actividades', titulo: 'Actividades planeadas', tipo: 'tabla', singular: 'actividad', ayuda: 'Prácticas, tareas, exposiciones, visitas… con su fecha aproximada.', campos: [
      { nombre: 'descripcion', etiqueta: 'Actividad', tipo: 'texto_largo', requerido: true, ancho: 4 },
      { nombre: 'fecha', etiqueta: 'Fecha', tipo: 'fecha', ancho: 2 },
      { nombre: 'unidad', etiqueta: 'Unidad', tipo: 'texto', ancho: 2, placeholder: 'Ej. Unidad 2' }],
    instrucciones: 'Prácticas, tareas, exposiciones, visitas o laboratorios que tienes planeados, con la fecha aproximada y la unidad a la que pertenecen. La fecha debe estar dentro del periodo escolar.',
    ejemplo: 'Práctica 3: medición de voltajes en un divisor resistivo · 10/09/2027 · Unidad 2' },
  { clave: 'examenes', titulo: 'Fechas de exámenes', tipo: 'tabla', singular: 'examen', campos: [
      { nombre: 'nombre', etiqueta: 'Examen', tipo: 'texto', requerido: true, ancho: 2, placeholder: 'Ej. Primer parcial' },
      { nombre: 'fecha', etiqueta: 'Fecha', tipo: 'fecha', ancho: 2 },
      { nombre: 'temas', etiqueta: 'Temas que evalúa', tipo: 'texto_largo', ancho: 4 }],
    instrucciones: 'Registra cada examen parcial y el final con su fecha y los temas que evalúa. Estas fechas alimentan las estadísticas de la coordinación para detectar días con demasiados exámenes, así que captúralas aunque sean tentativas.',
    ejemplo: 'Primer parcial · 24/09/2027 · Unidades 1 y 2' },
  { clave: 'proyectos', titulo: 'Proyectos', tipo: 'tabla', singular: 'proyecto', campos: [
      { nombre: 'nombre', etiqueta: 'Proyecto', tipo: 'texto', requerido: true, ancho: 2 },
      { nombre: 'fecha_entrega', etiqueta: 'Entrega', tipo: 'fecha', ancho: 2 },
      { nombre: 'descripcion', etiqueta: 'Descripción', tipo: 'texto_largo', ancho: 4 }],
    instrucciones: 'Proyectos de mediano o largo plazo: nombre, fecha de entrega y una descripción breve de qué deben entregar los alumnos. Si no hay proyecto en tu materia, deja la sección vacía.',
    ejemplo: 'Fuente de voltaje regulada · Entrega: 26/11/2027 · Diseño, simulación, armado y reporte técnico.' },
  { clave: 'evaluacion', titulo: 'Criterios de evaluación', tipo: 'tabla', singular: 'criterio', ayuda: 'La suma de porcentajes debe ser 100 %.', campos: [
      { nombre: 'criterio', etiqueta: 'Criterio', tipo: 'texto', requerido: true, ancho: 3, placeholder: 'Ej. Exámenes parciales' },
      { nombre: 'porcentaje', etiqueta: '%', tipo: 'porcentaje', ancho: 1 }],
    instrucciones: 'Cada criterio con su porcentaje. Los porcentajes deben sumar exactamente 100 %: el formulario te muestra la suma mientras capturas y no deja guardar si pasa de 100 %.',
    ejemplo: 'Exámenes parciales 40 % · Prácticas 30 % · Proyecto final 30 %' },
  { clave: 'bibliografia', titulo: 'Bibliografía', tipo: 'lista', singular: 'referencia', placeholder: 'Autor, título, editorial, año',
    instrucciones: 'Una referencia por renglón: autor, título, edición, editorial y año. Primero la bibliografía básica y después la complementaria.',
    ejemplo: 'Boylestad, R. Introducción al análisis de circuitos, 13a ed., Pearson, 2017.' },
  { clave: 'observaciones', titulo: 'Observaciones', tipo: 'texto', ayuda: 'Perfil esperado del alumno, recomendaciones para el siguiente curso, etc.',
    instrucciones: 'Información útil para coordinación y para los maestros de las materias seriadas: el perfil con el que esperas recibir a los alumnos, lo que necesitan reforzar y lo que deben dominar al salir de tu materia.',
    ejemplo: 'Los alumnos llegan con poca práctica en álgebra de números complejos; se dedican dos sesiones de repaso.' },
];

const CONTENIDOS = {
  laura_ant: { objetivo_general: 'Que el alumno resuelva problemas sencillos diseñando algoritmos y programándolos en Python.',
    competencias: ['Analiza un problema y lo descompone en pasos', 'Escribe programas con condicionales y ciclos', 'Usa funciones y listas para organizar su código'],
    unidades: [{ nombre: 'Algoritmos y diagramas', horas: 12, temas: 'Pseudocódigo, diagramas de flujo' }, { nombre: 'Python básico', horas: 20, temas: 'Variables, tipos, entrada/salida, condicionales' }, { nombre: 'Ciclos y funciones', horas: 24, temas: 'while, for, funciones, listas' }],
    actividades: [{ descripcion: 'Práctica: calculadora de IMC', fecha: '2026-02-10', unidad: 'Unidad 2' }, { descripcion: 'Retos de ciclos en parejas', fecha: '2026-03-17', unidad: 'Unidad 3' }],
    examenes: [{ nombre: 'Primer parcial', fecha: '2026-02-26', temas: 'Algoritmos y Python básico' }, { nombre: 'Segundo parcial', fecha: '2026-04-23', temas: 'Ciclos y funciones' }, { nombre: 'Final', fecha: '2026-06-04', temas: 'Todo el curso' }],
    proyectos: [{ nombre: 'Juego de adivinanzas', fecha_entrega: '2026-05-28', descripcion: 'Programa de consola con funciones y listas' }],
    evaluacion: [{ criterio: 'Exámenes parciales', porcentaje: 40 }, { criterio: 'Prácticas', porcentaje: 30 }, { criterio: 'Proyecto final', porcentaje: 30 }],
    bibliografia: ["Downey, A. Think Python, 2a ed., O'Reilly, 2015"],
    observaciones: 'Los alumnos salen dominando ciclos y funciones; las listas quedan en nivel básico.' },
  laura: { objetivo_general: 'Que el alumno resuelva problemas sencillos diseñando algoritmos y programándolos en Python.',
    competencias: ['Analiza un problema y lo descompone en pasos', 'Escribe programas con condicionales y ciclos', 'Usa funciones, listas y diccionarios'],
    unidades: [{ nombre: 'Algoritmos y diagramas', horas: 10, temas: 'Pseudocódigo, diagramas de flujo' }, { nombre: 'Python básico', horas: 20, temas: 'Variables, tipos, condicionales' }, { nombre: 'Ciclos, funciones y colecciones', horas: 26, temas: 'for, while, funciones, listas, diccionarios' }],
    actividades: [{ descripcion: 'Exposición de algoritmos por equipos', fecha: '2026-08-25', unidad: 'Unidad 1' }, { descripcion: 'Práctica: conversor de unidades', fecha: '2026-09-01', unidad: 'Unidad 2' }, { descripcion: 'Kata de ciclos en parejas', fecha: '2026-10-06', unidad: 'Unidad 3' }],
    examenes: [{ nombre: 'Primer parcial', fecha: '2026-09-17', temas: 'Unidades 1 y 2' }, { nombre: 'Segundo parcial', fecha: '2026-10-22', temas: 'Unidad 3' }, { nombre: 'Final', fecha: '2026-12-03', temas: 'Todo el curso' }],
    proyectos: [{ nombre: 'Agenda de contactos', fecha_entrega: '2026-11-26', descripcion: 'Programa con menú, funciones y diccionarios' }],
    evaluacion: [{ criterio: 'Exámenes parciales', porcentaje: 40 }, { criterio: 'Prácticas', porcentaje: 30 }, { criterio: 'Proyecto final', porcentaje: 30 }],
    bibliografia: ["Downey, A. Think Python, 2a ed., O'Reilly, 2015", 'Documentación oficial de Python 3'],
    observaciones: 'Este semestre se agregan diccionarios para que lleguen mejor preparados a Programación Aplicada.' },
  juan: { objetivo_general: 'Aplicar estructuras de datos y técnicas de programación para resolver problemas de ingeniería.',
    competencias: ['Selecciona la estructura de datos adecuada', 'Implementa búsqueda y ordenamiento', 'Lee y escribe archivos'],
    unidades: [{ nombre: 'Repaso y colecciones', horas: 10, temas: 'Listas, tuplas, diccionarios, conjuntos' }, { nombre: 'Búsqueda y ordenamiento', horas: 18, temas: 'Búsqueda binaria, burbuja, merge sort' }, { nombre: 'Archivos y excepciones', horas: 14, temas: 'CSV, JSON, try/except' }],
    actividades: [{ descripcion: 'Práctica: ordenamiento de calificaciones', fecha: '2026-09-24', unidad: 'Unidad 2' }, { descripcion: 'Lectura de CSV de sensores', fecha: '2026-11-05', unidad: 'Unidad 3' }],
    examenes: [{ nombre: 'Primer parcial', fecha: '2026-09-17', temas: 'Colecciones' }, { nombre: 'Segundo parcial', fecha: '2026-10-29', temas: 'Búsqueda y ordenamiento' }],
    proyectos: [{ nombre: 'Analizador de datos de sensores', fecha_entrega: '2026-12-01', descripcion: 'Lee CSV, ordena y genera reporte' }],
    evaluacion: [{ criterio: 'Exámenes parciales', porcentaje: 40 }, { criterio: 'Prácticas', porcentaje: 25 }, { criterio: 'Proyecto final', porcentaje: 25 }],
    bibliografia: ['Cormen et al. Introduction to Algorithms, 3a ed.'],
    observaciones: 'Se espera que el alumno llegue a POO manejando archivos y diccionarios con soltura.' },
  carlos: { objetivo_general: 'Diseñar programas orientados a objetos aplicando encapsulamiento, herencia y polimorfismo.',
    competencias: ['Modela problemas con clases', 'Aplica herencia y polimorfismo'],
    unidades: [{ nombre: 'Clases y objetos', horas: 14, temas: 'Atributos, métodos, constructores' }, { nombre: 'Herencia y polimorfismo', horas: 16, temas: 'Herencia simple, clases abstractas' }],
    actividades: [{ descripcion: 'Modelado UML de una biblioteca', fecha: '2026-09-08', unidad: 'Unidad 1' }],
    examenes: [{ nombre: 'Primer parcial', fecha: '2026-09-17', temas: 'Clases y objetos' }],
    proyectos: [], evaluacion: [{ criterio: 'Exámenes parciales', porcentaje: 50 }, { criterio: 'Proyecto final', porcentaje: 50 }],
    bibliografia: [], observaciones: '' },
  maria_cal: { objetivo_general: 'Comprender y aplicar el concepto de derivada en problemas de razón de cambio y optimización.',
    competencias: ['Calcula límites', 'Deriva funciones algebraicas y trascendentes', 'Resuelve problemas de optimización'],
    unidades: [{ nombre: 'Límites', horas: 16, temas: 'Límites laterales, continuidad' }, { nombre: 'Derivadas', horas: 24, temas: 'Reglas de derivación, regla de la cadena' }, { nombre: 'Aplicaciones', horas: 20, temas: 'Máximos y mínimos, razón de cambio' }],
    actividades: [{ descripcion: 'Taller de ejercicios de límites', fecha: '2026-08-27', unidad: 'Unidad 1' }, { descripcion: 'Problemas de optimización en equipos', fecha: '2026-11-12', unidad: 'Unidad 3' }],
    examenes: [{ nombre: 'Primer parcial', fecha: '2026-09-17', temas: 'Límites' }, { nombre: 'Segundo parcial', fecha: '2026-10-22', temas: 'Derivadas' }, { nombre: 'Tercer parcial', fecha: '2026-11-26', temas: 'Aplicaciones' }],
    proyectos: [], evaluacion: [{ criterio: 'Exámenes parciales', porcentaje: 70 }, { criterio: 'Tareas', porcentaje: 30 }],
    bibliografia: ['Stewart, J. Cálculo de una variable, 8a ed.'], observaciones: '' },
  maria_fis: { objetivo_general: 'Analizar el movimiento de partículas aplicando las leyes de Newton.',
    competencias: ['Aplica cinemática en una dimensión', 'Resuelve problemas con leyes de Newton'],
    unidades: [{ nombre: 'Cinemática', horas: 18, temas: 'MRU, MRUA, caída libre' }],
    actividades: [{ descripcion: 'Laboratorio: caída libre', fecha: '2026-09-10', unidad: 'Unidad 1' }],
    examenes: [{ nombre: 'Primer parcial', fecha: '2026-09-24', temas: 'Cinemática' }],
    proyectos: [], evaluacion: [], bibliografia: [], observaciones: '' },
  pedro: { objetivo_general: 'Analizar circuitos eléctricos en corriente directa usando leyes de Kirchhoff.',
    competencias: [], unidades: [], actividades: [],
    examenes: [{ nombre: 'Primer parcial', fecha: '2026-09-17', temas: 'Ley de Ohm y Kirchhoff' }],
    proyectos: [], evaluacion: [], bibliografia: [], observaciones: '' },
};

function contenidoVacio() {
  const c = {};
  ESQUEMA.forEach((s) => { c[s.clave] = s.tipo === 'texto' ? '' : []; });
  return c;
}

function datosIniciales() {
  const f = '2026-11-30T20:13:00';
  const guia = (id, maestro, materia, periodo, clave, estado) => {
    const contenido = clave ? JSON.parse(JSON.stringify(CONTENIDOS[clave])) : contenidoVacio();
    return { id, maestro, materia, grupo: 'A', periodo, estado: estado || (clave ? 'en_proceso' : 'pendiente'), contenido,
      versiones: clave ? [{ n: 1, fecha: f, autor: maestro, comentario: 'Captura inicial', periodo, contenido: JSON.parse(JSON.stringify(contenido)) }] : [],
      retros: [], actualizado: f };
  };
  const guias = [
    guia(1, 2, 'FP101', 2, 'laura'),
    guia(2, 1, 'PA201', 2, 'juan'),
    guia(3, 3, 'POO301', 2, 'carlos'),
    guia(4, 7, '4788928', 2, null),
    guia(5, 4, 'CAL101', 2, 'maria_cal'),
    guia(6, 4, 'FIS101', 2, 'maria_fis'),
    guia(7, 5, 'ETI101', 2, null),
    guia(8, 6, 'CIR201', 2, 'pedro'),
    guia(9, 2, 'FP101', 1, 'laura_ant', 'cerrado'),
  ];
  guias[1].retros.push({ id: 1, autor: 7, comentario: 'La evaluación suma 90 %. Falta asignar el 10 % restante (¿participación?).', atendida: false, fecha: '2026-11-30T20:14:00', version: 1 });
  return {
    v: 1,
    sesion: null,
    sig: 100,
    guias,
    mensajes: [
      { id: 1, de: 7, para: 1, texto: 'Hola Juan, ¿cómo vas con la guía de Programación Aplicada? Me falta ver tus fechas de examen del tercer parcial.', fecha: '2026-11-30T20:13:00', leido: false },
      { id: 2, de: 1, para: 7, texto: 'Hola Ana, ya casi. Esta semana subo el tercer parcial y la bibliografía complementaria.', fecha: '2026-11-30T20:15:00', leido: true },
      { id: 3, de: 7, para: 1, texto: 'Perfecto, gracias. Revisa también que la evaluación sume 100 %.', fecha: '2026-11-30T20:16:00', leido: false },
      { id: 4, de: 10, para: 4, texto: 'María, en Física I faltan los criterios de evaluación. ¿Los puedes agregar antes del viernes?', fecha: '2026-11-30T20:18:00', leido: false },
    ],
    temas: [
      { id: 1, autor: 2, categoria: 'tips', titulo: 'Katas de programación en parejas: me funcionaron muy bien', fijado: false, cerrado: false, fecha: '2026-11-28T10:00:00', actividad: '2026-11-29T12:00:00',
        cuerpo: 'Este semestre probé hacer katas de 20 minutos en parejas al inicio de clase. La participación subió muchísimo y los alumnos llegan mejor al parcial. ¿Alguien más lo ha intentado?',
        respuestas: [
          { id: 1, autor: 1, cuerpo: '¡Sí! En Aplicada lo hago con problemas de ordenamiento. Recomiendo rotar las parejas cada semana.', fecha: '2026-11-28T13:20:00', votos: [2] },
          { id: 2, autor: 3, cuerpo: 'Lo voy a probar en POO con ejercicios de modelado. Gracias por compartir.', fecha: '2026-11-29T12:00:00', votos: [2] }] },
      { id: 2, autor: 4, categoria: 'inquietudes', titulo: 'Choque de parciales el 17 de septiembre', fijado: true, cerrado: false, fecha: '2026-11-27T09:00:00', actividad: '2026-11-27T16:40:00',
        cuerpo: 'Varios alumnos de IMT me comentan que tienen 4 parciales el mismo día (17/09). ¿Podemos coordinarnos entre academias para escalonar las fechas?',
        respuestas: [{ id: 3, autor: 8, cuerpo: 'Buen punto, María. Lo revisamos en la próxima reunión de coordinación.', fecha: '2026-11-27T16:40:00', votos: [4] }] },
      { id: 3, autor: 5, categoria: 'ideas', titulo: 'Banco compartido de rúbricas', fijado: false, cerrado: false, fecha: '2026-11-26T11:00:00', actividad: '2026-11-26T11:00:00',
        cuerpo: 'Propongo crear una carpeta común con rúbricas de proyectos y exposiciones para que todos podamos reutilizarlas.', respuestas: [] },
    ],
    apariencia: {},
  };
}
