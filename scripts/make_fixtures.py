#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""SheetFeather E2E 테스트용 샘플 파일 생성."""
import datetime
from pathlib import Path
from openpyxl import Workbook

FIX = Path(__file__).resolve().parent / 'fixtures'
FIX.mkdir(parents=True, exist_ok=True)


def wtext(name, text, enc='utf-8', newline='\r\n'):
    data = text.replace('\n', newline).encode(enc)
    (FIX / name).write_bytes(data)


# 1. CSV ↔ Excel
wtext('sample_ko.csv',
      '고객번호,이름,연락처,지역,비고\n'
      'C001,홍길동,010-1234-5678,시흥,"신규, VIP"\n'
      'C002,김철수,010-2222-3333,서울,"특이사항 ""인용"" 포함"\n'
      'C003,이영희,010-3344-5566,부천,일반\n', 'utf-8')
wtext('sample_semicolon.csv', '제품;수량;메모\n사과;3;빨강, 달콤\n배;5;""\n', 'utf-8')

wb = Workbook()
ws = wb.active
ws.title = '판매내역'
ws.append(['제품', '수량', '단가', '합계'])
ws.append(['사과', 3, 1000, 3000])
ws.append(['바나나', 5, 500, 2500])
ws.append(['포도', 2, 3000, 6000])
ws2 = wb.create_sheet('요약')
ws2.append(['항목', '값'])
ws2.append(['총건수', 3])
ws2.append(['합계금액', 11500])
wb.save(FIX / 'sample_book.xlsx')

# 2. 인코딩 복구
wtext('sample_euckr.csv',
      '이름,부서,전화번호\n'
      '홍길동,총무팀,02-123-4567\n'
      '김영희,영업1팀,031-987-6543\n'
      '박민수,개발팀,010-5555-6666\n', 'euc-kr')
wtext('sample_sjis.csv',
      '氏名,部署,電話番号\n'
      '山田太郎,営業部,03-1111-2222\n'
      '佐藤花子,開発部,06-3333-4444\n', 'shift_jis')
wtext('sample_sjis_kana.csv',
      '名前,メモ\n'
      '田中,こんにちは世界のみなさん\n'
      '鈴木,カタカナのテストです\n', 'shift_jis')
wtext('sample_cp949.csv',
      '이름,메모\n'
      '홍길동,뷁 같은 CP949 확장 글자 테스트\n'
      '김영희,일반 한글 메모입니다\n', 'cp949')

# 3. 합치기
wtext('merge_a.csv', '이름,부서,점수\n홍길동,영업,90\n김철수,개발,85\n', 'utf-8')
wtext('merge_b.csv', '이름,점수,지역\n이영희,88,부산\n박지민,92,대구\n', 'utf-8')

# 4. 쪼개기
rows = ['이름,팀,점수']
teams = ['A팀'] * 4 + ['B팀'] * 3 + ['C팀'] * 3
for i, tm in enumerate(teams, 1):
    rows.append('직원%02d,%s,%d' % (i, tm, 60 + i))
wtext('split_rows.csv', '\n'.join(rows) + '\n', 'utf-8')

# 5. 중복 제거
wtext('dedupe_sample.csv',
      '이름,이메일,지역,메모,\n'
      '홍길동,hong@example.com,서울,첫번째,\n'
      '김철수,kim@example.com,부산,첫번째,\n'
      ' 홍길동 ,hong@example.com,서울,첫번째,\n'
      ',,,,\n'
      '이영희,lee@example.com,대구,첫번째,\n'
      '김철수,kim@example.com,부산,두번째,\n'
      '박지민,park@example.com,인천,첫번째,\n'
      '김철수,kim@example.com,광주,세번째,\n', 'utf-8')

# 6. 마스킹
wtext('masking_sample.csv',
      '이름,전화번호,이메일,주민등록번호,사업자번호,계좌번호,비고\n'
      '홍길동,010-1234-5678,hong@example.com,900101-1234567,123-45-67890,110-123-456789,일반 고객\n'
      '김철수,02-123-4567,kim@example.com,850505-2123456,234-56-78901,1002-334-556677,01098765432 문의\n'
      '이영희,010-2222-3333,lee@example.com,,,351-0123-4567-89,카드 1234-5678-9012-3456\n', 'utf-8')

# 7. 비교
wtext('diff_a.csv',
      '고객번호,이름,연락처,지역\n'
      'C001,홍길동,010-1111-1111,서울\n'
      'C002,김철수,010-2222-2222,부산\n'
      'C003,이영희,010-3333-3333,대구\n'
      'C004,박지민,010-4444-4444,인천\n', 'utf-8')
wtext('diff_b.csv',
      '고객번호,이름,연락처,지역\n'
      'C001,홍길동,010-1111-1111,서울\n'
      'C002,김철수,010-9999-9999,부산\n'
      'C004,박지민,010-4444-4444,인천\n'
      'C005,최유리,010-5555-5555,광주\n', 'utf-8')

# 8. 다국어(en/ja) E2E용 샘플
wtext('merge_en_a.csv', 'Name,Dept,Score\nJohn,Sales,90\nEmily,Dev,85\n', 'utf-8')
wtext('merge_en_b.csv', 'Name,Score,Region\nDan,88,Busan\nSophia,92,Daegu\n', 'utf-8')
wtext('merge_ja_a.csv', '氏名,部署,点数\n山田,営業,90\n佐藤,開発,85\n', 'utf-8')
wtext('merge_ja_b.csv', '氏名,点数,地域\n鈴木,88,大阪\n高橋,92,福岡\n', 'utf-8')
srows = ['Name,Team,Score']
steams = ['A Team'] * 4 + ['B Team'] * 3 + ['C Team'] * 3
for i, tm in enumerate(steams, 1):
    srows.append('Emp%02d,%s,%d' % (i, tm, 60 + i))
wtext('split_en.csv', '\n'.join(srows) + '\n', 'utf-8')
jrows = ['氏名,チーム,点数']
jteams = ['Aチーム'] * 4 + ['Bチーム'] * 3 + ['Cチーム'] * 3
for i, tm in enumerate(jteams, 1):
    jrows.append('社員%02d,%s,%d' % (i, tm, 60 + i))
wtext('split_ja.csv', '\n'.join(jrows) + '\n', 'utf-8')
wtext('diff_en_a.csv', 'ID,Name,Phone,Region\nC001,John,010-1111-1111,Seoul\nC002,Emily,010-2222-2222,Busan\nC003,Dan,010-3333-3333,Daegu\nC004,Sophia,010-4444-4444,Incheon\n', 'utf-8')
wtext('diff_en_b.csv', 'ID,Name,Phone,Region\nC001,John,010-1111-1111,Seoul\nC002,Emily,010-9999-9999,Busan\nC004,Sophia,010-4444-4444,Incheon\nC005,Mia,010-5555-5555,Gwangju\n', 'utf-8')
wtext('diff_ja_a.csv', '顧客番号,氏名,電話番号,地域\nC001,山田,010-1111-1111,ソウル\nC002,佐藤,010-2222-2222,釜山\nC003,鈴木,010-3333-3333,大邱\nC004,高橋,010-4444-4444,仁川\n', 'utf-8')
wtext('diff_ja_b.csv', '顧客番号,氏名,電話番号,地域\nC001,山田,010-1111-1111,ソウル\nC002,佐藤,010-9999-9999,釜山\nC004,高橋,010-4444-4444,仁川\nC005,伊藤,010-5555-5555,光州\n', 'utf-8')

# 9. 편집기 업그레이드 — 원본 타입(숫자·날짜·불리언) 보존 검증용
wb_types = Workbook()
ws_t = wb_types.active
ws_t.title = '타입테스트'
ws_t.append(['이름', '수량', '단가', '날짜', '활성', '코드'])
ws_t.append(['사과', 3, 1500.5, datetime.date(2026, 12, 25), True, '00123'])
ws_t.append(['바나나', 12, 500, datetime.date(2027, 1, 5), False, 'A1'])
wb_types.save(FIX / 'types_sample.xlsx')

# 10. 편집기 페이지네이션 검증용 — 데이터 650행(헤더 포함 651행)
wb_big = Workbook()
ws_b = wb_big.active
ws_b.title = '판매기록'
ws_b.append(['번호', '이름', '수량'])
for i in range(1, 651):
    ws_b.append([i, '항목%03d' % i, (i % 7) + 1])
wb_big.save(FIX / 'big_table.xlsx')

print('fixtures written to', FIX)
for p in sorted(FIX.iterdir()):
    print(' ', p.name, p.stat().st_size)
