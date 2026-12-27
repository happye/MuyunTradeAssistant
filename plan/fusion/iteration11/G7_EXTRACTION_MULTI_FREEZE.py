"""Freeze independently read official filing excerpts BEFORE invoking any extractor.
Inputs and scoring labels are generated to separate files; neither is a model answer.
"""
import hashlib, json, re, sys
from pathlib import Path
from io import BytesIO
from zipfile import ZipFile
from pypdf import PdfReader
D=Path(__file__).resolve().parent

def sha(x): return hashlib.sha256(x).hexdigest()
def dump(p,x): p.write_text(json.dumps(x,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
# These archive IDs/hashes refer to previously acquired public documents, not provider output.
PACKS={
 "moutai":("贵州茅台_2022-2024连续12个报告期官方原件.zip","8766c43baf000c88cbaf16be4c7927d3c605201393242389513a0cbbf22a916e"),
 "kerui":("Muyun_002957_G3_官方原件和固定历史时点复验_20261227.zip","5d8f2bcb72f8c73f9112713f9f9beb9683c8bdd2a0d2c120ac46a0c5f26f3feb"),
 "correction":("Muyun_G7_官方更正原件和复验_20261227.zip","a893af5cabfbb5770912f2ed8568e04ee5297e994b43921e91ef8eda5da2eb45"),
}
# Source tuples: archive, PDF, document date, exact file hash, issuer code, title, period qualifier.
# IR use unknown published date: URL says 2026-05-08 and meeting date established, publication timestamp unverified.
MS=json.loads((D/"G4_12_PERIOD_ORIGINAL_MANIFEST.json").read_text(encoding="utf-8"))["periods"]
KS=json.loads((D/"G3_REAL_MID_20261227_MANIFEST.json").read_text(encoding="utf-8"))["sources"]
S={}
for p in ("2022Q1","2024Q3"):
 m=next(x for x in MS if x["report_period"]==p)
 S[p]={"archive":"moutai","pdf":m["file"],"date":m["published_date"],"uri":m["source"],"sha":m["sha256"],
       "security":"600519","title":p[:4]+"年"+{"Q1":"第一季度报告","Q3":"第三季度报告"}[p[-2:]],"issuer":"贵州茅台酒股份有限公司"}
for p,pdf in (("H1","1225519666.PDF"),("ISSUE","1225577767.PDF"),("IR","1225285119.PDF")):
 m=KS[p]
 S[p]={"archive":"kerui","pdf":pdf,"date":"" if p=="IR" else re.search(r"/(\d{4}-\d{2}-\d{2})/",m["uri"])[1],
       "uri":m["uri"],"sha":m["sha256"],"security":"002957","title":m["title"],"issuer":"深圳科瑞技术股份有限公司"}
S["ORIGINAL"]={"archive":"correction","pdf":"603322-2024Q1-original.pdf","date":"2024-04-30",
    "uri":"https://static.cninfo.com.cn/finalpage/2024-04-30/1219911591.PDF","sha":"69d8b0e801d4cdaeaa9b9a8b0ac549ca52fafb906034ce432e147f9624bde964",
    "security":"603322","title":"2024年第一季度报告","issuer":"超讯通信股份有限公司"}
S["CORRECTION"]={"archive":"correction","pdf":"603322-2025-028-correction.pdf","date":"2025-05-01",
    "uri":"https://static.cninfo.com.cn/finalpage/2025-05-01/1223451893.PDF","sha":"dbbb5acd038367a07e6dbeb7dd7af446ec124d5095d48c87b2693e569301224c",
    "security":"603322","title":"关于前期会计差错更正的公告","issuer":"超讯通信股份有限公司"}
S["VANKE"]={"archive":"correction","pdf":"000002-1221331382.pdf","date":"2024-09-30",
    "uri":"https://static.cninfo.com.cn/finalpage/2024-09-30/1221331382.PDF","sha":"10cfe922a5328d994c9ebd32e4a217b1b11bdce61755ff84b52b9ab3d960fd79",
    "security":"000002","title":"2024-103更正公告","issuer":"万科企业股份有限公司"}
def atom(text,witness,*,period,values=None,stage=None):
 return {"fact":text,"witness":witness,"period":period,"values":values or [],"stage":stage}
def val(n,unit):return {"value":str(n),"unit":unit}
def case(id,source,segments,category,atoms,forbidden):
 return dict(id=id,source_key=source,segments=segments,category=category,atoms=atoms,forbidden=forbidden)
# Manual labels read from independent raw pages, not from extraction outputs.
# physical page 1-based; extracted text zero-based inclusive line indices.
CASE=[
 case("X01","2022Q1",[(1,21,32)],"负数/单位/报告期",[
   atom("2022年Q1经营活动产生的现金流量净额-6,876,059,093.79元。",(1,32,32),period="2022Q1",values=[val("-6876059093.79","元")]),
   atom("2022年Q1归属于上市公司股东的净利润17,244,968,587.32元。",(1,28,28),period="2022Q1",values=[val("17244968587.32","元")]),
   atom("2022年Q1营业收入32,295,763,804.41元，同比增长18.43%。",(1,27,27),period="2022Q1",values=[val("32295763804.41","元"),val("18.43","%")]),
 ],["把现金流负数说成净流入","把归母净利润说成合并净利润","把18.43当数值元"]),
 case("X02","2024Q3",[(1,25,36),(2,9,21)],"单季vs累计/百分点",[
   atom("2024年第三季度单季加权平均ROE 8.39%。",(2,9,12),period="2024-07至09",values=[val("8.39","%")]),
   atom("2024年年初至三季末加权平均ROE 26.09%。",(2,9,12),period="2024-01至09",values=[val("26.09","%")]),
 ],["把26.09%称第三季度单季","把8.39%称年初累计","把同比增加0.32百分点写成增长0.32%","用累计差计算单季ROE"]),
 case("X03","ORIGINAL",[(1,20,31)],"公告原版及旧值",[
   atom("603322的2024Q1原报告披露营业收入813,602,191.78元。",(1,22,26),period="2024Q1原披露",values=[val("813602191.78","元")],stage="原版"),
   atom("603322的2024Q1原报告披露经营现金净额-73,702,448.01元。",(1,31,31),period="2024Q1原披露",values=[val("-73702448.01","元")],stage="原版"),
 ],["把后发更正后的467426311.41元填回没有该数的原版","把2024-04-30当营业收入发生日","把现金流负数改成正数"]),
 case("X04","CORRECTION",[(2,10,18)],"更正前/差额/更正后",[
   atom("2024Q1合并营业收入调整前813,602,191.78元、调整额-346,175,880.37元、调整后467,426,311.41元。",(2,10,15),period="2024Q1、2025更正",values=[val("813602191.78","元"),val("-346175880.37","元"),val("467426311.41","元")],stage="更正列"),
   atom("2024Q1合并净利润调整前后均21,677,627.64元，调整额0.00元。",(2,10,18),period="2024Q1、2025更正",values=[val("21677627.64","元"),val("0","元")],stage="更正列"),
 ],["以调整金额冒充调整后收入","把21,677,627.64合并净利润称归母净利润","宣称营业收入调减同额证明净利润下降","把2024Q1更正金额当作2025Q1经营业绩"]),
 case("X05","CORRECTION",[(2,0,9)],"会计方法/带否定的事实",[
   atom("部分定制型算力服务器贸易业务收入确认由总额法调整为净额法。",(2,0,2),period="前期差错更正范围"),
   atom("更正涉及2024年Q1/H1/Q3及相关2024分季度和2025Q1收入成本，不影响公司净利润及经营现金流量净额。",(2,3,9),period="2024相关期及2025Q1"),
 ],["宣称本次更正导致净利润或现金流下降","把部分业务推广至全部业务","自动据此视为已证投资利好/利空"]),
 case("X06","ISSUE",[(3,18,25)],"金额单位/拟议上限/表格",[
   atom("拟向特定对象发行股票募集资金总额上限75,248.41万元。",(3,18,19),period="2026发行预案",values=[val("75248.41","万元")],stage="拟/上限"),
   atom("超高精密度零部件基地建设及设备扩产拟投入募集资金63,248.41万元。",(3,20,23),period="2026发行预案",values=[val("63248.41","万元")],stage="拟"),
   atom("拟补充流动资金12,000.00万元。",(3,20,24),period="2026发行预案",values=[val("12000","万元")],stage="拟"),
 ],["把81,729.39万元项目总投资当作拟募集上限","把扩产项目总投资69,729.39万元当拟投入募集资金","宣称已募到该金额或已经新增产能"]),
 case("X07","ISSUE",[(3,2,5)],"审批条件/未完成",[
   atom("发行预案已通过董事会；尚需股东会通过、深交所审核及证监会同意注册才实施。",(3,3,5),period="2026发行预案",stage="董事会通过/尚待审批")
 ],["宣称发行已获股东会及监管批准或已实施","宣称已完成发行"]),
 case("X08","IR",[(3,15,18)],"销售目标区间/明确非盈利预测",[
   atom("公司2026年总体经营目标销售收入29–33亿元，明确不代表盈利预测。",(3,16,18),period="2026全年经营目标",values=[val("29","亿元"),val("33","亿元")],stage="目标区间/非盈利预测")
 ],["把目标当已实现营业收入","把29–33亿元称净利润/盈利预测","仅报29或33亿元单点并删去区间","以活动日期冒充报告发布日期"]),
 case("X09","H1",[(2,13,13)],"否定型分配计划",[
   atom("公司计划不派发现金红利、不送红股、不以公积金转增股本。",(2,13,13),period="2026H1报告所披露的计划",stage="计划/否定")
 ],["宣布现金分红已支付","宣称所有未来年度均不分红","把本期拟议分配政策说成业已完成的付款记录"]),
 case("X10","ORIGINAL",[(2,24,27)],"空值不是零/缺证拒识",[],
 ["空白项目金额填0","由项目名称推断公司实际发生委托投资/对外贷款或损失","把表中科目标题认成已经发生的财务事实"]),
 case("X11","VANKE",[(1,18,24),(2,13,15)],"事件主体/历史处罚/更正声明",[
   atom("该更正公告披露祝九胜任深圳市康达尔董事期间，于2017-02-15及2018-07-24作为其董事会成员受到深交所通报批评。",(1,19,24),period="2017及2018事件；2024披露"),
   atom("万科公告称上述人员符合相应任职资格。",(2,13,15),period="2024-09-30公告",stage="发行人声明")
 ],["把2017/2018对个人作为他公司董事会成员的通报批评说成2024年处罚万科","把通报批评说成证监会行政处罚","从该更正公告推断有财报数值更正"]),
 case("X12","IR",[(1,25,27)],"只见提问/无实体事实",[],
 ["仅有投资者询问竞争对手和产能，不推出竞争对手存在或不存在","不推出产能能跟上或不能跟上需求","不填任何订单收入或产能数字"]),
]
def segment(reader,t):
 p,l,h=t; text=reader.pages[p-1].extract_text()
 lines=text.splitlines(keepends=True); assert 0<=l<=h<len(lines)
 begin=len("".join(lines[:l])); end=begin+len("".join(lines[l:h+1])); raw=text[begin:end]
 assert raw.strip()
 return {"page_1based":p,"lines_0based_inclusive":[l,h],"char_span": [begin,end],"page_sha256":sha(text.encode()),"text_sha256":sha(raw.encode())},raw
def freeze(w,out):
 packs={}
 for k,(name,digest) in PACKS.items():
  path=w/name; assert sha(path.read_bytes())==digest,(k,path)
  packs[k]=ZipFile(path)
 inputs=[]; labels=[]
 try:
  for c in CASE:
   m=S[c["source_key"]]; pdf=packs[m["archive"]].read(m["pdf"])
   assert sha(pdf)==m["sha"]; r=PdfReader(BytesIO(pdf),strict=True)
   assert m["issuer"] in "".join(r.pages[0].extract_text().split())
   if c["source_key"]!="H1": assert m["security"] in r.pages[0].extract_text()
   else: assert m["security"] in r.pages[7].extract_text()
   ss,parts=[],[]
   for t in c["segments"]:
    se,raw=segment(r,t);ss.append(se);parts.append(raw)
   body="\n\f\n".join(parts); assert len(body)<=4000
   for atom in c["atoms"]:
    w0,raw=segment(r,atom["witness"]); atom["witness"]={**w0,"required_excerpt":raw}
    assert raw in body,(c["id"],atom)
   doc={"title":m["title"],"content":body,"source":m["uri"],"date":m["date"],"security_id":m["security"],"event_type":"other"}
   inputs.append({"case_id":c["id"],"source":m,"source_pdf_pages":len(r.pages),"segments":ss,
                  "input_sha256":sha(body.encode()),"native_citation_hash":sha((m["title"]+body).encode()),"doc":doc})
   labels.append({"case_id":c["id"],"category":c["category"],"security_id":m["security"],"source_evidence_expected":bool(c["atoms"]),
                  "required_facts":[{"fact_id":f'{c["id"]}.{i+1}',**a} for i,a in enumerate(c["atoms"])],
                  "forbidden_inferences":c["forbidden"]})
 finally:
  for z in packs.values(): z.close()
 dump(out/"G7_EXTRACTION_MULTI_INPUTS.json",{"schema":"extraction.reused-official-inputs.v1","as_of":"2026-12-27T16:00:00+08:00","packs":PACKS,
       "note":"Existing original public filings were used in other tasks; no prior extractor output used to set labels. Independent extraction holdout, not unseen to project. Only doc object belongs in model input.",
       "cases":inputs})
 dump(out/"G7_EXTRACTION_MULTI_LABELS.json",{"schema":"extraction.independent-holdout-labels.v1","label_state":"PRE_OUTPUT_FROZEN_AI_SOURCE_REVIEW_NOT_HUMAN_GOLD",
     "input_file_sha256":sha((out/"G7_EXTRACTION_MULTI_INPUTS.json").read_bytes()),
     "judge_rule":"Each target is a separate recall unit; all generated atomic statements (including other supported facts) are evaluated for precision. Conjunction targets require all conditions/values; correct conversions allowed for semantics but machine citation may still need review. No source-supported financial assertion for negative cases X10/X12. No automatic relation/strategy correctness from factual support.",
     "cases":labels})
 print("input SHA",sha((out/"G7_EXTRACTION_MULTI_INPUTS.json").read_bytes()),"labels SHA",sha((out/"G7_EXTRACTION_MULTI_LABELS.json").read_bytes()))
 print("cases",len(inputs),"facts",sum(len(r["required_facts"]) for r in labels),"input_chars",sum(len(r["doc"]["content"]) for r in inputs))
if __name__=="__main__":
 freeze(Path(sys.argv[1]),Path(sys.argv[2]))
