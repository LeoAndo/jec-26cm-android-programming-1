"""各共通スキルを Claude Code からも同じ名前で参照できることを確認する。"""

from pathlib import Path
import unittest


class SkillLayoutTest(unittest.TestCase):
    def test_claude_links_match_shared_skills(self):
        root = Path(__file__).resolve().parents[1]
        shared = root / ".agents/skills"
        claude = root / ".claude/skills"
        skills = {manifest.parent.name for manifest in shared.glob("*/SKILL.md")}
        self.assertTrue(skills)
        entries = {entry.name for entry in claude.iterdir() if entry.is_dir() or entry.is_symlink()}
        self.assertEqual(skills, entries)

        for name in sorted(skills):
            with self.subTest(skill=name):
                target = shared / name
                link = claude / name
                self.assertFalse(target.is_symlink())
                self.assertTrue(link.is_symlink())
                self.assertFalse(link.readlink().is_absolute())
                self.assertEqual(link.resolve(strict=True), target)
