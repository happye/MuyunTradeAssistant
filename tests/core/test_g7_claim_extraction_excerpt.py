"""G7 extraction interface only: preserve source excerpt into native tiered verifier.

Controlled provider response on a real tracked issuer PDF. Not a real LLM accuracy test.
"""
from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace
import json

import pytest
from pypdf import PdfReader
from src.core.claim_extraction import SourceDocument, VerificationLevel, verify_claim_tiered
from src.core.claim_llm_extractor import LLMClaimExtractor


@pytest.fixture(scope='module')
def real_report():
    pdf=Path('tests/artifacts/k3_original_pilot/600519_2024Q1.pdf')
    body=PdfReader(pdf).pages[2].extract_text()
    quote=next(line.strip() for line in body.splitlines() if '数字营销平台实现酒类不含税收入' in line)
    assert '534,256.04 万元' in quote
    doc={'title':'贵州茅台2024年第一季度报告（第3页）','content':body,'source':'http://static.cninfo.com.cn/finalpage/2024-04-27/1219875828.PDF#page=3','date':'2024-04-27','security_id':'600519','event_type':'other'}
    return doc,quote


class RecordedShape:
    """A supplied JSON response; no model/network/fee, only actual product parsing."""
    def __init__(self,item):
        self.item=item
        self.chat=SimpleNamespace(completions=SimpleNamespace(create=self.create))
    def create(self,**kwargs):
        self.request=kwargs
        return SimpleNamespace(choices=[SimpleNamespace(finish_reason='stop',message=SimpleNamespace(content=json.dumps({'claims':[self.item]},ensure_ascii=False)))],usage=SimpleNamespace(total_tokens=100))


def verify_report(real_report, quote, value):
    doc,_=real_report
    item={'statement':f'截至2024年第一季度末，i茅台平台实现酒类不含税收入{value}万元','subject':'贵州茅台','event_type':'other','relation':'NEUTRAL','value':value,'unit':'万元','confidence':0.9}
    if quote is not None:item['quote_text']=quote
    response=RecordedShape(item)
    ext=LLMClaimExtractor(client=response,model='test-interface-only')
    claims=ext.extract(doc)
    assert len(claims)==1
    result=verify_claim_tiered(claims[0],[SourceDocument.from_source_doc(doc)],as_of=datetime(2024,4,28,tzinfo=timezone.utc))
    return result,response.request


def test_g7_preserve_real_report_quote_and_source(real_report):
    _,quote=real_report
    result,request=verify_report(real_report,quote,534256.04)
    assert 'quote_text' in request['messages'][0]['content']
    assert result.claim.quote_text==quote
    assert result.level is VerificationLevel.EXCERPT_GROUNDED
    assert {'source_resolved','excerpt_grounded','numeric_consistent'}<=set(result.checks)
    # Free-form business/platform scope is not upgraded to verified facts merely by quoting.
    assert result.claim.model_confidence==.9


def test_g7_wrong_value_from_2023_cannot_be_grounded_by_2024_quote(real_report):
    _,quote=real_report
    result,_=verify_report(real_report,quote,490329.61)
    assert result.level is VerificationLevel.NEEDS_REVIEW
    assert 'numeric_consistent' not in result.checks
    assert any('关键数值' in f for f in result.failures)


def test_g7_fabricated_quote_cannot_be_grounded(real_report):
    result,_=verify_report(real_report,'不在本页的主张：平台收入 999,999.99 万元。',999999.99)
    assert result.level is VerificationLevel.NEEDS_REVIEW
    assert 'excerpt_grounded' not in result.checks
    assert any('摘录未在原文定位' in f for f in result.failures)


@pytest.mark.parametrize('quote',[None,['不合法格式']])
def test_g7_missing_or_nontext_quote_remains_weak(real_report,quote):
    result,_=verify_report(real_report,quote,534256.04)
    assert result.claim.quote_text==''
    assert result.level is VerificationLevel.SOURCE_RESOLVED
    assert 'excerpt_grounded' not in result.checks
