# Structure

The law of Lesotho: each law is a folder, in a folder for its kind of instrument, as the Government Gazette and LesLII
name them (Act 18 of 1983, Order 24 of 1992, Proclamation 13 of 1945, Legal Notice 241 of 1992). The constitution has
its own folder, and a few shared folders and files sit beside them.

## Top-level folders

- `acts/`: one folder per Act of Parliament, named by its title (`acts/anti-trafficking/`, `acts/refugee-act-1983/`,
  `acts/interpretation-act-1977/`; 106 Acts).
- `orders/`: the Orders made under the military government of 1986 to 1993 and the Constitution (Commencement) Orders
  of 1993 (`orders/labour-code-order-1992/`; 6).
- `proclamations/`: the Justices of the Peace and Commissioners of Oaths Proclamation of 1945 (1).
- `legal-notices/<year>/`: laws made by Legal Notice (regulations, rules, orders and notices), by the year of the notice:
  - `legal-notices/<year>/<number>-<title>/`: Legal Notices split out of the Gazette, named by number and title
    (`legal-notices/2003/033-industrial-property-amendment-of-schedule-regulations-2003/`);
  - `legal-notices/<year>/<title>/`: regulations and rules read from Laws.Africa Commons, FAOLEX and WIPO Lex, named by
    title (`legal-notices/2015/copyright-regulations-2015/`, `legal-notices/1992/agricultural-marketing-dairy-products-regulations-1992/`; 30).
- `constitution/`: the Constitution of Lesotho, 1993, as amended (`constitution/full-text.md`).
- `data/`: tables the tools read (`laws.csv`, `versions.json`, `commits.csv`, `repo.json`, and `folders.json`, which maps
  each law folder's name before 2026-12-17 to its path now; `paths.json` holds the same map,
  with the rules for a new law's folder, in the form the shared publisher reads).
- `tools/`: the build, append, check and reading scripts (`on.py` reads a law on a given day; `layout.py` says where
  each law's folder sits).
- `vulnerabilities/` and `visualisations/`: each holds only a `README.md`.

Until 2026-12-17 every law folder except `legal-notices/` and `constitution/` was at the top of the repository
(`anti-trafficking/`, `copyright-regulations-2015/`). The commit `Layout: Acts in acts/, Orders in orders/, legal notices
in legal-notices/<year>/` moved them, file for file, with no change to any text; each law's kind and year is the one its
`README.md` gives. Commits and tags before it hold the old paths: `git log --follow acts/anti-trafficking/sec-005.md`
follows a file across the move, and `tools/on.py` reads either layout (`python tools/on.py 2015-01-01 anti-trafficking
sec-005` still works).

## Inside a law folder

- `README.md`: the law's title, source and provisions.
- `sec-001.md`, `sec-002.md`, ...: one file per section, for the laws read as structured text (LesLII, Laws.Africa
  Commons); `long-title.md`, `preamble.md` and `sch-01.md` for the long title, preamble and schedules.
- `full-text.md`: the whole law in one file, for the laws read from PDF copies and the Gazette.

## Top-level files

- `README.md`: what the repository is, the commands, how the dates and credits work.
- `REPRODUCE.md`: every source, how the history was built and how it is checked.
- `corpus.json`, `jurisdiction.json`: how global-law reads this repository.
- `LICENSE`: the terms of each source.

## History

Each commit is the day a change took effect, at noon in Maseru, with the `In-force:` trailer giving the day exactly.
Commits are appended in the order they were built, not by date. Read one law with `git log -- acts/<name> <name>`
(both paths, for the commits before the move) or `python tools/on.py <date> <name> [section]`.
