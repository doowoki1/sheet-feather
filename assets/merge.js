/* SheetFeather — 여러 Excel/CSV 파일·시트 하나로 합치기 */
(function () {
  'use strict';
  var $ = SF.$;
  var items = [];
  var mode = 'append';
  var uid = 1;

  SF.bindDrop($('drop'), $('file-input'), addFiles, { multiple: true });
  SF.bindRedownload();

  SF.on('mode-append', 'click', function () { setMode('append'); });
  SF.on('mode-sheets', 'click', function () { setMode('sheets'); });

  function setMode(m) {
    mode = m;
    SF.setChips(['mode-append', 'mode-sheets'], m === 'append' ? 'mode-append' : 'mode-sheets');
    $('append-opts').hidden = m !== 'append';
    $('sheets-opts').hidden = m !== 'sheets';
    $('out-format').disabled = m !== 'append';
    if (m !== 'append') $('out-format').value = 'xlsx';
    $('format-note').textContent = m === 'append'
      ? '모든 표를 하나의 시트로 이어 붙입니다. 헤더를 쓰면 컬럼 이름을 기준으로 서로 다른 파일의 열을 맞춥니다.'
      : '각 파일(또는 시트)을 별도의 시트로 넣어 Excel 통합 문서 하나로 묶습니다.';
    refresh();
  }

  function addFiles(files) {
    SF.setStatus(files.length + '개 파일을 읽는 중…', 'busy');
    var chain = Promise.resolve();
    var okCount = 0, errs = [];
    files.forEach(function (file) {
      chain = chain.then(function () {
        return SF.readTable(file, {}).then(function (res) {
          items.push({
            id: uid++, file: file, name: file.name, kind: res.kind, bytes: res.bytes,
            sheets: res.sheets, sheetIdx: 0, allSheets: false
          });
          okCount++;
        }).catch(function (err) {
          errs.push((file.name || '파일') + ': ' + (err.message || '읽기 실패'));
        });
      });
    });
    chain.then(function () {
      if (errs.length) SF.setStatus(errs.join(' / '), 'error');
      else SF.setStatus(okCount + '개 파일을 추가했습니다.', 'ok');
      renderList();
      refresh();
      $('editor-panel').hidden = items.length === 0;
    });
  }

  function renderList() {
    var list = $('file-list');
    list.textContent = '';
    items.forEach(function (it, idx) {
      var row = document.createElement('div');
      row.className = 'row-item';
      var num = document.createElement('span');
      num.className = 'row-idx'; num.textContent = String(idx + 1);
      row.appendChild(num);
      var main = document.createElement('div');
      main.className = 'row-main';
      var nm = document.createElement('div');
      nm.className = 'row-name'; nm.textContent = it.name;
      var aoa = it.sheets[it.sheetIdx].aoa;
      var sub = document.createElement('div');
      sub.className = 'row-sub';
      sub.textContent = (it.kind === 'csv' ? 'CSV' : 'XLSX') + ' · ' + SF.fmtNum(aoa.length) + '행 × ' + SF.fmtNum(SF.aoaWidth(aoa)) + '열 · 시트 ' + it.sheets.length + '개';
      main.appendChild(nm); main.appendChild(sub);
      row.appendChild(main);
      var actions = document.createElement('div');
      actions.className = 'row-actions';
      if (it.kind === 'xlsx' && it.sheets.length > 1) {
        var sel = document.createElement('select');
        sel.className = 'select';
        sel.setAttribute('aria-label', it.name + ' 시트 선택');
        it.sheets.forEach(function (sh, si) {
          var o = document.createElement('option');
          o.value = String(si);
          o.textContent = sh.name + ' (' + SF.fmtNum(sh.aoa.length) + '행)';
          sel.appendChild(o);
        });
        var allOpt = document.createElement('option');
        allOpt.value = 'all'; allOpt.textContent = '모든 시트 포함';
        sel.appendChild(allOpt);
        sel.value = it.allSheets ? 'all' : String(it.sheetIdx);
        sel.addEventListener('change', function () {
          if (sel.value === 'all') it.allSheets = true;
          else { it.allSheets = false; it.sheetIdx = Number(sel.value) || 0; }
          renderList();
          refresh();
        });
        actions.appendChild(sel);
      }
      var up = document.createElement('button');
      up.type = 'button'; up.className = 'icon-btn'; up.textContent = '↑';
      up.setAttribute('aria-label', '위로 이동'); up.disabled = idx === 0;
      up.addEventListener('click', function () { move(idx, -1); });
      var down = document.createElement('button');
      down.type = 'button'; down.className = 'icon-btn'; down.textContent = '↓';
      down.setAttribute('aria-label', '아래로 이동'); down.disabled = idx === items.length - 1;
      down.addEventListener('click', function () { move(idx, 1); });
      var rm = document.createElement('button');
      rm.type = 'button'; rm.className = 'icon-btn'; rm.textContent = '✕';
      rm.setAttribute('aria-label', '목록에서 제거');
      rm.addEventListener('click', function () {
        items.splice(idx, 1);
        renderList(); refresh();
        if (!items.length) { $('editor-panel').hidden = true; $('preview-panel').hidden = true; SF.setStatus('목록이 비었습니다.', ''); }
      });
      actions.appendChild(up); actions.appendChild(down); actions.appendChild(rm);
      row.appendChild(actions);
      list.appendChild(row);
    });
    $('list-total').innerHTML = '파일 <b>' + items.length + '</b>개';
  }

  function move(idx, dir) {
    var t = idx + dir;
    if (t < 0 || t >= items.length) return;
    var tmp = items[idx]; items[idx] = items[t]; items[t] = tmp;
    renderList(); refresh();
  }

  function isBlank(row) {
    for (var i = 0; i < row.length; i++) if (String(row[i]).trim() !== '') return false;
    return true;
  }

  function sources() {
    var out = [];
    items.forEach(function (it) {
      if (it.kind === 'xlsx' && it.allSheets) {
        it.sheets.forEach(function (sh) {
          out.push({ label: it.name + ' › ' + sh.name, name: it.name, sheet: sh.name, aoa: sh.aoa, kind: it.kind });
        });
      } else {
        var sh = it.sheets[it.sheetIdx];
        out.push({ label: sh.name, name: it.name, sheet: sh.name, aoa: sh.aoa, kind: it.kind });
      }
    });
    return out;
  }

  function computeMerge() {
    var srcs = sources();
    if (mode === 'sheets') {
      var used = {};
      var sheets = [];
      var totalRows = 0;
      srcs.forEach(function (s) {
        var base = s.kind === 'csv' ? SF.baseName(s.name) : (SF.baseName(s.name) + ' ' + s.sheet);
        var nm = SF.sanitizeSheetName(base, used);
        sheets.push({ name: nm, aoa: s.aoa });
        totalRows += s.aoa.length;
      });
      return { sheets: sheets, stats: { files: items.length, sources: srcs.length, rows: totalRows, cols: 0, skipped: 0 } };
    }
    var useHeader = $('use-header').checked;
    var addSource = $('add-source').checked;
    var skipEmpty = $('skip-empty').checked;
    var skipped = 0;
    var headers = [], hIndex = {};
    var rows = [];
    var maxWidth = 0;
    srcs.forEach(function (s) {
      var aoa = s.aoa || [];
      if (!aoa.length) return;
      if (useHeader) {
        var hdr = aoa[0] || [];
        var start = 1;
        if (isBlank(hdr)) { start = 0; }
        var map = [];
        if (start === 1) {
          for (var c = 0; c < hdr.length; c++) {
            var h = String(hdr[c] == null ? '' : hdr[c]).trim();
            var key = h || ('열 ' + (c + 1));
            if (hIndex[key] === undefined) { hIndex[key] = headers.length; headers.push(key); }
            map.push(hIndex[key]);
          }
        } else {
          /* 헤더 줄이 비어 있으면 위치 기준 */
          for (var c2 = 0; c2 < SF.aoaWidth(aoa); c2++) {
            var key2 = '열 ' + (c2 + 1);
            if (hIndex[key2] === undefined) { hIndex[key2] = headers.length; headers.push(key2); }
            map.push(hIndex[key2]);
          }
        }
        for (var r = start; r < aoa.length; r++) {
          if (skipEmpty && isBlank(aoa[r])) { skipped++; continue; }
          var obj = new Array(headers.length);
          for (var k = 0; k < obj.length; k++) obj[k] = '';
          for (var j = 0; j < map.length; j++) obj[map[j]] = aoa[r][j] == null ? '' : String(aoa[r][j]);
          rows.push({ cells: obj, src: s.label });
        }
      } else {
        for (var r2 = 0; r2 < aoa.length; r2++) {
          if (skipEmpty && isBlank(aoa[r2])) { skipped++; continue; }
          var arr = aoa[r2].slice();
          if (arr.length > maxWidth) maxWidth = arr.length;
          rows.push({ cells: arr, src: s.label });
        }
      }
    });
    var outAoa = [];
    if (useHeader) {
      var headRow = headers.slice();
      if (addSource) headRow.unshift('출처');
      outAoa.push(headRow);
      rows.forEach(function (rw) {
        var arr2 = rw.cells.slice();
        if (addSource) arr2.unshift(rw.src);
        outAoa.push(arr2);
      });
    } else {
      var headRow2 = null;
      if (addSource) {
        headRow2 = ['출처'];
        for (var x = 0; x < maxWidth; x++) headRow2.push('열 ' + (x + 1));
        outAoa.push(headRow2);
      }
      rows.forEach(function (rw) {
        var arr3 = rw.cells.slice();
        if (addSource) arr3.unshift(rw.src);
        outAoa.push(arr3);
      });
    }
    var cols = SF.aoaWidth(outAoa) - (addSource ? 1 : 0);
    return {
      sheets: [{ name: 'merged', aoa: outAoa }],
      stats: { files: items.length, sources: srcs.length, rows: outAoa.length - ((useHeader || addSource) ? 1 : 0), cols: cols, skipped: skipped }
    };
  }

  var lastMerge = null;
  function refresh() {
    if (!items.length) { $('preview-panel').hidden = true; $('run-btn').disabled = true; return; }
    try {
      var res = computeMerge();
      lastMerge = res;
      $('preview-panel').hidden = false;
      $('run-btn').disabled = false;
      var out = res.sheets[0].aoa;
      if (mode === 'sheets') {
        SF.infoGrid('info-grid', [
          ['파일', items.length + '개'], ['결과 시트', res.sheets.length + '개'],
          ['전체 행', SF.fmtNum(res.stats.rows)]
        ]);
        var names = res.sheets.map(function (s) { return s.name + ' (' + SF.fmtNum(s.aoa.length) + '행)'; });
        $('preview-cap').textContent = '생성될 시트: ' + names.join(' · ');
        SF.renderGrid($('preview'), res.sheets.length ? res.sheets[0].aoa : [['']], { header: false, maxRows: 40 });
      } else {
        SF.infoGrid('info-grid', [
          ['파일', items.length + '개'], ['합친 표', res.stats.sources + '개'],
          ['행', SF.fmtNum(res.stats.rows)], ['열', SF.fmtNum(res.stats.cols)],
          ['건너뛴 빈 행', SF.fmtNum(res.stats.skipped)]
        ]);
        SF.renderGrid($('preview'), out, { header: $('use-header').checked || $('add-source').checked, maxRows: 60 });
        $('preview-cap').textContent = '합쳐진 결과 앞 60행 미리보기 · 전체 ' + SF.fmtNum(out.length) + '행 × ' + SF.fmtNum(SF.aoaWidth(out)) + '열';
      }
    } catch (err) {
      SF.setStatus('미리보기를 만들지 못했습니다: ' + (err.message || err), 'error');
    }
  }

  ['use-header', 'add-source', 'skip-empty'].forEach(function (id) {
    SF.on(id, 'change', refresh);
  });

  SF.on('run-btn', 'click', function () {
    if (!items.length) return;
    try {
      var res = computeMerge();
      var base = 'merged';
      var bytes, name, mime, sub;
      if (mode === 'sheets' || $('out-format').value === 'xlsx') {
        bytes = SF.xlsxBytes(res.sheets);
        name = base + '.xlsx';
        mime = 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet';
        sub = 'Excel 통합 문서 (.xlsx) · 시트 ' + res.sheets.length + '개 · ' + SF.fmtBytes(bytes.length);
      } else {
        bytes = SF.csvBytes(res.sheets[0].aoa, { delimiter: ',', bom: true });
        name = base + '.csv';
        mime = 'text/csv';
        sub = 'CSV (UTF-8 BOM) · ' + SF.fmtBytes(bytes.length);
      }
      SF.setResult({
        bytes: bytes, name: name, mime: mime, sub: sub,
        stats: [['파일', items.length + '개'], ['합친 표', res.stats.sources + '개'], ['행', SF.fmtNum(res.stats.rows)], ['열', SF.fmtNum(res.stats.cols || SF.aoaWidth(res.sheets[0].aoa))]],
        note: res.stats.skipped ? '빈 행 ' + SF.fmtNum(res.stats.skipped) + '개를 건너뛰었습니다.' : '모든 표를 합쳤습니다.'
      });
      SF.download(bytes, name, mime);
      SF.setStatus('파일을 합쳐 다운로드했습니다.', 'ok');
    } catch (err) {
      SF.setStatus('합치는 중 문제가 생겼습니다: ' + (err.message || err), 'error');
    }
  });

  setMode('append');
  $('editor-panel').hidden = true;
  $('preview-panel').hidden = true;
  $('run-btn').disabled = true;
})();
