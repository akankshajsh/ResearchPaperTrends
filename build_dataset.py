"""Build the dashboard sample from the pinned public arXiv metadata files."""
import csv
from email.utils import parsedate_to_datetime
import hashlib
from pathlib import Path
import sys
import pyarrow.parquet as pq

SUBJECTS = {'cs.AI','cs.LG','cs.CL','cs.CV','cs.RO','cs.NE','stat.ML','cs.MA'}
COLUMNS = ['id','title','authors','abstract','categories','versions','license']


def papers(path):
    for batch in pq.ParquetFile(path).iter_batches(batch_size=4096, columns=COLUMNS):
        for record in batch.to_pylist():
            subjects = record['categories'].split()
            if subjects[0] not in SUBJECTS:
                continue
            if not (record['license'] or '').endswith('/by/4.0/'):
                continue
            date = parsedate_to_datetime(record['versions'][0]['created']).date().isoformat()
            if not '2026-06-01' <= date < '2026-10-01':
                continue
            if int(hashlib.sha256(record['id'].encode()).hexdigest(), 16) % 4:
                continue
            yield [record['id'], *(' '.join(record[k].split()) for k in ['title','abstract','authors']),
                   ', '.join(subjects), date, 'https://arxiv.org/abs/' + record['id'], record['license']]


if __name__ == '__main__':
    rows = sorted(row for path in sys.argv[1:] for row in papers(path))
    if not rows:
        sys.exit('Provide the input Parquet files. See README.md.')
    with Path('data/papers.csv').open('w', newline='', encoding='utf-8') as f:
        writer = csv.writer(f)
        writer.writerow(['id','title','abstract','authors','categories','publication_date','url','license'])
        writer.writerows(rows)
    print(len(rows), min(r[5] for r in rows), max(r[5] for r in rows))
