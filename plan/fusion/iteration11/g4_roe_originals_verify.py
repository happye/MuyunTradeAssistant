"""Replay the frozen issuer-report set, not a production parser or PIT promotion."""
from decimal import Decimal as D
from io import BytesIO
from pathlib import Path
from zipfile import ZipFile
import hashlib
import json
import re
import sys
from pypdf import PdfReader

# physical PDF p. (1-based), text lines (0-based, inclusive)
LOCATORS = {
    "2022Q1": ((1,35,35),(1,28,28),(2,8,8)),
    "2022H1": ((5,35,35),(5,12,12),(5,21,21)),
    "2022Q3": ((2,8,15),(1,37,39),(2,23,25)),
    "2022FY": ((5,53,53),(5,20,22),(5,36,38)),
    "2023Q1": ((1,35,35),(1,28,28),(2,9,11)),
    "2023H1": ((5,29,29),(5,10,10),(5,17,17)),
    "2023Q3": ((2,12,16),(1,36,38),(2,23,25)),
    "2023FY": ((5,63,64),(5,19,22),(5,40,43)),
    "2024Q1": ((1,35,35),(1,28,28),(2,7,9)),
    "2024H1": ((5,32,32),(5,12,12),(5,20,20)),
    "2024Q3": ((2,9,12),(1,38,39),(2,19,20)),
    "2024FY": ((5,45,46),(5,20,21),(5,33,34)),
}
COVER = {"Q1":"第一季度报告","H1":"半年度报告","Q3":"第三季度报告","FY":"年度报告"}
MONTH = {"Q1":3,"H1":6,"Q3":9,"FY":12}
PACK_SHA = "8766c43baf000c88cbaf16be4c7927d3c605201393242389513a0cbbf22a916e"
manifest = Path(__file__).with_name("G4_12_PERIOD_ORIGINAL_MANIFEST.json")
def norm(s): return re.sub(r"\s+","",s)
def exact_row(reader, locator):
    p,s,e=locator
    return " ".join(reader.pages[p-1].extract_text().splitlines()[s:e+1])
def numbers(line):
    return [D(t.replace(",","")) for t in re.findall(r"-?(?:[0-9]{1,3}(?:,[0-9]{3})+|[0-9]+)\.[0-9]{2}",line)]
def fmt(n, decimals="0.000001"): return str(n.quantize(D(decimals)))
def sign(text): return 1 if text=="增加" else -1
def check_headers(reader, period):
    y,s=period[:4],period[-2:]
    if s in ("Q1","Q3"):
        p1=norm(reader.pages[0].extract_text())
        p2=norm(reader.pages[1].extract_text())
        assert "单位：元币种：人民币" in p1 or "单位:元币种:人民币" in p1
        assert "主要会计数据和财务指标" in p1
        assert "本报告期" in p1 and "本报告期末上年度末" in p2
        if s=="Q3":
            assert "年初至报告期末" in p1
            assert re.search("本报告期.?指本季度初至本季度末3个月期间",p2)
    else:
        p5=norm(reader.pages[4].extract_text())
        assert "主要会计数据" in p5 and "主要财务指标" in p5
        assert re.search(r"单位[:：]元币种[:：]人民币",p5)
        if s=="H1":
            assert "本报告期（1－6月）上年同期" in p5 and "本报告期末上年度末" in p5
        else:
            assert y+"年"+str(int(y)-1)+"年" in p5 and y+"年末"+str(int(y)-1)+"年末" in p5
            if y=="2023":
                assert "调整后调整前" in p5 and "追溯调整" in p5

def replay(path):
    assert hashlib.sha256(path.read_bytes()).hexdigest()==PACK_SHA
    expected=json.loads(manifest.read_text(encoding="utf-8"))["periods"]
    result={}
    with ZipFile(path) as z:
        assert json.loads(z.read("MANIFEST.json"))["periods"]==expected
        for m in expected:
            p=m["report_period"]; y,s=p[:4],p[-2:]
            raw=z.read(m["file"]); assert hashlib.sha256(raw).hexdigest()==m["sha256"]
            r=PdfReader(BytesIO(raw),strict=True); cover=norm(r.pages[0].extract_text())
            assert len(r.pages)==m["pages"] and len(raw)==m["bytes"]
            assert re.search(r"(证券|公司)代码[:：]600519",cover)
            assert "贵州茅台酒股份有限公司" in cover and y+"年"+COVER[s] in cover
            check_headers(r,p)
            row_roe,row_np,row_equity=[exact_row(r,loc) for loc in LOCATORS[p]]
            a,b,c=map(numbers,(row_roe,row_np,row_equity))
            assert norm(row_roe).startswith("加权平均净资产收益率（%）")
            assert norm(row_np).startswith("归属于上市公司股东的净利润")
            assert re.match("归属于上市公司股东的(所有者权益|净资产)",norm(row_equity))
            expected_count={"Q1":(2,2,3),"H1":(3,3,3),"Q3":(4,4,3),"FY":(4,4,4)}[s]
            if p=="2023FY": expected_count=(6,6,6)
            assert tuple(map(len,(a,b,c)))==expected_count,(p,a,b,c)
            roe,net,end,start=a[2] if s=="Q3" else a[0],b[2] if s=="Q3" else b[0],c[0],c[1]
            assert end>0 and start>0
            simple=net/((end+start)/2)
            item={**m,"period_start":y+"-01-01","period_end":y+{"Q1":"-03-31","H1":"-06-30","Q3":"-09-30","FY":"-12-31"}[s],
                  "period_basis":"YTD_CURRENT_COLUMN","issuer_weighted_roe_pct":fmt(roe,"0.01"),"net_profit_parent_ytd_cny":str(net),
                  "equity_parent_period_end_cny":str(end),"equity_parent_year_start_cny_in_same_report":str(start),
                  "simple_average_roe_derived_ratio":fmt(simple,"0.000000001"),
                  "simple_average_roe_derived_pct":fmt(simple*100),
                  "simple_minus_weighted_percentage_points":fmt(simple*100-roe),
                  "raw_source_locations":dict(zip(("weighted_roe","parent_net_profit","parent_equity"),LOCATORS[p])),
                  "supplier_roe_value":None,"strict_pit_qualified":False,"long_predicate":"UNKNOWN"}
            if s=="Q1":
                delta=re.search(r"(增加|减少)\s*([0-9]+\.[0-9]{2})\s*个?百分点",row_roe)
                assert delta and D(delta[2])==a[1]
                item["yoy_percentage_point_change"]=fmt(sign(delta[1])*a[1],"0.01")
            elif s=="Q3":
                assert len(re.findall(r"(增加|减少)",row_roe))==2
                signs=re.findall(r"(增加|减少)",row_roe)
                item.update(issuer_weighted_single_q3_pct=fmt(a[0],"0.01"),
                            single_q3_yoy_percentage_point_change=fmt(sign(signs[0])*a[1],"0.01"),
                            ytd_yoy_percentage_point_change=fmt(sign(signs[1])*a[3],"0.01"))
            else:
                item["issuer_weighted_previous_ytd_pct"]=fmt(a[1],"0.01")
            if p=="2023FY":
                item["report_comparatives"]={"2022FY":{"adjusted_roe_pct":str(a[1]),"before_roe_pct":str(a[2]),
                     "adjusted_parent_net_profit_cny":str(b[1]),"before_parent_net_profit_cny":str(b[2]),
                     "adjusted_parent_equity_cny":str(c[1]),"before_parent_equity_cny":str(c[2])},
                     "2021FY":{"adjusted_roe_pct":str(a[4]),"before_roe_pct":str(a[5])}}
                item["simple_average_with_pre_restatement_year_start_pct"]=fmt(net/((end+c[2])/2)*100)
                item["old_unit_fixture_rounded_ratio"]=fmt(net/((end+c[2])/2))
                assert item["old_unit_fixture_rounded_ratio"]=="0.361755"
            result[p]=item
    assert set(result)==set(LOCATORS)
    # Ratios are not additive: real ROE evidence, no quarterly value fabricated by differencing.
    non_additivity=[]
    for y in ("2022","2023","2024"):
        h,q=result[y+"H1"],result[y+"Q3"]
        diff=D(q["issuer_weighted_roe_pct"])-D(h["issuer_weighted_roe_pct"])
        disclosed=D(q["issuer_weighted_single_q3_pct"])
        assert diff!=disclosed
        non_additivity.append({"year":y,"invalid_ytd_subtraction_pct":str(diff),
                                "issuer_disclosed_q3_pct":str(disclosed)})
    return {"schema":"g4.roe.issuer_observation.v1","scope":"independent observation only; no live supplier value, PIT qualification, industry qualification or strategy authority",
            "archive_sha256":PACK_SHA,"reports":result,"nonadditivity":non_additivity}
if __name__=="__main__":
    print(json.dumps(replay(Path(sys.argv[1])),ensure_ascii=False,indent=2))
