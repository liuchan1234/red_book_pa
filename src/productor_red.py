import time
from typing import Optional, Any, List
import uvicorn
from fastapi import HTTPException, FastAPI, Query
from huey.exceptions import TaskException
from pydantic import BaseModel, Field
from src.tasks import crawl_task_wrapper, task_queue, redis_conn

app = FastAPI(
    title="小红书爬虫API",
    description="小红书数据爬取RESTful接口（生产者-消费者异步并发版）",
    version="2.0.0"
)

DEFAULT_SELECT_LIST = ['筛选', '最多评论', '半年内']
DEFAULT_COMMENT_PAGE = 3
DEFAULT_DELAY = 6


class CrawlTaskRequest(BaseModel):
    keyword_list: List[str] = Field(..., min_items=1, description="爬取关键词列表，至少1个")
    select_list: Optional[List[str]] = Field(default=DEFAULT_SELECT_LIST, description="筛选条件列表")
    comment_page_num: Optional[int] = Field(default=DEFAULT_COMMENT_PAGE, ge=1, description="评论爬取页数")
    delay: Optional[int] = Field(default=DEFAULT_DELAY, ge=1, description="单任务内部延时（秒）")


class CommonResponse(BaseModel):
    code: int
    message: str
    data: Optional[Any] = None


# 任务存储字典：task_id -> task_object
# 用于查询任务状态（Huey没有直接的get_task方法）
task_storage = {}


@app.post("/api/crawl/task")
async def trigger_crawl_task(request: CrawlTaskRequest):
    try:
        task_ids = []
        # 确保所有参数都有默认值
        select_list = request.select_list or DEFAULT_SELECT_LIST
        comment_page_num = request.comment_page_num or DEFAULT_COMMENT_PAGE
        delay = request.delay or DEFAULT_DELAY
        
        # 所有任务立即入队，让worker按顺序启动但可以重叠执行
        # 任务启动顺序由任务内部的延迟控制，而不是入队间隔
        # 这样即使有任务卡住，其他任务也能继续执行（只要有足够的worker）
        for idx, keyword in enumerate(request.keyword_list):
            # Huey 任务入队（替代 RQ enqueue）
            # 注意：调用被@task装饰的函数会自动入队
            task = crawl_task_wrapper(
                keyword=keyword,
                select_list=select_list,
                comment_page_num=comment_page_num,
                delay=delay
            )
            task_id = task.id
            # 保存任务对象以便后续查询状态
            task_storage[task_id] = task
            task_ids.append({"keyword": keyword, "task_id": task_id})
            
            # 调试信息：检查任务是否真正入队
            print(f"📤 任务已提交: {keyword} (ID: {task_id})")
            if hasattr(task, 'is_pending'):
                print(f"   状态: pending={task.is_pending()}")

        return CommonResponse(
            code=200,
            message=f"成功加入{len(task_ids)}个任务",
            data={"task_ids": task_ids}
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"任务入队失败：{str(e)}")


@app.get("/api/crawl/task/status", response_model=CommonResponse, summary="查询任务状态")
async def get_task_status(task_id: str = Query(..., description="任务ID")):
    """查询队列中任务的执行状态（兼容原RQ返回格式）"""
    try:
        # Huey没有直接的get_task方法，从存储中获取任务对象
        task = task_storage.get(task_id)
        
        if task is None:
            return CommonResponse(
                code=404,
                message=f"任务ID【{task_id}】不存在或已过期",
                data=None
            )

        # 状态映射（保持和原RQ一致）
        status_map = {
            'pending': 'queued',
            'running': 'started',
            'completed': 'finished',
            'failed': 'failed'
        }
        
        # 安全获取任务状态（使用Huey的标准方法）
        try:
            # Huey任务对象通常有is_finished(), is_pending(), is_running()等方法
            if hasattr(task, 'is_finished') and callable(task.is_finished):
                if task.is_finished():
                    task_status_raw = 'completed'
                elif hasattr(task, 'is_running') and callable(task.is_running) and task.is_running():
                    task_status_raw = 'running'
                elif hasattr(task, 'is_pending') and callable(task.is_pending) and task.is_pending():
                    task_status_raw = 'pending'
                else:
                    # 尝试通过属性判断
                    if hasattr(task, 'result') and task.result is not None:
                        task_status_raw = 'completed'
                    elif hasattr(task, 'error') and task.error is not None:
                        task_status_raw = 'failed'
                    else:
                        task_status_raw = 'pending'
            else:
                # 回退到属性方式
                task_status_raw = getattr(task, 'status', None) or getattr(task, '_status', None)
                if task_status_raw is None:
                    # 通过result和error判断
                    if hasattr(task, 'result') and task.result is not None:
                        task_status_raw = 'completed'
                    elif hasattr(task, 'error') and task.error is not None:
                        task_status_raw = 'failed'
                    else:
                        task_status_raw = 'pending'
            
            task_status = status_map.get(task_status_raw, task_status_raw)
        except Exception as e:
            task_status = 'unknown'
            print(f"⚠️  获取任务状态失败: {e}")
            import traceback
            traceback.print_exc()

        # 结果/异常处理（安全访问）
        result = None
        exception = None
        
        try:
            if task_status == "finished":
                result = getattr(task, 'result', None)
            elif task_status == "failed":
                error_obj = getattr(task, 'error', None)
                if error_obj:
                    exception = str(error_obj)
        except Exception as e:
            print(f"⚠️  获取任务结果/异常失败: {e}")

        return CommonResponse(
            code=200,
            message="任务状态查询成功",
            data={
                "task_id": task_id,
                "status": task_status,
                "result": result,
                "exception": exception
            }
        )
    except TaskException as e:
        return CommonResponse(
            code=404,
            message=f"任务ID【{task_id}】查询失败：{str(e)}",
            data=None
        )
    except Exception as e:
        # 记录详细错误信息用于调试
        import traceback
        error_detail = traceback.format_exc()
        print(f"❌ 查询任务状态异常: {error_detail}")
        return CommonResponse(
            code=500,
            message=f"查询失败：{str(e)}",
            data={"error_detail": str(e)}
        )


if __name__ == '__main__':
    # 启动API服务（生产者）
    uvicorn.run(
        app="__main__:app",
        host="0.0.0.0",
        port=8000,
        reload=True
    )