"""Adds the Explanatory Memorandum of the Constitution and the constitution's status notes to this repository.

    python -X utf8 tools/constitution/append.py [--src DIR] [--step memorandum|notes|all] [--commit]

What it does
1. memorandum: reads the National Assembly's page of the Explanatory Memorandum (المذكرة التفسيرية), issued with the
   Constitution of 1962, and writes it under دستور/المذكرة-التفسيرية/: one file for part one (the general outline of
   the system of government), one for the opening of part two, one per article (or group of articles) commented on in
   part two, and the closing paragraphs. Headings and wording are the source's own. It then checks that the files,
   read back in order, equal the source paragraphs after whitespace normalisation, and prints "N/N match".
2. notes: writes دستور/notes.json with the suspensions of articles of the Constitution (the Amiri Order of
   10 May 2024 and the suspensions of 1976 and 1986), quoting the National Assembly's own publications, and adds one
   line about it to دستور/README.md.

--src DIR reads saved copies of the source pages from DIR (file names below) instead of fetching them.
--commit makes one commit per step on the current branch, with the author, dates and trailers used on main.

Sources
- https://www.kna.kw/Democratic/ExplanatoryNote/15/18 (saved as expl.html)
- https://aldustor.kna.kw/Art/...-222773 (Amiri Order of 10 May 2024; saved as aldustor222773.html)
- https://www.kna.kw/News/ArchiveDetail/5/22/35529 (dissolutions of 1976 and 1986; saved as arch35529.html)
- https://www.kna.kw/Democratic/DemocraticLife/4/21 (return of parliamentary life in 1992; saved as demlife.html)
"""
from __future__ import annotations

import argparse
import html
import json
import os
import re
import subprocess
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CONST = ROOT / 'دستور'
MEMO = CONST / 'المذكرة-التفسيرية'

URL_MEMO = 'https://www.kna.kw/Democratic/ExplanatoryNote/15/18'
URL_2024 = ('https://aldustor.kna.kw/Art/%D8%A3%D9%85%D8%B1-%D8%A3%D9%85%D9%8A%D8%B1%D9%8A-%D8%A8%D8%AD%D9%84-'
            '%D9%85%D8%AC%D9%84%D8%B3-%D8%A7%D9%84%D8%A3%D9%85%D8%A9-%D9%88%D9%88%D9%82%D9%81-222773')
URL_ARCH = 'https://www.kna.kw/News/ArchiveDetail/5/22/35529'
URL_LIFE = 'https://www.kna.kw/Democratic/DemocraticLife/4/21'
FILES = {URL_MEMO: 'expl.html', URL_2024: 'aldustor222773.html', URL_ARCH: 'arch35529.html', URL_LIFE: 'demlife.html'}

COMMITTER = ('Lexifina', 'kuwait-law@lexifina.com')


def fetch(url: str, src: Path | None) -> str:
    if src is not None:
        return (src / FILES[url]).read_text(encoding='utf-8')
    req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'})
    with urllib.request.urlopen(req, timeout=60) as r:
        return r.read().decode('utf-8')


def norm(s: str) -> str:
    return re.sub(r'\s+', ' ', s).strip()


def page_text(page: str) -> str:
    s = re.sub(r'<script.*?</script>|<style.*?</style>', '', page, flags=re.S)
    return norm(html.unescape(re.sub(r'<[^>]+>', ' ', s)))


def memo_paragraphs(page: str) -> list[tuple[bool, str]]:
    """(is_heading, text) for every paragraph of the memorandum; headings are the source's bold paragraphs."""
    a = page.index('<div class="select"')
    body = page[a:page.index('</div>', a)]
    out = []
    for p in re.findall(r'<p\b[^>]*>(.*?)</p>', body, flags=re.S):
        text = norm(html.unescape(re.sub(r'<[^>]+>', '', p)))
        if text:
            out.append(('<b>' in p or '<strong' in p, text))
    return out


def unit_name(heading: str) -> str:
    nums = [int(n) for n in re.findall(r'\d+', heading)]
    return 'ثانيا-مادة-' + '-'.join(f'{n:03d}' for n in nums)


def split_memo(paras: list[tuple[bool, str]]) -> list[tuple[str, list[str]]]:
    """[(file name, lines)] in reading order. Lines starting '# ' or '## ' are source headings."""
    assert paras[0][1] == 'دستور دولة الكويت' and paras[1][1] == 'المذكرة التفسيرية', paras[:2]
    units: list[tuple[str, list[str]]] = []
    for bold, text in paras[2:]:
        if bold and text.startswith('أولاً'):
            units.append(('أولا-التصوير-العام-لنظام-الحكم', ['# ' + text]))
        elif bold and text.startswith('ثانياً'):
            units.append(('ثانيا-00-التفسير-الخاص-لبعض-النصوص', ['# ' + text]))
        elif bold and re.match(r'(المادة|المواد|المادتان) \d', text):
            units.append((unit_name(text), ['# ' + text]))
        elif bold:  # a sub-heading inside part one
            units[-1][1].append('## ' + text)
        elif text.startswith('في ضوء ما سبق من تصوير عام'):
            units.append(('خاتمة', [text]))
        else:
            units[-1][1].append(text)
    return units


def write_memorandum(src: Path | None) -> int:
    page = fetch(URL_MEMO, src)
    paras = memo_paragraphs(page)
    units = split_memo(paras)
    MEMO.mkdir(parents=True, exist_ok=True)
    for name, lines in units:
        (MEMO / f'{name}.md').write_text('\n\n'.join(lines) + '\n', encoding='utf-8', newline='\n')
    readme = (
        '# المذكرة التفسيرية لدستور دولة الكويت\n\n'
        'صدرت مع دستور دولة الكويت في 11 نوفمبر 1962، ويُعمل بها مع الدستور منذ 29 يناير 1963. '
        f'النص الرسمي من موقع مجلس الأمة: {URL_MEMO}\n\n'
        'ملف للجزء الأول (التصوير العام لنظام الحكم)، وملف لمقدمة الجزء الثاني (التفسير الخاص لبعض النصوص)، '
        'وملف لكل مادة أو مجموعة مواد يتناولها الجزء الثاني (ثانيا-مادة-001، ثانيا-مادة-061-064 وهكذا)، وملف للخاتمة. '
        'العناوين والنص كما في المصدر؛ ترتيب أسماء الملفات هو ترتيب القراءة.\n'
    )
    (MEMO / 'README.md').write_text(readme, encoding='utf-8', newline='\n')
    # Verify: the files read back in order equal the source paragraphs.
    want = [t for _, t in paras[2:]]
    got, ok = [], 0
    names = [n for n, _ in units]
    for name in names:
        text = (MEMO / f'{name}.md').read_text(encoding='utf-8')
        lines = [re.sub(r'^#+ ', '', b) for b in text.strip('\n').split('\n\n')]
        got.extend(norm(b) for b in lines)
    seg_ok = got == want
    i = 0
    for name, lines in units:
        n = len(lines)
        if got[i:i + n] == want[i:i + n]:
            ok += 1
        i += n
    print(f'memorandum: {ok}/{len(units)} match; paragraphs {len(got)}/{len(want)}; whole text equal: {seg_ok}')
    return 0 if seg_ok and ok == len(units) else 1


def quote(text: str, start: str, end: str) -> str:
    i = text.index(start)
    j = text.index(end, i) + len(end)
    return text[i:j]


def write_notes(src: Path | None) -> int:
    o24 = page_text(fetch(URL_2024, src))
    arch = page_text(fetch(URL_ARCH, src))
    life = page_text(fetch(URL_LIFE, src))
    art2 = quote(o24, 'مادة ثانية:', 'لاتخاذ ما نراه مناسبا.')
    art3 = quote(o24, 'مادة ثالثة:', 'لمجلس الأمة.')
    art4 = quote(o24, 'مادة رابعة:', 'بمراسيم قوانين.')
    art1 = quote(o24, 'مادة أولى:', 'حل مجلس الأمة.')
    dated = quote(o24, 'صدر بقصر السيف', 'ميلادية')
    for p in ['51', '65 (فقرة اثنان وثلاثة)', '71 (فقرة اثنان)', '79', '107', '174', '181']:
        assert p in art2, p
    by24 = 'أمر أميري صادر بقصر السيف في 2 ذو القعدة 1445 هـ الموافق 10 مايو 2024'
    provisions = ['المادة 51', 'المادة 65 (الفقرتان الثانية والثالثة)', 'المادة 71 (الفقرة الثانية)', 'المادة 79',
                  'المادة 107', 'المادة 174', 'المادة 181']
    s1976 = quote(arch, 'حيث أصدر سمو أمير البلاد الراحل الشيخ صباح السالم', 'ببعض مواد الدستور.')
    e1976 = quote(arch, 'وتوقفت الحياة البرلمانية في الكويت قرابة 4 سنوات', 'في 23 فبراير 1981.')
    s1986 = quote(arch, 'حيث أصدر سمو أمير البلاد الراحل الشيخ جابر الأحمد الصباح', 'ببعض مواد الدستور')
    e1986 = quote(life, 'في 20 أكتوبر 1992 عادت الحياة النيابية', 'منذ العام 1986')
    data = {
        'status': [
            {'provision': p, 'state': 'suspended', 'by': by24, 'date': '2024-05-10', 'source': URL_2024}
            for p in provisions
        ] + [
            {'provision': 'بعض مواد الدستور (لم يسمها المصدر)', 'state': 'suspended',
             'by': 'مرسوم أميري صادر في 29 أغسطس 1976 (انتهى؛ انظر الملاحظات)', 'date': '1976-08-29', 'source': URL_ARCH},
            {'provision': 'بعض مواد الدستور (لم يسمها المصدر)', 'state': 'suspended',
             'by': 'مرسوم أميري صادر في 3 يوليو 1986 (انتهى؛ انظر الملاحظات)', 'date': '1986-07-03', 'source': URL_ARCH},
        ],
        'notes': [
            {'provision': 'الأمر الأميري الصادر في 10 مايو 2024',
             'note': ' '.join([art1, art2, art3, art4, dated]), 'source': URL_2024},
            {'provision': 'وقف العمل ببعض مواد الدستور 1976', 'note': f'{s1976} {e1976}', 'source': URL_ARCH},
            {'provision': 'وقف العمل ببعض مواد الدستور 1986', 'note': s1986, 'source': URL_ARCH},
            {'provision': 'وقف العمل ببعض مواد الدستور 1986', 'note': e1986, 'source': URL_LIFE},
        ],
    }
    (CONST / 'notes.json').write_text(json.dumps(data, ensure_ascii=False, indent=2) + '\n', encoding='utf-8',
                                      newline='\n')
    line = ('حالة المواد: notes.json يسجل وقف العمل بالمواد 51 و65 (الفقرتان 2 و3) و71 (الفقرة 2) و79 و107 و174 و181 '
            'بالأمر الأميري الصادر في 10 مايو 2024 لمدة لا تزيد على أربع سنوات (النص لم يتغير)، '
            'ووقف العمل ببعض مواد الدستور في 1976 و1986، نقلاً عن منشورات مجلس الأمة.')
    readme = CONST / 'README.md'
    text = readme.read_text(encoding='utf-8')
    if line not in text:
        readme.write_text(text.rstrip('\n') + '\n\n' + line + '\n', encoding='utf-8', newline='\n')
    print(f'notes: {len(data["status"])} status entries, {len(data["notes"])} notes')
    return 0


def commit(paths: list[str], message: str, author: tuple[str, str], author_date: str) -> None:
    env = dict(os.environ, GIT_AUTHOR_NAME=author[0], GIT_AUTHOR_EMAIL=author[1], GIT_AUTHOR_DATE=author_date,
               GIT_COMMITTER_NAME=COMMITTER[0], GIT_COMMITTER_EMAIL=COMMITTER[1])
    env.pop('GIT_COMMITTER_DATE', None)
    subprocess.run(['git', '-C', str(ROOT), 'add', '--sparse', '--', *paths], check=True, env=env)
    subprocess.run(['git', '-C', str(ROOT), '-c', f'user.name={COMMITTER[0]}', '-c', f'user.email={COMMITTER[1]}',
                    'commit', '-q', '-F', '-'], input=message.encode('utf-8'), check=True, env=env)


MSG_MEMO = '''المذكرة التفسيرية لدستور دولة الكويت

النص الرسمي للمذكرة التفسيرية الصادرة مع دستور 1962، من موقع مجلس الأمة،
تحت دستور/المذكرة-التفسيرية/.

In-force: 1963-01-29
In-force-basis: issued with the Constitution of 11 November 1962, in force with it from the first meeting of the National Assembly on 1963-01-29 (art. 182); author date clamped to 1970-01-01
Source: https://www.kna.kw/Democratic/ExplanatoryNote/15/18
Kind: constitution
'''

MSG_NOTES = '''دستور/notes.json: وقف العمل ببعض مواد الدستور (2024، 1976، 1986)

الأمر الأميري الصادر في 10 مايو 2024 يوقف العمل بالمواد 51 و65 (الفقرتان
2 و3) و71 (الفقرة 2) و79 و107 و174 و181 لمدة لا تزيد على أربع سنوات؛
نص الدستور لم يتغير.

In-force: 2024-05-10
Source: {u24}
Source: {ua}
Source: {ul}
Kind: documentation
'''


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument('--src', type=Path)
    ap.add_argument('--step', choices=['memorandum', 'notes', 'all'], default='all')
    ap.add_argument('--commit', action='store_true')
    a = ap.parse_args()
    rc = 0
    if a.step in ('memorandum', 'all'):
        rc |= write_memorandum(a.src)
        if a.commit and rc == 0:
            commit(['دستور/المذكرة-التفسيرية', 'tools/constitution/append.py'], MSG_MEMO,
                   ('المذكرة التفسيرية لدستور دولة الكويت', 'explanatory-memorandum-1962@kna.kw.invalid'),
                   '1970-01-01T12:00:00+0300')
    if a.step in ('notes', 'all'):
        rc |= write_notes(a.src)
        if a.commit and rc == 0:
            commit(['دستور/notes.json', 'دستور/README.md', 'tools/constitution/append.py'],
                   MSG_NOTES.format(u24=URL_2024, ua=URL_ARCH, ul=URL_LIFE),
                   ('أمر أميري 2024-05-10', 'amiri-order-2024-05-10@kna.kw.invalid'), '2024-05-10T12:00:00+0300')
    return rc


if __name__ == '__main__':
    sys.exit(main())
