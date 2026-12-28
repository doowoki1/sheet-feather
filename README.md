# SheetFeather — 엑셀 · CSV · 데이터 로컬 도구 12종 (한국어 · English · 日本語)

**100% 브라우저 처리 · 서버 전송 0% · 로그인 없음 · 무료 무제한**

CSV ↔ Excel 변환부터 JSON·Markdown·HTML Table·SQL INSERT 변환, 깨진 한글 인코딩 복구, VLOOKUP 키 병합, 데이터 클리너, 합치기, 쪼개기, 중복 제거, 개인정보 마스킹, 두 파일 비교, 온라인 표 뷰어·빠른 편집기까지 —
파일이 기기 밖으로 나가지 않는 정적 웹앱(HTML + CSS + Vanilla JS)입니다.

## 도구 12종 (한국어 / English / 日本語)

| 도구 | 파일 | 설명 |
| --- | --- | --- |
| CSV ↔ Excel 변환 | `csv-excel.html` | CSV ↔ XLSX 상호 변환 (구분자·인코딩·시트 선택, XLS·ODS 입력, 앞자리 0·긴 숫자 보호, 붙여넣기·샘플) |
| Excel/CSV → JSON · Markdown · HTML · SQL | `to-json-md.html` | JSON·JSON Lines·Markdown·HTML Table·SQL INSERT (붙여넣기·샘플) |
| CSV 인코딩 복구 | `encoding-fix.html` | UTF-8 / UTF-8 BOM / EUC-KR / Shift-JIS / UTF-16 자동 감지·변환 |
| 엑셀·CSV 합치기 | `merge.html` | 아래로 이어붙이기(헤더 기준 정렬) / 시트별로 묶기 |
| 엑셀·CSV 쪼개기 | `split.html` | N행 단위 분할 / 컬럼 값 기준 분리 → ZIP |
| 중복 행 제거 · 정리 | `dedupe.html` | 중복 제거(전체 열·특정 열), 빈 행·빈 열·공백 정리 (붙여넣기·샘플) |
| 개인정보 일괄 마스킹 | `masking.html` | 이름·전화·이메일·주민/사업자/계좌/카드번호 자동 감지, 열 전체 가림 (붙여넣기·샘플) |
| 두 엑셀·CSV 비교 | `diff.html` | 추가·삭제·수정 행 하이라이트 + 차이점 보고서(XLSX) |
| 온라인 표 뷰어 · 빠른 편집기 | `editor.html` | 붙여넣기·업로드, 셀 편집·정렬·실시간 검색·찾기 바꾸기·행열 뒤집기·열 삭제·열 숨기기 → XLSX/CSV, 전체 시트 함께 저장 |
| VLOOKUP · 키 기준 두 파일 병합 | `vlookup.html` | 기준 표 A의 키로 참조 표 B를 찾아 열을 붙이기 (Left/Inner Join, 매칭·미매칭 요약, 붙여넣기·샘플) |
| 그룹 집계 · 요약 | `summarize.html` | 그룹 열 기준 합계·평균·중앙값·최소·최대·개수·고윳값·결측, 막대 보기, CSV 저장 (붙여넣기·CSV) |
| 데이터 클리너 | `cleaner.html` | 공백 정리, 빈 행·열 제거, 대소문자 변환, 열 나누기·합치기, 수식 주입 방지 (붙여넣기·샘플) |

- **한국어**: `/` (루트) — 12종 도구 + `index.html`, `about.html`, `privacy.html`, `terms.html`, `404.html`
- **English**: `/en/` — 12종 도구 + `index.html`, `about.html`, `privacy.html`, `terms.html`
- **日本語**: `/ja/` — 12종 도구 + `index.html`, `about.html`, `privacy.html`, `terms.html`
- 모든 도구 화면의 정적 라벨은 빌드 시 언어별 HTML로 생성하고, 동적 메시지는 `assets/i18n.js`의 `ko/en/ja` 사전을 `common.js`의 `SF.t(key, vars)`로 참조합니다.

## 폴더 구조

```
.
├── index.html, <tool>.html        # 한국어 페이지 (12종 도구 + about/privacy/terms)
├── en/, ja/                       # 영문·일문 페이지 (12종 도구 + 랜딩·정책)
├── assets/
│   ├── style.css                  # 공통 스타일 (Feather 패밀리 룩, 그린+앰버)
│   ├── i18n.js                    # ko/en/ja UI·샘플 데이터 사전 (난독화 배포본)
│   ├── common.js                  # 공용 유틸 (난독화 배포본)
│   ├── <tool>.js                  # 도구별 로직 11개 (난독화 배포본)
│   ├── og.png, ...                # OG 이미지
│   └── vendor/                    # 오프라인 번들 (외부 CDN 없음, 난독화 제외)
│       ├── xlsx.full.min.js       # SheetJS CE 0.20.3 (Apache-2.0)
│       ├── papaparse.min.js       # PapaParse 5.5.3 (MIT)
│       └── fflate.min.js          # fflate (MIT)
├── scripts/                       # 검증 도구 (CI가 실행)
│   ├── check_static.py, e2e_test.py   # 정적 무결성 점검 · Playwright E2E 557건
│   ├── guard_check.py                 # 허용/차단 도메인 가드 검증
│   ├── fixtures/                      # E2E 샘플 파일 (커밋됨)
│   └── requirements.txt               # Python 의존성
├── .github/workflows/ci.yml       # GitHub Actions CI (check_static + e2e_test)
├── favicon.ico, favicon.svg, favicon-32.png, apple-touch-icon.png, icon-192.png, icon-512.png
├── manifest.webmanifest
├── robots.txt, sitemap.xml        # 12종 도구 + 정적 페이지 × ko/en/ja, hreflang 포함
├── .nojekyll
└── 404.html
```

## 검증 · 테스트

```bash
# 1) 의존성 (최초 1회)
pip install -r scripts/requirements.txt
python -m playwright install --with-deps chromium

# 2) 정적 무결성 점검 (ERRORS 0 기대)
python3 scripts/check_static.py

# 3) E2E 테스트 557건 (콘솔 에러 0 · CSP 위반 0 기대)
python3 scripts/e2e_test.py

# (선택) 허용/차단 도메인 가드 검증
python3 scripts/guard_check.py
```

- E2E 샘플 파일은 `scripts/fixtures/`에 커밋되어 있습니다.
- GitHub Actions(`.github/workflows/ci.yml`)가 `main` push · PR마다 `check_static.py`와 `e2e_test.py`를 실행합니다.
- HTML·sitemap 생성과 JS 난독화에 쓰는 빌드 스크립트, 난독화 전 자체 JS 원본은 공개 저장소에 포함하지 않으며 저장소 밖 비공개 위치에서 관리합니다. 사이트 운영에 필요한 것은 `assets/*.js` 배포본과 정적 HTML·CSS뿐입니다.

## 보안 · 프라이버시 구조

- 파일을 서버로 보내는 코드가 전혀 없습니다. 모든 처리는 브라우저 메모리 안에서 실행됩니다.
- 모든 페이지의 CSP: `default-src 'none'`, `connect-src 'none'`(네트워크 요청 차단), `script-src 'self'`(+ JSON-LD 해시), `form-action 'none'`.
- 외부 CDN·폰트·분석 스크립트를 쓰지 않습니다. `assets/vendor/`의 라이브러리를 사이트에 함께 번들해 오프라인에서도 동작합니다.
- 자체 제작 JS(`assets/*.js`, `assets/vendor/` 제외)는 CSP 안전 옵션으로 압축·난독화해 배포하며, 허용 도메인(`doowoki1.github.io`, `sheetfeather.com`, `www.sheetfeather.com`, `localhost`, `127.0.0.1`) 외의 호스트에서는 실행되지 않는 가드가 들어 있습니다. 난독화 전 원본 소스와 빌드 스크립트는 공개 저장소에 두지 않습니다.
- 쿠키·IndexedDB를 사용하지 않습니다. localStorage에는 도구 설정값(구분자·출력 형식 등)만 저장하고, 업로드한 파일 내용은 어디에도 저장하지 않습니다.
- Excel은 순수 표·데이터 처리만 수행합니다(서식·차트·수식 재계산·VBA 매크로 미지원).

## 배포

- GitHub Pages(저장소 루트, legacy 빌드) 기준입니다. `.nojekyll` 포함.
- canonical·sitemap·robots의 기본 주소는 `https://doowoki1.github.io/sheet-feather/` 입니다.
  커스텀 도메인(예: sheetfeather.com)을 연결하면 `CNAME`을 추가하고, 저장소 밖 비공개 빌드 스크립트의 `BASE`를 바꿔 재생성하세요.
- HTML·sitemap·README와 난독화된 `assets/*.js`는 저장소 밖 비공개 빌드 스크립트로 생성합니다. 이 저장소의 `scripts/`에는 검증 스크립트만 있습니다.

## 라이선스

- 사이트 코드: 프로젝트 소유자.
- `assets/vendor/xlsx.full.min.js` — SheetJS Community Edition, Apache License 2.0 (`assets/vendor/xlsx.LICENSE.txt`)
- `assets/vendor/papaparse.min.js` — PapaParse, MIT (`assets/vendor/papaparse.LICENSE.txt`)
- `assets/vendor/fflate.min.js` — fflate, MIT (https://github.com/101arrowz/fflate)

## 소유확인 (Search Console · 네이버 서치어드바이저)

- ko/en/ja 홈 `<head>`에 주석 처리된 `google-site-verification` / `naver-site-verification` 메타태그 자리가 있습니다.
- 코드 발급 후 content 값을 넣고 주석을 풀어 배포한 뒤, 각 콘솔에 `sitemap.xml`을 제출하세요.
