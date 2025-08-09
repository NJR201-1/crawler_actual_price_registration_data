import pandas as pd
import requests
from sqlalchemy import create_engine  # 建立資料庫連線的工具（SQLAlchemy）
from sqlalchemy import BigInteger,Integer, Column, Date, Float, MetaData, String, Table, Boolean  # SQLAlchemy 的資料型別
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
from selenium import webdriver
from selenium.webdriver.common.desired_capabilities import DesiredCapabilities
from selenium.webdriver.chrome.options import Options
from webdriver_manager.chrome import ChromeDriverManager # pipenv install webdriver-manager
from selenium.webdriver.chrome.service import Service
import undetected_chromedriver as uc



def upload_data_to_mysql(df: pd.DataFrame):
    # 定義資料庫連線字串（MySQL 資料庫）
    # 格式：mysql+pymysql://使用者:密碼@主機:port/資料庫名稱
    # 上傳到 mydb, 同學可切換成自己的 database
    address = f"mysql+pymysql://{MYSQL_ACCOUNT}:{MYSQL_PASSWORD}@{MYSQL_HOST}:{MYSQL_PORT}/actual_price_registration_data"

    # 建立 SQLAlchemy 引擎物件
    engine = create_engine(address)
    # 定義資料表結構，對應到 MySQL 中的 stock_price_table 表
    metadata = MetaData()
    sale_price_table = Table(
        "HouseSalePrice",
        metadata,
        Column("total_price", BigInteger, primary_key=True),              # tp 總價
        Column("town_code", String(50), primary_key=True),             # town 鄉鎮市區代碼
        Column("total_price_unit", BigInteger),                        # punit 總價單位
        Column("unit_price_unit", Integer),                            # tunit 單價單位
        Column("usage", String(50)),                                   # pu 使用用途
        Column("transaction_type", String(50)),                        # type 交易類型
        Column("total_floors", Integer),                               # r 總樓層數
        Column("total_transfer_area", Integer),                        # p 建物移轉總面積
        Column("note", String(200)),                                    # note 備註
        Column("transfer_area", String(20)),                                # s 建物移轉面積
        Column("registration_id", String(50)),                         # reid 實價登錄編號
        Column("price_message", String(50)),                           # msg 價格說明
        Column("parking_price", Integer),                              # g 車位總價
        Column("object_type", String(50)),                             # t 交易標的
        Column("latitude", Float),                                     # lat 緯度
        Column("layout", String(50)),                                  # v 格局
        Column("balcony_area", Integer),                               # l 陽台面積
        Column("parking_note", String(20)),                                 # es 車位備註
        Column("auxiliary_area", Integer),                             # k 附屬建物面積
        Column("record_id", Integer),                                  # id 資料編號
        Column("basement_floors", String(50)),                         # m 地下層數
        Column("longitude", Float),                                    # lon 經度
        Column("unit_price", Integer),                                 # unit 單價
        Column("community_id", String(50)),                            # commid 社區代碼
        Column("floor", String(50)),                                   # f 樓層
        Column("has_main_parking", String(50)),                        # 對應 parkmain：是否有主車位
        Column("building_name_mark", String(50)),                      # 對應 mark：建物名稱標示或備註
        Column("elevator_type", String(50)),                           # 對應 el：電梯類型（有無或型式）
        Column("main_area", Integer),                                  # j 主建物面積
        Column("land_use_zone", String(50)),                           # AA11 使用分區
        Column("layout_note", String(50)),                                  # bs 建物現況格局備註
        Column("transaction_date", String(50)),                        # e 成交日期
        Column("parking_type_code", Integer),                          # cp 車位型態代碼
        Column("image_type", String(50)),                              # pimg 圖片類型
        Column("address", String(150)),                                 # a 地址
        Column("city_code", String(50), primary_key=True),             # city 縣市代碼
        Column("community_name", String(50)),                          # bn 社區名稱
        Column("hash", String(150)),                                    # sq 加密碼
        Column("building_type", String(50)),                           # b 建物型態
        Column("building_note", String(50)),                           # fi 建物備註
        Column("land_use_type", String(50)),                           # AA12 使用類別
        Column("house_number", String(50)),                            # 建物門牌（bu）
        Column("declared_area", String(50)),                           # 公告建坪（cinfo）
        Column("material", String(50)),                                # 建材（ma）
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
def crawler_actual_sale_price(city:str):
    SECONDS_DELAY = 5 # 等待網頁載入的秒數
    REQUEST_TIMEOUT = 60 # requests 的逾時時間
    DIRECTORY = 'data'
    # PATH_CITIES_FILE = os.environ.get(
    #     "CITIES_FILE_PATH", 
    #     '/actual_price_registration_data/cities.json'
    # )
    PATH_CITIES_FILE = '/home/pinyu/destination/crawler_actual_price_registration_data/cities.json'  # 城市與行政區資料檔案
    URL_INDEX = 'https://lvr.land.moi.gov.tw/jsp/list.jsp'

    year = datetime.now().year - 1911  # 民國年
    month = datetime.now().month

    # 檢查檔案是否存在
    # if not os.path.exists(PATH_CITIES_FILE):
    #     print(f"Error: Cities file not found at {PATH_CITIES_FILE}")
    #     print(f"Current working directory: {os.getcwd()}")
    #     raise FileNotFoundError(f"Cities file not found: {PATH_CITIES_FILE}")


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
    # # 啟用 Performance Log
    # options = uc.ChromeOptions()
    # options.add_argument('--headless=new')  # ✅ 新版 headless 模式，舊的會崩
    # options.add_argument('--disable-gpu')
    # options.add_argument('--no-sandbox')
    # options.add_argument('--disable-blink-features=AutomationControlled')
    # options.add_argument('--disable-dev-shm-usage')
    # options.set_capability('goog:loggingPrefs', {'performance': 'ALL'})
    

    # # options.add_argument('--headless') # 可選
    # # driver_path = ChromeDriverManager().install()
    # # service = Service(driver_path)
    # driver = uc.Chrome(
    #     service=Service(ChromeDriverManager().install()),
    #     options=options
    # )
    
    #try:
    options = Options()
    options.add_argument('--headless=new')
    options.add_argument('--disable-gpu')
    options.add_argument('--no-sandbox')
    options.add_argument('--disable-blink-features=AutomationControlled')
    options.add_argument('--disable-dev-shm-usage')
    options.add_argument('--disable-extensions')
    options.add_argument('--disable-plugins-discovery')
    options.add_argument('--remote-debugging-port=9222')

# 使用標準 WebDriver
    driver = webdriver.Chrome(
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
    #print(queries[0],type(queries[0]))  # 印出第一個查詢網址  

    #try
    
    # CITY_NAME = f"{queries[0]['city'].get('name')}"
    # DISTRICT_NAME = f"{queries[0]['town'].get('name')}"
    # dir_path = os.path.join("sale_price_data", CITY_NAME)
    # if not os.path.exists(dir_path):
    #     os.makedirs(dir_path)
    # file_path = os.path.join(dir_path, f'{DISTRICT_NAME}.json')
    
    # if os.path.exists(file_path):
    #     print(f"File already exists for {CITY_NAME} {DISTRICT_NAME}, skipping...")
    

    #     #print(f"Query for {queries['town']['name']} at URL: {queries['url']}")

    #     try:
    #         response = requests.get(queries[0]['url'], timeout=REQUEST_TIMEOUT)
    #     except Exception as e:
    #         print(f"Error fetching data for {CITY_NAME} {DISTRICT_NAME} at URL: {queries[0]['url']}, Error: {e}")
        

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
        "v": "layout",                 # 格局（例如：3房2廳1衛）
        "parkmain": "has_main_parking",      # 是否有主車位
        "mark": "building_name_mark",        # 建案或樓名代號
        "el": "elevator_type",               # 電梯型式
        }

        # 要轉成整數的欄位
        INT_FIELDS = {
            "total_price",         # tp
            "total_price_unit",    # punit
            "unit_price_unit",     # tunit
            "total_floors",        # r
            "total_transfer_area", # p
            "parking_price",       # g
            "balcony_area",        # l
            "auxiliary_area",      # k
            "record_id",           # id
            "main_area",           # j
            "parking_type_code",   # cp
            "unit_price",          # unit
            "building_note",       # fi
            "has_main_parking",    # parkmain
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

                    # 遍歷每個欄位，對應到 INT_FIELDS 的就清洗
                    for key in INT_FIELDS:
                        value = new_item.get(key)
                        if isinstance(value, str):
                            cleaned = value.replace(",", "").strip()
                            if cleaned.isdigit():
                                new_item[key] = int(cleaned)
                            else:
                                new_item[key] = None  # 或保留原值，看你需求

                    new_lines.append(json.dumps(new_item, ensure_ascii=False))
                except json.JSONDecodeError as e:
                    print(f"JSON decode error: {e}, skipping line: {line}")
                    
            # 覆寫存檔
            with open(file_path, 'w', encoding='utf-8') as f:
                f.write('\n'.join(new_lines))
                f.flush()
                os.fsync(f.fileno()) # 確保寫入硬碟

            # 用 pandas 讀取 NDJSON 檔案
            df = pd.read_json(file_path, lines=True)
            df = df.fillna('0')

            # 上傳到 MySQL
            upload_data_to_mysql(df)


        else:
            raise Exception(f"Failed to fetch data for {DISTRICT_NAME} at URL: {query['url']}, status code: {response.status_code}")

        time.sleep(SECONDS_DELAY)
