/* ===================== Estado y utilidades ===================== */
const CLAVE_ALMACEN = 'guias-ibero-prototipo-v1';
let S = cargar();
let avisos = [];
let borrador = null;            // contenido precargado al restaurar una versión
let respuestaPendiente = null;  // temporizador de la respuesta simulada del chat
let filtrosGuias = { q: '', periodo: '', academia: '', estado: '', propias: false };
let filtrosStats = { periodo: '2', academia: '', coord: '' };
let foroFiltro = { cat: '', q: '' };
let recuperacion = { paso: 'pedir', email: '' };

function cargar() {
  try {
    const t = localStorage.getItem(CLAVE_ALMACEN);
    if (t) { const d = JSON.parse(t); if (d && d.v === 1) return d; }
  } catch (e) { /* sin almacenamiento: se usan los datos iniciales */ }
  return datosIniciales();
}
function guardar() {
  try { localStorage.setItem(CLAVE_ALMACEN, JSON.stringify(S)); } catch (e) { /* ignorar */ }
}
function reiniciar() {
  S = datosIniciales();
  guardar();
  avisos = [{ t: 'ok', m: 'Se restauraron los datos de demostración.' }];
  ir('login');
}

const $ = (s, r = document) => r.querySelector(s);
const $$ = (s, r = document) => [...r.querySelectorAll(s)];
function esc(v) {
  return String(v == null ? '' : v).replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
}
const U = (id) => USUARIOS.find((u) => u.id === id);
const nombreDe = (u) => [u.nombre, u.ap, u.am].filter(Boolean).join(' ');
const corto = (u) => [u.nombre, u.ap].filter(Boolean).join(' ');
const iniciales = (n) => n.split(' ').filter(Boolean).slice(0, 2).map((p) => p[0]).join('').toUpperCase();
const yo = () => (S.sesion ? U(S.sesion) : null);
const periodo = (id) => PERIODOS.find((p) => p.id === Number(id));
const G = (id) => S.guias.find((g) => g.id === Number(id));
const ahora = () => { const d = new Date(); d.setSeconds(0, 0); return new Date(d.getTime() - d.getTimezoneOffset() * 60000).toISOString().slice(0, 19); };
function fecha(iso, hora = true) {
  if (!iso) return '';
  const [d, t] = iso.split('T');
  const [a, m, dd] = d.split('-');
  return `${dd}/${m}/${a}` + (hora && t ? ' ' + t.slice(0, 5) : '');
}
function aviso(tipo, m) { avisos.push({ t: tipo, m }); }
let saltarHash = false;
function ir(ruta) {
  // Cambia de pantalla de inmediato; el evento hashchange que sigue se ignora
  if (location.hash !== '#' + ruta) { saltarHash = true; location.hash = ruta; }
  render();
}

const ESTADOS = { pendiente: 'Sin iniciar', en_proceso: 'En proceso', cerrado: 'Cerrada' };
const CATEGORIAS = { tips: 'Tips y buenas prácticas', feedback: 'Feedback entre colegas', inquietudes: 'Inquietudes', ideas: 'Ideas de mejora', general: 'General' };

/* ===================== Reglas de acceso (como en la base de datos) ===================== */
function misMaterias(u) { return [...new Set(S.guias.filter((g) => g.maestro === u.id && g.periodo !== 1).map((g) => g.materia))]; }
function cadena(m) {
  const res = [{ m, pos: 0 }];
  const vistos = new Set([m]);
  for (const sentido of [-1, 1]) {
    let frente = [m], nivel = 0;
    while (frente.length && nivel < 30) {
      nivel += 1;
      const sig = [];
      for (const x of frente) {
        for (const [mat, req] of SERIACION) {
          const otra = sentido < 0 ? (mat === x ? req : null) : (req === x ? mat : null);
          if (otra && !vistos.has(otra)) { vistos.add(otra); res.push({ m: otra, pos: sentido * nivel }); sig.push(otra); }
        }
      }
      frente = sig;
    }
  }
  return res.sort((a, b) => a.pos - b.pos);
}
function puedeVer(g, u) {
  if (u.rol === 'admin' || g.maestro === u.id) return true;
  const mat = MATERIAS[g.materia];
  if (u.rol === 'coordinador' && mat.carreras.some((c) => (u.coordinaciones || []).includes(CARRERAS[c].coord))) return true;
  if (u.rol === 'jefe_academia' && (u.academias || []).includes(mat.acad)) return true;
  const mias = misMaterias(u);
  return cadena(g.materia).some((e) => e.pos !== 0 && mias.includes(e.m));
}
const puedeEditar = (g, u) => g.maestro === u.id && g.estado !== 'cerrado';
const gestiona = (g, u) => u.rol === 'admin' || (u.rol === 'coordinador' && (u.coordinaciones || []).includes(MATERIAS[g.materia].coord));
const esSupervisor = (u) => ['coordinador', 'jefe_academia', 'admin'].includes(u.rol);
const visibles = (u) => S.guias.filter((g) => puedeVer(g, u));
function relacion(g, u) {
  if (g.maestro === u.id) return null;
  const mias = misMaterias(u);
  const c = cadena(g.materia).filter((e) => e.pos !== 0 && mias.includes(e.m)).sort((a, b) => Math.abs(a.pos) - Math.abs(b.pos))[0];
  if (!c) return null;
  return { anterior: c.pos > 0, niveles: Math.abs(c.pos), materia: MATERIAS[c.m].nombre };
}
function completitud(c) {
  const llenas = ESQUEMA.filter((s) => (s.tipo === 'texto' ? (c[s.clave] || '').trim() : (c[s.clave] || []).length)).length;
  return Math.round((100 * llenas) / ESQUEMA.length);
}
function retroPend(g) { return g.retros.filter((r) => !r.atendida).length; }

/* Mensajes */
function contactos(u) {
  const ids = new Set();
  if (esSupervisor(u)) visibles(u).forEach((g) => { if (g.maestro !== u.id) ids.add(g.maestro); });
  USUARIOS.filter((o) => esSupervisor(o) && o.id !== u.id).forEach((o) => {
    if (S.guias.some((g) => g.maestro === u.id && puedeVer(g, o))) ids.add(o.id);
  });
  return [...ids].map(U).sort((a, b) => nombreDe(a).localeCompare(nombreDe(b)));
}
const hayConversacion = (a, b) => S.mensajes.some((m) => (m.de === a && m.para === b) || (m.de === b && m.para === a));
const puedeEscribir = (u, otro) => otro !== u.id && (hayConversacion(u.id, otro) || contactos(u).some((c) => c.id === otro));
function conversaciones(u) {
  const por = new Map();
  S.mensajes.forEach((m) => {
    if (m.de !== u.id && m.para !== u.id) return;
    const otro = m.de === u.id ? m.para : m.de;
    por.set(otro, m);
  });
  return [...por.entries()].map(([otro, ult]) => ({ otro: U(otro), ult, noLeidos: S.mensajes.filter((m) => m.de === otro && m.para === u.id && !m.leido).length }))
    .sort((a, b) => b.ult.id - a.ult.id);
}
const noLeidos = (u) => S.mensajes.filter((m) => m.para === u.id && !m.leido).length;

/* ===================== Íconos ===================== */
const ICONOS = {
  inicio: '<path d="M3 10.5 12 3l9 7.5V20a1 1 0 0 1-1 1h-5v-6h-6v6H4a1 1 0 0 1-1-1z"/>',
  guias: '<path d="M4 4.5A1.5 1.5 0 0 1 5.5 3H19v15H5.5A1.5 1.5 0 0 0 4 19.5z"/><path d="M4 19.5A1.5 1.5 0 0 0 5.5 21H19v-3"/><path d="M8 7h7M8 10.5h7"/>',
  mensajes: '<path d="M21 12a8 8 0 0 1-11.6 7.1L4 20.5l1.4-4.9A8 8 0 1 1 21 12z"/>',
  foro: '<path d="M17 9h2a2 2 0 0 1 2 2v9l-3-2.5h-7a2 2 0 0 1-2-2V15"/><path d="M3 5a2 2 0 0 1 2-2h8a2 2 0 0 1 2 2v6a2 2 0 0 1-2 2H7l-4 3z"/>',
  estadisticas: '<path d="M4 20V10M10 20V4M16 20v-7M22 20H2"/>',
  salir: '<path d="M9 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h4M16 17l5-5-5-5M21 12H9"/>',
  llave: '<circle cx="7.5" cy="15.5" r="4.5"/><path d="m10.7 12.3 9.3-9.3M16 7l3 3M19 4l2 2"/>',
  candado: '<rect x="4" y="11" width="16" height="10" rx="2"/><path d="M8 11V7a4 4 0 0 1 8 0v4"/>',
  ojo: '<path d="M2 12s3.5-7 10-7 10 7 10 7-3.5 7-10 7S2 12 2 12z"/><circle cx="12" cy="12" r="3"/>',
  enlace: '<path d="M10 13a5 5 0 0 0 7.5.5l3-3a5 5 0 0 0-7-7l-1.7 1.7"/><path d="M14 11a5 5 0 0 0-7.5-.5l-3 3a5 5 0 0 0 7 7l1.7-1.7"/>',
  enviar: '<path d="m22 2-7 20-4-9-9-4z"/><path d="M22 2 11 13"/>',
  descargar: '<path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4M7 10l5 5 5-5M12 15V3"/>',
  pulgar: '<path d="M7 10v11H4a1 1 0 0 1-1-1v-9a1 1 0 0 1 1-1zM7 10l4-8a3 3 0 0 1 3 3v4h5.5a2 2 0 0 1 2 2.3l-1.4 8A2 2 0 0 1 18.1 21H7"/>',
  pin: '<path d="M12 17v5M9 3h6l-1 6 4 4H6l4-4z"/>',
  paleta: '<path d="M12 3a9 9 0 1 0 0 18c1.1 0 1.7-.8 1.7-1.6 0-.5-.2-.8-.4-1.1-.3-.3-.4-.7-.4-1.1 0-.9.7-1.6 1.6-1.6H16a5 5 0 0 0 5-5c0-4-4-7.6-9-7.6z"/><circle cx="7.5" cy="11" r="1"/><circle cx="10" cy="7" r="1"/><circle cx="15" cy="7.5" r="1"/>',
  ayuda: '<circle cx="12" cy="12" r="9"/><path d="M9.5 9a2.5 2.5 0 1 1 3.5 2.3c-.6.3-1 .9-1 1.6v.6M12 17h.01"/>',
};
const ic = (n) => `<svg class="icono" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${ICONOS[n] || ''}</svg>`;
const chipEstado = (e) => `<span class="chip chip-${e}">${ESTADOS[e]}</span>`;
const avance = (p) => `<span class="avance" title="Secciones con información: ${p} %"><span class="avance-barra"><span style="width:${p}%"></span></span><small>${p} %</small></span>`;

/* ===================== Apariencia ===================== */
const TEMAS = {
  ibero: ['Rojo Ibero', '#e20134', '#e20134'], 'ibero-claro': ['Blanco y rojo', '#e20134', '#ffffff'],
  azul: ['Azul marino', '#1d4e89', '#0f2a4a'], verde: ['Verde', '#0f7b4a', '#0b3b26'],
  morado: ['Morado', '#6a3fb5', '#2a1a4d'], grafito: ['Grafito', '#3a4a5f', '#151a21'], personalizado: ['Mi color', null, null],
};
const MODOS = { claro: 'Claro', oscuro: 'Oscuro', sistema: 'Según mi dispositivo' };
function lum(hex) {
  const c = [1, 3, 5].map((i) => parseInt(hex.slice(i, i + 2), 16) / 255).map((v) => (v <= 0.03928 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4));
  return 0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2];
}
const textoSobre = (hex) => { const l = lum(hex); return 1.05 / (l + 0.05) >= (l + 0.05) / 0.0625 ? '#ffffff' : '#1a1d23'; };
function aplicarApariencia(a) {
  const h = document.documentElement;
  a = a || { tema: 'ibero', modo: 'claro', color: '#e20134' };
  h.dataset.tema = a.tema;
  h.dataset.modo = a.modo;
  if (a.tema === 'personalizado' && a.color) { h.style.setProperty('--primario', a.color); h.style.setProperty('--sobre-primario', textoSobre(a.color)); }
  else { h.style.removeProperty('--primario'); h.style.removeProperty('--sobre-primario'); }
}

/* ===================== Estructura general ===================== */
function bloqueAvisos() {
  if (!avisos.length) return '';
  const h = `<div class="avisos">${avisos.map((a) => `<div class="aviso aviso-${a.t}" role="status">${esc(a.m)}</div>`).join('')}</div>`;
  avisos = [];
  return h;
}
function shell(ruta, contenido) {
  const u = yo();
  const nl = noLeidos(u);
  const act = (r) => (ruta === r || ruta.startsWith(r + '-') ? 'activo' : '');
  const nav = [
    `<a href="#inicio" class="${act('inicio')}">${ic('inicio')} Inicio</a>`,
    `<a href="#guias" class="${ruta.startsWith('guia') || ruta.startsWith('editar') || ruta.startsWith('historial') || ruta.startsWith('version') ? 'activo' : ''}">${ic('guias')} Guías de estudio</a>`,
    `<a href="#mensajes" class="${ruta.startsWith('mensajes') || ruta.startsWith('chat') ? 'activo' : ''}">${ic('mensajes')} Mensajes <span class="contador" ${nl ? '' : 'hidden'}>${nl}</span></a>`,
    `<a href="#foro" class="${ruta.startsWith('foro') || ruta.startsWith('tema') ? 'activo' : ''}">${ic('foro')} Foro docente</a>`,
  ];
  if (u.rol === 'admin') nav.push(`<a href="#estadisticas" class="${act('estadisticas')}">${ic('estadisticas')} Estadísticas</a>`);
  return `
<div class="app">
  <aside class="lateral" id="lateral">
    <a class="marca" href="#inicio"><span class="logo-ibero" role="img" aria-label="IBERO Ciudad de México"></span><span class="marca-texto">Guías de Estudio<small>Coordinación de Electrónica</small></span></a>
    <div class="tarjeta-usuario"><span class="avatar">${iniciales(nombreDe(u))}</span><div><strong>${esc(nombreDe(u))}</strong><span class="rol-chip">${ROL[u.rol]}</span></div></div>
    <nav class="nav" aria-label="Principal">${nav.join('')}</nav>
    <div class="lateral-pie nav">
      <a href="#ayuda" class="${act('ayuda')}">${ic('ayuda')} Ayuda</a>
      <a href="#apariencia" class="${act('apariencia')}">${ic('paleta')} Apariencia</a>
      <a href="#password" class="${act('password')}">${ic('llave')} Cambiar contraseña</a>
      <button type="button" class="nav-boton" data-accion="salir">${ic('salir')} Cerrar sesión</button>
    </div>
  </aside>
  <div class="principal">
    <header class="barra-movil">
      <button type="button" aria-label="Abrir menú" data-menu>☰</button>
      <a href="#inicio" class="fila" style="gap:.5rem"><span class="logo-ibero chico" role="img" aria-label="IBERO Ciudad de México"></span><span class="peq">Guías de Estudio</span></a>
      <a href="#mensajes" class="empujar-derecha" aria-label="Mensajes">${ic('mensajes')}<span class="contador" ${nl ? '' : 'hidden'}>${nl}</span></a>
    </header>
    <main class="contenido">${bloqueAvisos()}${contenido}</main>
  </div>
</div>`;
}
function publico(formulario, extra = '') {
  return `
<div class="login">
  <section class="login-portada">
    <div class="login-institucion"><img class="login-escudo" src="${IMG.escudo}" alt="Universidad Iberoamericana Ciudad de México"><span class="login-area">Coordinación de Electrónica</span></div>
    <h1>Guías de estudio y planes de trabajo docentes</h1>
    ${extra}
  </section>
  <section class="login-form"><div class="login-caja">
    <img class="login-logo-rojo" src="${IMG.iberoRojo}" alt="IBERO Ciudad de México">
    ${formulario}
    <p class="login-pie">Universidad Iberoamericana Ciudad de México · Coordinación de Electrónica</p>
  </div></section>
</div>`;
}

/* ===================== Pantallas públicas ===================== */
function vLogin() {
  const rapidos = [1, 2, 4, 7, 9, 10, 12].map((id) => {
    const u = U(id);
    return `<button type="button" class="rapido" data-entrar="${u.id}"><span class="avatar chico">${iniciales(nombreDe(u))}</span><span><strong>${esc(corto(u))}</strong><small>${ROL[u.rol]} · ${esc(u.nota)}</small></span></button>`;
  }).join('');
  return publico(`
    <h2>Iniciar sesión</h2>
    <p class="tenue">Usa tu correo institucional. El sistema reconoce tu rol automáticamente.</p>
    ${bloqueAvisos()}
    <form class="formulario" id="form-login" novalidate>
      <label>Correo <input type="email" id="login-email" name="email" required autocomplete="username" placeholder="nombre@universidad.edu"></label>
      <label>Contraseña <input type="password" id="login-pass" name="password" required autocomplete="current-password"></label>
      <button class="btn btn-primario btn-ancho" type="submit">Entrar</button>
    </form>
    <p class="login-enlace"><a href="#recuperar">¿Olvidaste tu contraseña?</a></p>
    <div class="rapidos">
      <p class="rapidos-titulo">Prototipo: entra con un clic como</p>
      ${rapidos}
      <p class="tenue peq" style="margin:.4rem 0 0">También puedes escribir cualquier correo de la lista con cualquier contraseña.</p>
    </div>`,
  `<p>Captura tu guía del semestre, consulta las de toda la cadena de seriación de tu materia y comparte experiencias con tus colegas.</p>
   <div class="roles-login">
     <div><strong>Maestro</strong>Edita su guía y consulta las de su cadena de seriación.</div>
     <div><strong>Coordinador</strong>Da seguimiento a las guías de las carreras de su coordinación.</div>
     <div><strong>Jefe de academia</strong>Da seguimiento a las guías de su academia.</div>
     <div><strong>Administrador</strong>Consulta todas las guías y sus estadísticas.</div>
   </div>`);
}
function vRecuperar() {
  if (recuperacion.paso === 'enviado') {
    return publico(`<h2>Recuperar contraseña</h2>
      <div class="aviso aviso-ok" role="status">Si <strong>${esc(recuperacion.email)}</strong> está registrado, te enviamos un enlace para elegir una contraseña nueva. Revisa tu bandeja de entrada y la carpeta de correo no deseado. El enlace caduca en 30 minutos.</div>
      <div class="nota-proto">En el sistema real el enlace llega por correo. En el prototipo puedes abrirlo aquí:<button class="btn btn-ancho" type="button" data-accion="abrir-enlace" style="margin-top:.6rem">Abrir el enlace del correo</button></div>
      <p class="login-enlace"><a href="#login">← Volver a iniciar sesión</a></p>`);
  }
  if (recuperacion.paso === 'nueva') {
    return publico(`<h2>Elige tu nueva contraseña</h2>
      <p class="tenue">Cuenta: <strong>${esc(recuperacion.email)}</strong></p>
      ${bloqueAvisos()}
      <form class="formulario" id="form-nueva" novalidate>
        <label>Nueva contraseña <input type="password" id="nueva-1" required autocomplete="new-password"></label>
        <label>Confirmar contraseña <input type="password" id="nueva-2" required autocomplete="new-password"></label>
        <p class="tenue peq" style="margin:0">Mínimo 8 caracteres, con letras y números. Al guardarla se cerrarán tus sesiones abiertas.</p>
        <button class="btn btn-primario btn-ancho" type="submit">Guardar contraseña</button>
      </form>`);
  }
  return publico(`<h2>Recuperar contraseña</h2>
    ${bloqueAvisos()}
    <p class="tenue">Escribe el correo con el que entras al sistema y te enviaremos un enlace para restablecer tu contraseña.</p>
    <form class="formulario" id="form-recuperar" novalidate>
      <label>Correo <input type="email" id="rec-email" required placeholder="nombre@universidad.edu"></label>
      <button class="btn btn-primario btn-ancho" type="submit">Enviar enlace</button>
    </form>
    <p class="login-enlace"><a href="#login">← Volver a iniciar sesión</a></p>`);
}
function validarPassword(a, b, email) {
  if (a.length < 8) return 'La contraseña debe tener al menos 8 caracteres.';
  if (!/[a-záéíóúñ]/i.test(a) || !/\d/.test(a)) return 'La contraseña debe combinar letras y números.';
  if (email && [email.toLowerCase(), email.split('@')[0].toLowerCase()].includes(a.toLowerCase())) return 'La contraseña no puede ser tu correo.';
  if (a !== b) return 'Las contraseñas no coinciden.';
  return null;
}

/* ===================== Inicio ===================== */
function vCadena(materia, porMateria = 3) {
  const c = cadena(materia);
  if (c.length <= 1) return '';
  const u = yo();
  return `<ol class="cadena">${c.map((e) => {
    const rel = e.pos < 0 ? 'anterior' : e.pos > 0 ? 'siguiente' : 'actual';
    const guias = S.guias.filter((g) => g.materia === e.m && puedeVer(g, u)).sort((a, b) => b.periodo - a.periodo);
    const pos = e.pos < 0 ? `${-e.pos} antes` : e.pos > 0 ? `${e.pos} después` : 'Esta materia';
    return `<li class="eslabon eslabon-${rel}"><span class="eslabon-punto" aria-hidden="true"></span><div class="eslabon-cuerpo">
      <span class="eslabon-pos">${pos}</span><div><strong>${esc(MATERIAS[e.m].nombre)}</strong> <span class="tenue peq">${e.m}</span></div>
      ${rel === 'actual' ? '' : (guias.length ? guias.slice(0, porMateria).map((g) => `<div class="eslabon-guia"><a href="#guia-${g.id}">${esc(corto(U(g.maestro)))} · ${periodo(g.periodo).nombre}</a> ${chipEstado(g.estado)}</div>`).join('') : '<div class="tenue peq">Sin guías registradas.</div>')}
    </div></li>`;
  }).join('')}</ol>`;
}
function vInicio() {
  const u = yo();
  const mias = S.guias.filter((g) => g.maestro === u.id).sort((a, b) => b.periodo - a.periodo);
  let html = `<div class="encabezado-pagina"><div><h1>Hola, ${esc(u.nombre)}</h1><p class="tenue">${ROL[u.rol]}${alcance(u)}</p></div></div>`;
  if (esSupervisor(u)) {
    const al = visibles(u).filter((g) => g.maestro !== u.id);
    const cont = (e) => al.filter((g) => g.estado === e).length;
    const prom = al.length ? Math.round(al.reduce((s, g) => s + completitud(g.contenido), 0) / al.length) : 0;
    const seg = al.filter((g) => g.estado !== 'cerrado').sort((a, b) => completitud(a.contenido) - completitud(b.contenido)).slice(0, 8);
    html += `<div class="indicadores">
      <a class="indicador" href="#guias"><span class="numero">${al.length}</span>Guías en tu alcance</a>
      <div class="indicador"><span class="numero">${new Set(al.map((g) => g.maestro)).size}</span>Maestros</div>
      ${Object.keys(ESTADOS).map((e) => `<a class="indicador" href="#guias" data-filtro-estado="${e}"><span class="numero">${cont(e)}</span><span><i class="punto seg-${e}"></i> ${ESTADOS[e]}</span></a>`).join('')}
      <div class="indicador"><span class="numero">${prom}<small> %</small></span>Avance promedio</div></div>
    <section class="tarjeta"><div class="fila-entre"><h2>Seguimiento: guías con menor avance</h2><a href="#guias">Ver todas →</a></div>
    ${seg.length ? `<div class="tabla-envoltura" style="box-shadow:none"><table class="tabla"><thead><tr><th>Maestro</th><th>Materia</th><th>Periodo</th><th>Estado</th><th>Avance</th><th></th></tr></thead><tbody>
      ${seg.map((g) => `<tr><td>${esc(nombreDe(U(g.maestro)))}</td><td><a href="#guia-${g.id}">${esc(MATERIAS[g.materia].nombre)}</a></td><td>${periodo(g.periodo).nombre}</td><td>${chipEstado(g.estado)}</td><td>${avance(completitud(g.contenido))}</td>
      <td class="col-acciones"><a class="btn btn-chico" href="#chat-${g.maestro}">${ic('mensajes')} Mensaje</a></td></tr>`).join('')}
    </tbody></table></div>` : '<p class="vacio-chico">Todas las guías de tu alcance están cerradas.</p>'}
    ${u.rol === 'admin' ? `<p><a class="btn" href="#estadisticas">${ic('estadisticas')} Ver estadísticas completas</a></p>` : ''}</section>`;
  }
  if (mias.length) {
    html += `<h2>Mis guías de estudio</h2><div class="tarjetas">${mias.map((g) => `
      <a class="tarjeta tarjeta-guia" href="#guia-${g.id}"><div class="fila-entre"><span class="tenue peq">${g.materia} · Grupo ${g.grupo}</span>${chipEstado(g.estado)}</div>
      <span class="titulo">${esc(MATERIAS[g.materia].nombre)}</span><span class="tenue peq">${periodo(g.periodo).nombre}</span>${avance(completitud(g.contenido))}
      ${retroPend(g) ? `<span class="chip chip-alerta">${retroPend(g)} retroalimentación(es) por atender</span>` : ''}</a>`).join('')}</div>`;
  }
  const mats = [...new Set(mias.filter((g) => g.periodo !== 1).map((g) => g.materia))].filter((m) => cadena(m).length > 1);
  const convs = conversaciones(u).slice(0, 4);
  html += `<div class="dos-columnas" style="margin-top:1.2rem"><div>
    ${mats.map((m) => `<section class="tarjeta"><h2>Cadena de seriación · ${esc(MATERIAS[m].nombre)}</h2><p class="tenue peq">Lo que tus alumnos traen de las materias anteriores y lo que esperan de ellos las siguientes. Solo lectura.</p>${vCadena(m, 2)}</section>`).join('')}
    <section class="tarjeta"><div class="fila-entre"><h2>Foro docente</h2><a href="#foro">Ir al foro →</a></div><ul class="lista-simple">
      ${temasOrdenados().slice(0, 4).map((t) => `<li><div class="crece"><a href="#tema-${t.id}">${esc(t.titulo)}</a><br><span class="tenue peq">${CATEGORIAS[t.categoria]} · ${esc(corto(U(t.autor)))} · ${t.respuestas.length} respuesta(s)</span></div></li>`).join('')}</ul></section>
  </div><aside><section class="tarjeta"><div class="fila-entre"><h2>Mensajes</h2><a href="#mensajes">Abrir →</a></div>
    ${convs.length ? `<ul class="lista-simple">${convs.map((c) => `<li><span class="avatar chico">${iniciales(nombreDe(c.otro))}</span><div class="crece"><a href="#chat-${c.otro.id}"><strong>${esc(nombreDe(c.otro))}</strong></a><div class="tenue peq recorte">${c.ult.de === u.id ? 'Tú: ' : ''}${esc(c.ult.texto)}</div></div>${c.noLeidos ? `<span class="contador">${c.noLeidos}</span>` : ''}</li>`).join('')}</ul>` : '<p class="vacio-chico">Aún no tienes conversaciones.</p>'}
  </section></aside></div>`;
  return html;
}
function alcance(u) {
  if (u.rol === 'admin') return ' · Todas las guías de la institución';
  if (u.rol === 'coordinador') return ' · ' + u.coordinaciones.map((c) => 'Coordinación: ' + COORDS[c]).join(' · ');
  if (u.rol === 'jefe_academia') return ' · ' + u.academias.map((a) => 'Academia: ' + ACADEMIAS[a]).join(' · ');
  return '';
}

/* ===================== Guías ===================== */
function vGuias() {
  const u = yo();
  const f = filtrosGuias;
  const lista = visibles(u).filter((g) => {
    const t = (MATERIAS[g.materia].nombre + ' ' + g.materia + ' ' + nombreDe(U(g.maestro))).toLowerCase();
    return (!f.q || t.includes(f.q.toLowerCase())) && (!f.periodo || g.periodo === Number(f.periodo)) &&
      (!f.academia || MATERIAS[g.materia].acad === f.academia) && (!f.estado || g.estado === f.estado) && (!f.propias || g.maestro === u.id);
  }).sort((a, b) => b.periodo - a.periodo || MATERIAS[a.materia].nombre.localeCompare(MATERIAS[b.materia].nombre));
  const op = (obj, sel) => Object.entries(obj).map(([k, v]) => `<option value="${k}" ${String(sel) === String(k) ? 'selected' : ''}>${v}</option>`).join('');
  return `<div class="encabezado-pagina"><div><h1>Guías de estudio</h1><p class="tenue">Todas las guías que puedes consultar según tu rol.</p></div></div>
  <form class="filtros" id="form-filtros" role="search">
    <input type="search" id="f-q" value="${esc(f.q)}" placeholder="Buscar materia, clave o maestro" aria-label="Buscar">
    <select id="f-periodo" aria-label="Periodo"><option value="">Todos los periodos</option>${op(Object.fromEntries(PERIODOS.map((p) => [p.id, p.nombre])), f.periodo)}</select>
    <select id="f-academia" aria-label="Academia"><option value="">Todas las academias</option>${op(ACADEMIAS, f.academia)}</select>
    <select id="f-estado" aria-label="Estado"><option value="">Todos los estados</option>${op(ESTADOS, f.estado)}</select>
    <label class="check"><input type="checkbox" id="f-propias" ${f.propias ? 'checked' : ''}> Solo mis guías</label>
  </form>
  ${lista.length ? `<div class="tabla-envoltura"><table class="tabla"><thead><tr><th>Materia</th><th>Maestro</th><th>Periodo</th><th>Academia</th><th>Estado</th><th>Avance</th><th>Actualizada</th></tr></thead><tbody>
    ${lista.map((g) => `<tr><td><a href="#guia-${g.id}">${esc(MATERIAS[g.materia].nombre)}</a><div class="tenue peq">${g.materia} · Grupo ${g.grupo} ${g.maestro === u.id ? '<span class="chip chip-en_proceso">Mía</span>' : ''} ${retroPend(g) ? `<span class="chip chip-alerta">${retroPend(g)} retro.</span>` : ''}</div></td>
    <td>${esc(nombreDe(U(g.maestro)))}<div class="tenue peq">${U(g.maestro).clave}</div></td><td>${periodo(g.periodo).nombre}</td><td>${ACADEMIAS[MATERIAS[g.materia].acad]}</td><td>${chipEstado(g.estado)}</td><td>${avance(completitud(g.contenido))}</td><td>${fecha(g.actualizado, false)}</td></tr>`).join('')}
  </tbody></table></div><p class="tenue peq">${lista.length} guía(s).</p>` : '<div class="vacio tarjeta">No hay guías con esos filtros.</div>'}`;
}
function valorCampo(c, v) {
  if (v === null || v === undefined || v === '') return '<span class="tenue">—</span>';
  if (c.tipo === 'fecha') return fecha(v, false);
  if (c.tipo === 'porcentaje') return v + ' %';
  if (c.tipo === 'texto_largo') return `<span class="texto-largo">${esc(v)}</span>`;
  return esc(v);
}
function vContenido(c) {
  return ESQUEMA.map((s) => {
    const v = c[s.clave];
    let cuerpo;
    if (!v || (Array.isArray(v) && !v.length) || (typeof v === 'string' && !v.trim())) cuerpo = '<p class="vacio-chico">Sin capturar.</p>';
    else if (s.tipo === 'texto') cuerpo = `<p class="texto-largo">${esc(v)}</p>`;
    else if (s.tipo === 'lista') cuerpo = `<ol>${v.map((x) => `<li>${esc(x)}</li>`).join('')}</ol>`;
    else {
      const total = s.clave === 'evaluacion' ? `<tfoot><tr><td></td><td><strong>Total</strong></td><td><strong>${v.reduce((a, r) => a + (Number(r.porcentaje) || 0), 0)} %</strong></td></tr></tfoot>` : '';
      cuerpo = `<div class="tabla-envoltura" style="box-shadow:none"><table class="tabla-interna"><thead><tr><th>#</th>${s.campos.map((x) => `<th>${x.etiqueta}</th>`).join('')}</tr></thead>
      <tbody>${v.map((r, i) => `<tr><td class="tenue">${i + 1}</td>${s.campos.map((x) => `<td>${valorCampo(x, r[x.nombre])}</td>`).join('')}</tr>`).join('')}</tbody>${total}</table></div>`;
    }
    return `<section class="bloque"><h2>${s.titulo}</h2>${cuerpo}</section>`;
  }).join('');
}
function ficha(g, selector) {
  const m = U(g.maestro);
  const mat = MATERIAS[g.materia];
  const c = (t, v, cand) => `<div><dt>${cand ? ic('candado') + ' ' : ''}${t}</dt><dd>${v}</dd></div>`;
  return `<dl class="ficha tarjeta">${c('Maestro', esc(nombreDe(m)), 1)}${c('Clave de profesor', m.clave || '—', 1)}${c('Materia', esc(mat.nombre), 1)}${c('Clave de materia', g.materia, 1)}${c('Grupo', g.grupo, 1)}
    <div ${selector ? 'style="grid-column: span 2"' : ''}><dt>Periodo escolar</dt><dd>${selector || periodo(g.periodo).nombre}</dd></div>${c('Academia', ACADEMIAS[mat.acad])}${c('Coordinación', COORDS[mat.coord])}</dl>`;
}
function encabezado(g, titulo) {
  return `<div class="encabezado-guia"><div><p class="miga"><a href="#guias">Guías de estudio</a> / ${g.materia}</p><h1>${esc(titulo || MATERIAS[g.materia].nombre)} <small>· ${periodo(g.periodo).nombre}</small></h1></div>
  <div class="estado">${chipEstado(g.estado)}${g.versiones.length ? `<span class="tenue peq">Versión ${g.versiones.length} · ${fecha(g.actualizado)}</span>` : ''}</div></div>`;
}
function vGuia(id) {
  const g = G(id); const u = yo();
  if (!g) return vError('No encontrado', 'La guía no existe.');
  if (!puedeVer(g, u)) return vError('Sin permiso', 'No tienes permiso para ver esta guía.');
  const esMia = g.maestro === u.id;
  const rel = relacion(g, u);
  const puedeRetro = esSupervisor(u) && !esMia;
  const ges = gestiona(g, u);
  let cinta = '';
  if (rel) cinta = `<div class="cinta cinta-seriada">${ic('enlace')}<span>Esta materia va <strong>${rel.niveles} ${rel.niveles === 1 ? 'materia' : 'materias'} ${rel.anterior ? 'antes' : 'después'}</strong> de ${esc(rel.materia)} en la cadena de seriación. Solo lectura.</span></div>`;
  else if (!esMia) cinta = `<div class="cinta cinta-lectura">${ic('ojo')}<span>Modo consulta: solo el maestro asignado puede editar esta guía.</span></div>`;
  const cad = vCadena(g.materia, 4);
  return `${encabezado(g)}${cinta}
  ${g.estado === 'cerrado' ? '<div class="aviso aviso-info">Esta guía está cerrada. La coordinación a cargo de la materia o un administrador pueden reabrirla.</div>' : ''}
  <div class="acciones">
    ${puedeEditar(g, u) ? `<a class="btn btn-primario" href="#editar-${g.id}">Editar guía</a>` : ''}
    ${esSupervisor(u) && !esMia ? `<a class="btn" href="#chat-${g.maestro}">${ic('mensajes')} Mensaje a ${esc(U(g.maestro).nombre)}</a>` : ''}
    <a class="btn" href="#historial-${g.id}">Historial de versiones</a>
    ${ges && g.estado === 'en_proceso' ? `<details class="desplegable"><summary class="btn">Cerrar guía</summary><form class="formulario tarjeta" data-form="cerrar" data-id="${g.id}">
      <label>Comentario (opcional) <textarea id="cerrar-comentario" rows="2"></textarea></label><p class="tenue peq">Al cerrarla, el maestro ya no podrá editarla hasta que se reabra.</p>
      <button class="btn btn-peligro" type="submit">Confirmar cierre</button></form></details>` : ''}
    ${ges && g.estado === 'cerrado' ? `<details class="desplegable"><summary class="btn">Reabrir guía</summary><form class="formulario tarjeta" data-form="reabrir" data-id="${g.id}">
      <label>Motivo (obligatorio) <textarea id="reabrir-motivo" rows="2" required></textarea></label><button class="btn btn-primario" type="submit">Confirmar reapertura</button></form></details>` : ''}
    ${ges && g.estado === 'pendiente' ? '<span class="tenue peq" style="align-self:center">Se podrá cerrar cuando el maestro capture la guía.</span>' : ''}
  </div>
  ${ficha(g)}
  <div class="dos-columnas"><div class="tarjeta"><div class="fila-entre" style="margin-bottom:.6rem"><span class="tenue peq">Avance de captura</span>${avance(completitud(g.contenido))}</div>${vContenido(g.contenido)}</div>
  <aside>
    ${cad ? `<section class="tarjeta"><h2>Cadena de seriación</h2><p class="tenue peq">Todas las materias anteriores y posteriores. Consulta de solo lectura.</p>${cad}</section>` : ''}
    <section class="tarjeta" id="retroalimentacion"><h2>Retroalimentación</h2>
      ${puedeRetro ? `<form class="formulario" data-form="retro" data-id="${g.id}"><textarea id="retro-texto" rows="3" required placeholder="Observaciones formales sobre la guía" aria-label="Retroalimentación"></textarea><button class="btn btn-primario" type="submit">Enviar</button></form>` : ''}
      ${g.retros.length ? g.retros.slice().sort((a, b) => a.atendida - b.atendida || b.id - a.id).map((r) => `<article class="retro ${r.atendida ? 'retro-atendida' : ''}">
        <header><strong>${esc(nombreDe(U(r.autor)))}</strong><span class="tenue">${fecha(r.fecha)}${r.version ? ' · v' + r.version : ''}</span></header><p class="texto-largo">${esc(r.comentario)}</p>
        <footer>${r.atendida ? '<span class="chip chip-si">Atendida</span>' : '<span class="chip chip-alerta">Por atender</span>'}
        ${esMia || r.autor === u.id ? `<button class="btn-link" type="button" data-accion="retro-marcar" data-id="${g.id}" data-r="${r.id}">${r.atendida ? 'Marcar por atender' : 'Marcar atendida'}</button>` : ''}
        ${r.autor === u.id ? `<button class="btn-link peligro" type="button" data-accion="confirmar" data-siguiente="retro-borrar" data-id="${g.id}" data-r="${r.id}">Borrar</button>` : ''}</footer></article>`).join('') : '<p class="vacio-chico">Sin retroalimentación.</p>'}
    </section>
    <section class="tarjeta"><h2>Últimas versiones</h2>${g.versiones.slice().reverse().slice(0, 5).map((v) => `<p class="peq"><a href="#version-${g.id}-${v.n}">Versión ${v.n}</a><br><span class="tenue">${esc(nombreDe(U(v.autor)))} · ${fecha(v.fecha)}</span></p>`).join('') || '<p class="vacio-chico">Aún no hay versiones.</p>'}</section>
  </aside></div>`;
}

/* Editor */
function renglonLista(s, v = '') {
  return `<div class="renglon"><input name="${s.clave}" value="${esc(v)}" maxlength="1000" placeholder="${esc(s.placeholder || '')}" aria-label="${s.singular}"><button type="button" class="btn-quitar" data-quitar aria-label="Quitar">×</button></div>`;
}
function renglonTabla(s, r = {}) {
  return `<div class="renglon-tabla"><span class="numero-renglon"></span><div class="campos-renglon">${s.campos.map((c) => {
    const v = r[c.nombre] == null ? '' : r[c.nombre];
    const et = `<span>${c.etiqueta}${c.requerido ? ' <span class="req">*</span>' : ''}</span>`;
    if (c.tipo === 'texto_largo') return `<label class="ancho-${c.ancho}">${et}<textarea name="${s.clave}__${c.nombre}" rows="2" placeholder="${esc(c.placeholder || '')}">${esc(v)}</textarea></label>`;
    const tipo = c.tipo === 'fecha' ? 'type="date"' : (c.tipo === 'entero' || c.tipo === 'porcentaje') ? `type="number" min="0" max="${c.tipo === 'porcentaje' ? 100 : 1000}" inputmode="numeric"` : 'maxlength="300"';
    return `<label class="ancho-${c.ancho}">${et}<input name="${s.clave}__${c.nombre}" value="${esc(v)}" placeholder="${esc(c.placeholder || '')}" ${tipo} ${c.tipo === 'porcentaje' ? 'data-porcentaje' : ''}></label>`;
  }).join('')}</div><button type="button" class="btn-quitar" data-quitar aria-label="Quitar ${s.singular}">×</button></div>`;
}
function vEditar(id) {
  const g = G(id); const u = yo();
  if (!g || !puedeVer(g, u)) return vError('Sin permiso', 'No tienes permiso para ver esta guía.');
  if (!puedeEditar(g, u)) { aviso('error', 'Solo puedes consultar esta guía: la edita únicamente el maestro asignado mientras no esté cerrada.'); return vGuia(id); }
  const c = (borrador && borrador.id === g.id) ? borrador.contenido : g.contenido;
  const per = (borrador && borrador.id === g.id && borrador.periodo) || g.periodo;
  borrador = null;
  const periodos = PERIODOS.filter((p) => p.activo || p.id === g.periodo);
  const selector = `<select id="ed-periodo" aria-label="Periodo escolar">${periodos.map((p) => `<option value="${p.id}" ${p.id === per ? 'selected' : ''}>${p.nombre} (${fecha(p.ini, false)} – ${fecha(p.fin, false)})</option>`).join('')}</select>`;
  const cad = cadena(g.materia).filter((e) => e.pos !== 0).map((e) => ({ e, gu: S.guias.filter((x) => x.materia === e.m && puedeVer(x, u)).sort((a, b) => b.periodo - a.periodo)[0] })).filter((x) => x.gu);
  return `${encabezado(g, 'Editar guía · ' + MATERIAS[g.materia].nombre)}
  <form id="form-plan" data-id="${g.id}" novalidate>
    <div class="cinta cinta-lectura" style="justify-content:space-between;flex-wrap:wrap"><span>¿Primera vez? Cada sección tiene un desplegable <strong>«¿Cómo llenarla?»</strong> con instrucciones y un ejemplo.</span><a href="#ayuda">Ver la guía de llenado completa</a></div>
    ${ficha(g, selector)}
    <p class="tenue peq" style="margin-top:-.5rem">${ic('candado')} Los datos con candado vienen de tu registro y no se pueden cambiar aquí.</p>
    <div class="editor-layout"><div>
      ${ESQUEMA.map((s) => `<section class="tarjeta seccion-editor" id="sec-${s.clave}"><header><div><h2>${s.titulo}${s.requerido ? ' <span class="req">*</span>' : ''}</h2>${s.ayuda ? `<p class="tenue">${s.ayuda}</p>` : ''}</div>
        ${s.tipo !== 'texto' ? `<button class="btn btn-chico" type="button" data-agregar="${s.clave}">+ Agregar ${s.singular}</button>` : ''}</header>
        <details class="como-llenar"><summary>¿Cómo llenarla?</summary><p>${esc(s.instrucciones)}</p><div class="ejemplo"><span>Ejemplo</span><p class="texto-largo">${esc(s.ejemplo)}</p></div></details>
        ${s.tipo === 'texto' ? `<textarea name="${s.clave}" rows="4" maxlength="5000" placeholder="${esc(s.placeholder || '')}" aria-label="${s.titulo}">${esc(c[s.clave])}</textarea>`
        : `<div class="lista-dinamica" id="lista-${s.clave}">${(c[s.clave] || []).map((x) => (s.tipo === 'lista' ? renglonLista(s, x) : renglonTabla(s, x))).join('')}</div>${s.clave === 'evaluacion' ? '<p class="suma-evaluacion" data-suma-evaluacion></p>' : ''}`}
      </section>`).join('')}
    </div><aside class="editor-lateral">
      <section class="tarjeta"><label class="campo">Comentario de esta versión (opcional)<input id="ed-comentario" maxlength="1000" placeholder="Ej. Agregué las fechas de exámenes"></label>
        <div class="acciones" style="margin-bottom:0"><button class="btn btn-primario btn-ancho" type="submit">Guardar nueva versión</button><a class="btn btn-ancho" href="#guia-${g.id}">Cancelar</a></div></section>
      <section class="tarjeta"><h3 style="margin-top:0">Secciones</h3><nav class="indice">${ESQUEMA.map((s) => `<a href="#editar-${g.id}" data-ir-seccion="sec-${s.clave}">${s.titulo} <span class="n" data-conteo="${s.clave}"></span></a>`).join('')}</nav></section>
      ${cad.length ? `<section class="tarjeta"><h3 style="margin-top:0">Cadena de seriación</h3><ul class="lista-simple peq">${cad.map((x) => `<li><div class="crece"><a href="#guia-${x.gu.id}">${esc(MATERIAS[x.e.m].nombre)}</a><br><span class="tenue">${Math.abs(x.e.pos)} ${x.e.pos < 0 ? 'antes' : 'después'} · ${esc(corto(U(x.gu.maestro)))}</span></div></li>`).join('')}</ul></section>` : ''}
    </aside></div>
  </form>`;
}
function leerFormulario(form) {
  const fd = new FormData(form);
  const datos = {};
  ESQUEMA.forEach((s) => {
    if (s.tipo === 'texto') datos[s.clave] = (fd.get(s.clave) || '').trim();
    else if (s.tipo === 'lista') datos[s.clave] = fd.getAll(s.clave).map((x) => x.trim()).filter(Boolean);
    else {
      const cols = s.campos.map((c) => fd.getAll(`${s.clave}__${c.nombre}`));
      const filas = (cols[0] || []).map((_, i) => Object.fromEntries(s.campos.map((c, j) => [c.nombre, (cols[j][i] || '').trim()])));
      datos[s.clave] = filas.filter((r) => Object.values(r).some((v) => v !== ''));
    }
  });
  return datos;
}
function validar(datos, per) {
  const errores = [], avisosV = [];
  if (!datos.objetivo_general) errores.push('«Objetivo general» es obligatorio.');
  ESQUEMA.filter((s) => s.tipo === 'tabla').forEach((s) => {
    datos[s.clave] = datos[s.clave].map((r, i) => {
      const f = {};
      s.campos.forEach((c) => {
        let v = r[c.nombre];
        if (c.requerido && !v) errores.push(`${s.titulo}: falta «${c.etiqueta}» en el renglón ${i + 1}.`);
        if (c.tipo === 'entero' || c.tipo === 'porcentaje') {
          if (v === '') v = null;
          else if (!/^\d+$/.test(v)) { errores.push(`${s.titulo}: «${c.etiqueta}» del renglón ${i + 1} debe ser un número entero.`); v = null; }
          else { v = Number(v); if (v > (c.tipo === 'porcentaje' ? 100 : 1000)) errores.push(`${s.titulo}: «${c.etiqueta}» del renglón ${i + 1} es demasiado grande.`); }
        }
        if (c.tipo === 'fecha') {
          if (!v) v = null;
          else if (v < per.ini || v > per.fin) avisosV.push(`${s.titulo}: la fecha ${fecha(v, false)} (renglón ${i + 1}) está fuera del periodo ${per.nombre}.`);
        }
        f[c.nombre] = v;
      });
      return f;
    });
  });
  const suma = datos.evaluacion.reduce((a, r) => a + (r.porcentaje || 0), 0);
  if (suma > 100) errores.push(`Los criterios de evaluación suman ${suma} %; no pueden pasar de 100 %.`);
  else if (datos.evaluacion.length && suma !== 100) avisosV.push(`Los criterios de evaluación suman ${suma} %; lo ideal es 100 %.`);
  return { errores, avisos: avisosV };
}
function vHistorial(id) {
  const g = G(id);
  if (!g || !puedeVer(g, yo())) return vError('Sin permiso', 'No tienes permiso para ver esta guía.');
  return `${encabezado(g)}<p><a href="#guia-${g.id}">← Volver a la guía</a></p><h2>Historial de versiones</h2>
  <p class="tenue">Las versiones no se pueden modificar ni borrar. Para recuperar una, ábrela y usa «Restaurar»: se crea una versión nueva con ese contenido.</p>
  <div class="tabla-envoltura"><table class="tabla"><thead><tr><th>Versión</th><th>Fecha</th><th>Periodo</th><th>Modificada por</th><th>Comentario</th><th></th></tr></thead><tbody>
  ${g.versiones.slice().reverse().map((v) => `<tr><td>${v.n}</td><td>${fecha(v.fecha)}</td><td>${periodo(v.periodo).nombre}</td><td>${esc(nombreDe(U(v.autor)))}</td><td>${esc(v.comentario || '')}</td><td><a href="#version-${g.id}-${v.n}">Ver</a></td></tr>`).join('') || '<tr><td colspan="6" class="tenue">Aún no hay versiones.</td></tr>'}
  </tbody></table></div>`;
}
function vVersion(id, n) {
  const g = G(id); const u = yo();
  if (!g || !puedeVer(g, u)) return vError('Sin permiso', 'No tienes permiso para ver esta guía.');
  const v = g.versiones.find((x) => x.n === Number(n));
  if (!v) return vError('No encontrado', 'La versión no existe.');
  return `${encabezado(g)}<p><a href="#historial-${g.id}">← Historial</a></p>
  <div class="aviso aviso-info">Versión ${v.n} · ${periodo(v.periodo).nombre} · ${esc(nombreDe(U(v.autor)))} · ${fecha(v.fecha)}${v.comentario ? `<br>«${esc(v.comentario)}»` : ''}</div>
  ${puedeEditar(g, u) ? `<div class="acciones"><button class="btn btn-primario" type="button" data-accion="restaurar" data-id="${g.id}" data-n="${v.n}">Restaurar esta versión</button></div>` : ''}
  <div class="tarjeta">${vContenido(v.contenido)}</div>`;
}

/* ===================== Mensajes ===================== */
function vMensajes(otroId) {
  const u = yo();
  const otro = otroId ? U(Number(otroId)) : null;
  if (otro && !puedeEscribir(u, otro.id) && !hayConversacion(u.id, otro.id)) return vError('Sin permiso', 'No puedes enviarle mensajes a esta persona.');
  if (otro) S.mensajes.forEach((m) => { if (m.de === otro.id && m.para === u.id) m.leido = true; });
  guardar();
  const convs = conversaciones(u);
  const cont = contactos(u);
  const msgs = otro ? S.mensajes.filter((m) => (m.de === u.id && m.para === otro.id) || (m.de === otro.id && m.para === u.id)) : [];
  const guiasOtro = otro ? S.guias.filter((g) => g.maestro === otro.id && puedeVer(g, u)).slice(0, 4) : [];
  return `<div class="chat ${otro ? 'con-conversacion' : ''}">
  <section class="chat-lista"><header><h1>Mensajes</h1>
    ${cont.length ? `<select id="nueva-conv" aria-label="Nueva conversación"><option value="">+ Nueva conversación…</option>${cont.map((c) => `<option value="${c.id}">${esc(nombreDe(c))} (${ROL[c.rol]})</option>`).join('')}</select>` : ''}</header>
    <div class="conversaciones">${convs.map((c) => `<a class="conversacion ${otro && c.otro.id === otro.id ? 'activa' : ''} ${c.noLeidos ? 'no-leida' : ''}" href="#chat-${c.otro.id}"><span class="avatar">${iniciales(nombreDe(c.otro))}</span>
      <div class="crece"><div class="linea"><strong class="recorte">${esc(nombreDe(c.otro))}</strong><span class="tenue peq">${fecha(c.ult.fecha).slice(0, 5)}</span></div>
      <div class="linea"><span class="previa recorte">${c.ult.de === u.id ? 'Tú: ' : ''}${esc(c.ult.texto)}</span>${c.noLeidos ? `<span class="contador">${c.noLeidos}</span>` : ''}</div></div></a>`).join('') || `<p class="vacio-chico" style="padding:1rem">Aún no tienes conversaciones.${cont.length ? ' Elige a alguien en «Nueva conversación».' : ''}</p>`}</div>
  </section>
  <section class="chat-panel">${otro ? `
    <header class="chat-cabecera"><a href="#mensajes" class="btn btn-chico solo-movil" aria-label="Volver a conversaciones">←</a><span class="avatar">${iniciales(nombreDe(otro))}</span>
      <div class="crece"><strong>${esc(nombreDe(otro))}</strong><div class="tenue peq">${ROL[otro.rol]}${otro.clave ? ' · ' + otro.clave : ''}</div>
      ${guiasOtro.length ? `<div class="chat-guias">${guiasOtro.map((g) => `<a href="#guia-${g.id}">${ic('guias')} ${esc(MATERIAS[g.materia].nombre)} (${periodo(g.periodo).nombre})</a>`).join('')}</div>` : ''}</div></header>
    <div class="chat-mensajes" id="chat-mensajes" aria-live="polite">${msgs.map((m) => `<div class="burbuja ${m.de === u.id ? 'mia' : ''}"><p>${esc(m.texto)}</p><time>${fecha(m.fecha).slice(0, 5)} ${fecha(m.fecha).slice(11)}</time></div>`).join('') || '<p class="chat-dia">Escribe el primer mensaje.</p>'}
      <p class="chat-dia escribiendo" id="escribiendo" hidden>${esc(otro.nombre)} está escribiendo…</p></div>
    <form class="chat-redactar" id="form-chat" data-otro="${otro.id}"><textarea id="chat-texto" rows="1" maxlength="4000" placeholder="Escribe un mensaje…" title="Enter envía · Shift+Enter agrega una línea" aria-label="Mensaje"></textarea>
      <button class="btn btn-primario" type="submit" aria-label="Enviar">${ic('enviar')}</button></form>`
    : `<div class="chat-vacio"><div>${ic('mensajes')}<p>Selecciona una conversación o inicia una nueva.</p><p class="peq">${esSupervisor(u) ? 'Puedes escribirle a cualquier maestro cuyas guías supervisas.' : 'Puedes escribirle a tu coordinador o jefe de academia.'}</p></div></div>`}
  </section></div>`;
}
const RESPUESTAS = ['¡Gracias! Lo reviso hoy mismo.', 'De acuerdo, lo actualizo en la guía.', 'Perfecto, quedo atento.', 'Entendido. ¿Te parece si lo vemos en la reunión de academia?', 'Gracias por avisar, ya lo corregí.'];

/* ===================== Foro ===================== */
function temasOrdenados() {
  return S.temas.slice().sort((a, b) => (b.fijado - a.fijado) || b.actividad.localeCompare(a.actividad));
}
function vForo() {
  const f = foroFiltro;
  const lista = temasOrdenados().filter((t) => (!f.cat || t.categoria === f.cat) && (!f.q || (t.titulo + ' ' + t.cuerpo).toLowerCase().includes(f.q.toLowerCase())));
  return `<div class="encabezado-pagina"><div><h1>Foro docente</h1><p class="tenue">Comparte tips, da y pide feedback, expresa inquietudes y propone ideas de mejora.</p></div><a class="btn btn-primario" href="#foro-nuevo">+ Nuevo tema</a></div>
  <nav class="pestanas" aria-label="Categorías"><button type="button" class="${!f.cat ? 'activa' : ''}" data-cat="">Todos</button>${Object.entries(CATEGORIAS).map(([k, v]) => `<button type="button" class="${f.cat === k ? 'activa' : ''}" data-cat="${k}">${v}</button>`).join('')}</nav>
  <div class="filtros"><input type="search" id="foro-q" value="${esc(f.q)}" placeholder="Buscar en el foro" aria-label="Buscar en el foro"></div>
  ${lista.map((t) => `<a class="tarjeta tema-tarjeta" href="#tema-${t.id}"><div><div class="fila"><span class="chip cat-${t.categoria}">${CATEGORIAS[t.categoria]}</span>${t.fijado ? `<span class="chip chip-neutro">${ic('pin')} Fijado</span>` : ''}${t.cerrado ? `<span class="chip chip-candado">${ic('candado')} Cerrado</span>` : ''}</div>
    <h2>${esc(t.titulo)}</h2><p>${esc(t.cuerpo.slice(0, 220))}${t.cuerpo.length > 220 ? '…' : ''}</p><p class="peq" style="margin-top:.4rem">${esc(corto(U(t.autor)))} · ${fecha(t.fecha)}</p></div>
    <div class="tema-cuenta"><strong>${t.respuestas.length}</strong> respuesta${t.respuestas.length === 1 ? '' : 's'}<br><span class="peq">Actividad: ${fecha(t.actividad, false)}</span></div></a>`).join('') || `<div class="tarjeta vacio"><p>No hay temas con esos filtros.</p></div>`}`;
}
function vTema(id) {
  const t = S.temas.find((x) => x.id === Number(id)); const u = yo();
  if (!t) return vError('No encontrado', 'El tema no existe o fue borrado.');
  const mod = u.rol === 'admin';
  const puedeT = t.autor === u.id || mod;
  return `<p class="miga"><a href="#foro">Foro docente</a> / ${CATEGORIAS[t.categoria]}</p>
  <article class="tarjeta"><div class="fila" style="margin-bottom:.4rem"><span class="chip cat-${t.categoria}">${CATEGORIAS[t.categoria]}</span>${t.fijado ? `<span class="chip chip-neutro">${ic('pin')} Fijado</span>` : ''}${t.cerrado ? `<span class="chip chip-candado">${ic('candado')} Cerrado</span>` : ''}</div>
    <h1>${esc(t.titulo)}</h1>
    <div class="publicacion"><span class="avatar">${iniciales(nombreDe(U(t.autor)))}</span><div>
      <div class="meta"><strong>${esc(corto(U(t.autor)))}</strong><span class="tenue">${ROL[U(t.autor).rol]} · ${fecha(t.fecha)}</span></div>
      <p class="cuerpo">${esc(t.cuerpo)}</p>
      <div class="herramientas">
        ${puedeT ? `<button class="btn-link peligro" type="button" data-accion="confirmar" data-siguiente="tema-borrar" data-id="${t.id}">Borrar tema</button>` : ''}
        ${mod ? `<button class="btn-link" type="button" data-accion="moderar" data-campo="fijado" data-id="${t.id}">${t.fijado ? 'Desfijar' : 'Fijar arriba'}</button><button class="btn-link" type="button" data-accion="moderar" data-campo="cerrado" data-id="${t.id}">${t.cerrado ? 'Reabrir respuestas' : 'Cerrar respuestas'}</button>` : ''}
      </div></div></div></article>
  <h2>${t.respuestas.length} respuesta${t.respuestas.length === 1 ? '' : 's'}</h2>
  ${t.respuestas.map((r) => `<article class="tarjeta publicacion"><span class="avatar">${iniciales(nombreDe(U(r.autor)))}</span><div>
    <div class="meta"><strong>${esc(corto(U(r.autor)))}</strong><span class="tenue">${ROL[U(r.autor).rol]} · ${fecha(r.fecha)}</span></div><p class="cuerpo">${esc(r.cuerpo)}</p>
    <div class="herramientas"><button type="button" class="voto" aria-pressed="${r.votos.includes(u.id)}" data-accion="votar" data-id="${t.id}" data-r="${r.id}">${ic('pulgar')} Me sirve <span>${r.votos.length}</span></button>
    ${r.autor === u.id || mod ? `<button class="btn-link peligro" type="button" data-accion="confirmar" data-siguiente="resp-borrar" data-id="${t.id}" data-r="${r.id}">Borrar</button>` : ''}</div></div></article>`).join('')}
  ${t.cerrado ? '<div class="aviso aviso-info">Este tema está cerrado y ya no admite respuestas.</div>' : `<form class="tarjeta formulario" data-form="responder" data-id="${t.id}"><label>Tu respuesta <textarea id="resp-texto" rows="4" required placeholder="Comparte tu experiencia o sugerencia"></textarea></label><div><button class="btn btn-primario" type="submit">Responder</button></div></form>`}`;
}
function vForoNuevo() {
  return `<p class="miga"><a href="#foro">Foro docente</a> / Nuevo tema</p><h1>Nuevo tema</h1>
  ${bloqueAvisos()}
  <form class="formulario tarjeta angosto" data-form="tema-nuevo" novalidate>
    <label>Categoría <select id="tema-cat">${Object.entries(CATEGORIAS).map(([k, v]) => `<option value="${k}">${v}</option>`).join('')}</select></label>
    <label><span>Título <span class="req">*</span></span><input id="tema-titulo" maxlength="200" placeholder="Resume tu tema en una línea"></label>
    <label><span>Contenido <span class="req">*</span></span><textarea id="tema-cuerpo" rows="7" maxlength="10000" placeholder="Cuéntales a tus colegas…"></textarea></label>
    <div class="acciones"><button class="btn btn-primario" type="submit">Publicar</button><a class="btn" href="#foro">Cancelar</a></div>
  </form>`;
}

/* ===================== Estadísticas ===================== */
function calcular() {
  const f = filtrosStats;
  const planes = S.guias.filter((g) => (!f.periodo || g.periodo === Number(f.periodo)) && (!f.academia || MATERIAS[g.materia].acad === f.academia) && (!f.coord || MATERIAS[g.materia].coord === f.coord));
  const total = planes.length;
  const porEstado = Object.fromEntries(Object.keys(ESTADOS).map((e) => [e, planes.filter((g) => g.estado === e).length]));
  const acad = {};
  planes.forEach((g) => { const a = ACADEMIAS[MATERIAS[g.materia].acad]; acad[a] = acad[a] || { nombre: a, total: 0, pendiente: 0, en_proceso: 0, cerrado: 0 }; acad[a].total++; acad[a][g.estado]++; });
  const porAcademia = Object.values(acad).sort((a, b) => b.total - a.total);
  const secciones = ESQUEMA.map((s) => { const n = planes.filter((g) => (s.tipo === 'texto' ? (g.contenido[s.clave] || '').trim() : g.contenido[s.clave].length)).length; return { titulo: s.titulo, n, pct: total ? Math.round(100 * n / total) : 0 }; });
  const examenes = [];
  planes.forEach((g) => g.contenido.examenes.forEach((e) => { if (e.fecha) examenes.push({ fecha: e.fecha, g }); }));
  const per = f.periodo ? periodo(f.periodo) : null;
  let cubetas = [];
  if (per) {
    const ini = new Date(per.ini + 'T00:00:00'); const sem = Math.floor((new Date(per.fin + 'T00:00:00') - ini) / 6048e5) + 1;
    cubetas = Array.from({ length: sem }, (_, i) => ({ et: 'S' + (i + 1), n: 0, desde: fecha(new Date(ini.getTime() + i * 6048e5).toISOString().slice(0, 10), false).slice(0, 5) }));
    examenes.forEach((e) => { const i = Math.floor((new Date(e.fecha + 'T00:00:00') - ini) / 6048e5); if (cubetas[i]) cubetas[i].n++; });
  } else {
    const meses = [...new Set(examenes.map((e) => e.fecha.slice(0, 7)))].sort();
    cubetas = meses.map((m) => ({ et: m, n: examenes.filter((e) => e.fecha.startsWith(m)).length, desde: m }));
  }
  const max = Math.max(0, ...cubetas.map((c) => c.n));
  cubetas.forEach((c) => { c.pct = max ? Math.round(100 * c.n / max) : 0; });
  const dias = {};
  examenes.forEach((e) => { (dias[e.fecha] = dias[e.fecha] || []).push(e.g); });
  const cargados = Object.entries(dias).filter(([, l]) => l.length >= 2).sort((a, b) => b[1].length - a[1].length || a[0].localeCompare(b[0])).slice(0, 8);
  const crit = {};
  planes.forEach((g) => g.contenido.evaluacion.forEach((e) => { const k = (e.criterio || '').toLowerCase().trim(); if (k) { crit[k] = crit[k] || { criterio: e.criterio, vals: [] }; crit[k].vals.push(e.porcentaje || 0); } }));
  const criterios = Object.values(crit).map((c) => ({ criterio: c.criterio, guias: c.vals.length, prom: Math.round(c.vals.reduce((a, b) => a + b, 0) / c.vals.length) })).sort((a, b) => b.guias - a.guias || b.prom - a.prom).slice(0, 8);
  const maxC = Math.max(0, ...criterios.map((c) => c.prom));
  criterios.forEach((c) => { c.pct = maxC ? Math.round(100 * c.prom / maxC) : 0; });
  const rezagadas = planes.filter((g) => g.estado !== 'cerrado').sort((a, b) => completitud(a.contenido) - completitud(b.contenido)).slice(0, 10);
  return { planes, total, porEstado, porAcademia, secciones, examenes, cubetas, porSemana: !!per, cargados, criterios, rezagadas,
    completitud: total ? Math.round(planes.reduce((a, g) => a + completitud(g.contenido), 0) / total) : 0,
    retro: planes.reduce((a, g) => a + retroPend(g), 0) };
}
function vEstadisticas() {
  const u = yo();
  if (u.rol !== 'admin') return vError('Sin permiso', 'Solo la administración consulta las estadísticas.');
  const e = calcular(); const f = filtrosStats;
  const op = (obj, sel) => Object.entries(obj).map(([k, v]) => `<option value="${k}" ${String(sel) === String(k) ? 'selected' : ''}>${v}</option>`).join('');
  const maxA = Math.max(1, ...e.porAcademia.map((a) => a.total));
  const mayor = Math.max(0, ...e.cubetas.map((c) => c.n));
  return `<div class="encabezado-pagina"><div><h1>Estadísticas de guías</h1><p class="tenue">Calculadas automáticamente a partir del contenido de las guías${f.periodo ? ' · ' + periodo(f.periodo).nombre : ''}.</p></div></div>
  <div class="filtros">
    <select id="s-periodo" aria-label="Periodo"><option value="">Todos los periodos</option>${op(Object.fromEntries(PERIODOS.map((p) => [p.id, p.nombre])), f.periodo)}</select>
    <select id="s-academia" aria-label="Academia"><option value="">Todas las academias</option>${op(ACADEMIAS, f.academia)}</select>
    <select id="s-coord" aria-label="Coordinación"><option value="">Todas las coordinaciones</option>${op(COORDS, f.coord)}</select>
  </div>
  <div class="indicadores"><div class="indicador"><span class="numero">${e.total}</span>Guías</div>
    ${Object.keys(ESTADOS).map((k) => `<div class="indicador"><span class="numero">${e.porEstado[k]}<small> · ${e.total ? Math.round(100 * e.porEstado[k] / e.total) : 0} %</small></span><span><i class="punto seg-${k}"></i> ${ESTADOS[k]}</span></div>`).join('')}
    <div class="indicador"><span class="numero">${e.completitud}<small> %</small></span>Avance promedio</div><div class="indicador"><span class="numero">${e.retro}</span>Retroalimentaciones por atender</div></div>
  <section class="tarjeta"><div class="fila-entre"><h2 style="margin:0">${ic('descargar')} Exportar la información</h2><span class="tenue peq">Con los filtros aplicados · CSV abre en Excel</span></div>
    <div class="acciones" style="margin-bottom:0"><button class="btn btn-primario" type="button" data-exportar="guias">Resumen por guía (CSV)</button>${['actividades', 'examenes', 'proyectos', 'evaluacion'].map((s) => `<button class="btn" type="button" data-exportar="${s}">${ESQUEMA.find((x) => x.clave === s).titulo}</button>`).join('')}</div></section>
  <div class="dos-columnas iguales">
    <section class="tarjeta"><div class="grafica-titulo"><h2>Estado de las guías por academia</h2><div class="leyenda">${Object.keys(ESTADOS).map((k) => `<span><i class="seg-${k}"></i>${ESTADOS[k]}</span>`).join('')}</div></div>
      ${e.porAcademia.length ? `<div class="barras-h">${e.porAcademia.map((a) => `<div class="barra-h"><span class="etiqueta" title="${a.nombre}">${a.nombre}</span><div class="pista" style="width:${(100 * a.total / maxA).toFixed(1)}%">
        ${Object.keys(ESTADOS).filter((k) => a[k]).map((k) => `<span class="seg seg-${k}" style="flex:${a[k]}" tabindex="0" data-tip="${a.nombre}&#10;${ESTADOS[k]}: ${a[k]} de ${a.total}"></span>`).join('')}</div><span class="valor">${a.total}</span></div>`).join('')}</div>` : '<p class="vacio-chico">Sin datos.</p>'}</section>
    <section class="tarjeta"><div class="grafica-titulo"><h2>Secciones capturadas</h2><span class="tenue peq">% de guías con información</span></div><div class="barras-h">
      ${e.secciones.map((s) => `<div class="barra-h"><span class="etiqueta" title="${s.titulo}">${s.titulo}</span><div class="pista"><span class="seg seg-simple" style="width:${s.pct}%" tabindex="0" data-tip="${s.n} de ${e.total} guías"></span></div><span class="valor">${s.pct} %</span></div>`).join('')}</div></section>
  </div>
  <section class="tarjeta"><div class="grafica-titulo"><h2>Exámenes ${e.porSemana ? 'por semana del periodo' : 'por mes'}</h2><span class="tenue peq">${e.examenes.length} examen(es) con fecha${e.porSemana ? '' : ' · elige un periodo para verlos por semana'}</span></div>
    ${e.cubetas.length ? `<div class="columnas" role="img" aria-label="Exámenes por ${e.porSemana ? 'semana' : 'mes'}">${e.cubetas.map((c) => `<div class="columna" tabindex="0" data-tip="${c.et}${e.porSemana ? ' (desde ' + c.desde + ')' : ''}&#10;${c.n} examen(es)">${c.n && c.n === mayor ? `<span class="tope">${c.n}</span>` : ''}<span class="col" style="height:${c.pct}%"></span></div>`).join('')}</div>
    <div class="ejes-x">${e.cubetas.map((c) => `<span>${c.et}</span>`).join('')}</div>
    ${e.cargados.length ? `<h3>Días con varios exámenes</h3><table class="tabla-interna"><thead><tr><th>Fecha</th><th class="num">Exámenes</th><th>Materias</th></tr></thead><tbody>${e.cargados.map(([d, l]) => `<tr><td>${fecha(d, false)}</td><td class="num">${l.length}</td><td>${l.map((g) => `<a href="#guia-${g.id}">${esc(MATERIAS[g.materia].nombre)}</a> <span class="tenue">(${MATERIAS[g.materia].carreras.join(', ')})</span>`).join(', ')}</td></tr>`).join('')}</tbody></table>` : ''}` : '<p class="vacio-chico">Aún no hay exámenes con fecha.</p>'}</section>
  <div class="dos-columnas iguales">
    <section class="tarjeta"><div class="grafica-titulo"><h2>Criterios de evaluación más usados</h2><span class="tenue peq">peso promedio</span></div>
      ${e.criterios.length ? `<div class="barras-h">${e.criterios.map((c) => `<div class="barra-h"><span class="etiqueta">${esc(c.criterio)}</span><div class="pista"><span class="seg seg-simple" style="width:${c.pct}%" tabindex="0" data-tip="Usado en ${c.guias} guía(s)&#10;Peso promedio: ${c.prom} %"></span></div><span class="valor">${c.prom} %</span></div>`).join('')}</div>` : '<p class="vacio-chico">Aún no hay criterios capturados.</p>'}</section>
    <section class="tarjeta"><h2>Guías que requieren seguimiento</h2><ul class="lista-simple">${e.rezagadas.map((g) => `<li><div class="crece"><a href="#guia-${g.id}">${esc(MATERIAS[g.materia].nombre)}</a><br><span class="tenue peq">${esc(nombreDe(U(g.maestro)))}</span></div>${avance(completitud(g.contenido))}<a class="btn btn-chico" href="#chat-${g.maestro}">${ic('mensajes')}<span class="sr">Mensaje a ${esc(nombreDe(U(g.maestro)))}</span></a></li>`).join('') || '<li class="tenue">Todas las guías están cerradas.</li>'}</ul></section>
  </div>`;
}
function csv(tipo) {
  const planes = calcular().planes;
  const base = (g) => [periodo(g.periodo).nombre, ACADEMIAS[MATERIAS[g.materia].acad], g.materia, MATERIAS[g.materia].nombre, U(g.maestro).clave, nombreDe(U(g.maestro))];
  const enc = ['Periodo', 'Academia', 'Clave materia', 'Materia', 'Clave profesor', 'Maestro'];
  const q = (v) => `"${String(v == null ? '' : v).replace(/"/g, '""')}"`;
  let filas;
  if (tipo === 'guias') {
    filas = [enc.concat(['Estado', 'Versiones', 'Completitud %', 'Unidades', 'Actividades', 'Exámenes', 'Proyectos', 'Suma evaluación %'])]
      .concat(planes.map((g) => base(g).concat([ESTADOS[g.estado], g.versiones.length, completitud(g.contenido), g.contenido.unidades.length, g.contenido.actividades.length, g.contenido.examenes.length, g.contenido.proyectos.length, g.contenido.evaluacion.reduce((a, r) => a + (r.porcentaje || 0), 0)])));
  } else {
    const s = ESQUEMA.find((x) => x.clave === tipo);
    filas = [enc.concat(['#'], s.campos.map((c) => c.etiqueta))].concat(planes.flatMap((g) => g.contenido[tipo].map((r, i) => base(g).concat([i + 1], s.campos.map((c) => r[c.nombre])))));
  }
  return filas.map((f) => f.map(q).join(',')).join('\n');
}

/* ===================== Ayuda, apariencia, contraseña ===================== */
function vAyuda() {
  return `<div class="encabezado-pagina"><div><h1>Ayuda y guía de llenado</h1><p class="tenue">Cómo capturar tu guía de estudio y cómo usar cada parte del sistema.</p></div></div>
  <section class="tarjeta ayuda"><h2>Primeros pasos</h2><ol>
    <li>Entra con tu correo institucional. El sistema reconoce tu rol y te muestra solo lo que te corresponde.</li>
    <li>En <strong>Inicio</strong> verás tus guías del semestre con su porcentaje de avance.</li>
    <li>Abre tu guía y pulsa <strong>Editar guía</strong>. Los datos con candado vienen de tu registro.</li>
    <li>Elige el <strong>periodo escolar</strong> de la lista, llena las secciones y pulsa <strong>Guardar nueva versión</strong>. Cada guardado crea una versión y nada se pierde.</li></ol></section>
  <section class="tarjeta ayuda"><h2>Qué escribir en cada sección</h2>${ESQUEMA.map((s, i) => `<article class="ayuda-seccion"><h3>${i + 1}. ${s.titulo}${s.requerido ? ' <span class="req">(obligatoria)</span>' : ''}</h3><p>${esc(s.instrucciones)}</p><div class="ejemplo"><span>Ejemplo</span><p class="texto-largo">${esc(s.ejemplo)}</p></div></article>`).join('')}</section>
  <section class="tarjeta ayuda"><h2>Versiones, cierre y retroalimentación</h2><ul>
    <li><strong>Versiones:</strong> cada guardado crea una versión que no se puede modificar ni borrar. Desde el historial puedes restaurar una anterior.</li>
    <li><strong>Retroalimentación:</strong> tu coordinador o jefe de academia puede dejarte observaciones; atiéndelas y márcalas como atendidas.</li>
    <li><strong>Guía cerrada:</strong> la coordinación la cierra cuando está completa. Para cambiarla hay que pedir que la reabran.</li></ul></section>
  <section class="tarjeta ayuda"><h2>Cadena de seriación, mensajes y foro</h2><ul>
    <li>Consultas, sin editar, las guías de todas las materias anteriores y posteriores a la tuya.</li>
    <li><strong>Mensajes:</strong> chat directo con quienes supervisan tus guías. Enter envía; Shift + Enter agrega un renglón.</li>
    <li><strong>Foro:</strong> elige la categoría correcta, responde a tus colegas y marca con «Me sirve» las respuestas útiles.</li></ul></section>`;
}
function vApariencia() {
  const u = yo();
  const a = S.apariencia[u.id] || { tema: 'ibero', modo: 'claro', color: '#e20134' };
  return `<div class="encabezado-pagina"><div><h1>Apariencia</h1><p class="tenue">Elige los colores del sitio. Solo cambian para ti y se guardan en tu cuenta.</p></div></div>
  <form class="formulario" id="form-apariencia">
    <section class="tarjeta"><h2>Tema de color</h2><div class="temas">${Object.entries(TEMAS).map(([k, [n, p, l]]) => `
      <label class="tema-opcion" style="--m-primario:${p || a.color};--m-lateral:${l || `color-mix(in srgb, ${a.color} 40%, #0b0e13)`}" ${k === 'personalizado' ? 'data-muestra-personal' : ''}>
        <input type="radio" name="tema" value="${k}" ${a.tema === k ? 'checked' : ''}><span class="muestra" aria-hidden="true"><span class="m-lat"></span><span class="m-cuerpo"><span class="m-linea"></span><span class="m-linea" style="width:45%"></span><span class="m-boton"></span></span></span>${n}${k === 'ibero' ? ' <span class="tenue peq">(institucional)</span>' : ''}</label>`).join('')}</div>
      <div class="color-personal" style="margin-top:1rem"><input type="color" id="color-personal" value="${a.color}" aria-label="Color personalizado"><span class="tenue peq">Color para «Mi color». El texto de los botones se ajusta solo para que se lea bien.</span></div></section>
    <section class="tarjeta"><h2>Modo</h2><div class="modos">${Object.entries(MODOS).map(([k, n]) => `<label><input type="radio" name="modo" value="${k}" ${a.modo === k ? 'checked' : ''}> ${n}</label>`).join('')}</div></section>
    <div class="acciones"><button class="btn btn-primario" type="submit">Guardar apariencia</button><a class="btn" href="#inicio">Cancelar</a></div>
    <p class="tenue peq">Puedes ver el cambio al momento; se conserva solo si lo guardas.</p>
  </form>`;
}
function vPassword() {
  return `<h1>Cambiar contraseña</h1><form class="formulario tarjeta angosto" id="form-password" novalidate>
    <label>Contraseña actual <input type="password" id="pw-actual" autocomplete="current-password"></label>
    <label>Nueva contraseña <input type="password" id="pw-nueva" autocomplete="new-password"></label>
    <label>Confirmar nueva contraseña <input type="password" id="pw-conf" autocomplete="new-password"></label>
    <div class="acciones"><button class="btn btn-primario" type="submit">Guardar</button><a class="btn" href="#inicio">Cancelar</a></div></form>`;
}
function vError(titulo, mensaje) {
  return `<div class="vacio"><h1>${esc(titulo)}</h1><p>${esc(mensaje)}</p><a class="btn btn-primario" href="#inicio">Ir al inicio</a></div>`;
}

/* ===================== Enrutador ===================== */
function render() {
  const ruta = (location.hash || '#').slice(1) || (S.sesion ? 'inicio' : 'login');
  const u = yo();
  const raiz = $('#app');
  document.body.classList.remove('menu-abierto');
  clearTimeout(respuestaPendiente);
  if (!u) {
    aplicarApariencia(null);
    raiz.innerHTML = ruta === 'recuperar' ? vRecuperar() : vLogin();
    if (ruta !== 'recuperar' && ruta !== 'login') history.replaceState(null, '', '#login');
    if (ruta === 'login') recuperacion = { paso: 'pedir', email: '' };
    pintarBanda();
    return;
  }
  aplicarApariencia(S.apariencia[u.id]);
  const [base, a1, a2] = ruta.split('-');
  let html;
  switch (base) {
    case 'login': case 'recuperar': case 'inicio': html = vInicio(); break;
    case 'guias': html = vGuias(); break;
    case 'guia': html = vGuia(a1); break;
    case 'editar': html = vEditar(a1); break;
    case 'historial': html = vHistorial(a1); break;
    case 'version': html = vVersion(a1, a2); break;
    case 'mensajes': html = vMensajes(null); break;
    case 'chat': html = vMensajes(a1); break;
    case 'foro': html = a1 === 'nuevo' ? vForoNuevo() : vForo(); break;
    case 'tema': html = vTema(a1); break;
    case 'estadisticas': html = vEstadisticas(); break;
    case 'ayuda': html = vAyuda(); break;
    case 'apariencia': html = vApariencia(); break;
    case 'password': html = vPassword(); break;
    default: html = vError('No encontrado', 'La página no existe.');
  }
  raiz.innerHTML = shell(ruta, html);
  if (base === 'editar') prepararEditor();
  if (base === 'chat') { const c = $('#chat-mensajes'); if (c) c.scrollTop = c.scrollHeight; }
  window.scrollTo(0, 0);
  pintarBanda();
}
function pintarBanda() {
  const u = yo();
  $('#banda').innerHTML = `<span class="banda-txt"><strong>Prototipo</strong> · datos de demostración${u ? ' · ' + esc(corto(u)) + ' (' + ROL[u.rol] + ')' : ''}</span>
    ${u ? '<button type="button" data-accion="salir">Cambiar de rol</button>' : ''}<button type="button" data-accion="confirmar" data-siguiente="reiniciar">Reiniciar datos</button>`;
}

/* ===================== Editor: comportamiento ===================== */
function prepararEditor() { actualizarEditor(); }
function actualizarEditor() {
  $$('.lista-dinamica').forEach((l) => {
    $$(':scope > .renglon-tabla > .numero-renglon', l).forEach((n, i) => { n.textContent = i + 1; });
    const c = $(`[data-conteo="${l.id.replace('lista-', '')}"]`);
    if (c) c.textContent = l.children.length || '';
  });
  const s = $('[data-suma-evaluacion]');
  if (s) {
    const t = $$('[data-porcentaje]').reduce((a, i) => a + (parseInt(i.value, 10) || 0), 0);
    s.textContent = t ? `Suma: ${t} %` + (t === 100 ? ' ✓' : t > 100 ? ' — no puede pasar de 100 %' : ' — falta llegar a 100 %') : '';
    s.style.color = t === 100 ? 'var(--ok)' : t > 100 ? 'var(--peligro)' : 'var(--alerta)';
  }
}

/* ===================== Eventos ===================== */
document.addEventListener('click', (ev) => {
  const t = ev.target;
  if (t.closest('[data-menu]')) { ev.stopPropagation(); document.body.classList.toggle('menu-abierto'); return; }
  if (document.body.classList.contains('menu-abierto') && !t.closest('#lateral')) document.body.classList.remove('menu-abierto');

  const entrar = t.closest('[data-entrar]');
  if (entrar) { S.sesion = Number(entrar.dataset.entrar); guardar(); aviso('ok', `Hola, ${yo().nombre}. Entraste como ${ROL[yo().rol]}.`); ir('inicio'); return; }

  const agregar = t.closest('[data-agregar]');
  if (agregar) {
    const s = ESQUEMA.find((x) => x.clave === agregar.dataset.agregar);
    const l = $('#lista-' + s.clave);
    l.insertAdjacentHTML('beforeend', s.tipo === 'lista' ? renglonLista(s) : renglonTabla(s));
    const campo = l.lastElementChild.querySelector('input, textarea');
    if (campo) campo.focus();
    actualizarEditor();
    return;
  }
  const quitar = t.closest('[data-quitar]');
  if (quitar) { quitar.closest('.renglon, .renglon-tabla').remove(); actualizarEditor(); return; }

  const sec = t.closest('[data-ir-seccion]');
  if (sec) { ev.preventDefault(); const d = document.getElementById(sec.dataset.irSeccion); if (d) d.scrollIntoView({ behavior: 'smooth' }); return; }

  const cat = t.closest('[data-cat]');
  if (cat) { foroFiltro.cat = cat.dataset.cat; render(); return; }

  const exp = t.closest('[data-exportar]');
  if (exp) { modalCSV(exp.dataset.exportar, exp.textContent.trim()); return; }

  if (t.closest('[data-cerrar-modal]') || t.classList.contains('modal-fondo')) { cerrarModal(); return; }
  const copiar = t.closest('[data-copiar]');
  if (copiar) {
    const ta = $('#modal-texto');
    const ok = () => { copiar.textContent = 'Copiado'; };
    if (navigator.clipboard && navigator.clipboard.writeText) navigator.clipboard.writeText(ta.value).then(ok, () => { ta.select(); });
    else ta.select();
    return;
  }

  const acc = t.closest('[data-accion]');
  if (!acc) return;
  const u = yo();
  const id = Number(acc.dataset.id);
  const r = Number(acc.dataset.r);
  switch (acc.dataset.accion) {
    case 'salir':
      S.sesion = null; guardar(); aviso('ok', 'Sesión cerrada.'); ir('login'); break;
    case 'confirmar': {
      // Confirmación en dos pasos (el visor no permite ventanas de confirmación)
      const sig = acc.dataset.siguiente;
      const caja = document.createElement('span');
      caja.className = 'confirmacion';
      caja.innerHTML = `¿Seguro? <button type="button" class="btn-link peligro" data-accion="${sig}" data-id="${acc.dataset.id || ''}" data-r="${acc.dataset.r || ''}">Sí, continuar</button> <button type="button" class="btn-link" data-accion="cancelar-confirmacion">No</button>`;
      acc.replaceWith(caja);
      break;
    }
    case 'cancelar-confirmacion': render(); break;
    case 'reiniciar': reiniciar(); break;
    case 'abrir-enlace': recuperacion.paso = 'nueva'; render(); break;
    case 'retro-marcar': {
      const g = G(id); const x = g.retros.find((y) => y.id === r);
      x.atendida = !x.atendida; guardar(); render(); break;
    }
    case 'retro-borrar': {
      const g = G(id); g.retros = g.retros.filter((y) => y.id !== r); guardar(); aviso('ok', 'Retroalimentación borrada.'); render(); break;
    }
    case 'restaurar': {
      const g = G(id); const v = g.versiones.find((x) => x.n === Number(acc.dataset.n));
      borrador = { id: g.id, contenido: JSON.parse(JSON.stringify(v.contenido)), periodo: v.periodo };
      aviso('info', `Se cargó el contenido de la versión ${v.n}. Al guardar se creará una versión nueva.`);
      ir('editar-' + g.id); break;
    }
    case 'votar': {
      const tm = S.temas.find((x) => x.id === id); const resp = tm.respuestas.find((x) => x.id === r);
      resp.votos = resp.votos.includes(u.id) ? resp.votos.filter((x) => x !== u.id) : resp.votos.concat(u.id);
      guardar();
      acc.setAttribute('aria-pressed', String(resp.votos.includes(u.id)));
      acc.querySelector('span').textContent = resp.votos.length;
      break;
    }
    case 'resp-borrar': {
      const tm = S.temas.find((x) => x.id === id); tm.respuestas = tm.respuestas.filter((x) => x.id !== r); guardar(); render(); break;
    }
    case 'tema-borrar': S.temas = S.temas.filter((x) => x.id !== id); guardar(); aviso('ok', 'Tema borrado.'); ir('foro'); break;
    case 'moderar': {
      const tm = S.temas.find((x) => x.id === id); tm[acc.dataset.campo] = !tm[acc.dataset.campo]; guardar(); render(); break;
    }
    default: break;
  }
});

document.addEventListener('submit', (ev) => {
  ev.preventDefault();
  const f = ev.target;
  const u = yo();
  if (f.id === 'form-login') {
    const email = $('#login-email').value.trim().toLowerCase();
    const pass = $('#login-pass').value;
    const usuario = USUARIOS.find((x) => x.email === email);
    if (!usuario || !pass) { aviso('error', 'Correo o contraseña incorrectos.'); render(); $('#login-email').value = email; return; }
    S.sesion = usuario.id; guardar(); aviso('ok', `Hola, ${usuario.nombre}. Entraste como ${ROL[usuario.rol]}.`); ir('inicio'); return;
  }
  if (f.id === 'form-recuperar') {
    const email = $('#rec-email').value.trim().toLowerCase();
    if (!/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(email)) { aviso('error', 'Escribe un correo válido.'); render(); return; }
    recuperacion = { paso: 'enviado', email }; render(); return;
  }
  if (f.id === 'form-nueva') {
    const err = validarPassword($('#nueva-1').value, $('#nueva-2').value, recuperacion.email);
    if (err) { aviso('error', err); render(); return; }
    recuperacion = { paso: 'pedir', email: '' }; aviso('ok', 'Listo, tu contraseña cambió. Ya puedes iniciar sesión.'); ir('login'); return;
  }
  if (f.id === 'form-password') {
    const err = !$('#pw-actual').value ? 'Escribe tu contraseña actual.' : validarPassword($('#pw-nueva').value, $('#pw-conf').value, u.email);
    if (err) { aviso('error', err); render(); return; }
    aviso('ok', 'Contraseña actualizada.'); ir('inicio'); return;
  }
  if (f.id === 'form-plan') {
    const g = G(f.dataset.id);
    const per = periodo($('#ed-periodo').value);
    const datos = leerFormulario(f);
    const res = validar(datos, per);
    if (res.errores.length) {
      const caja = document.createElement('div');
      caja.className = 'avisos';
      caja.innerHTML = res.errores.map((m) => `<div class="aviso aviso-error" role="alert">${esc(m)}</div>`).join('');
      const prev = $('.contenido > .avisos'); if (prev) prev.remove();
      $('.contenido').prepend(caja);
      window.scrollTo({ top: 0, behavior: 'smooth' });
      return;
    }
    const n = g.versiones.length + 1;
    g.contenido = datos; g.periodo = per.id; g.estado = 'en_proceso'; g.actualizado = ahora();
    g.versiones.push({ n, fecha: g.actualizado, autor: u.id, comentario: $('#ed-comentario').value.trim(), periodo: per.id, contenido: JSON.parse(JSON.stringify(datos)) });
    guardar();
    aviso('ok', `Guía guardada (versión ${n}).`);
    res.avisos.forEach((m) => aviso('info', m));
    ir('guia-' + g.id); return;
  }
  if (f.dataset.form === 'cerrar') {
    const g = G(f.dataset.id); g.estado = 'cerrado'; g.actualizado = ahora(); guardar(); aviso('ok', 'Guía cerrada.'); render(); return;
  }
  if (f.dataset.form === 'reabrir') {
    if (!$('#reabrir-motivo').value.trim()) { aviso('error', 'El motivo de reapertura es obligatorio.'); render(); return; }
    const g = G(f.dataset.id); g.estado = 'en_proceso'; g.actualizado = ahora(); guardar(); aviso('ok', 'Guía reabierta.'); render(); return;
  }
  if (f.dataset.form === 'retro') {
    const texto = $('#retro-texto').value.trim();
    if (!texto) { aviso('error', 'Escribe el comentario de retroalimentación.'); render(); return; }
    const g = G(f.dataset.id);
    g.retros.push({ id: ++S.sig, autor: u.id, comentario: texto, atendida: false, fecha: ahora(), version: g.versiones.length || null });
    guardar(); aviso('ok', 'Retroalimentación enviada.'); render(); return;
  }
  if (f.dataset.form === 'responder') {
    const texto = $('#resp-texto').value.trim();
    if (!texto) return;
    const tm = S.temas.find((x) => x.id === Number(f.dataset.id));
    tm.respuestas.push({ id: ++S.sig, autor: u.id, cuerpo: texto, fecha: ahora(), votos: [] });
    tm.actividad = ahora(); guardar(); render(); return;
  }
  if (f.dataset.form === 'tema-nuevo') {
    const titulo = $('#tema-titulo').value.trim(); const cuerpo = $('#tema-cuerpo').value.trim();
    if (titulo.length < 5 || !cuerpo) { aviso('error', titulo.length < 5 ? 'El título debe tener al menos 5 caracteres.' : 'Escribe el contenido del tema.'); const c = $('#tema-cat').value; render(); $('#tema-cat').value = c; $('#tema-titulo').value = titulo; $('#tema-cuerpo').value = cuerpo; return; }
    const tm = { id: ++S.sig, autor: u.id, categoria: $('#tema-cat').value, titulo, cuerpo, fijado: false, cerrado: false, fecha: ahora(), actividad: ahora(), respuestas: [] };
    S.temas.push(tm); guardar(); aviso('ok', 'Tema publicado.'); ir('tema-' + tm.id); return;
  }
  if (f.id === 'form-chat') {
    const ta = $('#chat-texto'); const texto = ta.value.trim();
    if (!texto) return;
    const otro = Number(f.dataset.otro);
    S.mensajes.push({ id: ++S.sig, de: u.id, para: otro, texto, fecha: ahora(), leido: false });
    guardar(); render();
    $('#chat-texto').focus();
    // Respuesta simulada para que el prototipo se sienta vivo
    const indicador = $('#escribiendo'); if (indicador) indicador.hidden = false;
    respuestaPendiente = setTimeout(() => {
      S.mensajes.push({ id: ++S.sig, de: otro, para: u.id, texto: RESPUESTAS[S.sig % RESPUESTAS.length], fecha: ahora(), leido: true });
      guardar();
      if (location.hash === '#chat-' + otro) { const borr = $('#chat-texto').value; render(); $('#chat-texto').value = borr; $('#chat-texto').focus(); }
    }, 1600);
    return;
  }
  if (f.id === 'form-apariencia') {
    const tema = f.querySelector('input[name="tema"]:checked').value;
    const modo = f.querySelector('input[name="modo"]:checked').value;
    S.apariencia[u.id] = { tema, modo, color: $('#color-personal').value };
    guardar(); aviso('ok', 'Apariencia guardada.'); render();
  }
});

document.addEventListener('input', (ev) => {
  const t = ev.target;
  if (t.matches('[data-porcentaje]')) actualizarEditor();
  if (t.id === 'f-q') { filtrosGuias.q = t.value; const pos = t.selectionStart; render(); const n = $('#f-q'); n.focus(); n.setSelectionRange(pos, pos); }
  if (t.id === 'foro-q') { foroFiltro.q = t.value; const pos = t.selectionStart; render(); const n = $('#foro-q'); n.focus(); n.setSelectionRange(pos, pos); }
  if (t.id === 'chat-texto') { t.style.height = 'auto'; t.style.height = Math.min(t.scrollHeight, 140) + 'px'; }
  if (t.id === 'color-personal') {
    const f = $('#form-apariencia'); f.querySelector('input[value="personalizado"]').checked = true; previsualizar(f);
  }
});
document.addEventListener('change', (ev) => {
  const t = ev.target;
  const mapa = { 'f-periodo': 'periodo', 'f-academia': 'academia', 'f-estado': 'estado' };
  if (mapa[t.id]) { filtrosGuias[mapa[t.id]] = t.value; render(); }
  if (t.id === 'f-propias') { filtrosGuias.propias = t.checked; render(); }
  const ms = { 's-periodo': 'periodo', 's-academia': 'academia', 's-coord': 'coord' };
  if (ms[t.id]) { filtrosStats[ms[t.id]] = t.value; render(); }
  if (t.id === 'nueva-conv' && t.value) ir('chat-' + t.value);
  if (t.closest('#form-apariencia') && (t.name === 'tema' || t.name === 'modo')) previsualizar(t.closest('form'));
});
document.addEventListener('keydown', (ev) => {
  if (ev.target.id === 'chat-texto' && ev.key === 'Enter' && !ev.shiftKey) { ev.preventDefault(); $('#form-chat').requestSubmit(); }
  if (ev.key === 'Escape' && $('.modal-fondo')) cerrarModal();
});
function previsualizar(f) {
  const color = $('#color-personal').value;
  aplicarApariencia({ tema: f.querySelector('input[name="tema"]:checked').value, modo: f.querySelector('input[name="modo"]:checked').value, color });
  const m = $('[data-muestra-personal]');
  if (m) { m.style.setProperty('--m-primario', color); m.style.setProperty('--m-lateral', `color-mix(in srgb, ${color} 40%, #0b0e13)`); }
}
function modalCSV(tipo, titulo) {
  const texto = csv(tipo);
  const lineas = texto.split('\n').length - 1;
  const m = document.createElement('div');
  m.className = 'modal-fondo';
  m.innerHTML = `<div class="modal" role="dialog" aria-modal="true" aria-labelledby="modal-titulo"><div class="fila-entre"><h2 id="modal-titulo" style="margin:0">${esc(titulo)}</h2><button type="button" class="btn btn-chico" data-cerrar-modal>Cerrar</button></div>
    <p class="tenue peq">En el sistema real se descarga como archivo CSV para Excel. Aquí ves su contenido: ${lineas} renglón(es) con los filtros aplicados.</p>
    <textarea id="modal-texto" rows="12" readonly aria-label="Contenido del CSV">${esc(texto)}</textarea>
    <div class="acciones" style="margin-bottom:0"><button type="button" class="btn btn-primario" data-copiar>Copiar</button></div></div>`;
  document.body.appendChild(m);
  m.querySelector('[data-cerrar-modal]').focus();
}
function cerrarModal() { const m = $('.modal-fondo'); if (m) m.remove(); }

window.addEventListener('hashchange', () => { if (saltarHash) { saltarHash = false; return; } render(); });
render();
