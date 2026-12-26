"""Verify the three preserved public issuer files and observed original disclosure lines."""
from pathlib import Path
import hashlib,re,sys
from pypdf import PdfReader
root=Path(sys.argv[1]); meta={
2022:(127,'de394171306b9f2c7d79f54990de2a9e9c99feb54413150180179e24f0d83358',53,30.26,59,(31,31),'65,375,136,766.75',62,6,'36,698,595,830.03'),
2023:(143,'2125ff97a452ea79b0d784e2432f7d224b6aecc330b644b593477d69e22f4ed1',63,34.19,64,(15,17),'77,521,476,277.80',67,12,'66,593,247,721.09'),
2024:(143,'5299f4940e2ce4e91084b73dc457d558b9d335fa76fbfee6227e4254eb7f4a30',45,36.02,64,(18,18),'89,334,728,025.90',67,17,'92,463,692,168.43')}
for y,(pages,sha,roe_line,roe,np_page,np_lines,np,cfo_page,cfo_line,cfo) in meta.items():
    p=root/f'600519_{y}FY.pdf'; assert hashlib.sha256(p.read_bytes()).hexdigest()==sha
    r=PdfReader(p,strict=True); assert len(r.pages)==pages
    cover=r.pages[0].extract_text(); assert re.search(r'公司代码\s*[：:]\s*600519',cover) and re.search(str(y)+r'\s*年年度报告',cover) and '贵州茅台酒股份有限公司' in cover
    assert '标准无保留意见' in r.pages[1].extract_text()
    rl=r.pages[4].extract_text().splitlines()[roe_line]; assert '加权平均净资产收益率（%）' in rl and str(roe) in rl
    ns=' '.join(r.pages[np_page-1].extract_text().splitlines()[np_lines[0]:np_lines[1]+1]); cs=r.pages[cfo_page-1].extract_text().splitlines()[cfo_line]; assert '五、净利润' in ns and np in ns and '经营活动产生的现金流量净额' in cs and cfo in cs
    if y==2023:
        assert '65,376,039,957.88' in ns
        note=' '.join(r.pages[4].extract_text().splitlines()[46:51]); assert '企业会计准则解释16号' in note and '追溯调整' in note
    print(y,pages,sha,rl.strip(),ns.strip(),cs.strip())
