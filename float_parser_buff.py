# float_parser.py
import requests
import psycopg2  # <-- Добавили для отлова ошибок
import json
import config  # <-- Импортируем наш конфиг
import database  # <-- Наш модуль для подключения к PostgreSQL


def fetch_float_data(float_session, goods_id, item_name):
    """
    Делает запрос к API флоатов для одного goods_id и сохраняет данные в 'float_prices'.
    (Версия для PostgreSQL)
    """
    print(f"[API] Запрос float-данных для: {item_name} (ID: {goods_id})")
    params = {'game': 'cs2', 'goods_id': goods_id}

    try:
        resp = float_session.get(config.FLOAT_API_URL, params=params, timeout=10)

        if resp.status_code == 401 or resp.status_code == 403:
            print(f"[Error] Ошибка 401/403 (Unauthorized/Forbidden) для goods_id={goods_id}")
            print("-> ВАШ ТОКЕН 'FLOAT_API_TOKEN' в config.py недействителен.")
            return 'STOP'  # Сигнал для остановки

        resp.raise_for_status()
        data = resp.json()

    except requests.exceptions.RequestException as e:
        print(f"[Error] Ошибка сети для goods_id={goods_id}: {e}")
        return
    except requests.exceptions.JSONDecodeError:
        print(f"[Error] Не удалось расшифровать JSON. Ответ: {resp.text[:200]}...")
        return

    # --- Блок парсинга JSON (без изменений) ---
    try:
        sales_data = data.get('info', [{}])[0].get('sales', [])
    except (AttributeError, IndexError):
        print(f"[Info] Неожиданная структура JSON для {goods_id}")
        return

    if not sales_data:
        print(f"[Info] Нет 'sales' данных для goods_id={goods_id}")
        return

    prices_to_insert = []
    for sale_range in sales_data:
        # Мы парсим только те, у которых есть диапазон
        if 'min_float' in sale_range and 'max_float' in sale_range:
            prices_to_insert.append((
                goods_id,
                sale_range.get('min_float'),
                sale_range.get('max_float'),
                sale_range.get('min_price'),
                sale_range.get('sell_num')
            ))

    if not prices_to_insert:
        print(f"[Info] Не найдено диапазонов float (только общая сводка) для {goods_id}")
        return

    # --- Блок транзакции с БД (переписан для PostgreSQL) ---
    try:
        # <<< ИЗМЕНЕНИЕ: Используем `with` и нашу helper-функцию
        with database.get_db_connection() as conn:
            with conn.cursor() as cursor:
                # <<< ИЗМЕНЕНИЕ: SQL-запрос заменен на 'ON CONFLICT DO UPDATE'
                # Уникальный ключ в 'float_prices': (goods_id, min_float, max_float)
                upsert_query = """
                    INSERT INTO float_prices 
                    (goods_id, min_float, max_float, min_price, sell_num)
                    VALUES (%s, %s, %s, %s, %s)
                    ON CONFLICT (goods_id, min_float, max_float) DO UPDATE SET
                        min_price = EXCLUDED.min_price,
                        sell_num = EXCLUDED.sell_num;
                """

                # <<< ИЗМЕНЕНИЕ: executemany с новым запросом
                cursor.executemany(upsert_query, prices_to_insert)

                print(f"[DB] Сохранено/Обновлено {len(prices_to_insert)} float-диапазонов для {goods_id}")

        # `with` блоки автоматически обработают conn.commit() / conn.close()

    except (Exception, psycopg2.Error) as e:
        print(f"[DB Error] Ошибка сохранения float-данных в БД: {e}")
