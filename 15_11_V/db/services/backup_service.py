import subprocess
import os

from datetime import datetime
from db.repositories import backups
from app.logger import logger


def create_backup():
    job_id = backups.create_backup_job()
    backup_dir = os.getenv("BACKUP_DIR", "./backups")
    os.makedirs(backup_dir, exist_ok=True)

    filename = f"backup_{datetime.now().strftime('%Y-%m-%d_%H-%M')}.sql"
    filepath = os.path.join(backup_dir, filename)

    try:
        logger.info("Starting backup job %s -> %s", job_id, filepath)

        subprocess.run([
            "pg_dump",
            "-h", "db",
            "-U", "postgres",
            "-d", "postgres",
            "-f", filepath
        ], check=True)

        backups.finish_backup_job(job_id, filepath)
        logger.info("Backup job %s finished successfully", job_id)

    except Exception as e:
        logger.exception("Backup job %s failed: %s", job_id, e)
        backups.fail_backup_job(job_id, str(e))