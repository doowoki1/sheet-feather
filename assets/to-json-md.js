/* SheetFeather — Excel/CSV → JSON · Markdown 표 변환 */
(function () {
  'use strict';
  var $ = SF.$;
  var state = null;
  var fmt = 'json';

  SF.bindDrop($('drop'), $('file-input'), function (files) { loadFile(files[0]); }, { multiple: false });
  SF.bindRedownload();

  SF.on('fmt-json', 'click', function () { setFmt('json'); });
  SF.on('fmt-md', 'click', function () { setFmt('md'); });

  function setFmt(f) {
    fmt = f;
    SF.setChips(['fmt-json', 'fmt-md'], f === 'json' ? 'fmt-json' : 'fmt-md');
    $('json-opts').hidden = f !== 'json';
    $('format-note').textContent = f === 'json'
      ? '헤더가 있으면 컬럼 이름을 키로 쓰는 JSON 객체 배열로, 없으면 배열의 배열로 저장합니다.'
      : '헤더가 있으면 첫 줄을 표 머리글로 쓰는 Markdown 표를 만듭니다.';
  }

  function loadFile(file) {
    if (!file) return;
    SF.setStatus('파일을 읽는 중…', 'busy');
    SF.readTable(file, {})
      .then(function (res) {
        state = res;
        state.sheetIdx = 0;
        $('editor-panel').hidden = false;
        $('result-panel').hidden = true;
        $('file-name').textContent = res.name;
        $('file-meta').textContent = (res.kind === 'csv' ? 'CSV 파일' : 'Excel 파일') + ' · 시트 ' + res.sheets.length + '개';
        $('editor-meta').textContent = res.kind === 'csv' ? 'CSV 입력' : 'XLSX 입력';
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
        SF.setStatus('파일을 읽었습니다. 형식을 고르고 변환하세요.', 'ok');
      })
      .catch(function (err) {
        SF.setStatus(err.message || '파일을 읽지 못했습니다.', 'error');
      });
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
    $('preview-cap').textContent = '앞 100행 미리보기 · 전체 ' + SF.fmtNum(aoa.length) + '행 × ' + SF.fmtNum(cols) + '열' + (useHeader ? ' · 첫 줄을 헤더로 표시' : '');
    SF.infoGrid('info-grid', [
      ['감지 형식', state.kind === 'csv' ? 'CSV' : 'Excel (XLSX)'],
      ['행 × 열', SF.fmtNum(aoa.length) + ' × ' + SF.fmtNum(cols)],
      ['시트', state.sheets[state.sheetIdx].name]
    ]);
  }

  function headerNames(row, cols) {
    var used = {}, names = [];
    for (var i = 0; i < cols; i++) {
      var raw = row && row[i] != null ? String(row[i]).trim() : '';
      var base = raw || ('열 ' + (i + 1));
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
      for (var i = 0; i < cols; i++) labels.push(mdCell(aoa[0][i] && String(aoa[0][i]).trim() ? aoa[0][i] : ('열 ' + (i + 1))));
      start = 1;
    } else {
      labels = [];
      for (var k = 0; k < cols; k++) labels.push('열 ' + (k + 1));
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
      var text = fmt === 'json' ? toJSON(aoa, useHeader) : toMarkdown(aoa, useHeader);
      var isJson = fmt === 'json';
      var ext = isJson ? '.json' : '.md';
      var mime = isJson ? 'application/json' : 'text/markdown';
      var base = SF.sanitizeFileName(SF.baseName(state.name), 'sheet');
      if (state.sheets.length > 1) base += '_' + SF.sanitizeFileName(state.sheets[state.sheetIdx].name, 'sheet');
      var outName = base + ext;
      var bytes = new TextEncoder().encode(text);
      var shown = text.length > 120000 ? text.slice(0, 120000) + '\n… (미리보기는 120,000자까지 표시합니다)' : text;
      var lines = text.split('\n').length - 1;
      $('code-out').textContent = shown;
      $('code-out').hidden = false;
      SF.setResult({
        bytes: bytes, name: outName, mime: mime,
        sub: (isJson ? 'JSON' : 'Markdown 표') + ' · ' + SF.fmtBytes(bytes.length) + ' · ' + SF.fmtNum(lines) + '줄',
        stats: [['형식', isJson ? ($('jsonl').checked ? 'JSON Lines' : 'JSON') : 'Markdown 표'], ['헤더 사용', useHeader ? '예' : '아니요'], ['출력 크기', SF.fmtBytes(bytes.length)]],
        note: '복사 버튼으로 클립보드에 복사하거나 파일로 저장할 수 있습니다.'
      });
      SF.download(bytes, outName, mime);
      SF.setStatus((isJson ? 'JSON' : 'Markdown 표') + '로 변환했습니다.', 'ok');
    } catch (err) {
      SF.setStatus('변환 중 문제가 생겼습니다: ' + (err.message || err), 'error');
    }
  });

  SF.on('copy-btn', 'click', function () {
    var text = $('code-out').textContent || '';
    SF.copyText(text, function (ok) {
      SF.toast(ok ? '클립보드에 복사했습니다.' : '복사하지 못했습니다. 결과를 직접 선택해 복사해 주세요.', !ok);
    });
  });

  setFmt('json');
})();
