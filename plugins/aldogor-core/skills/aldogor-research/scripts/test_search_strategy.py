"""Tests for search_strategy.py: the strategy file, the parser of PubMed XML, the translation checks, the
translation to the other platforms, and the recall and known-records lines with the network replaced by
stand-ins. No network call; the records are fictitious.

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


def test_recall_counts_retrieved_records_and_names_the_block_that_loses_a_miss(tmp_path, monkeypatch):
    strategy = tmp_path / 's.txt'
    strategy.write_text(STRATEGY, encoding='utf-8')
    known = tmp_path / 'k.csv'
    known.write_text('id,label\n1,a\n2,b\n3,c\n10.5555/none,d\n', encoding='utf-8')
    fake = FakePubMed({'chatbot': {'1', '2', '3'}, 'competenc': {'1', '2'}, 'nurse': {'1', '2', '3'}})
    monkeypatch.setattr(ss, 'to_pmid', lambda i: i if i.isdigit() else '')
    monkeypatch.setattr(ss, 'existing', lambda p: set(p))
    monkeypatch.setattr(ss, 'retrieved_among', fake.among)
    monkeypatch.setattr(ss, 'efetch', lambda p: [{'pmid': x, 'title': 't' + x} for x in p])
    a = argparse.Namespace(strategy=str(strategy), line=None, known=str(known))
    out = ss.cmd_recall(a)
    assert (out['retrieved'], out['present']) == (2, 3)
    rows = {r['id']: r for r in out['records']}
    assert rows['3']['lost_by'] == 'comp' and rows['3']['title'] == 't3'
    assert rows['10.5555/none']['in_pubmed'] is False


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
    known.write_text('id,label,doi,title\n'
                     '1,a,10.5555/A,AI competencies for nurses in practice\n'
                     '2,b,10.5555/b,Teaching machine learning to residents\n'
                     '10.5555/c,c,,Short\n', encoding='utf-8')

    def no_lookup(*args):
        pytest.fail('no PubMed lookup when the CSV has doi and title')
    monkeypatch.setattr(ss, 'efetch', no_lookup)
    monkeypatch.setattr(ss, 'to_pmid', no_lookup)
    a = argparse.Namespace(known=str(known), batch=2, out=str(tmp_path / 'lines.txt'))
    out = ss.cmd_known_lines(a)
    assert out['dois'] == 3
    assert out['lines']['embase'] == ["'10.5555/a':do OR '10.5555/b':do", "'10.5555/c':do"]
    assert out['lines']['wos'][0] == 'DO=("10.5555/a" OR "10.5555/b")'
    assert out['lines']['scopus'][1] == 'DOI(10.5555/c)'
    assert out['lines']['ebsco'] == ['TI "AI competencies for nurses in practice" OR '
                                     'TI "Teaching machine learning to residents"']
    assert out['no_phrase'] == ['10.5555/c']                       # 'Short' is too short to search by title
    assert 'K2' in (tmp_path / 'lines.txt').read_text(encoding='utf-8')


def test_complete_known_takes_doi_and_title_from_pubmed(monkeypatch):
    rows = [{'id': '111', 'label': ''}, {'id': 'W123', 'label': ''}]
    monkeypatch.setattr(ss, 'efetch', lambda p: [{'pmid': '111', 'doi': '10.5555/x', 'title': 'From PubMed'}])
    ss.complete_known(rows)
    assert rows[0]['doi'] == '10.5555/x' and rows[0]['title'] == 'From PubMed'
    assert rows[1]['title'] == '' and rows[1]['pmid'] == ''       # an OpenAlex ID is not looked up


def test_complete_known_asks_crossref_for_a_doi_pubmed_lacks(monkeypatch):
    rows = [{'id': '10.5555/edu', 'label': ''}]
    monkeypatch.setattr(ss, 'to_pmid', lambda i: '')
    monkeypatch.setattr(ss, 'efetch', lambda p: [])
    monkeypatch.setattr(ss, 'crossref_title', lambda doi: 'Title from Crossref' if doi == '10.5555/edu' else '')
    ss.complete_known(rows)
    assert rows[0]['title'] == 'Title from Crossref'
