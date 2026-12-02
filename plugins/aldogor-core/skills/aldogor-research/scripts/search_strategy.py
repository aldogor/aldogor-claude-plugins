#!/usr/bin/env python3
"""Build and review the search strategies of a review, with every number from an execution: PubMed run here,
the other databases translated, and their exports compared.

The strategy lives in a plain text file, one named line per concept block and one line that combines them:

    # comments start with a hash; a line starting with spaces continues the line above
    ai    = ("Artificial Intelligence"[Mesh] OR "artificial intelligence"[tiab] OR chatbot*[tiab])
    comp  = ("Clinical Competence"[Mesh] OR competenc*[tiab] OR curricul*[tiab])
    pop   = ("Health Personnel"[Mesh] OR nurse*[tiab] OR physician*[tiab])
    final = {ai} AND {comp} AND {pop} AND 2020:3000[dp]

{label} is replaced by that line, in parentheses. The last line is the strategy unless --line names another.
A block is a list of elements joined by OR at its top level; `unique`, `split` and `recall --no-headings`
work on those elements.

Subcommands (PubMed through NCBI E-utilities)
    run QUERY | --strategy FILE      count, PubMed's query translation and its warnings: a quoted phrase or
                                     heading that PubMed did not find, a proximity search that PubMed turned
                                     into a phrase search (it does so silently when the phrase is truncated);
                                     with --strategy every line, numbered, with its count
    fetch PMID... | --known CSV      the records as JSONL: title, abstract, MeSH headings, author keywords,
                                     publication types, indexing status, year, DOI
    background                       a random sample of PubMed records (all days of --days random entry dates
                                     pooled, then --n records drawn), as JSONL, for frequency analysis
    freq --dev JSONL --background JSONL
                                     words, two-word phrases, MeSH headings and author keywords: the share of
                                     development records and of background records that carry each
    mesh LABEL...                    each heading looked up in MeSH: descriptor or entry term of which
                                     descriptor, unique ID, year introduced, tree numbers, narrower
                                     descriptors, previous indexing, scope note, PubMed counts exploded and not
    unique --strategy FILE --block B (--term T | --each)
                                     the records only element T brings into the strategy ((strategy) NOT
                                     (strategy without T)), with all of them or a random sample written as
                                     JSONL for reading; --each gives that count for every element of B
    joint --old FILE --new FILE      the records the old version retrieves and the new one loses that no
                                     single removed or narrowed element explains: two redundant elements each
                                     bring zero records alone and lose records together; all of them or a
                                     random sample written as JSONL for reading
    split --strategy FILE --block B  records the strategy retrieves through B's headings only, and through
                                     its free text only (Bramer et al. 2018, step 11), with samples to read
    recall --strategy FILE --known CSV [--no-headings]
                                     which known records the strategy retrieves, the share with its Wilson
                                     95% interval overall and by set, route and indexing status, and for each
                                     missed record the block that loses it; --no-headings first removes every
                                     heading from the blocks, to show how the free text alone treats records
                                     that are not yet indexed
    control --strategy FILE --query Q [--months 12 | --since YYYY/MM/DD]
                                     the records of a control query (clearly relevant title words) entered in
                                     the last months that the strategy misses, each with the block that loses it
    translate --strategy FILE        the free text of every line in the syntax of Embase (embase.com), EBSCOhost
                                     (CINAHL, APA PsycInfo), Web of Science and Scopus, numbered as the lines
                                     to run; headings, limits and groups that need a heading are listed apart
    known-lines --known CSV          the known-records lines for the same platforms: DOIs in batches for
                                     Embase, Web of Science and Scopus, title phrases of a random sample for
                                     EBSCOhost, which has no DOI field in the method's table
    exports NAME=FILE... [--known CSV]
                                     the final result set of each database as exported from its platform (RIS,
                                     CSV or tab-delimited with a header, Web of Science plain text, or a list of
                                     PMIDs): distinct and unique records per database, the records each pair
                                     shares, and the known records each database retrieved; a comparison of
                                     databases, not the deduplicated count of the PRISMA flow diagram

The known-records CSV has a header with the columns id (a PMID or a DOI), set (for example gate, development,
validation), route (how the record was found) and label (free text); optional doi and title columns save the
lookups of `known-lines` and `exports`.

Global options, before the subcommand: --json prints one JSON object on standard output and the messages on
standard error; --log FILE appends every query sent, with its date, count and translation, to a JSONL file,
the raw material of the search log (PRISMA-S item 13: dates and counts as run).
Exit codes: 0 done, 2 refused (usage, an unreadable strategy or CSV), 3 a source could not be reached.

Network etiquette: an honest User-Agent and tool name, no e-mail address sent; at most three requests a
second to NCBI (ten with a free NCBI API key in the environment variable NCBI_API_KEY, sent only to NCBI and
never printed), one a second to NLM's MeSH and to Crossref (titles of known records PubMed does not hold); up
to two retries after a 429 or 5xx answer. ESearch returns at
most 9,999 PMIDs per query: larger sets are split by entry date ([crdt]) until each part fits.

Requirements: Python 3.10 or later and requests (python -m pip install requests). The script does not import
literature.py, whose import loads the PDF libraries; the shared part is a ten-line throttle.
"""
import argparse
import collections
import csv
import datetime
import html
import json
import math
import os
import random
import re
import sys
import io
import time
import unicodedata
import xml.etree.ElementTree as ET

try:
    import requests
except ImportError:
    print('search_strategy.py needs requests: python -m pip install requests', file=sys.stderr)
    sys.exit(2)

JSON = False        # set by --json
LOG = None          # set by --log: path of the JSONL query log
EUTILS = 'https://eutils.ncbi.nlm.nih.gov/entrez/eutils/'
CROSSREF = 'https://api.crossref.org/works/'
UA = {'User-Agent': 'aldogor-research search_strategy.py (literature search for a systematic review)'}
TOOL = 'aldogor-research'
MAX_IDS = 9999      # ESearch returns at most 9,999 PubMed IDs per query


def say(*parts):
    """A message for the user: standard output, or standard error when --json keeps standard output."""
    print(*parts, file=sys.stderr if JSON else sys.stdout, flush=True)


class Refused(Exception):
    """The command cannot run as asked (usage, an unreadable strategy or CSV). Exit code 2."""


class Unreachable(Exception):
    """A source could not be reached, or answered with an error. Exit code 3."""


# ====================================================================== strategy file
LABEL = re.compile(r'^([A-Za-z][\w-]*)\s*=\s*(.*)$')


def parse_strategy(text):
    """The strategy file as an ordered dict label -> raw query. Continuation lines (starting with whitespace)
    are joined to the line above; blank lines and lines starting with # are ignored."""
    lines, current = collections.OrderedDict(), None
    for n, raw in enumerate(text.splitlines(), 1):
        if not raw.strip() or raw.lstrip().startswith('#'):
            continue
        if raw[0].isspace() and current:
            lines[current] += ' ' + raw.strip()
            continue
        m = LABEL.match(raw.strip())
        if not m:
            raise Refused(f'strategy line {n} is not "label = query": {raw.strip()[:60]}')
        current = m.group(1)
        if current in lines:
            raise Refused(f'strategy label {current} is defined twice')
        lines[current] = m.group(2).strip()
    if not lines:
        raise Refused('the strategy file has no lines')
    return lines


def read_strategy(path):
    try:
        with open(path, encoding='utf-8') as f:
            return parse_strategy(f.read())
    except OSError as e:
        raise Refused(f'cannot read {path}: {e}')


def parenthesised(q):
    """True if the whole query is enclosed in one pair of parentheses."""
    q = q.strip()
    if not (q.startswith('(') and q.endswith(')')):
        return False
    depth, quoted = 0, False
    for i, c in enumerate(q):
        if c == '"':
            quoted = not quoted
        elif not quoted and c == '(':
            depth += 1
        elif not quoted and c == ')':
            depth -= 1
            if depth == 0 and i < len(q) - 1:
                return False
    return True


def wrap(q):
    return q.strip() if parenthesised(q) else f'({q.strip()})'


def expand(lines, label, seen=()):
    """The query of a line with every {other} replaced, recursively, by that line in parentheses."""
    if label not in lines:
        raise Refused(f'no strategy line named {label}')
    if label in seen:
        raise Refused(f'strategy line {label} refers to itself')

    def sub(m):
        return wrap(expand(lines, m.group(1), seen + (label,)))
    return re.sub(r'\{([A-Za-z][\w-]*)\}', sub, lines[label])


def references(lines, label):
    """Labels a line refers to with {label}, in order."""
    return re.findall(r'\{([A-Za-z][\w-]*)\}', lines[label])


def split_top(q, op='OR'):
    """The elements of a query joined by `op` at its top level (outside parentheses and quotes); a query
    enclosed in one pair of parentheses is opened first."""
    q = q.strip()
    if parenthesised(q):
        q = q[1:-1].strip()
    parts, depth, quoted, start, i = [], 0, False, 0, 0
    token = f' {op} '
    while i < len(q):
        c = q[i]
        if c == '"':
            quoted = not quoted
        elif not quoted and c in '([':
            depth += 1
        elif not quoted and c in ')]':
            depth -= 1
        elif not quoted and depth == 0 and q[i:i + len(token)].upper() == token:
            parts.append(q[start:i].strip())
            i += len(token)
            start = i
            continue
        i += 1
    parts.append(q[start:].strip())
    return [p for p in parts if p]


def norm(element):
    """An element compared without case and outer spaces."""
    return re.sub(r'\s+', ' ', element.strip()).lower()


def without(lines, block, term):
    """A copy of the strategy with `term` removed from the OR list of `block`."""
    elements = split_top(lines[block])
    kept = [e for e in elements if norm(e) != norm(term)]
    if len(kept) == len(elements):
        raise Refused(f'{term} is not an element of block {block}: ' + ' | '.join(elements))
    if not kept:
        raise Refused(f'{term} is the only element of block {block}')
    new = collections.OrderedDict(lines)
    new[block] = '(' + ' OR '.join(kept) + ')'
    return new


HEADING = re.compile(r'\[(mesh|mh|majr|mesh terms|mesh:noexp|mh:noexp|majr:noexp|sh|subheading)\]\s*$', re.I)


def is_heading(element):
    """True for a controlled-vocabulary element: a MeSH heading, a major topic or a subheading."""
    return bool(HEADING.search(element.strip()))


def headings_and_text(block_query):
    """(headings, free text) elements of a block."""
    elements = split_top(block_query)
    return [e for e in elements if is_heading(e)], [e for e in elements if not is_heading(e)]


def strip_headings(lines, final):
    """A copy of the strategy whose blocks (the lines the final line refers to, and the ones they refer to)
    keep only their free-text elements."""
    new = collections.OrderedDict(lines)
    todo, done = list(references(lines, final)), set()
    while todo:
        label = todo.pop()
        if label in done:
            continue
        done.add(label)
        if references(lines, label):
            todo.extend(references(lines, label))
            continue
        heads, text = headings_and_text(lines[label])
        if heads and text:
            new[label] = '(' + ' OR '.join(text) + ')'
        elif heads and not text:
            raise Refused(f'block {label} has only headings: without them it would be empty')
    return new


def final_label(lines, line=None):
    return line or next(reversed(lines))


def changed_elements(old, new):
    """(block, element) for every element of a block of the old strategy that the same block of the new one
    lacks: the elements removed, and the old form of those narrowed. Lines that refer to other lines are
    combinations, not blocks, and a block absent from the new strategy is skipped."""
    out = []
    for label, query in old.items():
        if references(old, label) or label not in new:
            continue
        kept = {norm(e) for e in split_top(new[label])}
        out += [(label, e) for e in split_top(query) if norm(e) not in kept]
    return out


# ====================================================================== statistics
def wilson(k, n, z=1.959964):
    """Wilson score interval for k successes in n trials (95% by default); (None, None) when n is 0."""
    if n == 0:
        return None, None
    p = k / n
    d = 1 + z * z / n
    c = p + z * z / (2 * n)
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return max(0.0, (c - h) / d), min(1.0, (c + h) / d)


def share(k, n):
    """'k/n (p%, 95% CI lo-hi%)' with the Wilson interval."""
    if n == 0:
        return '0/0'
    lo, hi = wilson(k, n)
    return f'{k}/{n} ({100 * k / n:.0f}%, 95% CI {100 * lo:.0f}-{100 * hi:.0f}%)'


# ====================================================================== network
class Throttle:
    """At most one call per `gap` seconds."""

    def __init__(self, gap):
        self.gap, self.last = gap, 0.0

    def wait(self):
        dt = time.time() - self.last
        if dt < self.gap:
            time.sleep(self.gap - dt)
        self.last = time.time()


NCBI_KEY = os.environ.get('NCBI_API_KEY', '').strip()
T_NCBI = Throttle(0.11 if NCBI_KEY else 0.35)
T_CROSSREF = Throttle(1.0)


def request(method, url, throttle, **kw):
    """An HTTP request with throttling and up to two retries (after 3 and 6 seconds) on a 429 or 5xx answer or
    a failed connection: NCBI answers 429 when another process of the same machine uses the same rate."""
    r = None
    for attempt in range(3):
        throttle.wait()
        try:
            r = requests.request(method, url, headers=UA, timeout=60, **kw)
        except requests.RequestException:
            r = None
        if r is not None and r.status_code not in (429, 500, 502, 503, 504):
            return r
        time.sleep(3 * (attempt + 1))
    host = url.split('/')[2]
    raise Unreachable(f'{host} did not answer' + (f' (HTTP {r.status_code})' if r is not None else ''))


def eutils(endpoint, **params):
    """POST to an E-utilities endpoint (POST because strategies are long); the API key, when set, is added
    here and nowhere else."""
    params.setdefault('tool', TOOL)
    if NCBI_KEY:
        params['api_key'] = NCBI_KEY
    r = request('POST', EUTILS + endpoint, T_NCBI, data=params)
    if not r.ok:
        raise Unreachable(f'E-utilities {endpoint} answered HTTP {r.status_code}')
    return r


def log(entry):
    """Append one executed query to the --log file."""
    if LOG:
        entry = {'date': datetime.datetime.now().isoformat(timespec='seconds'), **entry}
        with open(LOG, 'a', encoding='utf-8') as f:
            f.write(json.dumps(entry, ensure_ascii=False) + '\n')


def esearch(query, retmax=0, retstart=0, db='pubmed'):
    """ESearch: dict with count, ids, translation, warnings (a dict of lists) and problems (the checks of
    check_translation). An error that ESearch reports in its JSON is raised as Unreachable."""
    r = eutils('esearch.fcgi', db=db, term=query, retmax=retmax, retstart=retstart, retmode='json')
    try:
        res = r.json()['esearchresult']
    except (ValueError, KeyError):
        raise Unreachable('ESearch answered without a result')
    if 'ERROR' in res:
        raise Unreachable(f'ESearch: {res["ERROR"][:300]}')
    out = {'count': int(res.get('count', 0)), 'ids': res.get('idlist', []),
           'translation': res.get('querytranslation', ''),
           'warnings': {k: v for k, v in (res.get('warninglist') or {}).items() if v},
           'errors': {k: v for k, v in (res.get('errorlist') or {}).items() if v}}
    out['problems'] = check_translation(query, out)
    if db == 'pubmed' and retstart == 0:
        log({'db': db, 'query': query, 'count': out['count'], 'translation': out['translation'],
             'problems': out['problems']})
    return out


PROXIMITY = re.compile(r':~\s*\d+\s*\]')


def check_translation(query, res):
    """What PubMed did with the query that the count alone does not show."""
    problems = []
    w, e = res.get('warnings', {}), res.get('errors', {})
    for p in w.get('quotedphrasesnotfound', []):
        problems.append(f'not found, searched as nothing: {p}')
    for p in w.get('phrasesignored', []):
        problems.append(f'ignored: {p}')
    for p in e.get('phrasesnotfound', []):
        problems.append(f'phrase not found: {p}')
    for p in e.get('fieldsnotfound', []):
        problems.append(f'field not found: {p}')
    asked, kept = len(PROXIMITY.findall(query)), len(PROXIMITY.findall(res.get('translation', '')))
    if asked > kept:
        problems.append(f'{asked - kept} proximity search(es) turned into phrase searches: PubMed drops the '
                        'proximity when the phrase is truncated; write the variants out in full')
    for m in w.get('outputmessages', []):
        if 'No items found' not in m:
            problems.append(m)
    return problems


def all_ids(query, start=None, end=None):
    """Every PMID the query retrieves. Above 9,999 the query is split by entry date until each part fits."""
    q = query if start is None else f'({query}) AND ("{start:%Y/%m/%d}"[crdt] : "{end:%Y/%m/%d}"[crdt])'
    res = esearch(q, retmax=MAX_IDS) if start is None else esearch_quiet(q, MAX_IDS)
    if res['count'] <= MAX_IDS:
        return res['ids']
    if start is None:
        start, end = datetime.date(1800, 1, 1), datetime.date.today() + datetime.timedelta(days=1)
    if start >= end:
        raise Unreachable(f'more than {MAX_IDS} records on {start}: cannot list them through ESearch')
    mid = start + (end - start) // 2
    return all_ids(query, start, mid) + all_ids(query, mid + datetime.timedelta(days=1), end)


def esearch_quiet(query, retmax):
    """ESearch for a part of a query (not logged as a query of the strategy)."""
    global LOG
    saved, LOG = LOG, None
    try:
        return esearch(query, retmax=retmax)
    finally:
        LOG = saved


def efetch(pmids):
    """PubMed records as dicts, in batches of 200."""
    out = []
    pmids = [str(p) for p in pmids]
    for i in range(0, len(pmids), 200):
        r = eutils('efetch.fcgi', db='pubmed', id=','.join(pmids[i:i + 200]), retmode='xml')
        out.extend(parse_pubmed_xml(r.content))
    return out


def text_of(el):
    return ' '.join(''.join(el.itertext()).split()) if el is not None else ''


def parse_pubmed_xml(content):
    """PubMed XML (efetch) as a list of dicts."""
    root = ET.fromstring(content)
    out = []
    for art in root.iter('PubmedArticle'):
        mc = art.find('MedlineCitation')
        a = mc.find('Article')
        abstract = ' '.join(text_of(t) for t in a.findall('Abstract/AbstractText'))
        mesh = []
        for mh in mc.findall('MeshHeadingList/MeshHeading'):
            d = mh.find('DescriptorName')
            mesh.append({'heading': text_of(d), 'ui': d.get('UI'), 'major': d.get('MajorTopicYN') == 'Y',
                         'qualifiers': [text_of(q) for q in mh.findall('QualifierName')]})
        year = text_of(a.find('Journal/JournalIssue/PubDate/Year')) or \
            text_of(a.find('Journal/JournalIssue/PubDate/MedlineDate'))[:4]
        doi = ''
        for aid in art.findall('PubmedData/ArticleIdList/ArticleId'):
            if aid.get('IdType') == 'doi':
                doi = text_of(aid).lower()
        out.append({
            'pmid': text_of(mc.find('PMID')),
            'status': mc.get('Status', ''),       # MEDLINE, PubMed-not-MEDLINE, In-Process, In-Data-Review...
            'title': text_of(a.find('ArticleTitle')),
            'abstract': abstract,
            'year': year,
            'journal': text_of(a.find('Journal/Title')),
            'doi': doi,
            'language': [text_of(x) for x in a.findall('Language')],
            'publication_types': [text_of(x) for x in a.findall('PublicationTypeList/PublicationType')],
            'mesh': mesh,
            'keywords': [text_of(k) for k in mc.findall('KeywordList/Keyword')],
        })
    return out


def write_jsonl(records, path):
    with open(path, 'w', encoding='utf-8') as f:
        for r in records:
            f.write(json.dumps(r, ensure_ascii=False) + '\n')


def read_jsonl(path):
    try:
        with open(path, encoding='utf-8') as f:
            return [json.loads(line) for line in f if line.strip()]
    except (OSError, ValueError) as e:
        raise Refused(f'cannot read {path}: {e}')


# ====================================================================== known records
DOI = re.compile(r'^10\.\d{4,9}/\S+$')


def read_known(path):
    """Rows of the known-records CSV, each with id, set, route and label."""
    try:
        with open(path, encoding='utf-8-sig', newline='') as f:
            rows = list(csv.DictReader(f))
    except OSError as e:
        raise Refused(f'cannot read {path}: {e}')
    if not rows or 'id' not in rows[0]:
        raise Refused(f'{path} needs a header with the columns id, set, route, label')
    for r in rows:
        r['id'] = (r.get('id') or '').strip()
        for k in ('set', 'route', 'label'):
            r[k] = (r.get(k) or '').strip()
    return [r for r in rows if r['id']]


def to_pmid(identifier):
    """PMID of a known record given as PMID or DOI; '' when PubMed does not hold it."""
    if identifier.isdigit():
        return identifier
    doi = identifier.lower().removeprefix('https://doi.org/')
    if not DOI.match(doi):
        raise Refused(f'{identifier} is neither a PMID nor a DOI')
    res = esearch_quiet(f'"{doi}"[doi]', 5)
    return res['ids'][0] if res['count'] == 1 else ''


def retrieved_among(query, pmids):
    """The PMIDs, among `pmids`, that the query retrieves."""
    found = set()
    pmids = list(pmids)
    for i in range(0, len(pmids), 200):
        chunk = pmids[i:i + 200]
        q = f'({query}) AND (' + ' OR '.join(f'{p}[uid]' for p in chunk) + ')'
        found.update(esearch_quiet(q, MAX_IDS)['ids'])
    return found


def existing(pmids):
    """The PMIDs, among `pmids`, that exist in PubMed."""
    return retrieved_among('all[sb]', pmids)


def losing_blocks(lines, final, missed):
    """For each PMID in `missed`, the lines the final line refers to that do not retrieve it, joined by commas,
    or 'limits of the final line' when every one of them retrieves it."""
    blocks = references(lines, final)
    in_block = {b: retrieved_among(expand(lines, b), missed) for b in blocks} if missed else {}
    out = {}
    for p in missed:
        lost = [b for b in blocks if p not in in_block[b]]
        out[p] = ', '.join(lost) if lost else 'limits of the final line'
    return out


def complete_known(rows):
    """Fill each known record's doi, pmid and title from the CSV's own columns, or else from PubMed (PMIDs, and
    DOIs that PubMed holds) and, for the title of a DOI PubMed lacks, from Crossref. Other identifiers
    (OpenAlex) are not looked up; such a record keeps what the CSV gives, possibly nothing."""
    for r in rows:
        r['doi'] = clean_doi(r.get('doi')) or clean_doi(r['id'])
        r['pmid'] = r['id'] if r['id'].isdigit() else re.sub(r'\D', '', r.get('pmid') or '')
        r['title'] = (r.get('title') or '').strip()
    need = [r for r in rows if (r['id'].isdigit() or clean_doi(r['id'])) and not (r['title'] and r['doi'])]
    for r in need:
        r['pmid'] = r['pmid'] or to_pmid(r['id'])
    fetched = {x['pmid']: x for x in efetch(dict.fromkeys(r['pmid'] for r in need if r['pmid']))} if need else {}
    for r in need:
        rec = fetched.get(r['pmid'], {})
        r['doi'] = r['doi'] or rec.get('doi', '')
        r['title'] = r['title'] or rec.get('title', '') or (crossref_title(r['doi']) if r['doi'] else '')
    return rows


def crossref_title(doi):
    """The title Crossref holds for a DOI that PubMed lacks (records of education and other journals outside
    PubMed), '' when Crossref has none."""
    r = request('GET', CROSSREF + requests.utils.quote(doi, safe='/'), T_CROSSREF)
    if r.status_code == 404:
        return ''
    if not r.ok:
        raise Unreachable(f'Crossref answered HTTP {r.status_code}')
    titles = r.json().get('message', {}).get('title') or ['']
    return ' '.join(html.unescape(re.sub(r'<[^>]+>', '', titles[0])).split())


def title_phrase(title, words=8):
    """The opening words of a title, up to its first punctuation mark and at most `words` of them, for a title
    search where DOIs cannot be searched; '' when fewer than three words remain, since a shorter phrase
    retrieves other records too. A word with an apostrophe or other inner mark ends the phrase, because
    platforms index such words differently."""
    out = []
    for w in re.split(r'[:?!.;,()\[\]"]', title)[0].split():
        if not re.fullmatch(r'[\w-]+', w):
            break
        out.append(w)
        if len(out) == words:
            break
    return ' '.join(out) if len(out) >= 3 else ''


# ====================================================================== frequency analysis
STOP = set('''a about above after again against all also am an and any are as at be because been before being
below between both but by can could did do does doing down during each few for from further had has have having
he her here hers him his how i if in into is it its itself just me more most my no nor not now of off on once
only or other our out over own same she should so some such than that the their them then there these they
this those through to too under until up very was we were what when where which while who whom why will with
would you your we've there's it's using used use based study studies results result conclusion conclusions
methods method background objective objectives aim aims however among within across'''.split())
TOKEN = re.compile(r"[a-z0-9]+(?:[-'][a-z0-9]+)*")


def tokens(text):
    return TOKEN.findall((text or '').lower())


def features(record):
    """The sets of words, two-word phrases, MeSH headings and author keywords of a record."""
    toks = tokens(record.get('title', '') + ' ' + record.get('abstract', ''))
    words = {t for t in toks if t not in STOP and not t.isdigit() and len(t) > 1}
    pairs = {f'{a} {b}' for a, b in zip(toks, toks[1:])
             if a not in STOP and b not in STOP and not a.isdigit() and not b.isdigit()}
    mesh = {m['heading'] for m in record.get('mesh', [])}
    keys = {k.lower().strip() for k in record.get('keywords', []) if k.strip()}
    return {'word': words, 'phrase': pairs, 'mesh': mesh, 'keyword': keys}


def frequencies(dev, background, min_dev=0.2, max_bg=0.02, top=60):
    """For each kind of feature, rows (feature, dev count, dev share, background share, meets) sorted by dev
    share: `meets` is True when the feature is in at least min_dev of the development records and at most
    max_bg of the background (the thresholds of Hausner et al. 2012)."""
    out = {}
    fd = [features(r) for r in dev]
    fb = [features(r) for r in background]
    for kind in ('word', 'phrase', 'mesh', 'keyword'):
        cd = collections.Counter(x for f in fd for x in f[kind])
        cb = collections.Counter(x for f in fb for x in f[kind])
        rows = []
        for feat, n in cd.items():
            if n < 2 and len(dev) >= 10:
                continue
            ds, bs = n / len(dev), (cb[feat] / len(background) if background else 0.0)
            rows.append({'feature': feat, 'dev': n, 'dev_share': round(ds, 3), 'bg_share': round(bs, 4),
                         'meets': ds >= min_dev and bs <= max_bg})
        rows.sort(key=lambda r: (-r['dev_share'], r['bg_share'], r['feature']))
        out[kind] = rows[:top]
    return out


# ====================================================================== MeSH
def mesh_lookup(label):
    """A heading looked up in MeSH through E-utilities (db=mesh, which maps entry terms to their descriptor).
    Returns a dict: status ('descriptor', 'entry term', 'not found'), the descriptor and its data."""
    label = label.strip().strip('"')
    label = re.sub(r'\[[^\]]*\]$', '', label).strip().strip('"')
    res = esearch_quiet_db(f'"{label}"[MH]', 'mesh')
    if res['count'] == 0:
        return {'label': label, 'status': 'not found'}
    r = eutils('esummary.fcgi', db='mesh', id=','.join(res['ids'][:5]), retmode='json').json()['result']
    recs = [r[u] for u in r.get('uids', [])]
    exact = [x for x in recs if x.get('ds_meshterms') and x['ds_meshterms'][0].lower() == label.lower()]
    entry = [x for x in recs if any(t.lower() == label.lower() for t in x.get('ds_meshterms', []))]
    if not (exact or entry):
        # MeSH matched the words somewhere else in a record (a scope note, a related term): not a heading
        return {'label': label, 'status': 'not found',
                'scope_note': 'MeSH records mentioning it: ' + '; '.join(
                    x['ds_meshterms'][0] for x in recs if x.get('ds_meshterms'))}
    rec = (exact or entry)[0]
    status = 'descriptor' if exact else 'entry term'
    heading = rec['ds_meshterms'][0] if rec.get('ds_meshterms') else ''
    trees = [x.get('treenum', '') for x in rec.get('ds_idxlinks', [])]
    narrower = any(x.get('children') for x in rec.get('ds_idxlinks', []))
    out = {'label': label, 'status': status, 'descriptor': heading, 'ui': rec.get('ds_meshui', ''),
           'record_type': rec.get('ds_recordtype', ''), 'year_introduced': rec.get('ds_yearintroduced', ''),
           'trees': trees, 'narrower': narrower, 'entry_terms': rec.get('ds_meshterms', [])[1:],
           'previous_indexing': rec.get('ds_previousindexing', []),
           'scope_note': ' '.join((rec.get('ds_scopenote') or '').split())}
    if heading:
        out['pubmed_exploded'] = esearch_quiet(f'"{heading}"[Mesh]', 0)['count']
        out['pubmed_not_exploded'] = esearch_quiet(f'"{heading}"[Mesh:NoExp]', 0)['count']
    return out


def esearch_quiet_db(query, db):
    r = eutils('esearch.fcgi', db=db, term=query, retmax=20, retmode='json')
    res = r.json()['esearchresult']
    return {'count': int(res.get('count', 0)), 'ids': res.get('idlist', [])}


# ====================================================================== exports
# The final result set of each database, exported from the platform, compared on the known records and across
# databases. Records are the same when they share a DOI, a PMID or a title key.
def title_words(title):
    """A title as lower-case ASCII words: HTML entities decoded, accents removed, punctuation as spaces."""
    t = unicodedata.normalize('NFKD', html.unescape(title or '')).encode('ascii', 'ignore').decode().lower()
    return re.sub(r'[^a-z0-9 ]', ' ', t).split()


def title_key(title):
    """The words of a title joined, as a matching key; '' for titles of fewer than four words, which would
    match unrelated records."""
    words = title_words(title)
    return ' '.join(words) if len(words) >= 4 else ''


def clean_doi(value):
    """A DOI in lower case without its resolver prefix; '' when the value is not a DOI."""
    d = (value or '').strip().lower()
    for prefix in ('https://doi.org/', 'http://doi.org/', 'https://dx.doi.org/', 'http://dx.doi.org/', 'doi:'):
        d = d.removeprefix(prefix)
    return d.strip() if DOI.match(d.strip()) else ''


RIS_TAG = re.compile(r'^([A-Z][A-Z0-9])  -(?: (.*))?$')      # RIS: 'TI  - text'
WOS_TAG = re.compile(r'^([A-Z][A-Z0-9]) (.*)$')              # Web of Science plain text: 'TI text'
COLUMNS = {'title': ('title', 'article title', 'document title', 'ti', 't1'),
           'doi': ('doi', 'di', 'do'), 'pmid': ('pubmed id', 'pmid', 'pm')}


def tagged_records(lines, pattern, tags):
    """Records of a tagged export (RIS, Web of Science plain text): the first value of each tag, continuation
    lines joined to it; a record ends at the tag ER."""
    out, rec, last = [], {}, None
    for line in lines:
        if line.strip() == 'ER' or line.startswith('ER '):
            out.append(rec)
            rec, last = {}, None
            continue
        m = pattern.match(line)
        if m:
            last = m.group(1)
            if last not in rec:
                rec[last] = (m.group(2) or '').strip()
            else:
                last = None
        elif last and line.startswith(' ') and line.strip():
            rec[last] += ' ' + line.strip()
    if rec:
        out.append(rec)
    return [{'title': next((r[t] for t in tags['title'] if r.get(t)), ''),
             'doi': clean_doi(next((r[t] for t in tags['doi'] if r.get(t)), '')),
             'pmid': re.sub(r'\D', '', next((r[t] for t in tags['pmid'] if r.get(t)), ''))} for r in out if r]


def parse_export(text, name=''):
    """Records of an export as dicts with title, doi and pmid ('' when absent). Recognises RIS, Web of Science
    plain text, CSV or tab-delimited text with a header row, and a list of PMIDs, one per line."""
    lines = text.splitlines()
    body = [line for line in lines if line.strip()]
    if not body:
        return []
    if all(line.strip().isdigit() for line in body):
        return [{'title': '', 'doi': '', 'pmid': line.strip()} for line in body]
    if any(RIS_TAG.match(line) for line in body[:30]):
        return tagged_records(lines, RIS_TAG, {'title': ('TI', 'T1'), 'doi': ('DO',), 'pmid': ()})
    if body[0].startswith(('FN ', 'VR ', 'PT ')):
        return tagged_records(lines, WOS_TAG, {'title': ('TI',), 'doi': ('DI',), 'pmid': ('PM',)})
    rows = list(csv.DictReader(io.StringIO(text), delimiter='\t' if '\t' in body[0] else ','))
    if not rows:
        return []
    header = {k.strip().lower(): k for k in rows[0] if k}
    col = {key: next((header[c] for c in names if c in header), None) for key, names in COLUMNS.items()}
    if not col['title'] and not col['doi']:
        raise Refused(f'{name}: no title or DOI column among ' + ', '.join(header))
    return [{'title': (r.get(col['title']) or '').strip() if col['title'] else '',
             'doi': clean_doi(r.get(col['doi'])) if col['doi'] else '',
             'pmid': re.sub(r'\D', '', r.get(col['pmid']) or '') if col['pmid'] else ''} for r in rows]


def read_export(path):
    try:
        with open(path, encoding='utf-8-sig', errors='replace') as f:
            return parse_export(f.read(), path)
    except OSError as e:
        raise Refused(f'cannot read {path}: {e}')


def record_keys(r):
    """The matching keys of a record: its DOI, PMID and title key, those it has."""
    keys = []
    if r.get('doi'):
        keys.append('doi:' + r['doi'])
    if r.get('pmid'):
        keys.append('pmid:' + r['pmid'])
    if title_key(r.get('title', '')):
        keys.append('title:' + title_key(r['title']))
    return keys


class Clusters:
    """Records grouped as one when they share any key (union-find over the keys)."""

    def __init__(self):
        self.parent, self.owner = [], {}

    def find(self, i):
        while self.parent[i] != i:
            self.parent[i] = self.parent[self.parent[i]]
            i = self.parent[i]
        return i

    def add(self, keys):
        """A new record with these keys; its cluster joins every cluster that already holds one of them."""
        cid = len(self.parent)
        self.parent.append(cid)
        for k in keys:
            if k in self.owner:
                self.parent[self.find(self.owner[k])] = self.find(cid)
            else:
                self.owner[k] = cid
        return cid

    def of(self, keys):
        """The cluster holding any of these keys, or None."""
        return next((self.find(self.owner[k]) for k in keys if k in self.owner), None)


def compare_exports(exports, known):
    """{database: records} and the known records as (per-database rows, overlap, union size, known rows)."""
    clusters, members = Clusters(), []
    for db, recs in exports.items():
        for r in recs:
            keys = record_keys(r)
            members.append((db, clusters.add(keys) if keys else None))
    held = collections.defaultdict(set)              # cluster -> databases that hold it
    for db, cid in members:
        if cid is not None:
            held[clusters.find(cid)].add(db)
    rows_known = []
    for k in known:
        cid = clusters.of(record_keys(k))
        rows_known.append({**k, 'databases': sorted(held.get(cid, set())) if cid is not None else []})
    rows = []
    for db, recs in exports.items():
        mine = {c for c, dbs in held.items() if db in dbs}
        found = [k for k in rows_known if db in k['databases']]
        rows.append({'database': db, 'records': len(recs),
                     'no_identifier': sum(1 for d, c in members if d == db and c is None),
                     'distinct': len(mine), 'unique': sum(1 for c in mine if held[c] == {db}),
                     'known': share(len(found), len(known)),
                     'known_unique': sum(1 for k in found if k['databases'] == [db])})
    names = list(exports)
    overlap = [{'database': a, **{b: sum(1 for dbs in held.values() if a in dbs and b in dbs) for b in names}}
               for a in names]
    return rows, overlap, len(held), rows_known


# ====================================================================== translation
# The free text of a PubMed strategy in the syntax of the platforms of the method's table (references/
# search-strategies.md). Headings never translate: they enter after their lookup in each thesaurus.
PLATFORMS = collections.OrderedDict([('embase', 'Embase (embase.com)'), ('ebsco', 'EBSCOhost (CINAHL, APA PsycInfo)'),
                                     ('wos', 'Web of Science Core Collection'), ('scopus', 'Scopus')])
LEAF = re.compile(r'^(?P<t>"[^"]+"|[^\s()"\[\]]+)\[(?P<f>[^\]]+)\]$')
REF = re.compile(r'^\{([A-Za-z][\w-]*)\}$')
TEXT_FIELDS = {'tiab': 'tiab', 'title/abstract': 'tiab', 'ti': 'ti', 'title': 'ti', 'ab': 'ab',
               'abstract': 'ab'}
NOT_OP = {'embase': ' NOT ', 'ebsco': ' NOT ', 'wos': ' NOT ', 'scopus': ' AND NOT '}
NEAR = {'embase': ' NEAR/{n} ', 'ebsco': ' N{n} ', 'wos': ' NEAR/{n} ', 'scopus': ' W/{n} '}


def leaf(element):
    """One element as (kind, field, text, distance): kind 'text' (a free-text word or phrase in title,
    abstract or both, with distance set for a proximity search), 'heading', 'limit' (any other field), or
    'unfielded'; None for a group."""
    e = element.strip()
    if is_heading(e):
        return ('heading', '', e, None)
    m = LEAF.match(e)
    if not m:
        return ('unfielded', '', e, None) if not re.search(r'[\s()]', e) else None
    field, text = m['f'].strip().lower(), m['t'].strip('"')
    prox = re.fullmatch(r'(.+):~(\d+)', field)
    base = TEXT_FIELDS.get(prox.group(1) if prox else field)
    if not base:
        return ('limit', '', e, None)
    return ('text', base, text, int(prox.group(2)) if prox else None)


def platform_term(text, distance, platform):
    """A word or phrase in a platform's syntax: phrases quoted (single quotes in Embase), proximity written
    with the platform's operator between each pair of words."""
    if distance is not None:
        return NEAR[platform].format(n=distance).join(text.split())
    if ' ' not in text:
        return text
    return f"'{text}'" if platform == 'embase' else f'"{text}"'


def field_group(terms, field, platform):
    """Terms of one field joined by OR, in the platform's field syntax."""
    body = ' OR '.join(terms)
    if platform == 'embase':
        return f'({body}):' + {'tiab': 'ti,ab,kw', 'ti': 'ti', 'ab': 'ab'}[field]
    if platform == 'ebsco':
        return f'(TI ({body}) OR AB ({body}))' if field == 'tiab' else f'{field.upper()} ({body})'
    if platform == 'wos':
        return {'tiab': 'TS', 'ti': 'TI', 'ab': 'AB'}[field] + f'=({body})'
    return {'tiab': 'TITLE-ABS-KEY', 'ti': 'TITLE', 'ab': 'ABS'}[field] + f'({body})'


def only_limits(expr, lines):
    """True when every element of the expression, following {label} references, is a limit."""
    m = REF.match(expr.strip())
    if m:
        return only_limits(lines[m.group(1)], lines)
    for op in ('OR', 'AND', 'NOT'):
        parts = split_top(expr, op)
        if len(parts) > 1:
            return all(only_limits(p, lines) for p in parts)
    if parenthesised(expr):
        return only_limits(expr.strip()[1:-1], lines)
    lf = leaf(expr)
    return bool(lf) and lf[0] == 'limit'


def translate_expr(expr, platform, lines, refs, notes):
    """The free text of a PubMed expression in a platform's syntax, '' when nothing translates. In an OR list
    headings are left out (to look up in the platform's thesaurus); in an AND or NOT a limit is left out (it is
    set on the platform), and a part that is empty for any other reason leaves the whole group out, to be
    written by hand, since dropping it would change what the group retrieves. {label} becomes refs[label].
    What is left out goes into notes."""
    expr = expr.strip()
    m = REF.match(expr)
    if m:
        return refs.get(m.group(1), '')
    or_parts = split_top(expr, 'OR')
    if len(or_parts) > 1:
        if any(len(split_top(p, 'AND')) > 1 or len(split_top(p, 'NOT')) > 1
               for p in or_parts if not parenthesised(p)):
            raise Refused(f'OR mixed with AND or NOT without parentheses (PubMed reads them left to right): '
                          f'{expr[:80]}')
        groups, others = collections.OrderedDict(), []
        for p in or_parts:
            lf = leaf(p)
            if lf and lf[0] == 'text':
                key = (lf[1], len(groups)) if lf[3] is not None else (lf[1], -1)
                groups.setdefault(key, []).append(platform_term(lf[2], lf[3], platform))
                check_truncation(lf[2], notes)
                if lf[3] is not None:
                    notes['problems'].add(f'proximity {p}: each platform counts the distance in its own way; '
                                          'check its help')
            else:
                t = translate_expr(p, platform, lines, refs, notes)
                if t:
                    others.append(t)
        pieces = [field_group(ts, f, platform) for (f, _), ts in groups.items()] + others
        if len(pieces) < 2:
            return pieces[0] if pieces else ''
        return '(' + ' OR '.join(pieces) + ')'
    for op in ('AND', 'NOT'):
        parts = split_top(expr, op)
        if len(parts) > 1:
            out = []
            for i, p in enumerate(parts):
                t = translate_expr(p, platform, lines, refs, notes)
                if t:
                    out.append((i, t))
                elif only_limits(p, lines):
                    continue                      # its elements were noted as limits when translated
                else:
                    notes['by_hand'].add(expr)
                    return ''
            if not out:
                return ''
            if out[0][0] != 0 and op == 'NOT':
                notes['by_hand'].add(expr)        # the first part of a NOT is what the rest is taken from
                return ''
            joiner = NOT_OP[platform] if op == 'NOT' else ' AND '
            text = joiner.join(t for _, t in out)
            return f'({text})' if len(out) > 1 else text
    if parenthesised(expr):
        return translate_expr(expr[1:-1], platform, lines, refs, notes)
    lf = leaf(expr)
    if lf is None:
        notes['by_hand'].add(expr)
        return ''
    kind, field, text, distance = lf
    if kind == 'text':
        check_truncation(text, notes)
        return field_group([platform_term(text, distance, platform)], field, platform)
    if kind == 'heading':
        notes['headings'].add(expr)
    elif kind == 'limit':
        notes['limits'].add(expr)
    else:
        notes['problems'].add(f'{expr} has no field: PubMed searches it in all fields; give it one')
    return ''


def check_truncation(text, notes):
    """Embase, EBSCOhost and Scopus need at least three letters before a truncation mark."""
    for w in text.split():
        if '*' in w and len(re.sub(r'[^\w]', '', w.split('*')[0])) < 3:
            notes['problems'].add(f'{w}: fewer than three letters before *, which Embase, EBSCOhost and Scopus '
                                  'refuse or expand differently')


def translate_strategy(lines):
    """Every line of the strategy for every platform, as {platform: [(number, label, query)]}, and the notes:
    headings to look up, limits to set on the platform, groups to write by hand, problems. A line that refers
    to others uses their numbers (#n in Embase and Web of Science, Sn in EBSCOhost); in Scopus the lines are
    written out in full inside it."""
    out = collections.OrderedDict()
    notes = {'headings': set(), 'limits': set(), 'by_hand': set(), 'problems': set()}
    for platform in PLATFORMS:
        refs, rows = {}, []
        for label in lines:
            text = translate_expr(lines[label], platform, lines, refs, notes)
            if not text:
                refs[label] = ''
                continue
            n = len(rows) + 1
            rows.append((n, label, text))
            refs[label] = text if platform == 'scopus' else (f'S{n}' if platform == 'ebsco' else f'#{n}')
            if platform == 'scopus' and not text.startswith('('):
                refs[label] = f'({text})'
        out[platform] = rows
    return out, {k: sorted(v) for k, v in notes.items()}


# ====================================================================== commands
def print_table(rows, cols):
    """A Markdown table on standard output (or standard error under --json)."""
    say('| ' + ' | '.join(cols) + ' |')
    say('|' + '|'.join('---' for _ in cols) + '|')
    for r in rows:
        say('| ' + ' | '.join(str(r.get(c, '')).replace('|', '/') for c in cols) + ' |')


def cmd_run(a):
    if a.strategy:
        lines = read_strategy(a.strategy)
        out = []
        for i, label in enumerate(lines, 1):
            res = esearch(expand(lines, label))
            out.append({'n': i, 'line': label, 'count': res['count'], 'problems': '; '.join(res['problems'])})
        say(f'PubMed, {datetime.date.today():%d %B %Y}')
        print_table(out, ['n', 'line', 'count', 'problems'])
        if a.translation:
            say('\nTranslation of the last line:\n' + res['translation'])
        return {'date': str(datetime.date.today()), 'lines': out, 'translation': res['translation']}
    if not a.query:
        raise Refused('run needs a QUERY or --strategy FILE')
    res = esearch(a.query)
    say(f'{res["count"]} records ({datetime.date.today()})')
    say('Translation: ' + res['translation'])
    for p in res['problems']:
        say('Problem: ' + p)
    return {k: res[k] for k in ('count', 'translation', 'problems')}


def known_pmids(path):
    rows = read_known(path)
    for r in rows:
        r['pmid'] = to_pmid(r['id'])
    return rows


def cmd_fetch(a):
    pmids = list(a.pmids)
    if a.known:
        pmids += [r['pmid'] for r in known_pmids(a.known) if r['pmid']]
    if not pmids:
        raise Refused('fetch needs PMIDs or --known CSV')
    recs = efetch(dict.fromkeys(pmids))
    write_jsonl(recs, a.out)
    say(f'{len(recs)} records written to {a.out}')
    return {'records': len(recs), 'out': a.out}


def cmd_background(a):
    rng = random.Random(a.seed)
    start = datetime.datetime.strptime(a.start, '%Y/%m/%d').date()
    end = datetime.datetime.strptime(a.end, '%Y/%m/%d').date()
    span = (end - start).days + 1
    days = sorted(rng.sample(range(span), min(a.days, span)))
    pool = []
    for d in days:
        day = start + datetime.timedelta(days=d)
        pool += esearch_quiet(f'({a.query}) AND "{day:%Y/%m/%d}"[crdt]', MAX_IDS)['ids']
    chosen = rng.sample(pool, min(a.n, len(pool)))
    recs = efetch(chosen)
    write_jsonl(recs, a.out)
    say(f'{len(recs)} records from {len(days)} random entry dates between {a.start} and {a.end} '
        f'(query {a.query}, seed {a.seed}, pool {len(pool)}) written to {a.out}')
    return {'records': len(recs), 'days': len(days), 'pool': len(pool), 'seed': a.seed, 'out': a.out}


def cmd_freq(a):
    dev, bg = read_jsonl(a.dev), read_jsonl(a.background)
    out = frequencies(dev, bg, a.min_dev, a.max_bg, a.top)
    say(f'Development records: {len(dev)}; background records: {len(bg)}; '
        f'thresholds: at least {a.min_dev:.0%} of development, at most {a.max_bg:.0%} of background')
    for kind, rows in out.items():
        say(f'\n## {kind}')
        print_table(rows, ['feature', 'dev', 'dev_share', 'bg_share', 'meets'])
    return {'dev': len(dev), 'background': len(bg), 'tables': out}


def cmd_mesh(a):
    out = [mesh_lookup(t) for t in a.labels]
    print_table([{**r, 'trees': ' '.join(r.get('trees', [])), 'narrower': 'yes' if r.get('narrower') else
                  ('no' if r['status'] != 'not found' else '')} for r in out],
                ['label', 'status', 'descriptor', 'ui', 'year_introduced', 'trees', 'narrower',
                 'pubmed_exploded', 'pubmed_not_exploded'])
    for r in out:
        if r.get('scope_note') or r.get('previous_indexing'):
            say(f'\n{r.get("descriptor") or r["label"]}: {r.get("scope_note", "")}')
            if r.get('previous_indexing'):
                say('  previous indexing: ' + '; '.join(r['previous_indexing']))
            if r.get('entry_terms'):
                say('  entry terms: ' + '; '.join(r['entry_terms']))
    return {'headings': out}


def pick(ids, read, sample, rng):
    """All of `ids` when they are at most `read`, else a random sample of `sample` (all of them when fewer)."""
    ids = list(ids)
    return ids if len(ids) <= read else rng.sample(ids, min(sample, len(ids)))


def sample_bound(listed, total):
    """The sentence on what a sample with no eligible record still allows: the Wilson 95% upper bound."""
    hi = wilson(0, listed)[1]
    return (f'With 0 eligible in the sample, the eligible share could still be up to {100 * hi:.1f}% (Wilson '
            f'95% upper bound), that is up to {math.floor(hi * total)} of the {total} records.')


def read_sample(query, count, read, sample, rng, out_path):
    """All records of the query when they are at most `read`, else a random sample of `sample` (all of them
    when they are fewer), written as JSONL and listed by title."""
    ids = all_ids(query) if count else []
    chosen = pick(ids, read, sample, rng)
    recs = efetch(chosen) if chosen else []
    if out_path:
        write_jsonl(recs, out_path)
    return recs


def cmd_unique(a):
    lines = read_strategy(a.strategy)
    final = final_label(lines, a.line)
    if a.block not in lines:
        raise Refused(f'no strategy line named {a.block}')
    full = expand(lines, final)
    if a.each:
        rows = []
        for term in split_top(lines[a.block]):
            q = f'{wrap(full)} NOT {wrap(expand(without(lines, a.block, term), final))}'
            rows.append({'element': term, 'unique': esearch(q)['count']})
        say(f'Records each element of {a.block} alone brings into {final} ({datetime.date.today()}):')
        print_table(rows, ['element', 'unique'])
        return {'block': a.block, 'elements': rows}
    if not a.term:
        raise Refused('unique needs --term or --each')
    q = f'{wrap(full)} NOT {wrap(expand(without(lines, a.block, a.term), final))}'
    res = esearch(q)
    rng = random.Random(a.seed)
    recs = read_sample(q, res['count'], a.read, a.sample, rng, a.out)
    read_all = res['count'] <= a.read
    say(f'{a.term} alone brings {res["count"]} records into {final} ({datetime.date.today()}); '
        + (f'all {len(recs)} listed' if read_all else f'random sample of {len(recs)} (seed {a.seed}) listed')
        + (f' and written to {a.out}' if a.out else ''))
    print_table(recs, ['pmid', 'year', 'title'])
    if not read_all:
        say(sample_bound(len(recs), res['count']))
    return {'term': a.term, 'unique': res['count'], 'listed': len(recs), 'all': read_all,
            'query': q, 'out': a.out}


def cmd_joint(a):
    old, new = read_strategy(a.old), read_strategy(a.new)
    final_old, final_new = final_label(old, a.line), final_label(new, a.line)
    q_old = wrap(expand(old, final_old))
    lost = set(all_ids(f'{q_old} NOT {wrap(expand(new, final_new))}'))
    rows, explained, whole = [], set(), []
    for block, element in changed_elements(old, new):
        if len(split_top(old[block])) == 1:
            whole.append(block)        # a one-element line changed as a whole: its losses count as joint
            continue
        alone = set(all_ids(f'{q_old} NOT {wrap(expand(without(old, block, element), final_old))}'))
        explained |= alone
        rows.append({'block': block, 'element': element, 'alone': len(alone), 'lost': len(alone & lost)})
    joint = sorted(lost - explained, key=int)
    chosen = pick(joint, a.read, a.sample, random.Random(a.seed))
    recs = efetch(chosen) if chosen else []
    if a.out:
        write_jsonl(recs, a.out)
    read_all = len(chosen) == len(joint)
    say(f'{a.old} retrieves {len(lost)} records that {a.new} does not ({datetime.date.today()}). '
        'Removed or narrowed elements, with the records each alone brings into the old version and how many '
        'of the lost ones it explains:')
    print_table(rows, ['block', 'element', 'alone', 'lost'])
    if whole:
        say('Lines of one element changed as a whole, whose losses count as joint: ' + ', '.join(whole))
    say(f'\n{len(joint)} lost records no single element explains; '
        + (f'all {len(recs)} listed' if read_all else f'random sample of {len(recs)} (seed {a.seed}) listed')
        + (f' and written to {a.out}' if a.out else ''))
    print_table(recs, ['pmid', 'year', 'title'])
    if not read_all:
        say(sample_bound(len(recs), len(joint)))
    return {'lost': len(lost), 'elements': rows, 'whole_lines': whole, 'joint': len(joint),
            'listed': len(recs), 'all': read_all, 'out': a.out}


def cmd_control(a):
    lines = read_strategy(a.strategy)
    final = final_label(lines, a.line)
    today = datetime.date.today()
    since = (datetime.datetime.strptime(a.since, '%Y/%m/%d').date() if a.since
             else today - datetime.timedelta(days=round(30.4 * a.months)))
    control = f'({a.query}) AND ("{since:%Y/%m/%d}"[crdt] : "{today:%Y/%m/%d}"[crdt])'
    count = esearch(control)['count']
    missed = all_ids(f'{wrap(control)} NOT {wrap(expand(lines, final))}')
    chosen = pick(missed, a.read, a.sample, random.Random(a.seed))
    lost_by = losing_blocks(lines, final, chosen)
    recs = efetch(chosen) if chosen else []
    for r in recs:
        r['lost_by'] = lost_by.get(r['pmid'], '')
    if a.out:
        write_jsonl(recs, a.out)
    say(f'Control query, records entered from {since:%Y/%m/%d} to {today:%Y/%m/%d}: {count}; missed by {final}: '
        f'{len(missed)}' + ('' if len(chosen) == len(missed) else f', random sample of {len(chosen)} '
                            f'(seed {a.seed}) listed') + (f'; written to {a.out}' if a.out else ''))
    print_table(recs, ['pmid', 'year', 'lost_by', 'title'])
    return {'query': control, 'count': count, 'missed': len(missed), 'records': [
        {k: r.get(k, '') for k in ('pmid', 'year', 'lost_by', 'title')} for r in recs]}


def cmd_translate(a):
    lines = read_strategy(a.strategy)
    out, notes = translate_strategy(lines)
    text = [f'Translation of {a.strategy}, free text only ({datetime.date.today()})']
    for platform, rows in out.items():
        text.append(f'\n## {PLATFORMS[platform]}')
        text += [f'{n}. {label}: {query}' for n, label, query in rows]
    sections = (('headings', 'Headings to look up in Emtree, CINAHL Headings and the APA Thesaurus'),
                ('limits', 'Limits to set on each platform (the method\'s table)'),
                ('by_hand', 'Groups left out, to write by hand once their headings are looked up'),
                ('problems', 'Problems'))
    for key, title in sections:
        if notes[key]:
            text.append(f'\n## {title}')
            text += [f'- {x}' for x in notes[key]]
    write_text('\n'.join(text) + '\n', a.out)
    return {'platforms': {p: [{'n': n, 'line': lb, 'query': q} for n, lb, q in rows] for p, rows in out.items()},
            **notes}


def write_text(text, path):
    """Text to a UTF-8 file when a path is given (a Windows console would turn accented letters into '?'),
    else to the screen."""
    if path:
        with open(path, 'w', encoding='utf-8') as f:
            f.write(text)
        say(f'written to {path}')
    else:
        say(text.rstrip('\n'))


def cmd_known_lines(a):
    rows = read_known(a.known)
    if a.set:
        rows = [r for r in rows if r['set'] in a.set]
    if not rows:
        raise Refused('no known records in the sets asked')
    complete_known(rows)
    dois = sorted({r['doi'] for r in rows if r['doi']})
    batches = [dois[i:i + a.batch] for i in range(0, len(dois), a.batch)]
    lines = collections.OrderedDict()
    lines['embase'] = [' OR '.join(f"'{d}':do" for d in b) for b in batches]
    lines['wos'] = ['DO=(' + ' OR '.join(f'"{d}"' for d in b) + ')' for b in batches]
    lines['scopus'] = [' OR '.join(f'DOI({d})' for d in b) for b in batches]
    with_phrase = sorted((r for r in rows if title_phrase(r['title'])), key=lambda r: r['id'])
    chosen = with_phrase if not a.sample else pick(with_phrase, a.sample, a.sample, random.Random(a.seed))
    chosen = sorted(chosen, key=lambda r: r['title'].lower())
    lines['ebsco'] = [' OR '.join(f'TI "{title_phrase(r["title"])}"' for r in chosen)] if chosen else []
    no_doi = [r['id'] for r in rows if not r['doi']]
    text = [f'Known-records lines from {a.known} ({len(rows)} records): {len(dois)} DOIs in {len(batches)} '
            f'batches; records without a DOI: {len(no_doi)}']
    for platform in ('embase', 'wos', 'scopus'):
        text.append(f'\n## {PLATFORMS[platform]}')
        text += [f'K{i}: {line}' for i, line in enumerate(lines[platform], 1)]
    text.append(f'\n## {PLATFORMS["ebsco"]}, title phrases of {len(chosen)} of the {len(with_phrase)} records '
                f'with a usable title' + (f' (random sample, seed {a.seed})' if len(chosen) < len(with_phrase) else ''))
    text += [f'KT: {line}' for line in lines['ebsco']]
    text.append('\nRecords of the title-phrase line:')
    text += [f'- {r["id"]} | {r["set"]} | {title_phrase(r["title"])}' for r in chosen]
    if no_doi:
        text.append('\nRecords without a DOI, absent from the DOI lines: ' + ', '.join(no_doi))
    write_text('\n'.join(text) + '\n', a.out)
    return {'dois': len(dois), 'lines': lines, 'ebsco_records': [r['id'] for r in chosen], 'no_doi': no_doi}


def cmd_split(a):
    lines = read_strategy(a.strategy)
    final = final_label(lines, a.line)
    heads, text = headings_and_text(lines[a.block])
    if not heads or not text:
        raise Refused(f'block {a.block} needs both headings and free text to be split')
    h, t = '(' + ' OR '.join(heads) + ')', '(' + ' OR '.join(text) + ')'
    out = {}
    rng = random.Random(a.seed)
    for name, part in (('headings only', f'{h} NOT {t}'), ('free text only', f'{t} NOT {h}')):
        new = collections.OrderedDict(lines)
        new[a.block] = part
        q = expand(new, final)
        n = esearch(q)['count']
        path = f'{a.out}-{name.split()[0]}.jsonl' if a.out else None
        recs = read_sample(q, n, a.read, a.sample, rng, path)
        say(f'\n{final} retrieves {n} records through the {name} of {a.block}'
            + (f' (written to {path})' if path else ''))
        print_table(recs[:a.show], ['pmid', 'status', 'year', 'title'])
        out[name] = {'count': n, 'listed': len(recs), 'out': path}
    return out


def cmd_recall(a):
    lines = read_strategy(a.strategy)
    final = final_label(lines, a.line)
    if a.no_headings:
        lines = strip_headings(lines, final)
    rows = known_pmids(a.known)
    in_pubmed = existing({r['pmid'] for r in rows if r['pmid']})
    found = retrieved_among(expand(lines, final), in_pubmed)
    status = {r['pmid']: r for r in efetch(sorted(in_pubmed))} if in_pubmed else {}
    missed = [r['pmid'] for r in rows if r['pmid'] in in_pubmed and r['pmid'] not in found]
    lost_by = losing_blocks(lines, final, missed)
    for r in rows:
        p = r['pmid']
        r['in_pubmed'] = p in in_pubmed
        r['retrieved'] = p in found
        rec = status.get(p, {})
        r['status'] = rec.get('status', '')
        r['has_mesh'] = bool(rec.get('mesh'))
        r['title'] = rec.get('title', '')[:90]
        if r['in_pubmed'] and not r['retrieved']:
            r['lost_by'] = lost_by[p]
    counted = [r for r in rows if r['in_pubmed']]
    summary = {'overall': share(sum(r['retrieved'] for r in counted), len(counted))}
    for key in ('set', 'route'):
        for v in sorted({r[key] for r in counted}):
            sub = [r for r in counted if r[key] == v]
            summary[f'{key} {v or "(none)"}'] = share(sum(r['retrieved'] for r in sub), len(sub))
    for label, cond in (('indexed with MeSH', True), ('not yet indexed', False)):
        sub = [r for r in counted if r['has_mesh'] == cond]
        summary[label] = share(sum(r['retrieved'] for r in sub), len(sub))
    say(f'Recall of {final}{" without headings" if a.no_headings else ""} on {a.known} '
        f'({datetime.date.today()}); {len(rows) - len(counted)} known records are not in PubMed')
    print_table([{'group': k, 'retrieved': v} for k, v in summary.items()], ['group', 'retrieved'])
    say('')
    print_table([r for r in rows if not r['retrieved']],
                ['id', 'pmid', 'set', 'route', 'in_pubmed', 'status', 'lost_by', 'title'])
    return {'summary': summary, 'records': rows, 'no_headings': a.no_headings}


def cmd_exports(a):
    exports = collections.OrderedDict()
    for item in a.exports:
        name, sep, path = item.partition('=')
        if not sep or not name or not path:
            raise Refused(f'{item}: give each export as NAME=FILE, for example Embase=embase.ris')
        exports[name] = read_export(path)
    # Records given by PMID only (a PubMed list, rows without DOI or title) take them from PubMed
    lacking = [r for recs in exports.values() for r in recs if r['pmid'] and not (r['doi'] and r['title'])]
    if lacking:
        fetched = {x['pmid']: x for x in efetch(dict.fromkeys(r['pmid'] for r in lacking))}
        for r in lacking:
            r['doi'] = r['doi'] or fetched.get(r['pmid'], {}).get('doi', '')
            r['title'] = r['title'] or fetched.get(r['pmid'], {}).get('title', '')
    known = read_known(a.known) if a.known else []
    if a.set:
        known = [r for r in known if r['set'] in a.set]
    complete_known(known)
    rows, overlap, union, rows_known = compare_exports(exports, known)
    say(f'Exports compared ({datetime.date.today()}): {union} distinct records across {len(exports)} databases '
        '(the same record when DOI, PMID or title match). This compares the databases; the count in the PRISMA '
        'flow diagram comes from the deduplication done in the review\'s reference manager or screening tool.')
    print_table(rows, ['database', 'records', 'no_identifier', 'distinct', 'unique', 'known', 'known_unique'])
    say('\nRecords shared by each pair of databases:')
    print_table(overlap, ['database'] + list(exports))
    if known:
        say('\nKnown records and the exports that hold them (a known record absent from a database counts as not '
            'retrieved here; the known-records line run on the platform tells absence from a miss):')
        print_table([{**k, 'databases': ', '.join(k['databases']) or 'none'} for k in rows_known],
                    ['id', 'set', 'route', 'databases'])
    return {'databases': rows, 'overlap': overlap, 'distinct': union,
            'known': [{k: r.get(k) for k in ('id', 'set', 'route', 'label', 'databases')} for r in rows_known]}


def main(argv=None):
    global JSON, LOG
    # A Windows console encodes in cp1252, which has no character for many titles (non-breaking hyphens,
    # Greek letters): print what it cannot encode as '?' instead of stopping. Output redirected to a file is
    # written in UTF-8, which Windows would otherwise also write in cp1252.
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, 'reconfigure'):
            stream.reconfigure(errors='replace')
            if not stream.isatty():
                stream.reconfigure(encoding='utf-8')
    p = argparse.ArgumentParser(prog='search_strategy.py', description=__doc__.split('\n\n')[0])
    p.add_argument('--json', action='store_true', help='one JSON object on standard output')
    p.add_argument('--log', help='append every executed query to this JSONL file')
    sub = p.add_subparsers(dest='command', required=True)

    s = sub.add_parser('run', help='count, translation and warnings of a query or of every strategy line')
    s.add_argument('query', nargs='?')
    s.add_argument('--strategy')
    s.add_argument('--translation', action='store_true', help='print the translation of the last line')

    s = sub.add_parser('fetch', help='PubMed records as JSONL')
    s.add_argument('pmids', nargs='*')
    s.add_argument('--known')
    s.add_argument('--out', required=True)

    s = sub.add_parser('background', help='random PubMed sample for frequency analysis')
    s.add_argument('--query', default='hasabstract')
    s.add_argument('--start', required=True, help='YYYY/MM/DD (entry date)')
    s.add_argument('--end', required=True, help='YYYY/MM/DD (entry date)')
    s.add_argument('--days', type=int, default=30)
    s.add_argument('--n', type=int, default=2000)
    s.add_argument('--seed', type=int, required=True)
    s.add_argument('--out', required=True)

    s = sub.add_parser('freq', help='feature frequencies, development against background')
    s.add_argument('--dev', required=True)
    s.add_argument('--background', required=True)
    s.add_argument('--min-dev', type=float, default=0.2)
    s.add_argument('--max-bg', type=float, default=0.02)
    s.add_argument('--top', type=int, default=60)

    s = sub.add_parser('mesh', help='look headings up in MeSH')
    s.add_argument('labels', nargs='+')

    for name in ('unique', 'split'):
        s = sub.add_parser(name)
        s.add_argument('--strategy', required=True)
        s.add_argument('--line', help='the line to test (default: the last)')
        s.add_argument('--block', required=True)
        s.add_argument('--read', type=int, default=200, help='list every record up to this many')
        s.add_argument('--sample', type=int, default=100, help='random sample size above --read')
        s.add_argument('--seed', type=int, default=1)
        s.add_argument('--out', help='JSONL of the listed records (split: a prefix)')
        if name == 'unique':
            s.add_argument('--term')
            s.add_argument('--each', action='store_true')
        else:
            s.add_argument('--show', type=int, default=30, help='titles printed per part')

    s = sub.add_parser('joint', help='lost records no single removed or narrowed element explains')
    s.add_argument('--old', required=True, help='the earlier version of the strategy')
    s.add_argument('--new', required=True, help='the later version, with elements removed or narrowed')
    s.add_argument('--line', help='the line to compare (default: the last of each)')
    s.add_argument('--read', type=int, default=200, help='list every record up to this many')
    s.add_argument('--sample', type=int, default=100, help='random sample size above --read')
    s.add_argument('--seed', type=int, default=1)
    s.add_argument('--out', help='JSONL of the listed records')

    s = sub.add_parser('recall', help='known records retrieved, with Wilson intervals')
    s.add_argument('--strategy', required=True)
    s.add_argument('--line')
    s.add_argument('--known', required=True)
    s.add_argument('--no-headings', action='store_true')

    s = sub.add_parser('control', help='recent records of a control query that the strategy misses')
    s.add_argument('--strategy', required=True)
    s.add_argument('--line')
    s.add_argument('--query', required=True, help='the control query, for example relevant title words')
    s.add_argument('--months', type=int, default=12, help='entry dates ([crdt]) of the last months')
    s.add_argument('--since', help='YYYY/MM/DD, instead of --months')
    s.add_argument('--read', type=int, default=200, help='list every missed record up to this many')
    s.add_argument('--sample', type=int, default=100, help='random sample size above --read')
    s.add_argument('--seed', type=int, default=1)
    s.add_argument('--out', help='JSONL of the listed records')

    s = sub.add_parser('translate', help='free text of every line for Embase, EBSCOhost, Web of Science, Scopus')
    s.add_argument('--strategy', required=True)
    s.add_argument('--out', help='write the translation to this UTF-8 file')

    s = sub.add_parser('known-lines', help='known-records lines for Embase, EBSCOhost, Web of Science, Scopus')
    s.add_argument('--known', required=True)
    s.add_argument('--set', action='append', help='only the records of this set (repeatable)')
    s.add_argument('--batch', type=int, default=50, help='DOIs per line')
    s.add_argument('--sample', type=int, default=30, help='records in the title-phrase line (0: all)')
    s.add_argument('--seed', type=int, default=1)
    s.add_argument('--out', help='write the lines to this UTF-8 file')

    s = sub.add_parser('exports', help='exports of the databases compared, with the known records they hold')
    s.add_argument('exports', nargs='+', metavar='NAME=FILE')
    s.add_argument('--known', help='the known-records CSV')
    s.add_argument('--set', action='append', help='only the known records of this set (repeatable)')

    a = p.parse_args(argv)
    JSON, LOG = a.json, a.log
    commands = {'run': cmd_run, 'fetch': cmd_fetch, 'background': cmd_background, 'freq': cmd_freq,
                'mesh': cmd_mesh, 'unique': cmd_unique, 'joint': cmd_joint, 'split': cmd_split,
                'recall': cmd_recall, 'control': cmd_control, 'translate': cmd_translate,
                'known-lines': cmd_known_lines, 'exports': cmd_exports}
    try:
        result = commands[a.command](a)
    except Refused as e:
        say(f'refused: {e}')
        return 2
    except Unreachable as e:
        say(f'unreachable: {e}')
        return 3
    if JSON:
        print(json.dumps(result, ensure_ascii=False, indent=1))
    return 0


if __name__ == '__main__':
    sys.exit(main())
