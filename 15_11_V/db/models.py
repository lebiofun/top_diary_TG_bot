from dataclasses import dataclass
from datetime import datetime


@dataclass
class User:
    id: int
    telegramid: int
    login: str
    password: str
    created_at: datetime
    updated_at: datetime


@dataclass
class UserSettings:
    user_id: int
    notification: bool
    homework_notify: bool
    theme: int


@dataclass
class BackupJob:
    id: int
    started_at: datetime
    finished_at: datetime | None
    status: str
    backup_path: str | None
    error_text: str | None