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
  const TONO = {
    estafa: 'rojo', comercial: 'ambar', cobranza: 'ambar', encuesta: 'ambar',
    legitima: 'verde', equivocada: 'neutro', no_identificable: 'neutro',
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

  /** Un dato de una lista <dl class="datos">, con su marca si quedó dudoso. */
  function dato(v, dudoso) {
    if (!v || v === NO_DIJO) return `<dd class="vacio">${v ? 'No lo dijo' : '—'}</dd>`;
    return `<dd>${esc(v)}${dudoso ? ` <span class="chip dudoso" title="${AVISO_DUDOSO}">dudoso</span>` : ''}</dd>`;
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

  /** Bloque principal: qué tipo de llamada fue y por qué. */
  function bloque(c, { datos, dudosos, corregida, nombres } = {}) {
    const etiqueta = corregida || c.etiqueta;
    const revisar = !corregida && c.revisar;
    const estafa = etiqueta === 'estafa';
    const titulo = !revisar ? (TITULOS[etiqueta] || etiqueta) : estafa ? 'Posible estafa, sin confirmar' : 'Por revisar';
    const tono = !revisar ? (TONO[etiqueta] || 'neutro') : estafa ? 'ambar' : 'neutro';
    const detalle = !revisar ? razon(c)
      : `Rita no está segura. Lo más parecido es «${(nombres || {})[etiqueta] || TITULOS[etiqueta] || etiqueta}»; revisa la transcripción.`;
    const nombreEntidad = quien(datos, dudosos);
    const meta = corregida
      ? `Corregida por el usuario · el modelo dijo «${esc((nombres || {})[c.etiqueta] || c.etiqueta)}» con ${pct(c.confianza)} de confianza`
      : `Confianza del modelo: ${pct(c.confianza)}`;
    return `<div class="veredicto tono-${tono}">
      <p class="veredicto-titulo">${esc(titulo)}</p>
      ${corregida ? '' : `<p class="veredicto-razon">${esc(detalle)}</p>`}
      <p class="veredicto-meta">${meta}${nombreEntidad ? ` · ${esc(nombreEntidad)}` : ''}</p>
    </div>`;
  }

  function pistas(c, nombresPista) {
    return `<ul class="pistas">${Object.entries(c.pistas).map(([k, v]) =>
      `<li class="${v >= 0.5 ? 'si' : ''}"><span>${esc((nombresPista || {})[k] || k)}</span><b>${v >= 0.5 ? 'Sí' : 'No'}</b></li>`).join('')}</ul>`;
  }

  function barras(c, nombres, n = 4) {
    return `<div class="barras">${Object.entries(c.probabilidades).slice(0, n).map(([k, v]) =>
      `<div class="barra"><span>${esc((nombres || {})[k] || k)}</span><div class="pista"><div style="width:${v * 100}%"></div></div><span>${pct(v)}</span></div>`).join('')}</div>`;
  }

  /** Etiqueta que se muestra en listas: la corregida, o «por revisar» si falta confianza. */
  function visible(c, corregida) {
    if (corregida) return corregida;
    return c.revisar ? (c.etiqueta === 'estafa' ? 'revisar_estafa' : 'revisar') : c.etiqueta;
  }

  return { bloque, revision, visible, pistas, barras, esc, quien, dato, notaDudosos, AVISO_DUDOSO,
           TITULOS };
})();
