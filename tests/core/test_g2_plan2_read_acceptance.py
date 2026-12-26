import json
from datetime import datetime
from io import StringIO
from contextlib import redirect_stdout
import pytest
from rich.console import Console
import start
from src.cli import main as cli
from src.core.decision_policy import HorizonPlan
from src.core.research_application import ResearchApplicationService
from src.data.horizon_plans import HorizonPlanStore
from src.data.research_store import AssessmentStore
import src.data.horizon_plans as plan_module

CODE="600519"


@pytest.fixture
def local(tmp_path, monkeypatch):
    path=tmp_path/"horizon_plans.json"
    monkeypatch.setattr(plan_module,"PLANS_FILE",path)
    monkeypatch.setattr(ResearchApplicationService,"run",lambda *a,**k:pytest.fail("plan2 query ran research"))
    return path


def seed(path,horizon="MID"):
    store=HorizonPlanStore(path)
    p=HorizonPlan(plan_id=f"p-{horizon}",security_id=CODE,horizon=horizon,
                  policy_id=f"fusion_{horizon.lower()}_v1",intent=f"原主计划-{horizon}")
    assert store.save(p) and store.accept(CODE,horizon)[0]
    return HorizonPlanStore(path).get(CODE,horizon)


def new_candidate(path,plan):
    cand=plan.model_copy(update={"plan_id":"p-candidate","intent":"新候选材料","accepted_at":None})
    assert HorizonPlanStore(path).save_candidate(cand)
    return cand


def tree(path):
    return {str(p.relative_to(path)):p.read_bytes() for p in path.rglob("*") if p.is_file()}


def repl(path,monkeypatch):
    before=tree(path.parent)
    out=StringIO()
    monkeypatch.setattr(cli,"console",Console(file=out,width=220,color_system=None))
    with redirect_stdout(out):
        start.run_cli(*start.parse_input("plan2"))
    assert tree(path.parent)==before,"查询不得修改研究/计划文件"
    return out.getvalue()


def test_current_accepted_and_candidate_are_distinct_and_readonly(local,monkeypatch):
    p=seed(local)
    new_candidate(local,p)
    text=repl(local,monkeypatch)
    assert "原主计划-MID" in text and "已激活" in text
    assert "候选草稿" in text and "新候选材料" in text and "当前接受版本保持 active" in text
    assert HorizonPlanStore(local).is_accepted_version(p)


def test_mismatched_accepted_ref_does_not_claim_activated(local,monkeypatch):
    p=seed(local)
    new_candidate(local,p)
    data=json.loads(local.read_text())
    data["plans"][f"{CODE}:MID"]["intent"]="接受后发生篡改"
    local.write_text(json.dumps(data),encoding="utf-8")
    text=repl(local,monkeypatch)
    assert "接受后发生篡改" in text and "接受引用与计划精确版本不一致" in text
    assert "已激活" not in text and "当前接受版本保持 active" not in text
    assert "候选草稿" in text and "新候选材料" in text
    view=ResearchApplicationService(store=None,plans_store=HorizonPlanStore(local),
        assessment_store=AssessmentStore(local.parent/"research")).get_daily_view(CODE,as_of=datetime.now().astimezone())
    assert not view["horizons"]["MID"]["accepted"]


@pytest.mark.parametrize("kind",["bad_json","directory"])
def test_bad_root_is_not_empty_plan_list(local,monkeypatch,kind):
    if kind=="bad_json":local.write_text("{bad",encoding="utf-8")
    else:local.mkdir()
    text=repl(local,monkeypatch)
    assert "待核" in text or "核对" in text
    assert "还没有计划" not in text and "本次按空" not in text


def test_null_slots_visible_and_healthy_long_remains_accepted(local,monkeypatch):
    seed(local); seed(local,"LONG")
    data=json.loads(local.read_text())
    data["plans"][f"{CODE}:MID"]=None
    data["candidates"][f"{CODE}:LONG"]=None
    local.write_text(json.dumps(data),encoding="utf-8")
    text=repl(local,monkeypatch)
    assert f"{CODE} [MID] 主计划：计划槽存在但记录为空" in text
    assert f"{CODE} [LONG] 已激活" in text and "原主计划-LONG" in text
    assert f"{CODE} [LONG] 候选草稿：计划槽存在但记录为空" in text
    assert "还没有计划" not in text


def test_orphan_candidate_does_not_invent_active_main(local,monkeypatch):
    cand=HorizonPlan(plan_id="orphan",security_id=CODE,horizon="MID",policy_id="fusion_mid_v1",intent="孤立候选")
    assert HorizonPlanStore(local).save_candidate(cand)
    text=repl(local,monkeypatch)
    assert "孤立候选" in text and "候选草稿" in text and "主版本接受状态未核实" in text
    assert "当前接受版本保持 active" not in text and "已激活" not in text


def test_daily_view_candidate_hint_points_to_real_plan2_commands(local):
    p=seed(local);new_candidate(local,p)
    svc=ResearchApplicationService(store=None,plans_store=HorizonPlanStore(local),
                                    assessment_store=AssessmentStore(local.parent/"research"))
    before=tree(local.parent)
    steps=svc.get_daily_view(CODE,as_of=datetime.now().astimezone())["next_steps"]
    hint=next(x for x in steps if "存在候选草稿" in x)
    assert "plan2 diff" not in hint and f"plan2 accept {CODE} mid" in hint
    assert tree(local.parent)==before
