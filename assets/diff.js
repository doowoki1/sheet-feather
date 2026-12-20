/* SheetFeather — 두 Excel/CSV 파일 비교 (추가·삭제·수정 행 하이라이트 + 보고서) */
(function () {
  'use strict';
  var $ = SF.$;
  var state = { a: null, b: null };

  SF.bindDrop($('drop-a'), $('file-a'), function (files) { loadSlot('a', files[0]); }, { multiple: false });
  SF.bindDrop($('drop-b'), $('file-b'), function (files) { loadSlot('b', files[0]); }, { multiple: false });
  SF.bindRedownload();

  SF.on('key-mode', 'change', function () {
    $('key-col-wrap').hidden = $('key-mode').value !== 'col';
  });
  SF.on('use-header', 'change', function () {
    if (state.a) { if (state.a.kind === 'xlsx') state.a.sheetIdx = Number($('sheet-a').value) || 0; populateKeyCols(); }
    refreshInfo();
  });
  SF.on('sheet-a', 'change', function () {
    if (!state.a) return;
    state.a.sheetIdx = Number($('sheet-a').value) || 0;
    populateKeyCols(); refreshInfo();
  });
  SF.on('sheet-b', 'change', function () {
    if (!state.b) return;
    state.b.sheetIdx = Number($('sheet-b').value) || 0;
    refreshInfo();
  });

  function loadSlot(slot, file) {
    if (!file) return;
    SF.setStatus((slot === 'a' ? '원본 A' : '변경 후 B') + ' 파일을 읽는 중…', 'busy');
    SF.readTable(file, {}).then(function (res) {
      res.sheetIdx = 0;
      state[slot] = res;
      var pre = slot === 'a' ? 'a' : 'b';
      $('file-' + pre + '-name').textContent = res.name;
      $('file-' + pre + '-meta').textContent = (res.kind === 'csv' ? 'CSV' : 'Excel') + ' · 시트 ' + res.sheets.length + '개 · ' + SF.fmtNum(res.sheets[0].aoa.length) + '행';
      var sel = $('sheet-' + pre);
      sel.textContent = '';
      res.sheets.forEach(function (sh, i) {
        var o = document.createElement('option');
        o.value = String(i); o.textContent = sh.name;
        sel.appendChild(o);
      });
      sel.value = '0';
      $('sheet-' + pre + '-field').hidden = res.kind !== 'xlsx';
      $('editor-panel').hidden = false;
      if (slot === 'a') populateKeyCols();
      refreshInfo();
      if (state.a && state.b) {
        $('run-btn').disabled = false;
        SF.setStatus('두 파일을 읽었습니다. 비교 옵션을 확인하고 "비교하기"를 누르세요.', 'ok');
      } else {
        SF.setStatus((slot === 'a' ? '원본 A' : '변경 후 B') + ' 파일을 읽었습니다. ' + (slot === 'a' ? '변경 후 B' : '원본 A') + ' 파일을 올려 주세요.', 'ok');
      }
    }).catch(function (err) {
      SF.setStatus(err.message || '파일을 읽지 못했습니다.', 'error');
    });
  }

  function getAoa(slot) {
    var st = state[slot];
    if (!st) return [];
    return st.sheets[st.sheetIdx].aoa;
  }

  function uniqueHeaders(row, cols) {
    var used = {}, out = [];
    for (var i = 0; i < cols; i++) {
      var base = row && String(row[i] == null ? '' : row[i]).trim() || ('열 ' + (i + 1));
      var nm = base, n = 2;
      while (used[nm]) { nm = base + '_' + n; n++; }
      used[nm] = true;
      out.push(nm);
    }
    return out;
  }

  function populateKeyCols() {
    if (!state.a) return;
    var a = getAoa('a');
    var cols = SF.aoaWidth(a);
    var sel = $('key-col');
    var prev = sel.value;
    sel.textContent = '';
    var labels = $('use-header').checked ? uniqueHeaders(a[0], cols) : null;
    for (var c = 0; c < cols; c++) {
      var o = document.createElement('option');
      o.value = String(c);
      o.textContent = labels ? labels[c] : ('열 ' + (c + 1) + ' (' + SF.colLetter(c) + ')');
      sel.appendChild(o);
    }
    if (prev && Number(prev) < cols) sel.value = prev;
  }

  function refreshInfo() {
    if (!state.a || !state.b) {
      if (state.a) SF.infoGrid('info-grid', [['원본 A', SF.fmtNum(getAoa('a').length) + '행'], ['변경 후 B', '파일을 기다리는 중']]);
      return;
    }
    var a = getAoa('a'), b = getAoa('b');
    var items = [
      ['원본 A', SF.fmtNum(a.length) + '행 × ' + SF.aoaWidth(a) + '열'],
      ['변경 후 B', SF.fmtNum(b.length) + '행 × ' + SF.aoaWidth(b) + '열'],
      ['헤더', $('use-header').checked ? '첫 줄 사용' : '사용 안 함']
    ];
    SF.infoGrid('info-grid', items);
  }

  function isBlank(row) {
    for (var i = 0; i < row.length; i++) if (String(row[i]).trim() !== '') return false;
    return true;
  }

  function buildCompare() {
    var useHeader = $('use-header').checked;
    var keyMode = $('key-mode').value;
    var a = getAoa('a'), b = getAoa('b');
    var wA = SF.aoaWidth(a), wB = SF.aoaWidth(b);

    var cols, aIdx, bIdx;
    if (useHeader) {
      var hA = uniqueHeaders(a[0], wA);
      var hB = uniqueHeaders(b[0], wB);
      cols = hA.slice();
      var seen = {};
      cols.forEach(function (c) { seen[c] = true; });
      hB.forEach(function (c) { if (!seen[c]) { seen[c] = true; cols.push(c); } });
      aIdx = cols.map(function (c) { var i = hA.indexOf(c); return i < 0 ? -1 : i; });
      bIdx = cols.map(function (c) { var i = hB.indexOf(c); return i < 0 ? -1 : i; });
    } else {
      var w = Math.max(wA, wB);
      cols = [];
      for (var i = 0; i < w; i++) cols.push('열 ' + (i + 1) + ' (' + SF.colLetter(i) + ')');
      aIdx = cols.map(function (_, k) { return k; });
      bIdx = cols.map(function (_, k) { return k; });
    }

    function dataRows(aoa, start) {
      var out = [];
      for (var r = start; r < aoa.length; r++) {
        if (isBlank(aoa[r])) continue;
        out.push(aoa[r]);
      }
      return out;
    }
    var rowsA = dataRows(a, useHeader ? 1 : 0);
    var rowsB = dataRows(b, useHeader ? 1 : 0);

    function val(row, idx) {
      if (idx < 0 || !row) return '';
      return row[idx] == null ? '' : String(row[idx]);
    }

    var added = [], removed = [], modified = [], same = [];
    var keyName = null, keyIdxA = -1, keyIdxB = -1, keyColPos = -1;

    if (keyMode === 'col') {
      var kc = Number($('key-col').value) || 0;
      keyColPos = kc;
      if (useHeader) {
        keyName = uniqueHeaders(a[0], wA)[kc];
        var hA2 = uniqueHeaders(a[0], wA), hB2 = uniqueHeaders(b[0], wB);
        keyIdxA = kc;
        keyIdxB = hB2.indexOf(keyName);
        if (keyIdxB < 0) throw new Error('변경 후(B) 파일에 기준 컬럼 "' + keyName + '"이(가) 없습니다. 다른 컬럼을 고르거나 헤더 옵션을 변경하세요.');
      } else {
        keyName = '열 ' + (kc + 1);
        keyIdxA = kc; keyIdxB = kc;
      }
      function keyed(rows, kIdx) {
        var occ = {}, list = [];
        rows.forEach(function (row, n) {
          var kv = String(row[kIdx] == null ? '' : row[kIdx]).trim();
          occ[kv] = (occ[kv] || 0) + 1;
          list.push({ key: kv + '\u0001' + occ[kv], order: n, row: row });
        });
        return list;
      }
      var listA = keyed(rowsA, keyIdxA);
      var listB = keyed(rowsB, keyIdxB);
      var mapB = {};
      listB.forEach(function (it) { mapB[it.key] = it; });
      var matchedB = {};
      listA.forEach(function (itA) {
        var itB = mapB[itA.key];
        if (!itB) { removed.push({ key: itA.key.split('\u0001')[0], a: itA.row }); return; }
        matchedB[itA.key] = true;
        var changes = [], diffs = false;
        for (var c = 0; c < cols.length; c++) {
          var va = val(itA.row, aIdx[c]), vb = val(itB.row, bIdx[c]);
          if (va !== vb) { diffs = true; changes.push({ col: cols[c], from: va, to: vb }); }
        }
        if (diffs) modified.push({ key: itA.key.split('\u0001')[0], a: itA.row, b: itB.row, changes: changes });
        else same.push({ key: itA.key.split('\u0001')[0], a: itA.row, b: itB.row });
      });
      listB.forEach(function (itB) {
        if (!matchedB[itB.key]) added.push({ key: itB.key.split('\u0001')[0], b: itB.row });
      });
    } else {
      var n = Math.max(rowsA.length, rowsB.length);
      for (var r = 0; r < n; r++) {
        if (r >= rowsA.length) { added.push({ key: '행 ' + (r + 1), b: rowsB[r] }); continue; }
        if (r >= rowsB.length) { removed.push({ key: '행 ' + (r + 1), a: rowsA[r] }); continue; }
        var changes2 = [], diffs2 = false;
        for (var c2 = 0; c2 < cols.length; c2++) {
          var va2 = val(rowsA[r], aIdx[c2]), vb2 = val(rowsB[r], bIdx[c2]);
          if (va2 !== vb2) { diffs2 = true; changes2.push({ col: cols[c2], from: va2, to: vb2 }); }
        }
        if (diffs2) modified.push({ key: '행 ' + (r + 1), a: rowsA[r], b: rowsB[r], changes: changes2 });
        else same.push({ key: '행 ' + (r + 1), a: rowsA[r], b: rowsB[r] });
      }
    }

    return { cols: cols, aIdx: aIdx, bIdx: bIdx, added: added, removed: removed, modified: modified, same: same, rowsA: rowsA.length, rowsB: rowsB.length, keyMode: keyMode, keyName: keyName, keyIdxA: keyIdxB, useHeader: useHeader, val: val };
  }

  SF.on('run-btn', 'click', function () {
    if (!state.a || !state.b) return;
    try {
      var cmp = buildCompare();
      var cols = cmp.cols;
      var val = cmp.val;
      var added = cmp.added, removed = cmp.removed, modified = cmp.modified, same = cmp.same;

      /* 결과 미리보기 표 (추가 → 삭제 → 수정 → 동일 순, 최대 300행) */
      var tableHeader = ['구분'].concat(cols);
      var tableRows = [tableHeader];
      var rowMeta = []; /* index in tableRows -> {cls, changedCols:{colIdx:true}} */

      added.forEach(function (it) {
        var r = ['추가'].concat(cols.map(function (_, c) { return val(it.b, cmp.bIdx[c]); }));
        rowMeta[tableRows.length] = { cls: 'row-add' };
        tableRows.push(r);
      });
      removed.forEach(function (it) {
        var r = ['삭제'].concat(cols.map(function (_, c) { return val(it.a, cmp.aIdx[c]); }));
        rowMeta[tableRows.length] = { cls: 'row-del' };
        tableRows.push(r);
      });
      modified.forEach(function (it) {
        var changed = {};
        it.changes.forEach(function (ch) { changed[cols.indexOf(ch.col)] = true; });
        var r = ['수정'].concat(cols.map(function (_, c) { return val(it.b, cmp.bIdx[c]); }));
        rowMeta[tableRows.length] = { cls: 'row-mod', changed: changed };
        tableRows.push(r);
      });
      same.forEach(function (it) {
        var r = ['동일'].concat(cols.map(function (_, c) { return val(it.a, cmp.aIdx[c]); }));
        rowMeta[tableRows.length] = { cls: 'row-same' };
        tableRows.push(r);
      });

      var MAXROWS = 300;
      var previewRows = tableRows.slice(0, MAXROWS + 1);
      $('result-preview').hidden = false;
      SF.renderGrid($('result-preview'), previewRows, {
        header: true, maxRows: MAXROWS,
        rowCls: function (i) { return rowMeta[i] && rowMeta[i].cls ? rowMeta[i].cls : ''; },
        cellCls: function (i, j) {
          if (j === 0) return '';
          var m = rowMeta[i];
          if (m && m.cls === 'row-mod' && m.changed && m.changed[j - 1]) return 'changed';
          return '';
        }
      });
      $('result-cap').textContent = '전체 비교 ' + SF.fmtNum(tableRows.length - 1) + '행 중 앞 ' + SF.fmtNum(Math.min(MAXROWS, tableRows.length - 1)) + '행 미리보기 (추가 → 삭제 → 수정 → 동일 순)';

      /* 수정 내역 목록 */
      var modList = $('mod-list');
      modList.textContent = '';
      modified.slice(0, 200).forEach(function (it) {
        var rw = document.createElement('div');
        rw.className = 'file-chip-item';
        var b = document.createElement('b');
        b.textContent = '[' + it.key + '] ' + it.changes.map(function (ch) { return ch.col + ': ' + (ch.from || '(빈값)') + ' → ' + (ch.to || '(빈값)'); }).join(' · ');
        rw.appendChild(b);
        modList.appendChild(rw);
      });
      $('mod-wrap').hidden = modified.length === 0;

      /* 보고서 XLSX */
      var summary = [['항목', '값'],
        ['원본(A) 행', cmp.rowsA], ['변경 후(B) 행', cmp.rowsB],
        ['추가된 행', added.length], ['삭제된 행', removed.length], ['수정된 행', modified.length], ['동일한 행', same.length],
        ['비교 기준', cmp.keyMode === 'col' ? '컬럼: ' + cmp.keyName : '행 순서 (키 없음)'],
        ['비교 일시', new Date().toLocaleString('ko-KR')]
      ];
      var addSheet = [cols.slice()];
      added.forEach(function (it) { addSheet.push(cols.map(function (_, c) { return val(it.b, cmp.bIdx[c]); })); });
      var delSheet = [cols.slice()];
      removed.forEach(function (it) { delSheet.push(cols.map(function (_, c) { return val(it.a, cmp.aIdx[c]); })); });
      var modSheet = [['키', '컬럼', '이전 값(A)', '이후 값(B)']];
      modified.forEach(function (it) {
        it.changes.forEach(function (ch) { modSheet.push([it.key, ch.col, ch.from, ch.to]); });
      });
      var allSheet = tableRows;

      var bytes = SF.xlsxBytes([
        { name: '요약', aoa: summary },
        { name: '추가된 행', aoa: addSheet },
        { name: '삭제된 행', aoa: delSheet },
        { name: '수정된 행', aoa: modSheet },
        { name: '전체 비교', aoa: allSheet }
      ]);
      var outName = SF.sanitizeFileName(SF.baseName(state.a.name), 'A') + '_vs_' + SF.sanitizeFileName(SF.baseName(state.b.name), 'B') + '_diff.xlsx';

      SF.statCards('diff-cards', [
        ['추가', SF.fmtNum(added.length), 'add'],
        ['삭제', SF.fmtNum(removed.length), 'del'],
        ['수정', SF.fmtNum(modified.length), 'mod'],
        ['동일', SF.fmtNum(same.length), 'same']
      ]);
      SF.setResult({
        bytes: bytes, name: outName, mime: 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
        sub: '차이점 보고서 (.xlsx) · 시트 5개 · ' + SF.fmtBytes(bytes.length),
        stats: [['원본 A', SF.fmtNum(cmp.rowsA) + '행'], ['변경 후 B', SF.fmtNum(cmp.rowsB) + '행'], ['비교 기준', cmp.keyMode === 'col' ? cmp.keyName : '행 순서']],
        note: '보고서 시트: 요약 · 추가된 행 · 삭제된 행 · 수정된 행 · 전체 비교'
      });
      SF.download(bytes, outName, 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet');
      SF.setStatus('비교 완료 — 추가 ' + added.length + ' · 삭제 ' + removed.length + ' · 수정 ' + modified.length + '건', 'ok');
    } catch (err) {
      SF.setStatus('비교 중 문제가 생겼습니다: ' + (err.message || err), 'error');
    }
  });

  $('editor-panel').hidden = true;
  $('result-panel').hidden = true;
  $('run-btn').disabled = true;
})();
