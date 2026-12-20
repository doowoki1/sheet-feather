# SheetFeather — 엑셀 · CSV · 데이터 로컬 도구 8종

**100% 브라우저 처리 · 서버 전송 0% · 로그인 없음 · 무료 무제한**

CSV ↔ Excel 변환부터 JSON·Markdown 표, 깨진 한글 인코딩 복구, 합치기, 쪼개기, 중복 제거, 개인정보 마스킹, 두 파일 비교까지 —
파일이 기기 밖으로 나가지 않는 정적 웹앱(HTML + CSS + Vanilla JS)입니다.

## 도구 8종 (한국어 우선 완성)

| 도구 | 파일 | 설명 |
| --- | --- | --- |
| CSV ↔ Excel 변환 | `csv-excel.html` | CSV ↔ XLSX 상호 변환 (구분자·인코딩·시트 선택) |
| Excel/CSV → JSON · Markdown | `to-json-md.html` | 헤더를 키로 JSON·JSON Lines·Markdown 표 (복사·저장) |
| CSV 인코딩 복구 | `encoding-fix.html` | UTF-8 / UTF-8 BOM / EUC-KR / Shift-JIS / UTF-16 자동 감지·변환 |
| 엑셀·CSV 합치기 | `merge.html` | 아래로 이어붙이기(헤더 기준 정렬) / 시트별로 묶기 |
| 엑셀·CSV 쪼개기 | `split.html` | N행 단위 분할 / 컬럼 값 기준 분리 → ZIP |
| 중복 행 제거 · 정리 | `dedupe.html` | 중복 제거(전체 열·특정 열), 빈 행·빈 열·공백 정리 |
| 개인정보 일괄 마스킹 | `masking.html` | 이름·전화·이메일·주민/사업자/계좌/카드번호 자동 감지, 열 전체 가림 |
| 두 엑셀·CSV 비교 | `diff.html` | 추가·삭제·수정 행 하이라이트 + 차이점 보고서(XLSX) |

기본 페이지: `index.html`, `about.html`, `privacy.html`, `terms.html`, `404.html`
다국어 기본 구조: `en/` · `ja/` (`index.html`, `about.html`, `privacy.html`, `terms.html` — 도구 화면은 한국어 우선)

## 폴더 구조

```
.
├── index.html, <tool>.html        # 한국어 페이지 (8종 도구 + about/privacy/terms)
├── en/, ja/                       # 영문·일문 기본 페이지 (랜딩·정책)
├── assets/
│   ├── style.css                  # 공통 스타일 (Feather 패밀리 룩, 그린+앰버)
│   ├── common.js                  # 공용 유틸 (인코딩 감지·CSV·XLSX·ZIP·표 렌더링)
│   ├── <tool>.js                  # 도구별 로직 8개
│   ├── og.png, ...                # OG 이미지
│   └── vendor/                    # 오프라인 번들 (외부 CDN 없음)
│       ├── xlsx.full.min.js       # SheetJS CE 0.20.3 (Apache-2.0)
│       ├── papaparse.min.js       # PapaParse 5.5.3 (MIT)
│       └── fflate.min.js          # fflate (MIT)
├── favicon.svg, favicon-32.png, apple-touch-icon.png, icon-192.png, icon-512.png
├── manifest.webmanifest
├── robots.txt, sitemap.xml
├── .nojekyll
└── 404.html
```

## 보안 · 프라이버시 구조

- 파일을 서버로 보내는 코드가 전혀 없습니다. 모든 처리는 브라우저 메모리 안에서 실행됩니다.
- 모든 페이지의 CSP: `default-src 'none'`, `connect-src 'none'`(네트워크 요청 차단), `script-src 'self'`(+ JSON-LD 해시), `form-action 'none'`.
- 외부 CDN·폰트·분석 스크립트를 쓰지 않습니다. `assets/vendor/`의 라이브러리를 사이트에 함께 번들해 오프라인에서도 동작합니다.
- 쿠키·localStorage·IndexedDB를 사용하지 않습니다(업로드한 파일 내용을 어디에도 저장하지 않음).
- Excel은 순수 표·데이터 처리만 수행합니다(서식·차트·수식 재계산·VBA 매크로 미지원).

## 배포

- GitHub Pages(저장소 루트, legacy 빌드) 기준입니다. `.nojekyll` 포함.
- canonical·sitemap·robots의 기본 주소는 `https://doowoki1.github.io/sheet-feather/` 입니다.
  커스텀 도메인(예: sheetfeather.com)을 연결하면 `CNAME`을 추가하고, 빌드 스크립트의 `BASE`를 바꿔 재생성하세요.
- HTML은 저장소 밖 빌드 스크립트(`../sheet-feather-build/build.py`, `content.py`, `gen_images.py`)로 생성합니다.

## 라이선스

- 사이트 코드: 프로젝트 소유자.
- `assets/vendor/xlsx.full.min.js` — SheetJS Community Edition, Apache License 2.0 (`assets/vendor/xlsx.LICENSE.txt`)
- `assets/vendor/papaparse.min.js` — PapaParse, MIT (`assets/vendor/papaparse.LICENSE.txt`)
- `assets/vendor/fflate.min.js` — fflate, MIT (https://github.com/101arrowz/fflate)
