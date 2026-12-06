#!/usr/bin/env python3
"""Build and review the search strategy of a review, with every number from an execution: PubMed run here,
the other databases translated.

The strategy lives in a plain text file, one named line per concept block and one line that combines them:

    # comments start with a hash; a line starting with spaces continues the line above
    ai    = ("Artificial Intelligence"[Mesh] OR "artificial intelligence"[tiab] OR chatbot*[tiab])
    comp  = ("Clinical Competence"[Mesh] OR competenc*[tiab] OR curricul*[tiab])
    pop   = ("Health Personnel"[Mesh] OR nurse*[tiab] OR physician*[tiab])
    final = {ai} AND {comp} AND {pop} AND 2020:3000[dp]

{label} is replaced by that line, in parentheses. The last line is the strategy unless --line names another.

Subcommands (PubMed through NCBI E-utilities)
    run QUERY | --strategy FILE      count, PubMed's query translation and its warnings: a quoted phrase or
                                     heading that PubMed did not find, a proximity search that PubMed turned
                                     into a phrase search (it does so silently when the phrase is truncated);
                                     with --strategy every line, numbered, with its count
    fetch PMID... | --known CSV      the records as JSONL: title, abstract, MeSH headings, author keywords,
                                     publication types, indexing status, year, DOI
    mesh LABEL...                    each heading looked up in MeSH: descriptor or entry term of which
                                     descriptor, unique ID, year introduced, tree numbers, narrower
                                     descriptors, previous indexing, scope note, PubMed counts exploded and not
    recall --strategy FILE --known CSV
                                     which known records the strategy retrieves, and for each missed record
                                     the block that loses it; known records absent from PubMed listed apart
    translate --strategy FILE        the free text of every line in the syntax of Embase (embase.com), EBSCOhost
                                     (CINAHL, APA PsycInfo), Web of Science and Scopus, numbered as the lines
                                     to run; headings, limits and groups that need a heading are listed apart
    known-lines --known CSV          the known-records lines for the same platforms: DOIs in batches for
                                     Embase, Web of Science and Scopus, title phrases of a random sample for
                                     EBSCOhost, which has no DOI field in the method's table

The known-records CSV has a header with the columns id (a PMID or a DOI) and label (free text); doi and title
columns, where given, save the lookups of `known-lines`.

Global options, before the subcommand: --json prints one JSON object on standard output and the messages on
standard error; --log FILE appends every query sent, with its date, count and translation, to a JSONL file,
the raw material of the search log (PRISMA-S item 13: dates and counts as run).
Exit codes: 0 done, 2 refused (usage, an unreadable strategy or CSV), 3 a source could not be reached.

Network etiquette: an honest User-Agent and tool name, no e-mail address sent; at most three requests a
second to NCBI (ten with a free NCBI API key in the environment variable NCBI_API_KEY, sent only to NCBI and
never printed), one a second to NLM's MeSH and to Crossref (titles of known records PubMed does not hold); up
to two retries after a 429 or 5xx answer.

Requirements: Python 3.10 or later and requests (python -m pip install requests). The script does not import
literature.py, whose import loads the PDF libraries; the shared part is a ten-line throttle.
"""
import argparse
import collections
import csv
import datetime
import html
import json
import os
import random
import re
import sys
import time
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


HEADING = re.compile(r'\[(mesh|mh|majr|mesh terms|mesh:noexp|mh:noexp|majr:noexp|sh|subheading)\]\s*$', re.I)


def is_heading(element):
    """True for a controlled-vocabulary element: a MeSH heading, a major topic or a subheading."""
    return bool(HEADING.search(element.strip()))


def final_label(lines, line=None):
    return line or next(reversed(lines))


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


# ====================================================================== known records
DOI = re.compile(r'^10\.\d{4,9}/\S+$')


def read_known(path):
    """Rows of the known-records CSV, each with id and label."""
    try:
        with open(path, encoding='utf-8-sig', newline='') as f:
            rows = list(csv.DictReader(f))
    except OSError as e:
        raise Refused(f'cannot read {path}: {e}')
    if not rows or 'id' not in rows[0]:
        raise Refused(f'{path} needs a header with the columns id and label')
    for r in rows:
        r['id'] = (r.get('id') or '').strip()
        r['label'] = (r.get('label') or '').strip()
    return [r for r in rows if r['id']]


def clean_doi(value):
    """A DOI in lower case without its resolver prefix; '' when the value is not a DOI."""
    d = (value or '').strip().lower()
    for prefix in ('https://doi.org/', 'http://doi.org/', 'https://dx.doi.org/', 'http://dx.doi.org/', 'doi:'):
        d = d.removeprefix(prefix)
    return d.strip() if DOI.match(d.strip()) else ''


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
    if not rows:
        raise Refused(f'{a.known} has no known records')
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
    text += [f'- {r["id"]} | {r["label"]} | {title_phrase(r["title"])}' for r in chosen]
    if no_doi:
        text.append('\nRecords without a DOI, absent from the DOI lines: ' + ', '.join(no_doi))
    write_text('\n'.join(text) + '\n', a.out)
    return {'dois': len(dois), 'lines': lines, 'ebsco_records': [r['id'] for r in chosen], 'no_doi': no_doi}


def cmd_recall(a):
    lines = read_strategy(a.strategy)
    final = final_label(lines, a.line)
    rows = known_pmids(a.known)
    in_pubmed = existing({r['pmid'] for r in rows if r['pmid']})
    found = retrieved_among(expand(lines, final), in_pubmed)
    missed = [r['pmid'] for r in rows if r['pmid'] in in_pubmed and r['pmid'] not in found]
    lost_by = losing_blocks(lines, final, missed)
    titles = {r['pmid']: r['title'] for r in efetch(missed)} if missed else {}
    for r in rows:
        p = r['pmid']
        r['in_pubmed'] = p in in_pubmed
        r['retrieved'] = p in found
        if r['in_pubmed'] and not r['retrieved']:
            r['lost_by'] = lost_by[p]
            r['title'] = titles.get(p, '')[:90]
    present = [r for r in rows if r['in_pubmed']]
    retrieved = sum(r['retrieved'] for r in present)
    say(f'{final} retrieves {retrieved} of the {len(present)} known records in PubMed ({datetime.date.today()}); '
        f'{len(rows) - len(present)} known records are not in PubMed')
    print_table([r for r in rows if not r['retrieved']], ['id', 'pmid', 'label', 'in_pubmed', 'lost_by', 'title'])
    return {'retrieved': retrieved, 'present': len(present), 'records': rows}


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

    s = sub.add_parser('mesh', help='look headings up in MeSH')
    s.add_argument('labels', nargs='+')

    s = sub.add_parser('recall', help='known records retrieved, and the block that loses each missed one')
    s.add_argument('--strategy', required=True)
    s.add_argument('--line')
    s.add_argument('--known', required=True)

    s = sub.add_parser('translate', help='free text of every line for Embase, EBSCOhost, Web of Science, Scopus')
    s.add_argument('--strategy', required=True)
    s.add_argument('--out', help='write the translation to this UTF-8 file')

    s = sub.add_parser('known-lines', help='known-records lines for Embase, EBSCOhost, Web of Science, Scopus')
    s.add_argument('--known', required=True)
    s.add_argument('--batch', type=int, default=50, help='DOIs per line')
    s.add_argument('--sample', type=int, default=30, help='records in the title-phrase line (0: all)')
    s.add_argument('--seed', type=int, default=1)
    s.add_argument('--out', help='write the lines to this UTF-8 file')


    a = p.parse_args(argv)
    JSON, LOG = a.json, a.log
    commands = {'run': cmd_run, 'fetch': cmd_fetch, 'mesh': cmd_mesh, 'recall': cmd_recall,
                'translate': cmd_translate, 'known-lines': cmd_known_lines}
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
