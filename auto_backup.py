import os, subprocess, tarfile
from datetime import datetime
from dotenv import load_dotenv

load_dotenv()
backup_dir = os.path.expanduser("~/backups")
os.makedirs(backup_dir, exist_ok=True)
stamp = datetime.now().strftime("%Y%m%d_%H%M%S")

host = os.getenv("DB_HOST", "localhost")
user = os.getenv("DB_USER", "root")
pw = os.getenv("DB_PASSWORD", "")
db = os.getenv("DB_NAME", "tim_tro_db")

sql_file = os.path.join(backup_dir, f"db_{stamp}.sql")
env = os.environ.copy()
if pw:
    env["MYSQL_PWD"] = pw

with open(sql_file, "w", encoding="utf-8") as out:
    res = subprocess.run(
        ["mysqldump", "-h", host, "-u", user, "--single-transaction", db],
        stdout=out, stderr=subprocess.PIPE, env=env
    )
if res.returncode != 0:
    print("MYSQLDUMP_WARN:", res.stderr.decode(errors="ignore"))
else:
    print("DB_BACKUP_OK:", sql_file)

uploads_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "static", "uploads")
if os.path.exists(uploads_dir):
    tar_file = os.path.join(backup_dir, f"uploads_{stamp}.tar.gz")
    with tarfile.open(tar_file, "w:gz") as tar:
        tar.add(uploads_dir, arcname="uploads")
    print("UPLOADS_BACKUP_OK:", tar_file)

files = sorted([os.path.join(backup_dir, f) for f in os.listdir(backup_dir) if not f.endswith(".log")], key=os.path.getmtime)
for old_f in files[:-28]:
    try: os.remove(old_f)
    except Exception: pass
