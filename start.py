"""
小红书爬虫系统启动脚本
"""
import sys
import subprocess
import multiprocessing




def start_consumer(workers=4):  # 增加默认worker数量，避免任务卡住时阻塞其他任务
    """启动消费者服务（Huey Worker）"""
    print("=" * 50)
    print(f"🚀 启动消费者服务 (Huey Worker, workers={workers})")
    print("=" * 50)
    print("提示: 请确保生产者服务已启动")
    print("=" * 50)
    print()
    
    try:
        # 使用专门的 consumer 启动脚本
        subprocess.run(
            [sys.executable, "-m", "src.run_consumer", str(workers)],
            check=True
        )
    except KeyboardInterrupt:
        print("\n消费者服务已停止")
    except FileNotFoundError:
        print("❌ 找不到 Python 解释器")
        print("\n提示: 请确保 Python 已正确安装")
    except subprocess.CalledProcessError as e:
        print(f"❌ 启动失败: {e}")
        print("\n提示: 请检查错误信息，确保 Huey 已正确安装")
        print("尝试手动运行: python -m src.run_consumer 2")
    except Exception as e:
        print(f"❌ 启动失败: {e}")
        import traceback
        traceback.print_exc()


def start_all(workers=4):  # 增加默认worker数量，避免任务卡住时阻塞其他任务
    """同时启动生产者和消费者"""
    print("=" * 50)
    print("🚀 启动小红书爬虫系统")
    print("=" * 50)
    print()
    

    consumer_process = multiprocessing.Process(target=start_consumer, args=(workers,), name="Consumer")
    
    try:

        
        # 启动消费者
        print("[2/2] 启动消费者服务...")
        consumer_process.start()
        print()
        print("=" * 50)
        print("✅ 两个服务已启动")
        print("=" * 50)
        print("生产者: http://localhost:8000")
        print("API文档: http://localhost:8000/docs")
        print()
        print("按 Ctrl+C 停止所有服务")
        print("=" * 50)
        
        # 等待进程

        consumer_process.join()
        
    except KeyboardInterrupt:
        print("\n\n正在停止服务...")
        if consumer_process.is_alive():
            consumer_process.terminate()
            consumer_process.join(timeout=5)
        print("✅ 所有服务已停止")
    except Exception as e:
        print(f"❌ 启动失败: {e}")
        import traceback
        traceback.print_exc()
        # 清理进程
        if consumer_process.is_alive():
            consumer_process.terminate()


def main():
    """主函数"""
    if len(sys.argv) > 1:
        command = sys.argv[1].lower()
        
        if command == "producer" or command == "p":
            pass
        elif command == "consumer" or command == "c":
            workers = int(sys.argv[2]) if len(sys.argv) > 2 else 4  # 默认4个worker
            start_consumer(workers)
        elif command == "all" or command == "a":
            workers = int(sys.argv[2]) if len(sys.argv) > 2 else 4  # 默认4个worker
            start_all(workers)
        else:
            print_usage()
    else:
        # 默认同时启动
        start_all()


def print_usage():
    """打印使用说明"""
    print("=" * 50)
    print("小红书爬虫系统启动脚本")
    print("=" * 50)
    print()
    print("使用方法:")
    print("  python start.py              # 同时启动生产者和消费者（默认）")
    print("  python start.py all          # 同时启动生产者和消费者")
    print("  python start.py producer     # 只启动生产者服务")
    print("  python start.py consumer     # 只启动消费者服务")
    print("  python start.py consumer 4   # 启动消费者，使用4个worker（推荐至少4个）")
    print()
    print("示例:")
    print("  python start.py producer     # 启动API服务")
    print("  python start.py consumer 2   # 启动2个worker的消费者")
    print("=" * 50)


if __name__ == "__main__":
    main()

