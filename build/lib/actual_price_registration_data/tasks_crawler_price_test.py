import pandas as pd
import requests
from sqlalchemy import create_engine  # 建立資料庫連線的工具（SQLAlchemy）
from sqlalchemy import BigInteger, Column, Date, Float, MetaData, String, Table
from sqlalchemy.dialects.mysql import (
    insert,
)  # 專用於 MySQL 的 insert 語法，可支援 on_duplicate_key_update

from actual_price_registration_data.config import MYSQL_ACCOUNT, MYSQL_HOST, MYSQL_PASSWORD, MYSQL_PORT
from actual_price_registration_data.worker import app


def upload_data_to_mysql_duplicate(df: pd.DataFrame):
    # 定義資料庫連線字串（MySQL 資料庫）
    # 格式：mysql+pymysql://使用者:密碼@主機:port/資料庫名稱
    # 上傳到 mydb, 同學可切換成自己的 database
    address = f"mysql+pymysql://{MYSQL_ACCOUNT}:{MYSQL_PASSWORD}@{MYSQL_HOST}:{MYSQL_PORT}/tibame"

    # 建立 SQLAlchemy 引擎物件
    engine = create_engine(address)
    # 定義資料表結構，對應到 MySQL 中的 stock_price_table 表
    metadata = MetaData()
    stock_price_table = Table(
        "TaiwanStockPrice_duplicate",  # 資料表名稱
        metadata,
        Column("stock_id", String(50), primary_key=True),  # 主鍵 stock_id 欄位
        Column("date", Date, primary_key=True),
        Column("Trading_Volume", BigInteger),
        Column("Trading_money", BigInteger),
        Column("open", Float),
        Column("max", Float),
        Column("min", Float),
        Column("close", Float),
        Column("spread", Float),
        Column("Trading_turnover", BigInteger),
    )
    # ✅ 自動建立資料表（如果不存在才建立）
    metadata.create_all(engine)
    # 遍歷 DataFrame 的每一列資料
    for _, row in df.iterrows():
        # 使用 SQLAlchemy 的 insert 語句建立插入語法
        insert_stmt = insert(stock_price_table).values(**row.to_dict())

        # 加上 on_duplicate_key_update 的邏輯：
        # 若主鍵重複（id 已存在），就更新 name 與 score 欄位為新值
        update_stmt = insert_stmt.on_duplicate_key_update(
            **{
                col.name: insert_stmt.inserted[col.name]
                for col in stock_price_table.columns
            }
        )

        # 執行 SQL 語句，寫入資料庫
        with engine.begin() as conn:
            conn.execute(update_stmt)


# 註冊 task, 有註冊的 task 才可以變成任務發送給 rabbitmq
@app.task()
def crawler_finmind_duplicate(stock_id):
    SECONDS_DELAY = 5 # 等待網頁載入的秒數
REQUEST_TIMEOUT = 60 # requests 的逾時時間
DIRECTORY = 'data'
PATH_CITIES_FILE = '/home/pinyu/destination/actual-price-registration-data/cities.json'  # 城市與行政區資料檔案
URL_INDEX = 'https://lvr.land.moi.gov.tw/jsp/list.jsp'

year = datetime.now().year - 1911  # 民國年
month = datetime.now().month

# 讀取城市與行政區資料
with open(PATH_CITIES_FILE, 'r', encoding='utf-8') as f:
    cities = json.load(f)

queries = [{'city': {'id': city.get('id'), 'name': city.get('name')}, 'town': {'id': district.get('id'), 'name': district.get('name')}, 'url': None} for city in cities for district in city['districts']]

params = {
    # 型態
    #  1. 房地
    #  2. 房地（車）
    #  3. 土地
    #  4. 建物
    #  5. 車位
    "ptype": "1,2,3,4,5",

    # 查詢起始年
    "starty": "101",

    # 查詢起始月
    "startm": "1",

    # 查詢結束年
    "endy": str(year),

    # 查詢結束月
    "endm": str(month),

    # 查詢類型
    # biz: 「買賣查詢」
    # rent: 「租賃查詢」
    # sale: 「預售屋查詢」
    "qryType": "sale",

    # 城市
    "city": "A", 

    # 行政區
    "town": "A15",

    # 社區名稱
    "p_build": "",

    # 「類型」－公寓、廠房...，僅限「租賃查詢」
    "ftype": "",

    # 租金總額－最低，僅限「租賃查詢」
    "price_s": "",

    # 租金總額－最高
    "price_e": "",

    # 最低單價
    "unit_price_s": "",

    # 最高單價
    "unit_price_e": "",
    
    # 最低面積
    "area_s": "",

    # 最高面積
    "area_e": "",

    "build_s": "",
    "build_e": "",

    # 最低屋齡
    "buildyear_s": "",

    # 最高屋齡
    "buildyear_e": "",

    "doorno": "",
    "pattern": "",
    "community": "",
    "floor": "",
    "rent_type": "",
    "rent_order": "",
    "urban": "",
    "urbantext": "",
    "nurban": "",
    "aa12": "",
    "p_purpose": "",
    "p_unusual_yn": "",
    "p_unusualcode": "",
    "QB41": "",
    "tmoney_unit": "1",

    # 單價單位
    # 1: 萬元
    # 2: 元
    "pmoney_unit": "1",

    # 面積單位
    # 1: 平方公尺
    # 2: 坪,
    "unit": "2",

    # token
    "token": ""
}

params_collection = [dict(params, city=query.get('city').get('id'), town=query.get('town').get('id')) for query in queries]

# ref: https://www.selenium.dev/selenium/docs/api/py/webdriver_chromium/selenium.webdriver.chromium.webdriver.html
# 啟用 Performance Log
options = uc.ChromeOptions()
options.add_argument('--headless=new')  # ✅ 新版 headless 模式，舊的會崩
options.add_argument('--disable-gpu')
options.add_argument('--no-sandbox')
options.add_argument('--disable-blink-features=AutomationControlled')
options.add_argument('--disable-dev-shm-usage')
options.set_capability('goog:loggingPrefs', {'performance': 'ALL'})

# options.add_argument('--headless') # 可選
driver_path = ChromeDriverManager().install()
service = Service(driver_path)
driver = uc.Chrome(
    service=Service(ChromeDriverManager().install()),
    options=options
)

# 啟用 Network domain 並設定要阻擋的 URL
driver.execute_cdp_cmd("Network.enable", {})
driver.execute_cdp_cmd("Network.setBlockedURLs", {"urls": ["*SERVICE/QueryPrice*"]}) # 阻擋所有包含 /SERVICE/QueryPrice 的 URL

# 開啟實價登錄網站
driver.get(URL_INDEX)
# wait for the page to load
time.sleep(SECONDS_DELAY)

# 執行前端腳本，批次產生查詢網址
script = """
    var params_collection = """ + str(params_collection) + """;
    for (let params of params_collection) {
        window.common.loadQueryPrice2(params);
    }
"""
driver.execute_script(script)

# 自 Network Log 中擷取查詢網址
i = 0
log_entries = driver.get_log("performance")
for entry in log_entries:
    log = entry['message']
    logJson = json.loads(log)
    print(logJson)
    if logJson['message']['method'] == 'Network.requestWillBeSent':
        url = logJson['message']['params']['request']['url']
        if '/SERVICE/QueryPrice' in url:
            queries[i]['url'] = url
            i += 1

driver.quit()
print("queries: ", queries, len(queries))

# 透過 requests 模組發送 GET 請求，並儲存資料
for query in queries:
    CITY_NAME = f"{query['city'].get('name')}"
    DISTRICT_NAME = f"{query['town'].get('name')}"
    dir_path = os.path.join("presale_data", CITY_NAME)
    if not os.path.exists(dir_path):
        os.makedirs(dir_path)
    file_path = os.path.join(dir_path, f'{DISTRICT_NAME}.json')
    
    if os.path.exists(file_path):
        print(f"File already exists for {CITY_NAME} {DISTRICT_NAME}, skipping...")
        continue

    print(f"Query for {query['town']['name']} at URL: {query['url']}")

    try:
        response = requests.get(query['url'], timeout=REQUEST_TIMEOUT)
    except Exception as e:
        print(f"Error fetching data for {CITY_NAME} {DISTRICT_NAME} at URL: {query['url']}, Error: {e}")
        continue


    if response.status_code == 200:
        open(file_path, 'w', encoding='utf-8').write(response.text)
    else:
        raise Exception(f"Failed to fetch data for {DISTRICT_NAME} at URL: {query['url']}, status code: {response.status_code}")

    time.sleep(SECONDS_DELAY)
