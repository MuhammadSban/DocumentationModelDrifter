# times the engine on each cloned repository, in one process and one run: loading the grammar and compiling
# the query, parsing, and turning trees into facts

from __future__ import annotations

import sys
import time

import clone_repos
import engine


def main() -> int:
    print("language files kloc load_s parse_s facts_s")
    for repository in clone_repos.repositories():
        started = time.perf_counter()
        rows = repository.rows()
        load = time.perf_counter() - started
        files = lines = 0
        parse = facts = 0.0
        for row in rows:
            for source in engine.read_commit(repository.path, repository.commit, row.extensions).values():
                files += 1
                lines += source.count(b"\n")
                started = time.perf_counter()
                tree = row.parser.parse(source)
                parsed = time.perf_counter()
                engine.facts(row, tree, source)
                parse += parsed - started
                facts += time.perf_counter() - parsed
        print(repository.language, files, round(lines / 1000), f"{load:.3f}", f"{parse:.2f}", f"{facts:.2f}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
