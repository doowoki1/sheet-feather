# scripts/ — 검증 도구

이 폴더에는 사이트 검증(CI)에 필요한 파일만 둡니다.

- `check_static.py` — 정적 무결성 점검 (내부 링크·자산·CSP 해시·sitemap·필수 파일, ERRORS 0 기대)
- `e2e_test.py` — Playwright E2E 557건 (콘솔 에러 0 · CSP 위반 0 기대)
- `guard_check.py` — 허용/차단 도메인 가드 검증 (선택)
- `fixtures/` — E2E 샘플 파일
- `requirements.txt` — Python 의존성

HTML·sitemap을 만드는 빌드 스크립트와 JS 난독화 스크립트, 난독화 전 JS 원본은 공개 저장소에 두지 않으며 저장소 밖 비공개 위치에서 관리합니다.

```bash
pip install -r scripts/requirements.txt
python -m playwright install --with-deps chromium
python3 scripts/check_static.py
python3 scripts/e2e_test.py
```
