import os
import re
import time
from typing import List, Optional, Dict, Any

import requests
import uvicorn
from DrissionPage import ChromiumPage
from pymysql import OperationalError, ProgrammingError
import pymysql
from fastapi import FastAPI, BackgroundTasks, HTTPException, Query
from pydantic import BaseModel, Field

# ====================== 基础配置 ======================
# 数据库配置（保持原有）
DB_CONFIG = {
    "host": os.getenv('HOST'),
    "port": os.getenv('PORT'),
    "user": os.getenv('USER'),
    "password": os.getenv('PASSWORD'),
    "database": os.getenv('DB_NAME'),
    "charset": "utf8mb4"
}

# FastAPI 实例初始化
app = FastAPI(
    title="小红书爬虫API",
    description="小红书数据爬取RESTful接口，支持任务触发、关键词查询、结果查询",
    version="1.0.0"
)

# 内存存储（生产环境建议替换为Redis/MySQL）
# 已执行的关键词列表
EXECUTED_KEYWORDS: set[str] = set()
# 爬取结果存储 {关键词: 详细数据}
CRAWL_RESULTS: Dict[str, List[Dict[str, Any]]] = {}
# 爬虫默认配置
DEFAULT_SELECT_LIST = ['筛选', '最多评论', '半年内']
DEFAULT_COMMENT_PAGE = 3
DEFAULT_DELAY = 6


# ====================== Pydantic 模型（接口请求/响应规范） ======================
class CrawlTaskRequest(BaseModel):
    """爬取任务请求体模型"""
    keyword_list: List[str] = Field(..., min_items=1, description="爬取关键词列表，至少1个")
    select_list: Optional[List[str]] = Field(default=DEFAULT_SELECT_LIST, description="筛选条件列表")
    comment_page_num: Optional[int] = Field(default=DEFAULT_COMMENT_PAGE, ge=1, description="评论爬取页数，至少1页")
    delay: Optional[int] = Field(default=DEFAULT_DELAY, ge=1, description="关键词间隔延时（秒），至少1秒")


class CommonResponse(BaseModel):
    """通用响应模型"""
    code: int = Field(description="状态码 200成功/500失败")
    message: str = Field(description="响应信息")
    data: Optional[Any] = Field(default=None, description="响应数据")


# ====================== 原有爬虫核心逻辑（适配FastAPI） ======================
def get_db_connection():
    """创建数据库连接（保持原有逻辑）"""
    try:
        conn = pymysql.connect(**DB_CONFIG)
        return conn
    except OperationalError as e:
        print(f"数据库连接失败：{e}")
        raise
    except Exception as e:
        print(f"未知连接错误：{e}")
        raise


def format_number(num_str: str) -> int:
    """数值格式化（保持原有逻辑）"""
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


def get_red_book_data(dp: ChromiumPage, keyword: str, select_list: List[str], comment_page_num: int) -> List[
    Dict[str, Any]]:
    """单关键词爬取（修改：传入独立的dp实例，返回数据列表）"""
    keyword_url = f'https://www.xiaohongshu.com/search_result?keyword={keyword}&source=unknown'
    dp.get(keyword_url)

    # 筛选条件执行
    n = len(select_list)
    for select in select_list[:n - 1]:
        dp.ele(select).click(by_js=True)
    select_last = select_list[-1]
    dp.listen.start('search/notes')
    dp.ele(select_last).click(by_js=True)

    try:
        r = dp.listen.wait(timeout=10)
        json_data = r.response.body
        items = json_data['data']['items']
    except Exception as e:
        print(f"❌ 关键词【{keyword}】接口监听失败：{e}")
        return []

    note_list = []
    headers = {
        'Cookie' : os.getenv('COOKIE_RED_BOOK'),
        'user-agent': os.getenv('USER_AGENT'),
    }

    for item in items:
        ids = item['id']
        if '-' in ids:
            continue
        token = item['xsec_token']
        url = f'https://www.xiaohongshu.com/explore/{ids}?xsec_token={token}&xsec_source=pc_search&source=unknown'

        # 爬取基础数据
        try:
            all_card = requests.get(url=url, headers=headers, timeout=10).text
            ping_lun = re.findall('<meta name="og:xhs:note_comment" content="(.*?)">', all_card)
            dian_zan = re.findall('<meta name="og:xhs:note_like" content="(.*?)">', all_card)
            shou_cang = re.findall('<meta name="og:xhs:note_collect" content="(.*?)">', all_card)
            image_list = re.findall('<meta name="og:image" content="(.*?)">', all_card)
            title = re.findall('<meta name="og:title" content="(.*?)">', all_card)
            wenanbiji = re.findall('<meta name="description" content="(.*?)">', all_card)
        except Exception as e:
            print(f"❌ 笔记【{ids}】基础数据爬取失败：{e}")
            continue

        # 下载图片
        note_folder = f'./xiaohongshu_data/{ids}'
        os.makedirs(note_folder, exist_ok=True)
        for img_idx, img_url in enumerate(image_list):
            try:
                img_response = requests.get(img_url, headers=headers, timeout=10)
                img_response.raise_for_status()
                img_filename = f"image_{img_idx}.jpg"
                img_save_path = os.path.join(note_folder, img_filename)
                with open(img_save_path, 'wb') as f:
                    f.write(img_response.content)
                print(f"✅ 图片保存成功：{img_save_path}")
            except Exception as e:
                print(f"❌ 图片{img_idx}保存失败：{e}")
                continue

        # 爬取评论
        dp.listen.start('comment/page')
        dp.get(url)
        time.sleep(3)
        comment_arr = []
        for page in range(1, comment_page_num + 1):  # 修复：原代码range(1, num)会少1页
            try:
                r = dp.listen.wait(timeout=5)
                card_json_data = r.response.body
                if not isinstance(card_json_data, dict):
                    break
                comments = card_json_data['data']['comments']
                if not comments:
                    break
                for comment in comments:
                    comment_arr.append(comment['content'])
                last_id = comments[-1]['id']  # 修复：取最后一条评论ID
                down = dp.ele(f'css:#comment-{last_id}')
                dp.scroll.to_see(down)
            except Exception as e:
                print(f"❌ 评论第{page}页爬取失败：{e}")
                break

        # 组装数据
        note_data = {
            'title': title,
            'image_list': image_list,
            'wenanbiji': wenanbiji,
            'ping_lun': ping_lun,
            'dian_zan': dian_zan,
            'shou_cang': shou_cang,
            'comment': comment_arr,
            'note_id': ids,  # 新增笔记ID
            'keyword': keyword  # 关联关键词
        }
        note_list.append(note_data)
        insert_note_to_db(note_data)  # 入库

    return note_list


def batch_crawl_red_book_task(keyword_list: List[str], select_list: List[str], comment_page_num: int, delay: int):
    """后台爬取任务（独立浏览器实例，避免冲突）"""
    dp = None
    try:
        # 每个任务创建独立的浏览器实例
        dp = ChromiumPage()
        for keyword in keyword_list:
            if keyword in EXECUTED_KEYWORDS:
                print(f"⚠️ 关键词【{keyword}】已执行过，跳过")
                continue
            print(f"\n========== 开始爬取关键词：{keyword} ==========")
            note_data = get_red_book_data(dp, keyword, select_list, comment_page_num)
            # 更新存储
            EXECUTED_KEYWORDS.add(keyword)
            CRAWL_RESULTS[keyword] = note_data
            print(f"✅ 关键词【{keyword}】爬取完成，共{len(note_data)}条笔记")
            time.sleep(delay)
    except Exception as e:
        print(f"❌ 批量爬取任务失败：{e}")
        raise
    finally:
        if dp:
            dp.quit()
            print("🔌 浏览器已关闭")


# ====================== RESTful 接口实现 ======================
@app.post("/api/crawl/task", response_model=CommonResponse, summary="触发爬取任务")
async def trigger_crawl_task(
        request: CrawlTaskRequest,
        background_tasks: BackgroundTasks
):
    """
    触发小红书批量爬取任务（后台异步执行）
    - request.body.keyword_list：爬取关键词列表（必填）
    - request.body.select_list：筛选条件（可选，默认["筛选","最多评论","半年内"]）
    - request.body.comment_page_num：评论页数（可选，默认3）
    - request.body.delay：关键词间隔延时（可选，默认6秒）
    """
    try:
        # 添加后台任务（异步执行，不阻塞接口响应）
        background_tasks.add_task(
            batch_crawl_red_book_task,
            keyword_list=request.keyword_list,
            select_list=request.select_list,
            comment_page_num=request.comment_page_num,
            delay=request.delay
        )
        return CommonResponse(
            code=200,
            message=f"爬取任务已触发，关键词：{','.join(request.keyword_list)}",
            data={"task_id": f"task_{int(time.time())}"}  # 简易任务ID
        )
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=CommonResponse(code=500, message=f"任务触发失败：{str(e)}").model_dump()
        )


@app.get("/api/crawl/keywords", response_model=CommonResponse, summary="查询已执行的关键词列表")
async def get_executed_keywords():
    """查询所有已执行过爬取的关键词列表"""
    try:
        return CommonResponse(
            code=200,
            message="查询成功",
            data={"keywords": list(EXECUTED_KEYWORDS)}
        )
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=CommonResponse(code=500, message=f"查询失败：{str(e)}").model_dump()
        )


@app.get("/api/crawl/result", response_model=CommonResponse, summary="查询指定关键词的爬取结果")
async def get_crawl_result(
        keyword: str = Query(..., description="要查询的关键词")
):
    """
    根据关键词查询爬取的详细数据（包含图片URL、评论、互动数据等）
    - query.keyword：要查询的关键词（必填）
    """
    try:
        if keyword not in EXECUTED_KEYWORDS:
            return CommonResponse(
                code=404,
                message=f"关键词【{keyword}】未执行过爬取",
                data=None
            )
        result = CRAWL_RESULTS.get(keyword, [])
        return CommonResponse(
            code=200,
            message=f"关键词【{keyword}】查询成功，共{len(result)}条数据",
            data={"result": result}
        )
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=CommonResponse(code=500, message=f"结果查询失败：{str(e)}").model_dump()
        )


# ====================== 启动服务 ======================
if __name__ == '__main__':
    # 启动FastAPI服务，默认端口8000
    uvicorn.run(
        app="__main__:app",
        host="0.0.0.0",  # 允许外部访问
        port=8000,
        reload=True  # 开发模式热重载，生产环境关闭
    )