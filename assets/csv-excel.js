/* SheetFeather — CSV ↔ Excel(XLSX) 변환 */
(function () {
  'use strict';
  var $ = SF.$;
  var state = null;

  SF.bindDrop($('drop'), $('file-input'), function (files) { loadFile(files[0]); }, { multiple: false });
  SF.bindRedownload();

  function loadFile(file) {
    if (!file) return;
    SF.setStatus('파일을 읽는 중…', 'busy');
    SF.readTable(file, { delimiter: $('delim').value, encoding: $('src-encoding').value })
      .then(function (res) {
        res.file = file;
        apply(res);
        SF.setStatus('파일을 읽었습니다. 설정을 확인하고 변환하세요.', 'ok');
      })
      .catch(function (err) {
        SF.setStatus(err && err.message ? err.message : '파일을 읽지 못했습니다.', 'error');
      });
  }

  function reparse() {
    if (!state || state.kind !== 'csv' || !state.file) return;
    SF.readTable(state.file, { delimiter: $('delim').value, encoding: $('src-encoding').value })
      .then(function (res) {
        res.file = state.file;
        apply(res);
      })
      .catch(function (err) { SF.setStatus(err.message || 'CSV를 다시 읽지 못했습니다.', 'error'); });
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
    $('dir-summary').innerHTML = isCsv
      ? '변환 방향 <b>CSV → Excel (XLSX)</b>'
      : '변환 방향 <b>Excel (XLSX) → CSV</b>';
    $('format-note').textContent = isCsv
      ? 'CSV를 시트 1개짜리 .xlsx 파일로 저장합니다. 시트 이름은 왼쪽에서 바꿀 수 있습니다.'
      : '선택한 시트를 CSV로 저장합니다. 구분자를 "자동"으로 두면 쉼표(,)로 저장합니다.';

    $('editor-panel').hidden = false;
    $('result-panel').hidden = true;
    $('file-name').textContent = res.name;
    $('file-meta').textContent = (isCsv ? 'CSV 파일' : 'Excel 파일') + ' · 시트 ' + res.sheets.length + '개';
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
      var confTxt = { high: '높음', medium: '보통', low: '낮음(다른 인코딩을 직접 골라 보세요)', manual: '직접 선택' }[conf] || '';
      items = [
        ['감지 형식', 'CSV'],
        ['인코딩', SF.encLabel(state.encoding) + (confTxt ? ' · ' + confTxt : '')],
        ['구분자', SF.delimLabel(state.delimiter)],
        ['행 × 열', SF.fmtNum(aoa.length) + ' × ' + SF.fmtNum(cols)]
      ];
      $('preview-cap').textContent = '앞 100행 미리보기 · 전체 ' + SF.fmtNum(aoa.length) + '행 × ' + SF.fmtNum(cols) + '열';
      SF.renderGrid($('preview'), aoa, { header: false, maxRows: 100 });
    } else {
      items = [
        ['감지 형식', 'Excel (XLSX)'],
        ['시트', state.sheets.length + '개'],
        ['현재 시트', sh.name],
        ['행 × 열', SF.fmtNum(aoa.length) + ' × ' + SF.fmtNum(cols)]
      ];
      $('preview-cap').textContent = '"' + sh.name + '" 시트 앞 100행 · 전체 ' + SF.fmtNum(aoa.length) + '행 × ' + SF.fmtNum(cols) + '열';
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
        var bytes = SF.xlsxBytes([{ name: sheetName, aoa: aoa }]);
        var outName = SF.sanitizeFileName(SF.baseName(state.name), 'sheet') + '.xlsx';
        SF.setResult({
          bytes: bytes, name: outName, mime: 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
          sub: 'Excel 통합 문서 (.xlsx) · ' + SF.fmtBytes(bytes.length),
          stats: [['시트', 1], ['행', SF.fmtNum(aoa.length)], ['열', SF.fmtNum(SF.aoaWidth(aoa))], ['인코딩', 'UTF-8 (xlsx 내부)']],
          note: '시트 이름: ' + sheetName
        });
        SF.download(bytes, outName, 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet');
        SF.setStatus('CSV를 Excel 파일로 변환했습니다.', 'ok');
      } else {
        var sh = state.sheets[state.sheetIdx];
        var delim = $('delim').value;
        if (!delim || delim === 'auto') delim = ',';
        var bom = $('csv-bom').checked;
        var out = SF.csvBytes(sh.aoa, { delimiter: delim, bom: bom });
        var csvName = SF.sanitizeFileName(SF.baseName(state.name), 'book') + (state.sheets.length > 1 ? '_' + SF.sanitizeFileName(sh.name, 'sheet') : '') + '.csv';
        SF.setResult({
          bytes: out, name: csvName, mime: 'text/csv',
          sub: 'CSV · ' + SF.fmtBytes(out.length) + (bom ? ' · UTF-8 BOM' : ' · UTF-8'),
          stats: [['시트', sh.name], ['행', SF.fmtNum(sh.aoa.length)], ['열', SF.fmtNum(SF.aoaWidth(sh.aoa))], ['구분자', SF.delimLabel(delim)]],
          note: bom ? 'BOM을 포함해 한글 Excel에서도 깨지지 않습니다.' : 'BOM 없음 · 다른 프로그램에서 쓸 때 적합합니다.'
        });
        SF.download(out, csvName, 'text/csv');
        SF.setStatus('Excel 시트를 CSV로 변환했습니다.', 'ok');
      }
    } catch (err) {
      SF.setStatus('변환 중 문제가 생겼습니다: ' + (err.message || err), 'error');
    }
  });

  window.__sfCsvExcel = { loadFile: loadFile };
})();
