# main.py
import requests
import time
import config
import database
import item_parser_buff
import float_parser_buff
import liquidity_parser_buff
import dmarket_parser
import currency_parser

# --- [НОВАЯ ЛОГИКА] Настройка интервалов (в секундах) ---
# Главный цикл будет "тикать" (просыпаться) раз в 60 секунд
MAIN_LOOP_SLEEP = 60

# DMarket: каждые 5 минут (300 сек)
DMARKET_INTERVAL = 5 * 60

# Buff (вся пачка): каждые 20 минут (1200 сек)
BUFF_INTERVAL = 20 * 60

# Валюта: каждый час (3600 сек)
CURRENCY_INTERVAL = 60 * 60


# --- Обертка для парсера курса валют ---
def run_currency_parser(session):
    """Запускает парсер курса валют."""
    print("--- ЗАПУСК ПАРСЕРА ВАЛЮТ ---")
    database.setup_currency_table()
    currency_parser.run(session)
    print("--- ПАРСЕР ВАЛЮТ ЗАВЕРШЕН ---")


# --- Обертка для парсера предметов Buff ---
def run_item_parser(session):
    """
    (НОВАЯ ЛОГИКА)
    Запускает парсер предметов Buff, основываясь на 'parsing_jobs'.
    """
    print("--- ЗАПУСК ПАРСERA ПРЕДМЕТОВ (Buff) ---")

    # 1. Получаем задания, которые "пора" выполнить
    pending_jobs = database.get_pending_jobs()

    if not pending_jobs:
        print("[ItemParser] Нет ожидающих заданий 'buff_items'. Пропуск.")
        return

    print(f"[ItemParser] Получено {len(pending_jobs)} заданий. Начинаю выполнение.")

    # 2. Выполняем каждое задание
    for job in pending_jobs:
        job_id, platform, job_name, category, itemset, exterior_code, min_price, max_price = job

        if platform != 'buff_items':
            print(f"[ItemParser] Пропуск 'job_id {job_id}' (платформа {platform})")
            continue

        log_id = job_name if job_name else (category if category else itemset)
        print(f"\n--- [Job {job_id}] Запуск: {platform} - {log_id} ({exterior_code}) ---")

        item_parser_buff.fetch_all_pages_and_save(
            session=session,
            job_name=job_name,
            exterior_code=exterior_code,
            min_price=min_price,
            max_price=max_price,
            category=category,
            itemset=itemset
        )

        database.update_job_timestamp(job_id)
        print(f"--- [Job {job_id}] Завершено. ---")
        time.sleep(config.QUALITY_PAUSE)

    print("--- ПАРСЕР ПРЕДМЕТОВ ЗАВЕРШЕН ---")


# --- Обертка для парсера Float Buff ---
def run_float_parser(session):
    """
    (СТАРАЯ ЛОГИКА)
    Запускает парсер флоатов (Buff) для ВСЕХ предметов в 'items'.
    """
    print("--- ЗАПУСК ПАРСЕРА ФЛОАТОВ (Buff) ---")
    database.setup_float_database()

    all_items = database.get_all_items_from_db()
    if not all_items:
        print("[FloatParser] Нет предметов в 'items' для парсинга. Пропуск.")
        return

    print(f"[FloatParser] Найдено {len(all_items)} предметов для проверки float.")
    for i, (goods_id, item_name) in enumerate(all_items):
        print(f"[Job {i + 1}/{len(all_items)}] {item_name}")

        result = float_parser_buff.fetch_float_data(session, goods_id, item_name)

        if result == 'STOP':
            print("[FloatParser] Ошибка токена. Прерывание парсинга float.")
            break

        time.sleep(config.PAGE_DELAY)

    print("--- ПАРСЕР ФЛОАТОВ ЗАВЕРШЕН ---")


# --- Обертка для парсера Liquidity Buff ---
def run_liquidity_parser(session):
    """
    (СТАРАЯ ЛОГИКА)
    Запускает парсер ликвидности (Buff) для ВСЕХ предметов в 'items'.
    """
    print("--- ЗАПУСК ПАРСERA ЛИКВИДНОСТИ (Buff) ---")
    database.update_items_schema()

    all_items = database.get_all_items_from_db()
    if not all_items:
        print("[LiquidityParser] Нет предметов в 'items'. Пропуск.")
        return

    print(f"[LiquidityParser] Найдено {len(all_items)} предметов для проверки ликвидности.")
    for i, (goods_id, item_name) in enumerate(all_items):
        print(f"[Job {i + 1}/{len(all_items)}] {item_name}")

        result = liquidity_parser_buff.fetch_liquidity_data(session, goods_id, item_name)

        if result == 'STOP':
            print("[LiquidityParser] Ошибка токена. Прерывание парсинга ликвидности.")
            break

        time.sleep(config.PAGE_DELAY)

    print("--- ПАРСЕР ЛИКВИДНОСТИ ЗАВЕРШЕН ---")


# --- Обертка для парсера DMarket ---
def run_dmarket_parser(session):
    """
    (СТАРАЯ ЛОГИКА)
    Запускает парсер DMarket для ВСЕХ УНИКАЛЬНЫХ предметов из 'items'.
    """
    print("--- ЗАПУСК ПАРСЕРА DMARKET ---")
    database.setup_dmarket_database()
    database.update_dmarket_schema()

    items_to_search = database.get_distinct_items_for_search()
    if not items_to_search:
        print("[DMarketParser] Нет уникальных предметов в 'items' (от Buff) для поиска. Пропуск.")
        return

    print(f"[DMParser] Найдено {len(items_to_search)} уникальных предметов для поиска.")
    for i, (buff_name, exterior_code) in enumerate(items_to_search):

        exterior_name = config.EXTERIORS_TO_PARSE.get(exterior_code)
        if not exterior_name:
            print(f"[Skip] Неизвестный exterior_code: {exterior_code} для {buff_name}")
            continue

        dmarket_title = f"{buff_name} ({exterior_name})"

        print(f"[Job {i + 1}/{len(items_to_search)}] {dmarket_title}")
        dmarket_parser.fetch_dmarket_data(session, buff_name, dmarket_title)
        time.sleep(config.PAGE_DELAY)

    print("--- ПАРСЕР DMARKET ЗАВЕРШЕН ---")


# --- [НОВАЯ ЛОГИКА] Точка входа ---
if __name__ == "__main__":

    # 1. Единоразовая настройка (запускается 1 раз при старте)
    print("--- [MAIN] Инициализация базы данных... ---")
    database.setup_database()
    database.setup_float_database()
    database.setup_dmarket_database()
    database.setup_currency_table()
    database.setup_jobs_table()
    database.setup_service_health_table()
    database.update_items_schema()
    database.update_dmarket_schema()
    database.update_jobs_table_schema()

    # 2. Создаем сессии ОДИН РАЗ
    print("--- [MAIN] Создание HTTP сессий... ---")

    buff_session = requests.Session()
    buff_session.headers.update(config.ITEMS_HEADERS)
    buff_session.cookies.update(config.ITEMS_COOKIES)

    buff_enterprise_session = requests.Session()
    buff_enterprise_session.headers.update(config.FLOAT_HEADERS)

    dmarket_session = requests.Session()
    dmarket_session.headers.update({
        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/110.0.0.0 Safari/537.36'
    })

    # 3. [НОВАЯ ЛОГИКА] Инициализация таймеров
    # (Устанавливаем в 0, чтобы все запустилось при первом тике)
    last_run_buff = 0
    last_run_dmarket = 0
    last_run_currency = 0

    print("--- [MAIN] Запуск главного цикла (Ticker)... ---")

    # 4. Главный бесконечный "Тикер"
    while True:
        try:
            current_time = time.time()

            # --- ЗАДАЧА 1: КУРС (каждый час) ---
            if current_time - last_run_currency > CURRENCY_INTERVAL:
                print("\n--- [MAIN Ticker] Пришло время обновить курс валют ---")
                run_currency_parser(dmarket_session)
                database.update_worker_status('currency_worker')  # <<< "Відстук"
                last_run_currency = time.time()

            # --- ЗАДАДА 2: BUFF (каждые 20 минут) ---
            if current_time - last_run_buff > BUFF_INTERVAL:
                print("\n--- [MAIN Ticker] Пришло время 20-минутного цикла Buff ---")

                run_item_parser(buff_session)
                database.update_worker_status('buff_items_worker')  # <<< "Відстук"

                run_float_parser(buff_enterprise_session)
                database.update_worker_status('buff_float_worker')  # <<< "Відстук"

                run_liquidity_parser(buff_enterprise_session)
                database.update_worker_status('buff_liquidity_worker')  # <<< "Відстук"

                last_run_buff = time.time()

            # --- ЗАДАЧА 3: DMARKET (каждые 5 минут) ---
            if current_time - last_run_dmarket > DMARKET_INTERVAL:
                print("\n--- [MAIN Ticker] Пришло время 5-минутного цикла DMarket ---")
                run_dmarket_parser(dmarket_session)
                database.update_worker_status('dmarket_worker')  # <<< "Відстук"
                last_run_dmarket = time.time()

            # --- Сон ---
            print(f"[MAIN Ticker] Проверка завершена. Сон {MAIN_LOOP_SLEEP} сек...")
            time.sleep(MAIN_LOOP_SLEEP)

        except KeyboardInterrupt:
            print("\n[MAIN] Остановка по команде (Ctrl+C).")
            break
        except Exception as e:
            print(f"[MAIN Error] Критическая ошибка в главном цикле: {e}")
            print("Перезапуск через 5 минут...")
            time.sleep(300)
