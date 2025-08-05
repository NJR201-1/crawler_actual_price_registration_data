from actual_price_registration_data.tasks_crawler_sale_price import crawler_actual_sale_price

# for 迴圈, 可一次發送多個任務

for city in ["基隆市", "臺北市", "新北市", "桃園市", "宜蘭縣", "新竹市", "新竹縣", "苗栗縣", "南投縣", "彰化縣", "雲林縣", "臺中市", "嘉義市", "嘉義縣", "台南市", "高雄市", "屏東縣", "花蓮縣", "臺東縣", "澎湖縣", "金門縣", "連江縣"]:
    crawler_actual_sale_price.s(city=city).apply_async(queue="presale_price") # 發送任務
