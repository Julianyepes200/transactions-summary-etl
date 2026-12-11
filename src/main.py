"""Build a daily summary of approved card transactions."""
import argparse
import json
import logging
import os
import re
import tempfile
from datetime import datetime
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
KEYS = ['bin', 'transaction_date']
COUNT = 'approved_transactions_count'
AMOUNT = 'total_approved_amount_in_cents'


def extract_data(path: Path) -> pd.DataFrame:
    """Read only required fields; reject malformed records and duplicate IDs."""
    rows = []
    seen = set()
    with path.open(encoding='utf-8') as source:
        for number, line in enumerate(source, 1):
            try:
                record = json.loads(line)
                identifier = record['id']
                method = record['payment_method_type']
                bin_code = method['extra']['bin']
                amount = record['amount_in_cents']
                status = record['status']
                date = datetime.strptime(record['created_at'], '%Y-%m-%d %H:%M:%S').date()
                if (not isinstance(identifier, str) or not identifier or identifier in seen
                        or method['type'] != 'CARD' or not isinstance(bin_code, str)
                        or not re.fullmatch(r'[0-9]{6}', bin_code)
                        or type(amount) is not int or amount < 0
                        or status not in {'APPROVED', 'DECLINED', 'ERROR'}):
                    raise ValueError('Invalid field or duplicate ID')
                seen.add(identifier)
                rows.append((bin_code, date, status, amount))
            except (ValueError, KeyError, TypeError, AttributeError) as exc:
                raise ValueError(f'Invalid record at line {number}') from exc
    if not rows:
        raise ValueError('Empty input')
    return pd.DataFrame(rows, columns=KEYS + ['status', 'amount']).astype({'bin': 'string', 'amount': 'int64'})


def transform_data(df: pd.DataFrame) -> pd.DataFrame:
    """Aggregate approved transactions and reconcile control totals."""
    approved = df.loc[df['status'].eq('APPROVED')]
    total = sum(map(int, approved['amount']))
    if total > 2**63 - 1:
        raise OverflowError('Approved total exceeds int64')
    summary = (approved.groupby(KEYS, as_index=False, sort=True)
               .agg(**{COUNT: ('amount', 'size'), AMOUNT: ('amount', 'sum')}))
    if (summary.duplicated(KEYS).any() or int(summary[COUNT].sum()) != len(approved)
            or int(summary[AMOUNT].sum()) != total):
        raise ValueError('Reconciliation failed')
    return summary


def save_parquet(summary: pd.DataFrame, path: Path) -> None:
    """Write a typed Parquet file and atomically replace the destination."""
    import pyarrow as pa
    import pyarrow.parquet as pq
    schema = pa.schema([('bin', pa.string()), ('transaction_date', pa.date32()),
                        (COUNT, pa.int64()), (AMOUNT, pa.int64())])
    table = pa.Table.from_pandas(summary, schema=schema, preserve_index=False)
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent, suffix='.tmp.parquet', delete=False) as tmp:
        temporary = Path(tmp.name)
    try:
        pq.write_table(table, temporary, compression='snappy')
        os.replace(temporary, path)
    finally:
        temporary.unlink(missing_ok=True)


def run(input_path: Path, output_path: Path) -> pd.DataFrame:
    if input_path.resolve() == output_path.resolve():
        raise ValueError('Input and output must differ')
    data = extract_data(input_path)
    summary = transform_data(data)
    save_parquet(summary, output_path)
    logging.info('Input=%d Groups=%d Approved=%d Amount=%d', len(data), len(summary),
                 summary[COUNT].sum(), summary[AMOUNT].sum())
    return summary


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--input', type=Path, default=ROOT / 'inputs/transactions_50k.jsonl')
    parser.add_argument('--output', type=Path, default=ROOT / 'outputs/transactions_summary.parquet')
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format='%(levelname)s %(message)s')
    run(args.input, args.output)


if __name__ == '__main__':
    main()
