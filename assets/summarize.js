/* SheetFeather group-by summarizer. Plain script; include in obfuscation on next build. */
(function () {
  'use strict';
  var host = location.hostname.replace(/\.$/, '').toLowerCase();
  if (['doowoki1.github.io', 'sheetfeather.com', 'www.sheetfeather.com', 'localhost', '127.0.0.1', ''].indexOf(host) < 0) return;
  var lang = (document.documentElement.lang || 'ko').slice(0, 2);
  var T = {
    ko: { rows: '행', groups: '그룹', need: '표를 붙여넣거나 CSV 파일을 올려 주세요.', done: '집계 완료', group: '그룹', count: '개수', sum: '합계', avg: '평균', median: '중앙값', min: '최소', max: '최대', distinct: '고윳값', missing: '결측' },
    en: { rows: 'rows', groups: 'groups', need: 'Paste a table or upload a CSV file first.', done: 'Summary ready', group: 'Group', count: 'Count', sum: 'Sum', avg: 'Average', median: 'Median', min: 'Min', max: 'Max', distinct: 'Distinct', missing: 'Missing' },
    ja: { rows: '行', groups: 'グループ', need: '表を貼り付けるかCSVファイルを選んでください。', done: '集計完了', group: 'グループ', count: '件数', sum: '合計', avg: '平均', median: '中央値', min: '最小', max: '最大', distinct: 'ユニーク値', missing: '欠損' }
  }[lang] || {};
  var $ = function (id) { return document.getElementById(id); };
  var rows = [], header = [], result = null;

  function parse(text) {
    text = text.replace(/^\uFEFF/, '').trim();
    if (!text) return [];
    var delim = text.split('\n')[0].indexOf('\t') >= 0 ? '\t' : ',';
    var out = [], row = [], cell = '', q = false;
    for (var i = 0; i < text.length; i++) {
      var c = text[i];
      if (q) {
        if (c === '"') { if (text[i + 1] === '"') { cell += '"'; i++; } else q = false; }
        else cell += c;
      } else if (c === '"') q = true;
      else if (c === delim) { row.push(cell); cell = ''; }
      else if (c === '\n') { row.push(cell.replace(/\r$/, '')); out.push(row); row = []; cell = ''; }
      else cell += c;
    }
    row.push(cell.replace(/\r$/, '')); out.push(row);
    return out.filter(function (r) { return r.some(function (v) { return String(v).trim() !== ''; }); });
  }
  function load(text) {
    var all = parse(text);
    if (all.length < 2) { header = []; rows = []; fillSelects(); return; }
    header = all[0].map(function (h, i) { return String(h).trim() || ('Column ' + (i + 1)); });
    rows = all.slice(1);
    fillSelects();
    $('sum-status').textContent = rows.length + ' ' + T.rows;
  }
  function fillSelects() {
    ['sum-group', 'sum-value'].forEach(function (id, k) {
      var sel = $(id); sel.innerHTML = '';
      header.forEach(function (h, i) {
        var o = document.createElement('option'); o.value = i; o.textContent = h; sel.appendChild(o);
      });
      if (header.length > 1) sel.value = k === 0 ? 0 : header.length - 1;
    });
  }
  function num(v) {
    var s = String(v == null ? '' : v).trim().replace(/,/g, '').replace(/%$/, '');
    if (s === '') return null;
    var n = Number(s);
    return isFinite(n) ? n : null;
  }
  function fmt(n) {
    if (n == null || !isFinite(n)) return '';
    return Math.round(n * 10000) / 10000;
  }
  function summarize() {
    if (!rows.length) { $('sum-status').textContent = T.need; return; }
    var gi = Number($('sum-group').value), vi = Number($('sum-value').value);
    var map = {}, order = [];
    rows.forEach(function (r) {
      var key = String(r[gi] == null ? '' : r[gi]).trim() || '(blank)';
      if (!map[key]) { map[key] = { key: key, count: 0, vals: [], distinct: {}, missing: 0 }; order.push(key); }
      var g = map[key]; g.count++;
      var raw = String(r[vi] == null ? '' : r[vi]).trim();
      if (raw === '') g.missing++; else g.distinct[raw] = 1;
      var n = num(raw); if (n != null) g.vals.push(n);
    });
    result = order.map(function (key) {
      var g = map[key], v = g.vals.slice().sort(function (a, b) { return a - b; });
      var sum = v.reduce(function (a, b) { return a + b; }, 0);
      var med = v.length ? (v.length % 2 ? v[(v.length - 1) / 2] : (v[v.length / 2 - 1] + v[v.length / 2]) / 2) : null;
      return [g.key, g.count, fmt(sum), v.length ? fmt(sum / v.length) : '', fmt(med),
        v.length ? fmt(v[0]) : '', v.length ? fmt(v[v.length - 1]) : '',
        Object.keys(g.distinct).length, g.missing];
    }).sort(function (a, b) { return (b[2] || 0) - (a[2] || 0); });
    var heads = [header[gi] || T.group, T.count, T.sum, T.avg, T.median, T.min, T.max, T.distinct, T.missing];
    var maxSum = Math.max.apply(null, result.map(function (r) { return Math.abs(r[2] || 0); }).concat([1]));
    var html = '<table style="border-collapse:collapse;width:100%"><thead><tr>' +
      heads.map(function (h) { return '<th style="text-align:left;padding:6px;border-bottom:2px solid #ccc">' + escapeHtml(h) + '</th>'; }).join('') +
      '<th style="text-align:left;padding:6px;border-bottom:2px solid #ccc">' + escapeHtml(T.sum) + '</th></tr></thead><tbody>';
    result.forEach(function (r) {
      html += '<tr>' + r.map(function (c) { return '<td style="padding:6px;border-bottom:1px solid #e5e5e5">' + escapeHtml(String(c)) + '</td>'; }).join('') +
        '<td style="padding:6px;border-bottom:1px solid #e5e5e5;min-width:120px"><div style="height:14px;background:#2e7d32;width:' + Math.round(Math.abs(r[2] || 0) / maxSum * 100) + '%"></div></td></tr>';
    });
    html += '</tbody></table>';
    $('sum-result').innerHTML = html;
    $('sum-download').disabled = false;
    $('sum-status').textContent = T.done + ' · ' + result.length + ' ' + T.groups + ' · ' + rows.length + ' ' + T.rows;
    result._heads = heads;
  }
  function escapeHtml(s) {
    return s.replace(/[&<>"']/g, function (c) { return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]; });
  }
  function csvCell(v) {
    var s = String(v == null ? '' : v);
    if (/^[=+\-@\t\r]/.test(s)) s = "'" + s;
    return /[",\n]/.test(s) ? '"' + s.replace(/"/g, '""') + '"' : s;
  }
  $('sum-paste').addEventListener('input', function () { load(this.value); });
  $('sum-file').addEventListener('change', function () {
    var f = this.files && this.files[0]; if (!f) return;
    f.text().then(function (t) { $('sum-paste').value = t; load(t); });
  });
  $('sum-sample').addEventListener('click', function () {
    var s = 'Region,Product,Sales\nSeoul,Apple,120\nBusan,Apple,90\nSeoul,Banana,80\nBusan,Banana,60\nSeoul,Apple,40\nDaegu,Apple,55';
    $('sum-paste').value = s; load(s); summarize();
  });
  $('sum-run').addEventListener('click', summarize);
  $('sum-download').addEventListener('click', function () {
    if (!result) return;
    var lines = [result._heads.map(csvCell).join(',')].concat(result.map(function (r) { return r.map(csvCell).join(','); }));
    var blob = new Blob(['\uFEFF' + lines.join('\n')], { type: 'text/csv;charset=utf-8' });
    var a = document.createElement('a');
    a.href = URL.createObjectURL(blob); a.download = 'sheetfeather-summary.csv'; a.click();
    setTimeout(function () { URL.revokeObjectURL(a.href); }, 1000);
  });
})();
