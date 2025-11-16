# liquidity_parser.py
import requests
import psycopg2  # <-- Добавили для отлова ошибок
import config  # <-- Импортируем наш конфиг
import database  # <-- Наш модуль для подключения к PostgreSQL


def fetch_liquidity_data(session, goods_id, item_name):
    """
    Делает запрос к API ликвидности и ОБНОВЛЯЕТ запись в 'items'.
    (Версия для PostgreSQL)
    """
    print(f"[API] Запрос 'liquidity' для: {item_name} (ID: {goods_id})")
    params = {'game': 'cs2', 'goods_id': goods_id}

    try:
        # Используем сессию с Bearer токеном
        resp = session.get(config.LIQUIDITY_API_URL, params=params, timeout=10)

        if resp.status_code in [401, 403]:
            print(f"[Error] Ошибка 401/403 (Unauthorized/Forbidden) для goods_id={goods_id}")
            print("-> ВАШ ТОКЕН 'FLOAT_API_TOKEN' в config.py недействителен.")
            return 'STOP'

        resp.raise_for_status()
        data = resp.json()

    except requests.exceptions.RequestException as e:
        print(f"[Error] Ошибка сети для goods_id={goods_id}: {e}")
        return  # Пропускаем, идем к следующему
    except requests.exceptions.JSONDecodeError:
        print(f"[Error] Не удалось расшифровать JSON. Ответ: {resp.text[:200]}...")
        return  # Пропускаем

    # --- Блок парсинга JSON (без изменений) ---
    try:
        liquidity_rank = data['info'][0]['sales'][0]['liquidity_rank']
    except (AttributeError, IndexError, KeyError, TypeError):
        print(f"[Info] Неожиданная структура JSON, не найден 'liquidity_rank' для {goods_id}")
        print(f"Ответ: {data}")
        return

    if not liquidity_rank:
        print(f"[Info] 'liquidity_rank' пуст для goods_id={goods_id}")
        return

    # --- Блок транзакции с БД (переписан для PostgreSQL) ---
    try:
        # <<< ИЗМЕНЕНИЕ: Используем `with` и нашу helper-функцию
        with database.get_db_connection() as conn:
            with conn.cursor() as cursor:
                # <<< ИЗМЕНЕНИЕ: ? заменены на %s
                update_query = "UPDATE items SET liquidity_rank = %s WHERE id = %s"

                cursor.execute(update_query, (liquidity_rank, goods_id))

                print(f"[DB] Сохранен liquidity_rank='{liquidity_rank}' для {goods_id}")

        # `with` блоки автоматически обработают conn.commit() / conn.close()

    except (Exception, psycopg2.Error) as e:
        print(f"[DB Error] Ошибка сохранения liquidity в БД: {e}")
