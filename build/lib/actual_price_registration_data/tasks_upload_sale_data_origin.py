import pandas as pd
import json
from loguru import logger  # 日誌工具，用來輸出 log 訊息
from sqlalchemy import create_engine  # 建立資料庫連線的工具（SQLAlchemy）

from upload_data_to_mysql.config import MYSQL_ACCOUNT, MYSQL_HOST, MYSQL_PASSWORD, MYSQL_PORT
from upload_data_to_mysql.worker import app


def upload_data_to_mysql(df: pd.DataFrame):
    # 定義資料庫連線字串（MySQL 資料庫）
    # 格式：mysql+pymysql://使用者:密碼@主機:port/資料庫名稱
    # 上傳到 mydb, 同學可切換成自己的 database
    address = f"mysql+pymysql://{MYSQL_ACCOUNT}:{MYSQL_PASSWORD}@{MYSQL_HOST}:{MYSQL_PORT}/actual-price-registration-data"

    # 建立 SQLAlchemy 引擎物件
    engine = create_engine(address)

    # 建立連線（可用於 Pandas、原生 SQL 操作）
    connect = engine.connect()

    df.to_sql(
        "presale_price_history",
        con=connect,
        if_exists="append",
        index=False,
    )


# 註冊 task, 有註冊的 task 才可以變成任務發送給 rabbitmq
@app.task()
def crawler_get_data(city: str):
    # 讀取城市與行政區資料
    with open('/home/pinyu/destination/actual-price-registration-data/cities.json', 'r', encoding='utf-8') as f:
        cities = json.load(f)

    # 找到每個行政區已下載的歷史價格(.json)
    PATH_CITIES_FILE = '/home/pinyu/destination/actual-price-registration-data/data'
    for city in cities:
        for district in city['districts']:
            selected_file = f"{PATH_CITIES_FILE}/{city['name']}/{district['name']}.json"
            with open(selected_file, 'r', encoding='utf-8') as f:
                sale_price_history = json.load(f)

            df = pd.DataFrame(sale_price_history)
            upload_data_to_mysql(df)
            logger.info(f"uploading {city['name']} - {district['name']}")
