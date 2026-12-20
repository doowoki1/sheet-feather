/* SheetFeather — 공용 유틸 (100% 브라우저 로컬 처리, 네트워크 전송 코드 없음) */
(function () {
  'use strict';

  var SF = {};

  function $(id) { return document.getElementById(id); }
  SF.$ = $;

  /* ── i18n (assets/i18n.js 의 ko/en/ja 사전) ─────────── */
  var LANG = (document.documentElement.getAttribute('lang') || 'ko').slice(0, 2);
  SF.lang = LANG;
  var DICT = (window.SF_I18N && (window.SF_I18N[LANG] || window.SF_I18N.ko)) || {};
  var KO = (window.SF_I18N && window.SF_I18N.ko) || {};
  SF.t = function (key, vars) {
    var s = DICT[key];
    if (s === undefined || s === null) s = KO[key];
    if (s === undefined || s === null) s = key;
    if (vars) {
      for (var k in vars) {
        if (Object.prototype.hasOwnProperty.call(vars, k)) {
          s = String(s).replace(new RegExp('\\{' + k + '\\}', 'g'), function () { return vars[k]; });
        }
      }
    }
    return s;
  };
  SF.sample = function (kind) { return SF.t('sample.' + kind); };

  SF.fmtBytes = function (n) {
    if (n === null || n === undefined || isNaN(n)) return '-';
    if (n < 1024) return n + ' B';
    if (n < 1024 * 1024) return (n / 1024).toFixed(n < 10240 ? 1 : 0) + ' KB';
    return (n / 1024 / 1024).toFixed(2) + ' MB';
  };

  SF.fmtNum = function (n) {
    return String(n).replace(/\B(?=(\d{3})+(?!\d))/g, ',');
  };

  SF.setStatus = function (msg, type) {
    var el = $('status');
    if (!el) return;
    el.textContent = msg || '';
    el.className = 'status' + (type ? ' is-' + type : '');
  };

  var toastTimer = null;
  SF.toast = function (msg, isErr) {
    var el = document.querySelector('.sf-toast');
    if (!el) {
      el = document.createElement('div');
      el.className = 'sf-toast';
      el.setAttribute('role', 'status');
      document.body.appendChild(el);
    }
    el.textContent = msg;
    el.className = 'sf-toast is-show' + (isErr ? ' is-error' : '');
    clearTimeout(toastTimer);
    toastTimer = setTimeout(function () { el.className = 'sf-toast'; }, 2400);
  };

  SF.copyText = function (text, done) {
    function fallback() {
      try {
        var ta = document.createElement('textarea');
        ta.value = text;
        ta.setAttribute('readonly', '');
        ta.style.position = 'fixed';
        ta.style.opacity = '0';
        document.body.appendChild(ta);
        ta.select();
        var ok = document.execCommand('copy');
        document.body.removeChild(ta);
        if (done) done(!!ok);
      } catch (e) { if (done) done(false); }
    }
    if (navigator.clipboard && navigator.clipboard.writeText) {
      navigator.clipboard.writeText(text).then(function () { if (done) done(true); }, fallback);
    } else fallback();
  };

  SF.downloadBlob = function (blob, name) {
    var url = URL.createObjectURL(blob);
    var a = document.createElement('a');
    a.href = url;
    a.download = name;
    a.rel = 'noopener';
    a.style.display = 'none';
    document.body.appendChild(a);
    a.click();
    setTimeout(function () {
      try { document.body.removeChild(a); } catch (e) {}
      URL.revokeObjectURL(url);
    }, 2000);
  };

  SF.download = function (data, name, mime) {
    var blob;
    if (data instanceof Blob) blob = data;
    else if (data instanceof Uint8Array) blob = new Blob([data], { type: mime || 'application/octet-stream' });
    else if (data instanceof ArrayBuffer) blob = new Blob([new Uint8Array(data)], { type: mime || 'application/octet-stream' });
    else blob = new Blob([String(data)], { type: (mime || 'text/plain') + ';charset=utf-8' });
    SF.downloadBlob(blob, name);
  };

  SF.baseName = function (name) {
    return String(name).replace(/^.*[\\/]/, '').replace(/\.[^.]+$/, '');
  };
  SF.ext = function (name) {
    var m = String(name).match(/\.([^.]+)$/);
    return m ? m[1].toLowerCase() : '';
  };
  SF.sanitizeFileName = function (name, fallback) {
    var s = String(name == null ? '' : name).replace(/[\\/:*?"<>|\u0000-\u001f]+/g, '_').replace(/\s+/g, ' ').trim().replace(/^\.+|\.+$/g, '');
    if (s.length > 60) s = s.slice(0, 60).trim();
    return s || (fallback || 'file');
  };
  SF.sanitizeSheetName = function (name, used) {
    var s = String(name == null ? '' : name).replace(/[\[\]:*?\/\\]+/g, ' ').replace(/\s+/g, ' ').trim().replace(/^'+|'+$/g, '');
    if (!s) s = 'Sheet';
    if (s.length > 31) s = s.slice(0, 31).trim();
    var base = s, i = 2;
    used = used || {};
    while (used[s.toLowerCase()]) {
      var suffix = ' (' + i + ')';
      s = base.slice(0, 31 - suffix.length) + suffix;
      i++;
    }
    used[s.toLowerCase()] = true;
    return s;
  };

  /* ── 파일 읽기 ─────────────────────────────────────── */
  SF.readU8 = function (file) {
    if (file.arrayBuffer) return file.arrayBuffer().then(function (b) { return new Uint8Array(b); });
    return new Promise(function (resolve, reject) {
      var r = new FileReader();
      r.onload = function () { resolve(new Uint8Array(r.result)); };
      r.onerror = function () { reject(new Error(SF.t('c.readErr'))); };
      r.readAsArrayBuffer(file);
    });
  };

  /* ── 인코딩 감지 · 변환 ────────────────────────────── */
  var ENC_LABEL = {
    'utf-8': 'UTF-8', 'utf-8-bom': 'UTF-8 (BOM)', 'euc-kr': 'EUC-KR (CP949)',
    'shift_jis': 'Shift-JIS', 'utf-16le': 'UTF-16 LE', 'utf-16be': 'UTF-16 BE', 'cp949': 'EUC-KR (CP949)'
  };
  SF.encLabel = function (enc) { return ENC_LABEL[enc] || enc; };

  var ksHangul = null;
  function getKsHangul() {
    /* KS X 1001(EUC-KR) 표준 한글 2,350자 집합 — CP949 확장 영역과 구분하기 위해 사용 */
    if (ksHangul) return ksHangul;
    ksHangul = new Set();
    var dec = new TextDecoder('euc-kr', { fatal: true });
    for (var l = 0xB0; l <= 0xC8; l++) {
      for (var t = 0xA1; t <= 0xFE; t++) {
        try { var s = dec.decode(new Uint8Array([l, t])); if (s.length === 1) ksHangul.add(s); } catch (e) {}
      }
    }
    return ksHangul;
  }

  function scoreText(text) {
    var hangulC = 0, hangulR = 0, kana = 0, cjk = 0, halfKana = 0, ascii = 0, bad = 0, other = 0;
    var ks = getKsHangul();
    var len = Math.min(text.length, 200000);
    for (var i = 0; i < len; i++) {
      var c = text.charCodeAt(i);
      if (c < 0x80) { ascii++; continue; }
      if (c >= 0xAC00 && c <= 0xD7A3) { if (ks.has(text[i])) hangulC++; else hangulR++; }
      else if (c >= 0x3040 && c <= 0x30FF) kana++;
      else if (c >= 0xFF61 && c <= 0xFF9F) halfKana++;
      else if (c >= 0x4E00 && c <= 0x9FFF) cjk++;
      else if (c === 0xFFFD || (c >= 0x80 && c <= 0x9F) || (c >= 0xE000 && c <= 0xF8FF)) bad++;
      else if (c >= 0x3000 && c <= 0x303F) other++;
      else other++;
    }
    var hangul = hangulC + hangulR;
    var nonAscii = hangul + kana + cjk + halfKana + bad + other || 1;
    return { hangul: hangul, hangulC: hangulC, hangulR: hangulR, kana: kana, cjk: cjk, halfKana: halfKana, ascii: ascii, bad: bad, other: other, nonAscii: nonAscii };
  }

  SF.detectEncoding = function (u8) {
    if (u8.length >= 3 && u8[0] === 0xEF && u8[1] === 0xBB && u8[2] === 0xBF) return { enc: 'utf-8-bom', confidence: 'high' };
    if (u8.length >= 2 && u8[0] === 0xFF && u8[1] === 0xFE) return { enc: 'utf-16le', confidence: 'high' };
    if (u8.length >= 2 && u8[0] === 0xFE && u8[1] === 0xFF) return { enc: 'utf-16be', confidence: 'high' };
    /* UTF-16 without BOM: many NUL bytes in even/odd positions */
    if (u8.length >= 8) {
      var nulEven = 0, nulOdd = 0, probe = Math.min(u8.length, 4096);
      for (var k = 0; k < probe; k++) { if (u8[k] === 0) { if (k % 2 === 0) nulEven++; else nulOdd++; } }
      if (nulOdd > probe / 4 && nulEven < probe / 20) return { enc: 'utf-16le', confidence: 'medium' };
      if (nulEven > probe / 4 && nulOdd < probe / 20) return { enc: 'utf-16be', confidence: 'medium' };
    }
    var sample = u8.length > 400000 ? u8.subarray(0, 400000) : u8;
    try {
      new TextDecoder('utf-8', { fatal: true }).decode(sample);
      return { enc: 'utf-8', confidence: 'high' };
    } catch (e) { /* not utf-8 */ }

    var results = [];
    var cands = ['euc-kr', 'shift_jis'];
    for (var j = 0; j < cands.length; j++) {
      var enc = cands[j], text;
      try { text = new TextDecoder(enc).decode(sample); } catch (err) { continue; }
      var s = scoreText(text);
      var nonAscii = s.nonAscii;
      var score;
      if (enc === 'euc-kr') {
        /* 한국어: KS X 1001 한글 비중이 높고, CP949 확장(희귀) 음절·깨짐 문자가 적음 */
        score = (s.hangulC * 1.0 + s.hangulR * 0.12 + s.cjk * 0.15 + s.other * 0.05) / nonAscii * 100 - (s.bad / nonAscii) * 260 - (s.halfKana / nonAscii) * 40;
      } else {
        /* 일본어: 가나·한자 비중이 높고 반각 가나는 깨진 한글일 가능성이 큼 */
        score = (s.kana * 1.0 + s.cjk * 0.45 + s.other * 0.1 + s.hangulC * 0.05) / nonAscii * 100 - (s.bad / nonAscii) * 260 - (s.halfKana / nonAscii) * 55;
      }
      results.push({ enc: enc, score: score, stat: s });
    }
    results.sort(function (a, b) { return b.score - a.score; });
    if (!results.length) return { enc: 'utf-8', confidence: 'low' };
    var best = results[0];
    var gap = results.length > 1 ? best.score - results[1].score : best.score;
    var conf = gap >= 35 ? 'high' : (gap >= 12 ? 'medium' : 'low');
    return { enc: best.enc, confidence: conf, scores: results.map(function (r) { return r.enc + ':' + Math.round(r.score); }) };
  };

  SF.decodeText = function (u8, enc) {
    if (enc === 'utf-8-bom') enc = 'utf-8';
    if (enc === 'cp949') enc = 'euc-kr';
    var bytes = u8;
    if (enc === 'utf-8' && u8.length >= 3 && u8[0] === 0xEF && u8[1] === 0xBB && u8[2] === 0xBF) bytes = u8.subarray(3);
    if (enc === 'utf-16le' && u8.length >= 2 && u8[0] === 0xFF && u8[1] === 0xFE) bytes = u8.subarray(2);
    if (enc === 'utf-16be' && u8.length >= 2 && u8[0] === 0xFE && u8[1] === 0xFF) bytes = u8.subarray(2);
    return new TextDecoder(enc).decode(bytes);
  };

  var encMaps = {};
  function getEncMap(enc) {
    if (encMaps[enc]) return encMaps[enc];
    var map = new Map();
    var dec = new TextDecoder(enc, { fatal: true });
    var leads = enc === 'shift_jis'
      ? [0x81, 0x9F, 0xE0, 0xFC, 0xA0, 0xDF]
      : [0xA1, 0xFE, 0x81, 0xA0];
    /* 표준 영역(뒤쪽 두 구간)을 먼저, 확장 영역을 나중에 */
    function scan(ls, le) {
      for (var l = ls; l <= le; l++) {
        for (var t = 0x40; t <= 0xFE; t++) {
          if (t === 0x7F) continue;
          var s;
          try { s = dec.decode(new Uint8Array([l, t])); } catch (e) { continue; }
          if (s.length === 1 && s !== '\uFFFD' && !map.has(s)) map.set(s, (l << 8) | t);
        }
      }
    }
    if (enc === 'shift_jis') { scan(0x81, 0x9F); scan(0xE0, 0xFC); }
    else { scan(0xA1, 0xFE); scan(0x81, 0xA0); }
    encMaps[enc] = map;
    return map;
  }

  /* 텍스트 → 해당 인코딩 바이트. 반환: {bytes, unmapped} */
  SF.encodeText = function (text, enc) {
    if (enc === 'utf-8' || enc === 'utf-8-bom') {
      var b = new TextEncoder().encode(text);
      if (enc === 'utf-8-bom') {
        var out = new Uint8Array(b.length + 3);
        out[0] = 0xEF; out[1] = 0xBB; out[2] = 0xBF; out.set(b, 3);
        return { bytes: out, unmapped: 0 };
      }
      return { bytes: b, unmapped: 0 };
    }
    if (enc === 'utf-16le') {
      var len = text.length;
      var o = new Uint8Array(2 + len * 2);
      o[0] = 0xFF; o[1] = 0xFE;
      for (var i = 0; i < len; i++) {
        var c = text.charCodeAt(i);
        o[2 + i * 2] = c & 0xFF;
        o[3 + i * 2] = (c >> 8) & 0xFF;
      }
      return { bytes: o, unmapped: 0 };
    }
    if (enc === 'cp949') enc = 'euc-kr';
    var map = getEncMap(enc);
    var arr = [];
    var unmapped = 0;
    for (var k = 0; k < text.length; k++) {
      var ch = text[k];
      var code = text.charCodeAt(k);
      if (code < 0x80) { arr.push(code); continue; }
      var m = map.get(ch);
      if (m === undefined) { unmapped++; arr.push(0x3F); continue; }
      arr.push((m >> 8) & 0xFF, m & 0xFF);
    }
    return { bytes: new Uint8Array(arr), unmapped: unmapped };
  };

  /* ── CSV (PapaParse) ───────────────────────────────── */
  /* 구분자 자동 감지: 따옴표 밖의 탭·쉼표·세미콜론·파이프 개수 비교 (엑셀 복사 = 탭) */
  function guessDelim(text) {
    var sample = String(text || '').slice(0, 40000);
    var counts = { '\t': 0, ',': 0, ';': 0, '|': 0 };
    var inQ = false;
    for (var i = 0; i < sample.length; i++) {
      var ch = sample.charAt(i);
      if (ch === '"') { inQ = !inQ; continue; }
      if (inQ) continue;
      if (counts[ch] !== undefined) counts[ch]++;
    }
    var best = ',', bestN = 0;
    ['\t', ',', ';', '|'].forEach(function (d) { if (counts[d] > bestN) { bestN = counts[d]; best = d; } });
    return bestN ? best : ',';
  }
  SF.guessDelim = guessDelim;

  SF.parseCSV = function (text, delimiter) {
    if (text.charCodeAt(0) === 0xFEFF) text = text.slice(1);
    var explicit = delimiter && delimiter !== 'auto' ? delimiter : null;
    var res = Papa.parse(text, {
      delimiter: explicit || guessDelim(text),
      newline: '',
      quoteChar: '"',
      escapeChar: '"',
      header: false,
      skipEmptyLines: false,
      dynamicTyping: false
    });
    var aoa = (res.data || []).map(function (row) {
      return row.map(function (v) { return v == null ? '' : String(v); });
    });
    /* 파일 끝 줄바꿈으로 생기는 꼬리 빈 행은 데이터가 아니므로 제거 */
    while (aoa.length && aoa[aoa.length - 1].every(function (v) { return String(v).trim() === ''; })) aoa.pop();
    return { aoa: SF.normalizeAoa(aoa), delimiter: res.meta && res.meta.delimiter ? res.meta.delimiter : ',' };
  };

  SF.normalizeAoa = function (aoa) {
    var rows = aoa || [];
    var width = 0;
    for (var i = 0; i < rows.length; i++) if (rows[i].length > width) width = rows[i].length;
    var out = [];
    for (var r = 0; r < rows.length; r++) {
      var row = rows[r].slice();
      while (row.length < width) row.push('');
      out.push(row.map(function (v) { return v == null ? '' : String(v); }));
    }
    return out;
  };

  SF.aoaWidth = function (aoa) {
    var w = 0;
    for (var i = 0; i < aoa.length; i++) if (aoa[i].length > w) w = aoa[i].length;
    return w;
  };

  /* 수식 주입 방지: =, +, -, @(및 탭·CR)로 시작하는 문자열 셀 앞에 ' 를 붙인다 */
  SF.isFormulaRisky = function (v) {
    return typeof v === 'string' && /^[=+\-@\t\r]/.test(v);
  };
  SF.escapeFormula = function (v) {
    return SF.isFormulaRisky(v) ? "'" + v : v;
  };
  SF.countFormulaRisky = function (aoa) {
    var n = 0;
    (aoa || []).forEach(function (row) {
      (row || []).forEach(function (v) { if (SF.isFormulaRisky(v)) n++; });
    });
    return n;
  };

  SF.toCSV = function (aoa, opts) {
    opts = opts || {};
    var delim = opts.delimiter || ',';
    var safe = !!opts.safeFormula;
    var rows = (aoa || []).map(function (row) {
      return row.map(function (v) {
        var s = v == null ? '' : String(v);
        return safe ? SF.escapeFormula(s) : s;
      });
    });
    var text = Papa.unparse(rows, { delimiter: delim, newline: '\r\n', quotes: false, quoteChar: '"', escapeChar: '"' });
    if (opts.bom !== false) text = '\uFEFF' + text;
    return text;
  };

  SF.csvBytes = function (aoa, opts) {
    return new TextEncoder().encode(SF.toCSV(aoa, opts));
  };

  /* ── XLSX (SheetJS) ────────────────────────────────── */
  /* 기본(문자열) 경로 — 기존 8종 도구가 쓰는 표시용 문자열 AOA */
  SF.sheetToAoa = function (ws) {
    var aoa = XLSX.utils.sheet_to_json(ws, { header: 1, raw: false, defval: '', blankrows: true });
    if (!aoa.length) return [['']];
    return SF.normalizeAoa(aoa.map(function (row) { return row.map(function (v) { return v == null ? '' : String(v); }); }));
  };

  /* 원본 타입 보존 경로 — 편집기가 쓰는 AOA (number · Date · boolean 유지) */
  SF.sheetToRawAoa = function (ws) {
    var aoa = XLSX.utils.sheet_to_json(ws, { header: 1, raw: true, defval: '', blankrows: true });
    if (!aoa.length) return [['']];
    var width = 0;
    for (var i = 0; i < aoa.length; i++) if (aoa[i].length > width) width = aoa[i].length;
    var out = [];
    for (var r = 0; r < aoa.length; r++) {
      var row = aoa[r].slice();
      while (row.length < width) row.push('');
      out.push(row.map(function (v) {
        if (v == null) return '';
        /* SheetJS 날짜 변환의 밀리초 부동소수 오차를 1초 단위로 정리 */
        if (v instanceof Date) return new Date(Math.round(v.getTime() / 1000) * 1000);
        return v;
      }));
    }
    return out;
  };

  SF.readXlsx = function (u8, opts) {
    opts = opts || {};
    var wb = XLSX.read(u8, { type: 'array', cellDates: true, cellText: true, dense: false });
    var sheets = wb.SheetNames.map(function (name) {
      var ws = wb.Sheets[name];
      var sh = { name: name, aoa: SF.sheetToAoa(ws) };
      if (opts.raw) sh.rawAoa = SF.sheetToRawAoa(ws);
      return sh;
    });
    return sheets;
  };

  /* ── 데이터 보호: 앞자리 0 · 15자리 초과 긴 숫자를 텍스트로 유지 ──
   * Excel은 00123 → 123, 16자리 이상 숫자 → 1.23E+15로 바꿔 버리므로
   * 해당 문자열 셀을 텍스트 서식('@')으로 표시하고, 15자리 넘는 JS 숫자도 문자열로 바꾼다. */
  var PROTECT_RES = [
    /^0\d+$/,                                   /* 00123, 007 */
    /^0\d{1,3}-\d{3,4}-\d{4}$/,                 /* 010-1234-5678, 02-123-4567 */
    /^01\d{8,9}$/,                              /* 01012345678 */
    /^\d{6}-\d{7}$/,                            /* 주민등록번호 */
    /^\d{3}-\d{2}-\d{5}$/,                     /* 사업자등록번호 */
    /^\d{4}[-\s]?\d{4}[-\s]?\d{4}[-\s]?\d{4}$/ /* 카드번호 */
  ];
  SF.isProtectedText = function (v) {
    if (typeof v !== 'string') return false;
    var s = v.trim();
    if (!s) return false;
    if (/^\d+$/.test(s) && s.length > 15) return true;
    if (/^\+?\d[\d\-\s.]+$/.test(s) && s.replace(/[^0-9]/g, '').length > 15) return true;
    for (var i = 0; i < PROTECT_RES.length; i++) if (PROTECT_RES[i].test(s)) return true;
    if (/^\d{3,6}-\d{2,6}-\d{4,8}$/.test(s)) return true;   /* 계좌번호 110-123-456789 등 */
    return false;
  };
  SF.isLongNumber = function (v) {
    return typeof v === 'number' && isFinite(v) && Math.abs(v) >= 1e15;
  };
  SF.countProtected = function (aoa) {
    var n = 0;
    (aoa || []).forEach(function (row) {
      (row || []).forEach(function (v) { if (SF.isProtectedText(v) || SF.isLongNumber(v)) n++; });
    });
    return n;
  };

  /* 보호 옵션이 켜진 AOA → 시트 생성 후 보호 셀에 텍스트 서식('@') 부여 */
  SF.aoaToSheetSafe = function (aoa, opts, cellDates) {
    opts = opts || {};
    var rows = aoa && aoa.length ? aoa : [['']];
    if (opts.protect === false) {
      return XLSX.utils.aoa_to_sheet(rows, cellDates ? { cellDates: true } : undefined);
    }
    var marks = [];
    var prepared = rows.map(function (row, r) {
      return (row || []).map(function (v, c) {
        if (SF.isProtectedText(v)) { marks.push([r, c, String(v)]); return String(v); }
        if (SF.isLongNumber(v)) { var s = String(v); marks.push([r, c, s]); return s; }
        return v == null ? '' : v;
      });
    });
    var ws = XLSX.utils.aoa_to_sheet(prepared, cellDates ? { cellDates: true } : undefined);
    marks.forEach(function (m) {
      var addr = XLSX.utils.encode_cell({ r: m[0], c: m[1] });
      var cellObj = ws[addr];
      if (!cellObj) { cellObj = { t: 's', v: m[2] }; ws[addr] = cellObj; }
      cellObj.t = 's';
      cellObj.v = m[2];
      cellObj.z = '@';
      delete cellObj.w;
    });
    return ws;
  };

  SF.sheetsToXLSX = function (sheets, opts) {
    opts = opts || {};
    var wb = XLSX.utils.book_new();
    var used = {};
    sheets.forEach(function (sh) {
      var ws = SF.aoaToSheetSafe(sh.aoa, opts, !!opts.cellDates);
      XLSX.utils.book_append_sheet(wb, ws, SF.sanitizeSheetName(sh.name, used));
    });
    var wopts = { bookType: 'xlsx', type: 'array', compression: true };
    if (opts.cellDates) wopts.cellDates = true;
    var out = XLSX.write(wb, wopts);
    return new Uint8Array(out);
  };

  SF.xlsxBytes = function (sheets, opts) {
    return SF.sheetsToXLSX(sheets, opts);
  };

  SF.isXlsxExt = function (name) {
    var e = SF.ext(name);
    return e === 'xlsx' || e === 'xlsm' || e === 'xls' || e === 'xlsb' || e === 'ods';
  };
  SF.isCsvExt = function (name) {
    var e = SF.ext(name);
    return e === 'csv' || e === 'tsv' || e === 'txt' || e === 'tab';
  };

  SF.sniffKind = function (u8, name) {
    if (SF.isCsvExt(name) && !SF.isXlsxExt(name)) return 'csv';
    if (SF.isXlsxExt(name)) return 'xlsx';
    if (u8 && u8.length >= 4) {
      if (u8[0] === 0x50 && u8[1] === 0x4B && (u8[2] === 0x03 || u8[2] === 0x05 || u8[2] === 0x07)) return 'xlsx';
      if (u8[0] === 0xD0 && u8[1] === 0xCF && u8[2] === 0x11 && u8[3] === 0xE0) return 'xlsx';
    }
    if (SF.isCsvExt(name)) return 'csv';
    return 'csv';
  };

  /*
   * 파일 하나 읽기 → { name, kind, bytes, encoding, delimiter, sheets:[{name, aoa}] }
   * opts: { delimiter: 'auto'|문자, encoding: 'auto'|enc }
   */
  /* 텍스트(붙여넣기·샘플)를 표 소스로 변환 — readTable 결과와 같은 모양 */
  SF.tableFromText = function (text, name, opts) {
    opts = opts || {};
    var parsed = SF.parseCSV(String(text == null ? '' : text), opts.delimiter || 'auto');
    return {
      name: name, kind: 'csv', text: String(text == null ? '' : text),
      bytes: new TextEncoder().encode(String(text == null ? '' : text)),
      encoding: 'utf-8', encInfo: { enc: 'utf-8', confidence: 'manual' },
      delimiter: parsed.delimiter,
      sheets: [{ name: SF.baseName(name), aoa: parsed.aoa }]
    };
  };

  SF.readTable = function (file, opts) {
    opts = opts || {};
    return SF.readU8(file).then(function (u8) {
      var kind = SF.sniffKind(u8, file.name);
      if (kind === 'xlsx') {
        var sheets;
        try { sheets = SF.readXlsx(u8, { raw: !!opts.raw }); }
        catch (e) { throw new Error(SF.t('c.xlsxErr')); }
        return { name: file.name, kind: 'xlsx', bytes: u8, sheets: sheets };
      }
      var encInfo;
      var enc = opts.encoding && opts.encoding !== 'auto' ? opts.encoding : null;
      if (enc === 'cp949') enc = 'euc-kr';
      if (!enc) { encInfo = SF.detectEncoding(u8); enc = encInfo.enc; }
      else encInfo = { enc: enc, confidence: 'manual' };
      var text = SF.decodeText(u8, enc);
      var parsed = SF.parseCSV(text, opts.delimiter || 'auto');
      return {
        name: file.name, kind: 'csv', bytes: u8, encoding: enc, encInfo: encInfo,
        delimiter: parsed.delimiter,
        sheets: [{ name: SF.baseName(file.name), aoa: parsed.aoa }]
      };
    });
  };

  /* ── ZIP (fflate) ──────────────────────────────────── */
  SF.zip = function (entries) {
    var files = {};
    entries.forEach(function (en) {
      files[en.name] = [en.data, { level: 6 }];
    });
    return fflate.zipSync(files, { level: 6 });
  };

  SF.unzip = function (u8) {
    var out = fflate.unzipSync(u8);
    return Object.keys(out).map(function (n) { return { name: n, data: out[n] }; });
  };

  /* ── 표 렌더링 ─────────────────────────────────────── */
  SF.renderGrid = function (container, aoa, opts) {
    opts = opts || {};
    var maxRows = opts.maxRows || 200;
    var headerRow = !!opts.header;
    var rows = aoa || [];
    var start = headerRow ? 1 : 0;
    var totalData = Math.max(0, rows.length - start);
    var show = Math.min(totalData, opts.includeHeaderInMax ? maxRows - 1 : maxRows);
    container.textContent = '';
    var table = document.createElement('table');
    table.className = 'data-grid';
    var thead = document.createElement('thead');
    var htr = document.createElement('tr');
    var rnTh = document.createElement('th');
    rnTh.className = 'rn';
    rnTh.textContent = '#';
    htr.appendChild(rnTh);
    var cols = SF.aoaWidth(rows);
    var labels = opts.labels || (headerRow && rows.length ? rows[0] : null);
    for (var c = 0; c < cols; c++) {
      var th = document.createElement('th');
      th.textContent = labels ? String(labels[c] == null ? '' : labels[c]) : SF.t('c.colN', { n: c + 1 });
      if (opts.headCls) { var hc = opts.headCls(c); if (hc) th.className = hc; }
      htr.appendChild(th);
    }
    thead.appendChild(htr);
    table.appendChild(thead);
    var tbody = document.createElement('tbody');
    for (var i = 0; i < show; i++) {
      var dataIdx = start + i;
      var tr = document.createElement('tr');
      if (opts.rowCls) { var rc = opts.rowCls(dataIdx); if (rc) tr.className = rc; }
      var rn = document.createElement('td');
      rn.className = 'rn';
      rn.textContent = String(dataIdx + 1);
      tr.appendChild(rn);
      for (var j = 0; j < cols; j++) {
        var td = document.createElement('td');
        var val = rows[dataIdx] && rows[dataIdx][j] != null ? String(rows[dataIdx][j]) : '';
        td.textContent = val;
        if (opts.cellCls) { var cc = opts.cellCls(dataIdx, j, val); if (cc) td.className = cc; }
        tr.appendChild(td);
      }
      tbody.appendChild(tr);
    }
    table.appendChild(tbody);
    container.appendChild(table);
    return { shown: show, total: totalData };
  };

  SF.setCaption = function (id, text) {
    var el = $(id);
    if (el) el.textContent = text || '';
  };

  /* ── 드롭 · 입력 ───────────────────────────────────── */
  SF.bindDrop = function (drop, input, onFiles, opts) {
    opts = opts || {};
    if (!drop || !input) return;
    input.multiple = !!opts.multiple;
    drop.addEventListener('click', function (e) {
      if (e.target === input) return;
      input.click();
    });
    drop.addEventListener('keydown', function (e) {
      if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); input.click(); }
    });
    input.addEventListener('change', function () {
      var files = Array.prototype.slice.call(input.files || []);
      input.value = '';
      if (files.length) onFiles(files);
    });
    ['dragenter', 'dragover'].forEach(function (ev) {
      drop.addEventListener(ev, function (e) { e.preventDefault(); e.stopPropagation(); drop.classList.add('is-drag'); });
    });
    ['dragleave', 'dragend'].forEach(function (ev) {
      drop.addEventListener(ev, function (e) { e.preventDefault(); drop.classList.remove('is-drag'); });
    });
    drop.addEventListener('drop', function (e) {
      e.preventDefault(); e.stopPropagation();
      drop.classList.remove('is-drag');
      var dt = e.dataTransfer;
      if (!dt || !dt.files) return;
      var files = Array.prototype.slice.call(dt.files);
      if (!opts.multiple && files.length > 1) files = files.slice(0, 1);
      if (files.length) onFiles(files);
    });
  };

  /*
   * 붙여넣기 상자(#paste-area · #paste-load) + 샘플(#sample-btn) + 페이지 Ctrl+V 를 연결.
   * onText(text, name): 표 텍스트를 받아 각 도구가 로드한다.
   */
  SF.bindPasteAndSample = function (sampleKind, onText) {
    var ta = $('paste-area');
    var loadBtn = $('paste-load');
    var sampleBtn = $('sample-btn');
    var timer = null;
    function loadPaste() {
      clearTimeout(timer);
      var text = ta ? ta.value : '';
      if (!text || !text.replace(/\s+/g, '')) { SF.setStatus(SF.t('core.pasteEmpty'), 'error'); return; }
      onText(text, SF.t('c.pasteName') + '.csv', false);
    }
    if (loadBtn) loadBtn.addEventListener('click', loadPaste);
    if (ta) {
      ta.addEventListener('input', function () {
        clearTimeout(timer);
        if (!ta.value.replace(/\s+/g, '')) return;
        timer = setTimeout(loadPaste, 600);
      });
    }
    if (sampleBtn) {
      sampleBtn.addEventListener('click', function () {
        clearTimeout(timer);
        var text = SF.sample(sampleKind);
        if (ta) ta.value = text;
        onText(text, SF.t('c.sampleName') + '.csv', true);
      });
    }
    document.addEventListener('paste', function (e) {
      var tgt = e.target;
      if (tgt && (tgt.tagName === 'TEXTAREA' || tgt.tagName === 'INPUT' || tgt.isContentEditable)) return;
      var cd = e.clipboardData || window.clipboardData;
      if (!cd) return;
      var text = cd.getData('text/plain') || '';
      if (!text.replace(/\s+/g, '')) return;
      e.preventDefault();
      clearTimeout(timer);
      if (ta) ta.value = text;
      onText(text, SF.t('c.pasteName') + '.csv', false);
    });
  };

  SF.on = function (id, ev, fn) {
    var el = typeof id === 'string' ? $(id) : id;
    if (el) el.addEventListener(ev, fn);
  };

  SF.setChips = function (ids, activeId) {
    ids.forEach(function (id) {
      var el = $(id);
      if (!el) return;
      el.setAttribute('aria-pressed', id === activeId ? 'true' : 'false');
    });
  };

  SF.infoGrid = function (id, items) {
    var el = $(id);
    if (!el) return;
    el.textContent = '';
    items.forEach(function (it) {
      var d = document.createElement('div');
      var dt = document.createElement('dt');
      dt.textContent = it[0];
      var dd = document.createElement('dd');
      dd.textContent = it[1] == null ? '-' : String(it[1]);
      d.appendChild(dt); d.appendChild(dd);
      el.appendChild(d);
    });
  };

  SF.statCards = function (id, items) {
    var el = $(id);
    if (!el) return;
    el.textContent = '';
    el.className = 'stat-cards';
    items.forEach(function (it) {
      var c = document.createElement('div');
      c.className = 'stat-card' + (it[2] ? ' ' + it[2] : '');
      var k = document.createElement('span'); k.className = 'k'; k.textContent = it[0];
      var v = document.createElement('span'); v.className = 'v'; v.textContent = String(it[1]);
      c.appendChild(k); c.appendChild(v);
      el.appendChild(c);
    });
  };

  SF.resultStats = function (id, items) {
    var el = $(id);
    if (!el) return;
    el.textContent = '';
    items.forEach(function (it) {
      var s = document.createElement('span');
      s.appendChild(document.createTextNode(it[0] + ' '));
      var b = document.createElement('b');
      b.textContent = String(it[1]);
      s.appendChild(b);
      el.appendChild(s);
    });
  };

  SF.setResult = function (r) {
    var panel = $('result-panel');
    if (!panel) return;
    panel.hidden = false;
    var nm = $('result-name'); if (nm) nm.textContent = r.name;
    var sb = $('result-sub'); if (sb) sb.textContent = r.sub || '';
    var note = $('result-note'); if (note) note.textContent = r.note || '';
    window.__sfLastResult = r;
    if (r.stats) SF.resultStats('result-stats', r.stats);
    if (r.after) r.after();
  };

  SF.bindRedownload = function () {
    var btn = $('result-dl');
    if (!btn) return;
    btn.addEventListener('click', function () {
      var r = window.__sfLastResult;
      if (!r) return;
      SF.download(r.bytes, r.name, r.mime);
      SF.toast(SF.t('c.redownload'));
    });
  };

  SF.delimLabel = function (d) {
    if (d === '\t') return SF.t('c.delimTab');
    if (d === ',') return SF.t('c.delimComma');
    if (d === ';') return SF.t('c.delimSemi');
    if (d === '|') return SF.t('c.delimPipe');
    if (d === ' ') return SF.t('c.delimSpace');
    return d ? JSON.stringify(d) : SF.t('c.delimAuto');
  };

  SF.escRe = function (s) { return String(s).replace(/[.*+?^${}()|[\]\\]/g, '\\$&'); };

  /* 열 번호 → A, B, ... AA */
  SF.colLetter = function (i) {
    var s = '';
    i = Number(i);
    while (i >= 0) { s = String.fromCharCode(65 + (i % 26)) + s; i = Math.floor(i / 26) - 1; }
    return s;
  };

  /* ── 헤더 드롭다운 네비게이션 ───────────────────────── */
  function initNav() {
    var navs = Array.prototype.slice.call(document.querySelectorAll('.nav-dd'));
    function closeAll(except) {
      navs.forEach(function (nav) {
        if (nav === except) return;
        var btn = nav.querySelector('.nav-dd-btn');
        var menu = nav.querySelector('.dd-menu');
        if (btn) btn.setAttribute('aria-expanded', 'false');
        if (menu) menu.hidden = true;
      });
    }
    navs.forEach(function (nav) {
      var btn = nav.querySelector('.nav-dd-btn');
      var menu = nav.querySelector('.dd-menu');
      if (!btn || !menu) return;
      btn.addEventListener('click', function (e) {
        e.preventDefault();
        var open = btn.getAttribute('aria-expanded') === 'true';
        closeAll(open ? null : nav);
        btn.setAttribute('aria-expanded', open ? 'false' : 'true');
        menu.hidden = open;
      });
      document.addEventListener('click', function (e) {
        if (!nav.contains(e.target)) { btn.setAttribute('aria-expanded', 'false'); menu.hidden = true; }
      });
    });
    document.addEventListener('keydown', function (e) { if (e.key === 'Escape') closeAll(null); });
  }
  SF.initNav = initNav;

  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', initNav);
  else initNav();

  window.SF = SF;
})();
