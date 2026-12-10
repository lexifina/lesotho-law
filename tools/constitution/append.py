"""Brings constitution/full-text.md of the lesotho-law repository up to the Constitution of Lesotho as in force today
(append-only: new commits on top of main; nothing is rewritten).

    python -X utf8 tools/constitution/append.py --repo DIR [--src DIR] [--dry-run] [--out FILE]

DIR is a clone of lexifina/lesotho-law whose HEAD is origin/main (a blob-less clone with no checkout is enough).

1. Reads the Constitute Project's consolidated English text "Lesotho 1993 (rev. 2025)" from CCP_URL, or from
   cp-Lesotho_2025.json in --src, and checks its sha256 (CCP_SHA). No official consolidated text is published: the
   Government of Lesotho's own copy (gov.ls), which the repository already holds, is the text of 1993.
2. Renders it as Markdown, one paragraph per line: chapter, part and section headings as in the source, numbered
   subsections and paragraphs as (1), (a), (i), and the source's notes of repealed provisions.
3. Restores section 83(4) and section 87(5)(a) to their wording before the Ninth Amendment to the Constitution Act
   2020 (Act 7 of 2020). The High Court declared the amended provisions unconstitutional (Puseletso v Speaker of the
   National Assembly [2024] LSHC 10, 16 February 2024) and the Court of Appeal dismissed the appeal, ordering that
   they revert to their pre-amendment state (Democratic Congress v Puseletso [2024] LSCA 1, 14 June 2024, para.
   143(b)). The restored wording is the Government of Lesotho's 1993 text, as quoted in [2024] LSCA 1 paras.
   250-251. The rest of the Ninth Amendment (ss. 82(1), 83(5)-(7), 90A) was not declared invalid and is kept.
   Applies Act 2 of 2025, s. 7 ("disciplined force" becomes "National Security Agencies" wherever it appears) in
   ss. 9(3)(c), 12(11)(c) and 18(5), where the consolidated text still has the old words.
4. Commits constitution/full-text.md on HEAD: author Act 2 of 2025 (the Tenth Amendment to the Constitution Act
   2025, in operation on its publication in the Gazette, Government Gazette Extraordinary Vol. 70 No. 67 of 13 August
   2025), dated noon Africa/Maseru (UTC+2) on 2025-08-13; committer Lexifina, dated now (never earlier than HEAD's
   committer date). If the file already holds the rendered text it stops.
5. Commits constitution/README.md and this file, by Lexifina.

Commits are made with git plumbing and a temporary index (hash-object, read-tree, update-index, write-tree,
commit-tree), so the work tree and the clone's index are not touched. It prints the new head and pushes nothing:
after checking that origin/main is still the head it built on, push with `git push origin <sha>:refs/heads/main`.

The words Act 2 of 2025 inserts were checked against the Gazette (GAZETTE_URL, sha256 GAZETTE_SHA): every quoted
passage of at least 40 characters is found in the rendered text. That check needs a PDF text tool and is not repeated
here.

Not applied: the Tenth Amendment to the Constitution Act 2022 (Act 15 of 2022); Act 2 of 2025 enacts the reforms
anew as the Tenth Amendment, and the consolidated text carries no 2022 amendment.
"""
from __future__ import annotations

import argparse
import hashlib
import html
import json
import os
import re
import subprocess
import sys
import tempfile
import time
import urllib.request
from html.parser import HTMLParser
from pathlib import Path

CCP_URL = 'https://www.constituteproject.org/service/html?cons_id=Lesotho_2025&lang=en'
CCP_PAGE = 'https://www.constituteproject.org/constitution/Lesotho_2025'
CCP_SHA = '9d7d2839761b90f7630192bfd9d9d1d0adb6aaadb0f184a5433fd2687cef6893'
GAZETTE_URL = 'https://faolex.fao.org/docs/pdf/les246325.pdf'
GAZETTE_SHA = '858a92183633a742e74baf97565dbb91665f9f43970605ff6e077d25bfe10f3f'
GOVLS_URL = 'https://www.gov.ls/wp-content/uploads/2019/02/Lesotho_Constitution.pdf'
GOVLS_SHA = '6ab6519513a523c8a6baf7a7f4175679d905695a4a267716453ec51238fcc21b'
LSCA_URL = 'https://lesotholii.org/akn/ls/judgment/lsca/2024/1/eng@2024-06-14'
LSHC_URL = 'https://lesotholii.org/akn/ls/judgment/lshc/2024/10/eng@2024-02-16'
RETRIEVED = '2026-12-10'
IN_FORCE = '2025-08-13'
AUTHOR = ('Act 2 of 2025', 'act-2025-2@law.ls.invalid')
COMMITTER = ('Lexifina', 'lesotho-law@lexifina.com')
FILE = 'constitution/full-text.md'
README = 'constitution/README.md'
TOOL = 'tools/constitution/append.py'
TITLE = 'The Constitution of Lesotho'

# Section 83(4), paragraphs (a) to (c): as substituted by Act 7 of 2020 (declared invalid), and as before it.
S83_4_NINTH = [
    '(a) if the National Assembly passes a resolution of no confidence in the Government of Lesotho the Prime '
    'Minister shall resign if the resolution of no confidence proposes a name of a member of the National Assembly '
    'for the King to appoint in the place of the Prime Minister;',
    '(b) the Prime Minister shall not advise a dissolution under this section, unless the dissolution is supported '
    'by a resolution of two thirds majority of the members of the National Assembly;',
    '(c) if the office of the Prime Minister is vacant and the King considers that there is no prospect of him being '
    'able, within sixty days, to find a person who is the leader of a political party or a coalition of political '
    'parties that will command the support of a majority of the members of the National Assembly, he may, acting in '
    'accordance with the advice of the Council of State, dissolve Parliament.',
]
S83_4_1993 = [
    '(a) if the Prime Minister recommends a dissolution and the King considers that the Government of Lesotho can '
    'be carried on without a dissolution and that a dissolution would not be in the interests of Lesotho, he may, '
    'acting in accordance with the advice of the Council of State, refuse to dissolve Parliament;',
    '(b) if the National Assembly passes a resolution of no confidence in the Government of Lesotho and the Prime '
    'Minister does not within three days thereafter either resign or advise a dissolution the King may, acting in '
    'accordance with the advice of the Council of State, dissolve Parliament; and',
    '(c) if the office of Prime Minister is vacant and the King considers that there is no prospect of his being '
    'able within a reasonable time to find a person who is the leader of a political party or a coalition of '
    'political parties that will command the support of a majority of the members of the National Assembly, he '
    'may, acting in accordance with the advice of the Council of State, dissolve Parliament.',
]
# Section 87(5)(a).
S87_5A_NINTH = ('(a) if a resolution of no confidence is passed by the National Assembly in the Government of Lesotho '
                'and the Prime Minister does not within three days thereafter resign from his office; or')
S87_5A_1993 = ('(a) if a resolution of no confidence in the Government of Lesotho is passed by the National Assembly '
               'and the Prime minister does not within three days thereafter, either resign from his office or advise '
               'a dissolution of Parliament; or')


class Renderer(HTMLParser):
    """Constitute Project HTML -> lines. h2/h3 and untagged <p> titles become headings; each <p class="content">
    becomes one line, prefixed with its list item's label, e.g. '(1)' or '(a)', the first time."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.lines: list[str] = []
        self.buf: list[str] | None = None
        self.kind = ''
        self.label: str | None = None

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == 'li':
            m = re.search(r"list-style-type:\s*'([^']*)'", a.get('style') or '')
            self.label = m.group(1).strip() if m and m.group(1).strip() else None
        elif tag in ('h2', 'h3') or (tag == 'p' and self.buf is None):
            self.buf = []
            self.kind = tag if tag != 'p' else ('content' if 'content' in (a.get('class') or '') else 'title')

    def handle_endtag(self, tag):
        if self.buf is None or tag not in ('h2', 'h3', 'p'):
            return
        text = re.sub(r'\s+', ' ', ''.join(self.buf)).strip()
        self.buf = None
        if not text:
            return
        if self.kind == 'h2':
            self.lines.append('## ' + text)
        elif self.kind == 'h3':
            self.lines.append('### ' + text)
        elif self.kind == 'title':
            self.lines.append('#### ' + text)
        else:
            if self.label:
                text = f'({self.label}) {text}'
                self.label = None
            self.lines.append(text)

    def handle_data(self, data):
        if self.buf is not None:
            self.buf.append(data)


def fetch(url: str) -> bytes:
    req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0 (lesotho-law constitution tool)'})
    with urllib.request.urlopen(req, timeout=120) as r:
        return r.read()


def render(raw: bytes) -> str:
    doc = json.loads(raw.decode('utf-8'))
    r = Renderer()
    r.feed(doc['html'])
    lines = [ln for ln in r.lines if not ln.startswith('## Lesotho 1993')]
    lines = restore_ninth(lines)
    lines = national_security_agencies(lines)
    return '# ' + TITLE + '\n\n' + '\n\n'.join(lines) + '\n'


def heading(lines: list[str], title: str) -> int:
    return next(k for k, ln in enumerate(lines) if ln.startswith('#') and ln.lstrip('# ') == title)


def restore_ninth(lines: list[str]) -> list[str]:
    i = heading(lines, '83. Prorogation and dissolution of Parliament')
    j = lines.index(S83_4_NINTH[0], i)
    if lines[j:j + 3] != S83_4_NINTH:
        sys.exit('section 83(4)(a)-(c) is not the Ninth Amendment wording')
    lines[j:j + 3] = S83_4_1993
    i = heading(lines, '87. Ministers of Government of Lesotho')
    j = lines.index(S87_5A_NINTH, i)
    lines[j] = S87_5A_1993
    return lines


def national_security_agencies(lines: list[str]) -> list[str]:
    """Act 2 of 2025, s. 7: the words "disciplined force" are deleted "wherever they appear in this Constitution" and
    "National Security Agencies" substituted. The consolidated text makes the change in section 24 only; the three
    other places (ss. 9(3)(c), 12(11)(c) and 18(5)) are changed here."""
    hits = [k for k, ln in enumerate(lines) if 'disciplined force' in ln]
    if len(hits) != 3:
        sys.exit(f'expected "disciplined force" in 3 paragraphs, found {len(hits)}')
    for k in hits:
        lines[k] = lines[k].replace('disciplined force', 'National Security Agencies')
    return lines


def git(repo: Path, *args: str, env=None, data: bytes | None = None) -> str:
    r = subprocess.run(['git', '-C', str(repo), *args], input=data, capture_output=True, env=env)
    if r.returncode:
        sys.exit(f'git {" ".join(args)}: {r.stderr.decode(errors="replace")}')
    return r.stdout.decode().strip()


def commit(repo: Path, parent: str, files: dict[str, bytes], message: str, author, author_date: str) -> str:
    head_cdate = int(git(repo, 'show', '-s', '--format=%ct', parent))
    now = max(int(time.time()), head_cdate)
    with tempfile.TemporaryDirectory() as tmp:
        env = dict(os.environ, GIT_INDEX_FILE=str(Path(tmp) / 'index'),
                   GIT_AUTHOR_NAME=author[0], GIT_AUTHOR_EMAIL=author[1], GIT_AUTHOR_DATE=author_date,
                   GIT_COMMITTER_NAME=COMMITTER[0], GIT_COMMITTER_EMAIL=COMMITTER[1],
                   GIT_COMMITTER_DATE=f'{now} +0000')
        git(repo, 'read-tree', parent, env=env)
        for path, data in files.items():
            blob = git(repo, 'hash-object', '-w', '--stdin', data=data)
            git(repo, 'update-index', '--add', '--cacheinfo', f'100644,{blob},{path}', env=env)
        tree = git(repo, 'write-tree', '--missing-ok', env=env)
        return git(repo, '-c', f'user.name={COMMITTER[0]}', '-c', f'user.email={COMMITTER[1]}',
                   'commit-tree', tree, '-p', parent, '-F', '-', env=env, data=message.encode())


def readme(text: str, src_sha: str) -> str:
    n = sum(1 for ln in text.splitlines() if re.match(r'#{3,4} \d+[A-Z]*\. ', ln))
    return f"""# {TITLE}

Constitution · 2 versions, in force from {IN_FORCE} (Tenth Amendment to the Constitution Act 2025, Act 2 of 2025) · Constitute Project: <{CCP_PAGE}>

| Provision | File | Changes | Last changed |
| --- | --- | ---: | --- |
| Full text | [full-text.md](full-text.md) | 1 | {IN_FORCE} |

## This version

- Act: the Constitution of Lesotho 1993, as amended to the Tenth Amendment to the Constitution Act 2025 (Act 2 of
  2025, Government Gazette Extraordinary Vol. 70 No. 67 of 13 August 2025, in operation on publication).
- Text: the Constitute Project's consolidated English text "Lesotho 1993 (rev. 2025)", <{CCP_URL}>, retrieved
  {RETRIEVED}, sha256 `{src_sha}`. No official consolidated text is published; the earlier version in this folder is
  the Government of Lesotho's text of 1993 (<{GOVLS_URL}>, sha256 `{GOVLS_SHA}`).
- Sections 83(4) and 87(5)(a) read as before the Ninth Amendment to the Constitution Act 2020 (Act 7 of 2020): the
  High Court declared the amended provisions unconstitutional ([2024] LSHC 10, <{LSHC_URL}>) and the Court of
  Appeal ordered that they revert to their pre-amendment state ([2024] LSCA 1, 14 June 2024, <{LSCA_URL}>). The
  wording is the 1993 text's. The rest of that amendment (sections 82(1), 83(5)-(7) and 90A) stands.
- Act 2 of 2025, section 7 replaces "disciplined force" with "National Security Agencies" wherever it appears; the
  consolidated text does so in section 24 only, and the words are also replaced here in sections 9(3)(c), 12(11)(c)
  and 18(5).
- Checked: the passages Act 2 of 2025 inserts are found word for word in the text (Gazette copy <{GAZETTE_URL}>,
  sha256 `{GAZETTE_SHA}`).
- {n} numbered sections and four schedules. Recreate with `python -X utf8 tools/constitution/append.py --repo .`.
- Not applied: the Tenth Amendment to the Constitution Act 2022 (Act 15 of 2022); Act 2 of 2025 enacts the reforms
  anew as the Tenth Amendment.
"""


LAW_MESSAGE = """Constitution as amended to the Tenth Amendment to the Constitution Act 2025 (Act 2 of 2025)

The Constitution of Lesotho as in force from 13 August 2025, the day the Tenth Amendment to the Constitution Act 2025 was published in the Gazette (section 1: in operation on publication). The text held until now was the Constitution as it came into operation on 2 April 1993; this version carries the amendments since, through the Ninth Amendment to the Constitution Act 2020 (Act 7 of 2020) and Act 2 of 2025, which adds among others sections 3A, 20A, 22A, 65A-65B, 80A, 117A-117B, 149A-149R, 152A-152C and 153A, Chapter XIIA and Schedule 4, and deletes section 142.

Sections 83(4) and 87(5)(a) read as before the Ninth Amendment: the High Court declared the amended provisions unconstitutional (Puseletso v Speaker of the National Assembly [2024] LSHC 10, 16 February 2024) and the Court of Appeal dismissed the appeal, ordering that they revert to their pre-amendment state (Democratic Congress v Puseletso [2024] LSCA 1, 14 June 2024, para. 143(b)). The rest of the Ninth Amendment (sections 82(1), 83(5)-(7) and 90A) was not declared invalid and stays.

Section 7 of Act 2 of 2025 replaces the words "disciplined force" with "National Security Agencies" wherever they appear; the consolidated text does so in section 24 only, so they are also replaced in sections 9(3)(c), 12(11)(c) and 18(5).

Not applied: the Tenth Amendment to the Constitution Act 2022 (Act 15 of 2022); Act 2 of 2025 enacts the reforms anew as the Tenth Amendment.

Law: Act 2 of 2025
Kind: constitution
Published: 2025-08-13
In-force: 2025-08-13
In-force-basis: section 1 of Act 2 of 2025: in operation on the date of its publication in the Gazette (Government Gazette Extraordinary Vol. 70 No. 67 of 2025-08-13)
Act: Constitution
Act-path: constitution
Files: constitution/full-text.md
Source: {ccp_page}
Source-status: consolidated text (Constitute Project, "Lesotho 1993 (rev. 2025)"); no official consolidated text is published
Text-source: {ccp_url}; sections 83(4) and 87(5)(a) from the Government of Lesotho's 1993 text ({govls_url}); sections 9(3)(c), 12(11)(c) and 18(5) as section 7 of Act 2 of 2025 directs
Source-sha256: {sha}
Gazette: Government Gazette Extraordinary Vol. 70 No. 67 of 2025-08-13 ({gazette_url}, sha256 {gazette_sha})
Court: {lshc_url}; {lsca_url}
"""

DOC_MESSAGE = """Documentation: constitution README for the 2025 version, and the tool that makes it

constitution/README.md names the version (Act 2 of 2025, in force from 2025-08-13), its source, the court orders applied to sections 83(4) and 87(5)(a), and what was checked. tools/constitution/append.py recreates constitution/full-text.md and these commits from the Constitute Project's text.

Kind: documentation
Files: constitution/README.md, tools/constitution/append.py
"""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--repo', required=True, type=Path)
    ap.add_argument('--src', type=Path, help='directory holding cp-Lesotho_2025.json')
    ap.add_argument('--out', type=Path, help='also write the rendered text here')
    ap.add_argument('--dry-run', action='store_true')
    a = ap.parse_args()
    raw = (a.src / 'cp-Lesotho_2025.json').read_bytes() if a.src else fetch(CCP_URL)
    sha = hashlib.sha256(raw).hexdigest()
    if sha != CCP_SHA:
        sys.exit(f'source sha256 {sha} is not {CCP_SHA}: the Constitute Project text has changed; check it first')
    text = render(raw)
    if a.out:
        a.out.write_text(text, encoding='utf-8', newline='\n')
    head = git(a.repo, 'rev-parse', 'HEAD')
    held = subprocess.run(['git', '-C', str(a.repo), 'show', f'HEAD:{FILE}'], capture_output=True).stdout
    if held.decode('utf-8', 'replace') == text:
        print('constitution/full-text.md already holds this text; nothing to do')
        return
    if a.dry_run:
        print(f'would commit {len(text)} characters on {head}')
        return
    msg = LAW_MESSAGE.format(ccp_page=CCP_PAGE, ccp_url=CCP_URL, govls_url=GOVLS_URL, sha=sha,
                             gazette_url=GAZETTE_URL, gazette_sha=GAZETTE_SHA, lshc_url=LSHC_URL, lsca_url=LSCA_URL)
    law = commit(a.repo, head, {FILE: text.encode('utf-8')}, msg, AUTHOR, f'{IN_FORCE}T12:00:00+02:00')
    tool = Path(__file__).read_bytes().replace(b'\r\n', b'\n')
    doc = commit(a.repo, law, {README: readme(text, sha).encode('utf-8'), TOOL: tool}, DOC_MESSAGE, COMMITTER,
                 f'{int(time.time())} +0000')
    print(law)
    print(doc)


if __name__ == '__main__':
    main()
