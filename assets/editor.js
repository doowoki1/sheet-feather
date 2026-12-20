/* SheetFeather — 온라인 표 뷰어 · 빠른 편집기
 * 붙여넣기/업로드 · 셀 편집 · 컬럼 정렬(오름/내림) · 실시간 검색 · 찾기/바꾸기(대소문자) ·
 * 행열 뒤집기(Transpose) · 선택 열 삭제 · XLSX/CSV 저장 (100% 브라우저 로컬) */
(function () {
  'use strict';
  var $ = SF.$;
  var t = SF.t;
  var MAX_ROWS = 500;

  var state = {
    name: '', kind: 'csv', colCount: 0,
    base: [],            /* { cells:[], orig:[], dirty:[] } — 저장 순서(정렬 전) */
    ordered: [],         /* 현재 정렬 순서의 행 객체 목록 */
    view: [],            /* 검색 필터를 적용해 화면에 표시할 ordered 인덱스 */
    original: [],        /* 처음 불러온 2차원 배열 (되돌리기용) */
    useHeader: true,
    sortCol: -1, sortDir: 0,   /* sortDir: 1 오름, -1 내림, 0 없음 */
    filter: '',
    edited: 0,
    checked: {}
  };

  SF.bindDrop($('drop'), $('file-input'), function (files) { loadFile(files[0]); }, { multiple: false });
  SF.bindRedownload();
  SF.bindPasteAndSample('editor', loadText);

  function cloneMeta(aoa) {
    var rows = SF.normalizeAoa(aoa || []);
    if (!rows.length) rows = [['']];
    var width = SF.aoaWidth(rows);
    return rows.map(function (r) {
      var cells = [];
      for (var c = 0; c < width; c++) cells.push(r[c] == null ? '' : String(r[c]));
      return { cells: cells.slice(), orig: cells.slice(), dirty: cells.map(function () { return false; }) };
    });
  }

  function loadRes(res) {
    state.name = res.name || 'table.csv';
    state.kind = res.kind || 'csv';
    state.base = cloneMeta(res.sheets[res.sheetIdx || 0].aoa);
    state.colCount = SF.aoaWidth(res.sheets[res.sheetIdx || 0].aoa);
    state.original = state.base.map(function (row) { return row.orig.slice(); });
    state.useHeader = $('use-header').checked;
    state.sortCol = -1; state.sortDir = 0;
    state.filter = ''; state.edited = 0; state.checked = {};
    if ($('search-input')) $('search-input').value = '';
    if ($('search-count')) $('search-count').textContent = '';
    $('editor-panel').hidden = false;
    $('result-panel').hidden = true;
    ['save-xlsx', 'save-csv', 'reset-btn'].forEach(function (id) { if ($(id)) $(id).disabled = false; });
    $('file-name').textContent = state.name;
    $('file-meta').textContent = t('ed.fileMeta', { kind: state.kind === 'csv' ? 'CSV' : 'Excel (XLSX)', rows: SF.fmtNum(state.base.length), cols: SF.fmtNum(state.colCount) });
    $('editor-meta').textContent = state.kind === 'csv' ? 'CSV' : 'XLSX';
    ordered(); render();
  }

  function loadFile(file) {
    if (!file) return;
    SF.setStatus(t('ed.reading'), 'busy');
    SF.readTable(file, {}).then(function (res) {
      res.sheetIdx = 0;
      loadRes(res);
      SF.setStatus(t('ed.readOk'), 'ok');
    }).catch(function (err) {
      SF.setStatus(err.message || t('c.readErr'), 'error');
    });
  }

  function loadText(text, name, isSample) {
    try {
      loadRes(SF.tableFromText(text, name));
      SF.setStatus(t(isSample ? 'ed.sampleOk' : 'ed.pastedOk'), 'ok');
    } catch (err) {
      SF.setStatus((err && err.message) || t('c.readErr'), 'error');
    }
  }

  function setDirty(row, c) {
    var now = row.cells[c] !== row.orig[c];
    if (now !== row.dirty[c]) {
      state.edited += now ? 1 : -1;
      row.dirty[c] = now;
    }
  }

  function resetSort() { state.sortCol = -1; state.sortDir = 0; }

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
    var start = state.useHeader ? 1 : 0;
    var head = state.useHeader ? state.base.slice(0, 1) : [];
    var data = state.base.slice(start);
    if (state.sortDir !== 0 && state.sortCol >= 0) {
      var dir = state.sortDir;
      data = data.map(function (row, idx) { return { row: row, idx: idx }; });
      data.sort(function (x, y) {
        var r = cmpValues(x.row.cells[state.sortCol], y.row.cells[state.sortCol]);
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
    if (state.useHeader && state.base[0]) {
      var v = String(state.base[0].cells[c] == null ? '' : state.base[0].cells[c]).trim();
      if (v) return v;
    }
    return t('ed.colHeaderDefault', { n: c + 1 });
  }

  function findText() { return String(($('find-text') && $('find-text').value) || ''); }
  function caseSensitive() { return !!($('case-sensitive') && $('case-sensitive').checked); }

  function render() {
    if (!state.base.length) return;
    ordered();
    applyFilter();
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
    for (var c = 0; c < state.colCount; c++) {
      var th = document.createElement('th');
      th.setAttribute('data-c', String(c));
      var cls = '';
      if (state.sortCol === c && state.sortDir === 1) cls = 'sorted-asc';
      else if (state.sortCol === c && state.sortDir === -1) cls = 'sorted-desc';
      if (cls) th.className = cls;
      var wrap = document.createElement('div');
      wrap.className = 'ed-th-in';

      var chk = document.createElement('input');
      chk.type = 'checkbox';
      chk.className = 'col-check';
      chk.setAttribute('data-c', String(c));
      chk.setAttribute('aria-label', t('ed.selectCol'));
      chk.checked = !!state.checked[c];
      chk.addEventListener('change', function (e) {
        var cc = Number(e.target.getAttribute('data-c'));
        if (e.target.checked) state.checked[cc] = true; else delete state.checked[cc];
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
      ind.textContent = (state.sortCol === c && state.sortDir === 1) ? ' ▲' : (state.sortCol === c && state.sortDir === -1) ? ' ▼' : '';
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
    thead.appendChild(htr);
    table.appendChild(thead);

    /* ── 본문 ── */
    var ft = findText();
    var cs = caseSensitive();
    var ftLow = ft.toLowerCase();
    var tbody = document.createElement('tbody');
    var shown = Math.min(state.view.length, MAX_ROWS);
    for (var vi = 0; vi < shown; vi++) {
      var ri = state.view[vi];
      var row = state.ordered[ri];
      var tr = document.createElement('tr');
      var rn = document.createElement('td');
      rn.className = 'rn';
      rn.textContent = String(vi + 1);
      tr.appendChild(rn);
      for (var j = 0; j < state.colCount; j++) {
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
        td.addEventListener('focus', function (e) {
          var el = e.currentTarget;
          window.__sfEditCell = { r: Number(el.getAttribute('data-r')), c: Number(el.getAttribute('data-c')) };
        });
        tr.appendChild(td);
      }
      tbody.appendChild(tr);
    }
    table.appendChild(tbody);
    grid.appendChild(table);

    /* ── 캡션 · 정보 · 검색 결과 ── */
    var total = state.ordered.length - (state.useHeader ? 1 : 0);
    $('editor-cap').textContent = state.filter.trim()
      ? t('ed.capFiltered', { shown: SF.fmtNum(state.view.length), total: SF.fmtNum(total) })
      : t('ed.cap', { total: SF.fmtNum(total), shown: SF.fmtNum(shown) });
    var sc = $('search-count');
    if (sc) sc.textContent = state.filter.trim() ? (state.view.length ? t('ed.filterCount', { n: SF.fmtNum(state.view.length) }) : t('ed.noMatch')) : '';
    SF.infoGrid('info-grid', [
      [t('ed.infoSource'), state.kind === 'csv' ? 'CSV' : 'Excel (XLSX)'],
      [t('ed.statsRows'), SF.fmtNum(total)],
      [t('ed.statsCols'), SF.fmtNum(state.colCount)],
      [t('ed.statsShown'), SF.fmtNum(state.filter.trim() ? state.view.length : shown)],
      [t('ed.statsEdited'), SF.fmtNum(state.edited)]
    ]);
  }

  function onCellInput(e) {
    var td = e.currentTarget;
    var ri = Number(td.getAttribute('data-r'));
    var c = Number(td.getAttribute('data-c'));
    var row = state.ordered[ri];
    if (!row) return;
    var val = td.innerText.replace(/\r\n|\r|\n/g, ' ').replace(/\u00A0/g, ' ');
    row.cells[c] = val;
    setDirty(row, c);
    if (row.dirty[c]) td.className = td.className.indexOf('ed-dirty') < 0 ? td.className + ' ed-dirty' : td.className;
    else td.className = td.className.replace(/\s*ed-dirty/g, '');
    SF.infoGrid('info-grid', [
      [t('ed.infoSource'), state.kind === 'csv' ? 'CSV' : 'Excel (XLSX)'],
      [t('ed.statsRows'), SF.fmtNum(state.ordered.length - (state.useHeader ? 1 : 0))],
      [t('ed.statsCols'), SF.fmtNum(state.colCount)],
      [t('ed.statsShown'), SF.fmtNum(state.filter.trim() ? state.view.length : Math.min(state.view.length, MAX_ROWS))],
      [t('ed.statsEdited'), SF.fmtNum(state.edited)]
    ]);
  }

  function focusCell(r, c) {
    var sel = '#editor-grid td.ed-cell[data-r="' + r + '"][data-c="' + c + '"]';
    var el = document.querySelector(sel);
    if (el) { el.focus(); return true; }
    return false;
  }

  function onCellKey(e) {
    var td = e.currentTarget;
    var r = Number(td.getAttribute('data-r'));
    var c = Number(td.getAttribute('data-c'));
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault();
      var pos = state.view.indexOf(r);
      for (var k = pos + 1; k < state.view.length; k++) {
        if (focusCell(state.view[k], c)) return;
      }
      td.blur();
    } else if (e.key === 'Tab') {
      e.preventDefault();
      var p = state.view.indexOf(r);
      var step = e.shiftKey ? -1 : 1;
      var col = c + step;
      if (col >= state.colCount) { col = 0; p += 1; }
      else if (col < 0) { col = state.colCount - 1; p -= 1; }
      if (p >= 0 && p < state.view.length) focusCell(state.view[p], col);
    } else if (e.key === 'Escape') {
      td.blur();
    }
  }

  function sortBy(c) {
    if (state.sortCol !== c) { state.sortCol = c; state.sortDir = 1; }
    else if (state.sortDir === 1) state.sortDir = -1;
    else { state.sortCol = -1; state.sortDir = 0; }
    render();
    var msg = state.sortDir === 1 ? t('ed.sortedAsc') : state.sortDir === -1 ? t('ed.sortedDesc') : '';
    $('editor-meta').textContent = msg ? headerLabel(c) + ' · ' + msg : (state.kind === 'csv' ? 'CSV' : 'XLSX');
  }

  function replaceAll() {
    var ft = findText();
    if (!ft) { SF.setStatus(t('ed.findEmpty'), 'error'); return; }
    var rep = ($('replace-text') && $('replace-text').value) || '';
    var re = new RegExp(SF.escRe(ft), caseSensitive() ? 'g' : 'gi');
    var count = 0;
    state.base.forEach(function (row) {
      for (var c = 0; c < state.colCount; c++) {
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
      render();
      SF.setStatus(t('ed.replaceDone', { n: SF.fmtNum(count) }), 'ok');
    } else {
      SF.setStatus(t('ed.replaceNone'), 'error');
    }
  }

  function transpose() {
    var base = state.base;
    var cols = state.colCount;
    var n = base.length;
    var out = [];
    for (var c = 0; c < cols; c++) {
      var cells = [], orig = [], dirty = [];
      for (var r = 0; r < n; r++) {
        cells.push(base[r].cells[c]);
        orig.push(base[r].orig[c]);
        dirty.push(base[r].dirty[c]);
      }
      out.push({ cells: cells, orig: orig, dirty: dirty });
    }
    state.base = out;
    state.colCount = n;
    state.checked = {};
    resetSort();
    render();
    SF.setStatus(t('ed.transposed', { rows: SF.fmtNum(n), cols: SF.fmtNum(cols) }), 'ok');
  }

  function deleteColumns(list) {
    if (!list || !list.length) { SF.setStatus(t('ed.noCols'), 'error'); return; }
    if (list.length >= state.colCount) { SF.setStatus(t('ed.cantDeleteAll'), 'error'); return; }
    var drop = {};
    list.forEach(function (c) { drop[c] = true; });
    state.base.forEach(function (row) {
      var cells = [], orig = [], dirty = [];
      for (var c = 0; c < state.colCount; c++) {
        if (drop[c]) continue;
        cells.push(row.cells[c]); orig.push(row.orig[c]); dirty.push(row.dirty[c]);
      }
      row.cells = cells; row.orig = orig; row.dirty = dirty;
    });
    var e = 0;
    state.base.forEach(function (row) { row.dirty.forEach(function (d) { if (d) e++; }); });
    state.edited = e;
    state.colCount -= list.length;
    state.checked = {};
    resetSort();
    render();
    SF.setStatus(t('ed.colsDeleted', { n: list.length }), 'ok');
  }

  function currentAoa() {
    ordered();
    return state.ordered.map(function (row) { return row.cells.slice(); });
  }

  function save(fmt) {
    if (!state.base.length) { SF.setStatus(t('ed.noData'), 'error'); return; }
    try {
      var aoa = currentAoa();
      var base = SF.sanitizeFileName(SF.baseName(state.name), 'table');
      var rows = aoa.length, cols = SF.aoaWidth(aoa);
      var label = fmt === 'xlsx' ? 'XLSX' : 'CSV';
      var bytes, outName, mime, sub;
      if (fmt === 'xlsx') {
        bytes = SF.xlsxBytes([{ name: t('ed.sampleSheet'), aoa: aoa }]);
        outName = base + '_edited.xlsx';
        mime = 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet';
        sub = t('ed.saveXlsxSub', { rows: SF.fmtNum(rows), cols: SF.fmtNum(cols), size: SF.fmtBytes(bytes.length) });
      } else {
        bytes = SF.csvBytes(aoa, { delimiter: ',', bom: true });
        outName = base + '_edited.csv';
        mime = 'text/csv';
        sub = t('ed.saveCsvSub', { rows: SF.fmtNum(rows), cols: SF.fmtNum(cols), size: SF.fmtBytes(bytes.length) });
      }
      SF.setResult({
        bytes: bytes, name: outName, mime: mime, sub: sub,
        stats: [
          [t('ed.statsRows'), SF.fmtNum(rows)],
          [t('ed.statsCols'), SF.fmtNum(cols)],
          [t('ed.statsEdited'), SF.fmtNum(state.edited)]
        ],
        note: t('ed.editedNote', { n: SF.fmtNum(state.edited) })
      });
      SF.download(bytes, outName, mime);
      SF.setStatus(t('ed.saveDone', { fmt: label }), 'ok');
    } catch (err) {
      SF.setStatus(String(err.message || err), 'error');
    }
  }

  SF.on('use-header', 'change', function () {
    if ($('editor-panel').hidden) return;
    state.useHeader = $('use-header').checked;
    render();
  });

  SF.on('search-input', 'input', function () {
    if ($('editor-panel').hidden) return;
    state.filter = $('search-input').value || '';
    render();
  });

  SF.on('replace-all-btn', 'click', replaceAll);
  SF.on('find-text', 'input', function () { if ($('editor-panel').hidden) return; render(); });
  SF.on('case-sensitive', 'change', function () { if ($('editor-panel').hidden) return; render(); });
  SF.on('transpose-btn', 'click', function () { if (!$('editor-panel').hidden) transpose(); });
  SF.on('delete-cols-btn', 'click', function () {
    if ($('editor-panel').hidden) return;
    var list = Object.keys(state.checked).filter(function (k) { return state.checked[k]; }).map(Number).sort(function (a, b) { return a - b; });
    deleteColumns(list);
  });
  SF.on('save-xlsx', 'click', function () { save('xlsx'); });
  SF.on('save-csv', 'click', function () { save('csv'); });
  SF.on('reset-btn', 'click', function () {
    if (!state.original.length) return;
    state.base = cloneMeta(state.original);
    state.colCount = SF.aoaWidth(state.original);
    state.edited = 0; state.checked = {};
    resetSort();
    render();
    SF.setStatus(t('ed.resetDone'), 'ok');
  });

  $('editor-panel').hidden = true;
  $('result-panel').hidden = true;
  $('run-btn') && ($('run-btn').disabled = true);
})();
