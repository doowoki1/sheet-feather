/* SheetFeather — 개인정보 일괄 마스킹 (이름·전화·이메일·주민/사업자/계좌번호) */
(function () {
  'use strict';
  var $ = SF.$;
  var state = null;
  var colTypes = {}; /* colIndex -> 'auto' | 'none' | 'name' | ... */

  var TYPE_LABELS = {
    auto: '자동 감지', none: '마스킹 안 함', name: '이름', phone: '전화번호', email: '이메일',
    rrn: '주민등록번호', biz: '사업자등록번호', account: '계좌번호', card: '카드번호', full: '전체 가림 (*)'
  };
  var NAME_HEADER = /(^|[\s_(\[])(이름|성명|실명|고객명|담당자|신청자|수령인|예금주|name|fullname|氏名|名前|担当|お名前)([\s_)\]]|$)|이름|성명|氏名|お名前/i;
  var NAME_EXCLUDE = /회사|상품|제품|파일|브랜드|부서|거래처|company|product|file|brand|item|shop|store/i;

  var RE = {
    email: /[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}/g,
    rrn: /\b(\d{2}(?:0[1-9]|1[0-2])(?:0[1-9]|[12]\d|3[01]))([- ]?)([1-8])(\d{6})\b/g,
    biz: /\b(\d{3})(-)(\d{2})(-)(\d{5})\b/g,
    card: /\b(\d{4})([- ]?)(\d{4})([- ]?)(\d{4})([- ]?)(\d{4})\b/g,
    phoneM: /\b(01[016789])([-. ]?)(\d{3,4})([-. ]?)(\d{4})\b/g,
    phoneL: /\b(0\d{1,2})([-. ])(\d{3,4})([-. ])(\d{4})\b/g,
    account: /\b(\d{2,6})([- ])(\d{2,6})([- ])(\d{2,8})((?:[- ]\d{1,6})?)\b/g
  };

  SF.bindDrop($('drop'), $('file-input'), function (files) { loadFile(files[0]); }, { multiple: false });
  SF.bindRedownload();

  function loadFile(file) {
    if (!file) return;
    SF.setStatus('파일을 읽는 중…', 'busy');
    SF.readTable(file, {}).then(function (res) {
      state = res;
      state.sheetIdx = 0;
      colTypes = {};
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
      SF.setStatus('파일을 읽었습니다. 열별 마스킹 방식을 고르고 실행하세요.', 'ok');
    }).catch(function (err) {
      SF.setStatus(err.message || '파일을 읽지 못했습니다.', 'error');
    });
  }

  function aoa() { return state.sheets[state.sheetIdx].aoa; }

  function refresh() {
    if (!state) return;
    var a = aoa();
    var cols = SF.aoaWidth(a);
    SF.infoGrid('info-grid', [
      ['감지 형식', state.kind === 'csv' ? 'CSV' : 'Excel (XLSX)'],
      ['시트', state.sheets[state.sheetIdx].name],
      ['행 × 열', SF.fmtNum(a.length) + ' × ' + SF.fmtNum(cols)],
      ['보기 기준', '첫 줄을 컬럼 이름으로 사용']
    ]);
    SF.renderGrid($('preview'), a, { header: true, maxRows: 40 });
    $('preview-cap').textContent = '원본 앞 40행 미리보기 · 전체 ' + SF.fmtNum(a.length) + '행 × ' + SF.fmtNum(cols) + '열';
    buildColConfig(a, cols);
  }

  function buildColConfig(a, cols) {
    var box = $('col-config');
    box.textContent = '';
    var header = a[0] || [];
    for (var c = 0; c < cols; c++) {
      var hname = header[c] != null && String(header[c]).trim() !== '' ? String(header[c]).trim() : ('열 ' + (c + 1));
      var sample = '';
      for (var r = 1; r < Math.min(a.length, 6); r++) {
        if (a[r] && a[r][c] != null && String(a[r][c]).trim() !== '') { sample = String(a[r][c]).trim(); break; }
      }
      var row = document.createElement('div');
      row.className = 'col-config-row';
      var nm = document.createElement('div');
      nm.className = 'col-config-name';
      nm.textContent = hname;
      var sm = document.createElement('small');
      sm.textContent = SF.colLetter(c) + '열 · 예: ' + (sample.length > 22 ? sample.slice(0, 22) + '…' : (sample || '빈 열'));
      nm.appendChild(sm);
      var sel = document.createElement('select');
      sel.className = 'select';
      sel.setAttribute('data-col', String(c));
      sel.setAttribute('aria-label', hname + ' 마스킹 방식');
      Object.keys(TYPE_LABELS).forEach(function (k) {
        var o = document.createElement('option');
        o.value = k; o.textContent = TYPE_LABELS[k];
        sel.appendChild(o);
      });
      sel.value = colTypes[c] || 'auto';
      sel.addEventListener('change', function (e) {
        var t = e.target;
        colTypes[Number(t.getAttribute('data-col'))] = t.value;
      });
      row.appendChild(nm); row.appendChild(sel);
      box.appendChild(row);
    }
  }

  /* ── 마스킹 함수 ─────────────────────────────────── */
  function starsFor(len) {
    return '****';
  }

  function maskEmail(val, style, stat) {
    return val.replace(RE.email, function (m) {
      stat.email++;
      var at = m.indexOf('@');
      var local = m.slice(0, at), domain = m.slice(at);
      if (style === 'stars') return '****' + domain;
      return (local ? local[0] : '') + '***' + domain;
    });
  }
  function maskRrn(val, style, stat) {
    return val.replace(RE.rrn, function (m, a, sep, b, rest) {
      stat.rrn++;
      if (style === 'stars') return '******' + sep + '*******';
      return a + sep + b + '******';
    });
  }
  function maskBiz(val, style, stat) {
    return val.replace(RE.biz, function (m, a, s1, b, s2, c) {
      stat.biz++;
      if (style === 'stars') return '***' + s1 + '**' + s2 + '*****';
      return a + s1 + '**' + s2 + '****' + c.slice(-1);
    });
  }
  function maskCard(val, style, stat) {
    return val.replace(RE.card, function (m, a, s1, b, s2, c, s3, d) {
      stat.card++;
      if (style === 'stars') return '****' + s1 + '****' + s2 + '****' + s3 + '****';
      return a + s1 + '****' + s2 + '****' + s3 + d;
    });
  }
  function maskPhone(val, style, stat) {
    var out = val.replace(RE.phoneM, function (m, a, s1, b, s2, c) {
      stat.phone++;
      if (style === 'stars') return '***' + s1 + '****' + s2 + '****';
      return a + s1 + '****' + s2 + c;
    });
    out = out.replace(RE.phoneL, function (m, a, s1, b, s2, c) {
      stat.phone++;
      if (style === 'stars') return '***' + s1 + '****' + s2 + '****';
      return a + s1 + '****' + s2 + c;
    });
    return out;
  }
  function maskAccount(val, style, stat) {
    return val.replace(RE.account, function (m) {
      stat.account++;
      var digits = m.replace(/\D/g, '');
      var keepDigits = style === 'stars' ? 0 : 4;
      var needMask = Math.max(0, digits.length - keepDigits);
      var di = 0, out = '';
      for (var i = 0; i < m.length; i++) {
        var ch = m[i];
        if (/\d/.test(ch)) {
          out += (di < needMask) ? '*' : ch;
          di++;
        } else out += ch;
      }
      return out;
    });
  }
  function maskNameValue(val, style) {
    var s = String(val).trim();
    if (!s) return val;
    if (style === 'stars') return '***';
    return s.split(/(\s+)/).map(function (tok) {
      if (!tok.trim()) return tok;
      var chars = Array.from(tok);
      if (chars.length <= 1) return tok;
      if (/^[가-힣]+$/.test(tok)) {
        if (chars.length === 2) return chars[0] + '*';
        return chars[0] + '*'.repeat(chars.length - 2) + chars[chars.length - 1];
      }
      if (/^[A-Za-z][A-Za-z.'-]+$/.test(tok)) {
        return chars[0] + '*'.repeat(Math.max(1, chars.length - 1));
      }
      return tok;
    }).join('');
  }

  function isNameHeader(header) {
    var h = String(header == null ? '' : header).trim();
    if (!h) return false;
    if (NAME_EXCLUDE.test(h)) return false;
    return NAME_HEADER.test(h);
  }

  function patternsFor() {
    return {
      name: $('p-name').checked, phone: $('p-phone').checked, email: $('p-email').checked,
      rrn: $('p-rrn').checked, biz: $('p-biz').checked, account: $('p-account').checked, card: $('p-card').checked
    };
  }

  function maskCell(val, colType, pats, style, stat) {
    var v = val == null ? '' : String(val);
    if (v === '') return v;
    if (colType === 'none') return v;
    if (colType === 'full') { stat.full++; return '****'; }
    if (colType === 'name') { stat.name++; return maskNameValue(v, style); }
    if (colType === 'phone') return maskPhone(v, style, stat);
    if (colType === 'email') return maskEmail(v, style, stat);
    if (colType === 'rrn') return maskRrn(v, style, stat);
    if (colType === 'biz') return maskBiz(v, style, stat);
    if (colType === 'card') return maskCard(v, style, stat);
    if (colType === 'account') return maskAccount(v, style, stat);
    return v;
  }

  SF.on('sheet-select', 'change', function () {
    if (!state) return;
    state.sheetIdx = Number($('sheet-select').value) || 0;
    colTypes = {};
    refresh();
  });

  SF.on('run-btn', 'click', function () {
    if (!state) return;
    try {
      var a = aoa();
      var cols = SF.aoaWidth(a);
      var style = $('mask-style').value;
      var pats = patternsFor();
      var stat = { phone: 0, email: 0, rrn: 0, biz: 0, account: 0, card: 0, name: 0, full: 0 };
      var header = a[0] || [];
      var out = [];
      var maskedCells = 0;

      for (var r = 0; r < a.length; r++) {
        var row = [], changed = false;
        for (var c = 0; c < cols; c++) {
          var raw = a[r][c] == null ? '' : String(a[r][c]);
          if (r === 0) { row.push(raw); continue; }
          var ctype = colTypes[c] || 'auto';
          var before = stat.phone + stat.email + stat.rrn + stat.biz + stat.account + stat.card + stat.name + stat.full;
          var res;
          if (ctype === 'auto') {
            res = raw;
            if (raw !== '') {
              if (pats.name && isNameHeader(header[c])) { stat.name++; res = maskNameValue(res, style); }
              if (pats.email) res = maskEmail(res, style, stat);
              if (pats.rrn) res = maskRrn(res, style, stat);
              if (pats.biz) res = maskBiz(res, style, stat);
              if (pats.card) res = maskCard(res, style, stat);
              if (pats.phone) res = maskPhone(res, style, stat);
              if (pats.account) res = maskAccount(res, style, stat);
            }
          } else {
            res = maskCell(raw, ctype, pats, style, stat);
          }
          if (res !== raw) changed = true;
          row.push(res);
        }
        if (changed) maskedCells++;
        out.push(row);
      }

      var fmt = 'xlsx';
      var base = SF.sanitizeFileName(SF.baseName(state.name), 'sheet');
      var bytes = SF.xlsxBytes([{ name: 'masked', aoa: out }]);
      var outName = base + '_masked.xlsx';
      var mime = 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet';

      $('result-preview').hidden = false;
      SF.renderGrid($('result-preview'), out, { header: true, maxRows: 60 });
      $('result-cap').textContent = '마스킹 후 앞 60행 미리보기 · 값이 바뀐 행 ' + SF.fmtNum(maskedCells) + '행';

      var cards = [['마스킹된 행', SF.fmtNum(maskedCells), 'add']];
      var labels = [['name', '이름'], ['phone', '전화번호'], ['email', '이메일'], ['rrn', '주민번호'], ['biz', '사업자번호'], ['account', '계좌번호'], ['card', '카드번호'], ['full', '전체 가림']];
      labels.forEach(function (l) { if (stat[l[0]] > 0) cards.push([l[1], SF.fmtNum(stat[l[0]]), 'mod']); });
      SF.statCards('result-cards', cards);

      SF.setResult({
        bytes: bytes, name: outName, mime: mime,
        sub: 'Excel (.xlsx) · ' + SF.fmtBytes(bytes.length),
        stats: [['행', SF.fmtNum(out.length)], ['열', SF.fmtNum(cols)], ['마스킹된 행', SF.fmtNum(maskedCells)]],
        note: '마스킹 결과는 되돌릴 수 없습니다. 원본 파일은 그대로 두고 새 파일로 저장됩니다.'
      });
      SF.download(bytes, outName, mime);
      SF.setStatus('개인정보 마스킹을 적용해 새 파일로 내려받았습니다.', 'ok');
    } catch (err) {
      SF.setStatus('마스킹 중 문제가 생겼습니다: ' + (err.message || err), 'error');
    }
  });

  $('editor-panel').hidden = true;
  $('result-panel').hidden = true;
  $('run-btn').disabled = true;
})();
