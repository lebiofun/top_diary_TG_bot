import subprocess
from datetime import datetime
from db.repositories import backups


def create_backup():
    job_id = backups.create_backup_job()

    filename = f"backup_{datetime.now().strftime('%Y-%m-%d_%H-%M')}.sql"

    try:
        subprocess.run([
            "pg_dump",
            "-h", "db",
            "-U", "postgres",
            "-d", "postgres",
            "-f", filename
        ], check=True)

        backups.finish_backup_job(job_id, filename)

    except Exception as e:
        backups.fail_backup_job(job_id, str(e))