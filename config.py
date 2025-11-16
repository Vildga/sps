# config.py

# --- База данных ---
DB_FILE = "buff_items.db"

# --- Настройки задержек ---
SAFETY_MAX_PAGES = 10
PAGE_DELAY = 0.4  # пауза между страницами
QUALITY_PAUSE = 1  # пауза между качествами

# --- API парсера предметов (старый) ---
ITEMS_API_URL = "https://buff.163.com/api/market/goods"

ITEMS_HEADERS = {
    'accept': 'application/json, text/javascript, */*; q=0.01',
    'accept-language': 'en,uk;q=0.9,en-US;q=0.8,ru;q=0.7',
    'cache-control': 'no-cache',
    'pragma': 'no-cache',
    'priority': 'u=1, i',
    'referer': 'https://buff.163.com/market/csgo',
    'sec-ch-ua': '"Chromium";v="142", "Google Chrome";v="142", "Not_A Brand";v="99"',
    'sec-ch-ua-mobile': '?0',
    'sec-ch-ua-platform': '"Windows"',
    'sec-fetch-dest': 'empty',
    'sec-fetch-mode': 'cors',
    'sec-fetch-site': 'same-origin',
    'user-agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/142.0.0.0 Safari/537.36',
    'x-requested-with': 'XMLHttpRequest'
}

ITEMS_COOKIES = {
    'Device-Id': 'TNhO6b4WXAljk1p79jYn',
    'P_INFO': '380-991047488|1753828333|1|netease_buff|00&99|null&null&null#UA&null#10#0|&0||380-991047488',
    'Locale-Supported': 'en',
    'game': 'csgo',
    'remember_me': 'U1084445920|PMKtL93HFAtgidzzRkvkkHYq7YPADtcP',
    'session': '1-zMpQUmlKBxtzjVu4C_m1uuqqrD5vICYFmdGaD-la1ELZ2020461496', # <-- Меняйте этот, когда он "умрет"
    'csrf_token': 'ImVhOTg2Mzk1NmE0OWM1OGUxNDIzZmJlZDIyZDJkY2Y4MDgzZjhlYTIi.aRG2lw.wyAfiUxBMmrmCZ5Hv6AkOYG_pGQ'
}

EXTERIORS_TO_PARSE = {
    'wearcategory0': 'Factory New',
    'wearcategory1': 'Minimal Wear',
    'wearcategory2': 'Field-Tested'
}


# --- API парсера флоатов (новый) ---
FLOAT_API_URL = "https://buff.163.com/api/market/enterprise/float/items"

# !!! ВАЖНО: Вставьте сюда свой рабочий токен
FLOAT_API_TOKEN = '6a16db5ee85b4b0889412ef79af3416e' # <-- Меняйте этот, когда он "умрет"

FLOAT_HEADERS = {
    'accept': 'application/json',
    'Authorization': f'Bearer {FLOAT_API_TOKEN}'
}

LIQUIDITY_API_URL = "https://buff.163.com/api/market/enterprise/items/liquidity_rank"

DMARKET_API_URL = "https://api.dmarket.com/exchange/v1/market/items"

DB_HOST = 'localhost'
DB_PORT = 15432
DB_NAME = 'market_db'
DB_USER = 'market_user'
DB_PASS = 'bmdm294ds1'

PROXY_FILE = "proxies.txt"
