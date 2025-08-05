import json
import re

PATH_CITIES_FILE = "/home/pinyu/destination/crawler-actual-price-registration-data/二水鄉.json" 
with open(PATH_CITIES_FILE, 'r', encoding='utf-8') as f:
    content = json.load(f)
    content = json.dumps(content, ensure_ascii=False)  # 將 JSON 轉換為字串，並保持中文字符
    # clean_content = content.replace("[", "")
    # clean_content = clean_content.replace("]", "")
    ndjson_content1 = re.sub(r'[\[\]]', '', content)
    ndjson_content = re.sub(r'\},\{', '}\n{', ndjson_content1)
print(ndjson_content)



# 欄位重新命名
COLUMN_MAPPING = {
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

with open("output.ndjson", 'w', encoding='utf-8') as f:
    
    # 將 NDJSON 內容轉換為字典列表
    for item in ndjson_content.split('\n'):
        if not isinstance(item, dict):
            print(f"跳過非字典資料：{item}")
        continue
    f.write(item)
print("NDJSON file created successfully.")


