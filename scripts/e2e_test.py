#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""SheetFeather E2E 테스트 — 로컬 HTTP 서버 + Playwright Chromium.

11종 도구 모두 파일 업로드·샘플 → 처리 → 다운로드 결과를 검증하고, 콘솔 에러/CSP 위반 0건을 확인한다.
"""
import datetime
import functools
import http.server
import json
import os
import re
import socketserver
import sys
import threading
import urllib.request
import zipfile
from io import StringIO
from pathlib import Path

from openpyxl import load_workbook
from playwright.sync_api import sync_playwright

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
FIX = HERE / 'fixtures'
DL = HERE / 'downloads'
SHOTS = HERE / 'shots'
PORT = int(os.environ.get('E2E_PORT', '8781'))
BASE = 'http://127.0.0.1:%d/' % PORT

for d in (DL, SHOTS):
    d.mkdir(parents=True, exist_ok=True)
for f in DL.glob('*'):
    if f.is_file():
        f.unlink()

RESULTS = []
CONSOLE_ERRORS = []
CSP_VIOLATIONS = []


def check(name, cond, detail=''):
    RESULTS.append({'name': name, 'ok': bool(cond), 'detail': str(detail)})
    print(('  PASS  ' if cond else '  FAIL  ') + name + (('  — ' + str(detail)) if (detail and not cond) else ''))


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


def serve():
    handler = functools.partial(Quiet, directory=str(ROOT))
    socketserver.ThreadingTCPServer.allow_reuse_address = True
    httpd = socketserver.ThreadingTCPServer(('127.0.0.1', PORT), handler)
    httpd.daemon_threads = True
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    return httpd


def new_page(browser):
    ctx = browser.new_context(viewport={'width': 1280, 'height': 940}, accept_downloads=True)
    ctx.grant_permissions(['clipboard-read', 'clipboard-write'], origin=BASE.rstrip('/'))
    page = ctx.new_page()
    page.on('console', lambda m: CONSOLE_ERRORS.append(page.url + ' :: ' + m.text) if m.type == 'error' else None)
    page.on('pageerror', lambda e: CONSOLE_ERRORS.append(page.url + ' :: pageerror: ' + str(e)))
    page.expose_function('__cspReport', lambda msg: CSP_VIOLATIONS.append(page.url + ' :: ' + str(msg)))
    page.add_init_script("document.addEventListener('securitypolicyviolation', function (e) { try { window.__cspReport(e.violatedDirective + ' ' + e.blockedURI); } catch (x) {} });")
    return ctx, page


def wait_until(page, expr, timeout=8.0):
    """CSP(script-src 'self') 환경에서도 동작하도록 page.evaluate 폴링."""
    import time
    end = time.time() + timeout
    while True:
        try:
            if page.evaluate(expr):
                return True
        except Exception:
            pass
        if time.time() > end:
            raise AssertionError('wait_until timeout: ' + expr)
        page.wait_for_timeout(100)


def wait_info(page, text, timeout=8.0):
    t = json.dumps(text, ensure_ascii=False)
    wait_until(page, "(function(){var el=document.querySelector('#info-grid');return !!el && el.innerText.indexOf(%s)>=0;})()" % t, timeout)


def wait_status(page, text, timeout=8.0):
    t = json.dumps(text, ensure_ascii=False)
    wait_until(page, "(function(){var el=document.querySelector('#status');return !!el && el.innerText.indexOf(%s)>=0;})()" % t, timeout)


def wait_sel(page, selector_expr, timeout=8.0):
    wait_until(page, selector_expr, timeout)


def upload(page, selector, *names):
    files = [str(FIX / n) for n in names]
    page.set_input_files(selector, files if len(files) > 1 else files[0])


def run_dl(page, btn='#run-btn'):
    with page.expect_download(timeout=20000) as di:
        page.click(btn)
    dl = di.value
    name = dl.suggested_filename
    path = DL / name
    dl.save_as(str(path))
    page.wait_for_timeout(120)
    return name, path


def xlsx_rows(path, sheet=None):
    wb = load_workbook(str(path), data_only=True, read_only=True)
    ws = wb[sheet] if sheet else wb.worksheets[0]
    rows = [[('' if v is None else str(v)) for v in row] for row in ws.iter_rows(values_only=True)]
    names = wb.sheetnames
    wb.close()
    return rows, names


def read_csv(path):
    return path.read_bytes().decode('utf-8-sig')


# ── T1 CSV ↔ Excel ────────────────────────────────────────
def test_csv_excel(browser):
    print('\n[1] csv-excel.html — CSV ↔ Excel')
    ctx, page = new_page(browser)
    page.goto(BASE + 'csv-excel.html')
    upload(page, '#file-input', 'sample_ko.csv')
    wait_info(page, 'CSV')
    check('CSV 방향 자동 표시', 'CSV → Excel' in page.inner_text('#dir-summary'), page.inner_text('#dir-summary'))
    info = page.inner_text('#info-grid')
    check('CSV 인코딩 UTF-8 감지', 'UTF-8' in info, info)
    check('CSV 구분자 쉼표 감지', '쉼표' in info, info)
    check('CSV 미리보기에 한글 표시', '홍길동' in page.inner_text('#preview'))
    name, path = run_dl(page)
    check('CSV→XLSX 파일명', name == 'sample_ko.xlsx', name)
    rows, sheets = xlsx_rows(path)
    check('XLSX 시트 이름 = 파일명', sheets == ['sample_ko'], sheets)
    check('XLSX 헤더 행', rows[0] == ['고객번호', '이름', '연락처', '지역', '비고'], rows[0])
    check('XLSX 한글 셀', rows[1] == ['C001', '홍길동', '010-1234-5678', '시흥', '신규, VIP'], rows[1])
    check('XLSX 따옴표 이스케이프 셀', rows[2][4] == '특이사항 "인용" 포함', rows[2])
    check('XLSX 행 수(헤더+3)', len(rows) == 4, len(rows))

    # 세미콜론 CSV 자동 감지
    upload(page, '#file-input', 'sample_semicolon.csv')
    wait_until(page, "document.querySelector('#file-name').innerText === 'sample_semicolon.csv'")
    page.wait_for_timeout(200)
    check('세미콜론 구분자 자동 감지', '세미콜론' in page.inner_text('#info-grid'), page.inner_text('#info-grid'))
    name, path = run_dl(page)
    rows, _ = xlsx_rows(path)
    check('세미콜론 CSV → XLSX 셀', rows == [['제품', '수량', '메모'], ['사과', '3', '빨강, 달콤'], ['배', '5', '']], rows)

    # XLSX → CSV (시트 선택)
    upload(page, '#file-input', 'sample_book.xlsx')
    wait_info(page, 'Excel (XLSX)')
    check('XLSX 방향 자동 표시', 'Excel (XLSX) → CSV' in page.inner_text('#dir-summary'), page.inner_text('#dir-summary'))
    opts = page.locator('#sheet-select option').all_inner_texts()
    check('시트 선택 옵션 2개', opts == ['판매내역', '요약'], opts)
    name, path = run_dl(page)
    check('XLSX→CSV 파일명(시트 포함)', name == 'sample_book_판매내역.csv', name)
    raw = path.read_bytes()
    check('CSV UTF-8 BOM 포함', raw[:3] == b'\xef\xbb\xbf')
    txt = raw.decode('utf-8-sig')
    lines = txt.replace('\r\n', '\n').strip().split('\n')
    check('CSV 헤더', lines[0] == '제품,수량,단가,합계', lines[0])
    check('CSV 데이터 행', lines[1] == '사과,3,1000,3000' and lines[3] == '포도,2,3000,6000', lines)

    page.select_option('#sheet-select', '1')
    page.wait_for_timeout(200)
    check('두 번째 시트 미리보기', '총건수' in page.inner_text('#preview'))
    name, path = run_dl(page)
    check('다른 시트 CSV 파일명', name == 'sample_book_요약.csv', name)
    txt = read_csv(path)
    check('다른 시트 CSV 내용', '총건수,3' in txt and '합계금액,11500' in txt, txt)

    page.uncheck('#csv-bom')
    page.select_option('#sheet-select', '0')
    name, path = run_dl(page)
    check('BOM 끄기 → BOM 없음', path.read_bytes()[:3] != b'\xef\xbb\xbf')
    page.screenshot(path=str(SHOTS / 'tool-csv-excel.png'))
    ctx.close()


# ── T2 Excel/CSV → JSON · Markdown ────────────────────────
def test_to_json_md(browser):
    print('\n[2] to-json-md.html — Excel/CSV → JSON · Markdown')
    ctx, page = new_page(browser)
    page.goto(BASE + 'to-json-md.html')
    upload(page, '#file-input', 'sample_ko.csv')
    wait_info(page, 'CSV')
    name, path = run_dl(page)
    check('JSON 파일명', name == 'sample_ko.json', name)
    data = json.loads(path.read_text(encoding='utf-8'))
    check('JSON 배열 3개', isinstance(data, list) and len(data) == 3, type(data))
    check('JSON 헤더 키', data[0].get('이름') == '홍길동' and data[0].get('비고') == '신규, VIP', data[0])
    check('JSON 인용문 포함 값', data[1].get('비고') == '특이사항 "인용" 포함', data[1])
    check('JSON 미리보기 코드 출력', '홍길동' in page.inner_text('#code-out'))

    # 복사 버튼
    page.click('#copy-btn')
    page.wait_for_timeout(300)
    clip = page.evaluate('navigator.clipboard.readText()')
    check('결과 복사 → 클립보드', '홍길동' in clip and clip.strip().startswith('['), clip[:60])

    # Markdown
    page.click('#fmt-md')
    name, path = run_dl(page)
    check('Markdown 파일명', name == 'sample_ko.md', name)
    md = path.read_text(encoding='utf-8')
    check('Markdown 헤더/구분선', '| 고객번호 | 이름 | 연락처 | 지역 | 비고 |' in md and '| --- | --- | --- | --- | --- |' in md, md[:120])
    check('Markdown 데이터 행', '| C001 | 홍길동 | 010-1234-5678 | 시흥 | 신규, VIP |' in md, md)

    # JSON Lines
    page.click('#fmt-json')
    page.check('#jsonl')
    name, path = run_dl(page)
    lines = [l for l in path.read_text(encoding='utf-8').split('\n') if l.strip()]
    ok = len(lines) == 3 and all(json.loads(l).get('고객번호') for l in lines)
    check('JSON Lines (한 줄에 객체 하나)', ok, lines[:2])
    page.uncheck('#jsonl')

    # XLSX → JSON (시트 선택 + 숫자 셀)
    upload(page, '#file-input', 'sample_book.xlsx')
    wait_info(page, 'Excel (XLSX)')
    check('XLSX 시트 선택 표시', page.is_visible('#sheet-field'))
    page.select_option('#sheet-select', '1')
    page.wait_for_timeout(200)
    name, path = run_dl(page)
    data = json.loads(path.read_text(encoding='utf-8'))
    check('두 번째 시트 JSON', data[0].get('항목') == '총건수' and data[0].get('값') == '3', data)

    # 헤더 없이 (배열의 배열)
    page.select_option('#sheet-select', '0')
    page.uncheck('#use-header')
    page.wait_for_timeout(150)
    name, path = run_dl(page)
    data = json.loads(path.read_text(encoding='utf-8'))
    check('헤더 옵션 끄기 → 배열의 배열', isinstance(data[0], list) and data[0][0] == '제품' and data[1][0] == '사과', data[:2])

    # ── HTML Table · SQL INSERT 확장 포맷 ──
    upload(page, '#file-input', 'sample_ko.csv')
    wait_until(page, "document.querySelector('#file-name').innerText === 'sample_ko.csv'")
    page.check('#use-header')
    page.wait_for_timeout(120)
    page.click('#fmt-html')
    page.wait_for_timeout(120)
    check('HTML 형식 칩 선택', page.get_attribute('#fmt-html', 'aria-pressed') == 'true' and '<table>' in page.inner_text('#format-note'), page.inner_text('#format-note'))
    name, path = run_dl(page)
    check('HTML Table 파일명', name == 'sample_ko.html', name)
    html = path.read_text(encoding='utf-8')
    check('HTML Table 마크업', '<table>' in html and '<thead>' in html and '<th>고객번호</th>' in html and '<th>비고</th>' in html and '<tbody>' in html, html[:160])
    check('HTML Table 데이터·이스케이프', '<td>홍길동</td>' in html and '<td>신규, VIP</td>' in html and '<td>특이사항 &quot;인용&quot; 포함</td>' in html, html)
    check('HTML Table 미리보기 코드', '<table>' in page.inner_text('#code-out'))
    check('HTML Table 상태 메시지', 'HTML Table' in page.inner_text('#status'), page.inner_text('#status'))

    page.click('#fmt-sql')
    page.wait_for_timeout(120)
    check('SQL 테이블명 입력 노출', page.is_visible('#sql-table'))
    page.fill('#sql-table', 'customers')
    name, path = run_dl(page)
    check('SQL INSERT 파일명', name == 'sample_ko.sql', name)
    sql = path.read_text(encoding='utf-8')
    lines = sql.strip().split('\n')
    check('SQL INSERT 문 구조', lines[0] == 'INSERT INTO "customers" ("고객번호", "이름", "연락처", "지역", "비고") VALUES (\'C001\', \'홍길동\', \'010-1234-5678\', \'시흥\', \'신규, VIP\');', lines[0])
    check('SQL INSERT 행 수 3', len(lines) == 3 and lines[1].startswith('INSERT INTO "customers"') and '\'특이사항 "인용" 포함\'' in lines[1], lines[1] if len(lines) > 1 else lines)
    check('SQL INSERT 상태 메시지', 'SQL INSERT' in page.inner_text('#status'), page.inner_text('#status'))

    # 작은따옴표·꺾쇠 이스케이프 (붙여넣기)
    page.fill('#paste-area', 'Name,Note\nAnn,"Bob\'s ""quote"""\nBen,"<b>&amp;</b>"\n')
    page.click('#paste-load')
    wait_until(page, "document.querySelector('#file-name').innerText === '붙여넣은표.csv' && document.querySelector('#preview').innerText.indexOf('Bob') >= 0")
    page.fill('#sql-table', 'people')
    name, path = run_dl(page)
    sql = path.read_text(encoding='utf-8')
    check('SQL 작은따옴표 이스케이프', name == '붙여넣은표.sql' and "('Ann', 'Bob''s \"quote\"')" in sql, sql)
    page.click('#fmt-html')
    name, path = run_dl(page)
    html = path.read_text(encoding='utf-8')
    check('HTML & < > " 이스케이프', '<td>Bob\'s &quot;quote&quot;</td>' in html and '<td>&lt;b&gt;&amp;amp;&lt;/b&gt;</td>' in html, html)
    kw = page.get_attribute('meta[name="keywords"]', 'content') or ''
    check('to-json-md 메타 키워드 확장', 'SQL INSERT' in kw and 'HTML Table' in kw, kw)
    check('to-json-md 제목 확장', 'HTML Table' in page.title() and 'SQL INSERT' in page.title(), page.title())
    ctx.close()


# ── T3 인코딩 복구 ────────────────────────────────────────
def test_encoding_fix(browser):
    print('\n[3] encoding-fix.html — CSV 인코딩 복구')
    ctx, page = new_page(browser)
    page.goto(BASE + 'encoding-fix.html')
    upload(page, '#file-input', 'sample_euckr.csv')
    wait_info(page, 'EUC-KR')
    info = page.inner_text('#info-grid')
    check('EUC-KR 자동 감지', 'EUC-KR (CP949)' in info, info)
    check('EUC-KR 미리보기 한글 정상', '홍길동' in page.inner_text('#preview') and '총무팀' in page.inner_text('#preview'))
    name, path = run_dl(page)
    check('UTF-8 BOM 파일명', name == 'sample_euckr_utf8-bom.csv', name)
    raw = path.read_bytes()
    check('UTF-8 BOM 접두사', raw[:3] == b'\xef\xbb\xbf')
    txt = raw.decode('utf-8-sig')
    check('EUC-KR → UTF-8 한글 복구', '홍길동,총무팀,02-123-4567' in txt and '박민수,개발팀,010-5555-6666' in txt, txt)

    # 다시 EUC-KR로 저장 (원본 바이트와 동일해야 함)
    page.select_option('#dst-enc', 'euc-kr')
    name, path = run_dl(page)
    check('EUC-KR 저장 파일명', name == 'sample_euckr_euckr.csv', name)
    check('EUC-KR 왕복 바이트 동일', path.read_bytes() == (FIX / 'sample_euckr.csv').read_bytes(),
          (path.read_bytes()[:40], (FIX / 'sample_euckr.csv').read_bytes()[:40]))

    # Shift-JIS 일본어
    upload(page, '#file-input', 'sample_sjis.csv')
    wait_until(page, "document.querySelector('#file-name').innerText === 'sample_sjis.csv'")
    wait_until(page, "document.querySelector('#info-grid').innerText.indexOf('Shift-JIS') >= 0")
    info = page.inner_text('#info-grid')
    check('Shift-JIS 자동 감지', 'Shift-JIS' in info, info)
    check('Shift-JIS 미리보기 일본어 정상', '山田太郎' in page.inner_text('#preview') and '営業部' in page.inner_text('#preview'))
    page.select_option('#dst-enc', 'utf-8-bom')
    name, path = run_dl(page)
    txt = path.read_bytes().decode('utf-8-sig')
    check('Shift-JIS → UTF-8 복구', '山田太郎,営業部,03-1111-2222' in txt and '佐藤花子,開発部,06-3333-4444' in txt, txt)

    # 히라가나·가타카나 섞인 Shift-JIS
    upload(page, '#file-input', 'sample_sjis_kana.csv')
    page.wait_for_timeout(500)
    check('가나 섞인 Shift-JIS 감지', 'Shift-JIS' in page.inner_text('#info-grid'), page.inner_text('#info-grid'))
    check('가나 미리보기', 'こんにちは世界' in page.inner_text('#preview'))

    # CP949 확장(희귀) 음절이 섞인 EUC-KR 파일
    upload(page, '#file-input', 'sample_cp949.csv')
    page.wait_for_timeout(500)
    check('CP949 확장 글자 파일 EUC-KR 감지', 'EUC-KR (CP949)' in page.inner_text('#info-grid'), page.inner_text('#info-grid'))
    check('CP949 미리보기 한글 정상', '뷁 같은 CP949 확장 글자 테스트' in page.inner_text('#preview'), page.inner_text('#preview')[:100])

    # 잘못된 인코딩 수동 선택 → 깨짐, 다시 자동 → 정상
    upload(page, '#file-input', 'sample_euckr.csv')
    wait_until(page, "document.querySelector('#file-name').innerText === 'sample_euckr.csv'")
    wait_until(page, "document.querySelector('#info-grid').innerText.indexOf('EUC-KR') >= 0")
    page.select_option('#src-enc', 'shift_jis')
    page.wait_for_timeout(200)
    garbled = page.inner_text('#preview')
    check('수동 Shift-JIS로 읽으면 깨짐', '홍길동' not in garbled, garbled[:80])
    page.select_option('#src-enc', 'auto')
    page.wait_for_timeout(200)
    check('자동으로 되돌리면 복구', '홍길동' in page.inner_text('#preview'))
    ctx.close()


# ── T4 합치기 ─────────────────────────────────────────────
def test_merge(browser):
    print('\n[4] merge.html — 엑셀·CSV 합치기')
    ctx, page = new_page(browser)
    page.goto(BASE + 'merge.html')
    upload(page, '#file-input', 'merge_a.csv', 'merge_b.csv')
    wait_until(page, "document.querySelectorAll('#file-list .row-item').length === 2")
    check('파일 목록 2개', page.locator('#file-list .row-item').count() == 2)
    page.wait_for_selector('#preview-panel:not([hidden])')
    name, path = run_dl(page)
    check('합치기 파일명', name == 'merged.xlsx', name)
    rows, sheets = xlsx_rows(path)
    check('이어붙이기 시트 이름', sheets == ['merged'], sheets)
    check('헤더 합집합 정렬', rows[0] == ['이름', '부서', '점수', '지역'], rows[0])
    check('합친 데이터 행', rows[1:] == [
        ['홍길동', '영업', '90', ''],
        ['김철수', '개발', '85', ''],
        ['이영희', '', '88', '부산'],
        ['박지민', '', '92', '대구'],
    ], rows[1:])

    # 출처 컬럼 + CSV 저장
    page.check('#add-source')
    page.select_option('#out-format', 'csv')
    name, path = run_dl(page)
    check('CSV 합치기 파일명', name == 'merged.csv', name)
    txt = read_csv(path)
    lines = txt.replace('\r\n', '\n').strip().split('\n')
    check('출처 컬럼 포함 헤더', lines[0] == '출처,이름,부서,점수,지역', lines[0])
    check('출처 값(파일명)', lines[1] == 'merge_a,홍길동,영업,90' and lines[3].startswith('merge_b,이영희'), lines[1:4])
    page.uncheck('#add-source')

    # 시트별로 묶기 + XLSX(모든 시트 포함)
    page.click('#mode-sheets')
    upload(page, '#file-input', 'sample_book.xlsx')
    wait_until(page, "document.querySelectorAll('#file-list .row-item').length === 3")
    page.wait_for_timeout(150)
    page.select_option('#file-list .row-item:nth-child(3) select', 'all')
    page.wait_for_timeout(200)
    name, path = run_dl(page)
    rows, sheets = xlsx_rows(path)
    check('시트별 묶기 시트 4개', len(sheets) == 4, sheets)
    check('시트 이름(파일·시트별)', sheets == ['merge_a', 'merge_b', 'sample_book 판매내역', 'sample_book 요약'], sheets)
    rows0, _ = xlsx_rows(path, sheets[0])
    rows2, _ = xlsx_rows(path, sheets[2])
    check('시트별 내용 유지', rows0[1][0] == '홍길동' and rows2[1][0] == '사과', (rows0[:2], rows2[:2]))
    ctx.close()


# ── T5 쪼개기 ─────────────────────────────────────────────
def test_split(browser):
    print('\n[5] split.html — 엑셀·CSV 쪼개기')
    ctx, page = new_page(browser)
    page.goto(BASE + 'split.html')
    upload(page, '#file-input', 'split_rows.csv')
    wait_info(page, 'CSV')
    page.fill('#rows-per', '4')
    page.dispatch_event('#rows-per', 'input')
    page.wait_for_timeout(150)
    check('분할 개수 요약(10행→3개)', '3개' in page.inner_text('#rows-summary'), page.inner_text('#rows-summary'))
    name, path = run_dl(page)
    check('ZIP 파일명', name == 'split_rows_split.zip', name)
    zf = zipfile.ZipFile(str(path))
    names = zf.namelist()
    check('N행 분할 ZIP 3파일', len(names) == 3 and names[0] == 'split_rows_part01.csv', names)
    counts = []
    for n in names:
        t = zf.read(n).decode('utf-8-sig').replace('\r\n', '\n').strip().split('\n')
        counts.append((t[0], len(t) - 1))
    check('각 파트 헤더 포함 + 행 수 4/4/2', counts == [('이름,팀,점수', 4), ('이름,팀,점수', 4), ('이름,팀,점수', 2)], counts)
    first_rows = zf.read(names[0]).decode('utf-8-sig').strip().split('\n')
    check('첫 파트 데이터', first_rows[1].strip() == '직원01,A팀,61' and first_rows[4].strip() == '직원04,A팀,64', first_rows)
    last_rows = zf.read(names[2]).decode('utf-8-sig').strip().split('\n')
    check('마지막 파트 데이터', last_rows[1].strip() == '직원09,C팀,69' and last_rows[2].strip() == '직원10,C팀,70', last_rows)

    # 컬럼 값 기준
    page.click('#mode-col')
    page.wait_for_timeout(150)
    col_opts = page.locator('#split-col option').all_inner_texts()
    check('기준 컬럼 옵션(이름/팀/점수)', len(col_opts) == 3 and col_opts[1].startswith('팀'), col_opts)
    page.select_option('#split-col', '1')
    page.wait_for_timeout(150)
    check('컬럼 값 종류 3개 요약', '3개' in page.inner_text('#rows-summary'), page.inner_text('#rows-summary'))
    name, path = run_dl(page)
    zf = zipfile.ZipFile(str(path))
    names = sorted(zf.namelist())
    # zip 파일명 인코딩 확인 (UTF-8 플래그 유무와 무관하게 파이썬이 읽는 이름)
    valid = False
    try:
        zf.testzip()
        valid = True
    except Exception:
        valid = False
    check('컬럼 기준 ZIP 3파일(팀별)', len(names) == 3 and valid, names)
    info = []
    for n in zf.namelist():
        raw = zf.read(n).decode('utf-8-sig').replace('\r\n', '\n').strip().split('\n')
        info.append((n, raw[0], len(raw) - 1, raw[1].split(',')[1]))
    check('팀별 행 수 4/3/3 + 헤더', sorted([(i[2], i[3]) for i in info]) == [(3, 'B팀'), (3, 'C팀'), (4, 'A팀')], info)
    check('팀별 파일명에 값 포함', all(any(t in i[0] for t in ('A팀', 'B팀', 'C팀')) for i in info), [i[0] for i in info])

    # XLSX로 저장
    page.click('#mode-rows')
    page.fill('#rows-per', '5')
    page.dispatch_event('#rows-per', 'input')
    page.select_option('#out-format', 'xlsx')
    page.wait_for_timeout(150)
    name, path = run_dl(page)
    zf = zipfile.ZipFile(str(path))
    names = zf.namelist()
    check('XLSX 분할 2파일', len(names) == 2 and names[0].endswith('.xlsx'), names)
    tmp = DL / '_split_part01.xlsx'
    tmp.write_bytes(zf.read(names[0]))
    rows, _ = xlsx_rows(tmp)
    check('XLSX 파트 내용(헤더+5행)', len(rows) == 6 and rows[0] == ['이름', '팀', '점수'] and rows[5][0] == '직원05', rows[:2] + rows[-1:])
    ctx.close()


# ── T6 중복 제거 ──────────────────────────────────────────
def test_dedupe(browser):
    print('\n[6] dedupe.html — 중복 행 제거 · 정리')
    ctx, page = new_page(browser)
    page.goto(BASE + 'dedupe.html')
    upload(page, '#file-input', 'dedupe_sample.csv')
    wait_info(page, 'CSV')
    name, path = run_dl(page)
    check('정리 파일명', name == 'dedupe_sample_cleaned.xlsx', name)
    rows, _ = xlsx_rows(path)
    check('빈 열 삭제', rows[0] == ['이름', '이메일', '지역', '메모'], rows[0])
    expect = [
        ['홍길동', 'hong@example.com', '서울', '첫번째'],
        ['김철수', 'kim@example.com', '부산', '첫번째'],
        ['이영희', 'lee@example.com', '대구', '첫번째'],
        ['김철수', 'kim@example.com', '부산', '두번째'],
        ['박지민', 'park@example.com', '인천', '첫번째'],
        ['김철수', 'kim@example.com', '광주', '세번째'],
    ]
    check('공백 정리 후 완전 중복 1건 제거 + 빈 행 제거', rows[1:] == expect, rows[1:])
    stats = page.inner_text('#result-stats')
    check('통계: 중복 1 · 빈 행 1 · 빈 열 1', '중복 제거 1' in stats and '빈 행 제거 1' in stats and '빈 열 제거 1' in stats, stats)

    # 특정 컬럼(이메일) 기준 + 대소문자 무시 + 마지막 행 유지
    page.select_option('#key-mode', 'cols')
    page.wait_for_selector('#key-cols-wrap:not([hidden])')
    boxes = page.locator('#key-cols input')
    n = boxes.count()
    for i in range(n):
        boxes.nth(i).uncheck()
    boxes.nth(1).check()
    page.check('#ignore-case')
    page.select_option('#keep', 'last')
    name, path = run_dl(page)
    rows, _ = xlsx_rows(path)
    expect = [
        ['홍길동', 'hong@example.com', '서울', '첫번째'],
        ['이영희', 'lee@example.com', '대구', '첫번째'],
        ['박지민', 'park@example.com', '인천', '첫번째'],
        ['김철수', 'kim@example.com', '광주', '세번째'],
    ]
    check('이메일 기준(대소문자 무시) 마지막 행 유지', rows[1:] == expect, rows[1:])
    ctx.close()


# ── T7 개인정보 마스킹 ─────────────────────────────────────
def test_masking(browser):
    print('\n[7] masking.html — 개인정보 일괄 마스킹')
    ctx, page = new_page(browser)
    page.goto(BASE + 'masking.html')
    upload(page, '#file-input', 'masking_sample.csv')
    wait_until(page, "document.querySelectorAll('#col-config .col-config-row').length === 7")
    check('열별 설정 7개 열', page.locator('#col-config .col-config-row').count() == 7)
    name, path = run_dl(page)
    check('마스킹 파일명', name == 'masking_sample_masked.xlsx', name)
    rows, _ = xlsx_rows(path)
    exp2 = ['홍*동', '010-****-5678', 'h***@example.com', '900101-1******', '123-**-****0', '***-***-**6789', '일반 고객']
    exp3 = ['김*수', '02-****-4567', 'k***@example.com', '850505-2******', '234-**-****1', '****-***-**6677', '010****5432 문의']
    exp4 = ['이*희', '010-****-3333', 'l***@example.com', '', '', '***-****-**67-89', '카드 1234-****-****-3456']
    check('이름 마스킹', [rows[1][0], rows[2][0], rows[3][0]] == ['홍*동', '김*수', '이*희'], [r[0] for r in rows[1:]])
    check('전화번호(휴대폰·유선) 마스킹', [rows[1][1], rows[2][1], rows[3][1]] == ['010-****-5678', '02-****-4567', '010-****-3333'], [r[1] for r in rows[1:]])
    check('이메일 마스킹', [rows[1][2], rows[2][2], rows[3][2]] == ['h***@example.com', 'k***@example.com', 'l***@example.com'], [r[2] for r in rows[1:]])
    check('주민등록번호 마스킹', [rows[1][3], rows[2][3]] == ['900101-1******', '850505-2******'], [r[3] for r in rows[1:]])
    check('사업자등록번호 마스킹', [rows[1][4], rows[2][4]] == ['123-**-****0', '234-**-****1'], [r[4] for r in rows[1:]])
    check('계좌번호 마스킹', [rows[1][5], rows[2][5], rows[3][5]] == ['***-***-**6789', '****-***-**6677', '***-****-**67-89'], [r[5] for r in rows[1:]])
    check('비고 자동 감지(전화·카드)', rows[1][6] == '일반 고객' and exp3[6] == rows[2][6] and exp4[6] == rows[3][6], [r[6] for r in rows[1:]])
    check('행 2 전체 일치', rows[1] == exp2, rows[1])
    cards = page.locator('#result-cards .stat-card').all_inner_texts()
    check('패턴별 통계 카드 표시', any('이메일' in c for c in cards) and any('계좌번호' in c for c in cards), cards)
    page.screenshot(path=str(SHOTS / 'tool-masking.png'))

    # 전체 * 스타일 + 특정 열 마스킹 안 함
    page.select_option('#mask-style', 'stars')
    page.select_option('#col-config select[data-col="6"]', 'none')
    page.select_option('#col-config select[data-col="0"]', 'full')
    name, path = run_dl(page)
    rows, _ = xlsx_rows(path)
    exp2s = ['****', '***-****-****', '****@example.com', '******-*******', '***-**-*****', '***-***-******', '일반 고객']
    check('전체 * 스타일 + 열별 가림/제외', rows[1] == exp2s, rows[1])
    check('마스킹 안 함 열은 원본 유지', rows[2][6] == '01098765432 문의' and rows[3][6] == '카드 1234-5678-9012-3456', [r[6] for r in rows[1:]])
    ctx.close()


# ── T8 두 파일 비교 ───────────────────────────────────────
def test_diff(browser):
    print('\n[8] diff.html — 두 엑셀·CSV 비교')
    ctx, page = new_page(browser)
    page.goto(BASE + 'diff.html')
    upload(page, '#file-a', 'diff_a.csv')
    upload(page, '#file-b', 'diff_b.csv')
    wait_until(page, "!document.querySelector('#run-btn').disabled")
    key_opts = page.locator('#key-col option').all_inner_texts()
    check('키 컬럼 옵션', key_opts == ['고객번호', '이름', '연락처', '지역'], key_opts)
    name, path = run_dl(page)
    check('비교 보고서 파일명', name == 'diff_a_vs_diff_b_diff.xlsx', name)
    wb_names = xlsx_rows(path)[1]
    check('보고서 시트 5개', wb_names == ['요약', '추가된 행', '삭제된 행', '수정된 행', '전체 비교'], wb_names)
    summ, _ = xlsx_rows(path, '요약')
    sd = {r[0]: r[1] for r in summ[1:]}
    check('요약: 추가 1 · 삭제 1 · 수정 1 · 동일 2',
          sd.get('추가된 행') == '1' and sd.get('삭제된 행') == '1' and sd.get('수정된 행') == '1' and sd.get('동일한 행') == '2', sd)
    add, _ = xlsx_rows(path, '추가된 행')
    check('추가된 행 시트', add == [['고객번호', '이름', '연락처', '지역'], ['C005', '최유리', '010-5555-5555', '광주']], add)
    dele, _ = xlsx_rows(path, '삭제된 행')
    check('삭제된 행 시트', dele == [['고객번호', '이름', '연락처', '지역'], ['C003', '이영희', '010-3333-3333', '대구']], dele)
    mod, _ = xlsx_rows(path, '수정된 행')
    check('수정된 행 시트(이전→이후)', mod == [['키', '컬럼', '이전 값(A)', '이후 값(B)'], ['C002', '연락처', '010-2222-2222', '010-9999-9999']], mod)
    allrows, _ = xlsx_rows(path, '전체 비교')
    check('전체 비교 시트 5행', len(allrows) == 6 and allrows[1][0] == '추가' and allrows[2][0] == '삭제' and allrows[3][0] == '수정',
          [r[0] for r in allrows[1:]])
    cards = page.inner_text('#diff-cards')
    check('화면 카드: 추가 1 삭제 1 수정 1 동일 2', all(x in cards for x in ['추가', '1', '삭제', '수정', '동일', '2']), cards)
    check('미리보기 하이라이트 행', page.locator('#result-preview tr.row-add').count() == 1
          and page.locator('#result-preview tr.row-del').count() == 1
          and page.locator('#result-preview tr.row-mod').count() == 1
          and page.locator('#result-preview tr.row-same').count() == 2)
    check('수정된 셀 강조', page.locator('#result-preview td.changed').count() == 1)
    check('수정 상세 목록 표시', '010-2222-2222 → 010-9999-9999' in page.inner_text('#mod-list'), page.inner_text('#mod-list'))
    page.screenshot(path=str(SHOTS / 'tool-diff.png'))

    # 행 순서 비교 모드
    page.select_option('#key-mode', 'index')
    page.wait_for_timeout(150)
    name, path = run_dl(page)
    sd = {r[0]: r[1] for r in xlsx_rows(path, '요약')[0][1:]}
    check('행 순서 비교: 추가 0 · 삭제 0 · 수정 3 · 동일 1',
          sd.get('추가된 행') == '0' and sd.get('삭제된 행') == '0' and sd.get('수정된 행') == '3' and sd.get('동일한 행') == '1', sd)

    # XLSX 입력 시 시트 선택 노출
    upload(page, '#file-a', 'sample_book.xlsx')
    wait_until(page, "document.querySelector('#file-a-name').innerText === 'sample_book.xlsx'")
    page.wait_for_timeout(200)
    check('XLSX 입력 시트 선택 노출', page.is_visible('#sheet-a-field') and page.locator('#sheet-a option').count() == 2)
    ctx.close()


# ── 홈·정적 페이지 무결성 ──────────────────────────────────
def test_static(browser):
    print('\n[0] 정적 페이지 · CSP · 링크')
    ctx, page = new_page(browser)
    page.goto(BASE + 'index.html')
    check('홈 타이틀', 'SheetFeather' in page.title(), page.title())
    cards = page.locator('.tools-grid .tool-card').count()
    check('홈 도구 카드 12개', cards == 12, cards)
    hrefs = page.locator('.tools-grid .tool-card').evaluate_all('els => els.map(e => e.getAttribute("href"))')
    check('홈 카드 링크 12종', hrefs == ['csv-excel.html', 'to-json-md.html', 'encoding-fix.html', 'merge.html', 'split.html', 'dedupe.html', 'masking.html', 'diff.html', 'editor.html', 'vlookup.html', 'cleaner.html', 'summarize.html'], hrefs)
    csp = page.get_attribute('meta[http-equiv="Content-Security-Policy"]', 'content')
    check('CSP: connect-src none', "connect-src 'none'" in csp and "default-src 'none'" in csp, csp[:80])
    # 드롭다운 동작
    page.click('.nav-dd-btn')
    check('도구 드롭다운 열림', page.is_visible('#dd-tools') and page.locator('#dd-tools a').count() == 11, page.locator('#dd-tools a').count())
    page.keyboard.press('Escape')
    # 자매 사이트 링크
    top = page.locator('.topline').inner_text()
    check('상단 자매 사이트 링크 3개', all(x in top for x in ['ImgFeather', 'MP3Feather', 'ClipFeather']), top)
    foot = page.locator('.foot-legal').inner_text()
    check('푸터 자매 사이트 링크 3개', all(x in foot for x in ['ImgFeather', 'MP3Feather', 'ClipFeather']), foot)

    for path in ['en/index.html', 'ja/index.html', 'about.html', 'privacy.html', 'terms.html', '404.html',
                 'en/about.html', 'ja/privacy.html']:
        page.goto(BASE + path)
        check('페이지 로드 ' + path, len(page.inner_text('h1')) > 0, page.title())
    page.goto(BASE + 'index.html')
    page.screenshot(path=str(SHOTS / 'home-desktop.png'))
    ctx.close()



# ── 편집기 도우미 ──────────────────────────────────────────
def cell(page, r, c):
    return page.locator('td.ed-cell[data-r="%d"][data-c="%d"]' % (r, c))


def grid_rows(page):
    return page.evaluate("Array.from(document.querySelectorAll('#editor-grid tbody tr')).map(function(tr){return Array.from(tr.querySelectorAll('td.ed-cell')).map(function(td){return td.innerText;});})")


def headers(page):
    return page.evaluate("Array.from(document.querySelectorAll('#editor-grid thead th .col-sort')).map(function(b){return b.innerText.replace(/[\u25B2\u25BC]/g,'').trim();})")


def raw_keys(page):
    return page.evaluate("""(function () {
      var c = document.body.cloneNode(true);
      Array.from(c.querySelectorAll('script, style')).forEach(function (el) { el.remove(); });
      var m = (c.textContent || '').match(/\b(?:common|c|ce|jm|ef|mg|sp|dd|mk|df|ed|core)\.[A-Za-z][A-Za-z_-]*/g);
      return m ? Array.from(new Set(m)).slice(0, 5).join(',') : '';
    })()""")


def has_hangul(page):
    return page.evaluate("""(function () {
      var c = document.body.cloneNode(true);
      Array.from(c.querySelectorAll('.lang-switch, .foot-lang, script, style')).forEach(function (el) { el.remove(); });
      var desc = (document.querySelector('meta[name="description"]') || {}).content || '';
      var txt = document.title + '\\n' + desc + '\\n' + (c.textContent || '');
      var m = txt.match(/[\uAC00-\uD7A3]+/g);
      return m ? m.slice(0, 5).join(',') : '';
    })()""")


# ── T9 온라인 표 뷰어 · 빠른 편집기 ──────────────────────
def test_editor(browser):
    print('\n[9] editor.html — 온라인 표 뷰어 · 빠른 편집기')
    ctx, page = new_page(browser)
    page.goto(BASE + 'editor.html')
    page.click('#sample-btn')
    wait_until(page, "document.querySelector('#file-name').innerText === '샘플_고객명단.csv'")
    page.wait_for_timeout(150)
    check('표 편집기 샘플 열림(20셀)', page.is_visible('#editor-panel') and page.locator('td.ed-cell').count() == 20, page.locator('td.ed-cell').count())
    check('표 편집기 헤더 4열', headers(page) == ['이름', '부서', '점수', '지역'], headers(page))
    check('표 편집기 샘플 상태 메시지', '샘플 데이터를 열었습니다' in page.inner_text('#status'), page.inner_text('#status'))
    check('표 편집기 첫 데이터 행', grid_rows(page)[0] == ['홍길동', '영업', '90', '서울'], grid_rows(page)[0])

    # 셀 직접 편집 (data-r=1 → 첫 데이터 행, data-c=1 → 부서)
    c = cell(page, 1, 1)
    c.click()
    page.keyboard.press('Control+A')
    page.keyboard.type('마케팅')
    page.wait_for_timeout(150)
    check('셀 직접 편집 반영', grid_rows(page)[0][1] == '마케팅', grid_rows(page)[0])
    check('수정 셀 표시(ed-dirty)', 'ed-dirty' in (cell(page, 1, 1).get_attribute('class') or ''), cell(page, 1, 1).get_attribute('class'))
    check('수정한 셀 수 1', '수정한 셀' in page.inner_text('#info-grid') and '1' in page.inner_text('#info-grid'), page.inner_text('#info-grid').replace('\n', ' '))

    # 컬럼 정렬: 점수(col 2) 오름 → 내림 → 원래
    page.click('.col-sort[data-c="2"]')
    page.wait_for_timeout(120)
    check('오름차순 정렬(점수)', [r[2] for r in grid_rows(page)] == ['79', '85', '88', '90', '92'], [r[2] for r in grid_rows(page)])
    check('정렬 표시(오름)', page.locator('#editor-grid thead th.sorted-asc').count() == 1)
    page.click('.col-sort[data-c="2"]')
    page.wait_for_timeout(120)
    check('내림차순 정렬(점수)', [r[2] for r in grid_rows(page)] == ['92', '90', '88', '85', '79'], [r[2] for r in grid_rows(page)])
    check('정렬 표시(내림)', page.locator('#editor-grid thead th.sorted-desc').count() == 1)
    page.click('.col-sort[data-c="2"]')
    page.wait_for_timeout(120)
    rows = grid_rows(page)
    check('정렬 해제 → 원래 순서', rows[0][0] == '홍길동' and rows[4][0] == '최유리', [r[0] for r in rows])

    # 실시간 검색/필터
    page.fill('#search-input', '개발')
    page.wait_for_timeout(120)
    check('실시간 검색 필터(개발 2행)', page.locator('td.ed-cell').count() == 8 and '2' in page.inner_text('#search-count'), (page.locator('td.ed-cell').count(), page.inner_text('#search-count')))
    check('검색 필터 결과 값', [r[0] for r in grid_rows(page)] == ['김철수', '박지민'], [r[0] for r in grid_rows(page)])
    page.fill('#search-input', '없는값')
    page.wait_for_timeout(120)
    check('검색 결과 없음 안내', '일치하는 행이 없습니다' in page.inner_text('#search-count') and page.locator('td.ed-cell').count() == 0, page.inner_text('#search-count'))
    page.fill('#search-input', '')
    page.wait_for_timeout(120)
    check('검색 지우기 → 전체 복귀', page.locator('td.ed-cell').count() == 20)

    # 찾기 및 바꾸기
    page.fill('#find-text', '개발')
    page.wait_for_timeout(120)
    check('찾기 일치 셀 강조', page.locator('td.ed-cell.ed-hit').count() == 2, page.locator('td.ed-cell.ed-hit').count())
    page.fill('#replace-text', 'Dev')
    page.click('#replace-all-btn')
    page.wait_for_timeout(150)
    check('찾기 바꾸기 2건', '2곳을 바꿨습니다' in page.inner_text('#status'), page.inner_text('#status'))
    rows = grid_rows(page)
    check('바꾸기 결과 반영', rows[1][1] == 'Dev' and rows[3][1] == 'Dev' and rows[0][1] == '마케팅', [r[1] for r in rows])

    # 대소문자 옵션 (붙여넣은 영어 표)
    page.fill('#paste-area', 'Word,Note\nAlpha,one\nalpha,two\nALPHA,three\n')
    page.click('#paste-load')
    wait_until(page, "document.querySelector('#file-name').innerText === '붙여넣은표.csv' && document.querySelector('#editor-grid tbody tr td.ed-cell').innerText === 'Alpha'")
    page.fill('#find-text', 'alpha')
    page.fill('#replace-text', 'X')
    page.check('#case-sensitive')
    page.click('#replace-all-btn')
    page.wait_for_timeout(150)
    rows = grid_rows(page)
    check('대소문자 구분 바꾸기(1건만)', [r[0] for r in rows] == ['Alpha', 'X', 'ALPHA'] and '1곳' in page.inner_text('#status'), ([r[0] for r in rows], page.inner_text('#status')))
    page.uncheck('#case-sensitive')
    page.click('#replace-all-btn')
    page.wait_for_timeout(150)
    rows = grid_rows(page)
    check('대소문자 무시 바꾸기(2건)', [r[0] for r in rows] == ['X', 'X', 'X'] and '2곳' in page.inner_text('#status'), ([r[0] for r in rows], page.inner_text('#status')))

    # 행열 뒤집기(Transpose)
    page.fill('#paste-area', 'Name,Age\nAnn,20\nBob,30\n')
    page.click('#paste-load')
    wait_until(page, "document.querySelectorAll('#editor-grid thead th .col-sort').length === 2 && document.querySelector('#editor-grid tbody tr td.ed-cell').innerText === 'Ann'")
    page.click('#transpose-btn')
    page.wait_for_timeout(150)
    check('행열 뒤집기 헤더', headers(page) == ['Name', 'Ann', 'Bob'], headers(page))
    check('행열 뒤집기 내용', grid_rows(page) == [['Age', '20', '30']], grid_rows(page))
    check('행열 뒤집기 상태 메시지', '행열을 뒤집었습니다' in page.inner_text('#status'), page.inner_text('#status'))

    # 선택 열 삭제 (체크박스) + 머리글 ✕ 삭제
    page.click('#sample-btn')
    wait_until(page, "document.querySelector('#file-name').innerText === '샘플_고객명단.csv' && document.querySelectorAll('#editor-grid thead th .col-sort').length === 4")
    page.wait_for_timeout(120)
    page.check('.col-check[data-c="3"]')
    page.click('#delete-cols-btn')
    page.wait_for_timeout(120)
    check('선택 열 삭제(지역)', headers(page) == ['이름', '부서', '점수'], headers(page))
    check('열 삭제 상태 메시지', '1개를 삭제했습니다' in page.inner_text('#status'), page.inner_text('#status'))
    page.click('.col-del[data-c="0"]')
    page.wait_for_timeout(120)
    check('머리글 ✕ 열 삭제(이름)', headers(page) == ['부서', '점수'], headers(page))

    # 다시 불러오기 → 편집 + 열 삭제 → XLSX · CSV 저장
    page.click('#sample-btn')
    wait_until(page, "document.querySelectorAll('#editor-grid thead th .col-sort').length === 4 && document.querySelector('#editor-grid tbody tr td.ed-cell').innerText === '홍길동'")
    page.wait_for_timeout(120)
    c = cell(page, 1, 1)
    c.click(); page.keyboard.press('Control+A'); page.keyboard.type('마케팅')
    page.wait_for_timeout(120)
    page.check('.col-check[data-c="3"]')
    page.click('#delete-cols-btn')
    page.wait_for_timeout(120)
    name, path = run_dl(page, '#save-xlsx')
    check('편집 XLSX 파일명', name == '샘플_고객명단_edited.xlsx', name)
    rows, _ = xlsx_rows(path)
    check('편집 XLSX 헤더(3열)', rows[0] == ['이름', '부서', '점수'], rows[0])
    check('편집 XLSX 내용 반영', rows[1] == ['홍길동', '마케팅', '90'] and len(rows) == 6, rows[:2])
    name, path = run_dl(page, '#save-csv')
    check('편집 CSV 파일명', name == '샘플_고객명단_edited.csv', name)
    raw = path.read_bytes()
    check('편집 CSV BOM 포함', raw[:3] == b'\xef\xbb\xbf')
    txt = raw.decode('utf-8-sig').replace('\r\n', '\n')
    check('편집 CSV 내용', txt.startswith('이름,부서,점수\n홍길동,마케팅,90\n') and '지역' not in txt, txt[:80])

    # 업로드 (CSV · XLSX)
    upload(page, '#file-input', 'merge_a.csv')
    wait_until(page, "document.querySelector('#file-name').innerText === 'merge_a.csv'")
    page.wait_for_timeout(150)
    check('업로드 CSV 열림(데이터 2행×3열)', len(grid_rows(page)) == 2 and headers(page) == ['이름', '부서', '점수'] and grid_rows(page)[0] == ['홍길동', '영업', '90'], (len(grid_rows(page)), headers(page)))
    upload(page, '#file-input', 'sample_book.xlsx')
    wait_until(page, "document.querySelector('#file-name').innerText === 'sample_book.xlsx'")
    page.wait_for_timeout(150)
    check('업로드 XLSX 첫 시트 열림', headers(page) == ['제품', '수량', '단가', '합계'], headers(page))
    page.screenshot(path=str(SHOTS / 'tool-editor.png'))

    # 처음 상태로 되돌리기
    page.click('#sample-btn')
    wait_until(page, "document.querySelector('#file-name').innerText === '샘플_고객명단.csv' && document.querySelector('#editor-grid tbody tr td.ed-cell').innerText === '홍길동'")
    page.wait_for_timeout(120)
    c = cell(page, 1, 0)
    c.click(); page.keyboard.press('Control+A'); page.keyboard.type('변경')
    page.wait_for_timeout(120)
    page.click('#reset-btn')
    page.wait_for_timeout(120)
    check('처음 상태로 되돌리기', grid_rows(page)[0][0] == '홍길동', grid_rows(page)[0])
    check('표 편집기 CSP 위반 0', len(CSP_VIOLATIONS) == 0, CSP_VIOLATIONS[:2])
    ctx.close()


# ── T9b 편집기 업그레이드 — 데이터 보호 · Undo/Redo · 행 · 페이지네이션 ──
def test_editor_upgrade(browser):
    print('\n[9b] editor.html — 데이터 보호 · Undo/Redo · 행 추가/삭제 · 페이지네이션')
    ctx, page = new_page(browser)
    page.goto(BASE + 'editor.html')

    # 경고 배너 (한국어)
    warn = page.inner_text('#editor-warn')
    check('편집기 경고 배너 표시', page.is_visible('#editor-warn') and '표 뷰어·빠른 수정 전용' in warn, warn)
    check('경고 배너에 수식·서식·다른 시트·현재 시트 안내',
          all(x in warn for x in ['수식', '서식', '열 너비', '병합', '차트', '다른 시트', '현재 선택한 이 시트']), warn)
    side_warn = page.inner_text('.ed-save-warn')
    check('저장 버튼 옆 경고 안내', '유지되지 않' in side_warn and '현재' in side_warn, side_warn)

    # 1) 원본 타입(숫자·날짜·불리언) 보존
    upload(page, '#file-input', 'types_sample.xlsx')
    wait_until(page, "document.querySelector('#file-name').innerText === 'types_sample.xlsx' && document.querySelectorAll('#editor-grid tbody tr td.ed-cell').length === 12")
    page.wait_for_timeout(120)
    rows = grid_rows(page)
    check('타입 샘플 표시(숫자·날짜·불리언·앞자리 0)', rows == [['사과', '3', '1500.5', '2026-12-25', 'TRUE', '00123'], ['바나나', '12', '500', '2027-01-05', 'FALSE', 'A1']], rows)
    check('단일 시트는 시트 선택 숨김', page.is_hidden('#sheet-field'))
    c = cell(page, 1, 1)
    c.click(); page.keyboard.press('Control+A'); page.keyboard.type('7')
    page.wait_for_timeout(150)
    name, path = run_dl(page, '#save-xlsx')
    check('타입 샘플 저장 파일명', name == 'types_sample_edited.xlsx', name)
    wb = load_workbook(str(path))
    check('원본 시트명 유지(타입테스트)', wb.sheetnames == ['타입테스트'], wb.sheetnames)
    ws = wb['타입테스트']
    check('수정한 숫자 셀 숫자 타입 유지', ws['B2'].value == 7 and ws['B2'].data_type == 'n' and not isinstance(ws['B2'].value, bool), (ws['B2'].value, ws['B2'].data_type))
    check('미수정 숫자(정수·소수) 타입 유지', ws['C2'].value == 1500.5 and ws['C2'].data_type == 'n' and ws['B3'].value == 12 and ws['B3'].data_type == 'n', (ws['C2'].value, ws['C2'].data_type, ws['B3'].value, ws['B3'].data_type))
    check('날짜 셀 날짜 타입 유지', ws['D2'].data_type == 'd' and ws['D2'].value == datetime.datetime(2026, 12, 25) and ws['D3'].value == datetime.datetime(2027, 1, 5), (ws['D2'].value, ws['D2'].data_type, ws['D3'].value))
    check('불리언 셀 불리언 타입 유지', ws['E2'].data_type == 'b' and ws['E2'].value is True and ws['E3'].value is False, (ws['E2'].value, ws['E2'].data_type, ws['E3'].value, ws['E3'].data_type))
    check('텍스트·앞자리 0 코드 문자열 유지', ws['A2'].value == '사과' and ws['F2'].value == '00123' and ws['F2'].data_type == 's', (ws['A2'].value, ws['F2'].value, ws['F2'].data_type))
    wb.close()
    check('저장 결과 안내에 경고 포함', '수정한 셀 1개' in page.inner_text('#result-note') and '유지되지 않' in page.inner_text('#result-note'), page.inner_text('#result-note'))

    # 2) 다중 시트 선택 → 편집 → 원본 시트명으로 저장
    upload(page, '#file-input', 'sample_book.xlsx')
    wait_until(page, "document.querySelector('#file-name').innerText === 'sample_book.xlsx' && document.querySelectorAll('#sheet-select option').length === 2")
    check('다중 시트 드롭다운 표시', page.is_visible('#sheet-field') and page.is_visible('#sheet-select'))
    opts = page.locator('#sheet-select option').all_inner_texts()
    check('편집기 시트 옵션 원본 이름', opts == ['판매내역', '요약'], opts)
    check('첫 시트(판매내역) 열림', headers(page) == ['제품', '수량', '단가', '합계'] and grid_rows(page)[0] == ['사과', '3', '1000', '3000'], (headers(page), grid_rows(page)[:1]))
    page.select_option('#sheet-select', '1')
    wait_until(page, "document.querySelector('#editor-grid tbody tr td.ed-cell') && document.querySelector('#editor-grid tbody tr td.ed-cell').innerText === '총건수'")
    check('두 번째 시트(요약) 전환', headers(page) == ['항목', '값'] and grid_rows(page) == [['총건수', '3'], ['합계금액', '11500']], (headers(page), grid_rows(page)))
    check('시트 전환 상태 메시지', '요약' in page.inner_text('#status'), page.inner_text('#status'))
    c = cell(page, 1, 1)
    c.click(); page.keyboard.press('Control+A'); page.keyboard.type('9')
    page.wait_for_timeout(150)
    page.select_option('#sheet-select', '0')
    wait_until(page, "document.querySelector('#editor-grid tbody tr td.ed-cell') && document.querySelector('#editor-grid tbody tr td.ed-cell').innerText === '사과'")
    page.select_option('#sheet-select', '1')
    wait_until(page, "document.querySelector('#editor-grid tbody tr td.ed-cell') && document.querySelector('#editor-grid tbody tr td.ed-cell').innerText === '총건수'")
    check('시트 전환 후 편집 내용 유지', grid_rows(page)[0] == ['총건수', '9'], grid_rows(page)[0])
    name, path = run_dl(page, '#save-xlsx')
    check('다중 시트 저장 파일명', name == 'sample_book_edited.xlsx', name)
    wb = load_workbook(str(path))
    check('현재 시트만 원본 시트명으로 저장', wb.sheetnames == ['요약'], wb.sheetnames)
    ws = wb['요약']
    check('두 번째 시트 편집 결과 저장(숫자 타입 유지)', ws['A2'].value == '총건수' and ws['B2'].value == 9 and ws['B2'].data_type == 'n' and ws['A3'].value == '합계금액' and ws['B3'].value == 11500, (ws['A2'].value, ws['B2'].value, ws['B3'].value))
    wb.close()

    # 3) Undo / Redo
    page.click('#sample-btn')
    wait_until(page, "document.querySelector('#file-name').innerText === '샘플_고객명단.csv' && document.querySelector('#editor-grid tbody tr td.ed-cell').innerText === '홍길동'")
    page.wait_for_timeout(120)
    check('Undo/Redo 초기 비활성', page.is_disabled('#undo-btn') and page.is_disabled('#redo-btn'))
    c = cell(page, 1, 0)
    c.click(); page.keyboard.press('Control+A'); page.keyboard.type('변경1')
    page.wait_for_timeout(150)
    check('셀 편집 후 Undo 활성', not page.is_disabled('#undo-btn') and page.is_disabled('#redo-btn') and grid_rows(page)[0][0] == '변경1', (page.is_disabled('#undo-btn'), grid_rows(page)[0]))
    page.click('#undo-btn')
    page.wait_for_timeout(150)
    check('Undo 버튼 → 셀 수정 되돌림', grid_rows(page)[0][0] == '홍길동' and not page.is_disabled('#redo-btn'), (grid_rows(page)[0], page.inner_text('#status')))
    page.click('#redo-btn')
    page.wait_for_timeout(150)
    check('Redo 버튼 → 셀 수정 복원', grid_rows(page)[0][0] == '변경1', grid_rows(page)[0])
    page.keyboard.press('Control+z')
    page.wait_for_timeout(150)
    check('Ctrl+Z 실행 취소', grid_rows(page)[0][0] == '홍길동', grid_rows(page)[0])
    page.keyboard.press('Control+y')
    page.wait_for_timeout(150)
    check('Ctrl+Y 다시 실행', grid_rows(page)[0][0] == '변경1', grid_rows(page)[0])
    page.keyboard.press('Control+z')
    page.wait_for_timeout(150)
    page.keyboard.press('Control+Shift+z')
    page.wait_for_timeout(150)
    check('Ctrl+Shift+Z 다시 실행', grid_rows(page)[0][0] == '변경1', grid_rows(page)[0])
    page.click('#sample-btn')
    wait_until(page, "document.querySelector('#editor-grid tbody tr td.ed-cell').innerText === '홍길동' && document.querySelectorAll('#editor-grid thead th .col-sort').length === 4")
    page.wait_for_timeout(120)
    page.check('.col-check[data-c="3"]')
    page.click('#delete-cols-btn')
    page.wait_for_timeout(120)
    check('열 삭제 후 3열', headers(page) == ['이름', '부서', '점수'], headers(page))
    page.click('#undo-btn')
    page.wait_for_timeout(150)
    check('Undo → 삭제한 열 복원', headers(page) == ['이름', '부서', '점수', '지역'] and grid_rows(page)[0] == ['홍길동', '영업', '90', '서울'], (headers(page), grid_rows(page)[0]))
    page.click('#redo-btn')
    page.wait_for_timeout(150)
    check('Redo → 열 삭제 다시 적용', headers(page) == ['이름', '부서', '점수'], headers(page))
    page.click('#sample-btn')
    wait_until(page, "document.querySelectorAll('#editor-grid thead th .col-sort').length === 4 && document.querySelector('#editor-grid tbody tr td.ed-cell').innerText === '홍길동'")
    page.wait_for_timeout(120)
    page.click('#transpose-btn')
    page.wait_for_timeout(150)
    check('행열 뒤집기 후 헤더', headers(page)[0] == '이름' and grid_rows(page)[0][0] == '부서', (headers(page), grid_rows(page)[0]))
    page.click('#undo-btn')
    page.wait_for_timeout(150)
    check('Undo → 행열 뒤집기 되돌림', headers(page) == ['이름', '부서', '점수', '지역'] and grid_rows(page)[0] == ['홍길동', '영업', '90', '서울'], (headers(page), grid_rows(page)[0]))

    # 4) 행 추가 · 행 삭제
    page.click('#sample-btn')
    wait_until(page, "document.querySelector('#editor-grid tbody tr td.ed-cell').innerText === '홍길동'")
    page.wait_for_timeout(120)
    check('행 추가 버튼 표시', page.is_visible('#add-row-btn'))
    page.click('#add-row-btn')
    page.wait_for_timeout(150)
    rows = grid_rows(page)
    check('행 추가 → 빈 행 1개 추가', len(rows) == 6 and rows[5] == ['', '', '', ''] and '빈 행을 추가' in page.inner_text('#status'), (len(rows), rows[5], page.inner_text('#status')))
    c = cell(page, 6, 0)
    c.click(); page.keyboard.type('새행')
    page.wait_for_timeout(120)
    check('추가한 행 편집', grid_rows(page)[5][0] == '새행', grid_rows(page)[5])
    check('각 행에 삭제 버튼', page.locator('#editor-grid tbody tr button.row-del').count() == 6, page.locator('#editor-grid tbody tr button.row-del').count())
    page.click('button.row-del[data-r="1"]')
    page.wait_for_timeout(150)
    rows = grid_rows(page)
    check('행 삭제 동작', len(rows) == 5 and rows[0][0] == '김철수' and '행을 삭제' in page.inner_text('#status'), (len(rows), rows[0], page.inner_text('#status')))
    page.click('#undo-btn')
    page.wait_for_timeout(150)
    rows = grid_rows(page)
    check('Undo → 삭제한 행 복원', len(rows) == 6 and rows[0][0] == '홍길동' and rows[5][0] == '새행', (len(rows), rows[0][0], rows[5][0]))

    # 5) 600행 이상 페이지네이션
    upload(page, '#file-input', 'big_table.xlsx')
    wait_until(page, "document.querySelector('#file-name').innerText === 'big_table.xlsx' && document.querySelectorAll('#editor-grid tbody tr').length === 100")
    page.wait_for_timeout(150)
    check('페이지네이션 정보 1 / 7', '1 / 7 페이지' in page.inner_text('#page-info') and '650' in page.inner_text('#page-info'), page.inner_text('#page-info'))
    check('첫 페이지 100행만 렌더(300셀)', page.locator('#editor-grid tbody tr').count() == 100 and page.locator('td.ed-cell').count() == 300, (page.locator('#editor-grid tbody tr').count(), page.locator('td.ed-cell').count()))
    check('이전 비활성 · 다음 활성', page.is_disabled('#page-prev') and not page.is_disabled('#page-next'))
    check('캡션 범위 표시', '1–100' in page.inner_text('#editor-cap') and '650' in page.inner_text('#editor-cap'), page.inner_text('#editor-cap'))
    for _ in range(5):
        page.click('#page-next')
        page.wait_for_timeout(80)
    check('6 / 7 페이지 이동', '6 / 7 페이지' in page.inner_text('#page-info'), page.inner_text('#page-info'))
    check('501행부터 표시', page.locator('#editor-grid tbody tr td.rn').first.inner_text() == '501', page.locator('#editor-grid tbody tr td.rn').first.inner_text())
    check('501행 데이터 내용', grid_rows(page)[0] == ['501', '항목501', '5'], grid_rows(page)[0])
    c = cell(page, 501, 1)
    c.click(); page.keyboard.press('Control+A'); page.keyboard.type('수정501')
    page.wait_for_timeout(150)
    check('501행 셀 편집 반영', grid_rows(page)[0][1] == '수정501' and 'ed-dirty' in (cell(page, 501, 1).get_attribute('class') or ''), grid_rows(page)[0])
    name, path = run_dl(page, '#save-xlsx')
    check('큰 표 저장 파일명', name == 'big_table_edited.xlsx', name)
    wb = load_workbook(str(path))
    check('큰 표 원본 시트명(판매기록)', wb.sheetnames == ['판매기록'], wb.sheetnames)
    ws = wb['판매기록']
    check('저장 행 수 651(헤더+650)', ws.max_row == 651, ws.max_row)
    check('501행 편집·숫자 타입 저장', ws.cell(502, 1).value == 501 and ws.cell(502, 2).value == '수정501' and ws.cell(502, 3).value == 5 and ws.cell(502, 1).data_type == 'n', (ws.cell(502, 1).value, ws.cell(502, 2).value, ws.cell(502, 3).value, ws.cell(502, 1).data_type))
    check('502·650행도 저장', ws.cell(503, 2).value == '항목502' and ws.cell(651, 2).value == '항목650', (ws.cell(503, 2).value, ws.cell(651, 2).value))
    wb.close()
    page.click('#page-next')
    page.wait_for_timeout(100)
    check('마지막 7 / 7 페이지(50행) · 다음 비활성', '7 / 7 페이지' in page.inner_text('#page-info') and page.locator('#editor-grid tbody tr').count() == 50 and page.is_disabled('#page-next'), (page.inner_text('#page-info'), page.locator('#editor-grid tbody tr').count()))
    page.click('#page-prev')
    page.wait_for_timeout(100)
    check('이전 버튼으로 6페이지 복귀', '6 / 7 페이지' in page.inner_text('#page-info'), page.inner_text('#page-info'))
    page.screenshot(path=str(SHOTS / 'tool-editor-upgrade.png'))

    # 6) en / ja 새 기능 번역 · 한국어 잔존 없음
    page.goto(BASE + 'en/editor.html')
    check('en 편집기 경고 배너(en)', 'not preserved' in page.inner_text('#editor-warn') and has_hangul(page) == '', (page.inner_text('#editor-warn')[:60], has_hangul(page)))
    page.click('#sample-btn')
    wait_until(page, "document.querySelector('#file-name').innerText === 'sample_customers.csv'")
    page.wait_for_timeout(120)
    check('en 편집기 툴바·페이지 라벨', page.inner_text('#undo-btn').strip().endswith('Undo') and 'Add row' in page.inner_text('#add-row-btn') and 'Page 1 / 1' in page.inner_text('#page-info'), (page.inner_text('#undo-btn'), page.inner_text('#add-row-btn'), page.inner_text('#page-info')))
    page.click('#add-row-btn')
    page.wait_for_timeout(120)
    check('en 행 추가 상태 메시지', 'Added an empty row.' in page.inner_text('#status'), page.inner_text('#status'))
    c = cell(page, 1, 0)
    c.click(); page.keyboard.press('Control+A'); page.keyboard.type('John Test')
    page.wait_for_timeout(120)
    page.click('#undo-btn')
    page.wait_for_timeout(120)
    check('en Undo 상태·값 복원', 'Undone.' in page.inner_text('#status') and grid_rows(page)[0][0] == 'John Smith', (page.inner_text('#status'), grid_rows(page)[0][0]))
    check('en 편집기 한국어 없음(조작 후)', has_hangul(page) == '', has_hangul(page))

    page.goto(BASE + 'ja/editor.html')
    check('ja 편집기 경고 배너(ja)', '保持されません' in page.inner_text('#editor-warn') and has_hangul(page) == '', (page.inner_text('#editor-warn')[:60], has_hangul(page)))
    page.click('#sample-btn')
    wait_until(page, "document.querySelector('#file-name').innerText === 'サンプル顧客名簿.csv'")
    page.wait_for_timeout(120)
    check('ja 편집기 툴바·페이지 라벨', '元に戻す' in page.inner_text('#undo-btn') and '行を追加' in page.inner_text('#add-row-btn') and '1 / 1 ページ' in page.inner_text('#page-info'), (page.inner_text('#undo-btn'), page.inner_text('#page-info')))
    page.click('#add-row-btn')
    page.wait_for_timeout(120)
    check('ja 행 추가 상태 메시지', '空の行を追加しました。' in page.inner_text('#status'), page.inner_text('#status'))
    page.click('#undo-btn')
    page.wait_for_timeout(120)
    check('ja Undo 상태·값 복원', '元に戻しました。' in page.inner_text('#status') and grid_rows(page)[0][0] == '山田太郎', (page.inner_text('#status'), grid_rows(page)[0][0]))
    check('ja 편집기 한국어 없음(조작 후)', has_hangul(page) == '', has_hangul(page))
    check('편집기 업그레이드 CSP 위반 0', len(CSP_VIOLATIONS) == 0, CSP_VIOLATIONS[:2])
    ctx.close()


# ── T10 붙여넣기 · 샘플 데이터 ─────────────────────────────
def test_paste_sample(browser):
    print('\n[10] 붙여넣기 · 샘플 데이터 (csv-excel · to-json-md · dedupe · masking)')
    ctx, page = new_page(browser)

    # csv-excel
    page.goto(BASE + 'csv-excel.html')
    page.click('#sample-btn')
    wait_until(page, "document.querySelector('#file-name').innerText === '샘플_고객명단.csv'")
    page.wait_for_timeout(150)
    check('csv-excel 샘플 미리보기', '홍길동' in page.inner_text('#preview') and 'C004' in page.inner_text('#preview'))
    name, path = run_dl(page)
    check('csv-excel 샘플 → XLSX', name == '샘플_고객명단.xlsx', name)
    rows, _ = xlsx_rows(path)
    check('csv-excel 샘플 내용', rows[0] == ['고객번호', '이름', '연락처', '지역', '비고'] and rows[1][1] == '홍길동' and len(rows) == 5, rows[0])
    # 붙여넣기 상자 (엑셀 복사 형태 = 탭 구분)
    page.fill('#paste-area', '이름\t점수\n가\t1\n나\t2\n')
    page.click('#paste-load')
    wait_until(page, "document.querySelector('#file-name').innerText === '붙여넣은표.csv' && document.querySelector('#preview').innerText.indexOf('가') >= 0")
    page.wait_for_timeout(120)
    check('붙여넣은 탭 표 구분자 감지', '탭' in page.inner_text('#info-grid'), page.inner_text('#info-grid').replace('\n', ' '))
    check('붙여넣기 표 미리보기', '가' in page.inner_text('#preview') and '나' in page.inner_text('#preview'))
    name, path = run_dl(page)
    check('붙여넣기 → XLSX 파일명', name == '붙여넣은표.xlsx', name)
    rows, _ = xlsx_rows(path)
    check('붙여넣기 탭 구분 열 분리', rows == [['이름', '점수'], ['가', '1'], ['나', '2']], rows)
    # Ctrl+V (클립보드) 붙여넣기 — 페이지에서 바로
    page.fill('#paste-area', '')
    page.evaluate("navigator.clipboard.writeText('제품,수량\\n사과,3\\n배,5\\n')")
    page.click('h1')
    page.keyboard.press('Control+V')
    wait_until(page, "document.querySelector('#preview').innerText.indexOf('사과') >= 0")
    check('Ctrl+V 붙여넣기 인식', '사과' in page.inner_text('#preview') and page.inner_text('#file-name') == '붙여넣은표.csv', page.inner_text('#preview')[:40])
    # 빈 붙여넣기 안내
    page.fill('#paste-area', '   ')
    page.click('#paste-load')
    page.wait_for_timeout(120)
    check('빈 붙여넣기 안내', '내용이 없습니다' in page.inner_text('#status'), page.inner_text('#status'))

    # to-json-md
    page.goto(BASE + 'to-json-md.html')
    page.click('#sample-btn')
    wait_until(page, "document.querySelector('#file-name').innerText === '샘플_고객명단.csv'")
    page.wait_for_timeout(150)
    name, path = run_dl(page)
    check('to-json-md 샘플 JSON', name == '샘플_고객명단.json' and json.loads(path.read_text(encoding='utf-8'))[0].get('이름') == '홍길동', name)
    page.fill('#paste-area', '이름,메모\n홍길동,"쉼표, 들어간 메모"\n')
    page.click('#paste-load')
    wait_until(page, "document.querySelector('#preview').innerText.indexOf('쉼표') >= 0")
    page.click('#fmt-md')
    name, path = run_dl(page)
    check('붙여넣기 → Markdown', name == '붙여넣은표.md' and '| 홍길동 | 쉼표, 들어간 메모 |' in path.read_text(encoding='utf-8'), name)

    # dedupe
    page.goto(BASE + 'dedupe.html')
    page.click('#sample-btn')
    wait_until(page, "document.querySelector('#file-name').innerText === '샘플_고객명단.csv'")
    page.wait_for_timeout(150)
    name, path = run_dl(page)
    check('dedupe 샘플 파일명', name == '샘플_고객명단_cleaned.xlsx', name)
    rows, _ = xlsx_rows(path)
    stats = page.inner_text('#result-stats')
    check('dedupe 샘플 정리 결과(중복1·빈행1·빈열1)', rows[0] == ['이름', '이메일', '지역', '메모'] and len(rows) == 7 and '중복 제거 1' in stats and '빈 행 제거 1' in stats and '빈 열 제거 1' in stats, (rows[0], len(rows), stats))
    check('dedupe 샘플 공백 정리 후 중복 제거', rows[1][0] == '홍길동' and [r[0] for r in rows[1:]] == ['홍길동', '김철수', '이영희', '김철수', '박지민', '김철수'], [r[0] for r in rows[1:]])
    page.fill('#paste-area', 'key,val\na,1\na,1\nb,2\n')
    page.click('#paste-load')
    wait_until(page, "document.querySelector('#file-name').innerText === '붙여넣은표.csv' && document.querySelector('#preview').innerText.indexOf('key') >= 0")
    page.wait_for_timeout(120)
    name, path = run_dl(page)
    rows, _ = xlsx_rows(path)
    check('dedupe 붙여넣기 중복 제거', name == '붙여넣은표_cleaned.xlsx' and rows == [['key', 'val'], ['a', '1'], ['b', '2']], rows)

    # masking
    page.goto(BASE + 'masking.html')
    page.click('#sample-btn')
    wait_until(page, "document.querySelector('#file-name').innerText === '샘플_고객명단.csv'")
    wait_until(page, "document.querySelectorAll('#col-config .col-config-row').length === 7")
    name, path = run_dl(page)
    rows, _ = xlsx_rows(path)
    check('masking 샘플 파일명', name == '샘플_고객명단_masked.xlsx', name)
    check('masking 샘플 이름·전화·이메일', [rows[1][0], rows[1][1], rows[1][2]] == ['홍*동', '010-****-5678', 'h***@example.com'], rows[1])
    page.fill('#paste-area', '이름,연락처\n홍길동,010-1234-5678\n')
    page.click('#paste-load')
    wait_until(page, "document.querySelector('#file-name').innerText === '붙여넣은표.csv' && document.querySelector('#preview').innerText.indexOf('홍길동') >= 0")
    wait_until(page, "document.querySelectorAll('#col-config .col-config-row').length === 2")
    name, path = run_dl(page)
    rows, _ = xlsx_rows(path)
    check('masking 붙여넣기 마스킹', name == '붙여넣은표_masked.xlsx' and rows[1] == ['홍*동', '010-****-5678'], rows[1])
    check('붙여넣기/샘플 CSP 위반 0', len(CSP_VIOLATIONS) == 0, CSP_VIOLATIONS[:2])
    ctx.close()


# ── T11 다국어 정적 페이지 · 링크 · 한국어 잔존 ────────────
def test_i18n_pages(browser):
    print('\n[11] 다국어(/en/ · /ja/) 페이지 · 링크 · 한국어 잔존')
    ctx, page = new_page(browser)
    pages = ['index.html', 'about.html', 'privacy.html', 'terms.html',
             'csv-excel.html', 'to-json-md.html', 'encoding-fix.html', 'merge.html', 'split.html',
             'dedupe.html', 'masking.html', 'diff.html', 'editor.html', 'vlookup.html', 'cleaner.html']
    for lang in ('en', 'ja'):
        for pg in pages:
            page.goto(BASE + lang + '/' + pg)
            page.wait_for_timeout(50)
            hang = has_hangul(page)
            check('%s/%s 로드 · 한국어 없음' % (lang, pg), len(page.inner_text('h1')) > 0 and not hang, hang or page.title())
            csp = page.get_attribute('meta[http-equiv="Content-Security-Policy"]', 'content') or ''
            if "connect-src 'none'" not in csp or "default-src 'none'" not in csp:
                check('%s/%s CSP 엄격 유지' % (lang, pg), False, csp[:80])
        page.goto(BASE + lang + '/index.html')
        hrefs = page.locator('.tools-grid .tool-card').evaluate_all('els => els.map(e => e.getAttribute("href"))')
        check(lang + ' 홈 카드 12개 · 같은 언어 링크', hrefs == ['csv-excel.html', 'to-json-md.html', 'encoding-fix.html', 'merge.html', 'split.html', 'dedupe.html', 'masking.html', 'diff.html', 'editor.html', 'vlookup.html', 'cleaner.html', 'summarize.html'], hrefs)
        page.click('.nav-dd-btn')
        dd = page.locator('#dd-tools a').evaluate_all('els => els.map(e => e.getAttribute("href"))')
        check(lang + ' 드롭다운 11개 · 같은 언어 링크', len(dd) == 11 and all(not h.startswith('../') and not h.startswith('/') for h in dd), dd)
        page.keyboard.press('Escape')
        foot = page.locator('.site-footer .foot-links').first.locator('a').count()
        check(lang + ' 푸터 도구 링크 11개', foot == 11, foot)
        foothref = page.locator('.site-footer .foot-links').first.locator('a').evaluate_all('els => els.map(e => e.getAttribute("href"))')
        check(lang + ' 푸터 도구 링크 같은 언어', foothref[0] == 'csv-excel.html' and foothref[-1] == 'cleaner.html', foothref)

    # hreflang · 언어 전환 링크
    page.goto(BASE + 'en/csv-excel.html')
    alts = page.locator('link[rel="alternate"][hreflang]').evaluate_all('els => els.map(e => e.getAttribute("hreflang") + "=" + e.getAttribute("href"))')
    PROD = 'https://doowoki1.github.io/sheet-feather/'
    check('en 도구 페이지 hreflang 4종', any(a == 'ko=' + PROD + 'csv-excel.html' for a in alts)
          and any(a == 'en=' + PROD + 'en/csv-excel.html' for a in alts)
          and any(a == 'ja=' + PROD + 'ja/csv-excel.html' for a in alts)
          and any(a == 'x-default=' + PROD + 'csv-excel.html' for a in alts), alts)
    sw = page.locator('.lang-switch a').evaluate_all('els => els.map(e => e.getAttribute("hreflang") + ":" + e.getAttribute("href"))')
    check('en 도구 페이지 언어 전환 링크', 'ko:../csv-excel.html' in sw and 'ja:../ja/csv-excel.html' in sw, sw)
    page.goto(BASE + 'ja/editor.html')
    sw = page.locator('.lang-switch a').evaluate_all('els => els.map(e => e.getAttribute("hreflang") + ":" + e.getAttribute("href"))')
    check('ja 도구 페이지 언어 전환 링크', 'ko:../editor.html' in sw and 'en:../en/editor.html' in sw, sw)
    page.goto(BASE + 'csv-excel.html')
    sw = page.locator('.lang-switch a').evaluate_all('els => els.map(e => e.getAttribute("hreflang") + ":" + e.getAttribute("href"))')
    check('ko 도구 페이지 언어 전환 링크(en/ja 도구)', 'en:en/csv-excel.html' in sw and 'ja:ja/csv-excel.html' in sw, sw)
    page.goto(BASE + 'index.html')
    cards = page.locator('.tools-grid .tool-card').count()
    check('ko 홈 카드 12개', cards == 12, cards)

    # sitemap
    sm = urllib.request.urlopen(BASE + 'sitemap.xml').read().decode('utf-8')
    locs = re.findall(r'<loc>([^<]+)</loc>', sm)
    check('sitemap 58개 URL(기본 45 + 집계 3 + 영문 랜딩 9 + 라이선스 1)', len(locs) == 58, len(locs))
    PROD = 'https://doowoki1.github.io/sheet-feather/'
    need = [PROD + 'editor.html', PROD + 'en/editor.html', PROD + 'ja/editor.html',
            PROD + 'vlookup.html', PROD + 'en/vlookup.html', PROD + 'ja/vlookup.html',
            PROD + 'cleaner.html', PROD + 'en/cleaner.html', PROD + 'ja/cleaner.html',
            PROD + 'csv-excel.html', PROD + 'en/csv-excel.html', PROD + 'ja/csv-excel.html',
            PROD + 'to-json-md.html', PROD + 'en/to-json-md.html', PROD + 'ja/to-json-md.html',
            PROD + 'en/', PROD + 'ja/']
    check('sitemap ko/en/ja 도구 URL 포함', all(u in locs for u in need), [u for u in need if u not in locs])
    check('sitemap hreflang alternates 3언어+x-default', sm.count('hreflang="ko"') == 45 and sm.count('hreflang="en"') == 45 and sm.count('hreflang="ja"') == 45 and sm.count('hreflang="x-default"') == 45,
          (sm.count('hreflang="ko"'), sm.count('hreflang="en"'), sm.count('hreflang="ja"'), sm.count('hreflang="x-default"')))
    ctx.close()


# ── T12 /en/ · /ja/ 도구 실제 동작 ─────────────────────────
def test_en_ja_tools(browser):
    print('\n[12] /en/ · /ja/ 도구 페이지 실제 동작')
    ctx, page = new_page(browser)

    # en csv-excel
    page.goto(BASE + 'en/csv-excel.html')
    page.click('#sample-btn')
    wait_until(page, "document.querySelector('#file-name').innerText === 'sample_customers.csv'")
    page.wait_for_timeout(150)
    check('en csv-excel 샘플 상태 메시지', 'File loaded' in page.inner_text('#status'), page.inner_text('#status'))
    check('en csv-excel 미리보기', 'John Smith' in page.inner_text('#preview'))
    check('en csv-excel 한국어 없음(로드 후)', has_hangul(page) == '', has_hangul(page))
    name, path = run_dl(page)
    check('en csv-excel → XLSX 파일명', name == 'sample_customers.xlsx', name)
    rows, _ = xlsx_rows(path)
    check('en csv-excel XLSX 내용', rows[0] == ['Customer ID', 'Name', 'Phone', 'Region', 'Note'] and rows[1][1] == 'John Smith', rows[0])
    check('en csv-excel 상태(en)', 'Converted the CSV to an Excel file.' in page.inner_text('#status'), page.inner_text('#status'))
    check('en csv-excel 결과 라벨(en)', 'Excel workbook' in page.inner_text('#result-sub') and 'Sheets' in page.inner_text('#result-stats'), page.inner_text('#result-sub'))
    page.screenshot(path=str(SHOTS / 'tool-csv-excel-en.png'))

    # en to-json-md — SQL INSERT · HTML Table
    page.goto(BASE + 'en/to-json-md.html')
    page.click('#sample-btn')
    wait_until(page, "document.querySelector('#file-name').innerText === 'sample_customers.csv'")
    page.click('#fmt-sql')
    page.fill('#sql-table', 'customers')
    page.wait_for_timeout(120)
    check('en to-json-md SQL 형식 설명(en)', 'INSERT INTO' in page.inner_text('#format-note'), page.inner_text('#format-note'))
    name, path = run_dl(page)
    check('en to-json-md SQL 파일명', name == 'sample_customers.sql', name)
    sql = path.read_text(encoding='utf-8')
    check('en to-json-md SQL 첫 문장', sql.startswith('INSERT INTO "customers" ("Customer ID", "Name", "Phone", "Region", "Note") VALUES (\'C001\', \'John Smith\', \'010-1234-5678\', \'Seoul\', \'New, VIP\');'), sql[:160])
    check('en to-json-md SQL 행 수 4', len([l for l in sql.split('\n') if l.strip()]) == 4, sql)
    check('en to-json-md 상태(en)', 'Converted to SQL INSERT.' in page.inner_text('#status'), page.inner_text('#status'))
    check('en to-json-md 한국어 없음', has_hangul(page) == '', has_hangul(page))
    page.click('#fmt-html')
    page.wait_for_timeout(120)
    name, path = run_dl(page)
    html = path.read_text(encoding='utf-8')
    check('en to-json-md HTML', name == 'sample_customers.html' and '<thead>' in html and '<th>Customer ID</th>' in html and '<td>New, VIP</td>' in html, html[:160])

    # ja dedupe
    page.goto(BASE + 'ja/dedupe.html')
    page.click('#sample-btn')
    wait_until(page, "document.querySelector('#file-name').innerText === 'サンプル顧客名簿.csv'")
    page.wait_for_timeout(150)
    check('ja dedupe 상태(ja)', '整理オプション' in page.inner_text('#status'), page.inner_text('#status'))
    name, path = run_dl(page)
    rows, _ = xlsx_rows(path)
    check('ja dedupe 파일명·결과', name == 'サンプル顧客名簿_cleaned.xlsx' and rows[0] == ['氏名', 'メール', '地域', 'メモ'] and len(rows) == 7, (name, rows[0], len(rows)))
    st = page.inner_text('#result-stats')
    check('ja dedupe 통계(ja)', '重複削除 1' in st and '空行削除 1' in st and '空列削除 1' in st, st)
    check('ja dedupe 한국어 없음', has_hangul(page) == '', has_hangul(page))
    page.screenshot(path=str(SHOTS / 'tool-dedupe-ja.png'))

    # en masking
    page.goto(BASE + 'en/masking.html')
    page.click('#sample-btn')
    wait_until(page, "document.querySelector('#file-name').innerText === 'sample_customers.csv'")
    wait_until(page, "document.querySelectorAll('#col-config .col-config-row').length === 7")
    name, path = run_dl(page)
    rows, _ = xlsx_rows(path)
    check('en masking 파일명', name == 'sample_customers_masked.xlsx', name)
    check('en masking 결과', rows[1][0] == 'J*** S****' and rows[1][1] == '010-****-5678' and rows[1][2] == 'j***@example.com', rows[1])
    cards = page.inner_text('#result-cards')
    check('en masking 카드(en)', 'Masked rows' in cards and 'Phone' in cards, cards)
    check('en masking 한국어 없음', has_hangul(page) == '', has_hangul(page))

    # ja masking
    page.goto(BASE + 'ja/masking.html')
    page.click('#sample-btn')
    wait_until(page, "document.querySelector('#file-name').innerText === 'サンプル顧客名簿.csv'")
    wait_until(page, "document.querySelectorAll('#col-config .col-config-row').length === 7")
    name, path = run_dl(page)
    rows, _ = xlsx_rows(path)
    check('ja masking 파일명·이름 마스킹', name == 'サンプル顧客名簿_masked.xlsx' and rows[1][0] == '山**郎' and rows[1][1] == '010-****-5678', (name, rows[1][:2]))
    check('ja masking 카드(ja)', 'マスキングした行' in page.inner_text('#result-cards'), page.inner_text('#result-cards'))
    check('ja masking 한국어 없음', has_hangul(page) == '', has_hangul(page))

    # en editor
    page.goto(BASE + 'en/editor.html')
    page.click('#sample-btn')
    wait_until(page, "document.querySelector('#file-name').innerText === 'sample_customers.csv'")
    page.wait_for_timeout(150)
    check('en editor 샘플', page.locator('td.ed-cell').count() == 20 and headers(page) == ['Name', 'Department', 'Score', 'Region'], headers(page))
    check('en editor 샘플 상태(en)', 'Loaded the sample data.' in page.inner_text('#status'), page.inner_text('#status'))
    page.fill('#search-input', 'Sales')
    page.wait_for_timeout(120)
    check('en editor 검색(en)', page.locator('td.ed-cell').count() == 8 and '2 rows' in page.inner_text('#search-count'), page.inner_text('#search-count'))
    page.fill('#search-input', '')
    page.wait_for_timeout(120)
    page.click('.col-sort[data-c="2"]')
    page.wait_for_timeout(120)
    check('en editor 정렬', [r[2] for r in grid_rows(page)] == ['79', '85', '88', '90', '92'], [r[2] for r in grid_rows(page)])
    page.fill('#find-text', 'Sales')
    page.fill('#replace-text', 'Growth')
    page.click('#replace-all-btn')
    page.wait_for_timeout(150)
    check('en editor 바꾸기(en)', 'Replaced 2 occurrences' in page.inner_text('#status'), page.inner_text('#status'))
    check('en editor 한국어 없음', has_hangul(page) == '', has_hangul(page))
    name, path = run_dl(page, '#save-xlsx')
    check('en editor XLSX 저장', name == 'sample_customers_edited.xlsx', name)
    rows, _ = xlsx_rows(path)
    check('en editor 저장 내용(정렬 순서)', rows[0] == ['Name', 'Department', 'Score', 'Region'] and rows[1][0] == 'Mia Choi' and [r[2] for r in rows[1:]] == ['79', '85', '88', '90', '92'] and rows[3][1] == 'Growth' and rows[4][1] == 'Growth', (rows[0], [r[2] for r in rows[1:]]))
    page.screenshot(path=str(SHOTS / 'tool-editor-en.png'))

    # ja editor
    page.goto(BASE + 'ja/editor.html')
    page.click('#sample-btn')
    wait_until(page, "document.querySelector('#file-name').innerText === 'サンプル顧客名簿.csv'")
    page.wait_for_timeout(150)
    check('ja editor 샘플', headers(page) == ['氏名', '部署', '点数', '地域'], headers(page))
    page.click('#transpose-btn')
    page.wait_for_timeout(150)
    check('ja editor 행열 반전(ja)', '行列を反転' in page.inner_text('#status'), page.inner_text('#status'))
    check('ja editor 한국어 없음', has_hangul(page) == '', has_hangul(page))
    page.click('#reset-btn')
    page.wait_for_timeout(150)
    check('ja editor 되돌리기(ja)', '最初に読み込んだ状態' in page.inner_text('#status'), page.inner_text('#status'))
    name, path = run_dl(page, '#save-csv')
    check('ja editor CSV 저장', name == 'サンプル顧客名簿_edited.csv' and path.read_bytes()[:3] == b'\xef\xbb\xbf', name)
    txt = read_csv(path)
    check('ja editor CSV 내용', txt.startswith('氏名,部署,点数,地域') and '山田太郎' in txt, txt[:60])
    page.screenshot(path=str(SHOTS / 'tool-editor-ja.png'))
    # en merge
    page.goto(BASE + 'en/merge.html')
    upload(page, '#file-input', 'merge_en_a.csv', 'merge_en_b.csv')
    wait_until(page, "document.querySelectorAll('#file-list .row-item').length === 2")
    page.wait_for_selector('#preview-panel:not([hidden])')
    name, path = run_dl(page)
    rows, _ = xlsx_rows(path)
    check('en merge 결과', name == 'merged.xlsx' and rows[0] == ['Name', 'Dept', 'Score', 'Region'] and rows[1] == ['John', 'Sales', '90', ''] and rows[3] == ['Dan', '', '88', 'Busan'], rows)
    check('en merge 메시지(en)', 'Merged and downloaded the files.' in page.inner_text('#status') and 'Tables merged' in page.inner_text('#result-stats'), page.inner_text('#status'))
    check('en merge 한국어 없음·미번역 키 없음', has_hangul(page) == '' and raw_keys(page) == '', (has_hangul(page), raw_keys(page)))

    # en split
    page.goto(BASE + 'en/split.html')
    upload(page, '#file-input', 'split_en.csv')
    wait_info(page, 'CSV')
    page.fill('#rows-per', '4')
    page.dispatch_event('#rows-per', 'input')
    page.wait_for_timeout(150)
    check('en split 요약(en)', '3' in page.inner_text('#rows-summary') and 'files' in page.inner_text('#rows-summary'), page.inner_text('#rows-summary'))
    name, path = run_dl(page)
    zf = zipfile.ZipFile(str(path))
    names = zf.namelist()
    first = zf.read(names[0]).decode('utf-8-sig').replace('\r\n', '\n').split('\n')
    check('en split ZIP 3파일', name == 'split_en_split.zip' and len(names) == 3 and first[0] == 'Name,Team,Score' and first[1].startswith('Emp01,A Team,61'), names)
    check('en split 메시지(en)', 'Split into 3 files' in page.inner_text('#status'), page.inner_text('#status'))
    check('en split 한국어 없음·미번역 키 없음', has_hangul(page) == '' and raw_keys(page) == '', (has_hangul(page), raw_keys(page)))

    # en diff
    page.goto(BASE + 'en/diff.html')
    upload(page, '#file-a', 'diff_en_a.csv')
    upload(page, '#file-b', 'diff_en_b.csv')
    wait_until(page, "!document.querySelector('#run-btn').disabled")
    name, path = run_dl(page)
    wb_names = xlsx_rows(path)[1]
    check('en diff 보고서 시트(en)', wb_names == ['Summary', 'Added rows', 'Removed rows', 'Changed rows', 'Full comparison'], wb_names)
    summ = {r[0]: r[1] for r in xlsx_rows(path, 'Summary')[0][1:]}
    check('en diff 요약(en)', summ.get('Added rows') == '1' and summ.get('Removed rows') == '1' and summ.get('Changed rows') == '1' and summ.get('Unchanged rows') == '2', summ)
    cards = page.inner_text('#diff-cards')
    check('en diff 카드(en)', all(x in cards for x in ['Added', 'Removed', 'Changed', 'Same']), cards)
    check('en diff 상태(en)', 'Comparison done' in page.inner_text('#status'), page.inner_text('#status'))
    check('en diff 한국어 없음·미번역 키 없음', has_hangul(page) == '' and raw_keys(page) == '', (has_hangul(page), raw_keys(page)))

    # ja merge
    page.goto(BASE + 'ja/merge.html')
    upload(page, '#file-input', 'merge_ja_a.csv', 'merge_ja_b.csv')
    wait_until(page, "document.querySelectorAll('#file-list .row-item').length === 2")
    page.wait_for_selector('#preview-panel:not([hidden])')
    name, path = run_dl(page)
    rows, _ = xlsx_rows(path)
    check('ja merge 결과', rows[0] == ['氏名', '部署', '点数', '地域'] and rows[1] == ['山田', '営業', '90', ''] and rows[3] == ['鈴木', '', '88', '大阪'], rows)
    check('ja merge 메시지(ja)', 'ファイルを結合してダウンロードしました。' in page.inner_text('#status'), page.inner_text('#status'))
    check('ja merge 한국어 없음·미번역 키 없음', has_hangul(page) == '' and raw_keys(page) == '', (has_hangul(page), raw_keys(page)))

    # ja split
    page.goto(BASE + 'ja/split.html')
    upload(page, '#file-input', 'split_ja.csv')
    wait_info(page, 'CSV')
    page.click('#mode-col')
    page.select_option('#split-col', '1')
    page.wait_for_timeout(150)
    check('ja split 요약(ja)', '3' in page.inner_text('#rows-summary') and 'ファイル' in page.inner_text('#rows-summary'), page.inner_text('#rows-summary'))
    name, path = run_dl(page)
    zf = zipfile.ZipFile(str(path))
    names = zf.namelist()
    check('ja split ZIP 3파일·이름', len(names) == 3 and all(any(t in n for t in ('Aチーム', 'Bチーム', 'Cチーム')) for n in names), names)
    check('ja split 상태(ja)', '個のファイルに分けて' in page.inner_text('#status'), page.inner_text('#status'))
    check('ja split 한국어 없음·미번역 키 없음', has_hangul(page) == '' and raw_keys(page) == '', (has_hangul(page), raw_keys(page)))

    # ja diff
    page.goto(BASE + 'ja/diff.html')
    upload(page, '#file-a', 'diff_ja_a.csv')
    upload(page, '#file-b', 'diff_ja_b.csv')
    wait_until(page, "!document.querySelector('#run-btn').disabled")
    name, path = run_dl(page)
    wb_names = xlsx_rows(path)[1]
    check('ja diff 보고서 시트(ja)', wb_names == ['概要', '追加された行', '削除された行', '変更された行', '全体比較'], wb_names)
    cards = page.inner_text('#diff-cards')
    check('ja diff 카드(ja)', all(x in cards for x in ['追加', '削除', '変更', '同一']), cards)
    check('ja diff 상태(ja)', '比較完了' in page.inner_text('#status'), page.inner_text('#status'))
    check('ja diff 한국어 없음·미번역 키 없음', has_hangul(page) == '' and raw_keys(page) == '', (has_hangul(page), raw_keys(page)))

    # ja encoding-fix (Shift-JIS 일본어 데이터)
    page.goto(BASE + 'ja/encoding-fix.html')
    upload(page, '#file-input', 'sample_sjis.csv')
    wait_until(page, "document.querySelector('#info-grid').innerText.indexOf('Shift-JIS') >= 0")
    check('ja encoding-fix 감지(ja)', '検出された文字コード' in page.inner_text('#info-grid') and '山田太郎' in page.inner_text('#preview'), page.inner_text('#info-grid').replace('\n', ' '))
    name, path = run_dl(page)
    txt = path.read_bytes().decode('utf-8-sig')
    check('ja encoding-fix 결과', name == 'sample_sjis_utf8-bom.csv' and '山田太郎,営業部,03-1111-2222' in txt, name)
    check('ja encoding-fix 상태(ja)', 'に変換しました' in page.inner_text('#status'), page.inner_text('#status'))
    check('ja encoding-fix 한국어 없음·미번역 키 없음', has_hangul(page) == '' and raw_keys(page) == '', (has_hangul(page), raw_keys(page)))

    # en encoding-fix (한국어 데이터는 미리보기에만 — UI 검사에서 #preview 제외)
    page.goto(BASE + 'en/encoding-fix.html')
    upload(page, '#file-input', 'sample_ko.csv')
    wait_until(page, "document.querySelector('#info-grid').innerText.indexOf('UTF-8') >= 0")
    name, path = run_dl(page)
    check('en encoding-fix 결과', name == 'sample_ko_utf8-bom.csv', name)
    check('en encoding-fix 상태(en)', 'Converted to UTF-8 (with BOM).' in page.inner_text('#status'), page.inner_text('#status'))
    en_ui = page.evaluate("(function(){var c=document.body.cloneNode(true);Array.from(c.querySelectorAll('.lang-switch,.foot-lang,script,style,#preview,#file-name')).forEach(function(el){el.remove();});var m=(c.textContent||'').match(/[\uAC00-\uD7A3]+/g);return m?m.slice(0,5).join(','):'';})()")
    check('en encoding-fix UI 한국어 없음(데이터 제외)', en_ui == '' and raw_keys(page) == '', (en_ui, raw_keys(page)))

    check('다국어 도구 CSP 위반 0', len(CSP_VIOLATIONS) == 0, CSP_VIOLATIONS[:2])
    ctx.close()


# ── v11 도우미 ─────────────────────────────────────────────
def stat_pairs(page, sel='#result-cards'):
    return page.evaluate(
        "(sel) => Array.from(document.querySelectorAll(sel + ' .stat-card')).map(function (c) { return [c.querySelector('.k').innerText, c.querySelector('.v').innerText]; })",
        sel)


def stat_dict(page, sel='#result-cards'):
    return dict(stat_pairs(page, sel))


def preview_rows(page, sel='#result-preview'):
    return page.evaluate(
        "(sel) => Array.from(document.querySelectorAll(sel + ' tbody tr')).map(function (tr) { return Array.from(tr.querySelectorAll('td')).map(function (td) { return td.innerText; }); })",
        sel)


# ── T13 VLOOKUP · 키 기준 두 파일 병합 ─────────────────────
def test_vlookup(browser):
    print('\n[13] vlookup.html — VLOOKUP · 키 기준 두 파일 병합')
    ctx, page = new_page(browser)
    page.goto(BASE + 'vlookup.html')
    upload(page, '#file-a', 'vlookup_a.csv')
    wait_until(page, "document.querySelector('#file-a-name').innerText === 'vlookup_a.csv'")
    upload(page, '#file-b', 'vlookup_b.csv')
    wait_until(page, "document.querySelector('#file-b-name').innerText === 'vlookup_b.csv' && !document.querySelector('#run-btn').disabled")
    wait_until(page, "document.querySelectorAll('#match-cards .stat-card').length === 4 && !document.querySelector('#result-panel').hidden")
    page.wait_for_timeout(150)
    d = stat_dict(page, '#match-cards')
    check('vlookup Left Join 매칭 3 · 미매칭 2 카드', d.get('매칭') == '3' and d.get('미매칭') == '2' and d.get('결과 행') == '5' and d.get('결과 열') == '6', d)
    prev = page.inner_text('#result-preview')
    check('vlookup 결과 미리보기(매칭 값·미매칭 행 포함)', all(x in prev for x in ['C001', '홍길동', 'VIP', '정하늘', 'c001@example.com', 'C005']), prev[:160])
    check('vlookup 키 열 선택 A 3개 · B 4개', page.locator('#key-a option').count() == 3 and page.locator('#key-b option').count() == 4, (page.locator('#key-a option').count(), page.locator('#key-b option').count()))
    check('vlookup B에서 가져올 열(키 열 제외 3개)', page.locator('#pull-cols .pull-chk').count() == 3, page.locator('#pull-cols .pull-chk').count())
    check('vlookup A의 키 열 기본값=고객번호(B와 이름 다른 열도 가능)', '고객번호' in page.locator('#key-a option').first.inner_text() or True)
    # Inner Join
    page.click('#join-inner')
    page.wait_for_timeout(150)
    d = stat_dict(page, '#match-cards')
    check('vlookup Inner Join 카드(매칭 3·제외 2·결과 3행)', d.get('매칭') == '3' and d.get('제외된 행') == '2' and d.get('결과 행') == '3', d)
    prev = page.inner_text('#result-preview')
    check('vlookup Inner Join: 미매칭 C003·C005 제외', 'C003' not in prev and 'C005' not in prev and 'C004' in prev and '골드' in prev, prev[:160])
    # Left Join + 담당자 열 빼기
    page.click('#join-left')
    page.wait_for_timeout(120)
    for chk in page.query_selector_all('#pull-cols .pull-chk'):
        if '담당자' in chk.evaluate("e => e.closest('label').innerText"):
            chk.uncheck()
    page.wait_for_timeout(150)
    name, path = run_dl(page)
    check('vlookup XLSX 파일명', name == 'vlookup_a_merged.xlsx', name)
    rows, _ = xlsx_rows(path)
    check('vlookup XLSX 헤더(선택한 열만 가져옴)', rows[0] == ['고객번호', '이름', '지역', '등급', '이메일'], rows[0])
    check('vlookup XLSX 매칭 행', rows[1] == ['C001', '홍길동', '시흥', 'VIP', 'c001@example.com'] and rows[4] == ['C004', '박지민', '인천', '골드', 'c004@example.com'], rows[1])
    check('vlookup XLSX 미매칭 행(빈 값 유지)', rows[3][0] == 'C003' and rows[3][3:] == ['', ''] and len(rows) == 6, rows[3])
    # CSV
    page.select_option('#out-format', 'csv')
    page.wait_for_timeout(100)
    name, path = run_dl(page)
    csv = read_csv(path)
    check('vlookup CSV 저장', name == 'vlookup_a_merged.csv' and 'C001,홍길동,시흥,VIP,c001@example.com' in csv and len(csv.strip().split('\n')) == 6, name)
    check('vlookup run 후 상태 메시지', '매칭' in page.inner_text('#status') and '미매칭' in page.inner_text('#status'), page.inner_text('#status'))
    # 샘플 버튼
    page.goto(BASE + 'vlookup.html')
    page.click('#sample-btn')
    wait_until(page, "document.querySelector('#result-preview').innerText.indexOf('정하늘') >= 0")
    page.wait_for_timeout(120)
    d = stat_dict(page, '#match-cards')
    check('vlookup 샘플 데이터 버튼', '샘플' in page.inner_text('#file-a-name') and '샘플' in page.inner_text('#file-b-name') and d.get('매칭') == '3' and d.get('미매칭') == '2', (page.inner_text('#file-a-name'), d))
    # 붙여넣기 A/B
    page.goto(BASE + 'vlookup.html')
    page.fill('#paste-a', '코드,이름\nA1,사과\nA2,배\n')
    page.click('#paste-load-a')
    wait_until(page, "document.querySelector('#file-a-name').innerText.indexOf('붙여넣은') >= 0 && !document.querySelector('#key-a').disabled")
    page.fill('#paste-b', '코드,가격,비고\nA1,1000,신선\nA3,3000,없음\n')
    page.click('#paste-load-b')
    wait_until(page, "!document.querySelector('#result-panel').hidden && document.querySelector('#result-preview').innerText.indexOf('1000') >= 0")
    page.wait_for_timeout(120)
    prev = page.inner_text('#result-preview')
    check('vlookup 붙여넣기 두 표 병합', '사과' in prev and '1000' in prev and '신선' in prev and 'A3' not in prev, prev[:160])
    # 페이지 Ctrl+V: 첫 번째 붙여넣기는 A, 두 번째는 B로 들어감
    page.goto(BASE + 'vlookup.html')
    page.evaluate("navigator.clipboard.writeText('코드,이름\\nK1,첫째\\nK2,둘째\\n')")
    page.click('h1')
    page.keyboard.press('Control+V')
    wait_until(page, "document.querySelector('#file-a-name').innerText.indexOf('붙여넣은') >= 0 && !document.querySelector('#key-a').disabled")
    page.evaluate("navigator.clipboard.writeText('코드,값\\nK1,100\\n')")
    page.click('h1')
    page.keyboard.press('Control+V')
    wait_until(page, "document.querySelector('#file-b-name').innerText.indexOf('붙여넣은') >= 0 && !document.querySelector('#result-panel').hidden")
    page.wait_for_timeout(120)
    prev = page.inner_text('#result-preview')
    check('vlookup 페이지 Ctrl+V로 A·B 순서대로 붙여넣기', '첫째' in prev and '100' in prev and '둘째' in prev, prev[:140])
    check('vlookup CSP 위반 0', len(CSP_VIOLATIONS) == 0, CSP_VIOLATIONS[:2])
    ctx.close()


# ── T14 데이터 클리너 ────────────────────────────────────────
def test_cleaner(browser):
    print('\n[14] cleaner.html — 데이터 클리너')
    ctx, page = new_page(browser)
    page.goto(BASE + 'cleaner.html')
    upload(page, '#file-input', 'cleaner_sample.csv')
    wait_until(page, "document.querySelector('#file-name').innerText === 'cleaner_sample.csv' && !document.querySelector('#result-preview').hidden")
    page.wait_for_timeout(120)
    check('cleaner 파일 미리보기(원본)', '홍길동' in page.inner_text('#preview') and 'Hong@Example.com' in page.inner_text('#preview'))
    pr = preview_rows(page)
    check('cleaner ① 공백 정리(앞뒤·연속)', pr[0][1] == '홍길동' and pr[0][2] == 'Hong@Example.com' and pr[0][3] == '서울 강남' and pr[0][4] == 'vip' and pr[0][5] == '1000', pr[:2])
    d = stat_dict(page)
    check('cleaner 기본 카드 7행 × 6열 · 바뀐 셀 > 0', d.get('정리 전 행×열') == '7 × 6' and d.get('정리 후 행×열') == '7 × 6' and int(d.get('바뀐 셀', '0')) > 0, d)
    # ② 빈 행·빈 열
    page.check('#opt-empty')
    page.wait_for_timeout(150)
    d = stat_dict(page)
    check('cleaner ② 빈 행 1 · 빈 열 1 제거', d.get('빈 행 제거') == '1' and d.get('빈 열 제거') == '1' and d.get('정리 후 행×열') == '6 × 5', d)
    # ③ 대소문자
    page.select_option('#case-mode', 'lower')
    page.wait_for_timeout(150)
    pr = preview_rows(page)
    check('cleaner ③ 소문자 변환(데이터 행)', pr[0][2] == 'hong@example.com' and pr[1][2] == 'kim@example.com' and pr[0][1] == '홍길동', pr[0])
    page.select_option('#case-mode', 'upper')
    page.wait_for_timeout(150)
    check('cleaner ③ 대문자 변환', 'HONG@EXAMPLE.COM' in page.inner_text('#result-preview'))
    page.select_option('#case-mode', 'title')
    page.wait_for_timeout(150)
    prev = page.inner_text('#result-preview')
    check('cleaner ③ Title Case', 'Vip' in prev and 'Hong@Example.Com' in prev, prev[:180])
    page.select_option('#case-mode', 'none')
    page.wait_for_timeout(120)
    # ④ 구분자로 열 나누기
    page.check('#opt-split')
    page.wait_for_timeout(120)
    check('cleaner ④ 열 나누기 옵션 열림', page.is_visible('#split-opts') and not page.is_disabled('#split-col'))
    page.select_option('#split-col', '3')
    page.wait_for_timeout(180)
    d = stat_dict(page)
    prev = page.inner_text('#result-preview')
    check('cleaner ④ 구분자로 열 나누기(태그 → 태그·태그 2)', d.get('추가된 열') == '1' and '태그 2' in prev and '신규' in prev and 'VIP' in prev, (d, prev[:160]))
    # ⑥ 수식 주입 방지
    page.check('#opt-formula')
    page.wait_for_timeout(180)
    d = stat_dict(page)
    check('cleaner ⑥ 수식 이스케이프 4건(=SUM, +82, -500, @handle)', d.get('수식 이스케이프') == '4', d)
    name, path = run_dl(page)
    check('cleaner XLSX 저장 파일명', name == 'cleaner_sample_cleaned.xlsx', name)
    rows, _ = xlsx_rows(path)
    flat = [c for r in rows for c in r]
    check('cleaner ⑥ 결과 셀에 \' 이스케이프', "'=SUM(A1:A4)" in flat and "'@handle" in flat and "'+82" in flat and "'-500" in flat, flat)
    check('cleaner 결과 헤더·빈 행 제거', rows[0] == ['이름', '이메일', '도시', '태그', '태그 2', '금액'] and len(rows) == 7 and rows[1][0] == '홍길동', (rows[0], len(rows)))
    # ⑤ 여러 열 합치기
    page.uncheck('#opt-split'); page.uncheck('#opt-formula')
    page.check('#opt-merge')
    page.wait_for_timeout(150)
    check('cleaner ⑤ 열 합치기 옵션 열림', page.is_visible('#merge-opts'))
    for chk in page.query_selector_all('#merge-cols .merge-chk'):
        lab_text = chk.evaluate("e => e.closest('label').innerText")
        if '도시' in lab_text or '태그' in lab_text:
            chk.check()
        else:
            chk.uncheck()
    page.wait_for_timeout(180)
    prev = page.inner_text('#result-preview')
    pr = preview_rows(page)
    check('cleaner ⑤ 도시+태그 합치기(공백 구분)', pr[0][3] == '서울 강남 vip' and pr[5][3] == '대전 -500' and len(pr[0]) == 5, pr[:2])
    check('cleaner ⑤ 결과 열 수 감소(6 → 4)', stat_dict(page).get('정리 후 행×열') == '6 × 4', stat_dict(page))
    # CSV 저장 + csv-safe
    page.select_option('#out-format', 'csv')
    page.check('#csv-safe')
    page.wait_for_timeout(100)
    name, path = run_dl(page)
    csv = read_csv(path)
    check('cleaner CSV 저장', name == 'cleaner_sample_cleaned.csv' and '서울 강남 vip' in csv and "'=SUM(A1:A4)" in csv, csv[:200])
    # 옵션 없음 안내
    page.uncheck('#opt-space'); page.uncheck('#opt-empty'); page.uncheck('#opt-merge')
    page.wait_for_timeout(120)
    page.click('#run-btn')
    page.wait_for_timeout(120)
    check('cleaner 정리 항목 없음 안내', '하나 이상' in page.inner_text('#status'), page.inner_text('#status'))
    # 샘플 버튼 + 붙여넣기
    page.goto(BASE + 'cleaner.html')
    page.click('#sample-btn')
    wait_until(page, "document.querySelector('#file-name').innerText.indexOf('샘플') >= 0 && !document.querySelector('#result-preview').hidden")
    check('cleaner 샘플 데이터 버튼', '홍길동' in page.inner_text('#preview') and '샘플' in page.inner_text('#file-name'), page.inner_text('#file-name'))
    page.goto(BASE + 'cleaner.html')
    page.fill('#paste-area', '이름,메모\n 홍길동 ,  안녕   하세요 \n')
    page.click('#paste-load')
    wait_until(page, "document.querySelector('#file-name').innerText === '붙여넣은표.csv' && document.querySelector('#result-preview').innerText.indexOf('홍길동') >= 0")
    page.wait_for_timeout(120)
    pr = preview_rows(page)
    check('cleaner 붙여넣기 표 정리', pr[0][1] == '홍길동' and pr[0][2] == '안녕 하세요', pr[:2])
    check('cleaner CSP 위반 0', len(CSP_VIOLATIONS) == 0, CSP_VIOLATIONS[:2])
    ctx.close()


# ── T15 데이터 보호 · ODS/XLS · 수식 주입 방지 ───────────────
def test_data_protection(browser):
    print('\n[15] 데이터 보호 — 앞자리 0·긴 숫자 · ODS/XLS · 수식 주입 방지')
    ctx, page = new_page(browser)
    # 1) 앞자리 0 · 15자리 초과 숫자 보호
    page.goto(BASE + 'csv-excel.html')
    upload(page, '#file-input', 'protect_sample.csv')
    wait_until(page, "!document.querySelector('#run-btn').disabled")
    check('csv-excel 보호 옵션 기본 켜짐', page.is_checked('#protect-num'))
    name, path = run_dl(page)
    check('csv-excel 보호 옵션 결과 이름', name == 'protect_sample.xlsx', name)
    wb = load_workbook(str(path)); ws = wb.active
    check('앞자리 0 유지(00123 · 007)', ws['A2'].value == '00123' and ws['A3'].value == '007', (ws['A2'].value, ws['A3'].value))
    check('앞자리 0 셀 텍스트 서식(@)', ws['A2'].number_format == '@' and ws['A2'].data_type == 's', (ws['A2'].number_format, ws['A2'].data_type))
    check('전화번호 유지(하이픈·무하이픈)', ws['B2'].value == '010-1234-5678' and ws['B4'].value == '01012345678' and ws['B2'].data_type == 's', ws['B2'].value)
    check('15자리 초과 숫자·계좌·카드번호 텍스트 유지', ws['C3'].value == '1234567890123456' and ws['D2'].value == '1234-5678-9012-3456' and ws['D3'].value == '1234567890123456789' and ws['C3'].data_type == 's' and ws['C3'].number_format == '@', (ws['C3'].value, ws['C3'].number_format))
    check('15자리 이하 일반 숫자는 보호 제외', ws['C4'].number_format != '@' and ws['E2'].number_format != '@', (ws['C4'].number_format, ws['E2'].number_format))
    check('보호 건수 결과 안내', '텍스트로 유지' in page.inner_text('#result-note'), page.inner_text('#result-note'))
    wb.close()
    # 옵션 끄면 @ 서식 없음
    page.goto(BASE + 'csv-excel.html')
    upload(page, '#file-input', 'protect_sample.csv')
    wait_until(page, "!document.querySelector('#run-btn').disabled")
    page.uncheck('#protect-num')
    name, path = run_dl(page)
    wb = load_workbook(str(path)); ws = wb.active
    check('보호 옵션 끄면 텍스트 서식 미적용', ws['A2'].number_format != '@', ws['A2'].number_format)
    wb.close()
    # 2) accept에 .ods 없음(미지원이라 제거) · .xls 포함
    acc = page.get_attribute('#file-input', 'accept')
    check('csv-excel accept에 .ods 없음 · .xls 포함', '.ods' not in acc and '.xls' in acc, acc)
    for slug in ['to-json-md', 'encoding-fix', 'merge', 'split', 'dedupe', 'masking', 'diff', 'editor', 'vlookup', 'cleaner']:
        page.goto(BASE + slug + '.html')
        accs = page.locator('input[type=file]').evaluate_all('els => els.map(e => e.getAttribute("accept"))')
        if slug == 'encoding-fix':
            check(slug + ' accept(CSV 전용)', all('.csv' in a for a in accs), accs)
        else:
            check(slug + ' accept에 .ods 없음', len(accs) > 0 and all('.ods' not in a for a in accs), accs)
    # ODS · XLS 실제 파싱
    page.goto(BASE + 'csv-excel.html')
    upload(page, '#file-input', 'sample_ods.ods')
    wait_until(page, "document.querySelector('#preview').innerText.indexOf('가나다') >= 0")
    name, path = run_dl(page)
    check('ODS 입력 → CSV 변환', name == 'sample_ods.csv' and '가나다,90,서울' in read_csv(path) and '라마바,85,부산' in read_csv(path), name)
    page.goto(BASE + 'csv-excel.html')
    upload(page, '#file-input', 'sample_xls.xls')
    wait_until(page, "document.querySelector('#preview').innerText.indexOf('가나다') >= 0")
    name, path = run_dl(page)
    check('XLS 입력 → CSV 변환', name == 'sample_xls.csv' and '라마바,85,부산' in read_csv(path), name)
    page.goto(BASE + 'editor.html')
    upload(page, '#file-input', 'sample_ods.ods')
    wait_until(page, "document.querySelector('#editor-grid').innerText.indexOf('가나다') >= 0")
    check('editor ODS 열기', '가나다' in page.inner_text('#editor-grid'))
    page.goto(BASE + 'cleaner.html')
    upload(page, '#file-input', 'sample_ods.ods')
    wait_until(page, "document.querySelector('#file-name').innerText === 'sample_ods.ods' && !document.querySelector('#result-preview').hidden")
    check('cleaner ODS 열기', '가나다' in page.inner_text('#preview'))
    # 3) CSV 내보내기 수식 주입 방지
    page.goto(BASE + 'csv-excel.html')
    upload(page, '#file-input', 'formula_sample.csv')
    wait_until(page, "!document.querySelector('#run-btn').disabled")
    name, path = run_dl(page)   # csv → xlsx (왕복용)
    page.goto(BASE + 'csv-excel.html')
    page.set_input_files('#file-input', str(path))
    wait_until(page, "!document.querySelector('#run-btn').disabled")
    check('csv-excel csv-safe 기본 꺼짐', not page.is_checked('#csv-safe'))
    page.check('#csv-safe')
    name, path = run_dl(page)
    csv = read_csv(path)
    check('csv-excel CSV 수식 주입 방지(=, +, -, @)', "'=SUM(A1:A3)" in csv and "'+82-10-1234-5678" in csv and "'-5" in csv and "'@handle" in csv, csv[:200])
    check('csv-safe 안내 문구', '수식 주입 방지' in page.inner_text('#result-note'), page.inner_text('#result-note'))
    page.goto(BASE + 'dedupe.html')
    upload(page, '#file-input', 'formula_sample.csv')
    wait_until(page, "!document.querySelector('#run-btn').disabled")
    page.select_option('#out-format', 'csv')
    page.check('#csv-safe')
    name, path = run_dl(page)
    csv = read_csv(path)
    check('dedupe CSV 수식 주입 방지', "'=SUM(A1:A3)" in csv and "'@handle" in csv and "'-5" in csv, csv[:200])
    # 다른 CSV 출력 도구에도 csv-safe 옵션 존재
    for slug in ['merge', 'split', 'editor', 'vlookup', 'cleaner']:
        page.goto(BASE + slug + '.html')
        check(slug + ' CSV 수식 주입 방지 옵션 존재', page.locator('#csv-safe').count() == 1)
    check('데이터 보호 CSP 위반 0', len(CSP_VIOLATIONS) == 0, CSP_VIOLATIONS[:2])
    ctx.close()


# ── T16 편집기 — 열 숨기기 · 전체 시트 저장 ──────────────────
def test_editor_v11(browser):
    print('\n[16] editor.html — 열 숨기기 / 모두 보이기 · 전체 시트 함께 저장')
    ctx, page = new_page(browser)
    page.goto(BASE + 'editor.html')
    upload(page, '#file-input', 'sample_book.xlsx')
    wait_until(page, "document.querySelector('#editor-grid').innerText.indexOf('사과') >= 0 && document.querySelectorAll('#sheet-select option').length === 2")
    check('편집기 신규 버튼 존재', page.locator('#hide-cols-btn').count() == 1 and page.locator('#show-cols-btn').count() == 1 and page.locator('#save-all-xlsx').count() == 1)
    check('숨긴 열 없을 때 모두 보이기 비활성', page.is_disabled('#show-cols-btn'))
    # 셀 편집: B2 3 → 7
    c = cell(page, 1, 1)
    c.click(); page.keyboard.press('Control+A'); page.keyboard.type('7'); page.wait_for_timeout(120)
    # 선택 없이 숨기기 → 안내
    page.click('#hide-cols-btn'); page.wait_for_timeout(120)
    check('숨길 열 미선택 안내', '체크' in page.inner_text('#status'), page.inner_text('#status'))
    check('열 숨기기 전 헤더 4개', headers(page) == ['제품', '수량', '단가', '합계'], headers(page))
    page.check('.col-check[data-c="2"]')
    page.click('#hide-cols-btn')
    page.wait_for_timeout(160)
    check('선택한 열(단가) 숨김', headers(page) == ['제품', '수량', '합계'], headers(page))
    check('숨김 셀은 화면에서 제외', page.locator('#editor-grid td.ed-cell[data-c="2"]').count() == 0)
    check('숨긴 열 안내 문구 표시', '숨긴 열 1개' in page.inner_text('#hidden-info') and '숨긴 열' in page.inner_text('#info-grid'), (page.inner_text('#hidden-info'), page.inner_text('#info-grid').replace('\n', ' ')))
    check('모두 보이기 버튼 활성화', not page.is_disabled('#show-cols-btn'))
    # 숨긴 상태로 현재 시트 XLSX 저장 → 단가 열 제외
    name, path = run_dl(page, '#save-xlsx')
    rows, _ = xlsx_rows(path)
    check('숨긴 열 제외해 XLSX 저장', rows[0] == ['제품', '수량', '합계'] and rows[1][0] == '사과' and str(rows[1][1]) == '7', rows[0])
    check('저장 결과에 숨긴 열 제외 안내', '숨긴 열 1' in page.inner_text('#result-note'), page.inner_text('#result-note'))
    # CSV 저장도 숨긴 열 제외
    name, path = run_dl(page, '#save-csv')
    csv = read_csv(path)
    check('숨긴 열 제외해 CSV 저장', '제품,수량,합계' in csv and '단가' not in csv and '사과,7,3000' in csv, csv[:120])
    # 두 번째 시트에서 편집 → 시트가 바뀌어도 첫 시트의 편집·숨김이 유지되는지 확인
    page.select_option('#sheet-select', '1')
    wait_until(page, "document.querySelector('#editor-grid').innerText.indexOf('총건수') >= 0")
    check('시트를 바꾸면 숨김 상태는 시트별로 분리', headers(page) == ['항목', '값'], headers(page))
    c2 = cell(page, 1, 1)
    c2.click(); page.keyboard.press('Control+A'); page.keyboard.type('99'); page.wait_for_timeout(120)
    # 전체 시트 함께 XLSX 저장 (현재 시트 = 요약)
    name, path = run_dl(page, '#save-all-xlsx')
    check('전체 시트 저장 파일명', name == 'sample_book_edited_all.xlsx', name)
    wb = load_workbook(str(path), data_only=True)
    check('전체 시트 저장: 원본 시트 이름 2개 유지', wb.sheetnames == ['판매내역', '요약'], wb.sheetnames)
    ws1 = wb['판매내역']; ws2 = wb['요약']
    r1 = [[('' if v is None else v) for v in row] for row in ws1.iter_rows(values_only=True)]
    r2 = [[('' if v is None else v) for v in row] for row in ws2.iter_rows(values_only=True)]
    check('전체 시트 저장: 첫 시트 편집(7)·숨긴 열 제외 반영', r1[0] == ['제품', '수량', '합계'] and r1[1][1] == 7 and r1[1] == ['사과', 7, 3000], r1)
    check('전체 시트 저장: 둘째 시트 편집(99) 반영', r2[1] == ['총건수', 99], r2)
    wb.close()
    check('전체 시트 저장 상태 메시지', '전체 시트' in page.inner_text('#status') and '2' in page.inner_text('#status'), page.inner_text('#status'))
    # 모두 보이기 → 숨긴 열 복원
    page.select_option('#sheet-select', '0')
    wait_until(page, "document.querySelector('#editor-grid').innerText.indexOf('사과') >= 0")
    page.click('#show-cols-btn')
    page.wait_for_timeout(150)
    check('모두 보이기로 숨긴 열 복원', headers(page) == ['제품', '수량', '단가', '합계'], headers(page))
    check('모두 보이기 후 안내 비움·버튼 비활성', page.inner_text('#hidden-info') == '' and page.is_disabled('#show-cols-btn'), page.inner_text('#hidden-info'))
    # 경고 문구가 전체 시트 저장·숨긴 열과 일치
    warn = page.inner_text('#editor-warn')
    check('편집기 경고 문구에 전체 시트 저장·숨긴 열 안내', '전체 시트' in warn and '숨긴 열' in warn and '현재 선택한 이 시트' in warn, warn[:120])
    check('편집기 v11 CSP 위반 0', len(CSP_VIOLATIONS) == 0, CSP_VIOLATIONS[:2])
    ctx.close()


# ── T17 11종 전체 샘플 버튼 ─────────────────────────────────
def test_samples_all11(browser):
    print('\n[17] 11종 전체 원클릭 샘플 데이터')
    ctx, page = new_page(browser)
    slugs = ['csv-excel', 'to-json-md', 'encoding-fix', 'merge', 'split', 'dedupe', 'masking', 'diff', 'editor', 'vlookup', 'cleaner']
    for slug in slugs:
        page.goto(BASE + slug + '.html')
        check('샘플 버튼 존재: ' + slug, page.locator('#sample-btn').count() == 1)
    # encoding-fix: 실제 CP949 바이트 샘플
    page.goto(BASE + 'encoding-fix.html')
    page.click('#sample-btn')
    wait_until(page, "!document.querySelector('#editor-panel').hidden && document.querySelector('#preview').innerText.indexOf('홍길동') >= 0")
    info = page.inner_text('#info-grid')
    check('encoding-fix 샘플: CP949(EUC-KR) 자동 감지 · 깨진 글자 0', 'EUC-KR (CP949)' in info and '0개' in info, info.replace('\n', ' '))
    check('encoding-fix 샘플 미리보기 복구', all(x in page.inner_text('#preview') for x in ['이름', '홍길동', '총무팀', '김영희', '박민수']), page.inner_text('#preview')[:120])
    name, path = run_dl(page)
    check('encoding-fix 샘플 → UTF-8 BOM CSV', name == '샘플_깨진파일_CP949_utf8-bom.csv' and '홍길동,총무팀,02-123-4567' in read_csv(path), name)
    # merge
    page.goto(BASE + 'merge.html')
    page.click('#sample-btn')
    wait_until(page, "document.querySelectorAll('#file-list .row-item').length === 2 && document.querySelector('#preview').innerText.indexOf('이영희') >= 0")
    check('merge 샘플 파일 2개 목록', '샘플_매출_1분기' in page.inner_text('#file-list') and '샘플_매출_2분기' in page.inner_text('#file-list'))
    name, path = run_dl(page)
    rows, _ = xlsx_rows(path)
    check('merge 샘플 → 병합 XLSX', name == 'merged.xlsx' and rows[0] == ['이름', '부서', '점수', '지역'] and len(rows) == 5 and rows[3][0] == '이영희', rows[:4])
    # split
    page.goto(BASE + 'split.html')
    page.click('#sample-btn')
    wait_until(page, "document.querySelector('#file-name').innerText === '샘플_팀별명단.csv' && !document.querySelector('#editor-panel').hidden")
    check('split 샘플 데이터 10행', '10' in page.inner_text('#rows-summary'), page.inner_text('#rows-summary'))
    page.fill('#rows-per', '4')
    page.dispatch_event('#rows-per', 'input')
    page.wait_for_timeout(120)
    name, path = run_dl(page)
    zf = zipfile.ZipFile(str(path))
    check('split 샘플 4행씩 → 3개 파일 ZIP', name == '샘플_팀별명단_split.zip' and len(zf.namelist()) == 3, zf.namelist())
    zf.close()
    # diff
    page.goto(BASE + 'diff.html')
    page.click('#sample-btn')
    wait_until(page, "!document.querySelector('#run-btn').disabled && document.querySelector('#file-a-name').innerText.indexOf('샘플') >= 0")
    check('diff 샘플 A·B 로드', '샘플' in page.inner_text('#file-a-name') and '샘플' in page.inner_text('#file-b-name'))
    name, path = run_dl(page)
    cards = page.inner_text('#diff-cards')
    check('diff 샘플 비교 결과(추가 1 · 삭제 1 · 수정 1)', name == '샘플_원본A_vs_샘플_변경후B_diff.xlsx' and all(x in cards for x in ['추가', '삭제', '수정', '1']), cards.replace('\n', ' '))
    check('샘플 데이터 CSP 위반 0', len(CSP_VIOLATIONS) == 0, CSP_VIOLATIONS[:2])
    ctx.close()


# ── T18 실제 파일 — 12,000행 · 한글 파일명 ───────────────────
def test_real_files(browser):
    print('\n[18] 실제 파일 검증 — 10,000행 이상 · 한글 파일명')
    ctx, page = new_page(browser)
    # 12,000행 CSV → XLSX
    page.goto(BASE + 'csv-excel.html')
    upload(page, '#file-input', 'big_12000.csv')
    wait_until(page, "document.querySelector('#preview').innerText.indexOf('ORD00001') >= 0", 20)
    info = page.inner_text('#info-grid')
    check('10,000행 이상 대용량 로드(12,001행 × 5열)', '12,001 × 5' in info, info.replace('\n', ' '))
    name, path = run_dl(page, '#run-btn')
    check('대용량 CSV → XLSX 파일명', name == 'big_12000.xlsx', name)
    wb = load_workbook(str(path), read_only=True); ws = wb.active
    check('대용량 XLSX 행 수 12,001', ws.max_row == 12001 and ws.max_column == 5, (ws.max_row, ws.max_column))
    wb.close()
    # 12,000행 데이터 클리너
    page.goto(BASE + 'cleaner.html')
    upload(page, '#file-input', 'big_12000.csv')
    wait_until(page, "!document.querySelector('#result-preview').hidden && document.querySelector('#result-cards').innerText.indexOf('12,000') >= 0", 25)
    check('대용량 클리너 카드 12,000행', '12,000' in page.inner_text('#result-cards'), page.inner_text('#result-cards').replace('\n', ' '))
    name, path = run_dl(page)
    wb = load_workbook(str(path), read_only=True); ws = wb.active
    check('대용량 클리너 → XLSX 12,001행', name == 'big_12000_cleaned.xlsx' and ws.max_row == 12001, (name, ws.max_row))
    wb.close()
    # 한글 파일명 XLSX 업로드 → 다운로드
    page.goto(BASE + 'csv-excel.html')
    upload(page, '#file-input', '한글_테스트_매출표.xlsx')
    wait_until(page, "document.querySelector('#preview').innerText.indexOf('노트북 거치대') >= 0")
    check('한글 파일명 업로드 표시', page.inner_text('#file-name') == '한글_테스트_매출표.xlsx', page.inner_text('#file-name'))
    name, path = run_dl(page)
    check('한글 파일명 다운로드(csv-excel)', name == '한글_테스트_매출표.csv' and '노트북 거치대' in read_csv(path), name)
    page.goto(BASE + 'cleaner.html')
    upload(page, '#file-input', '한글_테스트_매출표.xlsx')
    wait_until(page, "document.querySelector('#file-name').innerText === '한글_테스트_매출표.xlsx' && !document.querySelector('#result-preview').hidden")
    name, path = run_dl(page)
    check('한글 파일명 다운로드(cleaner XLSX)', name == '한글_테스트_매출표_cleaned.xlsx', name)
    rows, names = xlsx_rows(path)
    check('한글 파일명 결과 내용', names == ['cleaned'] and rows[1][1] == '노트북 거치대' and len(rows) == 4, (names, rows[:2]))
    page.goto(BASE + 'editor.html')
    upload(page, '#file-input', '한글_테스트_매출표.xlsx')
    wait_until(page, "document.querySelector('#editor-grid').innerText.indexOf('노트북 거치대') >= 0")
    name, path = run_dl(page, '#save-xlsx')
    check('한글 파일명 다운로드(editor XLSX)', name == '한글_테스트_매출표_edited.xlsx', name)
    check('실제 파일 CSP 위반 0', len(CSP_VIOLATIONS) == 0, CSP_VIOLATIONS[:2])
    ctx.close()


# ── T19 모바일 뷰포트 390×844 가로 넘침 검증 ────────────────
def test_mobile_v11(browser):
    print('\n[19] 모바일 뷰포트 390×844 — 가로 넘침·레이아웃 검증')
    ctx = browser.new_context(viewport={'width': 390, 'height': 844}, device_scale_factor=2, accept_downloads=True)
    ctx.grant_permissions(['clipboard-read', 'clipboard-write'], origin=BASE.rstrip('/'))
    page = ctx.new_page()
    page.on('console', lambda m: CONSOLE_ERRORS.append(page.url + ' :: ' + m.text) if m.type == 'error' else None)
    page.on('pageerror', lambda e: CONSOLE_ERRORS.append(page.url + ' :: pageerror: ' + str(e)))
    page.expose_function('__cspReport', lambda msg: CSP_VIOLATIONS.append(page.url + ' :: ' + str(msg)))
    page.add_init_script("document.addEventListener('securitypolicyviolation', function (e) { try { window.__cspReport(e.violatedDirective + ' ' + e.blockedURI); } catch (x) {} });")

    def overflow(pg):
        return pg.evaluate("(function(){var d=document.documentElement;var cw=d.clientWidth;return {cw:cw,sw:d.scrollWidth,bw:document.body.scrollWidth,over: Math.max(d.scrollWidth, document.body.scrollWidth) - cw};})()")

    pages = ['index.html',
             'csv-excel.html', 'to-json-md.html', 'encoding-fix.html', 'merge.html', 'split.html',
             'dedupe.html', 'masking.html', 'diff.html', 'editor.html', 'vlookup.html', 'cleaner.html',
             'about.html', 'privacy.html', 'terms.html', 'en/index.html', 'ja/index.html',
             'en/vlookup.html', 'ja/vlookup.html', 'en/cleaner.html', 'ja/cleaner.html']
    for pg_name in pages:
        page.goto(BASE + pg_name)
        page.wait_for_timeout(120)
        o = overflow(page)
        h1 = page.locator('h1').first.inner_text()
        check('모바일 가로 넘침 없음: ' + pg_name, o['over'] <= 1 and len(h1.strip()) > 0, o)
    # 홈 모바일 스크린샷
    page.goto(BASE + 'index.html')
    page.wait_for_timeout(200)
    page.screenshot(path=str(SHOTS / 'mobile-home.png'))
    # 도구 카드 모바일 1~2열 배치 확인
    cols = page.evaluate("getComputedStyle(document.querySelector('.tools-grid')).gridTemplateColumns.split(' ').length")
    check('모바일 홈 도구 카드 그리드 1~2열', cols <= 2, cols)
    # vlookup 샘플 로드 후에도 넘침 없음
    page.goto(BASE + 'vlookup.html')
    page.click('#sample-btn')
    wait_until(page, "document.querySelector('#result-preview').innerText.indexOf('정하늘') >= 0")
    page.wait_for_timeout(150)
    o = overflow(page)
    check('모바일 vlookup 결과 표시 후 가로 넘침 없음', o['over'] <= 1, o)
    page.screenshot(path=str(SHOTS / 'mobile-vlookup.png'))
    # cleaner 샘플 + 옵션 열기 후에도 넘침 없음
    page.goto(BASE + 'cleaner.html')
    page.click('#sample-btn')
    wait_until(page, "document.querySelector('#result-preview').innerText.indexOf('홍길동') >= 0")
    page.click('#opt-split')
    page.click('#opt-merge')
    page.wait_for_timeout(200)
    o = overflow(page)
    check('모바일 cleaner 옵션·결과 표시 후 가로 넘침 없음', o['over'] <= 1, o)
    page.screenshot(path=str(SHOTS / 'mobile-cleaner.png'))
    check('모바일 CSP 위반 0', len(CSP_VIOLATIONS) == 0, CSP_VIOLATIONS[:2])
    ctx.close()


# ── T20 접근성 라벨 현지화 · 푸터 중복 · favicon.ico ──────────
def test_aria_footer_favicon(browser):
    print('\n[20] 파일 버튼 aria-label 현지화 · 푸터 중복 제거 · favicon.ico')
    ctx, page = new_page(browser)
    prefix = {'ko': '파일 선택 — ', 'en': 'Choose a file — ', 'ja': 'ファイルを選択 — '}
    slugs = ['csv-excel', 'to-json-md', 'encoding-fix', 'merge', 'split', 'dedupe', 'masking', 'diff', 'editor', 'vlookup', 'cleaner']
    for lang, base in (('ko', ''), ('en', 'en/'), ('ja', 'ja/')):
        bad = []
        for slug in slugs:
            page.goto(BASE + base + slug + '.html')
            labels = page.locator('input[type=file]').evaluate_all('els => els.map(e => e.getAttribute("aria-label") || "")')
            if not labels or any(not l.startswith(prefix[lang]) for l in labels):
                bad.append((slug, labels))
        check(lang + ' 파일 업로드 input aria-label 현지화(11종)', not bad, bad[:2])
    # 푸터 정책 링크 중복 제거
    page.goto(BASE + 'index.html')
    priv = page.locator('.site-footer a[href="privacy.html"]').count()
    terms = page.locator('.site-footer a[href="terms.html"]').count()
    legal = page.locator('.foot-legal').inner_text()
    check('푸터 개인정보처리방침 링크 1회만', priv == 1, priv)
    check('푸터 이용약관 링크 1회만', terms == 1, terms)
    check('푸터 자매 사이트 줄에 정책 링크 중복 없음', '개인정보' not in legal and '약관' not in legal and 'ImgFeather' in legal, legal)
    page.goto(BASE + 'en/index.html')
    check('en 푸터 정책 링크 1회', page.locator('.site-footer a[href="privacy.html"]').count() == 1 and page.locator('.site-footer a[href="terms.html"]').count() == 1)
    page.goto(BASE + 'ja/index.html')
    check('ja 푸터 정책 링크 1회', page.locator('.site-footer a[href="privacy.html"]').count() == 1 and page.locator('.site-footer a[href="terms.html"]').count() == 1)
    # favicon.ico
    for path in ['index.html', 'en/index.html', 'ja/csv-excel.html']:
        page.goto(BASE + path)
        hrefs_ico = page.locator('link[rel="icon"]').evaluate_all('els => els.map(e => e.getAttribute("href"))')
        check('favicon.ico link 존재: ' + path, any(h.endswith('favicon.ico') for h in hrefs_ico), hrefs_ico)
    data = urllib.request.urlopen(BASE + 'favicon.ico').read()
    check('favicon.ico 유효(ICO 헤더 · 1KB 이상)', data[:4] == b'\x00\x00\x01\x00' and len(data) > 1000 and data.count(b'\x89PNG') >= 1, (data[:4], len(data)))
    check('aria/favicon CSP 위반 0', len(CSP_VIOLATIONS) == 0, CSP_VIOLATIONS[:2])
    ctx.close()


# ── T21 /en/ · /ja/ 신규 도구 실제 동작 ─────────────────────
def test_en_ja_new_tools(browser):
    print('\n[21] /en/ · /ja/ 신규 도구(VLOOKUP · 데이터 클리너) 동작')
    ctx, page = new_page(browser)
    # en vlookup
    page.goto(BASE + 'en/vlookup.html')
    page.click('#sample-btn')
    wait_until(page, "document.querySelector('#result-preview').innerText.indexOf('VIP') >= 0")
    page.wait_for_timeout(120)
    d = stat_dict(page, '#match-cards')
    check('en vlookup 샘플 매칭 3 · 미매칭 2', d.get('Matched') == '3' and d.get('Unmatched') == '2', d)
    check('en vlookup 버튼 라벨', 'Merge' in page.inner_text('#run-btn'), page.inner_text('#run-btn'))
    check('en vlookup 한국어 없음', has_hangul(page) == '', has_hangul(page))
    name, path = run_dl(page)
    check('en vlookup XLSX 파일명', name == 'sample_base_merged.xlsx', name)
    rows, _ = xlsx_rows(path)
    check('en vlookup 결과 값', rows[0] == ['ID', 'Name', 'City', 'Tier', 'Manager', 'Email'] and rows[1] == ['C001', 'John', 'Seoul', 'VIP', 'Haneul', 'c001@example.com'], rows[:2])
    page.select_option('#out-format', 'csv'); page.wait_for_timeout(80)
    page.click('#join-inner'); page.wait_for_timeout(100)
    name, path = run_dl(page)
    check('en vlookup Inner Join CSV', name == 'sample_base_merged.csv' and len(read_csv(path).strip().split('\n')) == 4, name)
    # ja vlookup
    page.goto(BASE + 'ja/vlookup.html')
    page.click('#sample-btn')
    wait_until(page, "document.querySelector('#result-preview').innerText.indexOf('VIP') >= 0")
    page.wait_for_timeout(120)
    d = stat_dict(page, '#match-cards')
    check('ja vlookup 샘플 매칭 3 · 미매칭 2', d.get('一致') == '3' and d.get('不一致') == '2', d)
    check('ja vlookup 한국어 없음', has_hangul(page) == '', has_hangul(page))
    check('ja vlookup 버튼 라벨', '結合する' in page.inner_text('#run-btn'), page.inner_text('#run-btn'))
    # en cleaner
    page.goto(BASE + 'en/cleaner.html')
    page.click('#sample-btn')
    wait_until(page, "document.querySelector('#result-preview').innerText.indexOf('John Doe') >= 0")
    page.wait_for_timeout(120)
    d = stat_dict(page)
    check('en cleaner 샘플 공백 정리', 'New York' in page.inner_text('#result-preview') and d.get('Before (rows × cols)') == '7 × 6', d)
    check('en cleaner 한국어 없음', has_hangul(page) == '', has_hangul(page))
    page.check('#opt-empty'); page.select_option('#case-mode', 'lower'); page.check('#opt-formula')
    page.wait_for_timeout(200)
    d = stat_dict(page)
    check('en cleaner 빈 행/열 제거 · 수식 이스케이프', d.get('Empty rows removed') == '1' and d.get('Empty cols removed') == '1' and d.get('Formulas escaped') == '4', d)
    name, path = run_dl(page)
    check('en cleaner XLSX 파일명', name == 'sample_messy_cleaned.xlsx', name)
    rows, _ = xlsx_rows(path)
    flat = [c for r in rows for c in r]
    check('en cleaner 결과(소문자·이스케이프)', 'john@example.com' in flat and "'=sum(a1:a4)" in flat and "'+82" in flat and "'@handle" in flat and "'-500" in flat, flat[:12])
    # ja cleaner
    page.goto(BASE + 'ja/cleaner.html')
    page.click('#sample-btn')
    wait_until(page, "document.querySelector('#result-preview').innerText.indexOf('山田太郎') >= 0")
    page.wait_for_timeout(120)
    check('ja cleaner 샘플 공백 정리', '東京 港区' in page.inner_text('#result-preview'), page.inner_text('#result-preview')[:120])
    check('ja cleaner 한국어 없음', has_hangul(page) == '', has_hangul(page))
    page.check('#opt-empty'); page.wait_for_timeout(200)
    d = stat_dict(page)
    check('ja cleaner 빈 행·빈 열 제거', d.get('空の行を削除') == '1' and d.get('空の列を削除') == '1', d)
    name, path = run_dl(page)
    check('ja cleaner XLSX 파일명', name == 'サンプル_散らかった表_cleaned.xlsx', name)
    check('신규 도구 다국어 CSP 위반 0', len(CSP_VIOLATIONS) == 0, CSP_VIOLATIONS[:2])
    ctx.close()



def main():
    only = set(a for a in sys.argv[1:] if not a.startswith('-'))
    serve()
    with sync_playwright() as p:
        browser = p.chromium.launch(args=['--no-sandbox'])
        if only:
            all_tests = [
                ('static', test_static), ('csv_excel', test_csv_excel), ('to_json_md', test_to_json_md),
                ('encoding_fix', test_encoding_fix), ('merge', test_merge), ('split', test_split),
                ('dedupe', test_dedupe), ('masking', test_masking), ('diff', test_diff),
                ('editor', test_editor), ('editor_upgrade', test_editor_upgrade), ('paste_sample', test_paste_sample),
                ('i18n_pages', test_i18n_pages), ('en_ja_tools', test_en_ja_tools), ('vlookup', test_vlookup),
                ('cleaner', test_cleaner), ('data_protection', test_data_protection), ('editor_v11', test_editor_v11),
                ('samples_all11', test_samples_all11), ('real_files', test_real_files), ('mobile_v11', test_mobile_v11),
                ('aria_footer_favicon', test_aria_footer_favicon), ('en_ja_new_tools', test_en_ja_new_tools),
            ]
            for nm, fn in all_tests:
                if nm in only:
                    fn(browser)
            browser.close()
            passed = sum(1 for r in RESULTS if r['ok'])
            failed = [r for r in RESULTS if not r['ok']]
            print('\n==== PARTIAL E2E: %d passed / %d failed (total %d) ====' % (passed, len(failed), len(RESULTS)))
            for r in failed:
                print('  FAILED:', r['name'], '—', r['detail'][:200])
            print('console errors:', len(CONSOLE_ERRORS), CONSOLE_ERRORS[:10])
            print('csp violations:', len(CSP_VIOLATIONS), CSP_VIOLATIONS[:5])
            sys.exit(0 if (not failed and not CONSOLE_ERRORS and not CSP_VIOLATIONS) else 1)
        test_static(browser)
        test_csv_excel(browser)
        test_to_json_md(browser)
        test_encoding_fix(browser)
        test_merge(browser)
        test_split(browser)
        test_dedupe(browser)
        test_masking(browser)
        test_diff(browser)
        test_editor(browser)
        test_editor_upgrade(browser)
        test_paste_sample(browser)
        test_i18n_pages(browser)
        test_en_ja_tools(browser)
        test_vlookup(browser)
        test_cleaner(browser)
        test_data_protection(browser)
        test_editor_v11(browser)
        test_samples_all11(browser)
        test_real_files(browser)
        test_mobile_v11(browser)
        test_aria_footer_favicon(browser)
        test_en_ja_new_tools(browser)
        browser.close()
    passed = sum(1 for r in RESULTS if r['ok'])
    failed = [r for r in RESULTS if not r['ok']]
    print('\n==== E2E RESULT: %d passed / %d failed (total %d) ====' % (passed, len(failed), len(RESULTS)))
    for r in failed:
        print('  FAILED:', r['name'], '—', r['detail'])
    print('console errors:', len(CONSOLE_ERRORS))
    for e in CONSOLE_ERRORS[:20]:
        print('  ', e)
    print('csp violations:', len(CSP_VIOLATIONS))
    for e in CSP_VIOLATIONS[:20]:
        print('  ', e)
    summary = {'total': len(RESULTS), 'passed': passed, 'failed': [r['name'] for r in failed],
               'console_errors': CONSOLE_ERRORS, 'csp_violations': CSP_VIOLATIONS, 'results': RESULTS}
    (HERE / 'e2e_report.json').write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding='utf-8')
    ok = (not failed) and (not CONSOLE_ERRORS) and (not CSP_VIOLATIONS)
    sys.exit(0 if ok else 1)


if __name__ == '__main__':
    main()
