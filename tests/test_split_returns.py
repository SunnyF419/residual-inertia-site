import unittest
from pathlib import Path
from datetime import date, timedelta
from scripts.split_returns import split_window_returns


class SplitReturnTests(unittest.TestCase):
    def test_split_is_not_a_loss(self):
        days = [date(2026, 10, 23) + timedelta(days=n) for n in range(29)]
        days = [d for d in days if d.weekday() < 5]
        rows = [(d, 478.2 if d < date(2026, 11, 5) else 159.4) for d in days]
        self.assertAlmostEqual(split_window_returns(rows)['ret_20d'], 0)
        rows[-1] = (days[-1], 123.4)
        result = split_window_returns(rows)
        self.assertAlmostEqual(result['ret_20d'], 123.4 / 159.4 - 1)
        self.assertAlmostEqual(result['ret_1d'], 123.4 / 159.4 - 1)
        self.assertEqual(f"{result['ret_20d']:.1%}", '-22.6%')

    def test_incomplete_or_duplicate_window_rejected(self):
        with self.assertRaises(ValueError):
            split_window_returns([])
        with self.assertRaises(ValueError):
            split_window_returns([(date(2026, 11, 20), 123.4)] * 21)

    def test_export_uses_raw_close_and_is_idempotent(self):
        import copy
        import importlib.util
        if importlib.util.find_spec('duckdb') is None:
            self.skipTest('Local import dependency duckdb is not installed')
        import duckdb
        import tempfile
        from scripts.split_returns import correct_soxx_export
        root = Path(__file__).resolve().parents[1] / '.runtime' / 'split-tests'
        root.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=root) as folder:
            db = Path(folder) / 'prices.duckdb'
            days = [date(2026, 10, 23) + timedelta(days=n) for n in range(29)]
            days = [d for d in days if d.weekday() < 5]
            with duckdb.connect(str(db)) as con:
                con.execute('CREATE TABLE vendor_eod_prices(date DATE, symbol VARCHAR, close DOUBLE, adjusted_close DOUBLE)')
                con.executemany('INSERT INTO vendor_eod_prices VALUES (?, ?, ?, ?)', [(d, 'SOXX', 478.2 if d < date(2026, 11, 5) else (123.4 if d == days[-1] else 159.4), 123.4 if d == days[-1] else 159.4) for d in days])
            rows = [dict(symbol='SOXX', date='2026-11-20', ret_20d=-0.7419489753), dict(symbol='SPY', date='2026-11-20', ret_20d=-0.0923194337)]
            correct_soxx_export(rows, db)
            self.assertAlmostEqual(rows[0]['ret_20d'], 123.4 / 159.4 - 1)
            self.assertAlmostEqual(rows[0]['ret_20d_vs_spy'], rows[0]['ret_20d'] + 0.0923194337)
            once = copy.deepcopy(rows)
            correct_soxx_export(rows, db)
            self.assertEqual(rows, once)
