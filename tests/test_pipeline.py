import json
import pandas as pd
import pytest
from src.main import extract_data, transform_data, run, COUNT, AMOUNT


@pytest.fixture
def source(tmp_path):
    path = tmp_path / 'input.jsonl'
    rows = [dict(id=str(i), created_at='2024-07-03 16:12:37', status=status,
                 payment_method_type={'type': 'CARD', 'extra': {'bin': '012345'}},
                 amount_in_cents=amount)
            for i, (status, amount) in enumerate([('APPROVED', 100), ('APPROVED', 250), ('DECLINED', 500)])]
    path.write_text('\n'.join(map(json.dumps, rows)), encoding='utf-8')
    return path


def test_aggregation(source):
    result = transform_data(extract_data(source))
    assert len(result) == 1
    assert result.iloc[0]['bin'] == '012345'
    assert result.iloc[0][COUNT] == 2
    assert result.iloc[0][AMOUNT] == 350


def test_duplicate(source):
    with source.open('a') as f:
        f.write('\n' + source.read_text().splitlines()[0])
    with pytest.raises(ValueError):
        extract_data(source)


def test_idempotency(source, tmp_path):
    import pyarrow as pa
    import pyarrow.parquet as pq
    output = tmp_path / 'summary.parquet'
    run(source, output)
    first = pq.read_table(output)
    run(source, output)
    second = pq.read_table(output)
    assert first.equals(second)
    assert second.schema.field('transaction_date').type == pa.date32()
    assert second.schema.field(AMOUNT).type == pa.int64()
    assert list(tmp_path.glob('*.parquet')) == [output]
