# 匯入相關套件
import pandas as pd  # 用來處理資料表
from fastapi import FastAPI  # 建立 API 用
from sqlalchemy import create_engine, engine  # 用來建立資料庫連線

# 匯入自定義的資料庫連線設定
from actual_price_registration_data.config import MYSQL_ACCOUNT, MYSQL_HOST, MYSQL_PASSWORD, MYSQL_PORT


# 建立連接到 MySQL 資料庫的函式，回傳一個 SQLAlchemy 的連線物件
def get_mysql_historysaledata_conn() -> engine.base.Connection:
    # 組成資料庫連線字串，使用 pymysql 作為 driver
    address = f"mysql+pymysql://{MYSQL_ACCOUNT}:{MYSQL_PASSWORD}@{MYSQL_HOST}:{MYSQL_PORT}/actual_price_registration_data"
    engine = create_engine(address)  # 建立 SQLAlchemy 引擎
    connect = engine.connect()  # 建立實際連線
    return connect  # 回傳連線物件


# 建立 FastAPI 應用實例
app = FastAPI()


# 定義根目錄路由（測試用）
@app.get("/")
def read_root():
    return {"Hello": "World"}  # 回傳基本測試訊息


# 定義取得台灣房屋銷售價格的 API 路由 !!!未更新
@app.get("/actual_price_registration_data")
def taiwan_house_sale_price(
    city: str = "",  # 股票代號（可透過 URL query string 傳入）
    # start_date: str = "",  # 查詢起始日期（格式：YYYY-MM-DD）
    # end_date: str = "",  # 查詢結束日期（格式：YYYY-MM-DD）
):
    # 根據參數組成 SQL 查詢語句
    sql = f"""
    select * from taiwan_house_sale_price
    where city = '{city}'
    """
    # 建立資料庫連線
    mysql_conn = get_mysql_historysaledata_conn()
    # 使用 Pandas 執行 SQL 查詢並取得資料
    data_df = pd.read_sql(sql, con=mysql_conn)
    # 將資料轉為 List of Dict 格式，方便 FastAPI 回傳 JSON
    data_dict = data_df.to_dict("records")
    return {"data": data_dict}  # 回傳資料結果
