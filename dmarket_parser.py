# dmarket_parser.py
import requests
import psycopg2  # <-- Используем psycopg2 (через наш database.py)
import json
import config
import database  # <-- Наш модуль для подключения к PostgreSQL


def fetch_dmarket_data(session, buff_name, dmarket_search_title):
    """
    Ищет предмет на DMarket, обновляет/добавляет топ-100
    и удаляет из БД устаревшие лоты для этого предмета.
    (Версия для PostgreSQL)
    """
    print(f"[API] DMarket: Поиск \"{dmarket_search_title}\"...")

    params = {
        'side': 'market', 'orderBy': 'price', 'orderDir': 'asc',
        'title': dmarket_search_title, 'gameId': 'a8db', 'limit': 100,
        'currency': 'USD', 'platform': 'browser', 'isLoggedIn': 'false'
    }

    try:
        resp = session.get(config.DMARKET_API_URL, params=params, timeout=10)
        resp.raise_for_status()
        data = resp.json()

    except requests.exceptions.RequestException as e:
        print(f"[Error] DMarket: Ошибка сети при поиске '{dmarket_search_title}': {e}")
        return
    except requests.exceptions.JSONDecodeError:
        print(f"[Error] DMarket: Не удалось расшифровать JSON. Ответ: {resp.text[:200]}...")
        return

    items = data.get('objects', [])

    # 1. Сбор данных из API
    items_to_insert = []
    all_found_ids = set()

    if not items:
        print(f"[Info] DMarket: 0 предметов найдено для \"{dmarket_search_title}\".")

    for item in items:
        try:
            item_id = item.get('itemId')
            if not item_id:
                continue

            all_found_ids.add(item_id)
            extra = item.get('extra', {})

            # Новые поля
            offer_id = extra.get('offerId')
            float_part_value = extra.get('floatPartValue')
            tradable_bool = extra.get('tradable', False)
            tradable_int = 1 if tradable_bool else 0

            # Старые поля
            title = item.get('title')
            price_str = item.get('price', {}).get('USD', "0")
            price_cents = int(price_str) if price_str.isdigit() else 0
            float_val = extra.get('floatValue')
            paint_seed = extra.get('paintSeed')
            stickers_list = extra.get('stickers')
            stickers_json = json.dumps(stickers_list) if stickers_list else None

            # <<< ДОБАВЛЕНО 1: Парсим 'collection'
            collection_list = extra.get('collection')
            collection_json = json.dumps(collection_list) if collection_list else None

            items_to_insert.append((
                item_id, title, buff_name, price_cents, float_val, paint_seed, stickers_json,
                offer_id, float_part_value, tradable_int,
                collection_json  # <<< ДОБАВЛЕНО 2: Добавляем в кортеж
            ))
        except Exception as e:
            print(f"[Error] DMarket: Ошибка парсинга одного из 'objects': {e}")

    # 2. Транзакция с БД
    try:
        with database.get_db_connection() as conn:
            with conn.cursor() as cursor:

                # --- ЗАДАЧА 2: Удаление старых ---
                if all_found_ids:
                    placeholders = ', '.join('%s' for _ in all_found_ids)
                    params_tuple = (dmarket_search_title,) + tuple(all_found_ids)

                    delete_query = f"""
                        DELETE FROM dmarket_items
                        WHERE title = %s AND item_id NOT IN ({placeholders})
                    """
                    cursor.execute(delete_query, params_tuple)
                else:
                    cursor.execute("DELETE FROM dmarket_items WHERE title = %s", (dmarket_search_title,))

                print(f"[DB] DMarket: Удалено {cursor.rowcount} старых предметов для \"{dmarket_search_title}\".")

                # --- ЗАДАЧА 1: Обновление/Добавление новых ---
                if items_to_insert:
                    # <<< ДОБАВЛЕНО 3: Обновляем SQL-запрос
                    upsert_query = """
                        INSERT INTO dmarket_items 
                        (item_id, title, buff_name, price_usd_cents, float_value, paint_seed, stickers_json,
                         offer_id, float_part_value, tradable, collection_json)
                        VALUES 
                        (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                        ON CONFLICT (item_id) DO UPDATE SET
                            title = EXCLUDED.title,
                            buff_name = EXCLUDED.buff_name,
                            price_usd_cents = EXCLUDED.price_usd_cents,
                            float_value = EXCLUDED.float_value,
                            paint_seed = EXCLUDED.paint_seed,
                            stickers_json = EXCLUDED.stickers_json,
                            offer_id = EXCLUDED.offer_id,
                            float_part_value = EXCLUDED.float_part_value,
                            tradable = EXCLUDED.tradable,
                            collection_json = EXCLUDED.collection_json;
                    """

                    cursor.executemany(upsert_query, items_to_insert)
                    print(f"[DB] DMarket: Сохранено/Обновлено {len(items_to_insert)} предложений.")

    except (Exception, psycopg2.Error) as e:
        print(f"[DB Error] DMarket: Ошибка транзакции в БД: {e}")
