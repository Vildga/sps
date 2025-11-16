# currency_parser.py
import requests
import psycopg2
import config
import database
import time


def fetch_and_save_rate(session):
    """
    Получает курс USD -> CNY и сохраняет в PostgreSQL.
    """
    print("[API] Получение курса валют USD -> CNY...")
    try:
        # Используем простой и бесплатный API
        response = session.get("https://api.frankfurter.app/latest?from=USD&to=CNY")
        response.raise_for_status()
        data = response.json()
        rate = data.get('rates', {}).get('CNY')

        if not rate:
            print("[Error] Не удалось получить 'CNY' из ответа API.")
            return

        print(f"[Info] Текущий курс: 1 USD = {rate} CNY")

        # Сохраняем в БД (Upsert)
        with database.get_db_connection() as conn:
            with conn.cursor() as cursor:
                sql = """
                INSERT INTO currency_rates (code, rate, last_updated)
                VALUES (%s, %s, NOW())
                ON CONFLICT (code) DO UPDATE SET
                    rate = EXCLUDED.rate,
                    last_updated = NOW();
                """
                cursor.execute(sql, ('USD_CNY', rate))

        print("[DB] Курс валют успешно сохранен в PostgreSQL.")

    except Exception as e:
        print(f"[Error] Не удалось получить или сохранить курс валют: {e}")


# Функция-обертка для `main.py`
def run(session):
    fetch_and_save_rate(session)
