import pytest
from datetime import datetime
from zoneinfo import ZoneInfo
from types import SimpleNamespace
from src.core.experiment import rule_at
from src.data.account_snapshot import (AccountSnapshot, AllocationState, LotRules, FeeModel,
    TradeRulesAdapter, allocate_tradeable_budget)

SH = ZoneInfo('Asia/Shanghai')
DAY = '2026-09-25'
CUT = datetime(2026, 9, 25, 15, 0, tzinfo=SH)
AT = datetime(2026, 9, 25, 14, 30, tzinfo=SH)
LINE = SimpleNamespace(stock_code='600519', add_weight=.1)


class Rules(TradeRulesAdapter):
    def __init__(self, update=None, fee_update=None):
        self.update = update or {}
        self.fee_update = fee_update or {}
    def lot_rules(self, security_id, as_of):
        return LotRules(**(dict(security_id=security_id, board='main', min_order_qty=100,
            lot_step=100, effective_from='2006-01-01', source='controlled fixture') | self.update))
    def fee_model(self, security_id, as_of):
        return FeeModel(**self.fee_update)


def allocate(price=(10., AT.isoformat()), *, snapshot=None, rules_update=None, as_of=DAY, fee_update=None):
    snap = AccountSnapshot(**(dict(as_of=CUT, cash_available=10000., nav=100000., nav_priced_at=AT,
        data_completeness='QUANTITY_LEVEL') | (snapshot or {})))
    return allocate_tradeable_budget([LINE], snap, Rules(rules_update, fee_update), as_of=as_of,
        price_provider=lambda code: price)[0]


def assert_unknown(a):
    assert a.allocation_state is AllocationState.CONDITIONAL
    assert a.quantity == 0 and a.estimated_cost is None and a.estimated_fee is None
    assert a.blocked_field and not a.rejected_reason and a.released_budget_weight == 0


def test_qualified_amount_unchanged():
    a = allocate()
    assert a.allocation_state is AllocationState.FEASIBLE
    assert (a.quantity,a.estimated_cost,a.estimated_fee,a.released_budget_weight) == (900,9000.,5.,0.)


@pytest.mark.parametrize('price', [(float('nan'), DAY), (float('inf'), DAY), 10., (10., None),
    (10., '2026-02-30'), (10., '2026-09-24'), (10., '2026-09-26'), (10., '2026-09-25T15:30:00+08:00')])
def test_unknown_or_unqualified_quote_never_confirms_quantity(price):
    a = allocate(price)
    assert_unknown(a)
    if isinstance(price, tuple) and price[0] != 10.:
        assert a.price_used is None


@pytest.mark.parametrize('snapshot', [dict(nav=0.),dict(nav=-10000.),dict(nav=float('nan')),dict(nav=float('inf')),
    dict(nav_priced_at=None),dict(nav_priced_at=datetime(2026,9,24,15,tzinfo=SH)),
    dict(nav_priced_at=datetime(2026,9,26,15,tzinfo=SH)),
    dict(nav_priced_at=datetime(2026,9,25,15,30,tzinfo=SH)),
    dict(data_completeness='PARTIAL'),dict(data_completeness='RATIO_ONLY')])
def test_unqualified_nav_or_account_never_confirms_quantity(snapshot):
    assert_unknown(allocate(snapshot=snapshot))


@pytest.mark.parametrize('rules_update', [dict(effective_from='2026-10-01'), dict(effective_from='2026-02-30'),
    dict(security_id='000001'),dict(source='')])
def test_invalid_lot_rule_is_not_authorized(rules_update):
    assert_unknown(allocate(rules_update=rules_update))


@pytest.mark.parametrize('day', ['bad','2026-02-30'])
def test_invalid_request_date_never_authorizes_rule_or_allocation(day):
    assert rule_at('stamp_tax_sell', day) is None
    assert_unknown(allocate(as_of=day))



@pytest.mark.parametrize('fee', [dict(commission_rate=float('inf')),dict(min_commission=float('inf'))])
def test_invalid_buy_fee_is_unknown_not_unaffordable(fee):
    a=allocate(fee_update=fee)
    assert_unknown(a)
    assert '佣金' in a.blocked_field


def test_prior_day_matched_nav_and_quote_are_not_current_order_size():
    prior = datetime(2026,9,24,15,tzinfo=SH)
    assert_unknown(allocate(price=(10.,prior.isoformat()), snapshot={'nav_priced_at':prior}))


def test_next_day_account_snapshot_cannot_size_prior_day_trade():
    assert_unknown(allocate(snapshot={'as_of':datetime(2026,9,26,15,tzinfo=SH)}))
