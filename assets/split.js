/* SheetFeather — Excel/CSV 파일 쪼개기 (N행 단위 / 컬럼 값 기준 → ZIP) */
(function () {
  'use strict';
  var $ = SF.$;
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
    $('format-note').textContent = m === 'rows'
      ? '한 파일에 들어갈 행 수를 정하면 그 단위로 잘라 여러 파일로 나눕니다.'
      : '선택한 컬럼의 값이 같은 행끼리 모아 값 이름의 파일로 나눕니다. (예: 부서별 · 지역별)';
    updateSummary();
  }

  function loadFile(file) {
    if (!file) return;
    SF.setStatus('파일을 읽는 중…', 'busy');
    SF.readTable(file, {}).then(function (res) {
      state = res;
      state.sheetIdx = 0;
      $('editor-panel').hidden = false;
      $('result-panel').hidden = true;
      $('file-name').textContent = res.name;
      $('file-meta').textContent = (res.kind === 'csv' ? 'CSV 파일' : 'Excel 파일') + ' · 시트 ' + res.sheets.length + '개';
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
      SF.setStatus('파일을 읽었습니다. 분할 방식을 골라 주세요.', 'ok');
    }).catch(function (err) {
      SF.setStatus(err.message || '파일을 읽지 못했습니다.', 'error');
    });
  }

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
      ['감지 형식', state.kind === 'csv' ? 'CSV' : 'Excel (XLSX)'],
      ['시트', state.sheets[state.sheetIdx].name],
      ['행 × 열', SF.fmtNum(a.length) + ' × ' + SF.fmtNum(cols)],
      ['헤더', $('keep-header').checked ? '첫 줄 사용' : '사용 안 함']
    ]);
    SF.renderGrid($('preview'), a, { header: $('keep-header').checked, maxRows: 60 });
    $('preview-cap').textContent = '앞 60행 미리보기 · 전체 ' + SF.fmtNum(a.length) + '행 × ' + SF.fmtNum(cols) + '열';

    var sel = $('split-col');
    var prev = sel.value;
    sel.textContent = '';
    for (var c = 0; c < cols; c++) {
      var o = document.createElement('option');
      o.value = String(c);
      var label = headerRow() && headerRow()[c] ? String(headerRow()[c]).trim() : ('열 ' + (c + 1) + ' (' + SF.colLetter(c) + ')');
      o.textContent = label + ' · ' + SF.colLetter(c) + '열';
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
      $('rows-summary').innerHTML = '데이터 <b>' + SF.fmtNum(d.length) + '행</b> → <b>' + SF.fmtNum(parts) + '개</b> 파일';
    } else {
      var ci = Number($('split-col').value) || 0;
      var seen = {};
      var n = 0;
      for (var i = 0; i < d.length; i++) {
        var v = String(d[i][ci] == null ? '' : d[i][ci]).trim() || '(빈값)';
        if (!seen[v]) { seen[v] = true; n++; }
      }
      $('rows-summary').innerHTML = '컬럼 값 종류 <b>' + SF.fmtNum(n) + '개</b> → 파일 <b>' + SF.fmtNum(n) + '개</b>';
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
    return SF.csvBytes(sheet, { delimiter: ',', bom: true });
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
      if (!data.length) { SF.setStatus('쪼갤 데이터 행이 없습니다.', 'error'); return; }
      var kind = outKind();
      var ext = kind === 'xlsx' ? '.xlsx' : '.csv';
      var base = SF.sanitizeFileName(SF.baseName(state.name), 'sheet');
      var parts = [];

      if (mode === 'rows') {
        var per = Math.floor(Number($('rows-per').value));
        if (!per || per < 1) { SF.setStatus('한 파일당 행 수를 1 이상으로 입력하세요.', 'error'); return; }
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
        if (ci >= width) { SF.setStatus('분할 기준 컬럼을 찾지 못했습니다.', 'error'); return; }
        var groups = [], gIndex = {};
        for (var r = 0; r < data.length; r++) {
          var raw = String(data[r][ci] == null ? '' : data[r][ci]).trim();
          var label = raw || '(빈값)';
          if (!gIndex[label]) { gIndex[label] = { label: label, rows: [] }; groups.push(gIndex[label]); }
          gIndex[label].rows.push(data[r]);
        }
        if (groups.length > 400) {
          SF.setStatus('컬럼 값 종류가 ' + SF.fmtNum(groups.length) + '개라 파일이 너무 많아집니다(최대 400개). 기준 컬럼을 바꿔 주세요.', 'error');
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
        var s = document.createElement('span'); s.textContent = SF.fmtNum(p.rows.length) + '행';
        it.appendChild(b); it.appendChild(s);
        list.appendChild(it);
      });

      SF.setResult({
        bytes: zip, name: zipName, mime: 'application/zip',
        sub: 'ZIP · 파일 ' + parts.length + '개 · ' + SF.fmtBytes(zip.length),
        stats: [['생성 파일', parts.length + '개'], ['데이터 행', SF.fmtNum(data.length)], ['형식', kind === 'xlsx' ? 'XLSX' : 'CSV (UTF-8 BOM)'], ['ZIP 크기', SF.fmtBytes(zip.length)]],
        note: 'ZIP 안에 ' + parts.length + '개 파일이 들어 있습니다. ZIP을 풀면 각 파일을 바로 열 수 있습니다.'
      });
      SF.download(zip, zipName, 'application/zip');
      SF.setStatus(parts.length + '개 파일로 쪼개 ZIP으로 내려받았습니다.', 'ok');
    } catch (err) {
      SF.setStatus('분할 중 문제가 생겼습니다: ' + (err.message || err), 'error');
    }
  });

  setMode('rows');
  $('rows-per').value = $('rows-per').value || '1000';
  $('editor-panel').hidden = true;
  $('run-btn').disabled = true;
})();
