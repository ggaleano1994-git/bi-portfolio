/**
 * Corre el Codigo.gs REAL en Node, con SpreadsheetApp, MailApp y demás servicios de Google simulados,
 * y compara el resultado con la simulación en Python (salida/resultado.json).
 *
 * Uso:  python scripts/simular_consolidado.py   (genera salida/resultado.json y salida/hojas_origen.json)
 *       node scripts/probar_codigo_gs.js
 */
const fs = require('fs'), vm = require('vm'), path = require('path');
const raiz = path.join(__dirname, '..');
const hojas = JSON.parse(fs.readFileSync(path.join(raiz, 'salida', 'hojas_origen.json'), 'utf8'));
const py = JSON.parse(fs.readFileSync(path.join(raiz, 'salida', 'resultado.json'), 'utf8'));
const pad = n => String(n).padStart(2, '0');
const escritas = {};
let CtxDate; // las fechas se crean dentro del contexto del script para que funcione "instanceof Date"

function rangoGrabador(nombre) {
  const r = new Proxy({}, { get: (t, k) => (...args) => {
    if (k === 'setValues') (escritas[nombre] = escritas[nombre] || []).push(args[0]);
    return r;
  } });
  return r;
}
const hojaSalida = nombre => ({ clear() {}, getRange: () => rangoGrabador(nombre), setFrozenRows() {}, autoResizeColumns() {},
  setColumnWidth() {}, setColumnWidths() {} });
const libro = {
  getSheetByName(n) {
    if (!hojas[n]) return null;
    return { getDataRange: () => ({ getValues: () => hojas[n].map(r => r.map(v => (v && v.d) ? new CtxDate(v.d + 'T00:00:00') : v)) }) };
  },
  insertSheet: n => hojaSalida(n),
  getSpreadsheetTimeZone: () => 'America/Argentina/Buenos_Aires',
  getUrl: () => 'https://docs.google.com/spreadsheets/d/ID-DE-TU-PLANILLA',
  toast() {},
};
let enviado = null;
const ctx = {
  SpreadsheetApp: { getActiveSpreadsheet: () => libro, flush() {}, openById() { throw new Error('No usado en la prueba'); } },
  Utilities: { formatDate: (d, tz, f) => f === 'yyyy-MM-dd' ? `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}` : 'FECHA' },
  Session: { getScriptTimeZone: () => 'America/Argentina/Buenos_Aires' },
  LockService: { getScriptLock: () => ({ tryLock: () => true, releaseLock() {} }) },
  PropertiesService: { getScriptProperties: () => ({ getProperty: () => 'demo@example.com' }) },
  MailApp: { sendEmail: o => { enviado = o; } },
  console,
};
vm.createContext(ctx);
CtxDate = vm.runInContext('Date', ctx);
vm.runInContext(fs.readFileSync(path.join(raiz, 'Codigo.gs'), 'utf8') +
  '\nthis.__res = consolidarYResumir(); this.__mail = armarMail_(this.__res, "https://docs.google.com/spreadsheets/d/ID-DE-TU-PLANILLA"); procesoDiario();', ctx);

const res = ctx.__res;
const redondear = o => JSON.parse(JSON.stringify(o, (k, v) => typeof v === 'number' ? Math.round(v * 100) / 100 : v));
let fallas = 0;
const comparar = (nombre, a, b) => {
  const ok = JSON.stringify(a) === JSON.stringify(b);
  if (!ok) fallas++;
  console.log((ok ? 'OK   ' : 'DIF  ') + nombre);
};
comparar('Renglones consolidados (' + res.filas.length + ')', res.filas.length, py.renglones);
comparar('Renglones con formato corregido (' + res.corregidas + ')', res.corregidas, py.corregidas);
comparar('Alertas (' + res.alertas.length + ')', res.alertas, py.alertas);
comparar('Resumen semanal y por día', redondear(res.resumen), redondear(py.resumen));
comparar('Asunto del mail', ctx.__mail.asunto, py.mail.asunto);
comparar('HTML del mail', ctx.__mail.html, py.mail.html);
comparar('Mail enviado por el proceso diario', !!enviado, true);
comparar('Hojas escritas', Object.keys(escritas).sort(), ['Alertas', 'Consolidado', 'Resumen']);
console.log(fallas ? fallas + ' diferencias' : 'Codigo.gs y la simulación en Python dan exactamente el mismo resultado.');
process.exit(fallas ? 1 : 0);
