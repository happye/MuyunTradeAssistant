"""G5-SOLVER-1: PLAN §3 未覆盖性质；库层与临时账本，不接实盘。"""
import pytest
from src.core.portfolio_policy import AddProposal, BudgetConstraints, HoldingWeight, solve_budget
from src.data.account_service import AccountService, FillInput


def proposal(code, target, *, horizon="MID", pressure=0.15):
    return AddProposal(stock_code=code, target_weight=target, horizon=horizon,
                       pressure_loss_rate=pressure)


def test_s1_per_stock_cap_is_binding_not_plan_target():
    sol = solve_budget([proposal("600519", 0.30)], [],
                       BudgetConstraints(cash_nav=1.0, per_stock_max=0.15))
    assert len(sol.adds) == 1 and not sol.rejected
    assert sol.adds[0].add_weight == pytest.approx(0.15)
    assert sol.adds[0].target_weight == pytest.approx(0.15)
    assert sol.adds[0].trimmed_to == "单股上限"


def test_s2_existing_holding_subtracted_from_target():
    sol = solve_budget([proposal("600519", 0.20)],
                       [HoldingWeight(stock_code="600519", weight=0.12, horizon="MID")],
                       BudgetConstraints(cash_nav=1.0))
    line = sol.adds[0]
    assert line.current_weight == pytest.approx(0.12)
    assert line.add_weight == pytest.approx(0.08)
    assert line.target_weight == pytest.approx(0.20)
    assert line.trimmed_to == "计划目标"


def test_s3_horizon_caps_consume_existing_and_new_weights_per_horizon():
    holdings = [HoldingWeight(stock_code="600000", weight=0.10, horizon="MID"),
                HoldingWeight(stock_code="600001", weight=0.02, horizon="LONG")]
    proposals = [proposal("000001", 0.06), proposal("000002", 0.09),
                 proposal("000003", 0.15, horizon="LONG")]
    sol = solve_budget(proposals, holdings,
                       BudgetConstraints(cash_nav=1.0, horizon_budgets={"MID":0.20,"LONG":0.15}))
    assert [a.stock_code for a in sol.adds] == ["000001","000002","000003"]
    assert [a.add_weight for a in sol.adds] == pytest.approx([0.06,0.04,0.13])
    assert sol.adds[1].trimmed_to == "MID 周期总预算"
    assert sol.adds[2].trimmed_to == "LONG 周期总预算"
    assert not sol.rejected


def test_s4_zero_pressure_is_unknown_not_unlimited_budget():
    sol = solve_budget([proposal("600519", 0.2, pressure=0.0)], [],
                       BudgetConstraints(cash_nav=1.0, portfolio_loss_budget=0.03))
    assert not sol.adds and len(sol.rejected) == 1
    assert "压力损失率未知" in sol.rejected[0].reason


def test_s5_same_stock_only_incremental_weight_and_order_invariant():
    p = [proposal("600519", 0.10), proposal("600519", 0.20)]
    constraints = BudgetConstraints(cash_nav=1.0)
    a = solve_budget(p, [], constraints)
    b = solve_budget(list(reversed(p)), [], constraints)
    assert [x.current_weight for x in a.adds] == pytest.approx([0.0,0.10])
    assert [x.add_weight for x in a.adds] == pytest.approx([0.10,0.10])
    assert [x.target_weight for x in a.adds] == pytest.approx([0.10,0.20])
    assert sum(x.add_weight for x in a.adds) == pytest.approx(0.20)
    assert a.adds == b.adds and a.rejected == b.rejected and a.fingerprint == b.fingerprint


@pytest.mark.parametrize(("left", "right"), [
    ({"horizon":"MID"}, {"horizon":"LONG"}),
    ({"industries":["AI"]}, {"industries":["电子"]}),
    ({"pressure_loss_rate":0.10}, {"pressure_loss_rate":0.20}),
    ({"stock_name":"a"}, {"stock_name":"b"}),
])
def test_s5_equal_priority_same_stock_and_target_has_canonical_tie_order(left, right):
    base = dict(stock_code="600519", target_weight=0.20, horizon="MID",
                pressure_loss_rate=0.15, score=0.5)
    p = [AddProposal(**(base | left)), AddProposal(**(base | right))]
    c = BudgetConstraints(cash_nav=1.0, horizon_budgets={"MID":0.3,"LONG":0.3},
                          portfolio_loss_budget=0.03)
    a = solve_budget(p, [], c)
    b = solve_budget(list(reversed(p)), [], c)
    assert a.adds and b.adds
    assert sum(x.add_weight for x in a.adds) <= 0.20 + 1e-9
    assert sum(x.add_weight for x in b.adds) <= 0.20 + 1e-9
    assert a.adds == b.adds and a.rejected == b.rejected
    assert a.committed_industry_exposure == b.committed_industry_exposure
    assert a.fingerprint == b.fingerprint


def test_s6_known_zero_cash_reason_not_unknown_cash():
    p = [proposal("600519", 0.20)]
    zero = solve_budget(p, [], BudgetConstraints(cash_nav=0.0))
    unknown = solve_budget(p, [], BudgetConstraints(cash_nav=None))
    assert not zero.adds and len(zero.rejected) == 1 and "可用现金" in zero.rejected[0].reason
    assert unknown.adds and not unknown.rejected and "可用现金" not in unknown.adds[0].trimmed_to


@pytest.mark.parametrize("cash_nav", [0.0, None])
@pytest.mark.parametrize("invalid", [float("inf"), float("-inf"), float("nan"), -0.1])
def test_s7_invalid_eligible_sell_cash_rejected_at_solver_entry(cash_nav, invalid):
    with pytest.raises(ValueError, match="sell_eligible_nav"):
        solve_budget([proposal("600519", 0.20)], [], BudgetConstraints(cash_nav=cash_nav),
                     sell_eligible_nav=invalid)


def test_l3_opening_cash_after_existing_fills_is_new_cash_anchor(tmp_path):
    path = tmp_path / "events.jsonl"
    service = AccountService(path)
    first = FillInput(security_id="600519", action="BUY", quantity=100,
                      price=10.0, fee=5.0, trade_date="2026-09-21")
    assert service.confirm_fill("first", service.account_version(), first).status == "ACCEPTED"
    before = service.snapshot()
    assert before.cash_available is None and before.data_completeness == "PARTIAL"
    assert before.holdings[0].quantity == 100 and not before.isolated_events
    opening = service.opening_import(opening_cash=3000.0, trade_date="2026-09-22")
    assert len(opening) == 1 and opening[0].status == "ACCEPTED"
    anchored = service.snapshot()
    assert anchored.cash_available == 3000.0 and anchored.data_completeness == "QUANTITY_LEVEL"
    assert anchored.holdings[0].quantity == 100
    later = first.model_copy(update={"trade_date":"2026-09-23"})
    assert service.confirm_fill("later", service.account_version(), later).status == "ACCEPTED"
    final = service.snapshot()
    assert final.cash_available == 1995.0 and final.holdings[0].quantity == 200
    assert final.data_completeness == "QUANTITY_LEVEL" and not final.isolated_events
    duplicate = service.opening_import(opening_cash=3000.0, trade_date="2026-09-22")
    assert len(duplicate) == 1 and duplicate[0].status == "DUPLICATE"
    replay = AccountService(path).snapshot()
    assert replay.cash_available == final.cash_available and replay.holdings == final.holdings
    assert replay.account_version == final.account_version and len(service.log.events()) == 3
