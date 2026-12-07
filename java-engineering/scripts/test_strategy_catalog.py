import unittest
from check_templates import check_strategy_catalog, check_document

GOOD='''# 目录
## 资源类型范围
## 选择模型
## 策略分类
## 适用范围
## 默认策略
### 分派规则
| 分派对象 | 调用入口 | 判别字段与条件 | 完整策略实现 | 状态 |
| --- | --- | --- | --- | --- |
| 类别 A | 查询 API | category_a | CategoryADefaultStrategy | 已实现 |
### 类别默认策略
#### 类别 | 数据查询 - data_query
**分派条件**：能力及寻址条件。
**输入与规则**：合格集合。
**无匹配与失败**：无目标。
**实现与验证**：现有测试。
### 用途默认策略
#### 用途 | 摘要输出 - summary_output
**分派条件**：用途。
**输入与规则**：合格输入。
**无匹配与失败**：无目标。
**实现与验证**：现有测试。
## 策略组合示例
### 调用方场景
| 场景 | 识别方 | 传入的请求 | 分派依据 | 接入状态 |
| --- | --- | --- | --- | --- |
| 通知 | 调用方 | 目标与参数 | 地址或能力 | 已接入 |
### 组合与边界
'''
class StructureTests(unittest.TestCase):
    def test_accepts_normalized_catalog(self):
        self.assertEqual([],check_strategy_catalog(GOOD))
    def test_rejects_business_scene_as_default_peer(self):
        bad=GOOD.replace('### 用途默认策略','### 场景 | 已知类别\n### 用途默认策略')
        self.assertTrue(any('直接子章' in e for e in check_strategy_catalog(bad)))
    def test_rejects_missing_dispatch_discriminator(self):
        self.assertTrue(any('固定字段' in e for e in check_strategy_catalog(GOOD.replace('判别字段与条件','条件'))))
    def test_rejects_inconsistent_parallel_title(self):
        self.assertTrue(any('并列标题' in e for e in check_strategy_catalog(GOOD.replace('类别 | 数据查询 - data_query','查询任务'))))
    def test_rejects_missing_failure_definition(self):
        self.assertTrue(any('按顺序' in e for e in check_strategy_catalog(GOOD.replace('**无匹配与失败**','**结果**',1))))
    def test_rejects_unidentified_caller(self):
        self.assertTrue(any('识别方' in e for e in check_strategy_catalog(GOOD.replace('识别方','说明'))))
    def test_ignores_headings_in_code_example(self):
        sample=GOOD.replace('## 默认策略','```text\n### 业务场景 | 非章节\n```\n## 默认策略')
        self.assertEqual([],check_strategy_catalog(sample))
    def test_supports_native_markdown_heading_offset(self):
        lines=[]
        for line in GOOD.splitlines()[1:]:
            lines.append(line[1:] if line.startswith('#') else line)
        self.assertEqual([],check_strategy_catalog('\n'.join(lines)))
    def test_rejects_changed_chapter_order(self):
        bad=GOOD.replace('## 选择模型\n## 策略分类','## 策略分类\n## 选择模型')
        self.assertTrue(any('六项' in e for e in check_strategy_catalog(bad)))
class NativeExportTests(unittest.TestCase):
    def test_accepts_native_resource_and_table_markup(self):
        self.assertEqual([], check_document('<whiteboard token="board1"></whiteboard>\n<table><tr><td>已实现</td></tr></table>', 'native'))
    def test_rejects_unknown_placeholder_inside_native_table(self):
        self.assertTrue(check_document('<table><tr><td><handler></td></tr></table>', 'native'))
    def test_rejects_bare_placeholder(self):
        self.assertTrue(check_document('<scenario>', 'native'))

if __name__=='__main__':unittest.main()
