/* SheetFeather — 온라인 표 뷰어 · 빠른 편집기
 * 붙여넣기/업로드 · 셀 편집 · 컬럼 정렬(오름/내림) · 실시간 검색 · 찾기/바꾸기(대소문자) ·
 * 행열 뒤집기(Transpose) · 열 삭제 · 행 추가/삭제 · 실행 취소/다시 실행 · 시트 선택 ·
 * 페이지네이션(100행 단위) · 원본 타입(숫자·날짜·불리언) 보존 · XLSX/CSV 저장 (100% 브라우저 로컬) */
(function () {
  'use strict';
  var $ = SF.$;
  var t = SF.t;
  var PAGE_SIZE = 100;
  var HISTORY_MAX = 30;

  var state = {
    name: '', kind: 'csv', fromText: false,
    sheets: [],          /* [{ name, rawAoa, doc, undo:[], redo:[] }] */
    sheetIdx: 0,
    ordered: [],         /* 현재 정렬 순서의 행 객체 목록 */
    view: [],            /* 검색 필터를 적용해 화면에 표시할 ordered 인덱스 */
    useHeader: true,
    filter: '',
    page: 0
  };
  var editing = null;    /* { td, pushed } — 셀 편집 세션(히스토리 1단계) */

  function doc() { return state.sheets[state.sheetIdx].doc; }
  function cur() { return state.sheets[state.sheetIdx]; }

  /* ── 타입 표시 · 변환 ───────────────────────────────── */
  function pad2(n) { return (n < 10 ? '0' : '') + n; }

  function fmtDate(d) {
    var s = d.getFullYear() + '-' + pad2(d.getMonth() + 1) + '-' + pad2(d.getDate());
    if (d.getHours() || d.getMinutes() || d.getSeconds()) {
      s += ' ' + pad2(d.getHours()) + ':' + pad2(d.getMinutes());
      if (d.getSeconds()) s += ':' + pad2(d.getSeconds());
    }
    return s;
  }

  function rawToDisplay(v) {
    if (v === null || v === undefined) return '';
    if (v instanceof Date) return fmtDate(v);
    if (typeof v === 'boolean') return v ? 'TRUE' : 'FALSE';
    return String(v);
  }

  /* 사용자가 고친 문자열을 저장할 값으로 — 원본 셀 타입이 숫자/불리언/날짜면 같은 타입으로 복원 */
  function coerceEdited(origRaw, text) {
    var s = String(text == null ? '' : text);
    var trimmed = s.trim();
    if (typeof origRaw === 'number') {
      var plain = trimmed.replace(/,/g, '');
      if (plain !== '' && /^[-+]?(\d+\.?\d*|\.\d+)([eE][-+]?\d+)?$/.test(plain)) {
        var n = Number(plain);
        if (isFinite(n)) return n;
      }
      return s;
    }
    if (typeof origRaw === 'boolean') {
      var low = trimmed.toLowerCase();
      if (low === 'true') return true;
      if (low === 'false') return false;
      return s;
    }
    if (origRaw instanceof Date) {
      var m = trimmed.match(/^(\d{4})[-./](\d{1,2})[-./](\d{1,2})(?:[ T](\d{1,2}):(\d{2})(?::(\d{2}))?)?$/);
      if (m) {
        var dt = new Date(Number(m[1]), Number(m[2]) - 1, Number(m[3]),
          m[4] ? Number(m[4]) : 0, m[5] ? Number(m[5]) : 0, m[6] ? Number(m[6]) : 0);
        if (!isNaN(dt.getTime())) return dt;
      }
      return s;
    }
    return s;
  }

  function makeDoc(rawAoa, sheetName) {
    var rows = rawAoa && rawAoa.length ? rawAoa : [['']];
    var width = 0;
    rows.forEach(function (r) { if (r.length > width) width = r.length; });
    var out = rows.map(function (r) {
      var cells = [], raw = [], orig = [], dirty = [];
      for (var c = 0; c < width; c++) {
        var v = r[c];
        if (v === undefined || v === null) v = '';
        raw.push(v);
        var s = rawToDisplay(v);
        cells.push(s); orig.push(s); dirty.push(false);
      }
      return { cells: cells, raw: raw, orig: orig, dirty: dirty };
    });
    return { rows: out, colCount: width, sortCol: -1, sortDir: 0, edited: 0, checked: {}, hidden: {}, sheetName: sheetName || '' };
  }

  /* 숨김 열을 제외한 실제 열 번호 목록 */
  function visibleCols(d) {
    var out = [];
    for (var c = 0; c < d.colCount; c++) if (!d.hidden[c]) out.push(c);
    return out;
  }

  function hiddenCount(d) {
    var n = 0;
    for (var c = 0; c < d.colCount; c++) if (d.hidden[c]) n++;
    return n;
  }

  function updateColumnButtons() {
    var sb = $('show-cols-btn');
    if (!sb) return;
    sb.disabled = !(state.sheets.length && doc() && hiddenCount(doc()) > 0);
  }

  function emptyRow(width) {
    var cells = [], raw = [], orig = [], dirty = [];
    for (var c = 0; c < width; c++) { cells.push(''); raw.push(''); orig.push(''); dirty.push(false); }
    return { cells: cells, raw: raw, orig: orig, dirty: dirty };
  }

  /* ── 히스토리 (Undo / Redo) ─────────────────────────── */
  function snapshot() {
    var d = doc();
    return {
      rows: d.rows.map(function (r) {
        return { cells: r.cells.slice(), raw: r.raw.slice(), orig: r.orig.slice(), dirty: r.dirty.slice() };
      }),
      colCount: d.colCount, sortCol: d.sortCol, sortDir: d.sortDir, edited: d.edited,
      checked: cloneChecked(d.checked), hidden: cloneChecked(d.hidden), page: state.page
    };
  }

  function cloneChecked(o) {
    var out = {};
    for (var k in o) if (Object.prototype.hasOwnProperty.call(o, k) && o[k]) out[k] = true;
    return out;
  }

  function recordSnapshot(snap) {
    var S = cur();
    S.undo.push(snap);
    if (S.undo.length > HISTORY_MAX) S.undo.shift();
    S.redo.length = 0;
    updateHistoryButtons();
  }

  function pushHistory() {
    var S = cur();
    if (!S || !S.doc) return;
    recordSnapshot(snapshot());
  }

  function applySnapshot(snap) {
    var S = cur();
    S.doc = {
      rows: snap.rows.map(function (r) {
        return { cells: r.cells.slice(), raw: r.raw.slice(), orig: r.orig.slice(), dirty: r.dirty.slice() };
      }),
      colCount: snap.colCount, sortCol: snap.sortCol, sortDir: snap.sortDir, edited: snap.edited,
      checked: cloneChecked(snap.checked), hidden: cloneChecked(snap.hidden || {}), sheetName: S.name
    };
    state.page = snap.page || 0;
    render();
  }

  function updateHistoryButtons() {
    var ub = $('undo-btn'), rb = $('redo-btn');
    if (!state.sheets.length) { if (ub) ub.disabled = true; if (rb) rb.disabled = true; return; }
    var S = cur();
    if (ub) ub.disabled = !S.undo.length;
    if (rb) rb.disabled = !S.redo.length;
  }

  function undo() {
    if (!state.sheets.length) return;
    var S = cur();
    if (!S.undo.length) return;
    S.redo.push(snapshot());
    var snap = S.undo.pop();
    applySnapshot(snap);
    SF.setStatus(t('ed.undoDone'), 'ok');
    updateHistoryButtons();
  }

  function redo() {
    if (!state.sheets.length) return;
    var S = cur();
    if (!S.redo.length) return;
    S.undo.push(snapshot());
    if (S.undo.length > HISTORY_MAX) S.undo.shift();
    var snap = S.redo.pop();
    applySnapshot(snap);
    SF.setStatus(t('ed.redoDone'), 'ok');
    updateHistoryButtons();
  }

  /* ── 파일 · 텍스트 열기 ─────────────────────────────── */
  function aoaToRaw(aoa) {
    return (aoa || []).map(function (r) { return r.map(function (v) { return v == null ? '' : String(v); }); });
  }

  function fillSheetSelect() {
    var sel = $('sheet-select'), field = $('sheet-field');
    if (!sel) return;
    sel.textContent = '';
    state.sheets.forEach(function (sh, i) {
      var o = document.createElement('option');
      o.value = String(i);
      o.textContent = sh.name;
      sel.appendChild(o);
    });
    sel.value = String(state.sheetIdx);
    if (field) field.hidden = state.sheets.length <= 1;
  }

  function activateSheet(idx, isInit) {
    state.sheetIdx = idx;
    var S = state.sheets[idx];
    if (!S.doc) S.doc = makeDoc(S.rawAoa, S.name);
    state.page = 0;
    var sel = $('sheet-select');
    if (sel) sel.value = String(idx);
    render();
    updateHistoryButtons();
    if (!isInit) SF.setStatus(t('ed.sheetChanged', { name: S.name }), 'ok');
  }

  function loadRes(res, fromText) {
    var defaultSheet = t('ed.sampleSheet');
    var srcs = (res.sheets && res.sheets.length) ? res.sheets : [{ name: defaultSheet, aoa: [['']] }];
    state.name = res.name || 'table.csv';
    state.kind = res.kind || 'csv';
    state.fromText = !!fromText;
    state.sheets = srcs.map(function (sh) {
      return {
        name: fromText ? defaultSheet : (sh.name || defaultSheet),
        rawAoa: sh.rawAoa || aoaToRaw(sh.aoa),
        doc: null, undo: [], redo: []
      };
    });
    state.sheetIdx = 0;
    state.useHeader = $('use-header').checked;
    state.filter = '';
    state.page = 0;
    editing = null;
    if ($('search-input')) $('search-input').value = '';
    if ($('search-count')) $('search-count').textContent = '';
    fillSheetSelect();
    activateSheet(0, true);
    $('editor-panel').hidden = false;
    $('result-panel').hidden = true;
    ['save-xlsx', 'save-all-xlsx', 'save-csv', 'reset-btn'].forEach(function (id) { if ($(id)) $(id).disabled = false; });
    $('file-name').textContent = state.name;
    $('editor-meta').textContent = state.kind === 'csv' ? 'CSV' : 'XLSX';
  }

  function loadFile(file) {
    if (!file) return;
    SF.setStatus(t('ed.reading'), 'busy');
    SF.readTable(file, { raw: true }).then(function (res) {
      loadRes(res, false);
      SF.setStatus(t('ed.readOk'), 'ok');
    }).catch(function (err) {
      SF.setStatus(err.message || t('c.readErr'), 'error');
    });
  }

  function loadText(text, name, isSample) {
    try {
      loadRes(SF.tableFromText(text, name), true);
      SF.setStatus(t(isSample ? 'ed.sampleOk' : 'ed.pastedOk'), 'ok');
    } catch (err) {
      SF.setStatus((err && err.message) || t('c.readErr'), 'error');
    }
  }

  SF.bindDrop($('drop'), $('file-input'), function (files) { loadFile(files[0]); }, { multiple: false });
  SF.bindRedownload();
  SF.bindPasteAndSample('editor', loadText);

  /* ── 셀 편집 상태 ───────────────────────────────────── */
  function setDirty(row, c) {
    var now = row.cells[c] !== row.orig[c];
    if (now !== row.dirty[c]) {
      doc().edited += now ? 1 : -1;
      row.dirty[c] = now;
    }
  }

  function resetSort() { var d = doc(); d.sortCol = -1; d.sortDir = 0; }

  function cmpValues(a, b) {
    var sa = String(a == null ? '' : a).trim();
    var sb = String(b == null ? '' : b).trim();
    if (sa === '' && sb === '') return 0;
    if (sa === '') return 1;
    if (sb === '') return -1;
    var na = Number(sa.replace(/,/g, '')), nb = Number(sb.replace(/,/g, ''));
    if (!isNaN(na) && !isNaN(nb) && /^[-+]?[\d.,]+$/.test(sa) && /^[-+]?[\d.,]+$/.test(sb)) return na - nb;
    return sa.localeCompare(sb, undefined, { numeric: true, sensitivity: 'base' });
  }

  function ordered() {
    var d = doc();
    var rows = d.rows;
    if (!rows.length) { state.ordered = []; return; }
    var head = state.useHeader ? rows.slice(0, 1) : [];
    var data = rows.slice(state.useHeader ? 1 : 0);
    if (d.sortDir !== 0 && d.sortCol >= 0) {
      var dir = d.sortDir, col = d.sortCol;
      data = data.map(function (row, idx) { return { row: row, idx: idx }; });
      data.sort(function (x, y) {
        var r = cmpValues(x.row.cells[col], y.row.cells[col]);
        return r !== 0 ? r * dir : x.idx - y.idx;
      });
      data = data.map(function (o) { return o.row; });
    }
    state.ordered = head.concat(data);
  }

  function applyFilter() {
    var q = String(state.filter || '').trim();
    var start = state.useHeader ? 1 : 0;
    var list = [];
    for (var i = start; i < state.ordered.length; i++) {
      if (!q) { list.push(i); continue; }
      var row = state.ordered[i];
      var hay = row.cells.join('\u0001').toLowerCase();
      if (hay.indexOf(q.toLowerCase()) >= 0) list.push(i);
    }
    state.view = list;
  }

  function headerLabel(c) {
    var d = doc();
    if (state.useHeader && d.rows[0]) {
      var v = String(d.rows[0].cells[c] == null ? '' : d.rows[0].cells[c]).trim();
      if (v) return v;
    }
    return t('ed.colHeaderDefault', { n: c + 1 });
  }

  function findText() { return String(($('find-text') && $('find-text').value) || ''); }
  function caseSensitive() { return !!($('case-sensitive') && $('case-sensitive').checked); }

  /* ── 렌더링 ─────────────────────────────────────────── */
  function render() {
    var d = doc();
    editing = null;
    ordered();
    applyFilter();

    var totalView = state.view.length;
    var totalPages = Math.max(1, Math.ceil(totalView / PAGE_SIZE));
    if (state.page > totalPages - 1) state.page = totalPages - 1;
    if (state.page < 0) state.page = 0;
    var pageStart = state.page * PAGE_SIZE;
    var pageEnd = Math.min(totalView, pageStart + PAGE_SIZE);

    var grid = $('editor-grid');
    grid.textContent = '';
    var table = document.createElement('table');
    table.className = 'data-grid ed-grid';

    /* ── 헤더 ── */
    var thead = document.createElement('thead');
    var htr = document.createElement('tr');
    var rnh = document.createElement('th');
    rnh.className = 'rn';
    rnh.textContent = '#';
    htr.appendChild(rnh);
    var vis = visibleCols(d);
    for (var vc = 0; vc < vis.length; vc++) {
      var c = vis[vc];
      var th = document.createElement('th');
      th.setAttribute('data-c', String(c));
      var cls = '';
      if (d.sortCol === c && d.sortDir === 1) cls = 'sorted-asc';
      else if (d.sortCol === c && d.sortDir === -1) cls = 'sorted-desc';
      if (cls) th.className = cls;
      var wrap = document.createElement('div');
      wrap.className = 'ed-th-in';

      var chk = document.createElement('input');
      chk.type = 'checkbox';
      chk.className = 'col-check';
      chk.setAttribute('data-c', String(c));
      chk.setAttribute('aria-label', t('ed.selectCol'));
      chk.checked = !!d.checked[c];
      chk.addEventListener('change', function (e) {
        var cc = Number(e.target.getAttribute('data-c'));
        if (e.target.checked) doc().checked[cc] = true; else delete doc().checked[cc];
      });
      wrap.appendChild(chk);

      var lab = headerLabel(c);
      var sortBtn = document.createElement('button');
      sortBtn.type = 'button';
      sortBtn.className = 'col-sort';
      sortBtn.setAttribute('data-c', String(c));
      sortBtn.setAttribute('aria-label', t('ed.sortCol', { name: lab }));
      sortBtn.textContent = lab;
      var ind = document.createElement('span');
      ind.className = 'sort-ind';
      ind.setAttribute('aria-hidden', 'true');
      ind.textContent = (d.sortCol === c && d.sortDir === 1) ? ' ▲' : (d.sortCol === c && d.sortDir === -1) ? ' ▼' : '';
      sortBtn.appendChild(ind);
      sortBtn.addEventListener('click', function (e) {
        var cc = Number(e.currentTarget.getAttribute('data-c'));
        sortBy(cc);
      });
      wrap.appendChild(sortBtn);

      var delBtn = document.createElement('button');
      delBtn.type = 'button';
      delBtn.className = 'col-del';
      delBtn.setAttribute('data-c', String(c));
      delBtn.setAttribute('aria-label', t('ed.delCol', { name: lab }));
      delBtn.textContent = '✕';
      delBtn.addEventListener('click', function (e) {
        var cc = Number(e.currentTarget.getAttribute('data-c'));
        deleteColumns([cc]);
      });
      wrap.appendChild(delBtn);

      th.appendChild(wrap);
      htr.appendChild(th);
    }
    var actH = document.createElement('th');
    actH.className = 'ed-rowact-h';
    actH.setAttribute('aria-hidden', 'true');
    htr.appendChild(actH);
    thead.appendChild(htr);
    table.appendChild(thead);

    /* ── 본문 (현재 페이지 행만) ── */
    var ft = findText();
    var cs = caseSensitive();
    var ftLow = ft.toLowerCase();
    var tbody = document.createElement('tbody');
    for (var vi = pageStart; vi < pageEnd; vi++) {
      var ri = state.view[vi];
      var row = state.ordered[ri];
      var tr = document.createElement('tr');
      var rn = document.createElement('td');
      rn.className = 'rn';
      rn.textContent = String(vi + 1);
      tr.appendChild(rn);
      for (var vj = 0; vj < vis.length; vj++) {
        var j = vis[vj];
        var td = document.createElement('td');
        var val = row.cells[j] == null ? '' : String(row.cells[j]);
        td.className = 'ed-cell' + (row.dirty[j] ? ' ed-dirty' : '');
        if (ft) {
          var hay = cs ? val : val.toLowerCase();
          var needle = cs ? ft : ftLow;
          if (hay.indexOf(needle) >= 0) td.className += ' ed-hit';
        }
        td.setAttribute('contenteditable', 'true');
        td.setAttribute('spellcheck', 'false');
        td.setAttribute('data-r', String(ri));
        td.setAttribute('data-c', String(j));
        td.textContent = val;
        td.addEventListener('input', onCellInput);
        td.addEventListener('keydown', onCellKey);
        td.addEventListener('focus', onCellFocus);
        tr.appendChild(td);
      }
      var actTd = document.createElement('td');
      actTd.className = 'ed-rowact';
      var rd = document.createElement('button');
      rd.type = 'button';
      rd.className = 'row-del';
      rd.setAttribute('data-r', String(ri));
      rd.setAttribute('aria-label', t('ed.delRowN', { n: vi + 1 }));
      rd.title = t('ed.delRow');
      rd.textContent = '✕';
      rd.addEventListener('click', function (e) {
        deleteRow(Number(e.currentTarget.getAttribute('data-r')));
      });
      actTd.appendChild(rd);
      tr.appendChild(actTd);
      tbody.appendChild(tr);
    }
    table.appendChild(tbody);
    grid.appendChild(table);

    /* ── 페이지네이션 · 캡션 · 정보 ── */
    var pi = $('page-info');
    if (pi) pi.textContent = t('ed.pageInfo', { page: state.page + 1, pages: totalPages, total: SF.fmtNum(totalView) });
    var prev = $('page-prev'), next = $('page-next');
    if (prev) prev.disabled = state.page <= 0;
    if (next) next.disabled = state.page >= totalPages - 1;

    var total = Math.max(0, d.rows.length - (state.useHeader ? 1 : 0));
    var capEl = $('editor-cap');
    if (capEl) {
      if (state.filter.trim()) {
        capEl.textContent = t('ed.capFiltered', { shown: SF.fmtNum(totalView), total: SF.fmtNum(total) });
      } else if (totalView) {
        capEl.textContent = t('ed.capPage', { from: SF.fmtNum(pageStart + 1), to: SF.fmtNum(pageEnd), total: SF.fmtNum(totalView) });
      } else {
        capEl.textContent = t('ed.cap_empty');
      }
    }
    var sc = $('search-count');
    if (sc) sc.textContent = state.filter.trim() ? (totalView ? t('ed.filterCount', { n: SF.fmtNum(totalView) }) : t('ed.noMatch')) : '';

    updateInfo();
    updateHistoryButtons();
    updateColumnButtons();
  }

  function updateInfo() {
    var d = doc();
    var total = Math.max(0, d.rows.length - (state.useHeader ? 1 : 0));
    SF.infoGrid('info-grid', [
      [t('ed.infoSource'), state.kind === 'csv' ? 'CSV' : 'Excel (XLSX)'],
      [t('ed.infoSheet'), cur().name],
      [t('ed.statsRows'), SF.fmtNum(total)],
      [t('ed.statsCols'), SF.fmtNum(d.colCount)],
      [t('ed.statsHidden'), SF.fmtNum(hiddenCount(d))],
      [t('ed.statsShown'), SF.fmtNum(state.view.length)],
      [t('ed.statsEdited'), SF.fmtNum(d.edited)]
    ]);
    var fm = $('file-meta');
    if (fm) fm.textContent = t('ed.fileMeta', { kind: state.kind === 'csv' ? 'CSV' : 'Excel (XLSX)', rows: SF.fmtNum(d.rows.length), cols: SF.fmtNum(d.colCount) });
    var hn = $('hidden-info');
    if (hn) hn.textContent = hiddenCount(d) ? t('ed.hiddenInfo', { n: SF.fmtNum(hiddenCount(d)) }) : '';
  }

  function onCellFocus(e) {
    var el = e.currentTarget;
    editing = { td: el, pushed: false };
    window.__sfEditCell = { r: Number(el.getAttribute('data-r')), c: Number(el.getAttribute('data-c')) };
  }

  function onCellInput(e) {
    var td = e.currentTarget;
    var ri = Number(td.getAttribute('data-r'));
    var c = Number(td.getAttribute('data-c'));
    var row = state.ordered[ri];
    if (!row) return;
    var val = td.innerText.replace(/\r\n|\r|\n/g, ' ').replace(/\u00A0/g, ' ');
    if (row.cells[c] !== val) {
      if (!editing || editing.td !== td || !editing.pushed) {
        pushHistory();
        if (editing && editing.td === td) editing.pushed = true;
      }
      row.cells[c] = val;
      setDirty(row, c);
    } else {
      setDirty(row, c);
    }
    if (row.dirty[c]) td.className = td.className.indexOf('ed-dirty') < 0 ? td.className + ' ed-dirty' : td.className;
    else td.className = td.className.replace(/\s*ed-dirty/g, '');
    updateInfo();
  }

  function focusCell(r, c) {
    var sel = '#editor-grid td.ed-cell[data-r="' + r + '"][data-c="' + c + '"]';
    var el = document.querySelector(sel);
    if (el) { el.focus(); return true; }
    return false;
  }

  function focusViewPos(pos, col) {
    if (pos < 0 || pos >= state.view.length) return false;
    var wantPage = Math.floor(pos / PAGE_SIZE);
    if (wantPage !== state.page) {
      state.page = wantPage;
      render();
    }
    return focusCell(state.view[pos], col);
  }

  function onCellKey(e) {
    var td = e.currentTarget;
    var r = Number(td.getAttribute('data-r'));
    var c = Number(td.getAttribute('data-c'));
    var visKeys = visibleCols(doc());
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault();
      var pos = state.view.indexOf(r);
      for (var k = pos + 1; k < state.view.length; k++) {
        if (focusViewPos(k, c)) return;
      }
      td.blur();
    } else if (e.key === 'Tab') {
      e.preventDefault();
      var p = state.view.indexOf(r);
      var step = e.shiftKey ? -1 : 1;
      var at = visKeys.indexOf(c);
      if (at < 0) at = 0;
      var next = at + step;
      if (next >= visKeys.length) { next = 0; p += 1; }
      else if (next < 0) { next = visKeys.length - 1; p -= 1; }
      if (p >= 0 && p < state.view.length) focusViewPos(p, visKeys[next]);
    } else if (e.key === 'Escape') {
      td.blur();
    }
  }

  /* ── 편집 동작 ──────────────────────────────────────── */
  function sortBy(c) {
    var d = doc();
    pushHistory();
    if (d.sortCol !== c) { d.sortCol = c; d.sortDir = 1; }
    else if (d.sortDir === 1) d.sortDir = -1;
    else { d.sortCol = -1; d.sortDir = 0; }
    state.page = 0;
    render();
    var msg = d.sortDir === 1 ? t('ed.sortedAsc') : d.sortDir === -1 ? t('ed.sortedDesc') : '';
    $('editor-meta').textContent = msg ? headerLabel(c) + ' · ' + msg : (state.kind === 'csv' ? 'CSV' : 'XLSX');
  }

  function replaceAll() {
    var ft = findText();
    if (!ft) { SF.setStatus(t('ed.findEmpty'), 'error'); return; }
    var rep = ($('replace-text') && $('replace-text').value) || '';
    var re = new RegExp(SF.escRe(ft), caseSensitive() ? 'g' : 'gi');
    var d = doc();
    var snap = snapshot();
    var count = 0;
    var vis = visibleCols(d);
    d.rows.forEach(function (row) {
      for (var vi = 0; vi < vis.length; vi++) {
        var c = vis[vi];
        var v = row.cells[c] == null ? '' : String(row.cells[c]);
        var matches = v.match(re);
        if (matches && matches.length) {
          count += matches.length;
          row.cells[c] = v.replace(re, function () { return rep; });
          setDirty(row, c);
        }
      }
    });
    if (count) {
      recordSnapshot(snap);
      render();
      SF.setStatus(t('ed.replaceDone', { n: SF.fmtNum(count) }), 'ok');
    } else {
      SF.setStatus(t('ed.replaceNone'), 'error');
    }
  }

  function transpose() {
    var d = doc();
    var base = d.rows;
    var vis = visibleCols(d);
    var cols = vis.length;
    var n = base.length;
    pushHistory();
    var out = [];
    for (var vi = 0; vi < vis.length; vi++) {
      var c = vis[vi];
      var cells = [], raw = [], orig = [], dirty = [];
      for (var r = 0; r < n; r++) {
        cells.push(base[r].cells[c]);
        raw.push(base[r].raw[c]);
        orig.push(base[r].orig[c]);
        dirty.push(base[r].dirty[c]);
      }
      out.push({ cells: cells, raw: raw, orig: orig, dirty: dirty });
    }
    d.rows = out;
    d.colCount = n;
    d.checked = {};
    d.hidden = {};
    d.sortCol = -1; d.sortDir = 0;
    state.page = 0;
    render();
    SF.setStatus(t('ed.transposed', { rows: SF.fmtNum(n), cols: SF.fmtNum(cols) }), 'ok');
  }

  function deleteColumns(list) {
    var d = doc();
    if (!list || !list.length) { SF.setStatus(t('ed.noCols'), 'error'); return; }
    if (list.length >= d.colCount) { SF.setStatus(t('ed.cantDeleteAll'), 'error'); return; }
    pushHistory();
    var drop = {};
    list.forEach(function (c) { drop[c] = true; });
    d.rows.forEach(function (row) {
      var cells = [], raw = [], orig = [], dirty = [];
      for (var c = 0; c < d.colCount; c++) {
        if (drop[c]) continue;
        cells.push(row.cells[c]); raw.push(row.raw[c]); orig.push(row.orig[c]); dirty.push(row.dirty[c]);
      }
      row.cells = cells; row.raw = raw; row.orig = orig; row.dirty = dirty;
    });
    var newHidden = {};
    var ni = 0;
    for (var oc = 0; oc < d.colCount; oc++) {
      if (drop[oc]) continue;
      if (d.hidden[oc]) newHidden[ni] = true;
      ni++;
    }
    d.hidden = newHidden;
    var e = 0;
    d.rows.forEach(function (row) { row.dirty.forEach(function (x) { if (x) e++; }); });
    d.edited = e;
    d.colCount -= list.length;
    d.checked = {};
    d.sortCol = -1; d.sortDir = 0;
    state.page = 0;
    render();
    SF.setStatus(t('ed.colsDeleted', { n: list.length }), 'ok');
  }

  function hideColumns(list) {
    var d = doc();
    if (!list || !list.length) { SF.setStatus(t('ed.noHideSel'), 'error'); return; }
    if (visibleCols(d).length - list.length < 1) { SF.setStatus(t('ed.cantHideAll'), 'error'); return; }
    pushHistory();
    list.forEach(function (c) { d.hidden[c] = true; });
    d.checked = {};
    if (d.hidden[d.sortCol]) { d.sortCol = -1; d.sortDir = 0; }
    render();
    SF.setStatus(t('ed.colsHidden', { n: SF.fmtNum(list.length) }), 'ok');
  }

  function showAllColumns() {
    var d = doc();
    if (!hiddenCount(d)) return;
    pushHistory();
    d.hidden = {};
    render();
    SF.setStatus(t('ed.colsShown'), 'ok');
  }

  function addRow() {
    var d = doc();
    pushHistory();
    d.rows.push(emptyRow(d.colCount));
    state.page = 1e9;   /* render에서 마지막 페이지로 보정 */
    render();
    SF.setStatus(t('ed.rowAdded'), 'ok');
  }

  function deleteRow(ri) {
    var d = doc();
    var row = state.ordered[ri];
    if (!row) return;
    var idx = d.rows.indexOf(row);
    if (idx < 0) return;
    pushHistory();
    row.dirty.forEach(function (x) { if (x) d.edited -= 1; });
    d.rows.splice(idx, 1);
    render();
    SF.setStatus(t('ed.rowDeleted'), 'ok');
  }

  /* ── 저장 ───────────────────────────────────────────── */
  /* 시트 하나의 표시 순서 행 목록(헤더·정렬 반영, 숨김 열은 제외) */
  function sortedRowsForDoc(S) {
    var d = S.doc;
    var rows = d.rows;
    if (!rows.length) return [];
    var head = state.useHeader ? rows.slice(0, 1) : [];
    var data = rows.slice(state.useHeader ? 1 : 0);
    if (d.sortDir !== 0 && d.sortCol >= 0) {
      var dir = d.sortDir, col = d.sortCol;
      data = data.map(function (row, idx) { return { row: row, idx: idx }; });
      data.sort(function (x, y) {
        var r = cmpValues(x.row.cells[col], y.row.cells[col]);
        return r !== 0 ? r * dir : x.idx - y.idx;
      });
      data = data.map(function (o) { return o.row; });
    }
    return head.concat(data);
  }

  function displayAoaForDoc(S) {
    var d = S.doc;
    var vis = visibleCols(d);
    return sortedRowsForDoc(S).map(function (row) {
      return vis.map(function (c) { return row.cells[c] == null ? '' : row.cells[c]; });
    });
  }

  function typedAoaForDoc(S) {
    var d = S.doc;
    var vis = visibleCols(d);
    return sortedRowsForDoc(S).map(function (row) {
      return vis.map(function (c) {
        if (!row.dirty[c] && c < row.raw.length) return row.raw[c];
        return coerceEdited(c < row.raw.length ? row.raw[c] : '', row.cells[c]);
      });
    });
  }

  function save(fmt) {
    var d = doc();
    if (!d.rows.length) { SF.setStatus(t('ed.noData'), 'error'); return; }
    try {
      var displayAoa = displayAoaForDoc(cur());
      var base = SF.sanitizeFileName(SF.baseName(state.name), 'table');
      var rows = displayAoa.length, cols = SF.aoaWidth(displayAoa);
      var label = fmt === 'xlsx' ? 'XLSX' : 'CSV';
      var bytes, outName, mime, sub;
      var hn = hiddenCount(d);
      var noteExtra = hn ? t('ed.hiddenExcluded', { n: SF.fmtNum(hn) }) : '';
      if (fmt === 'xlsx') {
        var typed = typedAoaForDoc(cur());
        bytes = SF.xlsxBytes([{ name: cur().name, aoa: typed }], { cellDates: true, protect: true });
        outName = base + '_edited.xlsx';
        mime = 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet';
        sub = t('ed.saveXlsxSub', { rows: SF.fmtNum(rows), cols: SF.fmtNum(cols), size: SF.fmtBytes(bytes.length) });
      } else {
        var safe = $('csv-safe') && $('csv-safe').checked;
        bytes = SF.csvBytes(displayAoa, { delimiter: ',', bom: true, safeFormula: safe });
        outName = base + '_edited.csv';
        mime = 'text/csv';
        sub = t('ed.saveCsvSub', { rows: SF.fmtNum(rows), cols: SF.fmtNum(cols), size: SF.fmtBytes(bytes.length) });
        if (safe && SF.countFormulaRisky(displayAoa)) noteExtra += ' · ' + t('c.csvSafeOn', { n: SF.fmtNum(SF.countFormulaRisky(displayAoa)) });
      }
      SF.setResult({
        bytes: bytes, name: outName, mime: mime, sub: sub,
        stats: [
          [t('ed.statsRows'), SF.fmtNum(rows)],
          [t('ed.statsCols'), SF.fmtNum(cols)],
          [t('ed.statsEdited'), SF.fmtNum(d.edited)]
        ],
        note: t('ed.editedNote', { n: SF.fmtNum(d.edited) }) + ' · ' + t('ed.saveWarnNote') + noteExtra
      });
      SF.download(bytes, outName, mime);
      SF.setStatus(t('ed.saveDone', { fmt: label }), 'ok');
    } catch (err) {
      SF.setStatus(String(err.message || err), 'error');
    }
  }

  /* 전체 시트를 원본 시트 이름 그대로 한 XLSX로 저장 (편집·정렬·숨김 반영) */
  function saveAll() {
    if (!state.sheets.length) { SF.setStatus(t('ed.noSheets'), 'error'); return; }
    try {
      var wbSheets = [];
      var editedTotal = 0, hiddenTotal = 0;
      state.sheets.forEach(function (S) {
        if (!S.doc) {
          wbSheets.push({ name: S.name, aoa: S.rawAoa });
        } else {
          wbSheets.push({ name: S.name, aoa: typedAoaForDoc(S) });
          editedTotal += S.doc.edited;
          hiddenTotal += hiddenCount(S.doc);
        }
      });
      var bytes = SF.sheetsToXLSX(wbSheets, { cellDates: true, protect: true });
      var base = SF.sanitizeFileName(SF.baseName(state.name), 'table');
      var outName = base + '_edited_all.xlsx';
      var mime = 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet';
      SF.setResult({
        bytes: bytes, name: outName, mime: mime,
        sub: t('ed.saveAllSub', { n: SF.fmtNum(wbSheets.length), size: SF.fmtBytes(bytes.length) }),
        stats: [
          [t('ed.infoSheet'), SF.fmtNum(wbSheets.length)],
          [t('ed.statsEdited'), SF.fmtNum(editedTotal)],
          [t('ed.statsHidden'), SF.fmtNum(hiddenTotal)]
        ],
        note: t('ed.saveAllNote')
      });
      SF.download(bytes, outName, mime);
      SF.setStatus(t('ed.savedAll', { n: SF.fmtNum(wbSheets.length) }), 'ok');
    } catch (err) {
      SF.setStatus(String(err.message || err), 'error');
    }
  }

  /* ── 이벤트 연결 ────────────────────────────────────── */
  SF.on('use-header', 'change', function () {
    if ($('editor-panel').hidden) return;
    state.useHeader = $('use-header').checked;
    state.page = 0;
    render();
  });

  SF.on('search-input', 'input', function () {
    if ($('editor-panel').hidden) return;
    state.filter = $('search-input').value || '';
    state.page = 0;
    render();
  });

  SF.on('sheet-select', 'change', function () {
    if ($('editor-panel').hidden || !state.sheets.length) return;
    var idx = Number($('sheet-select').value) || 0;
    if (idx === state.sheetIdx) return;
    activateSheet(idx, false);
  });

  SF.on('page-prev', 'click', function () {
    if ($('editor-panel').hidden) return;
    if (state.page > 0) { state.page -= 1; render(); }
  });
  SF.on('page-next', 'click', function () {
    if ($('editor-panel').hidden) return;
    state.page += 1;
    render();
  });
  SF.on('undo-btn', 'click', function () { if (!$('editor-panel').hidden) undo(); });
  SF.on('redo-btn', 'click', function () { if (!$('editor-panel').hidden) redo(); });
  SF.on('add-row-btn', 'click', function () { if (!$('editor-panel').hidden) addRow(); });

  SF.on('replace-all-btn', 'click', replaceAll);
  SF.on('find-text', 'input', function () { if ($('editor-panel').hidden) return; render(); });
  SF.on('case-sensitive', 'change', function () { if ($('editor-panel').hidden) return; render(); });
  SF.on('transpose-btn', 'click', function () { if (!$('editor-panel').hidden) transpose(); });
  SF.on('delete-cols-btn', 'click', function () {
    if ($('editor-panel').hidden) return;
    var ch = doc().checked;
    var list = Object.keys(ch).filter(function (k) { return ch[k]; }).map(Number).sort(function (a, b) { return a - b; });
    deleteColumns(list);
  });
  SF.on('hide-cols-btn', 'click', function () {
    if ($('editor-panel').hidden) return;
    var ch = doc().checked;
    var list = Object.keys(ch).filter(function (k) { return ch[k]; }).map(Number).sort(function (a, b) { return a - b; });
    hideColumns(list);
  });
  SF.on('show-cols-btn', 'click', function () {
    if ($('editor-panel').hidden) return;
    showAllColumns();
  });
  SF.on('save-xlsx', 'click', function () { save('xlsx'); });
  SF.on('save-csv', 'click', function () { save('csv'); });
  SF.on('save-all-xlsx', 'click', function () { saveAll(); });
  SF.on('reset-btn', 'click', function () {
    if (!state.sheets.length) return;
    var S = cur();
    pushHistory();
    S.doc = makeDoc(S.rawAoa, S.name);
    state.page = 0;
    render();
    SF.setStatus(t('ed.resetDone'), 'ok');
  });

  /* Ctrl+Z / Ctrl+Y / Ctrl+Shift+Z (그리드·본문에서) */
  document.addEventListener('keydown', function (e) {
    var panel = $('editor-panel');
    if (!panel || panel.hidden) return;
    if (!(e.ctrlKey || e.metaKey)) return;
    var k = (e.key || '').toLowerCase();
    if (k !== 'z' && k !== 'y') return;
    var tgt = e.target;
    if (tgt && (tgt.tagName === 'INPUT' || tgt.tagName === 'TEXTAREA')) return;
    if (k === 'y' || (k === 'z' && e.shiftKey)) { e.preventDefault(); redo(); }
    else { e.preventDefault(); undo(); }
  });

  $('editor-panel').hidden = true;
  $('result-panel').hidden = true;
  if ($('run-btn')) $('run-btn').disabled = true;
})();
