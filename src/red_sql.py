import os
import re
from dotenv import load_dotenv
from pymysql import OperationalError, ProgrammingError
import pymysql
load_dotenv()


# 数据库配置（Mysql）
DB_CONFIG = {
    "host": os.getenv('HOST'),
    "port": int(os.getenv('PORT')),
    "user": os.getenv('USER'),
    "password": os.getenv('PASSWORD'),
    "database": os.getenv('DB_NAME'),
    "charset": "utf8mb4"
}

#链接数据库
def get_db_connection():
    try:
        conn = pymysql.connect(**DB_CONFIG)
        return conn
    except OperationalError as e:
        print(f"数据库连接失败：{e}")
        raise
    except Exception as e:
        print(f"未知连接错误：{e}")
        raise

#处理数据异常
def format_number(num_str: str) -> int:
    if not num_str:
        return 0
    num_str = str(num_str).strip()
    if "万" in num_str:
        num = re.findall(r'(\d+\.?\d*)', num_str)
        if num:
            return int(float(num[0]) * 10000)
        else:
            return 0
    elif re.match(r'^\d+\.?\d*$', num_str):
        return int(float(num_str))
    else:
        return 0


def insert_note_to_db(note_data: dict):
    """数据入库（保持原有逻辑）"""
    conn = None
    cursor = None
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        title = note_data.get("title", [""])[0].strip()
        image_list = ",".join(note_data.get("image_list", []))
        wenanbiji = note_data.get("wenanbiji", [""])[0].strip()
        ping_lun = format_number(note_data.get("ping_lun", [0])[0])
        dian_zan = format_number(note_data.get("dian_zan", [0])[0])
        shou_cang = format_number(note_data.get("shou_cang", [0])[0])
        comment = "\n".join(note_data.get("comment", []))

        insert_sql = """
            INSERT INTO xiaohongshu_note 
            (title, image_list, wenanbiji, ping_lun, dian_zan, shou_cang, comment)
            VALUES (%s, %s, %s, %s, %s, %s, %s)
        """
        cursor.execute(insert_sql, (title, image_list, wenanbiji, ping_lun, dian_zan, shou_cang, comment))
        conn.commit()
        print(f"✅ 数据插入成功：标题={title[:20]}...")

    except ProgrammingError as e:
        print(f"❌ SQL语法错误/表不存在：{e}")
        if conn:
            conn.rollback()
    except Exception as e:
        print(f"❌ 数据插入失败：{e}")
        if conn:
            conn.rollback()
    finally:
        if cursor:
            cursor.close()
        if conn:
            conn.close()