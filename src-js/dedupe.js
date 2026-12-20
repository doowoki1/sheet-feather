/* SheetFeather — 중복 행 제거 · 빈 행/공백 일괄 정리 (i18n + 붙여넣기/샘플 지원) */
(function () {
  'use strict';
  var $ = SF.$;
  var t = SF.t;
  var state = null;

  SF.bindDrop($('drop'), $('file-input'), function (files) { loadFile(files[0]); }, { multiple: false });
  SF.bindRedownload();
  SF.bindPasteAndSample('dedupe', loadText);

  SF.on('key-mode', 'change', function () {
    $('key-cols-wrap').hidden = $('key-mode').value !== 'cols';
  });

  function applyState(res) {
    state = res;
    state.sheetIdx = 0;
    $('editor-panel').hidden = false;
    $('result-panel').hidden = true;
    $('file-name').textContent = res.name;
    $('file-meta').textContent = (res.kind === 'csv' ? t('c.fileCsv') : t('c.fileXlsx')) + ' · ' + t('c.sheetsN', { n: res.sheets.length });
    var sel = $('sheet-select');
    sel.textContent = '';
    res.sheets.forEach(function (sh, i) {
      var o = document.createElement('option');
      o.value = String(i); o.textContent = sh.name;
      sel.appendChild(o);
    });
    sel.value = '0';
    $('sheet-field').hidden = res.kind !== 'xlsx';
    $('run-btn').disabled = false;
    refresh();
  }

  function loadFile(file) {
    if (!file) return;
    SF.setStatus(t('dd.reading'), 'busy');
    SF.readTable(file, {}).then(function (res) {
      res.file = file;
      applyState(res);
      SF.setStatus(t('dd.readOk'), 'ok');
    }).catch(function (err) {
      SF.setStatus(err.message || t('c.readErr'), 'error');
    });
  }

  function loadText(text, name) {
    try {
      applyState(SF.tableFromText(text, name));
      SF.setStatus(t('dd.readOk'), 'ok');
    } catch (err) {
      SF.setStatus((err && err.message) || t('c.readErr'), 'error');
    }
  }

  function aoa() { return state.sheets[state.sheetIdx].aoa; }

  function fillKeyCols() {
    var a = aoa();
    var cols = SF.aoaWidth(a);
    var useHeader = $('use-header').checked;
    var box = $('key-cols');
    box.textContent = '';
    for (var c = 0; c < cols; c++) {
      var lab = document.createElement('label');
      lab.className = 'check';
      var inp = document.createElement('input');
      inp.type = 'checkbox'; inp.checked = true; inp.value = String(c);
      var txt = document.createElement('span');
      txt.textContent = useHeader && a[0] && String(a[0][c] || '').trim() ? String(a[0][c]).trim() : t('dd.colLabel', { n: c + 1, col: SF.colLetter(c) });
      lab.appendChild(inp); lab.appendChild(txt);
      box.appendChild(lab);
    }
  }

  function refresh() {
    if (!state) return;
    var a = aoa();
    var cols = SF.aoaWidth(a);
    SF.infoGrid('info-grid', [
      [t('dd.detected'), state.kind === 'csv' ? 'CSV' : 'Excel (XLSX)'],
      [t('dd.sheet'), state.sheets[state.sheetIdx].name],
      [t('dd.rowsCols'), SF.fmtNum(a.length) + ' × ' + SF.fmtNum(cols)],
      [t('dd.dataRows'), t('dd.rowsN', { n: SF.fmtNum(Math.max(0, a.length - ($('use-header').checked ? 1 : 0))) })]
    ]);
    SF.renderGrid($('preview'), a, { header: $('use-header').checked, maxRows: 60 });
    $('preview-cap').textContent = t('dd.previewCap', { rows: SF.fmtNum(a.length), cols: SF.fmtNum(cols) });
    fillKeyCols();
  }

  function isBlank(row) {
    for (var i = 0; i < row.length; i++) if (String(row[i]).trim() !== '') return false;
    return true;
  }

  SF.on('use-header', 'change', function () { if (state) refresh(); });
  SF.on('sheet-select', 'change', function () {
    if (!state) return;
    state.sheetIdx = Number($('sheet-select').value) || 0;
    refresh();
  });

  SF.on('run-btn', 'click', function () {
    if (!state) return;
    try {
      var src = aoa();
      var cols = SF.aoaWidth(src);
      var useHeader = $('use-header').checked;
      var doTrim = $('trim').checked;
      var ignoreCase = $('ignore-case').checked;
      var rmEmptyRows = $('remove-empty-rows').checked;
      var rmEmptyCols = $('remove-empty-cols').checked;
      var keepLast = $('keep').value === 'last';

      var header = null;
      var rowsIn = [];
      var i;
      for (i = 0; i < src.length; i++) {
        var r = [];
        for (var j = 0; j < cols; j++) r.push(src[i][j] == null ? '' : String(src[i][j]));
        if (useHeader && i === 0) { header = r; continue; }
        rowsIn.push(r);
      }
      var originalRows = rowsIn.length;
      var trimmed = 0;
      if (doTrim) {
        var clean = function (val) {
          var tv = String(val).replace(/^[\s\uFEFF\u00A0]+|[\s\uFEFF\u00A0]+$/g, '');
          if (tv !== val) trimmed++;
          return tv;
        };
        rowsIn = rowsIn.map(function (row) { return row.map(clean); });
        if (header) header = header.map(function (v) { return String(v).replace(/^[\s\uFEFF\u00A0]+|[\s\uFEFF\u00A0]+$/g, ''); });
      }

      var removedEmptyRows = 0;
      if (rmEmptyRows) {
        rowsIn = rowsIn.filter(function (row) {
          if (isBlank(row)) { removedEmptyRows++; return false; }
          return true;
        });
      }

      /* 중복 기준 열 */
      var keyCols = [];
      if ($('key-mode').value === 'cols') {
        Array.prototype.slice.call(document.querySelectorAll('#key-cols input[type=checkbox]')).forEach(function (cb) {
          if (cb.checked) keyCols.push(Number(cb.value));
        });
        if (!keyCols.length) { SF.setStatus(t('dd.noKeyCols'), 'error'); return; }
      } else {
        for (i = 0; i < cols; i++) keyCols.push(i);
      }
      function keyOf(row) {
        var parts = [];
        for (var k = 0; k < keyCols.length; k++) {
          var v = row[keyCols[k]] == null ? '' : String(row[keyCols[k]]);
          parts.push(ignoreCase ? v.toLowerCase() : v);
        }
        return parts.join('\u0001');
      }

      var removedDup = 0;
      var kept;
      if (!keepLast) {
        var seen = {};
        kept = [];
        rowsIn.forEach(function (row) {
          var k = keyOf(row);
          if (seen[k]) { removedDup++; return; }
          seen[k] = true;
          kept.push(row);
        });
      } else {
        var seen2 = {}, keepFlags = new Array(rowsIn.length);
        for (i = rowsIn.length - 1; i >= 0; i--) {
          var k2 = keyOf(rowsIn[i]);
          if (seen2[k2]) { removedDup++; keepFlags[i] = false; }
          else { seen2[k2] = true; keepFlags[i] = true; }
        }
        kept = rowsIn.filter(function (row, idx) { return keepFlags[idx]; });
      }

      /* 빈 열 제거 */
      var removedEmptyCols = 0;
      var dropCols = {};
      if (rmEmptyCols) {
        for (var c = 0; c < cols; c++) {
          var empty = true;
          if (header && String(header[c] || '').trim() !== '') empty = false;
          if (empty) {
            for (var r2 = 0; r2 < kept.length; r2++) {
              if (String(kept[r2][c] == null ? '' : kept[r2][c]).trim() !== '') { empty = false; break; }
            }
          }
          if (empty) { dropCols[c] = true; removedEmptyCols++; }
        }
      }
      var out = [];
      var keepCols = [];
      for (var c2 = 0; c2 < cols; c2++) if (!dropCols[c2]) keepCols.push(c2);
      if (header) out.push(keepCols.map(function (c) { return header[c]; }));
      kept.forEach(function (row) { out.push(keepCols.map(function (c) { return row[c]; })); });
      if (!out.length) out.push(['']);

      var fmt = $('out-format').value;
      var base = SF.sanitizeFileName(SF.baseName(state.name), 'sheet');
      var bytes, outName, mime;
      if (fmt === 'csv') {
        var safe = $('csv-safe') && $('csv-safe').checked;
        bytes = SF.csvBytes(out, { delimiter: ',', bom: true, safeFormula: safe });
        outName = base + '_cleaned.csv'; mime = 'text/csv';
      } else {
        bytes = SF.xlsxBytes([{ name: 'cleaned', aoa: out }]);
        outName = base + '_cleaned.xlsx'; mime = 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet';
      }

      var resultRows = kept.length;
      $('result-preview').hidden = false;
      SF.renderGrid($('result-preview'), out, { header: !!header, maxRows: 60 });
      $('result-cap').textContent = t('dd.resultCap', { rows: SF.fmtNum(out.length - (header ? 1 : 0)), cols: SF.fmtNum(SF.aoaWidth(out)) });
      SF.setResult({
        bytes: bytes, name: outName, mime: mime,
        sub: fmt === 'csv' ? t('dd.subCsv', { size: SF.fmtBytes(bytes.length) }) : t('dd.subXlsx', { size: SF.fmtBytes(bytes.length) }),
        stats: [
          [t('dd.statOrig'), SF.fmtNum(originalRows)],
          [t('dd.statResult'), SF.fmtNum(resultRows)],
          [t('dd.statDup'), SF.fmtNum(removedDup)],
          [t('dd.statEmptyRow'), SF.fmtNum(removedEmptyRows)],
          [t('dd.statEmptyCol'), SF.fmtNum(removedEmptyCols)],
          [t('dd.statTrimmed'), SF.fmtNum(trimmed)]
        ],
        note: t('dd.noteKey', {
          key: $('key-mode').value === 'cols' ? t('dd.keyColsN', { n: keyCols.length }) : t('dd.keyAll'),
          keep: keepLast ? t('dd.keepLast') : t('dd.keepFirst')
        })
      });
      SF.download(bytes, outName, mime);
      SF.setStatus(t('dd.done', { dup: SF.fmtNum(removedDup), empty: SF.fmtNum(removedEmptyRows) }), 'ok');
    } catch (err) {
      SF.setStatus(t('dd.fail', { msg: err.message || err }), 'error');
    }
  });

  $('editor-panel').hidden = true;
  $('result-panel').hidden = true;
  $('run-btn').disabled = true;
})();
