/**
 * Consolidación diaria de ventas por sucursal, resumen semanal y mail automático.
 *
 * Demo de portfolio de Gabriel Galeano (datos ficticios). Código escrito con IA (Claude Code).
 * Las reglas de este archivo son las mismas que aplica scripts/simular_consolidado.py, que sirve para
 * validarlas sin una cuenta de Google.
 *
 * Qué hace:
 *   1. Lee la hoja de cada sucursal (en este archivo o en otra planilla de Drive).
 *   2. Normaliza fechas e importes escritos como texto, ignora renglones vacíos y descarta duplicados.
 *   3. Escribe la hoja "Consolidado", la hoja "Alertas" (duplicados, días sin cargar, datos inválidos)
 *      y la hoja "Resumen" (última semana contra la anterior y ventas por día).
 *   4. Todas las mañanas manda un mail HTML con el resumen a los destinatarios configurados.
 */

// ============================================================ CONFIGURACIÓN
const CONFIG = {
  // Una entrada por sucursal. Si la hoja está en otra planilla de Drive, poné el ID de esa planilla en idPlanilla.
  FUENTES: [
    { sucursal: 'Centro', hoja: 'Centro', idPlanilla: '' },
    { sucursal: 'Costanera', hoja: 'Costanera', idPlanilla: '' },
    { sucursal: 'Shopping', hoja: 'Shopping', idPlanilla: '' },
    { sucursal: 'Universidad', hoja: 'Universidad', idPlanilla: '' },
  ],
  HOJA_CONSOLIDADO: 'Consolidado',
  HOJA_RESUMEN: 'Resumen',
  HOJA_ALERTAS: 'Alertas',
  HORA_ENVIO: 8, // hora del mail diario, en la zona horaria del proyecto
  PROP_DESTINATARIOS: 'DESTINATARIOS', // propiedad del script: mails separados por coma (no van escritos en el código)
  MAX_ALERTAS_MAIL: 10,
};

const DIAS = ['domingo', 'lunes', 'martes', 'miércoles', 'jueves', 'viernes', 'sábado'];
const AZUL = '#1F3864';

// ============================================================ MENÚ Y DISPARADORES

/** Agrega el menú "Automatización" al abrir la planilla. */
function onOpen() {
  SpreadsheetApp.getUi()
    .createMenu('Automatización')
    .addItem('Consolidar y actualizar el resumen', 'menuActualizar')
    .addItem('Enviar el resumen por mail ahora', 'menuEnviar')
    .addSeparator()
    .addItem('Configurar destinatarios del mail', 'configurarDestinatarios')
    .addItem('Activar el envío diario', 'instalarDisparador')
    .addItem('Desactivar el envío diario', 'quitarDisparador')
    .addToUi();
}

function menuActualizar() {
  const res = consolidarYResumir();
  SpreadsheetApp.getActiveSpreadsheet().toast(
    res.filas.length + ' renglones consolidados · ' + res.alertas.length + ' alertas', 'Listo', 5);
}

function menuEnviar() {
  const ui = SpreadsheetApp.getUi();
  try {
    const res = consolidarYResumir();
    const para = enviarResumen_(res);
    ui.alert('Resumen enviado a: ' + para);
  } catch (e) {
    ui.alert('No se pudo enviar: ' + e.message);
  }
}

/** Lo ejecuta el disparador diario. No usa la interfaz (no hay nadie mirando). */
function procesoDiario() {
  const res = consolidarYResumir();
  enviarResumen_(res);
}

function configurarDestinatarios() {
  const ui = SpreadsheetApp.getUi();
  const props = PropertiesService.getScriptProperties();
  const actual = props.getProperty(CONFIG.PROP_DESTINATARIOS) || '(ninguno)';
  const r = ui.prompt('Destinatarios del resumen',
    'Mails separados por coma. Actuales: ' + actual, ui.ButtonSet.OK_CANCEL);
  if (r.getSelectedButton() !== ui.Button.OK) return;
  const mails = r.getResponseText().split(',').map(function (m) { return m.trim(); }).filter(String);
  const invalidos = mails.filter(function (m) { return !/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(m); });
  if (!mails.length || invalidos.length) {
    ui.alert('Revisá los mails: ' + (invalidos.join(', ') || 'no cargaste ninguno'));
    return;
  }
  props.setProperty(CONFIG.PROP_DESTINATARIOS, mails.join(','));
  ui.alert('Guardado. El resumen va a: ' + mails.join(', '));
}

function instalarDisparador() {
  quitarDisparador();
  ScriptApp.newTrigger('procesoDiario').timeBased().everyDays(1).atHour(CONFIG.HORA_ENVIO).create();
  SpreadsheetApp.getActiveSpreadsheet().toast(
    'El resumen se va a enviar todos los días entre las ' + CONFIG.HORA_ENVIO + ' y las ' + (CONFIG.HORA_ENVIO + 1) + ' h.',
    'Envío diario activado', 8);
}

function quitarDisparador() {
  ScriptApp.getProjectTriggers()
    .filter(function (t) { return t.getHandlerFunction() === 'procesoDiario'; })
    .forEach(function (t) { ScriptApp.deleteTrigger(t); });
}

// ============================================================ PROCESO PRINCIPAL

/** Consolida, escribe las tres hojas de salida y devuelve los datos para el mail. */
function consolidarYResumir() {
  const lock = LockService.getScriptLock();
  if (!lock.tryLock(30000)) throw new Error('Hay otra actualización en curso; probá en un minuto.');
  try {
    const libro = SpreadsheetApp.getActiveSpreadsheet();
    const res = consolidar_(libro);
    if (!res.filas.length) throw new Error('No se encontraron ventas para consolidar en las hojas configuradas.');
    res.resumen = resumir_(res);
    escribirConsolidado_(libro, res);
    escribirAlertas_(libro, res);
    escribirResumen_(libro, res);
    SpreadsheetApp.flush();
    return res;
  } finally {
    lock.releaseLock();
  }
}

function consolidar_(libro) {
  const filas = [];
  const alertas = [];
  const vistos = {};
  let corregidas = 0;

  CONFIG.FUENTES.forEach(function (f) {
    const origen = f.idPlanilla ? SpreadsheetApp.openById(f.idPlanilla) : libro;
    const hoja = origen.getSheetByName(f.hoja);
    if (!hoja) {
      alertas.push(alerta_('Hoja no encontrada', f.sucursal, '', 'No existe la hoja "' + f.hoja + '"'));
      return;
    }
    const tz = origen.getSpreadsheetTimeZone();
    const valores = hoja.getDataRange().getValues();
    if (valores.length < 2) return;
    const col = mapearColumnas_(valores[0]);
    if (col.fecha < 0 || col.ventas < 0) {
      alertas.push(alerta_('Encabezados', f.sucursal, '', 'No se encontraron las columnas de fecha o de ventas'));
      return;
    }

    for (let i = 1; i < valores.length; i++) {
      const r = valores[i];
      if (r.every(function (v) { return v === '' || v === null; })) continue; // renglón vacío
      const filaHoja = i + 1;
      const fecha = leerFecha_(r[col.fecha], tz);
      const ventas = leerNumero_(r[col.ventas]);
      const tickets = col.tickets >= 0 ? leerNumero_(r[col.tickets]) : { valor: null, corregido: false };
      const turno = col.turno >= 0 ? normalizarTurno_(r[col.turno]) : 'Único';

      if (!fecha.valor || ventas.valor === null) {
        alertas.push(alerta_('Dato inválido', f.sucursal, fecha.valor || '',
          'Fila ' + filaHoja + ': revisar la fecha o el importe'));
        continue;
      }
      const clave = f.sucursal + '|' + fecha.valor + '|' + turno;
      if (vistos[clave]) {
        alertas.push(alerta_('Duplicado', f.sucursal, fecha.valor,
          'La fila ' + filaHoja + ' repite el turno ' + turno + ' de la fila ' + vistos[clave] + '; no se suma'));
        continue;
      }
      vistos[clave] = filaHoja;

      const correcciones = [];
      if (fecha.corregido) correcciones.push('fecha escrita como texto');
      if (ventas.corregido) correcciones.push('importe escrito como texto');
      if (tickets.corregido) correcciones.push('tickets escritos como texto');
      if (correcciones.length) corregidas++;

      filas.push({
        sucursal: f.sucursal, fecha: fecha.valor, turno: turno, ventas: ventas.valor,
        tickets: tickets.valor || 0, correccion: correcciones.join(', '),
      });
    }
  });

  // Días sin cargar: cada sucursal tiene que tener ventas todos los días del período
  const fechas = filas.map(function (x) { return x.fecha; }).sort();
  const desde = fechas[0];
  const hasta = fechas[fechas.length - 1];
  if (desde) {
    CONFIG.FUENTES.forEach(function (f) {
      const conDatos = {};
      filas.forEach(function (x) { if (x.sucursal === f.sucursal) conDatos[x.fecha] = true; });
      for (let d = desde; d <= hasta; d = sumarDias_(d, 1)) {
        if (!conDatos[d]) alertas.push(alerta_('Día sin cargar', f.sucursal, d, 'No hay ventas cargadas ese día'));
      }
    });
  }

  filas.sort(function (a, b) {
    return a.fecha.localeCompare(b.fecha) || ordenSucursal_(a.sucursal) - ordenSucursal_(b.sucursal) ||
      a.turno.localeCompare(b.turno);
  });
  return { filas: filas, alertas: alertas, corregidas: corregidas, desde: desde, hasta: hasta };
}

/** Última semana contra la anterior, ventas por día y el día más reciente ("ayer" en el mail diario). */
function resumir_(res) {
  const hasta = res.hasta;
  const semDesde = sumarDias_(hasta, -6);
  const antHasta = sumarDias_(hasta, -7);
  const antDesde = sumarDias_(hasta, -13);
  const sumar = function (suc, d1, d2, campo) {
    return res.filas
      .filter(function (x) { return (!suc || x.sucursal === suc) && x.fecha >= d1 && x.fecha <= d2; })
      .reduce(function (s, x) { return s + x[campo]; }, 0);
  };

  const sucursales = CONFIG.FUENTES.map(function (f) {
    const semana = sumar(f.sucursal, semDesde, hasta, 'ventas');
    const anterior = sumar(f.sucursal, antDesde, antHasta, 'ventas');
    const tickets = sumar(f.sucursal, semDesde, hasta, 'tickets');
    return {
      sucursal: f.sucursal, semana: semana, anterior: anterior, variacion: anterior ? semana / anterior - 1 : null,
      tickets: tickets, ticketPromedio: tickets ? semana / tickets : null,
      ayer: sumar(f.sucursal, hasta, hasta, 'ventas'),
    };
  });
  const total = { sucursal: 'Total' };
  ['semana', 'anterior', 'tickets', 'ayer'].forEach(function (k) {
    total[k] = sucursales.reduce(function (s, x) { return s + x[k]; }, 0);
  });
  total.variacion = total.anterior ? total.semana / total.anterior - 1 : null;
  total.ticketPromedio = total.tickets ? total.semana / total.tickets : null;

  const porDia = [];
  for (let d = semDesde; d <= hasta; d = sumarDias_(d, 1)) {
    porDia.push({
      fecha: d,
      valores: CONFIG.FUENTES.map(function (f) { return sumar(f.sucursal, d, d, 'ventas'); }),
      total: sumar(null, d, d, 'ventas'),
    });
  }
  const mismoDiaAnterior = sumar(null, antHasta, antHasta, 'ventas');
  return {
    semDesde: semDesde, hasta: hasta, antDesde: antDesde, antHasta: antHasta,
    sucursales: sucursales, total: total, porDia: porDia,
    ayer: total.ayer, mismoDiaAnterior: mismoDiaAnterior,
    variacionAyer: mismoDiaAnterior ? total.ayer / mismoDiaAnterior - 1 : null,
  };
}

// ============================================================ ESCRITURA DE HOJAS

function escribirConsolidado_(libro, res) {
  const h = hojaLimpia_(libro, CONFIG.HOJA_CONSOLIDADO);
  const enc = ['Sucursal', 'Fecha', 'Turno', 'Ventas', 'Tickets', 'Ticket promedio', 'Corrección aplicada'];
  const datos = res.filas.map(function (x) {
    return [x.sucursal, aFecha_(x.fecha), x.turno, x.ventas, x.tickets, x.tickets ? x.ventas / x.tickets : '', x.correccion];
  });
  h.getRange(1, 1, 1, enc.length).setValues([enc]);
  encabezado_(h.getRange(1, 1, 1, enc.length));
  if (datos.length) {
    h.getRange(2, 1, datos.length, enc.length).setValues(datos);
    h.getRange(2, 2, datos.length, 1).setNumberFormat('dd/mm/yyyy');
    h.getRange(2, 4, datos.length, 1).setNumberFormat('"$"#,##0.00');
    h.getRange(2, 5, datos.length, 1).setNumberFormat('#,##0');
    h.getRange(2, 6, datos.length, 1).setNumberFormat('"$"#,##0');
  }
  h.setFrozenRows(1);
  h.autoResizeColumns(1, enc.length);
}

function escribirAlertas_(libro, res) {
  const h = hojaLimpia_(libro, CONFIG.HOJA_ALERTAS);
  const enc = ['Tipo', 'Sucursal', 'Fecha', 'Detalle'];
  h.getRange(1, 1, 1, enc.length).setValues([enc]);
  encabezado_(h.getRange(1, 1, 1, enc.length));
  if (res.alertas.length) {
    const datos = res.alertas.map(function (a) { return [a.tipo, a.sucursal, a.fecha ? aFecha_(a.fecha) : '', a.detalle]; });
    h.getRange(2, 1, datos.length, enc.length).setValues(datos);
    h.getRange(2, 3, datos.length, 1).setNumberFormat('dd/mm/yyyy');
    h.getRange(2, 1, datos.length, enc.length).setBackground('#FCE4D6');
  } else {
    h.getRange(2, 1).setValue('Sin alertas: todas las sucursales cargaron todos los días y no hay duplicados.');
  }
  h.setFrozenRows(1);
  h.autoResizeColumns(1, enc.length);
}

function escribirResumen_(libro, res) {
  const r = res.resumen;
  const h = hojaLimpia_(libro, CONFIG.HOJA_RESUMEN);
  const tz = Session.getScriptTimeZone();

  h.getRange('A1').setValue('Resumen de ventas por sucursal').setFontSize(15).setFontWeight('bold').setFontColor(AZUL);
  h.getRange('A2').setValue('Actualizado el ' + Utilities.formatDate(new Date(), tz, 'dd/MM/yyyy HH:mm') +
    ' · datos del ' + corta_(res.desde) + ' al ' + corta_(res.hasta) + ' · ' + res.corregidas +
    ' renglones con formato corregido').setFontColor('#666666');

  // Bloque 1: última semana contra la anterior
  h.getRange('A4').setValue('Última semana (' + corta_(r.semDesde) + ' – ' + corta_(r.hasta) + ') contra la anterior (' +
    corta_(r.antDesde) + ' – ' + corta_(r.antHasta) + ')').setFontWeight('bold').setFontColor(AZUL);
  const enc1 = ['Sucursal', 'Ventas última semana', 'Semana anterior', 'Variación', 'Tickets', 'Ticket promedio'];
  const filas1 = r.sucursales.concat([r.total]).map(function (s) {
    return [s.sucursal, s.semana, s.anterior, s.variacion === null ? '' : s.variacion, s.tickets,
      s.ticketPromedio === null ? '' : s.ticketPromedio];
  });
  h.getRange(5, 1, 1, enc1.length).setValues([enc1]);
  encabezado_(h.getRange(5, 1, 1, enc1.length));
  h.getRange(6, 1, filas1.length, enc1.length).setValues(filas1);
  h.getRange(6, 2, filas1.length, 2).setNumberFormat('"$"#,##0');
  h.getRange(6, 4, filas1.length, 1).setNumberFormat('+0.0%;-0.0%;0.0%');
  h.getRange(6, 5, filas1.length, 1).setNumberFormat('#,##0');
  h.getRange(6, 6, filas1.length, 1).setNumberFormat('"$"#,##0');
  h.getRange(5 + filas1.length, 1, 1, enc1.length).setFontWeight('bold').setBackground('#DCE6F2');

  // Bloque 2: ventas por día de la última semana
  const f2 = 7 + filas1.length;
  h.getRange(f2, 1).setValue('Ventas por día (últimos 7 días)').setFontWeight('bold').setFontColor(AZUL);
  const enc2 = ['Fecha'].concat(CONFIG.FUENTES.map(function (f) { return f.sucursal; })).concat(['Total']);
  const filas2 = r.porDia.map(function (d) { return [aFecha_(d.fecha)].concat(d.valores).concat([d.total]); });
  h.getRange(f2 + 1, 1, 1, enc2.length).setValues([enc2]);
  encabezado_(h.getRange(f2 + 1, 1, 1, enc2.length));
  h.getRange(f2 + 2, 1, filas2.length, enc2.length).setValues(filas2);
  h.getRange(f2 + 2, 1, filas2.length, 1).setNumberFormat('ddd dd/mm');
  h.getRange(f2 + 2, 2, filas2.length, enc2.length - 1).setNumberFormat('"$"#,##0');
  h.getRange(f2 + 2, enc2.length, filas2.length, 1).setFontWeight('bold');

  // Alertas
  const f3 = f2 + 3 + filas2.length;
  h.getRange(f3, 1).setValue(res.alertas.length ?
    'Alertas para revisar: ' + res.alertas.length + ' (detalle en la hoja "' + CONFIG.HOJA_ALERTAS + '")' :
    'Sin alertas').setFontWeight('bold').setFontColor(res.alertas.length ? '#C00000' : '#548235');

  h.setColumnWidth(1, 150);
  h.setColumnWidths(2, Math.max(enc1.length, enc2.length) - 1, 150);
}

// ============================================================ MAIL

function enviarResumen_(res) {
  const para = PropertiesService.getScriptProperties().getProperty(CONFIG.PROP_DESTINATARIOS);
  if (!para) throw new Error('Configurá los destinatarios en Automatización > Configurar destinatarios del mail.');
  const mail = armarMail_(res, SpreadsheetApp.getActiveSpreadsheet().getUrl());
  MailApp.sendEmail({ to: para, subject: mail.asunto, htmlBody: mail.html, name: 'Resumen de ventas' });
  return para;
}

function armarMail_(res, url) {
  const r = res.resumen;
  const td = 'padding:6px 10px;border-bottom:1px solid #e3e3e3;';
  const num = td + 'text-align:right;white-space:nowrap;';
  const filas = r.sucursales.concat([r.total]).map(function (s) {
    const negrita = s.sucursal === 'Total' ? 'font-weight:bold;background:#DCE6F2;' : '';
    return '<tr><td style="' + td + negrita + '">' + s.sucursal + '</td>' +
      '<td style="' + num + negrita + '">' + pesos_(s.ayer) + '</td>' +
      '<td style="' + num + negrita + '">' + pesos_(s.semana) + '</td>' +
      '<td style="' + num + negrita + 'color:' + colorVariacion_(s.variacion) + '">' + porcentaje_(s.variacion) + '</td></tr>';
  }).join('');
  const alertas = res.alertas.slice(0, CONFIG.MAX_ALERTAS_MAIL).map(function (a) {
    return '<li>' + a.tipo + ' · ' + a.sucursal + (a.fecha ? ' · ' + corta_(a.fecha) : '') + ': ' + a.detalle + '</li>';
  }).join('');
  const resto = res.alertas.length > CONFIG.MAX_ALERTAS_MAIL ?
    '<li>… y ' + (res.alertas.length - CONFIG.MAX_ALERTAS_MAIL) + ' más en la planilla.</li>' : '';

  const html =
    '<div style="font-family:Arial,Helvetica,sans-serif;color:#1a1a1a;max-width:620px">' +
    '<h2 style="color:' + AZUL + ';margin:0 0 4px">Ventas del ' + diaLargo_(r.hasta) + '</h2>' +
    '<p style="margin:0 0 14px;color:#666">Resumen automático de las ' + CONFIG.FUENTES.length + ' sucursales</p>' +
    '<p style="font-size:28px;font-weight:bold;color:' + AZUL + ';margin:0">' + pesos_(r.ayer) + '</p>' +
    '<p style="margin:2px 0 18px;color:' + colorVariacion_(r.variacionAyer) + '">' + porcentaje_(r.variacionAyer) +
    ' contra el ' + diaLargo_(r.antHasta) + '</p>' +
    '<table style="border-collapse:collapse;width:100%;font-size:14px">' +
    '<tr style="background:' + AZUL + ';color:#fff"><th style="' + td + 'text-align:left">Sucursal</th>' +
    '<th style="' + num + '">' + corta_(r.hasta) + '</th><th style="' + num + '">Últimos 7 días</th>' +
    '<th style="' + num + '">vs. semana anterior</th></tr>' + filas + '</table>' +
    (alertas ? '<p style="margin:18px 0 4px;font-weight:bold;color:#C00000">Para revisar (' + res.alertas.length + ')</p>' +
      '<ul style="margin:0;padding-left:20px;font-size:14px">' + alertas + resto + '</ul>' :
      '<p style="margin:18px 0 0;color:#548235">Sin alertas: todas las sucursales cargaron bien.</p>') +
    '<p style="margin:20px 0 0;font-size:13px;color:#666">Detalle completo: <a href="' + url + '">abrir la planilla</a></p>' +
    '</div>';
  return { asunto: 'Ventas del ' + diaLargo_(r.hasta) + ': ' + pesos_(r.ayer), html: html };
}

// ============================================================ AUXILIARES

/** Busca las columnas por nombre aunque cada sucursal las escriba distinto ("Ventas", "VENTAS ($)", "Importe"…). */
function mapearColumnas_(encabezados) {
  const col = { fecha: -1, turno: -1, ventas: -1, tickets: -1 };
  encabezados.forEach(function (e, i) {
    const t = sinTildes_(String(e)).toLowerCase();
    if (col.fecha < 0 && t.indexOf('fecha') >= 0) col.fecha = i;
    else if (col.turno < 0 && t.indexOf('turno') >= 0) col.turno = i;
    else if (col.tickets < 0 && t.indexOf('ticket') >= 0) col.tickets = i;
    else if (col.ventas < 0 && (t.indexOf('venta') >= 0 || t.indexOf('importe') >= 0 || t.indexOf('total') >= 0)) col.ventas = i;
  });
  return col;
}

/** Devuelve la fecha como texto 'yyyy-MM-dd' (así no hay problemas de zona horaria) y si hubo que corregirla. */
function leerFecha_(v, tz) {
  if (v instanceof Date && !isNaN(v.getTime())) {
    return { valor: Utilities.formatDate(v, tz, 'yyyy-MM-dd'), corregido: false };
  }
  const s = String(v === null ? '' : v).trim();
  let m = s.match(/^(\d{1,2})[\/\-.](\d{1,2})[\/\-.](\d{2}|\d{4})$/); // dd/mm/aaaa
  if (m) return fechaValida_(Number(m[3].length === 2 ? '20' + m[3] : m[3]), Number(m[2]), Number(m[1]));
  m = s.match(/^(\d{4})-(\d{1,2})-(\d{1,2})$/); // aaaa-mm-dd
  if (m) return fechaValida_(Number(m[1]), Number(m[2]), Number(m[3]));
  return { valor: null, corregido: false };
}

function fechaValida_(a, m, d) {
  const f = new Date(Date.UTC(a, m - 1, d));
  if (f.getUTCFullYear() !== a || f.getUTCMonth() !== m - 1 || f.getUTCDate() !== d) return { valor: null, corregido: false };
  return { valor: f.toISOString().slice(0, 10), corregido: true };
}

/** Acepta números y textos como "412.350,47", "$ 412350,47", "412.350" o "412350.47". */
function leerNumero_(v) {
  if (typeof v === 'number') return { valor: v, corregido: false };
  let s = String(v === null ? '' : v).replace(/[$\s]/g, '');
  if (s === '') return { valor: null, corregido: false };
  if (s.indexOf(',') >= 0) s = s.replace(/\./g, '').replace(',', '.'); // coma decimal
  else if (/^-?\d{1,3}(\.\d{3})+$/.test(s)) s = s.replace(/\./g, ''); // puntos de miles sin decimales
  const n = Number(s);
  return isFinite(n) ? { valor: n, corregido: true } : { valor: null, corregido: false };
}

function normalizarTurno_(v) {
  const t = sinTildes_(String(v)).trim().toLowerCase();
  if (t.indexOf('man') === 0) return 'Mañana';
  if (t.indexOf('tar') === 0) return 'Tarde';
  if (t.indexOf('noc') === 0) return 'Noche';
  return String(v).trim() || 'Único';
}

function sinTildes_(s) {
  return s.normalize('NFD').replace(/[̀-ͯ]/g, '');
}

/** Suma días a una fecha 'yyyy-MM-dd' y devuelve otra en el mismo formato. */
function sumarDias_(clave, n) {
  const p = clave.split('-').map(Number);
  return new Date(Date.UTC(p[0], p[1] - 1, p[2] + n)).toISOString().slice(0, 10);
}

/** Convierte 'yyyy-MM-dd' en una fecha de la planilla. */
function aFecha_(clave) {
  const p = clave.split('-').map(Number);
  return new Date(p[0], p[1] - 1, p[2]);
}

function corta_(clave) {
  return clave.slice(8, 10) + '/' + clave.slice(5, 7);
}

function diaLargo_(clave) {
  const p = clave.split('-').map(Number);
  return DIAS[new Date(Date.UTC(p[0], p[1] - 1, p[2])).getUTCDay()] + ' ' + corta_(clave);
}

function pesos_(n) {
  const r = Math.round(Math.abs(n)).toString().replace(/\B(?=(\d{3})+(?!\d))/g, '.');
  return (n < 0 ? '-$ ' : '$ ') + r;
}

function porcentaje_(v) {
  if (v === null || v === undefined) return 's/d';
  return (v > 0 ? '+' : '') + (v * 100).toFixed(1).replace('.', ',') + ' %';
}

function colorVariacion_(v) {
  if (v === null || v === undefined) return '#666666';
  return v >= 0 ? '#548235' : '#C00000';
}

function ordenSucursal_(nombre) {
  return CONFIG.FUENTES.map(function (f) { return f.sucursal; }).indexOf(nombre);
}

function alerta_(tipo, sucursal, fecha, detalle) {
  return { tipo: tipo, sucursal: sucursal, fecha: fecha, detalle: detalle };
}

function hojaLimpia_(libro, nombre) {
  const h = libro.getSheetByName(nombre) || libro.insertSheet(nombre);
  h.clear();
  return h;
}

function encabezado_(rango) {
  rango.setBackground(AZUL).setFontColor('#FFFFFF').setFontWeight('bold');
}
