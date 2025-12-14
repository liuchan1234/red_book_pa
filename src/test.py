import os
import re
import time
from typing import List, Optional, Dict, Any
import requests
from DrissionPage import ChromiumPage
from src.red_sql import insert_note_to_db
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
        # 确保目录存在，如果不存在则自动创建（包括所有父目录）
        os.makedirs(note_folder, exist_ok=True)
        for img_idx, img_url in enumerate(image_list):
            try:
                img_response = requests.get(img_url, headers=headers, timeout=10)
                img_response.raise_for_status()
                img_filename = f"image_{img_idx}.jpg"
                img_save_path = os.path.join(note_folder, img_filename)
                # 再次确保文件所在目录存在（双重保险）
                img_dir = os.path.dirname(img_save_path)
                if img_dir:
                    os.makedirs(img_dir, exist_ok=True)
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