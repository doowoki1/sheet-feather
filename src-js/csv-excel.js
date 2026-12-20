/* SheetFeather — CSV ↔ Excel(XLSX) 변환 (i18n + 붙여넣기/샘플 지원) */
(function () {
  'use strict';
  var $ = SF.$;
  var t = SF.t;
  var state = null;

  SF.bindDrop($('drop'), $('file-input'), function (files) { loadFile(files[0]); }, { multiple: false });
  SF.bindRedownload();
  SF.bindPasteAndSample('basic', loadText);

  function loadFile(file) {
    if (!file) return;
    SF.setStatus(t('ce.reading'), 'busy');
    SF.readTable(file, { delimiter: $('delim').value, encoding: $('src-encoding').value })
      .then(function (res) {
        res.file = file;
        res.text = null;
        apply(res);
        SF.setStatus(t('ce.readOk'), 'ok');
      })
      .catch(function (err) {
        SF.setStatus(err && err.message ? err.message : t('c.readErr'), 'error');
      });
  }

  function loadText(text, name) {
    try {
      apply(SF.tableFromText(text, name, { delimiter: $('delim').value }));
      SF.setStatus(t('ce.readOk'), 'ok');
    } catch (err) {
      SF.setStatus((err && err.message) || t('c.readErr'), 'error');
    }
  }

  function reparse() {
    if (!state || state.kind !== 'csv') return;
    if (state.text != null) {
      apply(SF.tableFromText(state.text, state.name, { delimiter: $('delim').value }));
      return;
    }
    if (!state.file) return;
    SF.readTable(state.file, { delimiter: $('delim').value, encoding: $('src-encoding').value })
      .then(function (res) {
        res.file = state.file;
        res.text = null;
        apply(res);
      })
      .catch(function (err) { SF.setStatus(err.message || t('ce.reparseErr'), 'error'); });
  }

  function apply(res) {
    state = res;
    state.sheetIdx = 0;
    var isCsv = res.kind === 'csv';
    $('delim').disabled = false;
    $('src-encoding').disabled = !isCsv;
    $('sheet-name').disabled = !isCsv;
    $('csv-bom').disabled = isCsv;

    var sel = $('sheet-select');
    sel.textContent = '';
    res.sheets.forEach(function (sh, i) {
      var o = document.createElement('option');
      o.value = String(i);
      o.textContent = sh.name;
      sel.appendChild(o);
    });
    sel.disabled = isCsv || res.sheets.length < 2;
    sel.value = '0';

    if (isCsv) $('sheet-name').value = SF.sanitizeFileName(SF.baseName(res.name), 'sheet').slice(0, 31);
    $('dir-summary').innerHTML = isCsv ? t('ce.dirCsv') : t('ce.dirXlsx');
    $('format-note').textContent = isCsv ? t('ce.noteCsv') : t('ce.noteXlsx');

    $('editor-panel').hidden = false;
    $('result-panel').hidden = true;
    $('file-name').textContent = res.name;
    $('file-meta').textContent = (isCsv ? t('c.fileCsv') : t('c.fileXlsx')) + ' · ' + t('c.sheetsN', { n: res.sheets.length });
    $('editor-meta').textContent = isCsv ? 'CSV → XLSX' : 'XLSX → CSV';
    refresh();
    $('run-btn').disabled = totalRows() < 1;
  }

  function totalRows() {
    if (!state) return 0;
    var aoa = state.sheets[state.sheetIdx].aoa;
    return aoa.length;
  }

  function refresh() {
    if (!state) return;
    var sh = state.sheets[state.sheetIdx];
    var aoa = sh.aoa;
    var cols = SF.aoaWidth(aoa);
    var items;
    if (state.kind === 'csv') {
      var conf = state.encInfo && state.encInfo.confidence;
      var confTxt = {
        high: t('c.confHigh'), medium: t('c.confMedium'),
        low: t('c.confLowHint'), manual: t('c.confManual')
      }[conf] || '';
      items = [
        [t('ce.detected'), 'CSV'],
        [t('ce.encoding'), SF.encLabel(state.encoding) + (confTxt ? ' · ' + confTxt : '')],
        [t('ce.delim'), SF.delimLabel(state.delimiter)],
        [t('ce.rowsCols'), SF.fmtNum(aoa.length) + ' × ' + SF.fmtNum(cols)]
      ];
      $('preview-cap').textContent = t('ce.previewCapCsv', { rows: SF.fmtNum(aoa.length), cols: SF.fmtNum(cols) });
      SF.renderGrid($('preview'), aoa, { header: false, maxRows: 100 });
    } else {
      items = [
        [t('ce.detected'), 'Excel (XLSX)'],
        [t('ce.sheet'), t('c.sheetsN', { n: state.sheets.length })],
        [t('ce.curSheet'), sh.name],
        [t('ce.rowsCols'), SF.fmtNum(aoa.length) + ' × ' + SF.fmtNum(cols)]
      ];
      $('preview-cap').textContent = t('ce.previewCapXlsx', { name: sh.name, rows: SF.fmtNum(aoa.length), cols: SF.fmtNum(cols) });
      SF.renderGrid($('preview'), aoa, { header: false, maxRows: 100 });
    }
    SF.infoGrid('info-grid', items);
  }

  SF.on('delim', 'change', reparse);
  SF.on('src-encoding', 'change', reparse);
  SF.on('sheet-select', 'change', function () {
    if (!state) return;
    state.sheetIdx = Number($('sheet-select').value) || 0;
    refresh();
  });

  SF.on('run-btn', 'click', function () {
    if (!state) return;
    try {
      if (state.kind === 'csv') {
        var aoa = state.sheets[0].aoa;
        var sname = $('sheet-name').value.trim() || SF.baseName(state.name);
        var used = {};
        var sheetName = SF.sanitizeSheetName(sname, used);
        var protect = $('protect-num') ? $('protect-num').checked : true;
        var bytes = SF.xlsxBytes([{ name: sheetName, aoa: aoa }], { protect: protect });
        var pcount = protect ? SF.countProtected(aoa) : 0;
        var outName = SF.sanitizeFileName(SF.baseName(state.name), 'sheet') + '.xlsx';
        SF.setResult({
          bytes: bytes, name: outName, mime: 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
          sub: t('ce.subXlsx', { size: SF.fmtBytes(bytes.length) }),
          stats: [[t('ce.statSheet'), 1], [t('ce.statRows'), SF.fmtNum(aoa.length)], [t('ce.statCols'), SF.fmtNum(SF.aoaWidth(aoa))], [t('ce.statEnc'), t('ce.encUtf8xlsx')]],
          note: t('ce.noteSheetName', { name: sheetName }) + (pcount ? ' · ' + t('c.protectOn', { n: SF.fmtNum(pcount) }) : '')
        });
        SF.download(bytes, outName, 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet');
        SF.setStatus(t('ce.doneXlsx'), 'ok');
      } else {
        var sh = state.sheets[state.sheetIdx];
        var delim = $('delim').value;
        if (!delim || delim === 'auto') delim = ',';
        var bom = $('csv-bom').checked;
        var safe = $('csv-safe') && $('csv-safe').checked;
        var out = SF.csvBytes(sh.aoa, { delimiter: delim, bom: bom, safeFormula: safe });
        var risky = safe ? SF.countFormulaRisky(sh.aoa) : 0;
        var csvName = SF.sanitizeFileName(SF.baseName(state.name), 'book') + (state.sheets.length > 1 ? '_' + SF.sanitizeFileName(sh.name, 'sheet') : '') + '.csv';
        SF.setResult({
          bytes: out, name: csvName, mime: 'text/csv',
          sub: t(bom ? 'ce.subCsvBom' : 'ce.subCsvNoBom', { size: SF.fmtBytes(out.length) }),
          stats: [[t('ce.statSheet'), sh.name], [t('ce.statRows'), SF.fmtNum(sh.aoa.length)], [t('ce.statCols'), SF.fmtNum(SF.aoaWidth(sh.aoa))], [t('ce.delim'), SF.delimLabel(delim)]],
          note: (bom ? t('ce.noteBomOn') : t('ce.noteBomOff')) + (risky ? ' · ' + t('c.csvSafeOn', { n: SF.fmtNum(risky) }) : '')
        });
        SF.download(out, csvName, 'text/csv');
        SF.setStatus(t('ce.doneCsv'), 'ok');
      }
    } catch (err) {
      SF.setStatus(t('ce.fail', { msg: err.message || err }), 'error');
    }
  });

  window.__sfCsvExcel = { loadFile: loadFile, loadText: loadText };
})();
