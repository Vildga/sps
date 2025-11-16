# item_parser.py
import requests
import psycopg2
import json
import time
import hashlib
import config
import database


def fetch_all_pages_and_save(session, job_name, exterior_code, min_price=None, max_price=None, category=None, itemset=None):
    """
    Парсит все страницы с предметами для одной категории ИЛИ коллекции.
    (Версия для PostgreSQL)
    """

    log_name = job_name if job_name else (category if category else itemset)

    print("=" * 60)
    print(f"[Start] {log_name} ({config.EXTERIORS_TO_PARSE.get(exterior_code)})")

    try:
        conn = database.get_db_connection()
        if not conn:
            print("[Error] Не удалось получить подключение к БД. Прерывание.")
            return
        cursor = conn.cursor()  # Открываем ОДИН курсор на всю функцию
    except (Exception, psycopg2.Error) as e:
        print(f"[DB Error] Не удалось подключиться к PostgreSQL: {e}")
        return

    total_saved = 0
    page_num = 1
    prev_items_hash = None
    known_total_pages = None

    while True:
        # --- Блок API ---
        params = {
            'game': 'csgo',
            'page_num': page_num,
            'tab': 'selling',
            'exterior': exterior_code,
            '_': int(time.time() * 1000)
        }
        if category:
            params['category'] = category
        elif itemset:
            params['itemset'] = itemset
        if min_price is not None:
            params['min_price'] = str(min_price)
        if max_price is not None:
            params['max_price'] = str(max_price)

        print(f"[API] GET page={page_num}  _={params['_']}")

        try:
            resp = session.get(config.ITEMS_API_URL, params=params, timeout=12)
        except requests.exceptions.RequestException as e:
            print(f"[Error] network error on page {page_num}: {e}")
            break

        print(f"[HTTP] status={resp.status_code}")
        if resp.status_code != 200:
            print(f"[Error] HTTP {resp.status_code}: {resp.text[:300]}")
            break

        try:
            data = resp.json()
        except requests.exceptions.JSONDecodeError as e:
            print(f"[Error] can't decode json on page {page_num}: {e}")
            print(f"Server response was: {resp.text[:200]}...")
            break

        if isinstance(data, dict) and data.get('code') and data.get('code') != 'OK':
            print(f"[API] code != OK: {data}")
            print("-> Сессия/куки устарели. Обнови 'ITEMS_COOKIES' в config.py.")
            break

        # --- Блок парсинга JSON ---
        items = data.get('data', {}).get('items', [])
        items_string = json.dumps(items, sort_keys=True)
        current_items_hash = hashlib.md5(items_string.encode()).hexdigest()

        if prev_items_hash == current_items_hash:
            print(f"[Check] Список 'items' на page={page_num} совпал с page={page_num - 1}.")
            print("[Stop] Cчитаем, что страниц больше нет.")
            break
        prev_items_hash = current_items_hash

        page_info = data.get('data', {}).get('page_info', {})
        if page_num == 1:
            known_total_pages = page_info.get('total_page')
            total_count = page_info.get('total_count')
            print(f"[Info] total_page={known_total_pages} total_count={total_count}")

        if not items:
            print(f"[Info] page {page_num} вернула 0 items — заканчиваем.")
            break

        items_to_insert = []
        for it in items:
            goods_info = it.get('goods_info') or {}
            info = goods_info.get('info') or {}
            tags = info.get('tags') or {}
            exterior_obj = tags.get('exterior') or {}
            exterior_tag = exterior_obj.get('internal_name') or exterior_obj.get('localized_name')

            item_id = it.get('id')
            item_name = it.get('name') or it.get('market_hash_name')
            item_sell_price = it.get('sell_min_price')
            item_buy_price = it.get('buy_max_price')

            # <<< НОВАЯ ПРОВЕРКА НА НОЖ (или перчатки) >>>
            # Если имя существует и начинается с ★, пропускаем его
            if item_name and item_name.startswith('★'):
                print(f"[Skip] Пропуск редкого предмета (нож/перчатки): {item_name}")
                continue # <-- Переходим к следующему предмету в 'items'

            items_to_insert.append((
                item_id,
                item_name,
                item_sell_price,
                item_buy_price,
                exterior_tag
            ))

        # --- Блок транзакции с БД ---
        if items_to_insert:
            try:
                upsert_query = """
                    INSERT INTO items (id, name, sell_min_price, buy_max_price, exterior_tag)
                    VALUES (%s, %s, %s, %s, %s)
                    ON CONFLICT (id) DO UPDATE SET
                        name = EXCLUDED.name,
                        sell_min_price = EXCLUDED.sell_min_price,
                        buy_max_price = EXCLUDED.buy_max_price,
                        exterior_tag = EXCLUDED.exterior_tag;
                """
                cursor.executemany(upsert_query, items_to_insert)
                conn.commit()
                saved = len(items_to_insert)
                total_saved += saved
                print(f"[DB] page {page_num}: saved {saved}, total_saved={total_saved}")
            except (Exception, psycopg2.Error) as e:
                print(f"[DB Error] Ошибка при вставке данных страницы {page_num}: {e}")
                conn.rollback()

        # --- Блок логики цикла ---
        if known_total_pages and page_num >= known_total_pages:
            print("[Info] reached known total_page — finish.")
            break
        if page_num >= config.SAFETY_MAX_PAGES:
            print("[Warning] reached safety max pages — stop.")
            break

        page_num += 1
        time.sleep(config.PAGE_DELAY)

    # --- Конец функции ---
    if cursor:
        cursor.close()
    if conn:
        conn.close()

    print(f"[Finish] {log_name} ({config.EXTERIORS_TO_PARSE.get(exterior_code)}) total_saved={total_saved}")
    print("=" * 60)
