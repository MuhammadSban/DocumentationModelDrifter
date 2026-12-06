# checks repos.txt: one repository per language, each with a URL and a full commit

import re
import unittest

import clone_repos
import engine


class Repositories(unittest.TestCase):
    def test_every_line_of_repos_txt_names_a_language_a_url_and_a_full_commit(self):
        repositories = clone_repos.repositories()
        self.assertEqual(
            sorted(r.language for r in repositories),
            ["go", "lua", "php", "ruby", "rust", "scala", "typescript"],
        )
        rows = engine.load_rows()
        for repository in repositories:
            self.assertIn(repository.language, rows)
            self.assertRegex(repository.url, r"^https://github\.com/[\w.-]+/[\w.-]+$")
            self.assertRegex(repository.commit, r"^[0-9a-f]{40}$")
            self.assertTrue(re.fullmatch(r"\S+", repository.tag))
