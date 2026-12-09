from datetime import timedelta

from airflow.providers.standard.operators.bash import BashOperator
from airflow.sdk import DAG


with DAG(
    dag_id="logistics_batch",
    description="Generate and load the synthetic logistics snapshot",
    schedule=None,
    max_active_runs=1,  # Each run writes to the same input directory.
    is_paused_upon_creation=False,
    tags=["logistics"],
) as dag:
    generate_inputs = BashOperator(
        task_id="generate_inputs",
        bash_command="/app/.venv/bin/python -m logistics.generate",
        cwd="/app",
        do_xcom_push=False,
    )
    load_snapshot = BashOperator(
        task_id="load_snapshot",
        bash_command="/app/.venv/bin/python -m logistics.etl",
        cwd="/app",
        do_xcom_push=False,
        retries=1,
        retry_delay=timedelta(seconds=30),
    )

    generate_inputs >> load_snapshot
