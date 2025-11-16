# database.py
import psycopg2
import psycopg2.errors  # Для отлова конкретных ошибок
import config  # Импортируем наш конфиг с паролями


def get_db_connection():
    """
    Создает и возвращает новое подключение к PostgreSQL.
    """
    try:
        conn = psycopg2.connect(
            host=config.DB_HOST,
            port=config.DB_PORT,
            dbname=config.DB_NAME,
            user=config.DB_USER,
            password=config.DB_PASS
        )
        return conn
    except psycopg2.OperationalError as e:
        print(f"[DB Error] Не удалось подключиться к PostgreSQL: {e}")
        print(" -> Убедитесь, что Docker-контейнер 'db' запущен.")
        print(" -> Проверьте DB_HOST, DB_PORT, DB_NAME, DB_USER, DB_PASS в config.py.")
        return None


# --- Функции создания таблиц (CREATE IF NOT EXISTS) ---

def setup_database():
    """Создает таблицу 'items' (для Buff)"""
    sql = """
    CREATE TABLE IF NOT EXISTS items (
        id BIGINT PRIMARY KEY, 
        name TEXT,
        sell_min_price REAL,
        buy_max_price REAL,
        exterior_tag TEXT
    );
    """
    try:
        with get_db_connection() as conn:
            with conn.cursor() as cursor:
                cursor.execute(sql)
        print("[DB] Таблица 'items' готова.")
    except Exception as e:
        print(f"[DB Error] Ошибка при создании таблицы 'items': {e}")


def setup_float_database():
    """Создает таблицу 'float_prices' (для Buff)"""
    sql = """
    CREATE TABLE IF NOT EXISTS float_prices (
        id SERIAL PRIMARY KEY,
        goods_id BIGINT,
        min_float REAL,
        max_float REAL,
        min_price REAL,
        sell_num INTEGER,
        UNIQUE(goods_id, min_float, max_float),
        FOREIGN KEY(goods_id) REFERENCES items(id) ON DELETE CASCADE
    );
    """
    try:
        with get_db_connection() as conn:
            with conn.cursor() as cursor:
                cursor.execute(sql)
        print("[DB] Таблица 'float_prices' готова.")
    except Exception as e:
        print(f"[DB Error] Ошибка при создании таблицы 'float_prices': {e}")


def setup_dmarket_database():
    """Создает таблицу 'dmarket_items'"""
    sql = """
    CREATE TABLE IF NOT EXISTS dmarket_items (
        item_id TEXT PRIMARY KEY,
        title TEXT,
        buff_name TEXT,
        price_usd_cents INTEGER,
        float_value REAL,
        paint_seed INTEGER,
        stickers_json TEXT,
        offer_id TEXT,
        float_part_value TEXT,
        tradable INTEGER,
        collection_json TEXT  -- <<< ДОБАВЛЕНО
    );
    """
    try:
        with get_db_connection() as conn:
            with conn.cursor() as cursor:
                cursor.execute(sql)
        print("[DB] Таблица 'dmarket_items' готова.")
    except Exception as e:
        print(f"[DB Error] Ошибка при создании таблицы 'dmarket_items': {e}")


def setup_currency_table():
    """Создает таблицу 'currency_rates' для хранения курсов валют."""
    sql = """
    CREATE TABLE IF NOT EXISTS currency_rates (
        code TEXT PRIMARY KEY,
        rate REAL,
        last_updated TIMESTAMPTZ DEFAULT NOW()
    );
    """
    try:
        with get_db_connection() as conn:
            with conn.cursor() as cursor:
                cursor.execute(sql)
        print("[DB] Таблица 'currency_rates' готова.")
    except Exception as e:
        print(f"[DB Error] Ошибка при создании таблицы 'currency_rates': {e}")


def setup_jobs_table():
    """
    Создает таблицу 'parsing_jobs' для управления задачами парсеров.
    """
    sql = """
    CREATE TABLE IF NOT EXISTS parsing_jobs (
        job_id SERIAL PRIMARY KEY,
        platform TEXT NOT NULL,
        job_name TEXT,
        category TEXT,
        itemset TEXT,
        exterior_code TEXT,
        min_price REAL,
        max_price REAL,
        enabled BOOLEAN DEFAULT TRUE,
        parse_interval_seconds INTEGER DEFAULT 3600,
        last_parsed_at TIMESTAMPTZ,
        CONSTRAINT chk_category_or_itemset CHECK 
            ( (category IS NOT NULL AND itemset IS NULL) OR (category IS NULL AND itemset IS NOT NULL) )
    );
    """
    try:
        with get_db_connection() as conn:
            with conn.cursor() as cursor:
                cursor.execute(sql)
        print("[DB] Таблица 'parsing_jobs' готова.")
    except psycopg2.Error as e:
        # 42P07: duplicate_table. OK.
        # 42710: duplicate_object (если constraint уже есть). OK.
        if e.pgcode in ['42P07', '42710']:
            if conn: conn.rollback()
            pass  # Таблица или ограничение уже существуют, все в порядке
        else:
            print(f"[DB Error] Ошибка при создании таблицы 'parsing_jobs': {e}")


# --- Функции МИГРАЦИИ (обновления схем) ---

def update_items_schema():
    """Добавляет колонку 'liquidity_rank' в 'items'."""
    sql = "ALTER TABLE items ADD COLUMN IF NOT EXISTS liquidity_rank TEXT"
    try:
        with get_db_connection() as conn:
            with conn.cursor() as cursor:
                cursor.execute(sql)
        print("[DB] Схема 'items' обновлена (liquidity_rank).")
    except Exception as e:
        print(f"[DB Error] Ошибка при обновлении схемы 'items': {e}")


def update_dmarket_schema():
    """Добавляет новые колонки в 'dmarket_items'."""
    cols_to_add = [
        'offer_id TEXT',
        'float_part_value TEXT',
        'tradable INTEGER',
        'collection_json TEXT'  # <<< ДОБАВЛЕНО
    ]
    print("[DB] Проверка и обновление схемы 'dmarket_items'...")
    try:
        with get_db_connection() as conn:
            with conn.cursor() as cursor:
                for col_def in cols_to_add:
                    cursor.execute(f"ALTER TABLE dmarket_items ADD COLUMN IF NOT EXISTS {col_def}")
        print(f"[DB] Схема 'dmarket_items' обновлена ({len(cols_to_add)} колонки проверены).") # Немного изменил лог
    except Exception as e:
        print(f"[DB Error] Ошибка при обновлении схемы 'dmarket_items': {e}")


def update_jobs_table_schema():
    """Добавляет 'itemset' и 'job_name', если их нет."""
    print("[DB] Проверка и обновление схемы 'parsing_jobs'...")
    try:
        with get_db_connection() as conn:
            with conn.cursor() as cursor:

                # Шаг 1: Добавляем колонки.
                cursor.execute("ALTER TABLE parsing_jobs ADD COLUMN IF NOT EXISTS itemset TEXT")
                cursor.execute("ALTER TABLE parsing_jobs ADD COLUMN IF NOT EXISTS job_name TEXT")

                # Шаг 2: Пытаемся добавить ограничение
                try:
                    cursor.execute("""
                        ALTER TABLE parsing_jobs 
                        ADD CONSTRAINT chk_category_or_itemset CHECK 
                        ( (category IS NOT NULL AND itemset IS NULL) OR (category IS NULL AND itemset IS NOT NULL) )
                    """)
                except psycopg2.Error as e:
                    # <<< ИСПРАВЛЕНИЕ ЗДЕСЬ
                    # '42710' - это код для 'DUPLICATE_OBJECT'
                    if e.pgcode == '42710':
                        pass  # Ограничение уже существует, все ОK
                    else:
                        raise e  # Другая, неожиданная ошибка

        print("[DB] Схема 'parsing_jobs' обновлена.")
    except Exception as e:
        print(f"[DB Error] Ошибка при обновлении схемы 'parsing_jobs': {e}")


# --- Функции ВЫБОРКИ (SELECT) ---

def get_all_items_from_db():
    """Получает все ID предметов из таблицы 'items'."""
    print("[DB] Загрузка ID предметов из 'items'...")
    sql = "SELECT id, name FROM items"
    try:
        with get_db_connection() as conn:
            with conn.cursor() as cursor:
                cursor.execute(sql)
                all_items = cursor.fetchall()
        return all_items
    except Exception as e:
        print(f"[DB Error] Не удалось прочитать таблицу 'items': {e}")
        return []


def get_distinct_items_for_search():
    """Выбирает уникальные пары (name, exterior_tag) из 'items'."""
    print("[DB] Загрузка уникальных 'name' и 'exterior_tag' из 'items'...")
    sql = "SELECT DISTINCT name, exterior_tag FROM items WHERE name IS NOT NULL AND exterior_tag IS NOT NULL"
    try:
        with get_db_connection() as conn:
            with conn.cursor() as cursor:
                cursor.execute(sql)
                items_to_search = cursor.fetchall()
        return items_to_search
    except Exception as e:
        print(f"[DB Error] Не удалось прочить 'items' для поиска: {e}")
        return []


def get_pending_jobs():
    """
    Выбирает все задания, которые пора запускать.
    """
    print("[DB] Поиск ожидающих заданий парсинга...")
    sql = """
    SELECT
        job_id, platform, 
        job_name,
        category, itemset,
        exterior_code, min_price, max_price
    FROM
        parsing_jobs
    WHERE
        enabled = TRUE AND (
            last_parsed_at IS NULL 
            OR 
            NOW() > last_parsed_at + (parse_interval_seconds * '1 second'::interval)
        )
    ORDER BY
        last_parsed_at ASC NULLS FIRST;
    """
    try:
        with get_db_connection() as conn:
            with conn.cursor() as cursor:
                cursor.execute(sql)
                jobs = cursor.fetchall()
        print(f"[DB] Найдено {len(jobs)} ожидающих заданий.")
        return jobs
    except Exception as e:
        print(f"[DB Error] Не удалось получить задания из 'parsing_jobs': {e}")
        return []


def update_job_timestamp(job_id):
    """
    Обновляет время 'last_parsed_at' для задания.
    """
    sql = "UPDATE parsing_jobs SET last_parsed_at = NOW() WHERE job_id = %s"
    try:
        with get_db_connection() as conn:
            with conn.cursor() as cursor:
                cursor.execute(sql, (job_id,))
    except Exception as e:
        print(f"[DB Error] Не удалось обновить 'last_parsed_at' для job_id {job_id}: {e}")


def setup_service_health_table():
    """
    Створює таблицю для моніторингу стану самих воркерів (main.py).
    """
    sql = """
    CREATE TABLE IF NOT EXISTS service_health (
        worker_name TEXT PRIMARY KEY,
        last_success_at TIMESTAMPTZ
    );
    """
    try:
        with get_db_connection() as conn:
            with conn.cursor() as cursor:
                cursor.execute(sql)
        print("[DB] Таблиця 'service_health' готова.")
    except Exception as e:
        print(f"[DB Error] Ошибка при создании таблицы 'service_health': {e}")


def update_worker_status(worker_name):
    """
    Оновлює 'last_success_at' для вказаного воркера (Upsert).
    """
    sql = """
    INSERT INTO service_health (worker_name, last_success_at)
    VALUES (%s, NOW())
    ON CONFLICT (worker_name) DO UPDATE SET
        last_success_at = NOW();
    """
    try:
        with get_db_connection() as conn:
            with conn.cursor() as cursor:
                cursor.execute(sql, (worker_name,))
    except Exception as e:
        print(f"[DB Error] Не вдалося оновити статус для '{worker_name}': {e}")


# --- Блок тестирования (объединен и в конце) ---
if __name__ == "__main__":
    print("--- Тестирование функций database.py ---")
    conn = get_db_connection()
    if conn:
        print("\n[OK] Подключение к PostgreSQL успешно!")
        conn.close()

        print("\n--- Запуск всех миграций схем ---")
        setup_database()
        setup_float_database()
        setup_dmarket_database()
        setup_currency_table()
        setup_jobs_table()  # Сначала создаем

        # Затем обновляем (мигрируем)
        update_items_schema()
        update_dmarket_schema()
        update_jobs_table_schema()  # Эта функция теперь добавит колонки, если их нет

        print("\n--- Тестирование SELECT-запросов ---")
        get_all_items_from_db()
        get_distinct_items_for_search()
        get_pending_jobs()

        print("\n[OK] Все функции database.py протестированы.")
    else:
        print("\n[FAIL] Тест провален, не удалось подключиться к БД.")
