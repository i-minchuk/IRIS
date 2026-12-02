#!/usr/bin/env python3
"""Скрипт для создания бэкапа PostgreSQL БД.

Параметры подключения берутся из DATABASE_URL в backend/.env.
Поддерживает backup / restore / list.
"""

import os
import subprocess
import sys
from datetime import datetime
from pathlib import Path
from urllib.parse import urlparse

BACKEND_DIR = Path(__file__).resolve().parent.parent
ENV_FILE = BACKEND_DIR / ".env"


def load_env_file(path: Path) -> dict:
    """Прочитать .env в словарь."""
    values = {}
    if path.exists():
        for line in path.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                key, _, val = line.partition("=")
                values[key.strip()] = val.strip().strip('"').strip("'")
    return values


def get_db_config() -> dict:
    """Получить параметры БД из DATABASE_URL backend/.env."""
    env = load_env_file(ENV_FILE)
    url = env.get("DATABASE_URL", "postgresql+asyncpg://iris:iris_dev_password@localhost:5432/iris_dev")
    url = url.replace("postgresql+asyncpg://", "postgresql://").replace("postgresql+psycopg2://", "postgresql://")
    parsed = urlparse(url)
    return {
        "user": parsed.username or "iris",
        "password": parsed.password or "",
        "host": parsed.hostname or "localhost",
        "port": str(parsed.port or 5432),
        "name": (parsed.path or "/iris_dev").lstrip("/"),
    }


def get_backup_dir() -> Path:
    """Папка для бэкапов — вне backend, чтобы не затиралась вместе с кодом."""
    backup_dir = Path(os.getenv("BACKUP_DIR", str(BACKEND_DIR.parent.parent / "backups" / "db")))
    backup_dir.mkdir(parents=True, exist_ok=True)
    return backup_dir


def find_pg_tool(tool: str) -> str:
    """Найти pg_dump/pg_restore — в PATH или в установке PostgreSQL."""
    for pf in sorted(Path("C:/Program Files/PostgreSQL").glob("*/bin"), reverse=True):
        candidate = pf / f"{tool}.exe"
        if candidate.exists():
            return str(candidate)
    return tool  # надеемся на PATH


def create_backup() -> bool:
    """Создать бэкап БД."""
    cfg = get_db_config()
    backup_dir = get_backup_dir()

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    backup_file = backup_dir / f"{cfg['name']}_{timestamp}.dump"

    print(f"Бэкап БД '{cfg['name']}' -> {backup_file}")

    env = os.environ.copy()
    env["PGPASSWORD"] = cfg["password"]

    cmd = [
        find_pg_tool("pg_dump"),
        "-h", cfg["host"],
        "-p", cfg["port"],
        "-U", cfg["user"],
        "-d", cfg["name"],
        "-F", "c",
        "-Z", "9",
        "-f", str(backup_file),
    ]

    try:
        result = subprocess.run(cmd, env=env, capture_output=True, text=True)
        if result.returncode == 0:
            size_mb = backup_file.stat().st_size / 1024 / 1024
            print(f"OK: {backup_file.name} ({size_mb:.2f} MB)")
            cleanup_old_backups(backup_dir, days=30)
            return True
        print(f"Ошибка pg_dump:\n{result.stderr}")
        return False
    except FileNotFoundError:
        print("pg_dump не найден. Установите PostgreSQL client tools.")
        return False
    except Exception as e:
        print(f"Ошибка: {e}")
        return False


def cleanup_old_backups(backup_dir: Path, days: int = 30):
    """Удалить бэкапы старше N дней."""
    deleted = 0
    for f in backup_dir.glob("*.dump"):
        if (datetime.now() - datetime.fromtimestamp(f.stat().st_mtime)).days > days:
            f.unlink()
            deleted += 1
    if deleted:
        print(f"Удалено старых бэкапов: {deleted}")


def restore_backup(backup_file: str) -> bool:
    """Восстановить БД из бэкапа (требует остановленного бэкенда)."""
    cfg = get_db_config()
    backup_path = Path(backup_file)
    if not backup_path.exists():
        print(f"Файл не найден: {backup_file}")
        return False

    print(f"Восстановление '{cfg['name']}' из {backup_path.name}")
    env = os.environ.copy()
    env["PGPASSWORD"] = cfg["password"]

    cmd = [
        find_pg_tool("pg_restore"),
        "-h", cfg["host"],
        "-p", cfg["port"],
        "-U", cfg["user"],
        "-d", cfg["name"],
        "--clean", "--if-exists", "--no-owner",
        str(backup_path),
    ]
    try:
        result = subprocess.run(cmd, env=env, capture_output=True, text=True)
        if result.returncode == 0:
            print("БД успешно восстановлена.")
            return True
        print(f"Ошибка pg_restore:\n{result.stderr}")
        return False
    except FileNotFoundError:
        print("pg_restore не найден.")
        return False


def list_backups():
    """Показать список бэкапов."""
    backups = sorted(get_backup_dir().glob("*.dump"), reverse=True)
    if not backups:
        print("Бэкапы не найдены")
        return
    for b in backups[:10]:
        size = b.stat().st_size / 1024 / 1024
        mtime = datetime.fromtimestamp(b.stat().st_mtime)
        print(f"{b.name:<45} {size:>6.2f} MB  {mtime.strftime('%Y-%m-%d %H:%M')}")


def main():
    if len(sys.argv) < 2:
        print("Использование:")
        print("  python backup_db.py backup   - создать бэкап")
        print("  python backup_db.py restore [файл] - восстановить (бэкенд должен быть остановлен)")
        print("  python backup_db.py list     - список бэкапов")
        sys.exit(1)

    action = sys.argv[1].lower()
    if action == "backup":
        sys.exit(0 if create_backup() else 1)
    elif action == "restore":
        if len(sys.argv) >= 3:
            sys.exit(0 if restore_backup(sys.argv[2]) else 1)
        backups = sorted(get_backup_dir().glob("*.dump"), reverse=True)
        if backups:
            print(f"Последний бэкап: {backups[0].name}")
            if input("Восстановить? (y/n): ").lower() == "y":
                sys.exit(0 if restore_backup(str(backups[0])) else 1)
        else:
            print("Бэкапы не найдены")
            sys.exit(1)
    elif action == "list":
        list_backups()
    else:
        print(f"Неизвестное действие: {action}")
        sys.exit(1)


if __name__ == "__main__":
    main()
