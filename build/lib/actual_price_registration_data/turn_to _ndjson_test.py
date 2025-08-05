import json
import re

PATH_CITIES_FILE = "/home/pinyu/destination/crawler-actual-price-registration-data/二水鄉.json" 
with open(PATH_CITIES_FILE, 'r', encoding='utf-8') as f:
    content = json.load(f)
    # clean_content = content.replace("[", "")
    # clean_content = clean_content.replace("]", "")
    ndjson_content1 = re.sub(r'[]', '', content)
    ndjson_content = re.sub(r'\},\{', '}\n{', ndjson_content1)
print(ndjson_content)

with open("output.ndjson", 'w', encoding='utf-8') as f:
    f.write(ndjson_content)
    f.write("\n")  # Ensure the last line ends with a newline character
print("NDJSON file created successfully.")


