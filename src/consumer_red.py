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
    
    try:
        # 访问页面
        dp.get(keyword_url)
        # 等待页面完全加载（并发时需要更长的等待时间）
        print(f"⏳ 等待页面加载: {keyword}")
        time.sleep(5)  # 增加等待时间，确保页面完全加载
        
        # 检查是否跳转到验证码页面
        current_url = dp.url if hasattr(dp, 'url') else ''
        page_title = dp.title if hasattr(dp, 'title') else ''
        
        if 'captcha' in current_url.lower() or '安全验证' in page_title or '验证' in page_title:
            print(f"❌ [{keyword}] 检测到验证码页面，可能触发反爬虫检测")
            print(f"   当前URL: {current_url}")
            print(f"   页面标题: {page_title}")
            print(f"   💡 建议:")
            print(f"      1. 更新 .env 文件中的 COOKIE_RED_BOOK")
            print(f"      2. 检查Cookie是否有效")
            print(f"      3. 减少并发数量，避免触发反爬虫")
            return []
        
        # 等待页面元素出现
        try:
            # 尝试等待页面主要内容加载
            dp.wait.load_start(timeout=10)
        except:
            pass
        
        # 筛选条件执行（带重试机制）
        n = len(select_list)
        for idx, select in enumerate(select_list[:n - 1]):
            max_retries = 5  # 增加重试次数
            retry_count = 0
            success = False
            
            while retry_count < max_retries and not success:
                try:
                    # 如果是第二个筛选条件（"最多评论"），需要先确保筛选菜单已展开
                    if idx == 1:  # "最多评论"是第二个筛选条件
                        print(f"⏳ [{keyword}] 等待筛选菜单完全展开，准备点击【{select}】...")
                        # 等待筛选菜单中的元素出现
                        menu_ready = False
                        for wait_attempt in range(10):  # 最多等待10秒
                            try:
                                # 尝试查找筛选菜单中的常见元素
                                # 方法1: 查找包含"最多评论"文本的元素
                                test_elements = [
                                    f'text:{select}',
                                    f'text:评论',
                                    'text:综合排序',
                                    'text:最新发布',
                                ]
                                for test_selector in test_elements:
                                    try:
                                        test_elem = dp.ele(test_selector, timeout=1)
                                        if test_elem and test_elem.states.is_displayed:
                                            menu_ready = True
                                            break
                                    except:
                                        continue
                                if menu_ready:
                                    break
                            except:
                                pass
                            time.sleep(1)
                        
                        if not menu_ready:
                            print(f"⚠️  [{keyword}] 筛选菜单可能未完全展开，继续尝试...")
                    
                    # 方法1: 直接文本定位（最可靠）
                    try:
                        element = dp.ele(f'text:{select}', timeout=20)
                        if element:
                            # 检查元素是否可见
                            if not element.states.is_displayed:
                                # 尝试滚动到元素位置
                                try:
                                    dp.scroll.to_see(element)
                                    time.sleep(1)
                                except:
                                    pass
                            
                            if element.states.is_displayed:
                                element.click(by_js=True)
                                # 点击后等待更长时间，特别是点击"筛选"后需要等待菜单展开
                                wait_time = 6 if idx == 0 else 4  # 增加等待时间
                                print(f"⏳ [{keyword}] 点击【{select}】后等待 {wait_time} 秒...")
                                time.sleep(wait_time)
                                
                                # 如果是第一个筛选条件（"筛选"），等待筛选菜单/弹窗出现
                                if idx == 0:
                                    print(f"⏳ [{keyword}] 等待筛选菜单展开...")
                                    # 等待筛选菜单中的元素出现
                                    for wait_i in range(8):  # 最多等待8秒
                                        try:
                                            # 尝试查找筛选菜单中的元素
                                            menu_elements = [
                                                'text:最多评论',
                                                'text:综合排序',
                                                'text:最新发布',
                                                'text:最热',
                                            ]
                                            found_menu = False
                                            for menu_selector in menu_elements:
                                                try:
                                                    menu_elem = dp.ele(menu_selector, timeout=1)
                                                    if menu_elem:
                                                        found_menu = True
                                                        break
                                                except:
                                                    continue
                                            if found_menu:
                                                print(f"✅ [{keyword}] 筛选菜单已展开")
                                                break
                                        except:
                                            pass
                                        time.sleep(1)
                                    
                                    # 尝试滚动一下，确保页面完全加载
                                    try:
                                        dp.scroll.down(300)
                                        time.sleep(1)
                                        dp.scroll.up(200)
                                        time.sleep(0.5)
                                    except:
                                        pass
                                
                                print(f"✅ [{keyword}] 已点击筛选条件: {select} (尝试 {retry_count + 1})")
                                success = True
                                break
                    except Exception as e1:
                        if retry_count == 0:  # 第一次失败时打印详细信息
                            print(f"⚠️  [{keyword}] 文本定位【{select}】失败: {e1}")
                    
                    # 方法2: 通过XPath定位（如果文本定位失败）
                    try:
                        # 尝试使用XPath查找包含文本的元素
                        xpath_selectors = [
                            f"//*[contains(text(), '{select}')]",
                            f"//*[text()='{select}']",
                            f"//span[contains(text(), '{select}')]",
                            f"//div[contains(text(), '{select}')]",
                            f"//button[contains(text(), '{select}')]",
                        ]
                        for xpath_sel in xpath_selectors:
                            try:
                                element = dp.ele(f'xpath:{xpath_sel}', timeout=10)
                                if element and element.states.is_displayed:
                                    dp.scroll.to_see(element)
                                    time.sleep(0.5)
                                    element.click(by_js=True)
                                    wait_time = 6 if idx == 0 else 4
                                    print(f"⏳ [{keyword}] 点击【{select}】后等待 {wait_time} 秒...")
                                    time.sleep(wait_time)
                                    
                                    if idx == 0:
                                        print(f"⏳ [{keyword}] 等待筛选菜单展开...")
                                        time.sleep(3)
                                    
                                    print(f"✅ [{keyword}] 已点击筛选条件: {select} (XPath, 尝试 {retry_count + 1})")
                                    success = True
                                    break
                            except:
                                continue
                        if success:
                            break
                    except Exception as e2:
                        if retry_count == 0:
                            print(f"⚠️  [{keyword}] XPath定位【{select}】失败: {e2}")
                    
                    # 方法3: 直接定位
                    try:
                        element = dp.ele(select, timeout=20)
                        if element:
                            if not element.states.is_displayed:
                                dp.scroll.to_see(element)
                                time.sleep(1)
                            if element.states.is_displayed:
                                element.click(by_js=True)
                                wait_time = 6 if idx == 0 else 4
                                print(f"⏳ [{keyword}] 点击【{select}】后等待 {wait_time} 秒...")
                                time.sleep(wait_time)
                                
                                if idx == 0:
                                    print(f"⏳ [{keyword}] 等待筛选菜单展开...")
                                    time.sleep(3)
                                
                                print(f"✅ [{keyword}] 已点击筛选条件: {select} (尝试 {retry_count + 1})")
                                success = True
                                break
                    except Exception as e3:
                        if retry_count == 0:
                            print(f"⚠️  [{keyword}] 直接定位【{select}】失败: {e3}")
                    
                    # 方法4: CSS选择器（如果select是CSS选择器）
                    try:
                        if select.startswith('css:') or select.startswith('#'):
                            element = dp.ele(select, timeout=20)
                            if element and element.states.is_displayed:
                                element.click(by_js=True)
                                wait_time = 6 if idx == 0 else 4
                                time.sleep(wait_time)
                                print(f"✅ [{keyword}] 已点击筛选条件: {select} (尝试 {retry_count + 1})")
                                success = True
                                break
                    except:
                        pass
                    
                    retry_count += 1
                    if retry_count < max_retries:
                        print(f"⚠️  [{keyword}] 筛选条件【{select}】定位失败，重试 {retry_count + 1}/{max_retries}")
                        # 重试前等待，并尝试刷新页面状态
                        time.sleep(4)  # 增加重试间隔
                        try:
                            # 尝试滚动页面，可能元素在视窗外
                            dp.scroll.to_top()
                            time.sleep(1)
                            # 尝试向下滚动，查找筛选菜单
                            dp.scroll.down(500)
                            time.sleep(1)
                        except:
                            pass
                    else:
                        # 最后一次尝试，打印更多调试信息
                        print(f"❌ [{keyword}] 筛选条件【{select}】最终失败")
                        print(f"   当前URL: {dp.url if hasattr(dp, 'url') else 'Unknown'}")
                        # 尝试打印页面标题，确认页面是否正确加载
                        try:
                            title = dp.title
                            print(f"   页面标题: {title}")
                            # 尝试打印页面HTML片段用于调试
                            try:
                                html_snippet = dp.html[:500] if hasattr(dp, 'html') else 'N/A'
                                print(f"   页面HTML片段: {html_snippet[:200]}...")
                            except:
                                pass
                        except:
                            pass
                        
                except Exception as e:
                    retry_count += 1
                    if retry_count < max_retries:
                        print(f"⚠️  [{keyword}] 筛选条件【{select}】出错，重试 {retry_count + 1}/{max_retries}: {e}")
                        time.sleep(4)
                    else:
                        print(f"❌ [{keyword}] 筛选条件【{select}】最终失败: {e}")
            
            if not success:
                print(f"❌ [{keyword}] 无法找到筛选元素: {select}，跳过后续筛选")
                if idx == 0:  # 第一个筛选条件失败
                    print(f"⚠️  [{keyword}] 第一个筛选条件失败，可能页面未正确加载，返回空结果")
                    return []
                # 继续尝试后续筛选条件
        
        # 最后一个筛选条件，需要监听接口
        select_last = select_list[-1]
        max_retries = 3
        retry_count = 0
        success = False
        
        while retry_count < max_retries and not success:
            try:
                dp.listen.start('search/notes')
                
                # 尝试多种定位方式
                element = None
                try:
                    element = dp.ele(f'text:{select_last}', timeout=10)
                except:
                    try:
                        element = dp.ele(select_last, timeout=10)
                    except:
                        pass
                
                if element and element.states.is_displayed:
                    element.click(by_js=True)
                    time.sleep(2)
                    print(f"✅ [{keyword}] 已点击最后一个筛选条件: {select_last} (尝试 {retry_count + 1})")
                    success = True
                    break
                else:
                    retry_count += 1
                    if retry_count < max_retries:
                        print(f"⚠️  [{keyword}] 最后一个筛选条件【{select_last}】未找到，重试 {retry_count + 1}/{max_retries}")
                        time.sleep(2)
                        
            except Exception as e:
                retry_count += 1
                if retry_count < max_retries:
                    print(f"⚠️  [{keyword}] 最后一个筛选条件【{select_last}】出错，重试 {retry_count + 1}/{max_retries}: {e}")
                    time.sleep(2)
                else:
                    print(f"❌ [{keyword}] 最后一个筛选条件【{select_last}】最终失败: {e}")
        
        if not success:
            print(f"❌ [{keyword}] 无法找到最后一个筛选元素: {select_last}")
            return []
    except Exception as e:
        print(f"❌ 页面加载或筛选失败: {e}")
        import traceback
        traceback.print_exc()
        return []

    try:
        r = dp.listen.wait(timeout=10)
        json_data = r.response.body
        # 安全获取 items
        if not isinstance(json_data, dict):
            print(f"❌ 关键词【{keyword}】接口返回数据格式错误")
            return []
        if 'data' not in json_data:
            print(f"❌ 关键词【{keyword}】接口返回数据缺少 'data' 字段")
            return []
        if 'items' not in json_data['data']:
            print(f"❌ 关键词【{keyword}】接口返回数据缺少 'items' 字段")
            return []
        items = json_data['data']['items']
    except Exception as e:
        print(f"❌ 关键词【{keyword}】接口监听失败：{e}")
        import traceback
        traceback.print_exc()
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
        comment_arr = []
        try:
            dp.listen.start('comment/page')
            dp.get(url)
            time.sleep(3)
            
            for page in range(1, comment_page_num + 1):  # 修复：原代码range(1, num)会少1页
                try:
                    r = dp.listen.wait(timeout=5)
                    if not r or not hasattr(r, 'response'):
                        print(f"⚠️  评论第{page}页：未收到响应")
                        break
                    card_json_data = r.response.body
                    if not isinstance(card_json_data, dict):
                        print(f"⚠️  评论第{page}页：响应数据格式错误")
                        break
                    if 'data' not in card_json_data or 'comments' not in card_json_data['data']:
                        print(f"⚠️  评论第{page}页：响应数据缺少必要字段")
                        break
                    comments = card_json_data['data']['comments']
                    if not comments:
                        print(f"⚠️  评论第{page}页：没有更多评论")
                        break
                    for comment in comments:
                        if isinstance(comment, dict) and 'content' in comment:
                            comment_arr.append(comment['content'])
                    # 尝试滚动到下一页
                    if len(comments) > 0 and 'id' in comments[-1]:
                        last_id = comments[-1]['id']
                        try:
                            down = dp.ele(f'css:#comment-{last_id}')
                            if down:
                                dp.scroll.to_see(down)
                        except Exception:
                            # 如果找不到元素，尝试直接滚动
                            dp.scroll.down(500)
                except Exception as e:
                    print(f"❌ 评论第{page}页爬取失败：{e}")
                    import traceback
                    traceback.print_exc()
                    break
        except Exception as e:
            print(f"❌ 评论爬取初始化失败：{e}")
            import traceback
            traceback.print_exc()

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

