"""Controlled quantity/cash/portfolio constraints — not production exchange rules."""
from datetime import datetime,timedelta
from zoneinfo import ZoneInfo
import pytest
from src.core.portfolio_policy import AddProposal,HoldingWeight,BudgetConstraints,solve_budget
from src.data.account_service import AccountService,FillInput
from src.data.account_snapshot import AllocationState,LotRules,TradeRulesAdapter,allocate_tradeable_budget
from src.data.account_valuation import priced_snapshot

class KnownFixture(TradeRulesAdapter):
    def lot_rules(self, security_id, as_of):
        star=security_id=='688001'
        return LotRules(security_id=security_id, board='star' if star else 'main',
            min_order_qty=200 if star else 100,lot_step=1 if star else 100,
            effective_from='2020-01-01',source='受控规则夹具（非生产官方全市场规则）')

def test_caps_partial_sell_recomputes_one_cash_pool_and_discrete_limits(tmp_path):
    svc=AccountService(tmp_path/'events.jsonl')
    d=datetime.now(ZoneInfo('Asia/Shanghai')).date()
    day=d.isoformat(); old=(d-timedelta(days=3)).isoformat(); hcode='600519'
    assert all(r.ok for r in svc.opening_import(opening_cash=10000.,trade_date=old,
        lots=[{'security_id':hcode,'quantity':900,'cost_price':100.,'acquired_at':old}]))
    def solve_and_allocate():
        s=priced_snapshot(svc.snapshot(),lambda codes:{hcode:{'price':100.,'effective_at':day}})
        h=next(h for h in s.holdings if h.security_id==hcode)
        current=[HoldingWeight(stock_code=hcode,weight=h.quantity*100/s.nav,industries=['原组'])]
        targets=[AddProposal(stock_code=c,target_weight=.08,pressure_loss_rate=.4,industries=['受控新组'],score=2-i)
            for i,c in enumerate(['000002','688001'])]
        sol=solve_budget(targets,current,BudgetConstraints(cash_nav=s.cash_deployable/s.nav,
            per_stock_max=.2,industry_max=.5),sell_eligible_nav=0.)
        out=allocate_tradeable_budget(sol.adds,s,KnownFixture(),as_of=day,
            price_provider=lambda c:(20. if c=='688001' else 10.,day))
        actual={a.stock_code:a for a in out if a.allocation_state==AllocationState.FEASIBLE}
        assert sum(a.estimated_cost+a.estimated_fee for a in actual.values()) <= s.cash_deployable+1e-6
        for line in sol.adds:
            if line.stock_code in actual:
                a=actual[line.stock_code]; assert a.estimated_cost+a.estimated_fee <= line.add_weight*s.nav+1e-6
                assert a.quantity>= (200 if a.stock_code=='688001' else 100)
                if a.stock_code=='000002': assert a.quantity%100==0
                assert a.estimated_cost/s.nav <= .2
        assert sum(a.estimated_cost for a in actual.values())/s.nav <= .5
        return s,sol,out,actual
    before, old_sol, old_out, old_qty=solve_and_allocate()
    assert before.cash_available==10000. and before.nav==100000.
    assert sum(x.add_weight for x in old_sol.adds)==pytest.approx(.1)
    assert set(old_qty)=={'000002'} and old_qty['000002'].quantity==700
    assert next(a for a in old_out if a.stock_code=='688001').allocation_state==AllocationState.REJECTED
    sale=svc.confirm_fill('partial',before.account_version,FillInput(security_id=hcode,action='SELL',quantity=100,price=100.,fee=5.,trade_date=day))
    assert sale.ok
    final, new_sol, new_out, new_qty=solve_and_allocate()
    assert final.cash_available==19995. and final.nav==99995.
    assert final.holdings[0].quantity==800 and final.account_version!=before.account_version
    assert sum(x.add_weight for x in new_sol.adds)==pytest.approx(.16)
    assert set(new_qty)=={'000002','688001'}
    assert (new_qty['000002'].quantity,new_qty['688001'].quantity)==(700,399)
    assert len(svc.log.events())==3


# Known dated official limit-order quantity only, not a live exchange/broker/account adapter.
SSE_RULE_SOURCE = ("https://www.sse.com.cn/lawandrules/sselawsrules2025/trade/universal/"
                   "c/c_20260424_10816492.shtml §6.7 科创板限价申报")
CAP_DAY = "2026-09-25"
CAP_AT = datetime(2026, 9, 25, 15, tzinfo=ZoneInfo("Asia/Shanghai"))


class ExplicitCapFixture(KnownFixture):
    def __init__(self, max_qty=100000, *, star_only=True):
        self.max_qty = max_qty
        self.star_only = star_only

    def lot_rules(self, security_id, as_of):
        rule = super().lot_rules(security_id, as_of)
        if security_id == "688001":
            return LotRules(**{**rule.model_dump(), "max_order_qty": self.max_qty,
                               "effective_from": "2026-07-06", "source": SSE_RULE_SOURCE})
        if not self.star_only:
            # Only a synthetic non-multiple upper bound to exercise the existing 100-share step.
            return LotRules(**{**rule.model_dump(), "max_order_qty": self.max_qty})
        return rule


def _allocate_explicit_cap(codes, rule, *, cash=500000.0, nav=5000000.0, price=2.0):
    from src.core.portfolio_policy import BudgetLine
    from src.data.account_snapshot import AccountSnapshot
    lines = [BudgetLine(stock_code=code, current_weight=0.0, add_weight=0.1,
                        target_weight=0.1, horizon="MID") for code in codes]
    snap = AccountSnapshot(as_of=CAP_AT, nav=nav, nav_priced_at=CAP_AT,
                           cash_available=cash, data_completeness="QUANTITY_LEVEL")
    return allocate_tradeable_budget(lines, snap, rule, as_of=CAP_DAY,
                                     price_provider=lambda code: (price, CAP_AT))


def test_dated_star_limit_quantity_is_a_single_order_cap_not_an_extra_ignored_field():
    a, = _allocate_explicit_cap(["688001"], ExplicitCapFixture())
    assert a.allocation_state is AllocationState.FEASIBLE
    assert a.quantity == 100000
    assert (a.estimated_cost, a.estimated_fee) == (200000.0, 60.0)
    assert a.rules_source == SSE_RULE_SOURCE
    assert a.indicative_weight == 0.1  # No automatic split or allocation increase.


def test_quantity_cap_rounds_down_by_existing_lot_step():
    a, = _allocate_explicit_cap(["000001"], ExplicitCapFixture(max_qty=1030, star_only=False))
    assert a.allocation_state is AllocationState.FEASIBLE
    assert (a.quantity, a.estimated_cost, a.estimated_fee) == (1000, 2000.0, 5.0)


def test_explicit_cap_charges_only_actual_cost_and_fee_against_shared_cash():
    rows = _allocate_explicit_cap(["688001", "000001"], ExplicitCapFixture(), cash=300100.)
    assert len(rows) == 2 and all(a.allocation_state is AllocationState.FEASIBLE for a in rows)
    assert [a.quantity for a in rows] == [100000, 50000]
    total = sum(a.estimated_cost + a.estimated_fee for a in rows)
    assert total == 300090.0 and total <= 300100.0
    assert [a.indicative_weight for a in rows] == [0.1, 0.1]


def test_unprovided_order_cap_keeps_preexisting_quantity_and_fee():
    a, = _allocate_explicit_cap(["688001"], KnownFixture())
    assert a.allocation_state is AllocationState.FEASIBLE
    assert (a.quantity, a.estimated_cost, a.estimated_fee) == (249925, 499850.0, 149.95)


def test_incompatible_explicit_order_cap_is_not_mislabeled_insufficient_cash():
    a, = _allocate_explicit_cap(["000001"], ExplicitCapFixture(max_qty=50, star_only=False))
    assert a.allocation_state is AllocationState.CONDITIONAL
    assert a.quantity == 0 and a.estimated_cost is None and a.estimated_fee is None
    assert "申报上限" in a.blocked_field and not a.rejected_reason
