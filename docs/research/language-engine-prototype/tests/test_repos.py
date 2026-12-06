# checks repos.txt: 3 to 5 repositories per language, each with a URL, a full commit and a clone of its own

import collections
import re
import unittest

import clone_repos
import engine

LANGUAGES = ["go", "lua", "php", "ruby", "rust", "scala", "typescript"]


class Repositories(unittest.TestCase):
    def test_every_line_of_repos_txt_names_a_language_a_url_and_a_full_commit(self):
        rows = engine.load_rows()
        for repository in clone_repos.repositories():
            self.assertIn(repository.language, rows)
            self.assertRegex(repository.url, r"^https://github\.com/[\w.-]+/[\w.-]+$")
            self.assertRegex(repository.commit, r"^[0-9a-f]{40}$")
            self.assertTrue(re.fullmatch(r"\S+", repository.tag))

    def test_every_language_has_three_to_five_repositories(self):
        counts = collections.Counter(r.language for r in clone_repos.repositories())
        self.assertEqual(sorted(counts), LANGUAGES)
        for language, count in counts.items():
            self.assertIn(count, (3, 4, 5), language)

    def test_every_repository_has_a_clone_of_its_own(self):
        repositories = clone_repos.repositories()
        self.assertEqual(len({r.path for r in repositories}), len(repositories))
        gin = next(r for r in repositories if r.url.endswith("/gin"))
        self.assertEqual((gin.name, gin.path.name), ("go-gin", "go-gin.git"))
