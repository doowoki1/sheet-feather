/* SheetFeather — CSV 깨진 한글·일본어 인코딩 복구 (UTF-8 / EUC-KR / Shift-JIS) */
(function () {
  'use strict';
  var $ = SF.$;
  var state = null;

  var DST_INFO = {
    'utf-8-bom': { label: 'UTF-8 (BOM 포함)', suffix: 'utf8-bom', note: 'Excel에서 한글을 바로 열 수 있도록 BOM을 붙입니다.' },
    'utf-8': { label: 'UTF-8 (BOM 없음)', suffix: 'utf8', note: '웹·개발 도구·다른 사이트 업로드용입니다.' },
    'euc-kr': { label: 'EUC-KR (CP949)', suffix: 'euckr', note: '한국 레거시 시스템·구형 Excel용입니다.' },
    'shift_jis': { label: 'Shift-JIS', suffix: 'sjis', note: '일본 레거시 시스템·구형 Excel용입니다.' },
    'utf-16le': { label: 'UTF-16 LE', suffix: 'utf16', note: 'BOM을 포함한 UTF-16 LE로 저장합니다.' }
  };

  SF.bindDrop($('drop'), $('file-input'), function (files) { loadFile(files[0]); }, { multiple: false });
  SF.bindRedownload();

  function loadFile(file) {
    if (!file) return;
    SF.setStatus('파일을 읽는 중…', 'busy');
    SF.readU8(file).then(function (u8) {
      state = { file: file, name: file.name, bytes: u8, detected: SF.detectEncoding(u8) };
      $('editor-panel').hidden = false;
      $('result-panel').hidden = true;
      $('file-name').textContent = file.name;
      $('file-meta').textContent = 'CSV 파일 · ' + SF.fmtBytes(u8.length);
      $('run-btn').disabled = false;
      decodeAndShow();
      SF.setStatus('인코딩을 감지했습니다. 깨진 글자가 보이면 "읽는 인코딩"을 직접 바꿔 보세요.', 'ok');
    }).catch(function (err) {
      SF.setStatus(err.message || '파일을 읽지 못했습니다.', 'error');
    });
  }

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
    var confTxt = { high: '높음', medium: '보통', low: '낮음', manual: '직접 선택' }[state.detected.confidence];
    if ($('src-enc').value === 'auto') confTxt = { high: '높음', medium: '보통', low: '낮음' }[state.detected.confidence] || '-';
    SF.infoGrid('info-grid', [
      ['감지된 인코딩', SF.encLabel(state.detected.enc)],
      ['지금 읽는 인코딩', SF.encLabel(enc)],
      ['감지 신뢰도', confTxt],
      ['읽지 못한 글자', SF.fmtNum(bad) + '개'],
      ['행 × 열', SF.fmtNum(aoa.length) + ' × ' + SF.fmtNum(cols)],
      ['줄바꿈', /\r\n/.test(text) ? 'CRLF (Windows)' : (/\n/.test(text) ? 'LF' : '없음')]
    ]);
    $('editor-meta').textContent = SF.encLabel(enc) + ' → ' + DST_INFO[$('dst-enc').value].label;
    SF.renderGrid($('preview'), aoa, { header: false, maxRows: 80 });
    $('preview-cap').textContent = '지금 인코딩으로 읽은 앞 80행 미리보기 · 전체 ' + SF.fmtNum(aoa.length) + '행' + (bad ? ' · 깨진 글자 ' + bad + '개' : '');
  }

  SF.on('src-enc', 'change', decodeAndShow);
  SF.on('delim', 'change', decodeAndShow);
  SF.on('dst-enc', 'change', function () {
    if (!state) return;
    $('editor-meta').textContent = SF.encLabel(state.enc) + ' → ' + DST_INFO[$('dst-enc').value].label;
    $('format-note').textContent = DST_INFO[$('dst-enc').value].note;
  });

  SF.on('run-btn', 'click', function () {
    if (!state) return;
    try {
      var dst = $('dst-enc').value;
      var info = DST_INFO[dst];
      var res = SF.encodeText(state.text, dst);
      var outName = SF.sanitizeFileName(SF.baseName(state.name || state.file.name), 'sheet') + '_' + info.suffix + '.csv';
      var stats = [
        ['원본', SF.encLabel(state.detected.enc)],
        ['저장', info.label],
        ['크기', SF.fmtBytes(state.bytes.length) + ' → ' + SF.fmtBytes(res.bytes.length)]
      ];
      if (res.unmapped > 0) stats.push(['인코딩 불가 문자', SF.fmtNum(res.unmapped) + '개 ( ? 로 대체)']);
      SF.setResult({
        bytes: res.bytes, name: outName, mime: 'text/csv',
        sub: info.label + ' · ' + SF.fmtBytes(res.bytes.length),
        stats: stats,
        note: (res.unmapped > 0 ? '저장 인코딩으로 표현할 수 없는 글자 ' + SF.fmtNum(res.unmapped) + '개는 ? 로 바뀌었습니다. UTF-8 저장을 권장합니다. ' : '') + info.note
      });
      SF.download(res.bytes, outName, 'text/csv');
      SF.setStatus(info.label + '로 변환했습니다.' + (res.unmapped > 0 ? ' 인코딩 불가 문자 ' + SF.fmtNum(res.unmapped) + '개는 ? 로 대체되었습니다.' : ''), res.unmapped > 0 ? 'ok' : 'ok');
    } catch (err) {
      SF.setStatus('변환 중 문제가 생겼습니다: ' + (err.message || err), 'error');
    }
  });
})();
