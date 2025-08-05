import pandas as pd
import requests
from sqlalchemy import create_engine  # 建立資料庫連線的工具（SQLAlchemy）
from sqlalchemy import BigInteger,Integer, Column, Date, Float, MetaData, String, Table
from sqlalchemy.dialects.mysql import (
    insert,
)  # 專用於 MySQL 的 insert 語法，可支援 on_duplicate_key_update

from actual_price_registration_data.config import MYSQL_ACCOUNT, MYSQL_HOST, MYSQL_PASSWORD, MYSQL_PORT
from actual_price_registration_data.worker import app
from datetime import datetime
import time
import json
import os
import re
from selenium.webdriver.common.desired_capabilities import DesiredCapabilities
from selenium.webdriver.chrome.options import Options
from webdriver_manager.chrome import ChromeDriverManager
from selenium.webdriver.chrome.service import Service
import undetected_chromedriver as uc



def upload_data_to_mysql(df: pd.DataFrame):
    # 定義資料庫連線字串（MySQL 資料庫）
    # 格式：mysql+pymysql://使用者:密碼@主機:port/資料庫名稱
    # 上傳到 mydb, 同學可切換成自己的 database
    address = f"mysql+pymysql://{MYSQL_ACCOUNT}:{MYSQL_PASSWORD}@{MYSQL_HOST}:{MYSQL_PORT}/actual-price-registration-data"

    # 建立 SQLAlchemy 引擎物件
    engine = create_engine(address)
    # 定義資料表結構，對應到 MySQL 中的 stock_price_table 表
    metadata = MetaData()
    sale_price_table = Table(
        "TaiwanHouseSalePrice",  # 資料表名稱
        metadata,
        Column("tp", int, primary_key=True),  # 主鍵 stock_id 欄位
        Column("town", String(50), primary_key=True),
        Column("punit", BigInteger),
        Column("tunit", int),
        Column("pu", String(50)),
        Column("type", String(50)),
        Column("r", int),
        Column("parkmain", bool),
        Column("p", int),
        Column("note", String(50)),
        Column("s", Float),
        Column("reid", String(50)),
        Column("msg", String(50),
        Column("g", int),
        Column("mark", String(50)),
        Column("t", String(50)),
        Column("lat", Float),
        Column("v", String(50)),
        Column("l", int),
        Column("es", Float),
        Column("k", int),
        Column("id", int),
        Column("g", int),
        Column("m", String(50)),
        Column("lon", Float),
        Column("unit", int),
        Column("commid", String(50)),
        Column("f", String(50)),
        Column("j", int),
        Column("AA11", String(50)),
        Column("bs", Float),
        Column("e", String(50)),
        Column("cp", int),
        Column("el", String(50)),
        Column("pimg", String(50)),
        Column("a", String(50)),
        Column("city", String(50),primary_key=True),
        Column("bn", String(50)),
        Column("sq", String(50))),
        Column("b", String(50)),
        Column("fi", int),
        Column("AA12", String(50))
    )
    # ✅ 自動建立資料表（如果不存在才建立）
    metadata.create_all(engine)
    # 遍歷 DataFrame 的每一列資料
    for _, row in df.iterrows():
        # 使用 SQLAlchemy 的 insert 語句建立插入語法
        insert_stmt = insert(sale_price_table).values(**row.to_dict())

        # 加上 on_duplicate_key_update 的邏輯：
        # 若主鍵重複（id 已存在），就更新 name 與 score 欄位為新值
        update_stmt = insert_stmt.on_duplicate_key_update(
            **{
                col.name: insert_stmt.inserted[col.name]
                for col in sale_price_table.columns
            }
        )

        # 執行 SQL 語句，寫入資料庫
        with engine.begin() as conn:
            conn.execute(update_stmt)


# 註冊 task, 有註冊的 task 才可以變成任務發送給 rabbitmq
@app.task()
def crawler_actual_sale_price(city = str):
    SECONDS_DELAY = 5 # 等待網頁載入的秒數
    REQUEST_TIMEOUT = 60 # requests 的逾時時間
    DIRECTORY = 'data'
    PATH_CITIES_FILE = '/home/pinyu/destination/crawler-actual-price-registration-data/cities.json'  # 城市與行政區資料檔案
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
        "qryType": "biz",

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
        dir_path = os.path.join("sale_price_data", CITY_NAME)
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

        # 欄位重新命名
        column_mapping = {
        "AA11": "land_use_zone",       # 使用分區
        "AA12": "land_use_type",       # 使用類別
        "a": "address",                # 地址
        "b": "building_type",          # 建物型態
        "bn": "community_name",        # 社區名稱
        "bs": "layout_note",           # 建物現況格局備註
        "bu": "house_number",          # 建物門牌
        "cinfo": "declared_area",      # 公告建坪
        "city": "city_code",           # 縣市代碼
        "commid": "community_id",      # 社區代碼
        "cp": "parking_type_code",     # 車位型態代碼
        "e": "transaction_date",       # 成交日期
        "es": "parking_note",          # 車位備註
        "f": "floor",                  # 樓層
        "fi": "building_note",         # 建物備註
        "g": "parking_price",          # 車位總價
        "id": "record_id",             # 資料編號
        "j": "main_area",              # 主建物面積
        "k": "auxiliary_area",         # 附屬建物面積
        "l": "balcony_area",           # 陽台面積
        "lat": "latitude",             # 緯度
        "lon": "longitude",            # 經度
        "m": "basement_floors",        # 地下層數
        "ma": "material",              # 建材
        "msg": "price_message",        # 價格說明
        "note": "note",                # 備註
        "p": "total_transfer_area",    # 建物移轉總面積
        "pimg": "image_type",          # 圖片類型
        "pu": "usage",                 # 使用用途
        "punit": "total_price_unit",   # 總價單位
        "r": "total_floors",           # 總樓層數
        "reid": "registration_id",     # 實價登錄編號
        "s": "transfer_area",          # 建物移轉面積
        "sq": "hash",                  # 加密碼
        "t": "object_type",            # 交易標的
        "town": "town_code",           # 鄉鎮市區代碼
        "tp": "total_price",           # 總價
        "tunit": "unit_price_unit",    # 單價單位
        "type": "transaction_type",    # 交易類型
        "unit": "unit_price",          # 單價
        "v": "layout"                  # 格局（例如：3房2廳1衛）
        }

        if response.status_code == 200:
            response_text = response.text
            # 字串處理
            ndjson_content1 = re.sub(r'[\[\]]', '', response_text) 
            ndjson_content2 = re.sub(r'\},\{', '}\n{', ndjson_content1)

            # 將資料逐行轉換成字典
            new_lines = []
            for line in ndjson_content2.strip().split('\n'):
                try:
                    item = json.loads(line)
                    new_item = {column_mapping.get(k, k): v for k, v in item.items()}  # 改欄位名稱
                    new_lines.append(json.dumps(new_item, ensure_ascii=False))
                except json.JSONDecodeError as e:
                    print(f"JSON decode error: {e}, skipping line: {line}")
                  # 覆寫存檔
            with open(file_path, 'w', encoding='utf-8') as f:
                f.write('\n'.join(new_lines))

        else:
            raise Exception(f"Failed to fetch data for {DISTRICT_NAME} at URL: {query['url']}, status code: {response.status_code}")

        time.sleep(SECONDS_DELAY)
