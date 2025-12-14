import redis
from redis.exceptions import ConnectionError as RedisConnectionError  # 精准捕获Redis连接异常
from huey import RedisHuey

# Redis默认配置（保持不变）
REDIS_CONFIG = {
    "host": "localhost",
    "port": 6379,
    "db": 0,
    "password": ""
}


def init_xhs_task_queue(
    redis_config: dict = None,  # 优化默认值逻辑（更规范）
    queue_name: str = "xiaohongshu_crawl",
    task_default_timeout: int = 3600  # 重命名参数，匹配Huey的task超时语义
):
    use_redis_config = redis_config or REDIS_CONFIG

    try:
        # 先测试Redis连接
        redis_conn = redis.Redis(**use_redis_config)
        redis_conn.ping()
        print("Redis 连接成功 ✅")

        # 修复：不传入connection对象，避免redis-py版本兼容性问题
        # 如果Redis配置是默认值（localhost:6379, db=0, 无密码），让Huey使用默认配置
        # 否则使用连接参数方式初始化
        is_default_config = (
            use_redis_config.get("host", "localhost") == "localhost" and
            use_redis_config.get("port", 6379) == 6379 and
            use_redis_config.get("db", 0) == 0 and
            not use_redis_config.get("password")
        )
        
        if is_default_config:
            # 使用默认配置，不传入任何连接参数
            huey_queue = RedisHuey(
                name=queue_name,
                immediate=False,
                utc=True
            )
        else:
            # 非默认配置，使用连接参数（但不传入connection对象）
            huey_kwargs = {
                "name": queue_name,
                "immediate": False,
                "utc": True
            }
            # 添加连接参数
            if use_redis_config.get("host") != "localhost":
                huey_kwargs["host"] = use_redis_config["host"]
            if use_redis_config.get("port") != 6379:
                huey_kwargs["port"] = use_redis_config["port"]
            if use_redis_config.get("db") != 0:
                huey_kwargs["db"] = use_redis_config["db"]
            if use_redis_config.get("password"):
                huey_kwargs["password"] = use_redis_config["password"]
            
            huey_queue = RedisHuey(**huey_kwargs)
        # 设置任务超时时间（默认1小时）
        huey_queue.task_default_timeout = task_default_timeout

        return redis_conn, huey_queue

    except RedisConnectionError as e:
        # 精准捕获Redis连接异常，而非通用ConnectionError
        print(f"Redis 连接失败 ❌: {str(e)}")
        raise  # 抛出异常，让调用方感知失败
    except Exception as e:
        # 兜底捕获其他异常（如参数错误）
        print(f"Huey队列初始化异常 ❌: {str(e)}")
        raise

