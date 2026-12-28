/* SheetFeather site extras: SW registration, settings memory, large/unsupported file notice.
   Plain script (not obfuscated); include in obfuscation on next build. */
(function () {
  'use strict';
  var lang = (document.documentElement.lang || 'ko').slice(0, 2);
  var base = location.pathname.indexOf('/en/') > -1 || location.pathname.indexOf('/ja/') > -1 ? '../' : './';

  if ('serviceWorker' in navigator) {
    window.addEventListener('load', function () {
      navigator.serviceWorker.register(base + 'sw.js').catch(function () {});
    });
  }

  /* Settings memory: select/number/range only, never file contents */
  try {
    var key = 'sf-settings:' + location.pathname;
    var saved = JSON.parse(localStorage.getItem(key) || '{}');
    var fields = document.querySelectorAll('select[id], input[type="number"][id], input[type="range"][id]');
    fields.forEach(function (el) {
      if (saved[el.id] != null) {
        el.value = saved[el.id];
        el.dispatchEvent(new Event('change', { bubbles: true }));
      }
      el.addEventListener('change', function () {
        saved[el.id] = el.value;
        try { localStorage.setItem(key, JSON.stringify(saved)); } catch (e) {}
      });
    });
  } catch (e) {}

  /* Large / unsupported file notice (20MB+, .ods/.numbers) */
  var MSG = {
    ko: { large: '큰 파일입니다. 처리에 시간이 걸리고 브라우저 메모리를 많이 쓸 수 있어요. 멈춘 것처럼 보이면 잠시 기다려 주세요. 너무 크면 쪼개기 도구로 먼저 나눠 보세요.',
          unsup: '이 형식(.ods/.numbers)은 지원하지 않습니다. XLSX나 CSV로 저장한 뒤 올려 주세요.' },
    en: { large: 'This is a large file. Processing may take a while and use a lot of browser memory. If it looks frozen, please wait. For very large files, split them first with the split tool.',
          unsup: 'This format (.ods/.numbers) is not supported. Please save it as XLSX or CSV first.' },
    ja: { large: '大きなファイルです。処理に時間がかかり、ブラウザのメモリを多く使う場合があります。止まったように見えても少しお待ちください。大きすぎる場合は分割ツールで先に分けてください。',
          unsup: 'この形式（.ods/.numbers）は対応していません。XLSX か CSV に保存してからアップロードしてください。' }
  };
  var msg = MSG[lang] || MSG.ko;
  function banner(text) {
    var old = document.getElementById('sf-file-notice');
    if (old) old.remove();
    var d = document.createElement('div');
    d.id = 'sf-file-notice';
    d.setAttribute('role', 'status');
    d.style.cssText = 'margin:12px auto;max-width:880px;padding:10px 14px;border:1px solid #d97706;background:#fffbeb;color:#92400e;border-radius:10px;font-size:14px;line-height:1.5';
    d.textContent = text;
    var main = document.querySelector('main') || document.body;
    main.insertBefore(d, main.firstChild);
  }
  document.addEventListener('change', function (e) {
    var input = e.target;
    if (!input || input.type !== 'file' || !input.files) return;
    for (var i = 0; i < input.files.length; i++) {
      var f = input.files[i];
      if (/\.(ods|numbers)$/i.test(f.name)) { banner(msg.unsup); return; }
      if (f.size > 20 * 1024 * 1024) { banner(msg.large); return; }
    }
  }, true);
})();
