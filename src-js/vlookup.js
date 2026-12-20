/* SheetFeather — VLOOKUP · 키 기준 두 파일 병합 (Left Join / Inner Join, 100% 브라우저 로컬) */
(function () {
  'use strict';
  var $ = SF.$;
  var t = SF.t;
  var state = { a: null, b: null, join: 'left' };

  SF.bindDrop($('drop-a'), $('file-a'), function (files) { loadFile('a', files[0]); }, { multiple: false });
  SF.bindDrop($('drop-b'), $('file-b'), function (files) { loadFile('b', files[0]); }, { multiple: false });
  SF.bindRedownload();

  /* ── 표 읽기 ─────────────────────────────────────────── */
  function slotLabel(slot) { return slot === 'a' ? 'A' : 'B'; }

  function loadFile(slot, file) {
    if (!file) return;
    SF.setStatus(t(slot === 'a' ? 'vl.readingA' : 'vl.readingB'), 'busy');
    SF.readTable(file, {}).then(function (res) {
      res.file = file;
      applyRes(slot, res);
      afterLoad(slot);
    }).catch(function (err) {
      SF.setStatus((err && err.message) || t('c.readErr'), 'error');
    });
  }

  function applyRes(slot, res) {
    res.sheetIdx = 0;
    state[slot] = res;
    var pre = slot;
    $('file-' + pre + '-name').textContent = res.name;
    var aoa = res.sheets[0].aoa;
    $('file-' + pre + '-meta').textContent = t('vl.fileMeta', {
      kind: res.kind === 'csv' ? 'CSV' : 'Excel',
      rows: SF.fmtNum(aoa.length), cols: SF.fmtNum(SF.aoaWidth(aoa))
    });
    var sel = $('sheet-' + pre);
    sel.textContent = '';
    res.sheets.forEach(function (sh, i) {
      var o = document.createElement('option');
      o.value = String(i); o.textContent = sh.name;
      sel.appendChild(o);
    });
    sel.value = '0';
    $('sheet-' + pre + '-field').hidden = res.kind !== 'xlsx' || res.sheets.length < 2;
    $('editor-panel').hidden = false;
    populateKeyCols(slot);
    populatePullCols(true);
    refresh();
  }

  function afterLoad(slot) {
    if (state.a && state.b) SF.setStatus(t('vl.bothOk'), 'ok');
    else SF.setStatus(t(slot === 'a' ? 'vl.readOkA' : 'vl.readOkB'), 'ok');
    $('run-btn').disabled = !(state.a && state.b);
  }

  /* ── 붙여넣기 (표 A / 표 B 각각) ─────────────────────── */
  function pasteInto(slot) {
    var ta = $('paste-' + slot);
    var text = ta ? ta.value : '';
    if (!text || !text.replace(/\s+/g, '')) { SF.setStatus(t('vl.pasteEmpty'), 'error'); return; }
    var name = t(slot === 'a' ? 'vl.pasteNameA' : 'vl.pasteNameB') + '.csv';
    try {
      applyRes(slot, SF.tableFromText(text, name));
      afterLoad(slot);
      SF.setStatus(t(slot === 'a' ? 'vl.pasteLoadedA' : 'vl.pasteLoadedB'), 'ok');
    } catch (err) {
      SF.setStatus((err && err.message) || t('c.readErr'), 'error');
    }
  }

  SF.on('paste-load-a', 'click', function () { pasteInto('a'); });
  SF.on('paste-load-b', 'click', function () { pasteInto('b'); });

  /* 페이지 어디서든 Ctrl+V: A가 비어 있으면 A, A가 있고 B가 비면 B, 둘 다 있으면 A */
  document.addEventListener('paste', function (e) {
    var tgt = e.target;
    if (tgt && (tgt.tagName === 'TEXTAREA' || tgt.tagName === 'INPUT' || tgt.isContentEditable)) return;
    var cd = e.clipboardData || window.clipboardData;
    if (!cd) return;
    var text = cd.getData('text/plain') || '';
    if (!text.replace(/\s+/g, '')) return;
    e.preventDefault();
    var slot = !state.a ? 'a' : (!state.b ? 'b' : 'a');
    var ta = $('paste-' + slot);
    if (ta) ta.value = text;
    pasteInto(slot);
  });

  /* ── 샘플 ────────────────────────────────────────────── */
  SF.on('sample-btn', 'click', function () {
    try {
      var ta = $('paste-a'), tb = $('paste-b');
      if (ta) ta.value = SF.sample('vlookup_a');
      if (tb) tb.value = SF.sample('vlookup_b');
      applyRes('a', SF.tableFromText(SF.sample('vlookup_a'), t('vl.sampleNameA') + '.csv'));
      applyRes('b', SF.tableFromText(SF.sample('vlookup_b'), t('vl.sampleNameB') + '.csv'));
      $('run-btn').disabled = false;
      SF.setStatus(t('vl.sampleOk'), 'ok');
    } catch (err) {
      SF.setStatus((err && err.message) || t('c.readErr'), 'error');
    }
  });

  /* ── 열 이름 도우미 ──────────────────────────────────── */
  function useHeader() { return $('use-header').checked; }

  function colLabel(aoa, c) {
    if (useHeader() && aoa[0]) {
      var v = String(aoa[0][c] == null ? '' : aoa[0][c]).trim();
      if (v) return v;
    }
    return t('c.colN', { n: c + 1 });
  }

  function getAoa(slot) {
    var st = state[slot];
    if (!st) return [];
    return st.sheets[st.sheetIdx].aoa;
  }

  function populateKeyCols(slot) {
    var aoa = getAoa(slot);
    var cols = SF.aoaWidth(aoa);
    var sel = $('key-' + slot);
    var prev = sel.value;
    sel.textContent = '';
    for (var c = 0; c < cols; c++) {
      var o = document.createElement('option');
      o.value = String(c);
      o.textContent = colLabel(aoa, c) + ' (' + SF.colLetter(c) + ')';
      sel.appendChild(o);
    }
    sel.disabled = !cols;
    if (prev !== '' && Number(prev) < cols) sel.value = prev;
    if (!state[slot]) {
      var ph = document.createElement('option');
      ph.textContent = t('vl.key_wait');
      sel.appendChild(ph);
      sel.disabled = true;
    }
  }

  function populatePullCols(reset) {
    var box = $('pull-cols');
    box.textContent = '';
    var b = getAoa('b');
    var cols = SF.aoaWidth(b);
    if (!state.b || !cols) {
      var p = document.createElement('p');
      p.className = 'note';
      p.textContent = t('vl.pull_wait');
      box.appendChild(p);
      return;
    }
    var keyB = Number($('key-b').value) || 0;
    for (var c = 0; c < cols; c++) {
      if (c === keyB) continue;
      var lab = document.createElement('label');
      lab.className = 'check';
      var chk = document.createElement('input');
      chk.type = 'checkbox';
      chk.className = 'pull-chk';
      chk.setAttribute('data-c', String(c));
      chk.checked = true;
      chk.addEventListener('change', refresh);
      var span = document.createElement('span');
      span.textContent = colLabel(b, c) + ' (' + SF.colLetter(c) + ')';
      lab.appendChild(chk);
      lab.appendChild(span);
      box.appendChild(lab);
    }
    if (reset) { /* 기본: 전부 체크 */ }
    refresh();
  }

  function pulledCols() {
    var out = [];
    var list = document.querySelectorAll('#pull-cols .pull-chk');
    for (var i = 0; i < list.length; i++) {
      if (list[i].checked) out.push(Number(list[i].getAttribute('data-c')));
    }
    out.sort(function (x, y) { return x - y; });
    return out;
  }

  function setAllPull(checked) {
    var list = document.querySelectorAll('#pull-cols .pull-chk');
    for (var i = 0; i < list.length; i++) list[i].checked = checked;
    refresh();
  }
  SF.on('pull-all', 'click', function () { setAllPull(true); });
  SF.on('pull-none', 'click', function () { setAllPull(false); });

  /* ── 옵션 이벤트 ─────────────────────────────────────── */
  SF.on('use-header', 'change', function () {
    if ($('editor-panel').hidden) return;
    if (state.a) populateKeyCols('a');
    if (state.b) populateKeyCols('b');
    populatePullCols(true);
  });
  SF.on('sheet-a', 'change', function () {
    if (!state.a) return;
    state.a.sheetIdx = Number($('sheet-a').value) || 0;
    populateKeyCols('a');
    refresh();
  });
  SF.on('sheet-b', 'change', function () {
    if (!state.b) return;
    state.b.sheetIdx = Number($('sheet-b').value) || 0;
    populateKeyCols('b');
    populatePullCols(true);
  });
  SF.on('key-a', 'change', refresh);
  SF.on('key-b', 'change', function () { populatePullCols(true); });
  SF.on('join-left', 'click', function () { setJoin('left'); });
  SF.on('join-inner', 'click', function () { setJoin('inner'); });

  function setJoin(mode) {
    state.join = mode;
    SF.setChips(['join-left', 'join-inner'], mode === 'left' ? 'join-left' : 'join-inner');
    $('join-note').textContent = t(mode === 'left' ? 'vl.join_left_note' : 'vl.join_inner_note');
    refresh();
  }

  /* ── 병합 계산 ───────────────────────────────────────── */
  function keyOf(v) { return String(v == null ? '' : v).trim(); }

  function computeMerge() {
    var a = getAoa('a'), b = getAoa('b');
    var useH = useHeader();
    var colsA = SF.aoaWidth(a), colsB = SF.aoaWidth(b);
    var keyA = Number($('key-a').value) || 0;
    var keyB = Number($('key-b').value) || 0;
    var pull = pulledCols();
    var rowsA = useH ? a.slice(1) : a.slice();
    var headerA = useH && a[0] ? a[0] : null;
    var headerB = useH && b[0] ? b[0] : null;
    var rowsB = useH ? b.slice(1) : b.slice();

    /* B 인덱스: 키 → 첫 번째 행 */
    var map = {};
    for (var rb = 0; rb < rowsB.length; rb++) {
      var kb = keyOf(rowsB[rb][keyB]);
      if (kb === '') continue;
      if (!Object.prototype.hasOwnProperty.call(map, kb)) map[kb] = rowsB[rb];
    }

    var matched = 0, unmatched = 0, dropped = 0;
    var outRows = [];
    for (var ra = 0; ra < rowsA.length; ra++) {
      var row = rowsA[ra];
      var ka = keyOf(row[keyA]);
      var hit = ka !== '' && Object.prototype.hasOwnProperty.call(map, ka) ? map[ka] : null;
      var cells = [];
      for (var c = 0; c < colsA; c++) cells.push(row[c] == null ? '' : row[c]);
      if (hit) {
        matched++;
        for (var p = 0; p < pull.length; p++) cells.push(hit[pull[p]] == null ? '' : hit[pull[p]]);
      } else {
        unmatched++;
        if (state.join === 'inner') { dropped++; continue; }
        for (var q = 0; q < pull.length; q++) cells.push('');
      }
      outRows.push(cells);
    }

    var out = [];
    if (useH) {
      var head = [];
      for (var hc = 0; hc < colsA; hc++) head.push(headerA && headerA[hc] != null ? headerA[hc] : t('c.colN', { n: hc + 1 }));
      for (var hp = 0; hp < pull.length; hp++) {
        var hcol = pull[hp];
        var hv = headerB && headerB[hcol] != null && String(headerB[hcol]).trim() !== '' ? String(headerB[hcol]) : t('c.colN', { n: hcol + 1 });
        head.push(hv);
      }
      out.push(head);
    }
    for (var i = 0; i < outRows.length; i++) out.push(outRows[i]);

    return {
      aoa: out, matched: matched, unmatched: unmatched, dropped: dropped,
      aTotal: rowsA.length, resultRows: outRows.length, resultCols: colsA + pull.length,
      pull: pull, keyA: keyA, keyB: keyB
    };
  }

  function refresh() {
    updateInfo();
    if (!state.a || !state.b) {
      $('result-panel').hidden = true;
      $('run-btn').disabled = true;
      return;
    }
    try {
      var res = computeMerge();
      window.__vlResult = res;
      $('run-btn').disabled = false;
      $('result-panel').hidden = false;
      $('result-preview').hidden = false;
      var cards = [
        [t('vl.cardMatch'), SF.fmtNum(res.matched), 'ok'],
        [t('vl.cardUnmatch'), SF.fmtNum(res.unmatched), res.unmatched ? 'warn' : ''],
        [t('vl.cardRows'), SF.fmtNum(res.resultRows), ''],
        [t('vl.cardCols'), SF.fmtNum(res.resultCols), '']
      ];
      if (state.join === 'inner') cards.splice(2, 0, [t('vl.cardDropped'), SF.fmtNum(res.dropped), 'warn']);
      SF.statCards('match-cards', cards);
      SF.renderGrid($('result-preview'), res.aoa, { header: useHeader(), maxRows: 100 });
      $('result-cap').textContent = t('vl.previewCap', { rows: SF.fmtNum(res.aoa.length - (useHeader() ? 1 : 0)), cols: SF.fmtNum(SF.aoaWidth(res.aoa)) });
      $('result-stats').textContent = '';
      $('result-name').textContent = '-';
      $('result-sub').textContent = '';
      $('result-note').textContent = '';
      window.__sfLastResult = null;
    } catch (err) {
      SF.setStatus(t('vl.fail', { msg: err.message || err }), 'error');
    }
  }

  function updateInfo() {
    var items = [];
    if (state.a) {
      var a = getAoa('a');
      items.push([t('vl.infoA'), t('vl.rowsCols', { rows: SF.fmtNum(a.length), cols: SF.fmtNum(SF.aoaWidth(a)) })]);
    }
    if (state.b) {
      var b = getAoa('b');
      items.push([t('vl.infoB'), t('vl.rowsCols', { rows: SF.fmtNum(b.length), cols: SF.fmtNum(SF.aoaWidth(b)) })]);
    }
    if (state.a && state.b) {
      items.push([t('vl.infoJoin'), state.join === 'inner' ? t('vl.join_inner') : t('vl.join_left')]);
      var a2 = getAoa('a'), b2 = getAoa('b');
      var ka = Number($('key-a').value) || 0, kb = Number($('key-b').value) || 0;
      items.push([t('vl.infoKey'), colLabel(a2, ka) + ' → ' + colLabel(b2, kb)]);
      items.push([t('vl.infoPull'), pulledCols().length ? t('vl.infoPull') + ' ' + pulledCols().length : t('vl.noColsPulled')]);
    }
    SF.infoGrid('info-grid', items);
  }

  /* ── 다운로드 ────────────────────────────────────────── */
  SF.on('run-btn', 'click', function () {
    if (!state.a || !state.b) { SF.setStatus(t('vl.needBoth'), 'error'); return; }
    try {
      var res = computeMerge();
      var fmt = $('out-format').value;
      var base = SF.sanitizeFileName(SF.baseName(state.a.name), 'merged');
      var bytes, name, mime, sub, fmtLabel;
      if (fmt === 'csv') {
        var safe = $('csv-safe') && $('csv-safe').checked;
        bytes = SF.csvBytes(res.aoa, { delimiter: ',', bom: true, safeFormula: safe });
        name = base + '_merged.csv';
        mime = 'text/csv';
        sub = t('vl.subCsv', { rows: SF.fmtNum(res.resultRows), cols: SF.fmtNum(res.resultCols), size: SF.fmtBytes(bytes.length) });
        fmtLabel = 'CSV';
      } else {
        bytes = SF.xlsxBytes([{ name: 'merged', aoa: res.aoa }], { protect: true });
        name = base + '_merged.xlsx';
        mime = 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet';
        sub = t('vl.subXlsx', { rows: SF.fmtNum(res.resultRows), cols: SF.fmtNum(res.resultCols), size: SF.fmtBytes(bytes.length) });
        fmtLabel = 'XLSX';
      }
      var note = t('vl.note') + (res.dropped ? t('vl.noteDropped', { n: SF.fmtNum(res.dropped) }) : '');
      SF.setResult({
        bytes: bytes, name: name, mime: mime, sub: sub,
        stats: [
          [t('vl.cardMatch'), SF.fmtNum(res.matched)],
          [t('vl.cardUnmatch'), SF.fmtNum(res.unmatched)],
          [t('vl.cardDropped'), SF.fmtNum(res.dropped)],
          [t('vl.cardRows'), SF.fmtNum(res.resultRows)],
          [t('vl.cardCols'), SF.fmtNum(res.resultCols)]
        ],
        note: note + (fmt === 'csv' && $('csv-safe').checked && SF.countFormulaRisky(res.aoa) ? ' · ' + t('c.csvSafeOn', { n: SF.countFormulaRisky(res.aoa) }) : '')
      });
      SF.download(bytes, name, mime);
      SF.setStatus(t('vl.done', { m: SF.fmtNum(res.matched), u: SF.fmtNum(res.unmatched) }), 'ok');
    } catch (err) {
      SF.setStatus(t('vl.fail', { msg: err.message || err }), 'error');
    }
  });

  /* 초기 상태 */
  $('editor-panel').hidden = true;
  $('result-panel').hidden = true;
  $('run-btn').disabled = true;
  $('join-note').textContent = t('vl.join_left_note');
  populatePullCols(true);
})();
