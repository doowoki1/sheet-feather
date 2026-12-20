/* SheetFeather — CSV 깨진 한글·일본어 인코딩 복구 (UTF-8 / EUC-KR / Shift-JIS) */
(function () {
  'use strict';
  var $ = SF.$;
  var t = SF.t;
  var state = null;

  var DST_INFO = {
    'utf-8-bom': { suffix: 'utf8-bom' },
    'utf-8': { suffix: 'utf8' },
    'euc-kr': { suffix: 'euckr' },
    'shift_jis': { suffix: 'sjis' },
    'utf-16le': { suffix: 'utf16' }
  };
  function dstKey(k) { return k === 'utf-8-bom' ? 'utf8-bom' : k; }
  function dstLabel(k) { return t('ef.dst_' + dstKey(k) + '_label'); }
  function dstNote(k) { return t('ef.dst_' + dstKey(k) + '_note'); }

  SF.bindDrop($('drop'), $('file-input'), function (files) { loadFile(files[0]); }, { multiple: false });
  SF.bindRedownload();

  function applyBytes(name, u8) {
    state = { file: null, name: name, bytes: u8, detected: SF.detectEncoding(u8) };
    $('editor-panel').hidden = false;
    $('result-panel').hidden = true;
    $('file-name').textContent = name;
    $('file-meta').textContent = t('ef.fileMeta', { size: SF.fmtBytes(u8.length) });
    $('run-btn').disabled = false;
    $('format-note').textContent = dstNote($('dst-enc').value);
    decodeAndShow();
  }

  function loadFile(file) {
    if (!file) return;
    SF.setStatus(t('ef.reading'), 'busy');
    SF.readU8(file).then(function (u8) {
      applyBytes(file.name, u8);
      SF.setStatus(t('ef.readOk'), 'ok');
    }).catch(function (err) {
      SF.setStatus(err.message || t('c.readErr'), 'error');
    });
  }

  /* 샘플: 실제 CP949(EUC-KR)로 저장된 글자가 깨진 CSV 바이트를 그대로 불러온다 */
  function b64ToBytes(b64) {
    var bin = atob(b64);
    var out = new Uint8Array(bin.length);
    for (var i = 0; i < bin.length; i++) out[i] = bin.charCodeAt(i) & 0xFF;
    return out;
  }
  SF.on('sample-btn', 'click', function () {
    try {
      var u8 = b64ToBytes(SF.sample('encoding_b64'));
      applyBytes(t('ef.sampleName') + '.csv', u8);
      SF.setStatus(t('ef.sampleOk'), 'ok');
    } catch (err) {
      SF.setStatus((err && err.message) || t('c.readErr'), 'error');
    }
  });

  function currentSrcEnc() {
    var v = $('src-enc').value;
    if (v === 'auto') return state.detected.enc;
    return v;
  }

  function decodeAndShow() {
    if (!state) return;
    var enc = currentSrcEnc();
    var text = SF.decodeText(state.bytes, enc);
    var bad = (text.match(/\uFFFD/g) || []).length;
    state.enc = enc;
    state.text = text;
    state.bad = bad;
    var parsed = SF.parseCSV(text, $('delim').value);
    var aoa = parsed.aoa;
    var cols = SF.aoaWidth(aoa);
    var confTxt = { high: t('c.confHigh'), medium: t('c.confMedium'), low: t('c.confLow'), manual: t('c.confManual') }[state.detected.confidence];
    if ($('src-enc').value === 'auto') confTxt = { high: t('c.confHigh'), medium: t('c.confMedium'), low: t('c.confLow') }[state.detected.confidence] || '-';
    SF.infoGrid('info-grid', [
      [t('ef.detectedEnc'), SF.encLabel(state.detected.enc)],
      [t('ef.readingEnc'), SF.encLabel(enc)],
      [t('ef.confidence'), confTxt],
      [t('ef.badChars'), t('ef.badCharsN', { n: SF.fmtNum(bad) })],
      [t('ef.rowsCols'), SF.fmtNum(aoa.length) + ' × ' + SF.fmtNum(cols)],
      [t('ef.lineEnd'), /\r\n/.test(text) ? t('ef.crlf') : (/\n/.test(text) ? t('ef.lf') : t('ef.none'))]
    ]);
    $('editor-meta').textContent = SF.encLabel(enc) + ' → ' + dstLabel($('dst-enc').value);
    SF.renderGrid($('preview'), aoa, { header: false, maxRows: 80 });
    $('preview-cap').textContent = bad
      ? t('ef.previewCapBad', { rows: SF.fmtNum(aoa.length), n: bad })
      : t('ef.previewCap', { rows: SF.fmtNum(aoa.length) });
  }

  SF.on('src-enc', 'change', decodeAndShow);
  SF.on('delim', 'change', decodeAndShow);
  SF.on('dst-enc', 'change', function () {
    if (!state) return;
    $('editor-meta').textContent = SF.encLabel(state.enc) + ' → ' + dstLabel($('dst-enc').value);
    $('format-note').textContent = dstNote($('dst-enc').value);
  });

  SF.on('run-btn', 'click', function () {
    if (!state) return;
    try {
      var dst = $('dst-enc').value;
      var info = DST_INFO[dst];
      var res = SF.encodeText(state.text, dst);
      var outName = SF.sanitizeFileName(SF.baseName(state.name), 'sheet') + '_' + info.suffix + '.csv';
      var stats = [
        [t('ef.statSrc'), SF.encLabel(state.detected.enc)],
        [t('ef.statDst'), dstLabel(dst)],
        [t('ef.statSize'), SF.fmtBytes(state.bytes.length) + ' → ' + SF.fmtBytes(res.bytes.length)]
      ];
      if (res.unmapped > 0) stats.push([t('ef.unmappedStat'), t('ef.unmappedVal', { n: SF.fmtNum(res.unmapped) })]);
      SF.setResult({
        bytes: res.bytes, name: outName, mime: 'text/csv',
        sub: dstLabel(dst) + ' · ' + SF.fmtBytes(res.bytes.length),
        stats: stats,
        note: (res.unmapped > 0 ? t('ef.unmappedNote', { n: SF.fmtNum(res.unmapped) }) : '') + dstNote(dst)
      });
      SF.download(res.bytes, outName, 'text/csv');
      SF.setStatus(t('ef.done', { label: dstLabel(dst) }) + (res.unmapped > 0 ? t('ef.doneUnmapped', { n: SF.fmtNum(res.unmapped) }) : ''), 'ok');
    } catch (err) {
      SF.setStatus(t('ef.fail', { msg: err.message || err }), 'error');
    }
  });
})();
