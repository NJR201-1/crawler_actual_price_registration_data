import os
from dotenv import load_dotenv

# 載入 .env 文件
load_dotenv()

WORKER_ACCOUNT = os.environ.get("WORKER_ACCOUNT", "worker")
WORKER_PASSWORD = os.environ.get("WORKER_PASSWORD", "worker")
RABBITMQ_HOST = os.environ.get("RABBITMQ_HOST", "rabbitmq_rabbitmq")
RABBITMQ_PORT = int(os.environ.get("RABBITMQ_PORT", 5672))
MYSQL_HOST = os.environ.get("MYSQL_HOST", "mysql_mysql")
MYSQL_PORT = int(os.environ.get("MYSQL_PORT", 3306))
MYSQL_ACCOUNT = os.environ.get("MYSQL_ACCOUNT", "root")
MYSQL_PASSWORD = os.environ.get("MYSQL_PASSWORD", "test")

# 調試用
print(f"Config loaded - RABBITMQ_HOST: {RABBITMQ_HOST}")
