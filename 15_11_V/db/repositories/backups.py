from .users import get_connection


def create_backup_job():
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute("""
                INSERT INTO backup_jobs (status)
                VALUES ('running')
                RETURNING id
            """)
            job_id = cur.fetchone()[0]
            conn.commit()
            return job_id


def finish_backup_job(job_id: int, path: str):
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute("""
                UPDATE backup_jobs
                SET status = 'success',
                    finished_at = NOW(),
                    backup_path = %s
                WHERE id = %s
            """, (path, job_id))
            conn.commit()


def fail_backup_job(job_id: int, error: str):
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute("""
                UPDATE backup_jobs
                SET status = 'failed',
                    finished_at = NOW(),
                    error_text = %s
                WHERE id = %s
            """, (error, job_id))
            conn.commit()