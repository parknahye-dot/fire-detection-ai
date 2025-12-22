import os
import pymysql


def _db_env():
    # 컨테이너 내부 기본값 (SPEC 기준)
    host = os.getenv("DB_HOST", "db")
    port = int(os.getenv("DB_PORT", "3306"))
    user = os.getenv("DB_USER", "root")
    password = os.getenv("DB_PASSWORD", "root")
    db = os.getenv("DB_NAME", "fire_db")
    return host, port, user, password, db


def get_conn():
    """
    DB 커넥션 생성 (PyMySQL)
    - main.py에서 /cctv 조회에 사용
    - DictCursor로 반환해 JSON 직렬화가 쉬운 형태로 맞춤
    """
    host, port, user, password, db = _db_env()
    return pymysql.connect(
        host=os.getenv("DB_HOST", "db"),
        port=int(os.getenv("DB_PORT", "3306")),
        user=os.getenv("DB_USER", "root"),
        password=os.getenv("DB_PASSWORD", "root"),
        database=os.getenv("DB_NAME", "fire_db"),
        charset="utf8mb4",          # ✅ 한글/이모지 포함 utf8mb4 고정
        use_unicode=True,           # ✅ 파이썬 str로 디코딩
        cursorclass=pymysql.cursors.DictCursor,
        autocommit=True,
    )


def ping_db():
    """
    DB 헬스체크: SELECT 1 수행
    """
    conn = get_conn()
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT 1 AS ok;")
            cur.fetchone()
    finally:
        conn.close()
