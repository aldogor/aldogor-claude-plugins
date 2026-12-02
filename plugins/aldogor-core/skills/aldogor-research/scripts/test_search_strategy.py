"""Tests for search_strategy.py: the strategy file, the element operations, the statistics, the parsers of
PubMed XML and of ERIC Thesaurus pages, the translation checks, and the recall and splitting logic with the
network replaced by stand-ins. No network call; the records are fictitious.

Run with: python -m pytest <this folder>
"""
import argparse
import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import search_strategy as ss  # noqa: E402

STRATEGY = '''# a comment
ai = ("Artificial Intelligence"[Mesh] OR "artificial intelligence"[tiab]
      OR chatbot*[tiab])
comp = ("Clinical Competence"[Mesh] OR competenc*[tiab] OR "learning outcome*"[tiab])
pop = ("Health Personnel"[Mesh] OR nurse*[tiab])
final = {ai} AND {comp} AND {pop} AND 2020:3000[dp]
'''


# ---------------------------------------------------------------- strategy file
def test_parse_joins_continuations_and_skips_comments():
    lines = ss.parse_strategy(STRATEGY)
    assert list(lines) == ['ai', 'comp', 'pop', 'final']
    assert lines['ai'].endswith('OR chatbot*[tiab])')


def test_parse_refuses_bad_and_duplicate_lines():
    with pytest.raises(ss.Refused):
        ss.parse_strategy('this is not a line')
    with pytest.raises(ss.Refused):
        ss.parse_strategy('a = x\na = y')
    with pytest.raises(ss.Refused):
        ss.parse_strategy('# only a comment')


def test_expand_substitutes_lines_in_parentheses():
    lines = ss.parse_strategy('a = x OR y\nb = (z)\nc = {a} AND {b}')
    assert ss.expand(lines, 'c') == '(x OR y) AND (z)'


def test_expand_refuses_cycles_and_unknown_labels():
    with pytest.raises(ss.Refused):
        ss.expand(ss.parse_strategy('a = {b}\nb = {a}'), 'a')
    with pytest.raises(ss.Refused):
        ss.expand(ss.parse_strategy('a = {zz}'), 'a')


def test_parenthesised():
    assert ss.parenthesised('(a OR b)')
    assert not ss.parenthesised('(a) OR (b)')
    assert ss.parenthesised('("x (y)"[tiab] OR b)')


# ---------------------------------------------------------------- elements
def test_split_top_respects_quotes_and_nesting():
    q = '("a OR b"[tiab] OR (c AND d) OR e[ti] OR f)'
    assert ss.split_top(q) == ['"a OR b"[tiab]', '(c AND d)', 'e[ti]', 'f']


def test_without_removes_one_element_case_insensitively():
    lines = ss.parse_strategy(STRATEGY)
    new = ss.without(lines, 'comp', 'COMPETENC*[tiab]')
    assert ss.split_top(new['comp']) == ['"Clinical Competence"[Mesh]', '"learning outcome*"[tiab]']
    assert lines['comp'].count('competenc*') == 1       # the original is not changed


def test_without_refuses_an_absent_or_last_element():
    lines = ss.parse_strategy(STRATEGY)
    with pytest.raises(ss.Refused):
        ss.without(lines, 'comp', 'skill*[tiab]')
    with pytest.raises(ss.Refused):
        ss.without(ss.parse_strategy('a = (x[tiab])\nb = {a}'), 'a', 'x[tiab]')


def test_headings_and_text():
    heads, text = ss.headings_and_text('("A"[Mesh] OR b[tiab] OR "C"[majr] OR "D"[Mesh:NoExp] OR e)')
    assert heads == ['"A"[Mesh]', '"C"[majr]', '"D"[Mesh:NoExp]']
    assert text == ['b[tiab]', 'e']


def test_strip_headings_keeps_free_text_of_every_block():
    lines = ss.strip_headings(ss.parse_strategy(STRATEGY), 'final')
    assert '[Mesh]' not in ss.expand(lines, 'final')
    assert 'chatbot*[tiab]' in lines['ai'] and '2020:3000[dp]' in lines['final']


def test_strip_headings_refuses_a_block_of_headings_only():
    with pytest.raises(ss.Refused):
        ss.strip_headings(ss.parse_strategy('a = ("X"[Mesh])\nb = {a} AND y'), 'b')


# ---------------------------------------------------------------- statistics
def test_wilson_matches_known_values():
    lo, hi = ss.wilson(63, 65)
    assert round(lo, 3) == 0.895 and round(hi, 3) == 0.992
    assert round(ss.wilson(10, 10)[0], 3) == 0.722
    assert round(ss.wilson(0, 50)[1], 3) == 0.071
    assert ss.wilson(0, 0) == (None, None)


def test_share_text():
    assert ss.share(5, 5) == '5/5 (100%, 95% CI 57-100%)'
    assert ss.share(0, 0) == '0/0'


# ---------------------------------------------------------------- translation checks
def test_check_translation_reports_missing_heading_and_lost_proximity():
    res = {'translation': '"ai literac*"[Title/Abstract] AND x',
           'warnings': {'quotedphrasesnotfound': ['"Fake Heading"[Mesh]']}, 'errors': {}}
    problems = ss.check_translation('"ai literac*"[tiab:~3] AND "Fake Heading"[Mesh]', res)
    assert any('Fake Heading' in p for p in problems)
    assert any('proximity' in p for p in problems)


def test_check_translation_quiet_on_a_clean_query():
    res = {'translation': '"ai literacy"[Title/Abstract:~3]', 'warnings': {}, 'errors': {}}
    assert ss.check_translation('"ai literacy"[tiab:~3]', res) == []


# ---------------------------------------------------------------- PubMed XML
XML = b'''<?xml version="1.0"?>
<PubmedArticleSet>
 <PubmedArticle>
  <MedlineCitation Status="MEDLINE" Owner="NLM">
   <PMID Version="1">111</PMID>
   <Article>
    <Journal><Title>Journal of Tests</Title><JournalIssue><PubDate><Year>2024</Year></PubDate></JournalIssue></Journal>
    <ArticleTitle>An <i>AI</i> competency framework for nurses</ArticleTitle>
    <Abstract><AbstractText Label="AIM">To propose a framework.</AbstractText><AbstractText>Delphi study.</AbstractText></Abstract>
    <Language>eng</Language>
    <PublicationTypeList><PublicationType UI="D016428">Journal Article</PublicationType></PublicationTypeList>
   </Article>
   <MeshHeadingList>
    <MeshHeading><DescriptorName UI="D001185" MajorTopicYN="Y">Artificial Intelligence</DescriptorName></MeshHeading>
    <MeshHeading><DescriptorName UI="D002983" MajorTopicYN="N">Clinical Competence</DescriptorName><QualifierName UI="Q000592">standards</QualifierName></MeshHeading>
   </MeshHeadingList>
   <KeywordList><Keyword>AI literacy</Keyword></KeywordList>
  </MedlineCitation>
  <PubmedData><ArticleIdList><ArticleId IdType="pubmed">111</ArticleId><ArticleId IdType="doi">10.5555/TEST.1</ArticleId></ArticleIdList></PubmedData>
 </PubmedArticle>
 <PubmedArticle>
  <MedlineCitation Status="PubMed-not-MEDLINE" Owner="NLM">
   <PMID Version="1">222</PMID>
   <Article>
    <Journal><Title>Other</Title><JournalIssue><PubDate><MedlineDate>2025 Jan-Feb</MedlineDate></PubDate></JournalIssue></Journal>
    <ArticleTitle>Teaching large language models to residents</ArticleTitle>
   </Article>
  </MedlineCitation>
 </PubmedArticle>
</PubmedArticleSet>'''


def test_parse_pubmed_xml():
    a, b = ss.parse_pubmed_xml(XML)
    assert a['pmid'] == '111' and a['status'] == 'MEDLINE' and a['year'] == '2024'
    assert a['title'] == 'An AI competency framework for nurses'
    assert a['abstract'] == 'To propose a framework. Delphi study.'
    assert a['mesh'][0] == {'heading': 'Artificial Intelligence', 'ui': 'D001185', 'major': True,
                            'qualifiers': []}
    assert a['mesh'][1]['qualifiers'] == ['standards']
    assert a['keywords'] == ['AI literacy'] and a['doi'] == '10.5555/test.1'
    assert b['status'] == 'PubMed-not-MEDLINE' and b['year'] == '2025' and b['mesh'] == []


# ---------------------------------------------------------------- frequencies
def rec(title, mesh=(), keywords=()):
    return {'title': title, 'abstract': '', 'mesh': [{'heading': m} for m in mesh], 'keywords': list(keywords)}


def test_frequencies_flag_terms_frequent_in_development_and_rare_in_background():
    dev = [rec('AI competency framework', ['Clinical Competence']), rec('AI competency for nurses'),
           rec('nurses and AI curriculum')]
    bg = [rec('heart failure outcomes')] * 98 + [rec('AI in radiology'), rec('competency of nurses')]
    out = ss.frequencies(dev, bg, min_dev=0.5, max_bg=0.02)
    words = {r['feature']: r for r in out['word']}
    assert words['ai']['dev'] == 3 and words['ai']['bg_share'] == 0.01 and words['ai']['meets']
    assert not words['curriculum']['meets']          # one development record of three, below 0.5
    assert 'ai competency' in {r['feature'] for r in out['phrase']}
    assert 'and' not in words                        # stop words are left out


# ---------------------------------------------------------------- ERIC Thesaurus pages
ERIC_DESCRIPTOR = '''<html><title>Thesaurus - Nursing Education</title><body>
<div>Nursing Education</div><div>Scope Note:</div><div>Formal instruction in nursing.</div>
<div>Category:</div><div>Health and Safety</div>
<div>Broader Terms</div><div>Medical Education</div><div>Narrower Terms</div><div>N/A</div>
<div>Related Terms</div><div>Nurses</div><div>Added to ERIC: 3/5/1980</div></body></html>'''
ERIC_SYNONYM = '''<html><title>Thesaurus - Machine Learning</title><body><div>Machine Learning</div>
<div>Synonym</div><div>Instead of this term use:</div><div>Artificial Intelligence</div>
<div>Added to ERIC: 12/2/2022</div></body></html>'''
ERIC_ABSENT = '<html><title>Thesaurus entry not found</title><div>Could not find specified thesaurus entry in ERIC.</div></html>'


def test_parse_eric_thesaurus():
    d = ss.parse_eric_thesaurus('Nursing Education', ERIC_DESCRIPTOR)
    assert d['status'] == 'descriptor' and d['broader'] == ['Medical Education'] and d['narrower'] == []
    assert d['scope_note'] == 'Formal instruction in nursing.' and d['added'] == '3/5/1980'
    s = ss.parse_eric_thesaurus('Machine Learning', ERIC_SYNONYM)
    assert s['status'] == 'synonym' and s['use'] == ['Artificial Intelligence']
    assert ss.parse_eric_thesaurus('Foo', ERIC_ABSENT)['status'] == 'not found'


# ---------------------------------------------------------------- commands with stand-ins for the network
class FakePubMed:
    """Answers retrieved_among() and existing() from a table of which PMIDs each query part matches."""

    def __init__(self, matches):
        self.matches = matches     # substring of a query -> set of PMIDs it retrieves

    def among(self, query, pmids):
        hit = set(pmids)
        for part, ids in self.matches.items():
            if part in query:
                hit &= ids
        return hit


def test_recall_reports_shares_and_the_block_that_loses_a_record(tmp_path, monkeypatch):
    strategy = tmp_path / 's.txt'
    strategy.write_text(STRATEGY, encoding='utf-8')
    known = tmp_path / 'k.csv'
    known.write_text('id,set,route,label\n1,gate,citation,a\n2,gate,citation,b\n3,gate,expert,c\n'
                     '10.5555/none,gate,expert,d\n', encoding='utf-8')
    fake = FakePubMed({'chatbot': {'1', '2', '3'}, 'competenc': {'1', '2'}, 'nurse': {'1', '2', '3'}})
    monkeypatch.setattr(ss, 'to_pmid', lambda i: i if i.isdigit() else '')
    monkeypatch.setattr(ss, 'existing', lambda p: set(p))
    monkeypatch.setattr(ss, 'retrieved_among', fake.among)
    monkeypatch.setattr(ss, 'efetch', lambda p: [{'pmid': x, 'status': 'MEDLINE' if x != '3' else 'In-Process',
                                                  'mesh': [{'heading': 'H'}] if x != '3' else [],
                                                  'title': 't' + x} for x in p])
    a = argparse.Namespace(strategy=str(strategy), line=None, known=str(known), no_headings=False)
    out = ss.cmd_recall(a)
    assert out['summary']['overall'].startswith('2/3')
    assert out['summary']['not yet indexed'].startswith('0/1')
    rows = {r['id']: r for r in out['records']}
    assert rows['3']['lost_by'] == 'comp'
    assert rows['10.5555/none']['in_pubmed'] is False


def test_all_ids_splits_by_entry_date_above_the_esearch_cap(monkeypatch):
    calls = []

    def fake(query, retmax):
        calls.append(query)
        # the whole query and the first half are too big; every smaller part has two records
        too_big = '[crdt]' not in query or query.count('1800/01/01') == 1 and len(calls) < 3
        return {'count': ss.MAX_IDS + 1 if too_big else 2, 'ids': [] if too_big else [str(len(calls))] * 2}
    monkeypatch.setattr(ss, 'esearch', lambda q, retmax=0: fake(q, retmax))
    monkeypatch.setattr(ss, 'esearch_quiet', fake)
    ids = ss.all_ids('x')
    assert len(ids) >= 4 and all('[crdt]' in q for q in calls[1:])


def test_unique_each_counts_every_element(tmp_path, monkeypatch):
    strategy = tmp_path / 's.txt'
    strategy.write_text(STRATEGY, encoding='utf-8')
    seen = []

    def fake(q, retmax=0):
        seen.append(q)
        return {'count': len(seen), 'ids': [], 'problems': []}
    monkeypatch.setattr(ss, 'esearch', fake)
    a = argparse.Namespace(strategy=str(strategy), line=None, block='comp', each=True, term=None)
    out = ss.cmd_unique(a)
    assert [r['element'] for r in out['elements']] == ['"Clinical Competence"[Mesh]', 'competenc*[tiab]',
                                                      '"learning outcome*"[tiab]']
    assert all(' NOT ' in q for q in seen)
    assert 'competenc*[tiab]' not in seen[1].split(' NOT ')[1]


def test_read_sample_takes_all_when_fewer_than_the_sample(monkeypatch):
    # 60 records, read up to 50, sample 100: the sample is the 60 records, not an error
    import random
    ids = [str(i) for i in range(60)]
    monkeypatch.setattr(ss, 'all_ids', lambda q: ids)
    monkeypatch.setattr(ss, 'efetch', lambda chosen: [{'pmid': i} for i in chosen])
    recs = ss.read_sample('q', 60, 50, 100, random.Random(1), None)
    assert sorted(r['pmid'] for r in recs) == sorted(ids)


# ---------------------------------------------------------------- joint removal
OLD = 'a = (x[tiab] OR b[tiab] OR c[tiab])\nz = (z[tiab] OR w[tiab])\nfinal = {a} AND {z}\n'
NEW = 'a = (x[tiab] OR b[ti])\nz = (z[tiab] OR w[tiab])\nfinal = {a} AND {z}\n'


def test_changed_elements_finds_removed_and_narrowed_elements():
    changed = ss.changed_elements(ss.parse_strategy(OLD), ss.parse_strategy(NEW))
    assert changed == [('a', 'b[tiab]'), ('a', 'c[tiab]')]      # b narrowed to the title, c removed


def test_joint_lists_only_the_losses_no_single_element_explains(tmp_path, monkeypatch):
    old, new = tmp_path / 'old.txt', tmp_path / 'new.txt'
    old.write_text(OLD, encoding='utf-8')
    new.write_text(NEW, encoding='utf-8')

    def fake_ids(q):
        rhs = q.split(' NOT ', 1)[1]          # the version compared against the old one
        has_b, has_c = 'b[tiab]' in rhs, 'c[tiab]' in rhs
        if not has_b and not has_c:
            return ['1', '2', '3']             # old NOT new
        return ['1'] if not has_b else ['2']   # what b alone, or c alone, brings into the old version
    monkeypatch.setattr(ss, 'all_ids', fake_ids)
    monkeypatch.setattr(ss, 'efetch', lambda p: [{'pmid': x, 'year': '2024', 'title': 't' + x} for x in p])
    a = argparse.Namespace(old=str(old), new=str(new), line=None, read=200, sample=100, seed=1, out=None)
    out = ss.cmd_joint(a)
    assert out['lost'] == 3 and out['joint'] == 1 and out['all']
    assert [(r['element'], r['lost']) for r in out['elements']] == [('b[tiab]', 1), ('c[tiab]', 1)]


# ---------------------------------------------------------------- control query
def test_control_limits_the_query_to_recent_entries_and_names_the_losing_block(tmp_path, monkeypatch):
    strategy = tmp_path / 's.txt'
    strategy.write_text(STRATEGY, encoding='utf-8')
    sent = []
    monkeypatch.setattr(ss, 'esearch', lambda q, retmax=0: sent.append(q) or {'count': 5})
    monkeypatch.setattr(ss, 'all_ids', lambda q: sent.append(q) or ['7', '8'])
    fake = FakePubMed({'chatbot': {'7', '8'}, 'competenc': {'8'}, 'nurse': {'7', '8'}})
    monkeypatch.setattr(ss, 'retrieved_among', fake.among)
    monkeypatch.setattr(ss, 'efetch', lambda p: [{'pmid': x, 'year': '2026', 'title': 't' + x} for x in p])
    a = argparse.Namespace(strategy=str(strategy), line=None, query='ai[ti] AND literacy[ti]', months=12,
                           since='2026/01/01', read=200, sample=100, seed=1, out=None)
    out = ss.cmd_control(a)
    assert '"2026/01/01"[crdt]' in sent[0] and ' NOT ' in sent[1]
    assert out['count'] == 5 and out['missed'] == 2
    lost = {r['pmid']: r['lost_by'] for r in out['records']}
    assert lost == {'7': 'comp', '8': 'limits of the final line'}


# ---------------------------------------------------------------- translation
def translate(expr, platform, lines=None):
    notes = {'headings': set(), 'limits': set(), 'by_hand': set(), 'problems': set()}
    return ss.translate_expr(expr, platform, lines or {}, {}, notes), notes


def test_translate_groups_free_text_by_field_and_leaves_headings_out():
    block = '("Artificial Intelligence"[Mesh] OR "machine learning"[tiab] OR chatbot*[tiab] OR informatics[ti])'
    expected = {
        'embase': "(('machine learning' OR chatbot*):ti,ab,kw OR (informatics):ti)",
        'ebsco': '((TI ("machine learning" OR chatbot*) OR AB ("machine learning" OR chatbot*)) OR TI (informatics))',
        'wos': '(TS=("machine learning" OR chatbot*) OR TI=(informatics))',
        'scopus': '(TITLE-ABS-KEY("machine learning" OR chatbot*) OR TITLE(informatics))',
    }
    for platform, text in expected.items():
        out, notes = translate(block, platform)
        assert out == text
        assert notes['headings'] == {'"Artificial Intelligence"[Mesh]'}


def test_translate_proximity_nested_and_and_limits():
    out, notes = translate('("ai literacy"[tiab:~3] OR (learner*[tiab] AND (clinical*[tiab] OR health*[tiab])))',
                           'wos')
    assert out == '(TS=(ai NEAR/3 literacy) OR (TS=(learner*) AND TS=(clinical* OR health*)))'
    assert any('proximity' in p for p in notes['problems'])
    assert translate('"ai literacy"[tiab:~3]', 'scopus')[0] == 'TITLE-ABS-KEY(ai W/3 literacy)'
    assert translate('"ai literacy"[tiab:~3]', 'ebsco')[0] == '(TI (ai N3 literacy) OR AB (ai N3 literacy))'
    out, notes = translate('x[tiab] AND 2020:3000[dp]', 'embase', {'x': ''})
    assert out == '(x):ti,ab,kw' and notes['limits'] == {'2020:3000[dp]'}


def test_translate_leaves_an_and_group_with_a_heading_to_write_by_hand():
    out, notes = translate('(a[tiab] OR ("Nurses"[Mesh] AND b[tiab]))', 'scopus')
    assert out == 'TITLE-ABS-KEY(a)' and notes['by_hand'] == {'("Nurses"[Mesh] AND b[tiab])'}


def test_translate_refuses_or_mixed_with_and_without_parentheses():
    with pytest.raises(ss.Refused):
        translate('a[tiab] OR b[tiab] AND c[tiab]', 'wos')


def test_translate_flags_short_truncation():
    _, notes = translate('(ai*[tiab] OR GPT*[tiab])', 'embase')
    assert len(notes['problems']) == 1 and 'ai*' in notes['problems'].pop()


def test_translate_strategy_numbers_lines_and_combines_them_by_platform():
    lines = ss.parse_strategy(STRATEGY)
    out, notes = ss.translate_strategy(lines)
    assert [label for _, label, _ in out['embase']] == ['ai', 'comp', 'pop', 'final']
    assert out['embase'][-1][2] == '(#1 AND #2 AND #3)'
    assert out['ebsco'][-1][2] == '(S1 AND S2 AND S3)'
    assert out['scopus'][-1][2].startswith('((TITLE-ABS-KEY("artificial intelligence" OR chatbot*))')
    assert notes['limits'] == ['2020:3000[dp]']
    assert '"Clinical Competence"[Mesh]' in notes['headings']


# ---------------------------------------------------------------- known-records lines
def test_title_phrase():
    assert ss.title_phrase('A competency framework for AI: a Delphi study') == 'A competency framework for AI'
    assert ss.title_phrase("Ignorance Isn't Bliss: closing the gap") == ''     # one word before the apostrophe
    assert ss.title_phrase('Médico aumentado vs médico tradicional') == 'Médico aumentado vs médico tradicional'
    assert ss.title_phrase('one two three four five six seven eight nine') == \
        'one two three four five six seven eight'


def test_known_lines_batches_dois_and_lists_title_phrases(tmp_path, monkeypatch):
    known = tmp_path / 'k.csv'
    known.write_text('id,set,route,label,doi,title\n'
                     '1,development,citation,a,10.5555/A,AI competencies for nurses in practice\n'
                     '2,validation,citation,b,10.5555/b,Teaching machine learning to residents\n'
                     '10.5555/c,validation,expert,c,,Short\n'
                     '3,surrogate,review,d,10.5555/d,A curriculum for clinicians\n', encoding='utf-8')

    def no_lookup(*args):
        pytest.fail('no PubMed lookup when the CSV has doi and title')
    monkeypatch.setattr(ss, 'efetch', no_lookup)
    monkeypatch.setattr(ss, 'to_pmid', no_lookup)
    a = argparse.Namespace(known=str(known), set=['development', 'validation'], batch=2, sample=0, seed=1,
                           out=str(tmp_path / 'lines.txt'))
    out = ss.cmd_known_lines(a)
    assert out['dois'] == 3
    assert out['lines']['embase'] == ["'10.5555/a':do OR '10.5555/b':do", "'10.5555/c':do"]
    assert out['lines']['wos'][0] == 'DO=("10.5555/a" OR "10.5555/b")'
    assert out['lines']['scopus'][1] == 'DOI(10.5555/c)'
    assert out['lines']['ebsco'] == ['TI "AI competencies for nurses in practice" OR '
                                     'TI "Teaching machine learning to residents"']
    assert 'K2' in (tmp_path / 'lines.txt').read_text(encoding='utf-8')


def test_complete_known_takes_doi_and_title_from_pubmed(monkeypatch):
    rows = [{'id': '111', 'set': '', 'route': '', 'label': ''}, {'id': 'EJ123', 'set': '', 'route': '', 'label': ''}]
    monkeypatch.setattr(ss, 'efetch', lambda p: [{'pmid': '111', 'doi': '10.5555/x', 'title': 'From PubMed'}])
    ss.complete_known(rows)
    assert rows[0]['doi'] == '10.5555/x' and rows[0]['title'] == 'From PubMed'
    assert rows[1]['title'] == '' and 'pmid' not in rows[1]


def test_complete_known_asks_crossref_for_a_doi_pubmed_lacks(monkeypatch):
    rows = [{'id': '10.5555/edu', 'set': '', 'route': '', 'label': ''}]
    monkeypatch.setattr(ss, 'to_pmid', lambda i: '')
    monkeypatch.setattr(ss, 'efetch', lambda p: [])
    monkeypatch.setattr(ss, 'crossref_title', lambda doi: 'Title from Crossref' if doi == '10.5555/edu' else '')
    ss.complete_known(rows, want_doi=False)
    assert rows[0]['title'] == 'Title from Crossref'


# ---------------------------------------------------------------- ERIC by title
def test_eric_known_matches_pmids_and_dois_by_title(tmp_path, monkeypatch):
    known = tmp_path / 'k.csv'
    known.write_text('id,set,route,label,title\n'
                     '111,validation,citation,a,Artificial Intelligence in Nursing Education: a review\n'
                     'EJ999,validation,citation,b,\n'
                     '222,validation,citation,c,Machine learning curricula for physicians\n', encoding='utf-8')

    def fake_search(query, rows=0, fields='id,title', quiet=False):
        if query.startswith('title:'):            # the lookup by title
            if 'artificial' in query:
                return {'numFound': 1, 'docs': [{'id': 'EJ111', 'title': 'Artificial Intelligence in Nursing '
                                                                        'Education: A Review'}]}
            return {'numFound': 0, 'docs': []}
        ids = [x for x in ('EJ111', 'EJ999') if f'id:{x}' in query]
        if query.startswith('('):                  # the strategy AND the IDs: it retrieves EJ111 only
            ids = [x for x in ids if x == 'EJ111']
        return {'numFound': len(ids), 'docs': [{'id': x} for x in ids]}
    monkeypatch.setattr(ss, 'eric_search', fake_search)
    out = ss.cmd_eric(argparse.Namespace(query='"artificial intelligence"', known=str(known)))
    rows = {r['id']: r for r in out['records']}
    assert rows['111']['eric'] == 'EJ111' and rows['111']['retrieved']
    assert rows['EJ999']['in_eric'] and not rows['EJ999']['retrieved']
    assert rows['222']['eric'] == '' and not rows['222']['in_eric']
    assert out['recall'].startswith('1/2')


def test_eric_title_match_refuses_an_older_record_that_only_contains_the_words(monkeypatch):
    older = {'numFound': 1, 'docs': [{'id': 'ED044613', 'title': 'Training and Continuing Education; A Handbook '
                                                                'for Health Care Institutions.'}]}
    monkeypatch.setattr(ss, 'eric_search', lambda *a, **k: older)
    assert ss.eric_id_by_title('Training and Education for AI in Health Care') == ''


def test_eric_title_match_reads_html_entities(monkeypatch):
    same = {'numFound': 1, 'docs': [{'id': 'EJ1494074', 'title': 'Investigating Preservice STEM Teachers&apos; AI '
                                                                 'Literacy and Self-Efficacy Beliefs'}]}
    monkeypatch.setattr(ss, 'eric_search', lambda *a, **k: same)
    assert ss.eric_id_by_title('Investigating Preservice STEM Teachers’ AI Literacy and Self-Efficacy Beliefs') \
        == 'EJ1494074'
