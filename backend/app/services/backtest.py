"""Causal, single-position USD account simulation on synchronized M15 candles."""
from .study import observations, iso, forex_week_open
from .market_data import INTERVAL, DataError
from .strength import MODEL_SPEC, MINIMUM_GAP
from .signals import candidate, exit_reason


def usd_rate(currency, basket, timestamp, field):
    if currency == 'USD':
        return 1.0
    direct = f'{currency}/USD'
    if direct in basket:
        return basket[direct][timestamp][field]
    return 1 / basket[f'USD/{currency}'][timestamp][field]


def simulate(rows, basket, initial_equity, allocation_pct, spread_bps,
             slippage_bps, commission_bps, confirmation, minimum_gap, maximum_hold):
    # Spread is round trip; slippage and commission are per side, on USD notional.
    side_cost = (spread_bps / 2 + slippage_bps + commission_bps) / 10000
    cash = initial_equity
    position = None
    pending = None
    exit_pending = None
    run_pair = None
    count = 0
    emitted = False
    trades = []
    curve = []
    peak = initial_equity
    halted = False
    previous = None

    def value(price, timestamp, field):
        return position['units'] * position['sign'] * (price - position['entry_price']) * usd_rate(position['symbol'][4:], basket, timestamp, field)

    for row in rows:
        t = row['t']
        # Close ahead of the known weekly shutdown; unexpected gaps still halt.
        closing_week = not forex_week_open(t + INTERVAL * 1.5)
        contiguous = previous is not None and t - previous == INTERVAL
        if previous is not None and not contiguous:
            if position:
                halted = True
                break  # Never invent a fill or silently discard exposure across missing data.
            pending = None
            exit_pending = None
        if exit_pending and position:
            price = basket[position['symbol']][t][0]
            gross = value(price, t, 0)
            fee = abs(position['units'] * price * usd_rate(position['symbol'][4:], basket, t, 0)) * side_cost
            cash += gross - fee
            trades.append({**position, 'exit_time': iso(t-INTERVAL), 'exit_price': price,
                           'exit_reason': exit_pending, 'gross_pnl': gross,
                           'costs': position['entry_cost'] + fee,
                           'net_pnl': gross - position['entry_cost'] - fee,
                           'equity_after': cash})
            position = None
            exit_pending = None
        if closing_week:
            pending = None
        if pending and pending['ready'] and position is None and cash > 0:
            symbol = pending['symbol']
            price = basket[symbol][t][0]
            notional = cash * allocation_pct / 100
            # Cap exposure plus entry costs to available cash (no borrowing).
            notional = min(notional, cash / (1 + side_cost))
            units = notional / (price * usd_rate(symbol[4:], basket, t, 0))
            fee = notional * side_cost
            cash -= fee
            position = {**pending, 'units': units, 'entry_price': price,
                        'entry_time': iso(t-INTERVAL), 'entry_t': t-INTERVAL,
                        'entry_cost': fee, 'notional_usd': notional}
            pending = None
        pair,qualifies = candidate(row,minimum_gap)
        if not contiguous or pair != run_pair or not qualifies:
            count = 0
            emitted = False
        run_pair = pair
        count = count + 1 if qualifies else 0
        if position:
            exit_pending = ('weekly market close' if closing_week else
                            exit_reason(row,position['strong'],position['weak'],
                                        (t-position['entry_t'])/INTERVAL,maximum_hold))
        if pending:
            if pair == (pending['strong'], pending['weak']) and qualifies and contiguous:
                pending['ready'] = True
            else:
                pending = None
        if qualifies and count >= confirmation and not emitted:
            emitted = True
            if position is None and pending is None and not closing_week:
                strong, weak = pair
                direct = f'{strong}/{weak}'
                symbol = direct if direct in basket else f'{weak}/{strong}'
                pending = {'strong': strong, 'weak': weak, 'symbol': symbol,
                           'sign': 1 if symbol == direct else -1,
                           'direction': 'long' if symbol == direct else 'short',
                           'signal_time': iso(t), 'ready': False}
        equity = cash
        if position:
            price = basket[position['symbol']][t][3]
            # Liquidation equity includes estimated exit transaction costs.
            exit_cost = abs(position['units'] * price * usd_rate(position['symbol'][4:], basket, t, 3)) * side_cost
            equity += value(price, t, 3) - exit_cost
        peak = max(peak, equity)
        curve.append({'timestamp': iso(t), 'equity': equity, 'drawdown_pct': 100*(peak-equity)/peak})
        previous = t
        if equity <= 0:
            halted = True
            break
    final = curve[-1]['equity'] if curve else initial_equity
    wins = sum(t['net_pnl'] > 0 for t in trades)
    profit = sum(max(0, t['net_pnl']) for t in trades)
    loss = -sum(min(0, t['net_pnl']) for t in trades)
    return {'start': rows[0]['timestamp'] if rows else None,
            'end': curve[-1]['timestamp'] if curve else None,
            'initial_equity': initial_equity, 'final_equity': final,
            'return_pct': 100*(final/initial_equity-1),
            'max_drawdown_pct': max((p['drawdown_pct'] for p in curve), default=0),
            'closed_trades': len(trades), 'win_rate_pct': 100*wins/len(trades) if trades else None,
            'profit_factor': profit/loss if loss else None,
            'realized_net_pnl': sum(t['net_pnl'] for t in trades),
            'open_position': position, 'pending_exit': exit_pending,
            'halted': halted, 'equity_curve': curve, 'trades': trades}


def build_backtest(basket, lookback=4, confirmation=2, minimum_gap=MINIMUM_GAP,
                   maximum_hold=8, initial_equity=10000, allocation_pct=25,
                   spread_bps=2, slippage_bps=.5, commission_bps=0,
                   evaluation_pct=30, as_of=None):
    if not (1 <= lookback <= 16 and 1 <= confirmation <= 8 and 0 <= minimum_gap <= 175
            and 1 <= maximum_hold <= 32 and 0 < initial_equity <= 1e9
            and 0 < allocation_pct <= 100 and 10 <= evaluation_pct <= 50
            and all(0 <= v <= 100 for v in (spread_bps, slippage_bps, commission_bps))):
        raise DataError('Invalid backtest settings.')
    basket = {s: {t: v for t, v in candles.items() if as_of is None or t <= as_of} for s, candles in basket.items()}
    rows = observations(basket, lookback)
    if len(rows) < 10:
        raise DataError('Backtest needs at least 10 synchronized observations after the strength lookback.')
    split = max(1, int(len(rows)*(1-evaluation_pct/100)))
    args = (basket, initial_equity, allocation_pct, spread_bps, slippage_bps,
            commission_bps, confirmation, minimum_gap, maximum_hold)
    results = {name: simulate(part, *args) for name, part in (
        ('full', rows), ('development', rows[:split]), ('evaluation', rows[split:]))}
    warnings = ['Costs are assumptions on indicative OHLC, not broker bid/ask fills. Financing and intrabar drawdown are not modeled.',
                'Evaluation is a chronological holdout, not proof of untouched data. Freeze rules before reviewing it; repeated tuning invalidates that claim.']
    if len({r['timestamp'][:10] for r in rows}) < 60 or results['evaluation']['closed_trades'] < 30:
        warnings.append('Limited history or evaluation trades: insufficient evidence of profitability.')
    if any(r['halted'] for r in results.values()):
        warnings.append('Simulation halted at missing history with exposure or nonpositive equity. Results end at the last valued candle.')
    common = set.intersection(*(set(v) for v in basket.values()))
    union = set.union(*(set(v) for v in basket.values()))
    return {'model':MODEL_SPEC['id'],'model_spec':MODEL_SPEC,'account_currency': 'USD', 'observations': len(rows),
            'quality': {'synchronized_candles': len(common),
                        'unsynchronized_timestamps': len(union-common),
                        'excluded_weekend_closes': sum(not forex_week_open(t-INTERVAL/2) for t in common),
                        'observation_gaps': sum(b['t']-a['t'] != INTERVAL for a,b in zip(rows,rows[1:])),
                        'utc_dates': len({r['timestamp'][:10] for r in rows})},
            'evaluation_start': rows[split]['timestamp'],
            'settings': dict(lookback=lookback, confirmation=confirmation, minimum_gap=minimum_gap,
                             maximum_hold=maximum_hold, initial_equity=initial_equity,
                             allocation_pct=allocation_pct, spread_bps=spread_bps,
                             slippage_bps=slippage_bps, commission_bps=commission_bps,
                             evaluation_pct=evaluation_pct),
            'warnings': warnings, **results}
