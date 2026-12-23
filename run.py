"""Rebuild the clean tables, print all 12 answers, export the dashboard data."""
import os, duckdb
os.chdir(os.path.dirname(os.path.abspath(__file__)))
con = duckdb.connect()
con.execute(open('sql/01_clean.sql').read())
blocks = [b.strip() for b in open('sql/02_questions.sql').read().split('\n\n') if b.strip()]
for b in blocks:
    title = b.splitlines()[0]
    print('\n' + title)
    print(con.execute(b).df().to_string(index=False))
os.makedirs('outputs', exist_ok=True)
con.execute("COPY orders TO 'outputs/orders_clean.parquet' (FORMAT parquet, COMPRESSION zstd)")
con.execute("COPY (SELECT customer_id, experiment_group FROM experiment) TO 'outputs/experiment.parquet' (FORMAT parquet)")
