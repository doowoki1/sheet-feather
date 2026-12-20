/* SheetFeather — Excel/CSV → JSON · Markdown · HTML Table · SQL INSERT 변환 */
(function () {
  'use strict';
  var $ = SF.$;
  var t = SF.t;
  var state = null;
  var fmt = 'json';

  SF.bindDrop($('drop'), $('file-input'), function (files) { loadFile(files[0]); }, { multiple: false });
  SF.bindRedownload();
  SF.bindPasteAndSample('basic', loadText);

  SF.on('fmt-json', 'click', function () { setFmt('json'); });
  SF.on('fmt-md', 'click', function () { setFmt('md'); });
  SF.on('fmt-html', 'click', function () { setFmt('html'); });
  SF.on('fmt-sql', 'click', function () { setFmt('sql'); });

  function setFmt(f) {
    fmt = f;
    SF.setChips(['fmt-json', 'fmt-md', 'fmt-html', 'fmt-sql'], 'fmt-' + f);
    $('json-opts').hidden = f !== 'json';
    $('sql-opts').hidden = f !== 'sql';
    $('format-note').textContent = {
      json: t('jm.noteJson'), md: t('jm.noteMd'), html: t('jm.noteHtml'), sql: t('jm.noteSql')
    }[f];
  }

  function applyState(res) {
    state = res;
    state.sheetIdx = 0;
    $('editor-panel').hidden = false;
    $('result-panel').hidden = true;
    $('file-name').textContent = res.name;
    $('file-meta').textContent = (res.kind === 'csv' ? t('c.fileCsv') : t('c.fileXlsx')) + ' · ' + t('c.sheetsN', { n: res.sheets.length });
    $('editor-meta').textContent = res.kind === 'csv' ? t('jm.csvInput') : t('jm.xlsxInput');
    var sel = $('sheet-select');
    sel.textContent = '';
    res.sheets.forEach(function (sh, i) {
      var o = document.createElement('option');
      o.value = String(i); o.textContent = sh.name;
      sel.appendChild(o);
    });
    sel.value = '0';
    $('sheet-field').hidden = res.kind !== 'xlsx';
    renderPreview();
    $('run-btn').disabled = false;
  }

  function loadFile(file) {
    if (!file) return;
    SF.setStatus(t('jm.reading'), 'busy');
    SF.readTable(file, {})
      .then(function (res) {
        res.file = file;
        applyState(res);
        SF.setStatus(t('jm.readOk'), 'ok');
      })
      .catch(function (err) {
        SF.setStatus(err.message || t('c.readErr'), 'error');
      });
  }

  function loadText(text, name) {
    try {
      applyState(SF.tableFromText(text, name));
      SF.setStatus(t('jm.readOk'), 'ok');
    } catch (err) {
      SF.setStatus((err && err.message) || t('c.readErr'), 'error');
    }
  }

  function currentAoa() {
    return state.sheets[state.sheetIdx].aoa;
  }

  function renderPreview() {
    if (!state) return;
    var aoa = currentAoa();
    var cols = SF.aoaWidth(aoa);
    var useHeader = $('use-header').checked;
    SF.renderGrid($('preview'), aoa, { header: useHeader, maxRows: 100 });
    $('preview-cap').textContent = useHeader
      ? t('jm.previewCapHdr', { rows: SF.fmtNum(aoa.length), cols: SF.fmtNum(cols) })
      : t('jm.previewCap', { rows: SF.fmtNum(aoa.length), cols: SF.fmtNum(cols) });
    SF.infoGrid('info-grid', [
      [t('jm.detected'), state.kind === 'csv' ? 'CSV' : 'Excel (XLSX)'],
      [t('jm.rowsCols'), SF.fmtNum(aoa.length) + ' × ' + SF.fmtNum(cols)],
      [t('jm.sheet'), state.sheets[state.sheetIdx].name]
    ]);
  }

  function headerNames(row, cols) {
    var used = {}, names = [];
    for (var i = 0; i < cols; i++) {
      var raw = row && row[i] != null ? String(row[i]).trim() : '';
      var base = raw || t('c.colN', { n: i + 1 });
      var name = base, n = 2;
      while (used[name]) { name = base + '_' + n; n++; }
      used[name] = true;
      names.push(name);
    }
    return names;
  }

  function isBlankRow(row) {
    for (var i = 0; i < row.length; i++) if (String(row[i]).trim() !== '') return false;
    return true;
  }

  function toJSON(aoa, useHeader) {
    var cols = SF.aoaWidth(aoa);
    var out = [];
    var pretty = $('pretty').checked;
    var jsonl = $('jsonl').checked;
    if (useHeader) {
      var names = headerNames(aoa[0], cols);
      for (var r = 1; r < aoa.length; r++) {
        if (isBlankRow(aoa[r])) continue;
        var obj = {};
        for (var c = 0; c < cols; c++) obj[names[c]] = aoa[r][c] == null ? '' : String(aoa[r][c]);
        out.push(obj);
      }
    } else {
      for (var k = 0; k < aoa.length; k++) {
        if (isBlankRow(aoa[k])) continue;
        var arr = [];
        for (var j = 0; j < cols; j++) arr.push(aoa[k][j] == null ? '' : String(aoa[k][j]));
        out.push(arr);
      }
    }
    if (jsonl && useHeader) return out.map(function (o) { return JSON.stringify(o); }).join('\n') + (out.length ? '\n' : '');
    return (pretty ? JSON.stringify(out, null, 2) : JSON.stringify(out)) + '\n';
  }

  function mdCell(v) {
    return String(v == null ? '' : v).replace(/\\/g, '\\\\').replace(/\|/g, '\\|').replace(/\r?\n|\r/g, '<br>').replace(/\s+$/, '');
  }

  function toMarkdown(aoa, useHeader) {
    var cols = SF.aoaWidth(aoa);
    if (!aoa.length) return '';
    var lines = [];
    var start = 0, labels;
    if (useHeader) {
      labels = [];
      for (var i = 0; i < cols; i++) labels.push(mdCell(aoa[0][i] && String(aoa[0][i]).trim() ? aoa[0][i] : t('c.colN', { n: i + 1 })));
      start = 1;
    } else {
      labels = [];
      for (var k = 0; k < cols; k++) labels.push(t('c.colN', { n: k + 1 }));
    }
    lines.push('| ' + labels.join(' | ') + ' |');
    lines.push('| ' + labels.map(function () { return '---'; }).join(' | ') + ' |');
    for (var r = start; r < aoa.length; r++) {
      if (isBlankRow(aoa[r])) continue;
      var cells = [];
      for (var c = 0; c < cols; c++) cells.push(mdCell(aoa[r][c]));
      lines.push('| ' + cells.join(' | ') + ' |');
    }
    return lines.join('\n') + '\n';
  }

  function escHtml(v) {
    return String(v == null ? '' : v)
      .replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;');
  }

  function toHtml(aoa, useHeader) {
    var cols = SF.aoaWidth(aoa);
    if (!aoa.length) return '';
    var lines = ['<table>'];
    var start = 0;
    if (useHeader) {
      var ths = [];
      for (var i = 0; i < cols; i++) {
        var h = aoa[0] && String(aoa[0][i] == null ? '' : aoa[0][i]).trim();
        ths.push('<th>' + escHtml(h || t('c.colN', { n: i + 1 })) + '</th>');
      }
      lines.push('<thead>');
      lines.push('<tr>' + ths.join('') + '</tr>');
      lines.push('</thead>');
      start = 1;
    }
    lines.push('<tbody>');
    for (var r = start; r < aoa.length; r++) {
      if (isBlankRow(aoa[r])) continue;
      var tds = [];
      for (var c = 0; c < cols; c++) tds.push('<td>' + escHtml(aoa[r][c]) + '</td>');
      lines.push('<tr>' + tds.join('') + '</tr>');
    }
    lines.push('</tbody>');
    lines.push('</table>');
    return lines.join('\n') + '\n';
  }

  function sqlIdent(name) { return '"' + String(name == null ? '' : name).replace(/"/g, '""') + '"'; }
  function sqlStr(v) { return "'" + String(v == null ? '' : v).replace(/'/g, "''") + "'"; }

  function toSql(aoa, useHeader, tableName) {
    var cols = SF.aoaWidth(aoa);
    if (!aoa.length) return '';
    var names = [];
    if (useHeader) {
      for (var i = 0; i < cols; i++) {
        var h = aoa[0] && String(aoa[0][i] == null ? '' : aoa[0][i]).trim();
        names.push(h || t('c.colN', { n: i + 1 }));
      }
    } else {
      for (var k = 0; k < cols; k++) names.push(t('c.colN', { n: k + 1 }));
    }
    var start = useHeader ? 1 : 0;
    var colSql = names.map(sqlIdent).join(', ');
    var tbl = sqlIdent(tableName);
    var lines = [];
    for (var r = start; r < aoa.length; r++) {
      if (isBlankRow(aoa[r])) continue;
      var vals = [];
      for (var c = 0; c < cols; c++) vals.push(sqlStr(aoa[r][c]));
      lines.push('INSERT INTO ' + tbl + ' (' + colSql + ') VALUES (' + vals.join(', ') + ');');
    }
    return lines.join('\n') + (lines.length ? '\n' : '');
  }

  SF.on('use-header', 'change', renderPreview);
  SF.on('sheet-select', 'change', function () {
    if (!state) return;
    state.sheetIdx = Number($('sheet-select').value) || 0;
    renderPreview();
  });

  SF.on('run-btn', 'click', function () {
    if (!state) return;
    try {
      var aoa = currentAoa();
      var useHeader = $('use-header').checked;
      var tableName = ($('sql-table').value || '').trim();
      if (fmt === 'sql' && !tableName) { SF.setStatus(t('jm.sqlEmptyName'), 'error'); return; }
      var text;
      if (fmt === 'json') text = toJSON(aoa, useHeader);
      else if (fmt === 'md') text = toMarkdown(aoa, useHeader);
      else if (fmt === 'html') text = toHtml(aoa, useHeader);
      else text = toSql(aoa, useHeader, tableName);

      var ext = { json: '.json', md: '.md', html: '.html', sql: '.sql' }[fmt];
      var mime = { json: 'application/json', md: 'text/markdown', html: 'text/html', sql: 'application/sql' }[fmt];
      var fmtLabel = fmt === 'json' ? ($('jsonl').checked ? t('jm.fmtJsonl') : t('jm.fmtJson'))
        : fmt === 'md' ? t('jm.fmtMd') : fmt === 'html' ? t('jm.fmtHtml') : t('jm.fmtSql');
      var base = SF.sanitizeFileName(SF.baseName(state.name), 'sheet');
      if (state.sheets.length > 1) base += '_' + SF.sanitizeFileName(state.sheets[state.sheetIdx].name, 'sheet');
      var outName = base + ext;
      var bytes = new TextEncoder().encode(text);
      var shown = text.length > 120000 ? text.slice(0, 120000) + t('jm.truncated') : text;
      var lines = text.split('\n').length - 1;
      $('code-out').textContent = shown;
      $('code-out').hidden = false;
      SF.setResult({
        bytes: bytes, name: outName, mime: mime,
        sub: fmtLabel + ' · ' + SF.fmtBytes(bytes.length) + ' · ' + SF.fmtNum(lines) + t('jm.lines'),
        stats: [[t('jm.statFormat'), fmtLabel], [t('jm.statHeader'), useHeader ? t('jm.yes') : t('jm.no')], [t('jm.statSize'), SF.fmtBytes(bytes.length)]],
        note: t('jm.resultNote')
      });
      SF.download(bytes, outName, mime);
      SF.setStatus(t('jm.done', { fmt: fmtLabel }), 'ok');
    } catch (err) {
      SF.setStatus(t('jm.fail', { msg: err.message || err }), 'error');
    }
  });

  SF.on('copy-btn', 'click', function () {
    var text = $('code-out').textContent || '';
    SF.copyText(text, function (ok) {
      SF.toast(ok ? t('c.copyOk') : t('c.copyFail'), !ok);
    });
  });

  setFmt('json');
})();
