import shutil
from datetime import datetime
from pathlib import Path


PROJECT_DIR = Path(__file__).resolve().parent.parent
DATABASE_PATH = PROJECT_DIR / "database" / "travel.db"
BACKUP_DIR = PROJECT_DIR / "database" / "backups"


def backup_database():
    if not DATABASE_PATH.exists():
        print("数据库文件不存在，无法备份")
        return

    BACKUP_DIR.mkdir(exist_ok=True)

    timestamp = datetime.now().strftime(
        "%Y%m%d_%H%M%S"
    )

    backup_path = (
        BACKUP_DIR
        / f"travel_{timestamp}.db"
    )

    shutil.copy2(
        DATABASE_PATH,
        backup_path,
    )

    print(f"数据库备份成功：{backup_path}")


if __name__ == "__main__":
    backup_database()