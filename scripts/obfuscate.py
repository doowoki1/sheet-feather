#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""SheetFeather 자체 JS 난독화 + 허용 도메인 잠금 빌더.

- 입력: 저장소 루트 `src-js/*.js` (평문 원본 13개)
- 처리: 파일 전체를 허용 호스트 가드로 감싼 뒤 → javascript-obfuscator 의 CSP 안전 옵션
        (target: browser-no-eval, eval / new Function / debugger 미사용)으로 압축·난독화
- 출력: 저장소 `assets/*.js` 교체 (assets/vendor/ 는 외부 라이브러리이므로 제외)
- 모든 산출물은 node --check 문법 검사 + 금지 토큰 검사를 통과한 뒤에만 교체합니다.
- 같은 원본·같은 옵션이면 같은 바이트가 나오도록 파일명 기반 결정적 seed 를 사용합니다.
"""
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
SRC = ROOT / 'src-js'
DST = ROOT / 'assets'
REPORT = HERE / 'obfuscation-report.json'

# 허용 호스트: doowoki1.github.io, sheetfeather.com, www.sheetfeather.com, localhost, 127.0.0.1
ALLOWED = [
    'doowoki1.github.io',
    'sheetfeather.com', 'www.sheetfeather.com',
    'localhost', '127.0.0.1',
]

GUARD = (
    "(function(){try{"
    "var h=String(window.location.hostname||'').toLowerCase();"
    "if(h.charAt(h.length-1)==='.')h=h.slice(0,-1);"
    "if(" + "||".join("h==='%s'" % d for d in ALLOWED) + ")return true;"
    "return false;"
    "}catch(e){return false}})()"
)

OPTIONS_BASE = {
    'compact': True,
    'target': 'browser-no-eval',
    'identifierNamesGenerator': 'hexadecimal',
    'renameGlobals': False,
    'renameProperties': False,
    'stringArray': True,
    'stringArrayEncoding': ['base64'],
    'stringArrayThreshold': 0.8,
    'stringArrayIndexShift': True,
    'stringArrayRotate': True,
    'stringArrayShuffle': True,
    'stringArrayWrappersCount': 1,
    'stringArrayWrappersType': 'variable',
    'stringArrayWrappersChainedCalls': True,
    'stringArrayWrappersParametersMaxCount': 2,
    'stringArrayIndexesType': ['hexadecimal-number'],
    'stringArrayCallsTransform': False,
    'controlFlowFlattening': False,
    'controlFlowFlatteningThreshold': 0,
    'deadCodeInjection': False,
    'deadCodeInjectionThreshold': 0,
    'debugProtection': False,
    'debugProtectionInterval': 0,
    'selfDefending': False,
    'disableConsoleOutput': False,
    'simplify': True,
    'splitStrings': False,
    'unicodeEscapeSequence': False,
    'transformObjectKeys': False,
    'numbersToExpressions': False,
    'sourceMap': False,
    'log': False,
    'reservedNames': [],
    'reservedStrings': [],
}

FORBIDDEN = [
    (re.compile(r'\beval\s*\('), 'eval('),
    (re.compile(r'\bnew\s+Function\b'), 'new Function'),
    (re.compile(r'(?<![\w$.])Function\s*\('), 'Function('),
    (re.compile(r'\bdebugger\b'), 'debugger'),
]


def sha256_file(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def find_node():
    cand = os.environ.get('NODE_BIN') or shutil.which('node')
    if cand and Path(cand).exists():
        return cand
    raise SystemExit('node 를 찾을 수 없습니다. Node.js 18+ 설치 후 PATH 에 추가하거나 NODE_BIN 을 지정하세요.')


def guard_source(src):
    """파일 전체를 허용 호스트 가드로 감싼다. 허용되지 않은 호스트에서는 즉시 return."""
    return "(function () {\n  if (!%s) return;\n%s\n})();\n" % (GUARD, src)


def main():
    node = find_node()
    src_files = sorted(SRC.glob('*.js'))
    if not src_files:
        raise SystemExit('src-js/*.js 가 없습니다: ' + str(SRC))
    for f in src_files:
        if not f.is_file():
            continue

    tmp = Path(tempfile.mkdtemp(prefix='sf-obf-'))
    stage = tmp / 'stage'
    out = tmp / 'out'
    stage.mkdir()
    out.mkdir()
    jobs = []
    try:
        for idx, src_path in enumerate(src_files):
            bn = src_path.name
            raw = src_path.read_text(encoding='utf-8')
            guarded = guard_source(raw)
            st_in = stage / bn
            st_in.write_text(guarded, encoding='utf-8')
            # 문법 검사 (가드 삽입 직후)
            r = subprocess.run([node, '--check', str(st_in)], capture_output=True, text=True)
            if r.returncode != 0:
                raise SystemExit('guarded source syntax error %s: %s' % (bn, r.stderr[:400]))
            opts = dict(OPTIONS_BASE)
            opts['identifiersPrefix'] = 'sf%02d_' % idx
            opts['seed'] = int(hashlib.sha256(('sheet-feather/' + bn).encode()).hexdigest()[:8], 16) % 2147483647 + 1
            if bn == 'i18n.js':
                # 큰 사전은 문자열 배열 비율을 낮춰 디코딩 부담·크기를 조절
                opts['stringArrayThreshold'] = 0.55
            out_path = out / bn
            jobs.append({
                'input': str(st_in), 'output': str(out_path), 'options': opts,
                'meta': {'file': bn, 'prefix': opts['identifiersPrefix'], 'seed': opts['seed']},
            })

        plan_path = tmp / 'plan.json'
        plan_path.write_text(json.dumps({'jobs': jobs}, ensure_ascii=False), encoding='utf-8')
        env = dict(os.environ)
        nm = str(HERE / 'node_modules')
        env['NODE_PATH'] = nm + (os.pathsep + env['NODE_PATH'] if env.get('NODE_PATH') else '')
        r = subprocess.run([node, str(HERE / 'obfuscate.mjs'), str(plan_path)],
                           capture_output=True, text=True, env=env)
        sys.stdout.write(r.stdout)
        if r.stderr:
            sys.stderr.write(r.stderr)
        if r.returncode != 0:
            raise SystemExit('obfuscation failed (exit %d)' % r.returncode)

        # 교체 전 전수 검증
        bad = []
        for job in jobs:
            bn = job['meta']['file']
            op = Path(job['output'])
            if not op.exists():
                bad.append((bn, 'output missing'))
                continue
            code = op.read_text(encoding='utf-8')
            chk = subprocess.run([node, '--check', str(op)], capture_output=True, text=True)
            if chk.returncode != 0:
                bad.append((bn, 'syntax: ' + chk.stderr[:300]))
                continue
            for rx, label in FORBIDDEN:
                if rx.search(code):
                    bad.append((bn, 'forbidden token: ' + label))
            if 'javascript-obfuscator' in code:
                bad.append((bn, 'unexpected obfuscator banner'))
        if bad:
            for b in bad:
                print('VALIDATION FAIL', b)
            raise SystemExit('validation failed; assets untouched')

        DST.mkdir(parents=True, exist_ok=True)
        report = {
            'generator': 'scripts/obfuscate.py (javascript-obfuscator)',
            'options': OPTIONS_BASE,
            'allowed_hosts': ALLOWED,
            'guard_mode': 'wrap-iife-return',
            'files': {},
        }
        for job in jobs:
            bn = job['meta']['file']
            src_path = SRC / bn
            dst_path = DST / bn
            shutil.copyfile(job['output'], dst_path)
            report['files'][bn] = {
                'src_sha256': sha256_file(src_path),
                'src_bytes': src_path.stat().st_size,
                'out_sha256': sha256_file(dst_path),
                'out_bytes': dst_path.stat().st_size,
                'prefix': job['meta']['prefix'],
                'seed': job['meta']['seed'],
            }
            print('wrote assets/%-20s %7d -> %7d bytes' % (bn, src_path.stat().st_size, dst_path.stat().st_size))
        REPORT.write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
        print('done: %d files obfuscated; report at %s' % (len(jobs), REPORT))
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == '__main__':
    main()
