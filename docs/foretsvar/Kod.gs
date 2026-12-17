/**
 * Företsvar: tar emot "Hur var föret?" från Snö- och solläget och lägger svaren i det här kalkylarket.
 * Stegen för att sätta upp det står i docs/foretsvar/README.md i repot hemsedal-snow.
 *
 * Raden nedan gör att skriptet bara får röra det här arket, inget annat i din Drive.
 * @OnlyCurrentDoc
 */
var MAX_PER_DYGN = 100;   // skydd mot skräp: fler nya svar än så på ett dygn tas inte emot
var KOLUMNER = ['Mottaget', 'Id', 'Ort', 'Dag', 'Tid', 'Område', 'Höjd', 'Före', 'Kommentar', 'E-post', 'Gissning toppen', 'Gissning dalen', 'Sidans version'];

function doPost(e) {
  var lock = LockService.getScriptLock();
  try {
    lock.waitLock(10000);
    return svar_(spara_(JSON.parse(e.postData.contents), new Date()));
  } catch (err) {
    return svar_({ ok: false, fel: 'fel' });
  } finally {
    lock.releaseLock();
  }
}

/** Öppnas adressen i webbläsaren visas bara att mottagaren är igång, aldrig några svar. */
function doGet() {
  return svar_({ ok: true, info: 'Företsvar är igång' });
}

function spara_(d, nu) {
  var fel = granska_(d, nu);
  if (fel) return { ok: false, fel: fel };
  var ark = ark_(), n = ark.getLastRow(), gamla = n > 1 ? ark.getRange(2, 1, n - 1, 2).getValues() : [];
  var rad = 0, idag = 0, dygn = nu.getTime() - 864e5;
  gamla.forEach(function (r, i) {
    if (String(r[1]) === d.id) rad = i + 2;              // samma svar igen (nytt försök eller ändring): skriv över
    if (new Date(r[0]).getTime() > dygn) idag++;
  });
  if (!rad && idag >= MAX_PER_DYGN) return { ok: false, fel: 'fullt' };
  if (!rad && n >= ark.getMaxRows()) ark.insertRowsAfter(n, 100);
  ark.getRange(rad || n + 1, 1, 1, KOLUMNER.length).setValues([[
    nu.toISOString(), d.id, d.ort, d.dag, d.tid, text_(d.omrade, 40), d.hojd, d.fore.join(', '),
    text_(d.text, 200), text_(d.epost, 100), text_(d.toppen, 300), text_(d.dalen, 300), text_(d.version, 40)]]);
  return { ok: true };
}

/** Kontrollerar formen, inte orden: sidan kan då få nya orter, områden och val utan att skriptet klistras in på nytt. */
function granska_(d, nu) {
  var ord = /^[a-z]{2,20}$/;
  if (!d || typeof d !== 'object') return 'format';
  if (!/^[a-z0-9-]{8,40}$/.test(d.id)) return 'id';
  if (!ord.test(d.ort)) return 'ort';
  if (!/^\d{4}-\d\d-\d\d$/.test(d.dag)) return 'dag';
  var ålder = (nu.getTime() - new Date(d.dag + 'T00:00:00Z').getTime()) / 864e5;
  if (!(ålder > -1 && ålder < 6)) return 'dag';
  if (!Array.isArray(d.fore) || !d.fore.length || d.fore.length > 12 || !d.fore.every(function (x) { return ord.test(x); })) return 'fore';
  if (d.tid !== '' && !ord.test(d.tid)) return 'tid';
  if (d.hojd !== '' && !ord.test(d.hojd)) return 'hojd';
  if (d.epost && !/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(d.epost)) return 'epost';
  return '';
}

/** Kortar texten och hindrar att den tolkas som en formel i arket. */
function text_(s, max) {
  s = (typeof s === 'string' ? s : '').replace(/[\u0000-\u001f]+/g, ' ').trim().slice(0, max);
  return /^[=+\-@']/.test(s) ? "'" + s : s;
}

function ark_() {
  var bok = SpreadsheetApp.getActiveSpreadsheet(), ark = bok.getSheetByName('Svar');
  if (!ark) {
    ark = bok.insertSheet('Svar', 0);
    ark.getRange(1, 1, ark.getMaxRows(), KOLUMNER.length).setNumberFormat('@'); // ren text, så att datum inte skrivs om
    ark.getRange(1, 1, 1, KOLUMNER.length).setValues([KOLUMNER]).setFontWeight('bold');
    ark.setFrozenRows(1);
  }
  return ark;
}

function svar_(o) {
  return ContentService.createTextOutput(JSON.stringify(o)).setMimeType(ContentService.MimeType.JSON);
}

/** Kör den här en gång från redigeraren: ger behörigheten och lägger in en provrad som du kan ta bort. */
function prova() {
  var nu = new Date();
  Logger.log(spara_({ id: 'prov-0001', ort: 'trysil', dag: nu.toISOString().slice(0, 10), tid: 'fm', omrade: 'Høgegga', hojd: 'toppen',
    fore: ['hart'], text: 'Provrad, ta bort', epost: '', toppen: '', dalen: '', version: 'prov' }, nu));
}
