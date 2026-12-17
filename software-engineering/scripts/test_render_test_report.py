"""Report renderer contract, including persistent multi-run updates."""

import copy
import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import unittest

from render_test_report import ReportTemplate, render


SAMPLE = {
    'title': '查询测试报告', 'environment': '本地真实服务',
    'started_at': '2026-12-09T09:00:00+08:00', 'run_id': 'RUN-01',
    'version': 'query-service@a1b2c3', 'test_mode': '真实服务回归',
    'participants': {'真实服务': 'query-service', 'Mock': '无'},
    'data_premise': '隔离测试记录 id=1', 'execution_entry': 'pytest tests/test_query.py::test_one',
    'cases': [{
        'id': 'C1', 'title': '查询', 'expected': '返回一项', 'actual': '返回一项',
        'module_expectations': [
            {'module': '查询接口', 'expected': '按编号返回记录', 'check': 'body.id=1'}],
        'result': '成功', 'failure_type': '',
        'evidence': {'输入': {'id': 1}, '响应': {'count': 1},
                     '断言': 'status=200 且 count=1', '定位依据': 'trace_id=q-001'},
    }],
}
SCRIPT = Path(__file__).with_name('render_test_report.py')


def run(identifier: str, started_at: str, *, success: bool = True) -> dict:
    item = copy.deepcopy(SAMPLE)
    item.pop('title')
    item['run_id'] = identifier
    item['started_at'] = started_at
    if not success:
        item['cases'][0].update(result='失败', failure_type='依赖异常', actual='依赖不可达')
    return item


class RendererTests(unittest.TestCase):
    def test_stable_escaped_and_computed_summary(self):
        data = copy.deepcopy(SAMPLE)
        data['cases'][0]['evidence']['原话'] = '</pre><script>alert(1)</script>'
        output = render(data)
        self.assertEqual(output, render(data))
        self.assertIn('&lt;script&gt;', output)
        self.assertNotIn('<script>alert', output)
        self.assertIn('1 条用例，成功 1、失败 0', output)
        self.assertNotIn('data-score="', output)

    def test_static_numbering_spans_runs_cases_extra_evidence_and_coverage(self):
        first = run('R1', '2026-12-08T08:00:00Z')
        second = run('R2', '2026-12-09T08:00:00Z')
        second['cases'][0]['evidence']['附加说明'] = '1.2.3 原始编号不得改写'
        second['not_covered'] = [{'id': 'C2', 'reason': '另行验收', 'basis': '测试计划'}]
        report = {'title': 'v1.2.3 查询', 'runs': [first, second]}
        original = copy.deepcopy(report)
        output = render(report)
        self.assertEqual(original, report)
        self.assertIn('<title>v1.2.3 查询</title>', output)
        self.assertIn('<h1>1 v1.2.3 查询</h1>', output)
        self.assertIn('<h2>1.1 结论</h2>', output)
        self.assertIn('<h2>1.2 用例结果</h2>', output)
        self.assertIn('<pre>1.2.3 原始编号不得改写</pre>', output)
        self.assertEqual(re.findall(r'<h3>(\S+) ', output), [f'1.2.{i}' for i in range(1, 19)])
        self.assertIn('<h3>1.2.18 范围外未覆盖</h3>', output)
        self.assertEqual(output, render(report))

    def test_numbered_input_labels_cannot_create_duplicate_heading_prefixes(self):
        for field in ('title', 'evidence'):
            source = copy.deepcopy(SAMPLE)
            if field == 'title':
                source['title'] = '1 查询测试报告'
            else:
                source['cases'][0]['evidence']['1.2.8 附加说明'] = '原始证据'
            with self.subTest(field=field), self.assertRaisesRegex(ValueError, '标题'):
                render(source)

    def test_result_reason_score_and_required_fields(self):
        for mutate in (
            lambda data: data.pop('started_at'),
            lambda data: data.pop('version'),
            lambda data: data.pop('test_mode'),
            lambda data: data.pop('participants'),
            lambda data: data.pop('data_premise'),
            lambda data: data.pop('execution_entry'),
            lambda data: data['cases'].append(data['cases'][0]),
            lambda data: data['cases'][0].update(result='阻塞'),
            lambda data: data['cases'][0].update(result='失败'),
            lambda data: data['cases'][0].update(failure_type='依赖异常'),
            lambda data: data['cases'][0].update(evidence={}),
            lambda data: data['cases'][0].update(evidence={'输入': ''}),
            lambda data: data['cases'][0].update(evidence={'响应': None}),
            lambda data: data['cases'][0]['evidence'].pop('断言'),
            lambda data: data['cases'][0]['evidence'].pop('响应'),
            lambda data: data['cases'][0]['evidence'].pop('定位依据'),
            lambda data: data['cases'][0].update(evidence={'结果': '伪造结论'}),
            lambda data: data['cases'][0].update(evidence={'输入': {'id': None}}),
            lambda data: data['cases'][0].update(score=float('nan')),
        ):
            data = copy.deepcopy(SAMPLE)
            mutate(data)
            with self.subTest(data=data), self.assertRaises(ValueError):
                render(data)
        data = copy.deepcopy(SAMPLE)
        data['cases'][0]['score'] = 0
        self.assertIn('data-score="0"', render(data))
        data['cases'][0].update(result='失败', failure_type='未执行', actual='未执行：设备未就绪')
        self.assertIn('成功 0、失败 1', render(data))

    def test_evidence_is_inline_and_collapsed_without_scripts(self):
        output = render(SAMPLE)
        self.assertIn('<tr class="evidence-row"><td colspan="5"><details id="m-C1">', output)
        self.assertIn('<summary>查看证据</summary>', output)
        self.assertNotIn('<details id="e-C1" open>', output)
        self.assertNotIn('<dialog', output)

    def test_modules_are_structured_unique_and_escaped(self):
        data = copy.deepcopy(SAMPLE)
        case = data['cases'][0]
        first = case['module_expectations'][0]
        second = dict(module='存储', expected='按条件 < 2 查询', check='</td><script>x</script>')
        case['module_expectations'].append(second)
        result = render(data)
        self.assertLess(result.index('<summary>分模块预期'), result.index('<summary>查看证据'))
        self.assertIn('&lt;/td&gt;&lt;script&gt;x&lt;/script&gt;', result)
        self.assertIn('按条件 &lt; 2 查询', result)
        self.assertIn('1 条用例，成功 1、失败 0', result)
        del case['module_expectations']
        with self.assertRaisesRegex(ValueError, 'module_expectations'):
            render(data)
        for items in ([], '平铺文字', [None], [first, dict(first, module=' 查询接口 ')],
                      [dict(first, check=' ')], [dict(first, expected=[])], [dict(first, actual='通过')],
                      [{'module': '查询接口', 'expected': '按条件查'}]):
            case['module_expectations'] = items
            with self.subTest(items=items), self.assertRaises(ValueError):
                render(data)

    def test_multi_run_static_content_covers_full_history(self):
        earlier = run('earlier', '2026-12-08T20:00:00+08:00', success=False)
        later = run('later', '2026-12-08T12:01:00Z')
        earlier['version'] = 'query-service@old'
        later['version'] = 'query-service@new'
        output = render({'title': '多轮查询', 'runs': [earlier, later]})
        self.assertLess(output.index('data-run="later"'), output.index('data-run="earlier"'))
        self.assertIn('id="m-earlier--C1"', output)
        self.assertIn('id="m-later--C1"', output)
        self.assertIn('id="e-earlier--C1"', output)
        self.assertIn('id="e-later--C1"', output)
        self.assertIn('data-run-label="later · 2026-12-08 12:01:00+00:00', output)
        self.assertIn('data-run="later" data-run-label="later · 2026-12-08 12:01:00+00:00 · 本地真实服务 · query-service@new" data-run-version="query-service@new"', output)
        self.assertIn('data-run="earlier" data-run-label="earlier · 2026-12-08 20:00:00+08:00 · 本地真实服务 · query-service@old" data-run-version="query-service@old"', output)
        self.assertIn('id="report-verdict">失败</strong>', output)
        self.assertIn('2 轮，2 条用例，成功 1、失败 1。', output)
        self.assertIn('全部轮次 · 2 轮', output)
        self.assertNotRegex(output, r'<tr[^>]*data-run="(?:earlier|later)"[^>]* hidden>')
        self.assertNotIn('<tr class="evidence-row" hidden>', output)
        self.assertIn('2026-12-08 12:01:00+00:00', output)
        same_version = run('same-version', '2026-12-08T11:00:00Z')
        same_version['version'] = later['version']
        repeated = render({'title': '同版本多轮', 'runs': [later, same_version]})
        self.assertEqual(repeated.count('data-run-version="query-service@new"'), 2)
        self.assertIn('data-run="later"', repeated)
        self.assertIn('data-run="same-version"', repeated)
        with self.assertRaises(ValueError):
            render({'title': '重复轮次', 'runs': [earlier, earlier]})
        with self.assertRaises(ValueError):
            render({'title': '缺时区', 'runs': [dict(earlier, started_at='2026-12-08T20:00:00')]})
        with self.assertRaises(ValueError):
            render({'title': '伪造轮次', 'runs': [dict(earlier, evidence={'run_id': 'other'})]})

    def test_time_is_derived_and_legacy_time_must_match_exact_instant(self):
        source = copy.deepcopy(SAMPLE)
        source['time'] = '2026-12-09 01:00:00+00:00'
        self.assertIn('data-time="2026-12-09 09:00:00+08:00"', render(source))
        source['time'] = '2026-12-09 09:00:01+08:00'
        with self.assertRaisesRegex(ValueError, 'same instant'):
            render(source)

    def test_out_of_scope_is_separate_from_executed_verdict_and_count(self):
        source = copy.deepcopy(SAMPLE)
        source['not_covered'] = [{'id': 'C2', 'reason': '本轮不含迁移验证',
                                  'basis': '方案范围第 2 节'}]
        output = render(source)
        self.assertIn('id="out-of-scope"', output)
        self.assertIn('范围外未覆盖', output)
        self.assertIn('1 条用例，成功 1、失败 0', output)
        self.assertNotIn('2 条用例', output)
        source['not_covered'][0]['id'] = 'C1'
        with self.assertRaisesRegex(ValueError, 'outside executed cases'):
            render(source)
        source['not_covered'][0].update(id='C2', result='成功')
        with self.assertRaisesRegex(ValueError, 'only id, reason and basis'):
            render(source)
        history = run('R2', '2026-12-10T09:00:00+08:00')
        history['not_covered'] = [{'id': 'C2', 'reason': '本轮范围外', 'basis': '方案第 2 节'}]
        output = render({'title': '多轮范围', 'runs': [history]})
        self.assertIn('data-run="R2"', output)
        self.assertIn('2026-12-10 09:00:00+08:00 · 本地真实服务 · R2', output)

    def test_raw_evidence_link_uses_https_and_escaped_attribute(self):
        source = copy.deepcopy(SAMPLE)
        source['cases'][0]['evidence_url'] = 'https://evidence.example/log?q=%22%3E'
        output = render(source)
        self.assertIn('rel="noopener noreferrer"', output)
        self.assertIn('href="https://evidence.example/log?q=%22%3E"', output)
        for value in ('javascript:alert(1)', 'http://evidence.example/log',
                      'https://user:password@evidence.example/log'):
            source['cases'][0]['evidence_url'] = value
            with self.subTest(value=value), self.assertRaises(ValueError):
                render(source)

    def test_eleventh_run_requires_a_fresh_retention_decision_before_write(self):
        first_ten = [run(f'R{i:02}', f'2026-12-{i:02}T09:00:00+08:00') for i in range(1, 11)]
        new_run = run('R11', '2026-12-11T09:00:00+08:00')
        with self.assertRaisesRegex(ValueError, 'retention_decision'):
            render({'title': '多轮查询', 'runs': first_ten + [new_run]})
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source, output, appended = root / 'report.json', root / 'report.html', root / 'run.json'
            source.write_text(json.dumps({'title': '多轮查询', 'runs': first_ten}, ensure_ascii=False), encoding='utf-8')
            appended.write_text(json.dumps(new_run, ensure_ascii=False), encoding='utf-8')
            command = [sys.executable, str(SCRIPT), '--input', str(source), '--output', str(output)]
            self.assertEqual(subprocess.run(command, capture_output=True).returncode, 0)
            before = (source.read_text(encoding='utf-8'), output.read_text(encoding='utf-8'))
            self.assertNotEqual(subprocess.run(command + ['--append-run', str(appended)], capture_output=True).returncode, 0)
            self.assertEqual((source.read_text(encoding='utf-8'), output.read_text(encoding='utf-8')), before)
            command += ['--append-run', str(appended), '--retention-decision', '用户确认保留全部 11 轮，记录在方案评审']
            self.assertEqual(subprocess.run(command, capture_output=True).returncode, 0)
            updated = json.loads(source.read_text(encoding='utf-8'))
            self.assertEqual(len(updated['runs']), 11)
            self.assertIn('保留全部 11 轮', updated['retention_decision'])
            appended.write_text(json.dumps(run('R12', '2026-12-12T09:00:00+08:00'), ensure_ascii=False), encoding='utf-8')
            before_second_append = (source.read_text(encoding='utf-8'), output.read_text(encoding='utf-8'))
            rejected = subprocess.run(command[:6] + ['--append-run', str(appended)], capture_output=True)
            self.assertNotEqual(rejected.returncode, 0)
            self.assertIn('retention-decision', rejected.stderr.decode())
            self.assertEqual((source.read_text(encoding='utf-8'), output.read_text(encoding='utf-8')), before_second_append)

    def test_append_replaces_or_clears_report_assessment_after_checking_old_html(self):
        first = run('R1', '2026-12-08T08:00:00Z')
        second = run('R2', '2026-12-09T08:00:00Z', success=False)
        third = run('R3', '2026-12-10T08:00:00Z')
        second['version'], third['version'] = 'v2', 'v3'
        second['cases'][0]['actual'] = 'GET /items\r\nHTTP 503\n{"error":"A  B"}'
        old = '当前版本全部成功，验收完成。'
        updated = 'v2 失败，v3 已复测通过，仍待确认 <联调>。'
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source, output, added = root / 'report.json', root / 'report.html', root / 'run.json'
            source.write_text(json.dumps({'title': '查询', 'runs': [first], 'acceptance': old}), encoding='utf-8')
            initial = [sys.executable, '-B', str(SCRIPT), '--input', str(source), '--output', str(output)]
            append = initial + ['--append-run', str(added)]
            subprocess.run(initial, capture_output=True, check=True)
            original = output.read_text(encoding='utf-8')
            self.assertIn(old, original)
            added.write_text(json.dumps(second), encoding='utf-8')
            output.write_text(original.replace(old, '手工修改'), encoding='utf-8')
            before = (source.read_bytes(), output.read_bytes())
            rejected = subprocess.run(append + ['--acceptance', updated], capture_output=True)
            self.assertIn('existing HTML differs', rejected.stderr.decode())
            self.assertEqual(before, (source.read_bytes(), output.read_bytes()))
            output.write_text(original, encoding='utf-8')
            subprocess.run(append, capture_output=True, check=True)
            self.assertNotIn('acceptance', json.loads(source.read_text(encoding='utf-8')))
            report = output.read_text(encoding='utf-8')
            self.assertNotIn(old, report)
            self.assertIn('成功 1、失败 1。', report)
            added.write_text(json.dumps(third), encoding='utf-8')
            before = (source.read_bytes(), output.read_bytes())
            for args in (['--acceptance', ' '], ['--acceptance', updated, '--clear-acceptance']):
                self.assertNotEqual(subprocess.run(append + args, capture_output=True).returncode, 0)
                self.assertEqual(before, (source.read_bytes(), output.read_bytes()))
            subprocess.run(append + ['--acceptance', updated], capture_output=True, check=True)
            data = json.loads(source.read_text(encoding='utf-8'))
            self.assertEqual(data['runs'], [first, second, third])
            self.assertEqual(data['acceptance'], updated)
            report = output.read_text(encoding='utf-8')
            self.assertEqual(report, render(data))
            self.assertIn('方案验收判断', report)
            self.assertIn('&lt;联调&gt;', report)
            self.assertIn('成功 2、失败 1。', report)
            added.write_text(json.dumps(run('R4', '2026-12-11T08:00:00Z')), encoding='utf-8')
            subprocess.run(append + ['--clear-acceptance'], capture_output=True, check=True)
            self.assertNotIn('acceptance', json.loads(source.read_text(encoding='utf-8')))
            self.assertNotIn('方案验收判断', output.read_text(encoding='utf-8'))

    def test_append_rejects_duplicates_and_detects_stale_html(self):
        earlier = run('earlier', '2026-12-08T20:00:00+08:00')
        later = run('later', '2026-12-08T12:01:00Z', success=False)
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / 'report.json'
            output = root / 'report.html'
            added = root / 'new-run.json'
            source.write_text(json.dumps({'title': '多轮查询', 'runs': [earlier]}, ensure_ascii=False), encoding='utf-8')
            added.write_text(json.dumps(later, ensure_ascii=False), encoding='utf-8')
            command = [sys.executable, str(SCRIPT), '--input', str(source), '--output', str(output)]
            self.assertEqual(subprocess.run(command, capture_output=True).returncode, 0)
            first_html = output.read_text(encoding='utf-8')
            self.assertEqual(subprocess.run(command + ['--append-run', str(added)], capture_output=True).returncode, 0)
            self.assertEqual(len(json.loads(source.read_text(encoding='utf-8'))['runs']), 2)
            self.assertIn('2 轮，2 条用例，成功 1、失败 1。', output.read_text(encoding='utf-8'))
            after_append = output.read_text(encoding='utf-8')
            self.assertNotEqual(first_html, after_append)
            self.assertNotEqual(subprocess.run(command + ['--append-run', str(added)], capture_output=True).returncode, 0)
            self.assertEqual(output.read_text(encoding='utf-8'), after_append)
            self.assertEqual(len(json.loads(source.read_text(encoding='utf-8'))['runs']), 2)
            output.write_text(after_append.replace('多轮查询', '修改标题', 1), encoding='utf-8')
            self.assertNotEqual(subprocess.run(command + ['--append-run', str(added)], capture_output=True).returncode, 0)
            self.assertEqual(len(json.loads(source.read_text(encoding='utf-8'))['runs']), 2)
            self.assertEqual(subprocess.run(command + ['--refresh'], capture_output=True).returncode, 0)
            self.assertEqual(output.read_text(encoding='utf-8'), after_append)

            source.write_text(json.dumps({'title': '多轮查询', 'runs': [later]}, ensure_ascii=False), encoding='utf-8')
            self.assertNotEqual(subprocess.run(command + ['--refresh'], capture_output=True).returncode, 0)
            self.assertEqual(output.read_text(encoding='utf-8'), after_append)
            self.assertEqual(subprocess.run(command + ['--refresh', '--remove-run-id', 'earlier'],
                                            capture_output=True).returncode, 0)
            self.assertNotIn('data-run="earlier"', output.read_text(encoding='utf-8'))

    def test_refresh_recovers_source_written_before_html(self):
        earlier = run('earlier', '2026-12-08T20:00:00+08:00')
        later = run('later', '2026-12-09T20:00:00+08:00')
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source, output = root / 'report.json', root / 'report.html'
            source.write_text(json.dumps({'title': '多轮查询', 'runs': [earlier]}, ensure_ascii=False), encoding='utf-8')
            command = [sys.executable, str(SCRIPT), '--input', str(source), '--output', str(output)]
            self.assertEqual(subprocess.run(command, capture_output=True).returncode, 0)
            source.write_text(json.dumps({'title': '多轮查询', 'runs': [earlier, later]}, ensure_ascii=False), encoding='utf-8')
            self.assertEqual(subprocess.run(command + ['--refresh'], capture_output=True).returncode, 0)
            self.assertIn('2 轮，2 条用例', output.read_text(encoding='utf-8'))

    def test_template_requires_values(self):
        with self.assertRaises(KeyError):
            ReportTemplate('@@required').substitute({})


if __name__ == '__main__':
    unittest.main()
