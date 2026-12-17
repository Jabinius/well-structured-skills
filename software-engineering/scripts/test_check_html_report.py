"""Static checks for the generated HTML report and its approved controls."""

import copy
import unittest

from check_html_report import DEFAULT_TEMPLATE, ReportParser, check_html, detail_metrics
from render_test_report import render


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
        'evidence': {'输入': 'GET /items', '响应': {'count': 1},
                     '断言': 'status=200 且 count=1', '定位依据': 'trace_id=q-001'},
    }],
}


def document() -> str:
    return render(copy.deepcopy(SAMPLE))


class HtmlReportChecks(unittest.TestCase):
    def errors(self, content: str) -> list[str]:
        return check_html(content, 'sample', template_mode=False)

    def test_template_and_finished_report_pass(self):
        self.assertEqual(check_html(DEFAULT_TEMPLATE.read_text(encoding='utf-8'),
                                    'template', template_mode=True), [])
        self.assertEqual(self.errors(document()), [])

    def test_rejects_missing_repeated_skipped_or_extra_heading_numbers(self):
        base = document()
        for old, new in (
            ('<h1>1 查询', '<h1>查询'),
            ('<h1>1 查询', '<h1>1 1 查询'),
            ('<h2>1.1 结论', '<h2>1.2 结论'),
            ('<h2>1.2 用例结果', '<h2>1.2 1.2 用例结果'),
            ('<h3>1.2.1 用例', '<h3>1.2.2 用例'),
            ('<h3>1.2.4 输入', '<h3>输入'),
            ('<h3>1.2.6 断言', '<h3>1.2.6 1.2.6 断言'),
            ('</main>', '<h2>1.3 其他</h2></main>'),
            ('</main>', '<h4>1.2.8.1 其他</h4></main>'),
        ):
            with self.subTest(replacement=new):
                self.assertIn(old, base)
                self.assertTrue(any('标题' in e for e in self.errors(base.replace(old, new, 1))))

    def test_counts_each_evidence_bundle_and_run_once_including_collapsed_rows(self):
        case = SAMPLE['cases'][0]
        source = copy.deepcopy(SAMPLE)
        source['cases'].append(dict(case, id='C2'))
        source.update(acceptance='两项均完成。', not_covered=[
            {'id': 'C3', 'reason': '不在本轮范围', 'basis': '方案第 2 节'}])
        parser = ReportParser()
        parser.feed(render(source))
        parser.close()
        # Five rows, two evidence bundles, one run and two conclusion paragraphs.
        self.assertEqual((5, 10), detail_metrics(parser))
        self.assertEqual(['范围外未覆盖'], parser.results_subheadings)
        self.assertEqual(['用例', '结果', '完整预期', '输入', '响应', '断言', '定位依据', '本轮运行'],
                         parser.tables['case-results'].sequence[1]['headings'])

    def test_ratio_includes_boundary_and_rejects_table_heavy_reports(self):
        source = copy.deepcopy(SAMPLE)
        source['not_covered'] = [
            {'id': f'N{i}', 'reason': f'场景 {i} 未纳入', 'basis': f'计划第 {i} 项'}
            for i in range(10)]
        # Case, module and ten exclusions. Summary, one run and one evidence bundle.
        self.assertEqual([], self.errors(render(source)))  # 12/15 = 80%
        source['not_covered'].append({'id': 'N10', 'reason': '范围外', 'basis': '计划变更'})
        with self.assertRaisesRegex(ValueError, '图表与列表 13/16'):
            render(source)

    def test_observations_keep_line_breaks_spacing_and_escaped_values(self):
        sample = copy.deepcopy(SAMPLE)
        actual = '09:00 GET /items\r\n09:01 HTTP 200\n\t{"value":"A  B & <x>"}\n09:02 GET /items'
        sample['cases'][0].update(actual=actual, result='失败', failure_type='请求  重复')
        report = render(sample)
        self.assertIn('A  B &amp; &lt;x&gt;', report)
        self.assertIn('td[data-label="实际"]', report)
        parser = ReportParser()
        parser.feed(report)
        parser.close()
        self.assertEqual(parser.tables['case-results'].rows[0][2], actual)
        self.assertEqual(self.errors(report), [])
        for original, replacement, field in (
            ('A  B', 'A B', '实际'),
            ('09:01 HTTP 200\n', '09:01 HTTP 200 ', '实际'),
            ('请求  重复</td>', '请求 重复</td>', '失败原因类型'),
        ):
            with self.subTest(original=original):
                errors = self.errors(report.replace(original, replacement, 1))
                self.assertTrue(any(f'C1 的“{field}”' in msg for msg in errors))
                self.assertFalse(any('运行版本' in msg for msg in errors))
        # Change only the JSON evidence, leaving the displayed record untouched.
        head, evidence = report.split('<h3>1.2.2 结果</h3>', 1)
        changed = head + '<h3>1.2.2 结果</h3>' + evidence.replace('A  B', 'A B', 1)
        self.assertTrue(any('C1 的“实际”' in msg for msg in self.errors(changed)))
        broken = report.replace('<h3>1.2.2 结果</h3><pre>{', '<h3>1.2.2 结果</h3><pre>[', 1)
        self.assertTrue(any('结果证据' in msg for msg in self.errors(broken)))

    def test_required_title_metadata_conclusion_and_sections(self):
        base = document()
        changes = (
            ('<h1>1 查询测试报告</h1>', '', '主标题'),
            ('<title>查询测试报告</title>', '<title>其他报告</title>', 'title'),
            ('data-run-id="RUN-01"', 'data-run-id=""', '元信息'),
            ('id="report-verdict">成功', 'id="report-verdict">', '结论'),
            ('id="report-summary">1 条用例，成功 1、失败 0。',
             'id="report-summary">', '结论'),
            ('<h2>1.2 用例结果</h2>', '<h2>1.2 其他结果</h2>', '标题'),
            ('</section>\n\n</main>', '</section><section id="extra"></section>\n\n</main>', '章节'),
        )
        for original, replacement, expected in changes:
            with self.subTest(expected=expected):
                self.assertIn(original, base)
                self.assertTrue(any(expected in error for error in self.errors(
                    base.replace(original, replacement, 1))))

    def test_case_requires_adjacent_visible_collapsed_evidence(self):
        base = document()
        for original, replacement, expected in (
            ('<tr class="evidence-row"', '<tr class="removed-row"', '原位证据'),
            ('<td colspan="5"><details', '<td colspan="3"><details', '全部列'),
            ('<summary>查看证据</summary>', '<summary>其他</summary>', '原位证据'),
            ('<details id="e-C1">', '<details id="e-C1" open>', '原位证据'),
            ('<tr data-result="成功"', '<tr hidden data-result="成功"', '静态 HTML'),
        ):
            with self.subTest(expected=expected):
                self.assertIn(original, base)
                self.assertTrue(any(expected in error for error in self.errors(
                    base.replace(original, replacement, 1))))

    def test_module_table_is_required_for_every_case(self):
        base = document()
        for token, replacement in (
            ('<details id="m-C1">', '<details id="m-C1" open>'),
            ('<summary>分模块预期</summary>', '<summary>说明</summary>'),
            ('<th scope="col">模块</th>', '<th scope="col">其他</th>'),
            ('body.id=1', ' '),
            ('</table></details>', '</table></details><details><summary>分模块预期</summary></details>'),
        ):
            self.assertIn(token, base)
            self.assertTrue(self.errors(base.replace(token, replacement, 1)))
        start = base.index('<table class="module-expectations"')
        end = base.index('</table>', start) + len('</table>')
        self.assertTrue(self.errors(base[:start] + '查询接口按编号返回记录' + base[end:]))

    def test_counts_and_filter_attributes_match_rows(self):
        base = document()
        for original, replacement, expected in (
            ('成功 1、失败 0', '成功 0、失败 1', '统计'),
            ('id="report-verdict">成功', 'id="report-verdict">失败', '判定'),
            ('data-result="成功"', 'data-result="失败"', '筛选属性'),
        ):
            with self.subTest(expected=expected):
                self.assertTrue(any(expected in error for error in self.errors(
                    base.replace(original, replacement, 1))))

    def test_approved_script_and_self_contained_resources(self):
        base = document()
        changed = base.replace('const body=document.querySelector',
                               'fetch("https://example.test/private");const body=document.querySelector', 1)
        self.assertTrue(any('已审查' in error for error in self.errors(changed)))
        changed = base.replace('table{border-collapse:collapse', 'table{display:none;border-collapse:collapse', 1)
        self.assertTrue(any('样式必须与已审查' in error for error in self.errors(changed)))
        for markup in ('<script src="https://example.test/report.js"></script>',
                       '<link rel="stylesheet" href="https://example.test/report.css">',
                       '<img src="./chart.png">',
                       '<style>@import "https://example.test/report.css";</style>'):
            with self.subTest(markup=markup):
                self.assertTrue(self.errors(base.replace('</head>', markup + '</head>', 1)))

    def test_placeholder_empty_cell_and_broken_anchor(self):
        base = document()
        for original, replacement, expected in (
            ('返回一项', '{{实际}}', '占位符'),
            ('<td data-label="结果" class="success">成功</td>',
             '<td data-label="结果" class="success"></td>', '空单元格'),
            ('<details id="e-C1">', '<details id="e-C1"><a href="#missing">跳转</a>', '锚点'),
        ):
            with self.subTest(expected=expected):
                self.assertTrue(any(expected in error for error in self.errors(
                    base.replace(original, replacement, 1))))

    def test_required_evidence_and_derived_time_survive_html_editing(self):
        base = document()
        changes = (
            ('<h3>1.2.6 断言</h3>', '<h3>1.2.6 其他说明</h3>', '原位证据缺少'),
            ('<h3>1.2.7 定位依据</h3>', '', '原位证据缺少'),
            ('&quot;version&quot;: &quot;query-service@a1b2c3&quot;', '&quot;version&quot;: &quot;&quot;', '运行版本'),
            ('&quot;time&quot;: &quot;2026-12-09 09:00:00+08:00&quot;',
             '&quot;time&quot;: &quot;2020-01-01 00:00:00+08:00&quot;', '运行版本'),
        )
        for original, replacement, expected in changes:
            with self.subTest(original=original):
                self.assertIn(original, base)
                self.assertTrue(any(expected in error for error in self.errors(
                    base.replace(original, replacement, 1))))

    def test_out_of_scope_table_is_separate_and_checked(self):
        source = copy.deepcopy(SAMPLE)
        source['not_covered'] = [{'id': 'C2', 'reason': '场景在范围外', 'basis': '方案第 2 节'}]
        base = render(source)
        self.assertEqual(self.errors(base), [])
        self.assertIn('1 条用例，成功 1、失败 0', base)
        changed = base.replace('<th>未覆盖原因与依据</th>', '<th>结果</th>', 1)
        self.assertTrue(any('范围外未覆盖' in error or 'out-of-scope' in error for error in self.errors(changed)))
        changed = base.replace('<h3>1.2.9 范围外未覆盖</h3>', '', 1)
        self.assertTrue(any('范围外未覆盖标题' in error for error in self.errors(changed)))

    def test_external_evidence_link_requires_safe_target(self):
        source = copy.deepcopy(SAMPLE)
        source['cases'][0]['evidence_url'] = 'https://example.test/evidence/1'
        base = render(source)
        self.assertEqual(self.errors(base), [])
        for original, replacement in (
            ('href="https://example.test/evidence/1"', 'href="javascript:alert(1)"'),
            ('rel="noopener noreferrer"', 'rel="noopener"'),
        ):
            with self.subTest(replacement=replacement):
                self.assertTrue(self.errors(base.replace(original, replacement, 1)))


if __name__ == '__main__':
    unittest.main()
