"""检查工程指南的任务入口、职责归属与核验动作。"""
from pathlib import Path
import re
import unittest

import document_quality as quality

ROOT = Path(__file__).resolve().parents[1]
PRACTICES = ROOT / "references" / "项目管理与调研"
GUIDE = PRACTICES / "工作方法.md"
TOPICS = sorted(PRACTICES.glob("[0-9]*-*.md"))
ENTRY = ROOT / "SKILL.md"


def read(path):
    return path.read_text(encoding="utf-8")


class PracticeTests(unittest.TestCase):
    def test_public_loggers_have_one_owner_and_a_review_path(self):
        engineering = ROOT / "references" / "软件工程"
        log = read(engineering / "日志与监控" / "日志与上下文规范.md")
        review = read(engineering / "编码规范" / "代码评审指南.md")
        rows = [quality.cells(line) for line in log.splitlines()
                if re.match(r"^\|\s*`[a-z]+-(?:detail|digest)`", line)]
        self.assertCountEqual([row[0].strip("`") for row in rows],
                              ["api-digest", "api-detail", "sal-detail", "dal-detail",
                               "mq-digest", "mq-detail", "schedule-digest"])
        owners = {name.strip("`"): implementation for name, _, implementation, _ in rows}
        for name, owner in (("sal-detail", "Client"), ("dal-detail", "DAO")):
            self.assertIn(owner, owners[name])
            self.assertIn("统一切面", owners[name])
        for name in ("api-digest", "api-detail"):
            self.assertIn("Filter", owners[name])
        self.assertIn("日志与上下文规范.md#java-公共日志的回归检查", review)

    def test_task_links_reach_numbered_practices(self):
        links = re.findall(r"\]\(([^#)]+\.md)#([0-9]+)-第([0-9]+)条([^)]+)\)", read(GUIDE))
        self.assertTrue(links)
        for page, section, item, suffix in links:
            with self.subTest(page=page, item=item):
                # A space on either side of the middle dot produces two hyphens.
                self.assertTrue(suffix.startswith("--"), suffix)
                heading = re.search(rf"^## ([\d.]+) 第{item}条 · ", read(PRACTICES / page), re.M)
                self.assertIsNotNone(heading)
                self.assertEqual(section, heading[1].replace(".", ""))

    def test_links_from_workflows(self):
        self.assertIn(str(GUIDE.relative_to(ROOT)), read(ENTRY))
        workflows = [ENTRY] + [f for f in (ROOT / "references").rglob("*.md")
                               if PRACTICES not in f.parents]
        links = {(f.parent / dst).resolve() for f in workflows
                 for dst in re.findall(r"\]\(([^#)\n]*项目管理与调研/[^#)\n]+\.md)", read(f))}
        for topic in TOPICS:
            self.assertIn(topic.name, read(GUIDE))
            self.assertIn(topic, links, "缺少日常任务入口")

    def test_published_guides(self):
        for page in [GUIDE] + TOPICS:
            self.assertEqual([], quality.metrics(read(page), page.name)[2], page.name)

    def test_rows_have_evidence_action_and_check(self):
        ids, titles, actions = [], set(), set()
        for topic in TOPICS:
            parts = re.split(r"^## [\d.]+ 第(\d+)条 · (.+)$", read(topic), flags=re.M)
            self.assertGreater(len(parts), 1, topic)
            for number, title, body in zip(parts[1::3], parts[2::3], parts[3::3]):
                with self.subTest(item=number):
                    ids.append(int(number))
                    self.assertNotIn(title, titles)
                    titles.add(title)
                    self.assertRegex(body, r"^\s*[^\[\n].+\n\n\[.+\]\(https://\S+\)（.+）。\S+")
                    action = re.search(r"- \*\*改法\*\*\s*\[.+?\]\((.+?\.md)#.+?\)。(.*\S)", body)
                    self.assertIsNotNone(action)
                    target = (topic.parent / action[1]).resolve()
                    self.assertTrue(target.is_file() and ROOT in target.parents)
                    self.assertNotIn(PRACTICES, target.parents)
                    self.assertNotIn(action[2], actions)
                    actions.add(action[2])
                    self.assertRegex(body, r"- \*\*核验\*\*\s*\S+")
        self.assertEqual(len(set(ids)), len(ids))
        self.assertTrue(set(range(1, 101)).issubset(ids))

    def test_decision_boundaries_are_documented(self):
        guide = read(GUIDE)
        for condition in ("同一份数据", "访问或时间受限", "改选条件", "单纯改字", "授权"):
            self.assertIn(condition, guide)
