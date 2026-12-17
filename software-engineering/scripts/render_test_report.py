#!/usr/bin/env python3
"""Render and update one self-contained HTML report from canonical JSON.

Required: title and runs[] (or one run at the root). Every run has run_id,
timezone-aware started_at, environment, version, test_mode, participants,
data_premise, execution_entry and cases[]. Every case has id, title, expected,
module_expectations (one {module, expected, check} per participating module),
actual, result (成功/失败), failure_type and evidence with 输入、响应、断言、定位依据.
Optional: score (finite number), evidence_url (HTTPS), not_covered[], and
report-level evidence. Display time is derived from started_at; an optional
legacy time value must identify exactly the same instant.
Use --append-run to update the JSON source and existing HTML together; use --refresh
to regenerate an existing HTML after inspecting the source. No raw HTML is accepted.
Counts are computed. Appending clears any previous report-level acceptance
unless --acceptance supplies a new assessment of the updated report.
"""
from __future__ import annotations
import argparse
import html
import json
import math
import os
from itertools import count
from pathlib import Path
import re
from string import Template
import tempfile
from urllib.parse import urlsplit
from check_html_report import (check_html, DEFAULT_TEMPLATE, ReportParser, CASE_TABLE_ID,
                               MODULE_HEADERS, display_time, parse_started_at)

class ReportTemplate(Template):
    delimiter = '@@'

ROW = ReportTemplate('''<tr data-result="@@result" data-reason="@@reason"@@score@@run_attributes@@hidden><td data-label="用例">@@id</td><td data-label="预期"><div class="case-title">@@title</div>@@classification@@run_time@@expected</td><td data-label="实际">@@actual</td><td data-label="结果" class="@@color">@@result</td><td data-label="失败原因类型">@@reason_display</td></tr><tr class="evidence-row"@@hidden><td colspan="5">@@modules@@evidence</td></tr>''')
EVIDENCE = ReportTemplate('''<details id="e-@@id"><summary>查看证据</summary><div class="evidence-content">@@content</div></details>''')
BLOCK = ReportTemplate('<h3>1.2.@@number @@heading</h3><pre>@@content</pre>')
COVERAGE_ROW = ReportTemplate('''<tr@@run_attributes><td data-label="用例">@@id</td><td data-label="未覆盖原因与依据">@@run_time@@reason<br><span class="metadata">依据：@@basis</span></td></tr>''')
COVERAGE_TABLE = ReportTemplate('''<div id="coverage"><h3>1.2.@@number 范围外未覆盖</h3><table id="out-of-scope"><thead><tr><th>用例</th><th>未覆盖原因与依据</th></tr></thead><tbody>@@rows</tbody></table></div>''')
RESERVED_EVIDENCE_KEYS = frozenset({'分模块预期', '用例', '结果', '完整预期', '本轮运行', '运行信息'})
REQUIRED_CASE_EVIDENCE = frozenset({'输入', '响应', '断言', '定位依据'})
RUN_TEXT_FIELDS = ('environment', 'version', 'test_mode', 'data_premise', 'execution_entry')
RUN_BLOCK_KEYS = frozenset({'run_id', 'started_at', 'time', *RUN_TEXT_FIELDS, 'participants'})

def escaped(value: str) -> str:
    # Keep CR and CRLF intact through HTML parsing and text-file newline conversion.
    return html.escape(value, quote=True).replace('\r', '&#13;')

def require_text(data: dict, key: str) -> str:
    value = data.get(key)
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f'{key}: nonempty string required')
    return value


def module_details(case: dict, identifier: str) -> str:
    items = case.get('module_expectations')
    if not isinstance(items, list) or not items:
        raise ValueError(f'{identifier}: module_expectations must be a nonempty list')
    keys = ('module', 'expected', 'check')
    rows = []
    modules = set()
    for item in items:
        if not isinstance(item, dict) or set(item) != set(keys):
            raise ValueError(f'{identifier}: module_expectations requires module, expected and check')
        values = [require_text(item, key).strip() for key in keys]
        name = ' '.join(values[0].split())
        if name in modules:
            raise ValueError(f'{identifier}: duplicate module {name}')
        modules.add(name)
        cells = ''.join(f'<td data-label="{label}">{escaped(value)}</td>'
                        for label, value in zip(MODULE_HEADERS, values))
        rows.append(f'<tr>{cells}</tr>')
    headers = ''.join(f'<th scope="col">{label}</th>' for label in MODULE_HEADERS)
    return (f'<details id="m-{identifier}"><summary>分模块预期</summary>'
            f'<table class="module-expectations" aria-label="分模块预期">'
            f'<thead><tr>{headers}</tr></thead><tbody>{"".join(rows)}</tbody></table></details>')


def require_evidence(value: object, label: str, *, reserved: frozenset[str] = frozenset()) -> dict:
    """Keep diagnostic records meaningful and separate from renderer-owned blocks."""
    if not isinstance(value, dict) or not value:
        raise ValueError(f'{label}: nonempty object required')

    def check_item(item: object, path: str) -> None:
        if isinstance(item, dict):
            if not item:
                raise ValueError(f'{path}: empty object')
            for key, nested in item.items():
                if not isinstance(key, str) or not key.strip():
                    raise ValueError(f'{path}: nonempty string keys required')
                check_item(nested, f'{path}.{key}')
        elif isinstance(item, list):
            if not item:
                raise ValueError(f'{path}: empty list')
            for index, nested in enumerate(item):
                check_item(nested, f'{path}[{index}]')
        elif item is None or (isinstance(item, str) and not item.strip()):
            raise ValueError(f'{path}: empty evidence value')
        elif isinstance(item, float) and not math.isfinite(item):
            raise ValueError(f'{path}: non-finite evidence value')
        elif not isinstance(item, (str, int, float, bool)):
            raise ValueError(f'{path}: unsupported evidence value')

    for key, nested in value.items():
        if not isinstance(key, str) or not key.strip():
            raise ValueError(f'{label}: nonempty string keys required')
        if key in reserved:
            raise ValueError(f'{label}: reserved key {key}')
        check_item(nested, f'{label}.{key}')
    return value


def normalized_run(run: dict) -> tuple[object, dict]:
    if not isinstance(run, dict):
        raise ValueError('run: object required')
    identifier = require_text(run, 'run_id')
    if not re.fullmatch(r'[A-Za-z0-9_-]+', identifier):
        raise ValueError('run_id: letters, digits, underscore or hyphen required')
    stamp = require_text(run, 'started_at')
    started = parse_started_at(stamp)
    derived_time = display_time(started)
    if 'time' in run:
        supplied = require_text(run, 'time')
        try:
            shown = parse_started_at(supplied)
        except ValueError as exc:
            raise ValueError('time must identify the same instant as started_at') from exc
        if shown != started:
            raise ValueError('time must identify the same instant as started_at')
    for key in RUN_TEXT_FIELDS:
        require_text(run, key)
    require_evidence(run.get('participants'), 'participants')
    return started, {**run, 'time': derived_time}


def validate_retention(source: dict) -> None:
    if 'runs' in source and len(source['runs']) > 10:
        require_text(source, 'retention_decision')


def evidence_url(value: object) -> str:
    if (not isinstance(value, str) or not value.strip() or
            any(ord(ch) < 33 or ord(ch) == 127 or ch in '\\<>"\'' for ch in value)):
        raise ValueError('evidence_url: nonempty HTTPS URL required')
    parsed = urlsplit(value)
    if parsed.scheme != 'https' or not parsed.hostname or parsed.username or parsed.password:
        raise ValueError('evidence_url: HTTPS URL without credentials required')
    return value

def report_cases(data):
    if 'runs' not in data:
        _, single = normalized_run(data)
        environment, time, run_id = (require_text(single, key) for key in ('environment', 'time', 'run_id'))
        cases = data.get('cases')
        if not isinstance(cases, list) or not cases:
            raise ValueError('cases must be a nonempty list')
        if not isinstance(data.get('not_covered', []), list):
            raise ValueError('not_covered must be a list')
        return environment, time, run_id, [(case, single, False) for case in cases], [(item, single, False) for item in data.get('not_covered', [])]
    runs = data['runs']
    if not isinstance(runs, list) or not runs or 'cases' in data or 'not_covered' in data:
        raise ValueError('runs must be a nonempty list and cannot be combined with cases')
    validate_retention(data)
    ordered = []
    ids = set()
    for run in runs:
        identifier = require_text(run, 'run_id')
        if identifier in ids or not re.fullmatch(r'[A-Za-z0-9_-]+', identifier):
            raise ValueError('invalid or duplicate run_id: ' + identifier)
        ids.add(identifier)
        started, normalized = normalized_run(run)
        if not isinstance(run.get('cases'), list) or not run['cases']:
            raise ValueError('each run requires cases')
        if not isinstance(run.get('not_covered', []), list):
            raise ValueError('not_covered must be a list')
        ordered.append((started, identifier, normalized))
    ordered.sort(reverse=True)
    rows = [(case, run, True) for _, _, run in ordered for case in run['cases']]
    not_covered = [(item, run, True) for _, _, run in ordered for item in run.get('not_covered', [])]
    latest = ordered[0][2]
    return latest['environment'], latest['time'], latest['run_id'], rows, not_covered


def render(data: dict) -> str:
    environment, time, run_id, cases, not_covered = report_cases(data)
    metadata = {**data, 'environment': environment, 'time': time, 'run_id': run_id}
    values = {k: escaped(require_text(metadata,k)) for k in ('title','environment','time','run_id')}
    if not isinstance(cases,list) or not cases:
        raise ValueError('cases: nonempty list required')
    heading_numbers = count(1)  # Evidence and optional coverage are siblings under 1.2.
    ids=set(); rows=[]; success=0; total=0
    for case, run, multi_run in cases:
        if not isinstance(case, dict):
            raise ValueError('case: object required')
        row={k:require_text(case,k) for k in ('id','title','expected','actual','result')}
        identifier=row['id']
        evidence_id = f'{run["run_id"]}--{identifier}' if multi_run else identifier
        if not re.fullmatch(r'[A-Za-z0-9_-]+',identifier) or evidence_id in ids:
            raise ValueError('invalid or duplicate case id: '+identifier)
        ids.add(evidence_id)
        result=row['result']; reason=case.get('failure_type')
        if result not in ('成功','失败'):
            raise ValueError('result must be 成功 or 失败')
        if not isinstance(reason,str) or (result=='成功' and reason.strip()) or (result=='失败' and not reason.strip()):
            raise ValueError('failure_type must be nonempty only for 失败')
        details=require_evidence(case.get('evidence'), 'evidence', reserved=RESERVED_EVIDENCE_KEYS)
        missing = REQUIRED_CASE_EVIDENCE - details.keys()
        if missing:
            raise ValueError('evidence missing required fields: ' + ', '.join(sorted(missing)))
        total += 1
        success += result == '成功'
        row={k:escaped(v) for k,v in row.items()}
        row.update(reason=escaped(reason),reason_display=escaped(reason) if reason else '—',color='success' if result=='成功' else 'failure',score='',run_attributes='',run_time='',hidden='')
        row['classification'] = ''
        classification = ('category', 'scenario', 'feature')
        if any(key in case for key in classification):
            category, scenario, feature = (escaped(require_text(case, key)) for key in classification)
            row['classification'] = (
                f'<div class="case-tags"><span class="case-category">{category}</span>'
                f'<span class="case-feature">{feature}</span></div>'
                f'<div class="case-scenario">{scenario}</div>')
        if multi_run:
            label = escaped(f'{run["run_id"]} · {run["time"]} · {run["environment"]} · {run["version"]}')
            version = escaped(run["version"])
            row['run_attributes'] = (
                f' data-run="{escaped(run["run_id"])}" data-run-label="{label}" data-run-version="{version}"')
            row['run_time'] = (f'<div class="metadata row-run">{escaped(run["time"])} · '
                               f'{escaped(run["environment"])} · {escaped(run["run_id"])}</div>')
        if case.get('score') is not None:
            score=case['score']
            if isinstance(score,bool) or not isinstance(score,(float,int)) or not math.isfinite(score):
                raise ValueError('score must be a finite number')
            row['score']=f' data-score="{score}"'
        sections={'用例':case['title'],'结果':{'结果':result,'失败原因类型':reason or '—','实际':case['actual']},'完整预期':case['expected'],**details}
        sections['本轮运行'] = {k: run[k] for k in ('run_id','started_at','time',*RUN_TEXT_FIELDS,'participants')}
        if multi_run and 'evidence' in run:
            sections['本轮运行'].update(require_evidence(
                run['evidence'], 'run.evidence', reserved=RUN_BLOCK_KEYS))
        if 'evidence' in data:
            sections['运行信息']=require_evidence(data['evidence'], 'report.evidence')
        blocks=[]
        for key,value in sections.items():
            text=value if isinstance(value,str) else json.dumps(value,ensure_ascii=False,indent=2,allow_nan=False)
            blocks.append(BLOCK.substitute(number=next(heading_numbers), heading=escaped(key),
                                           content=escaped(text)))
        link = ''
        if 'evidence_url' in case:
            href = escaped(evidence_url(case['evidence_url']))
            link = f'<p><a class="evidence-link" href="{href}" target="_blank" rel="noopener noreferrer">打开原始证据</a></p>'
        row['modules'] = module_details(case, evidence_id)
        row['evidence']=EVIDENCE.substitute(id=evidence_id,content=''.join(blocks) + link)
        rows.append(ROW.substitute(row))
    coverage_rows = []
    covered = {(run['run_id'], case['id']) for case, run, _ in cases}
    coverage_ids = set()
    for item, run, multi_run in not_covered:
        if not isinstance(item, dict):
            raise ValueError('not_covered entry: object required')
        if set(item) != {'id', 'reason', 'basis'}:
            raise ValueError('not_covered entry must contain only id, reason and basis')
        identifier, reason, basis = (require_text(item, key) for key in ('id', 'reason', 'basis'))
        key = (run['run_id'], identifier)
        if not re.fullmatch(r'[A-Za-z0-9_-]+', identifier) or key in covered or key in coverage_ids:
            raise ValueError('not_covered id must be unique and outside executed cases: ' + identifier)
        coverage_ids.add(key)
        attrs = f' data-run="{escaped(run["run_id"])}"' if multi_run else ''
        run_time = (f'<div class="metadata row-run">{escaped(run["time"])} · '
                    f'{escaped(run["environment"])} · {escaped(run["run_id"])}</div>') if multi_run else ''
        coverage_rows.append(COVERAGE_ROW.substitute(run_attributes=attrs, id=escaped(identifier),
                                                     run_time=run_time, reason=escaped(reason), basis=escaped(basis)))
    coverage = (COVERAGE_TABLE.substitute(number=next(heading_numbers), rows='\n'.join(coverage_rows))
                if coverage_rows else '')
    multi_run = 'runs' in data
    summary = f'{len(data["runs"])} 轮，{total} 条用例，成功 {success}、失败 {total-success}。' if multi_run else f'{total} 条用例，成功 {success}、失败 {total-success}。'
    metadata_line = f'全部轮次 · {len(data["runs"])} 轮' if multi_run else f'{environment} · {time} · {run_id}'
    values.update(result='成功' if success==total else '失败', summary=summary,
                  rows='\n'.join(rows), coverage=coverage, metadata=escaped(metadata_line))
    acceptance = data.get('acceptance')
    if 'acceptance' in data:
        acceptance = escaped(require_text(data, 'acceptance'))
    values['acceptance'] = f'<p class="acceptance">方案验收判断　{acceptance}</p>' if acceptance else ''
    output=ReportTemplate(DEFAULT_TEMPLATE.read_text()).substitute(values)
    errors=check_html(output,'rendered report',template_mode=False)
    if errors:
        raise ValueError('\n'.join(errors))
    return output

def atomic_write(path: Path, content: str) -> None:
    """Replace one file only after its complete UTF-8 content is on disk."""
    staged = None
    try:
        with tempfile.NamedTemporaryFile('w', encoding='utf-8', dir=path.parent,
                                         prefix=f'.{path.name}.', delete=False) as file:
            staged = Path(file.name)
            file.write(content)
            file.flush()
            os.fsync(file.fileno())
        os.replace(staged, path)
    finally:
        if staged is not None:
            staged.unlink(missing_ok=True)


def load_json(path: Path) -> dict:
    data = json.loads(path.read_text(encoding='utf-8'),
                      parse_constant=lambda value: (_ for _ in ()).throw(
                          ValueError(f'JSON contains {value}')))
    if not isinstance(data, dict):
        raise ValueError(f'{path}: JSON root must be an object')
    return data


def existing_run_ids(path: Path) -> set[str]:
    parsed = ReportParser()
    parsed.feed(path.read_text(encoding='utf-8'))
    parsed.close()
    table = parsed.tables.get(CASE_TABLE_ID)
    if table is None or not table.rows:
        raise ValueError('existing HTML has no readable case rows; inspect it before refresh')
    cases = [row for row in table.sequence if row['kind'] == 'case']
    run_ids = [row['attrs'].get('data-run') for row in cases]
    if any(run_ids) and not all(run_ids):
        raise ValueError('existing HTML has mixed run identifiers; inspect it before refresh')
    if run_ids and all(run_ids):
        return set(run_ids)
    identifier = parsed.metadata_attributes.get('data-run-id')
    if not identifier:
        raise ValueError('existing HTML has no readable run identifier; inspect it before refresh')
    return {identifier}


def source_run_ids(source: dict) -> set[str]:
    if 'runs' in source:
        return {require_text(run, 'run_id') for run in source['runs']}
    return {require_text(source, 'run_id')}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--input', type=Path, required=True,
                        help='Canonical report JSON; retain it when updating the HTML')
    parser.add_argument('--output', type=Path, required=True, help='Published HTML path')
    parser.add_argument('--append-run', type=Path,
                        help='One new run JSON to append to --input and the existing HTML')
    decision = parser.add_mutually_exclusive_group()
    decision.add_argument('--acceptance', help='Updated report-level assessment for --append-run')
    decision.add_argument('--clear-acceptance', action='store_true',
                          help='Clear the previous assessment (default for --append-run)')
    parser.add_argument('--refresh', action='store_true',
                        help='Explicitly regenerate an existing HTML from the canonical JSON')
    parser.add_argument('--remove-run-id', action='append', default=[], metavar='RUN_ID',
                        help='With --refresh, identify each user-approved historical run removal')
    parser.add_argument('--retention-decision', metavar='USER_APPROVED_DECISION',
                        help='For every append beyond 10 runs, record the confirmed history-retention decision')
    args = parser.parse_args()
    if args.input.resolve() == args.output.resolve() or args.append_run and args.append_run.resolve() in (
            args.input.resolve(), args.output.resolve()):
        parser.error('input, output and appended run must use different files')
    if args.append_run and args.refresh:
        parser.error('--append-run and --refresh are separate operations')
    if (args.acceptance is not None or args.clear_acceptance) and not args.append_run:
        parser.error('--acceptance and --clear-acceptance require --append-run')
    if args.acceptance is not None and not args.acceptance.strip():
        parser.error('--acceptance requires nonempty text')
    if args.remove_run_id and not args.refresh:
        parser.error('--remove-run-id requires --refresh')
    if args.retention_decision and not args.append_run:
        parser.error('--retention-decision requires --append-run')

    source = load_json(args.input)
    if args.append_run:
        if not isinstance(source.get('runs'), list):
            raise ValueError('append requires a canonical JSON source with runs[]')
        if not args.output.exists():
            raise FileNotFoundError('append requires the existing HTML report')
        expected_old_html = render(source)
        if args.output.read_text(encoding='utf-8') != expected_old_html:
            raise ValueError('existing HTML differs from canonical JSON; inspect it before --refresh')
        new_run = load_json(args.append_run)
        next_source = {**source, 'runs': [*source['runs'], new_run]}
        # The assessment covers the complete evidence set before the append.
        if args.acceptance is None:
            next_source.pop('acceptance', None)
        else:
            next_source['acceptance'] = args.acceptance
        if len(next_source['runs']) > 10:
            if not args.retention_decision or not args.retention_decision.strip():
                raise ValueError('超过 10 轮须先确认历史保留方式，并用 --retention-decision 记录本次决定')
            next_source['retention_decision'] = args.retention_decision.strip()
        updated_html = render(next_source)
        updated_json = json.dumps(next_source, ensure_ascii=False, indent=2, allow_nan=False) + '\n'
        # JSON is authoritative. If the HTML replacement is interrupted, --refresh
        # regenerates it from the complete source on the next invocation.
        atomic_write(args.input, updated_json)
        atomic_write(args.output, updated_html)
    else:
        output = render(source)
        if args.output.exists() and not args.refresh:
            raise FileExistsError('Report exists; use --append-run or explicit --refresh: ' + str(args.output))
        if args.output.exists():
            missing_ids = existing_run_ids(args.output) - source_run_ids(source)
            if missing_ids != set(args.remove_run_id):
                raise ValueError('historical run IDs differ from approved removal list: '
                                 + ', '.join(sorted(missing_ids)))
        elif args.remove_run_id:
            raise ValueError('--remove-run-id requires an existing HTML report')
        atomic_write(args.output, output)
    print(args.output)
if __name__=='__main__':main()
