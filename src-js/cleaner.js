/* SheetFeather — 데이터 클리너 (공백 정리 · 빈 행/열 제거 · 대소문자 · 열 나누기/합치기 · 수식 주입 방지) */
(function () {
  'use strict';
  var $ = SF.$;
  var t = SF.t;
  var state = null;

  SF.bindDrop($('drop'), $('file-input'), function (files) { loadFile(files[0]); }, { multiple: false });
  SF.bindRedownload();
  SF.bindPasteAndSample('cleaner', function (text, name, isSample) {
    loadText(text, isSample ? t('cl.sampleName') + '.csv' : name, isSample);
  });

  function loadFile(file) {
    if (!file) return;
    SF.setStatus(t('cl.reading'), 'busy');
    SF.readTable(file, {}).then(function (res) {
      applyRes(res);
      SF.setStatus(t('cl.readOk'), 'ok');
    }).catch(function (err) {
      SF.setStatus((err && err.message) || t('c.readErr'), 'error');
    });
  }

  function loadText(text, name, isSample) {
    try {
      applyRes(SF.tableFromText(text, name));
      SF.setStatus(t(isSample ? 'cl.sampleOk' : 'cl.pastedOk'), 'ok');
    } catch (err) {
      SF.setStatus((err && err.message) || t('c.readErr'), 'error');
    }
  }

  function applyRes(res) {
    state = res;
    state.sheetIdx = 0;
    $('editor-panel').hidden = false;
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
    $('sheet-field').hidden = res.kind !== 'xlsx' || res.sheets.length < 2;
    fillColumnPickers();
    updateBaseInfo();
    refresh();
  }

  function updateBaseInfo() {
    if (!state) return;
    var a = aoa();
    SF.infoGrid('info-grid', [
      [t('ce.detected'), state.kind === 'csv' ? 'CSV' : 'Excel (XLSX)'],
      [t('ce.sheet'), state.sheets[state.sheetIdx].name],
      [t('ce.rowsCols'), SF.fmtNum(a.length) + ' × ' + SF.fmtNum(SF.aoaWidth(a))]
    ]);
    SF.renderGrid($('preview'), a, { header: $('use-header').checked, maxRows: 60 });
    if ($('preview-cap')) {
      $('preview-cap').textContent = t('dd.previewCap', { rows: SF.fmtNum(a.length), cols: SF.fmtNum(SF.aoaWidth(a)) });
    }
  }

  function aoa() { return state.sheets[state.sheetIdx].aoa; }

  function colLabel(a, c) {
    if ($('use-header').checked && a[0]) {
      var v = String(a[0][c] == null ? '' : a[0][c]).trim();
      if (v) return v;
    }
    return t('c.colN', { n: c + 1 });
  }

  function fillColumnPickers() {
    if (!state) return;
    var a = aoa();
    var cols = SF.aoaWidth(a);
    var sel = $('split-col');
    var prevSplit = sel.value;
    sel.textContent = '';
    var box = $('merge-cols');
    box.textContent = '';
    for (var c = 0; c < cols; c++) {
      var lab = colLabel(a, c) + ' (' + SF.colLetter(c) + ')';
      var o = document.createElement('option');
      o.value = String(c); o.textContent = lab;
      sel.appendChild(o);
      var l = document.createElement('label');
      l.className = 'check';
      var chk = document.createElement('input');
      chk.type = 'checkbox';
      chk.className = 'merge-chk';
      chk.setAttribute('data-c', String(c));
      chk.checked = c < 2;
      chk.addEventListener('change', refresh);
      var sp = document.createElement('span');
      sp.textContent = lab;
      l.appendChild(chk); l.appendChild(sp);
      box.appendChild(l);
    }
    if (prevSplit !== '' && Number(prevSplit) < cols) sel.value = prevSplit;
    sel.disabled = cols === 0;
  }

  function checkedMergeCols() {
    var out = [];
    var list = document.querySelectorAll('#merge-cols .merge-chk');
    for (var i = 0; i < list.length; i++) if (list[i].checked) out.push(Number(list[i].getAttribute('data-c')));
    out.sort(function (x, y) { return x - y; });
    return out;
  }

  /* ── 정리 연산 ───────────────────────────────────────── */
  function cleanSpace(s) {
    return s.replace(/[\u00A0\u2007\u202F\u3000]/g, ' ').replace(/[\t\r\n]+/g, ' ')
      .replace(/ +/g, ' ').trim();
  }

  function titleCase(s) {
    return s.replace(/[A-Za-z]+/g, function (w) {
      return w.charAt(0).toUpperCase() + w.slice(1).toLowerCase();
    });
  }

  function changeCase(s, mode) {
    if (mode === 'upper') return s.toUpperCase();
    if (mode === 'lower') return s.toLowerCase();
    if (mode === 'title') return titleCase(s);
    return s;
  }

  function computeClean() {
    var src = aoa();
    var useH = $('use-header').checked;
    var optSpace = $('opt-space').checked;
    var optEmpty = $('opt-empty').checked;
    var caseMode = $('case-mode').value || 'none';
    var optSplit = $('opt-split').checked;
    var optMerge = $('opt-merge').checked;
    var optFormula = $('opt-formula').checked;

    var beforeCols = SF.aoaWidth(src);
    var beforeRows = Math.max(0, src.length - (useH ? 1 : 0));
    var rows = src.map(function (r) {
      var out = [];
      for (var c = 0; c < beforeCols; c++) out.push(r[c] == null ? '' : String(r[c]));
      return out;
    });
    /* 열 정체성: 분할·빈 열 제거 이후에도 원래 열 번호를 추적 */
    var ids = [];
    for (var i = 0; i < beforeCols; i++) ids.push(i);

    var stats = { beforeRows: beforeRows, beforeCols: beforeCols, afterRows: 0, afterCols: 0, changed: 0, removedRows: 0, removedCols: 0, addedCols: 0, escaped: 0 };
    var header = useH ? rows[0] : null;
    var data = useH ? rows.slice(1) : rows;

    /* ① 공백 정리 */
    if (optSpace) {
      var fix = function (arr) {
        return arr.map(function (v) {
          var nv = cleanSpace(v);
          if (nv !== v) stats.changed++;
          return nv;
        });
      };
      if (header) header = fix(header);
      data = data.map(fix);
    }

    /* ② 빈 행 · 빈 열 제거 */
    if (optEmpty) {
      data = data.filter(function (row) {
        var blank = row.every(function (v) { return v === ''; });
        if (blank) stats.removedRows++;
        return !blank;
      });
      var keep = [];
      for (var c = 0; c < ids.length; c++) {
        var emptyCol = true;
        for (var r = 0; r < data.length; r++) if (data[r][c] !== '') { emptyCol = false; break; }
        if (emptyCol && header && header[c] !== '') emptyCol = false;
        if (emptyCol) stats.removedCols++;
        else keep.push(c);
      }
      if (keep.length && keep.length !== ids.length) {
        ids = keep.map(function (c) { return ids[c]; });
        if (header) header = keep.map(function (c) { return header[c]; });
        data = data.map(function (row) { return keep.map(function (c) { return row[c]; }); });
      }
    }

    /* ③ 대소문자 변환 (데이터 행만) */
    if (caseMode !== 'none') {
      data = data.map(function (row) {
        return row.map(function (v) {
          if (v === '') return v;
          var nv = changeCase(v, caseMode);
          if (nv !== v) stats.changed++;
          return nv;
        });
      });
    }

    /* ④ 구분자로 열 나누기 */
    if (optSplit) {
      var delim = $('split-delim').value;
      if (!delim) throw { key: 'cl.splitEmpty' };
      var scOrig = Number($('split-col').value);
      var sc = ids.indexOf(scOrig);
      if (isNaN(scOrig) || sc < 0 || sc >= ids.length) throw { key: 'cl.noSplitCol' };
      var partsList = data.map(function (row) {
        var v = row[sc] == null ? '' : row[sc];
        if (v === '') return [''];
        return v.split(delim).map(function (p) { return p.trim(); });
      });
      var newCols = 1;
      partsList.forEach(function (p) { if (p.length > newCols) newCols = p.length; });
      if (newCols > 1) {
        var baseId = ids[sc];
        var newIds = [baseId];
        for (var k = 1; k < newCols; k++) newIds.push(baseId + ':' + k);
        ids.splice.apply(ids, [sc, 1].concat(newIds));
        data = data.map(function (row, ri) {
          var p = partsList[ri].slice();
          while (p.length < newCols) p.push('');
          var out = row.slice(0, sc).concat(p, row.slice(sc + 1));
          return out;
        });
        if (header) {
          var hName = header[sc] || '';
          var hNew = [hName];
          for (var k2 = 1; k2 < newCols; k2++) hNew.push((hName || t('c.colN', { n: sc + 1 })) + ' ' + (k2 + 1));
          header = header.slice(0, sc).concat(hNew, header.slice(sc + 1));
        }
        stats.addedCols += newCols - 1;
        stats.changed += data.filter(function (row) { return row.some(function (v, ci) { return ci > sc && ci < sc + newCols && v !== ''; }); }).length;
      }
    }

    /* ⑤ 선택한 여러 열 합치기 */
    if (optMerge) {
      var chosen = checkedMergeCols();
      var pos = [];
      chosen.forEach(function (id) {
        var at = ids.indexOf(id);
        if (at >= 0 && pos.indexOf(at) < 0) pos.push(at);
      });
      pos.sort(function (x, y) { return x - y; });
      if (pos.length < 2) throw { key: 'cl.needCols' };
      var sep = $('merge-sep').value;
      var first = pos[0];
      var mergeRow = function (row) {
        var vals = pos.map(function (c) { return row[c] == null ? '' : String(row[c]); }).filter(function (v) { return v !== ''; });
        return vals.join(sep);
      };
      var dropAt = {};
      pos.slice(1).forEach(function (c) { dropAt[c] = true; });
      data = data.map(function (row) {
        var merged = mergeRow(row);
        if (merged !== row[first]) stats.changed++;
        var out = [];
        for (var c = 0; c < row.length; c++) {
          if (c === first) out.push(merged);
          else if (!dropAt[c]) out.push(row[c]);
        }
        return out;
      });
      if (header) {
        var hOut = [];
        for (var c2 = 0; c2 < header.length; c2++) {
          if (c2 === first) hOut.push(header[c2]);
          else if (!dropAt[c2]) hOut.push(header[c2]);
        }
        header = hOut;
      }
      var dropIds = {};
      pos.slice(1).forEach(function (c) { dropIds[ids[c]] = true; });
      ids = ids.filter(function (id) { return !dropIds[id]; });
    }

    /* ⑥ 수식 주입 방지 */
    if (optFormula) {
      var esc = function (row) {
        return row.map(function (v) {
          if (SF.isFormulaRisky(v)) { stats.escaped++; stats.changed++; return "'" + v; }
          return v;
        });
      };
      data = data.map(esc);
    }

    var out = [];
    if (header) out.push(header);
    for (var di = 0; di < data.length; di++) out.push(data[di]);
    stats.afterRows = data.length;
    stats.afterCols = SF.aoaWidth(out);
    return { aoa: out, stats: stats };
  }

  function optsSummary() {
    var list = [];
    if ($('opt-space').checked) list.push(t('cl.act_space'));
    if ($('opt-empty').checked) list.push(t('cl.act_empty'));
    if (($('case-mode').value || 'none') !== 'none') list.push(t('cl.act_case'));
    if ($('opt-split').checked) list.push(t('cl.act_split'));
    if ($('opt-merge').checked) list.push(t('cl.act_merge'));
    if ($('opt-formula').checked) list.push(t('cl.act_formula'));
    return list;
  }

  function refresh() {
    if (!state) return;
    var res;
    try {
      res = computeClean();
    } catch (err) {
      $('run-btn').disabled = true;
      $('result-panel').hidden = true;
      SF.setStatus(t(err && err.key ? err.key : 'cl.fail', err && err.key ? null : { msg: (err && err.message) || err }), 'error');
      return;
    }
    var st = res.stats;
    window.__clResult = res;
    $('run-btn').disabled = false;
    $('result-panel').hidden = false;
    $('result-preview').hidden = false;
    SF.statCards('result-cards', [
      [t('cl.cardBefore'), SF.fmtNum(st.beforeRows) + ' × ' + SF.fmtNum(st.beforeCols), ''],
      [t('cl.cardAfter'), SF.fmtNum(st.afterRows) + ' × ' + SF.fmtNum(st.afterCols), 'ok'],
      [t('cl.cardChanged'), SF.fmtNum(st.changed), st.changed ? 'mod' : ''],
      [t('cl.cardRemovedRows'), SF.fmtNum(st.removedRows), st.removedRows ? 'warn' : ''],
      [t('cl.cardRemovedCols'), SF.fmtNum(st.removedCols), st.removedCols ? 'warn' : ''],
      [t('cl.cardAddedCols'), SF.fmtNum(st.addedCols), st.addedCols ? 'add' : ''],
      [t('cl.cardEscaped'), SF.fmtNum(st.escaped), st.escaped ? 'warn' : '']
    ]);
    SF.renderGrid($('result-preview'), res.aoa, { header: $('use-header').checked, maxRows: 100 });
    $('result-cap').textContent = t('cl.previewCap', { rows: SF.fmtNum(st.afterRows), cols: SF.fmtNum(st.afterCols) });
    $('result-stats').textContent = '';
    $('result-name').textContent = '-';
    $('result-sub').textContent = '';
    $('result-note').textContent = '';
    window.__sfLastResult = null;
  }

  /* ── 이벤트 ──────────────────────────────────────────── */
  ['opt-space', 'opt-empty', 'opt-formula', 'use-header'].forEach(function (id) {
    SF.on(id, 'change', function () {
      if (id === 'use-header' && state) { fillColumnPickers(); updateBaseInfo(); }
      refresh();
    });
  });
  SF.on('case-mode', 'change', refresh);
  SF.on('opt-split', 'change', function () {
    $('split-opts').hidden = !$('opt-split').checked;
    refresh();
  });
  SF.on('opt-merge', 'change', function () {
    $('merge-opts').hidden = !$('opt-merge').checked;
    refresh();
  });
  SF.on('split-col', 'change', refresh);
  SF.on('split-delim', 'input', function () { if ($('opt-split').checked) refresh(); });
  SF.on('merge-sep', 'input', function () { if ($('opt-merge').checked) refresh(); });
  SF.on('sheet-select', 'change', function () {
    if (!state) return;
    state.sheetIdx = Number($('sheet-select').value) || 0;
    fillColumnPickers();
    updateBaseInfo();
    refresh();
  });

  SF.on('run-btn', 'click', function () {
    if (!state) return;
    var opts = optsSummary();
    if (!opts.length) { SF.setStatus(t('cl.noOpt'), 'error'); return; }
    try {
      var res = computeClean();
      var st = res.stats;
      var fmt = $('out-format').value;
      var base = SF.sanitizeFileName(SF.baseName(state.name), 'sheet');
      var bytes, name, mime, sub, fmtLabel;
      if (fmt === 'csv') {
        var safe = $('csv-safe') && $('csv-safe').checked;
        bytes = SF.csvBytes(res.aoa, { delimiter: ',', bom: true, safeFormula: safe });
        name = base + '_cleaned.csv'; mime = 'text/csv'; fmtLabel = 'CSV';
        sub = t('cl.subCsv', { rows: SF.fmtNum(st.afterRows), cols: SF.fmtNum(st.afterCols), size: SF.fmtBytes(bytes.length) });
      } else {
        bytes = SF.xlsxBytes([{ name: 'cleaned', aoa: res.aoa }], { protect: true });
        name = base + '_cleaned.xlsx';
        mime = 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'; fmtLabel = 'XLSX';
        sub = t('cl.subXlsx', { rows: SF.fmtNum(st.afterRows), cols: SF.fmtNum(st.afterCols), size: SF.fmtBytes(bytes.length) });
      }
      var risky = SF.countFormulaRisky(res.aoa);
      SF.setResult({
        bytes: bytes, name: name, mime: mime, sub: sub,
        stats: [
          [t('cl.cardAfter'), SF.fmtNum(st.afterRows) + ' × ' + SF.fmtNum(st.afterCols)],
          [t('cl.cardChanged'), SF.fmtNum(st.changed)],
          [t('cl.cardRemovedRows'), SF.fmtNum(st.removedRows)],
          [t('cl.cardRemovedCols'), SF.fmtNum(st.removedCols)],
          [t('cl.cardEscaped'), SF.fmtNum(st.escaped)]
        ],
        note: t('cl.note') + ' ' + t('cl.applied', { list: opts.join(' → ') }) + (st.changed ? '' : ' · ' + t('cl.noChangeNote'))
      });
      SF.download(bytes, name, mime);
      SF.setStatus(t('cl.done', { fmt: fmtLabel }), 'ok');
    } catch (err) {
      if (err && err.key) SF.setStatus(t(err.key), 'error');
      else SF.setStatus(t('cl.fail', { msg: (err && err.message) || err }), 'error');
    }
  });

  $('editor-panel').hidden = true;
  $('result-panel').hidden = true;
  $('run-btn').disabled = true;
})();
