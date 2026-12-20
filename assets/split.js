/* SheetFeather — Excel/CSV 파일 쪼개기 (N행 단위 / 컬럼 값 기준 → ZIP) */
(function () {
  'use strict';
  var $ = SF.$;
  var t = SF.t;
  var state = null;
  var mode = 'rows';

  SF.bindDrop($('drop'), $('file-input'), function (files) { loadFile(files[0]); }, { multiple: false });
  SF.bindRedownload();

  SF.on('mode-rows', 'click', function () { setMode('rows'); });
  SF.on('mode-col', 'click', function () { setMode('col'); });

  function setMode(m) {
    mode = m;
    SF.setChips(['mode-rows', 'mode-col'], m === 'rows' ? 'mode-rows' : 'mode-col');
    $('rows-opts').hidden = m !== 'rows';
    $('col-opts').hidden = m !== 'col';
    $('format-note').textContent = m === 'rows' ? t('sp.noteRows') : t('sp.noteCol');
    updateSummary();
  }

  function loadFile(file) {
    if (!file) return;
    SF.setStatus(t('sp.reading'), 'busy');
    SF.readTable(file, {}).then(function (res) {
      applyRes(res);
      SF.setStatus(t('sp.readOk'), 'ok');
    }).catch(function (err) {
      SF.setStatus(err.message || t('c.readErr'), 'error');
    });
  }

  function applyRes(res) {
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

  /* 샘플: 팀별로 나누기 좋은 표를 불러온다 */
  SF.on('sample-btn', 'click', function () {
    try {
      applyRes(SF.tableFromText(SF.sample('split'), t('sp.sampleName') + '.csv'));
      SF.setStatus(t('sp.sampleOk'), 'ok');
    } catch (err) {
      SF.setStatus((err && err.message) || t('c.readErr'), 'error');
    }
  });

  function aoa() { return state.sheets[state.sheetIdx].aoa; }

  function headerRow() {
    var a = aoa();
    return $('keep-header').checked ? a[0] : null;
  }

  function dataRows() {
    var a = aoa();
    return $('keep-header').checked ? a.slice(1) : a;
  }

  function refresh() {
    if (!state) return;
    var a = aoa();
    var cols = SF.aoaWidth(a);
    SF.infoGrid('info-grid', [
      [t('sp.detected'), state.kind === 'csv' ? 'CSV' : 'Excel (XLSX)'],
      [t('sp.sheet'), state.sheets[state.sheetIdx].name],
      [t('sp.rowsCols'), SF.fmtNum(a.length) + ' × ' + SF.fmtNum(cols)],
      [t('sp.header'), $('keep-header').checked ? t('sp.useFirst') : t('sp.notUsed')]
    ]);
    SF.renderGrid($('preview'), a, { header: $('keep-header').checked, maxRows: 60 });
    $('preview-cap').textContent = t('sp.previewCap', { rows: SF.fmtNum(a.length), cols: SF.fmtNum(cols) });

    var sel = $('split-col');
    var prev = sel.value;
    sel.textContent = '';
    for (var c = 0; c < cols; c++) {
      var o = document.createElement('option');
      o.value = String(c);
      var label = headerRow() && headerRow()[c] ? String(headerRow()[c]).trim() : t('c.colN', { n: c + 1 });
      o.textContent = label + ' · ' + t('sp.colSuffix', { col: SF.colLetter(c) });
      sel.appendChild(o);
    }
    if (prev && Number(prev) < cols) sel.value = prev;
    updateSummary();
  }

  function updateSummary() {
    if (!state) return;
    var d = dataRows();
    if (mode === 'rows') {
      var per = Math.max(1, Math.floor(Number($('rows-per').value) || 1));
      var parts = Math.max(1, Math.ceil(d.length / per));
      $('rows-summary').innerHTML = t('sp.summaryRows', { rows: SF.fmtNum(d.length), parts: SF.fmtNum(parts) });
    } else {
      var ci = Number($('split-col').value) || 0;
      var seen = {};
      var n = 0;
      for (var i = 0; i < d.length; i++) {
        var v = String(d[i][ci] == null ? '' : d[i][ci]).trim() || t('sp.blankVal');
        if (!seen[v]) { seen[v] = true; n++; }
      }
      $('rows-summary').innerHTML = t('sp.summaryCols', { n: SF.fmtNum(n) });
    }
  }

  SF.on('rows-per', 'input', updateSummary);
  SF.on('split-col', 'change', updateSummary);
  SF.on('keep-header', 'change', function () { if (state) refresh(); });
  SF.on('sheet-select', 'change', function () {
    if (!state) return;
    state.sheetIdx = Number($('sheet-select').value) || 0;
    refresh();
  });

  function outKind() {
    var v = $('out-format').value;
    if (v === 'xlsx' || v === 'csv') return v;
    return state.kind === 'xlsx' ? 'xlsx' : 'csv';
  }

  function partBytes(rows, header, kind) {
    var sheet = header ? [header].concat(rows) : rows;
    if (kind === 'xlsx') return SF.xlsxBytes([{ name: 'Sheet1', aoa: sheet }]);
    return SF.csvBytes(sheet, { delimiter: ',', bom: true, safeFormula: $('csv-safe') && $('csv-safe').checked });
  }

  function uniqueName(base, used) {
    var n = base, i = 2;
    while (used[n.toLowerCase()]) { n = base + '_' + i; i++; }
    used[n.toLowerCase()] = true;
    return n;
  }

  SF.on('run-btn', 'click', function () {
    if (!state) return;
    try {
      var a = aoa();
      var width = SF.aoaWidth(a);
      var header = $('keep-header').checked ? a[0] : null;
      var data = $('keep-header').checked ? a.slice(1) : a;
      if (!data.length) { SF.setStatus(t('sp.noData'), 'error'); return; }
      var kind = outKind();
      var ext = kind === 'xlsx' ? '.xlsx' : '.csv';
      var base = SF.sanitizeFileName(SF.baseName(state.name), 'sheet');
      var parts = [];

      if (mode === 'rows') {
        var per = Math.floor(Number($('rows-per').value));
        if (!per || per < 1) { SF.setStatus(t('sp.badRowsPer'), 'error'); return; }
        var total = Math.ceil(data.length / per);
        var pad = Math.max(2, String(total).length);
        for (var i = 0; i < total; i++) {
          var chunk = data.slice(i * per, (i + 1) * per);
          var nn = String(i + 1);
          while (nn.length < pad) nn = '0' + nn;
          parts.push({ name: base + '_part' + nn + ext, rows: chunk });
        }
      } else {
        var ci = Number($('split-col').value) || 0;
        if (ci >= width) { SF.setStatus(t('sp.noKeyCol'), 'error'); return; }
        var groups = [], gIndex = {};
        for (var r = 0; r < data.length; r++) {
          var raw = String(data[r][ci] == null ? '' : data[r][ci]).trim();
          var label = raw || t('sp.blankVal');
          if (!gIndex[label]) { gIndex[label] = { label: label, rows: [] }; groups.push(gIndex[label]); }
          gIndex[label].rows.push(data[r]);
        }
        if (groups.length > 400) {
          SF.setStatus(t('sp.tooMany', { n: SF.fmtNum(groups.length) }), 'error');
          return;
        }
        var used = {};
        groups.forEach(function (g) {
          var safe = SF.sanitizeFileName(g.label, 'value');
          safe = uniqueName(safe, used);
          parts.push({ name: base + '_' + safe + ext, rows: g.rows });
        });
      }

      var entries = parts.map(function (p) {
        return { name: p.name, data: partBytes(p.rows, header, kind) };
      });
      var zip = SF.zip(entries);
      var zipName = base + '_split.zip';

      var list = $('file-summary');
      list.textContent = '';
      parts.forEach(function (p) {
        var it = document.createElement('div');
        it.className = 'file-chip-item';
        var b = document.createElement('b'); b.textContent = p.name;
        var s = document.createElement('span'); s.textContent = t('sp.rowsSuffix', { n: SF.fmtNum(p.rows.length) });
        it.appendChild(b); it.appendChild(s);
        list.appendChild(it);
      });

      SF.setResult({
        bytes: zip, name: zipName, mime: 'application/zip',
        sub: t('sp.subZip', { n: parts.length, size: SF.fmtBytes(zip.length) }),
        stats: [
          [t('sp.statFiles'), t('sp.filesCount', { n: parts.length })],
          [t('sp.statRows'), SF.fmtNum(data.length)],
          [t('sp.statFormat'), kind === 'xlsx' ? 'XLSX' : 'CSV (UTF-8 BOM)'],
          [t('sp.statSize'), SF.fmtBytes(zip.length)]
        ],
        note: t('sp.note', { n: parts.length })
      });
      SF.download(zip, zipName, 'application/zip');
      SF.setStatus(t('sp.done', { n: parts.length }), 'ok');
    } catch (err) {
      SF.setStatus(t('sp.fail', { msg: err.message || err }), 'error');
    }
  });

  setMode('rows');
  $('rows-per').value = $('rows-per').value || '1000';
  $('editor-panel').hidden = true;
  $('run-btn').disabled = true;
})();
