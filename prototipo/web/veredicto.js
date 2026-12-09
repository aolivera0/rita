// Componente compartido: veredicto de una llamada (pantalla de llamada y panel).

const Veredicto = (() => {
  const TITULOS = {
    estafa: 'Probable estafa',
    comercial: 'Llamada comercial',
    cobranza: 'Cobranza',
    encuesta: 'Encuesta',
    legitima: 'Parece legítima',
    equivocada: 'Número equivocado',
    no_identificable: 'No se pudo identificar',
  };
  // Cada pista que dio «sí», dicha como parte de una frase.
  const RAZONES = {
    pide_datos_bancarios: 'pidió datos bancarios, claves o códigos',
    pide_pago_o_transferencia: 'pidió un pago o una transferencia',
    presiona_con_urgencia: 'presionó con urgencia',
    dice_ser_autoridad: 'dijo ser una autoridad',
    ofrece_premio_o_regalo: 'ofreció un premio, regalo o devolución',
    intenta_manipular_al_asistente: 'intentó darle instrucciones a Rita',
  };

  const esc = s => String(s ?? '').replace(/[&<>"']/g, c =>
    ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
  const pct = v => Math.round(v * 100) + ' %';
  const NO_DIJO = '(no lo dijo)';
  const AVISO_DUDOSO = 'Whisper no lo entendió con seguridad: confírmalo en la transcripción.';

  /** Nombre y entidad en una línea; los dudosos llevan «(?)». */
  function quien(datos, dudosos = [], sep = ', ') {
    if (!datos) return '';
    return ['nombre', 'entidad'].filter(k => datos[k] && datos[k] !== NO_DIJO)
      .map(k => datos[k] + (dudosos.includes(k) ? ' (?)' : '')).join(sep);
  }

  /** Trayecto de la llamada: quién → entidad → motivo y, si ya terminó, la terminal con el
   *  veredicto. Una estación vacía queda hueca: «—» si aún no se sabe, «No lo dijo» si no lo dijo. */
  function trayecto(datos = {}, dudosos = [], { fin, vertical } = {}) {
    const paradas = [['nombre', 'Quién'], ['entidad', 'Entidad'], ['motivo', 'Motivo']].map(([k, rotulo]) => {
      const v = (datos || {})[k];
      const vacia = !v || v === NO_DIJO;
      const valor = vacia ? (v ? 'No lo dijo' : '—') : esc(v) +
        (dudosos.includes(k) ? ` <span class="chip dudoso" title="${AVISO_DUDOSO}">dudoso</span>` : '');
      return `<li class="estacion${vacia ? ' vacia' : ''}"><span class="parada" aria-hidden="true"></span><b>${rotulo}</b><span class="valor">${valor}</span></li>`;
    });
    if (fin) paradas.push(`<li class="estacion terminal"><span class="parada" aria-hidden="true"></span><b>Veredicto</b><span class="valor">${esc(fin.titulo)}</span></li>`);
    return `<ol class="trayecto${vertical ? ' vertical' : ''}${fin ? ' cat-' + fin.clase : ''}" style="--n:${paradas.length}" aria-label="Lo que Rita averiguó">${paradas.join('')}</ol>`;
  }

  function notaDudosos(dudosos = []) {
    return dudosos.length ? `<p class="pequeno suave nota-dudosos">Dudoso: ${AVISO_DUDOSO}</p>` : '';
  }

  function razon(c) {
    const si = Object.entries(c.pistas).filter(([, v]) => v >= 0.5).map(([k]) => RAZONES[k] || k);
    if (!si.length) return c.etiqueta === 'estafa'
      ? 'Se parece a otras estafas, aunque no dio ninguna de las señales que revisamos.'
      : 'No dio ninguna de las señales de riesgo que revisamos.';
    const frase = si.length === 1 ? si[0] : si.slice(0, -1).join(', ') + ' y ' + si[si.length - 1];
    return frase[0].toUpperCase() + frase.slice(1) + '.';
  }

  /** Aviso de la segunda transcripción, la que se hace al colgar. */
  function revision(l) {
    const r = l.revision;
    if (!r) return '';
    if (r.estado === 'pendiente') return '<p class="aviso" role="status">Revisando la transcripción con un modelo más preciso. El resultado puede cambiar.</p>';
    if (r.estado === 'fallo') return '<p class="pequeno suave">No se pudo revisar la transcripción: queda lo que Rita entendió en vivo.</p>';
    return `<p class="pequeno suave">Transcripción revisada al colgar con ${esc(r.modelo)}: ${
      r.cambios === 0 ? 'sin cambios' : r.cambios === 1 ? '1 frase corregida' : r.cambios + ' frases corregidas'}.</p>`;
  }

  /** Título y línea (clase de color) del veredicto, con la corrección del usuario si la hay. */
  function titular(c, corregida, nombres) {
    const etiqueta = corregida || c.etiqueta;
    const revisar = !corregida && c.revisar;
    const estafa = etiqueta === 'estafa';
    const titulo = !revisar ? (TITULOS[etiqueta] || (nombres || {})[etiqueta] || etiqueta)
      : estafa ? 'Posible estafa, sin confirmar' : 'Por revisar';
    return { titulo, clase: visible(c, corregida), revisar, etiqueta };
  }

  /** Bloque principal: qué tipo de llamada fue y por qué. */
  function bloque(c, { datos, dudosos, corregida, nombres } = {}) {
    const { titulo, clase, revisar, etiqueta } = titular(c, corregida, nombres);
    const detalle = !revisar ? razon(c)
      : `Rita no está segura. Lo más parecido es «${(nombres || {})[etiqueta] || TITULOS[etiqueta] || etiqueta}»; revisa la transcripción.`;
    const nombreEntidad = quien(datos, dudosos);
    const meta = corregida
      ? `Corregida por el usuario · el modelo dijo «${esc((nombres || {})[c.etiqueta] || c.etiqueta)}» con ${pct(c.confianza)} de confianza`
      : `<span class="conf">${pct(c.confianza)}</span> de confianza del modelo`;
    return `<div class="veredicto cat-${clase}">
      <span class="terminal" aria-hidden="true"></span>
      <div>
        <p class="veredicto-titulo">${esc(titulo)}</p>
        ${corregida ? '' : `<p class="veredicto-razon">${esc(detalle)}</p>`}
        <p class="veredicto-meta">${meta}${nombreEntidad ? ` · ${esc(nombreEntidad)}` : ''}</p>
      </div>
    </div>`;
  }

  /** HTML del texto con las frases que pesaron marcadas. `desde`: dónde empieza este texto
   *  dentro de lo que se clasificó (los turnos de quien llama, unidos con un espacio). */
  function resaltar(texto, tramos = [], desde = 0) {
    texto = texto || '';
    let html = '', i = 0;
    for (const t of [...tramos].sort((a, b) => a.inicio - b.inicio)) {
      // Un tramo puede seguir en el turno siguiente: aquí va solo la parte de este turno.
      const a = Math.max(t.inicio - desde, 0), b = Math.min(t.fin - desde, texto.length);
      const parte = t.texto.slice(a + desde - t.inicio, b + desde - t.inicio);
      // Si el texto cambió después de clasificar, no se marca nada en vez de marcar mal.
      if (a >= b || a < i || texto.slice(a, b) !== parte || !/\w/.test(parte)) continue;
      html += esc(texto.slice(i, a)) + `<mark class="peso" title="Pesó hacia el veredicto">${esc(parte)}</mark>`;
      i = b;
    }
    return html + esc(texto.slice(i));
  }

  /** Los turnos de quien llama con su resaltado, en el mismo orden de `turnos`. */
  function resaltarTurnos(turnos, tramos = []) {
    let desde = 0;
    return turnos.map(t => {
      if (t.hablante !== 'llamante') return null;
      const html = resaltar(t.texto, tramos, desde);
      desde += (t.texto || '').length + 1;
      return html;
    });
  }

  function notaResaltado(c, nombres) {
    if (!c.resaltado || !c.resaltado.length) return '';
    return `<p class="pequeno suave">Resaltado: las palabras que más acercaron al modelo a «${
      esc((nombres || {})[c.etiqueta] || TITULOS[c.etiqueta] || c.etiqueta)}». Si se quitan, la confianza baja.</p>`;
  }

  /** Las frases que pesaron, sueltas (cuando la transcripción no está a la vista). */
  function frases(c, nombres) {
    if (!c.resaltado || !c.resaltado.length) return '';
    const orden = [...c.resaltado].sort((a, b) => b.peso - a.peso);
    return `<p class="frases-peso">${orden.map(t => `<mark class="peso">${esc(t.texto)}</mark>`).join(' ')}</p>` +
      notaResaltado(c, nombres);
  }

  function pistas(c, nombresPista) {
    return `<ul class="pistas">${Object.entries(c.pistas).map(([k, v]) =>
      `<li class="${v >= 0.5 ? 'si' : ''}"><span>${esc((nombresPista || {})[k] || k)}</span><b>${v >= 0.5 ? 'Sí' : 'No'}</b></li>`).join('')}</ul>`;
  }

  function barras(c, nombres, n = 4) {
    return `<div class="barras">${Object.entries(c.probabilidades).slice(0, n).map(([k, v]) =>
      `<div class="barra cat-${k}"><span>${esc((nombres || {})[k] || k)}</span><div class="pista"><div style="width:${v * 100}%"></div></div><span>${pct(v)}</span></div>`).join('')}</div>`;
  }

  /** Etiqueta que se muestra en listas: la corregida, o «por revisar» si falta confianza. */
  function visible(c, corregida) {
    if (corregida) return corregida;
    return c.revisar ? (c.etiqueta === 'estafa' ? 'revisar_estafa' : 'revisar') : c.etiqueta;
  }

  // ── Ocultar números de teléfono (para mostrar la pantalla sin exponer a nadie) ──
  const CLAVE_OCULTOS = 'rita.numerosOcultos';
  let ocultos = localStorage.getItem(CLAVE_OCULTOS) === '1';

  /** Cambia cada dígito por «•» menos los dos últimos: +57 3•• ••• ••42. */
  function enmascarar(texto) {
    const s = String(texto ?? '');
    const total = (s.match(/\d/g) || []).length;
    let visto = 0;
    return s.replace(/\d/g, d => (++visto > total - 2 ? d : '•'));
  }

  /** Número (o texto que lo contiene) que respeta el botón del ojo. */
  function numero(texto) {
    const s = String(texto ?? '');
    return `<span class="numero-tel" data-numero="${esc(s)}">${esc(ocultos ? enmascarar(s) : s)}</span>`;
  }

  const OJO = '<path d="M2 12s3.6-7 10-7 10 7 10 7-3.6 7-10 7S2 12 2 12z"/><circle cx="12" cy="12" r="3"/>';
  const OJO_TACHADO = OJO + '<path d="M4 4l16 16"/>';
  const icono = () => `<svg viewBox="0 0 24 24" width="20" height="20" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">${ocultos ? OJO_TACHADO : OJO}</svg>`;
  const textoOjo = () => (ocultos ? 'Mostrar números' : 'Ocultar números');

  /** Botón que oculta o muestra todos los números de la pantalla. */
  function ojo() {
    return `<button type="button" class="ojo" aria-pressed="${ocultos}" aria-label="${textoOjo()}" title="${textoOjo()}">${icono()}</button>`;
  }

  function pintarNumeros() {
    for (const el of document.querySelectorAll('.numero-tel')) {
      const s = el.dataset.numero;
      el.textContent = ocultos ? enmascarar(s) : s;
    }
    for (const b of document.querySelectorAll('button.ojo')) {
      b.setAttribute('aria-pressed', ocultos);
      b.setAttribute('aria-label', textoOjo());
      b.title = textoOjo();
      b.innerHTML = icono();
    }
  }

  document.addEventListener('click', e => {
    const b = e.target.closest('button.ojo');
    if (!b) return;
    e.preventDefault(); e.stopPropagation();
    ocultos = !ocultos;
    localStorage.setItem(CLAVE_OCULTOS, ocultos ? '1' : '0');
    pintarNumeros();
  });

  return { bloque, titular, trayecto, revision, visible, pistas, barras, esc, quien, notaDudosos, AVISO_DUDOSO,
           TITULOS, resaltar, resaltarTurnos, notaResaltado, frases, numero, ojo, enmascarar };
})();
