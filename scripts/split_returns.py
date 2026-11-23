"""Publication-side split correction; source databases remain read-only."""
from datetime import date
import math
from pathlib import Path

SOXX_SPLIT = date(2026, 11, 5)
SEC_NOTICE = 'https://www.sec.gov/Archives/edgar/data/1100663/000119312526430480/d156277d497.htm'
VENDOR_DB = Path('E:/QuantResearchHub/01_日常看板/03_运行数据/实时与历史库/us_equities/annual_realtime_cache.duckdb')


def split_window_returns(rows):
    """Rows are 21 ordered trading observations of RAW close, never adjusted_close."""
    if len(rows) != 21 or any(rows[i][0] >= rows[i+1][0] for i in range(20)):
        raise ValueError('SOXX correction requires 21 distinct ordered trading observations')
    if any(not math.isfinite(p) or p <= 0 for _, p in rows):
        raise ValueError('Invalid SOXX raw closing price')
    prices = [p / 3 if day < SOXX_SPLIT <= rows[-1][0] else p for day, p in rows]
    return {f'ret_{n}d': prices[-1] / prices[-1-n] - 1 for n in (1, 5, 20)}


def correct_soxx_export(etfs, database=VENDOR_DB):
    row = next((r for r in etfs if r['symbol'] == 'SOXX'), None)
    if row is None:
        return
    asof = date.fromisoformat(row['date'][:10])
    # This reviewed event can affect a 20-session window only within this range.
    if not SOXX_SPLIT <= asof <= date(2026, 12, 4):
        return
    import duckdb
    with duckdb.connect(str(database), read_only=True) as con:
        prices = con.execute("SELECT date, close FROM vendor_eod_prices WHERE symbol = 'SOXX' AND date <= ? ORDER BY date DESC LIMIT 21", [asof]).fetchall()[::-1]
    if not prices or prices[-1][0] != asof:
        raise ValueError('SOXX raw closes do not reach the publication date')
    if prices[0][0] >= SOXX_SPLIT:
        return
    spy = next(r for r in etfs if r['symbol'] == 'SPY')
    if spy['date'][:10] != row['date'][:10]:
        raise ValueError('SOXX and SPY return dates disagree')
    row.update(split_window_returns(prices))
    row['ret_20d_vs_spy'] = row['ret_20d'] - spy['ret_20d']
    row['priceBasis'] = 'Raw close, split-adjusted for SOXX 3-for-1 on 2026-11-05; excludes dividends'
    row['splitSource'] = SEC_NOTICE
