from airflow import DAG
from airflow.operators.bash import BashOperator # pyright: ignore[reportMissingImports]
from datetime import datetime, timedelta

default_args = {
    'owner': 'kirlosmagdy',
    'retries': 1,
    'retry_delay': timedelta(minutes=5),
}

with DAG(
    'daily_tech_pulse',
    default_args=default_args,
    schedule_interval='0 8 * * *', # 10 AM Cairo
    start_date=datetime(2026, 1, 1),
    catchup=False,
) as dag:
    
    run_pipeline = BashOperator(
        task_id='run_pipeline',
        bash_command='python -m pipeline.run',
    )
    
    notify = BashOperator(
        task_id='send_telegram',
        bash_command='python -m pipeline.notify',
    )
    
    run_pipeline >> notify