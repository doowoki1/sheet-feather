#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""SheetFeather E2E v11 추가 샘플(ODS · XLS · 한글 파일명 · 12,000행 · 데이터 보호) 생성."""
import io
import zipfile
from pathlib import Path

from openpyxl import Workbook

FIX = Path(__file__).resolve().parent / 'fixtures'
FIX.mkdir(parents=True, exist_ok=True)


def wtext(name, text, enc='utf-8', newline='\r\n'):
    (FIX / name).write_bytes(text.replace('\n', newline).encode(enc))


# 1. VLOOKUP 기준/참조 표
wtext('vlookup_a.csv',
      '고객번호,이름,지역\n'
      'C001,홍길동,시흥\n'
      'C002,김철수,서울\n'
      'C003,이영희,부천\n'
      'C004,박지민,인천\n'
      'C005,최유리,광주\n', 'utf-8')
wtext('vlookup_b.csv',
      '고객번호,등급,담당자,이메일\n'
      'C001,VIP,정하늘,c001@example.com\n'
      'C002,일반,오세훈,c002@example.com\n'
      'C004,골드,정하늘,c004@example.com\n'
      'C006,일반,한지우,c006@example.com\n', 'utf-8')

# 2. 데이터 클리너 샘플
wtext('cleaner_sample.csv',
      '이름 ,이메일 ,도시 ,태그 ,금액 ,\n'
      ' 홍길동 ,Hong@Example.com,  서울   강남 ,vip,  1000 ,\n'
      '김철수,Kim@Example.com,부산,신규,, \n'
      ', , , , , \n'
      ' 이영희 ,Lee@Example.com, 대구 ,"신규, VIP", 2000 ,\n'
      '박지민,Park@Example.com,인천,재구매,=SUM(A1:A4), \n'
      '최유리,Choi@Example.com,광주,+82,3000, \n'
      '@handle,,대전,-500,2500, \n', 'utf-8')

# 3. 앞자리 0 · 긴 숫자 보호 샘플
wtext('protect_sample.csv',
      '코드,전화번호,계좌번호,카드번호,수량\n'
      '00123,010-1234-5678,110-123-456789,1234-5678-9012-3456,12\n'
      '007,02-123-4567,1234567890123456,1234567890123456789,5\n'
      'A01,01012345678,123456789012345,4111111111111111,3\n', 'utf-8')

# 4. 수식 주입 방지용 CSV
wtext('formula_sample.csv',
      '이름,메모,값\n'
      '홍길동,=SUM(A1:A3),10\n'
      '김철수,+82-10-1234-5678,-5\n'
      '이영희,@handle,20\n', 'utf-8')

# 5. 한글 파일명 XLSX
wb = Workbook()
ws = wb.active
ws.title = '매출표'
ws.append(['날짜', '품목', '수량', '금액'])
ws.append(['2026-12-01', '노트북 거치대', 3, 45000])
ws.append(['2026-12-02', '모니터 암', 1, 89000])
ws.append(['2026-12-03', 'USB 허브', 5, 62500])
wb.save(FIX / '한글_테스트_매출표.xlsx')

# 6. 12,000행 큰 CSV (헤더 포함 12,001행)
rows = ['주문번호,고객명,품목,수량,금액']
for i in range(1, 12001):
    rows.append('ORD%05d,고객%03d,상품%02d,%d,%d' % (i, (i % 300) + 1, (i % 40) + 1, (i % 9) + 1, ((i % 9) + 1) * 1000))
wtext('big_12000.csv', '\n'.join(rows) + '\n', 'utf-8')


# 7. ODS (OpenDocument Spreadsheet) — 최소 구조로 직접 생성
def make_ods(path, sheet_name, rows):
    def cell(v):
        if isinstance(v, (int, float)) and not isinstance(v, bool):
            return '<table:table-cell office:value-type="float" office:value="%s"><text:p>%s</text:p></table:table-cell>' % (v, v)
        v = str(v).replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;')
        return '<table:table-cell office:value-type="string"><text:p>%s</text:p></table:table-cell>' % v

    trs = ''.join('<table:table-row>' + ''.join(cell(c) for c in r) + '</table:table-row>' for r in rows)
    content = ('<?xml version="1.0" encoding="UTF-8"?>\n'
               '<office:document-content xmlns:office="urn:oasis:names:tc:opendocument:xmlns:office:1.0" '
               'xmlns:table="urn:oasis:names:tc:opendocument:xmlns:table:1.0" '
               'xmlns:text="urn:oasis:names:tc:opendocument:xmlns:text:1.0" office:version="1.2">'
               '<office:body><office:spreadsheet>'
               '<table:table table:name="' + sheet_name + '">' + trs + '</table:table>'
               '</office:spreadsheet></office:body></office:document-content>')
    manifest = ('<?xml version="1.0" encoding="UTF-8"?>\n'
                '<manifest:manifest xmlns:manifest="urn:oasis:names:tc:opendocument:xmlns:manifest:1.0" manifest:version="1.2">'
                '<manifest:file-entry manifest:full-path="/" manifest:media-type="application/vnd.oasis.opendocument.spreadsheet"/>'
                '<manifest:file-entry manifest:full-path="content.xml" manifest:media-type="text/xml"/>'
                '<manifest:file-entry manifest:full-path="styles.xml" manifest:media-type="text/xml"/>'
                '</manifest:manifest>')
    styles = ('<?xml version="1.0" encoding="UTF-8"?>\n'
              '<office:document-styles xmlns:office="urn:oasis:names:tc:opendocument:xmlns:office:1.0" '
              'xmlns:style="urn:oasis:names:tc:opendocument:xmlns:style:1.0" office:version="1.2">'
              '<office:styles/></office:document-styles>')
    with zipfile.ZipFile(path, 'w', zipfile.ZIP_DEFLATED) as z:
        zi = zipfile.ZipInfo('mimetype')
        zi.compress_type = zipfile.ZIP_STORED
        z.writestr(zi, 'application/vnd.oasis.opendocument.spreadsheet')
        z.writestr('META-INF/manifest.xml', manifest)
        z.writestr('content.xml', content)
        z.writestr('styles.xml', styles)


make_ods(FIX / 'sample_ods.ods', 'ODS시트', [
    ['이름', '점수', '지역'],
    ['가나다', 90, '서울'],
    ['라마바', 85, '부산'],
])
print('v2 fixtures written')
for n in ['vlookup_a.csv', 'vlookup_b.csv', 'cleaner_sample.csv', 'protect_sample.csv', 'formula_sample.csv',
          '한글_테스트_매출표.xlsx', 'big_12000.csv', 'sample_ods.ods']:
    print(' ', n, (FIX / n).stat().st_size)
