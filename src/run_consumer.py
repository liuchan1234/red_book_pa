"""
Huey Consumer 启动脚本
用于启动 Huey Worker 处理任务队列

使用方法:
    python -m src.run_consumer [workers]
    
例如:
    python -m src.run_consumer 2    # 使用2个worker
    python -m src.run_consumer      # 默认2个worker
"""
import sys
import subprocess
import shutil

if __name__ == "__main__":
    # 获取 worker 数量（命令行参数，默认2）
    workers = int(sys.argv[1]) if len(sys.argv) > 1 else 2
    
    print("=" * 50)
    print(f"🚀 启动 Huey Worker (workers={workers})")
    print("=" * 50)
    print()
    
    # 方式1: 尝试使用 huey 命令行工具（如果已安装）
    huey_cmd = shutil.which("huey")
    if huey_cmd:
        print(f"使用 huey 命令启动: {huey_cmd}")
        try:
            subprocess.run(
                [huey_cmd, "src.tasks.task_queue", "--workers", str(workers)],
                check=True
            )
            sys.exit(0)
        except KeyboardInterrupt:
            print("\n\nHuey Worker 已停止")
            sys.exit(0)
        except subprocess.CalledProcessError as e:
            print(f"❌ 启动失败: {e}")
            sys.exit(1)

    # 使用 Python 模块方式
    print("huey 命令未找到，尝试使用 Python 模块方式...")
    
    # 尝试多种可能的命令格式
    commands = [
        [sys.executable, "-m", "huey.bin.huey_consumer", "src.tasks.task_queue", "--workers", str(workers)],
        [sys.executable, "-m", "huey", "src.tasks.task_queue", "--workers", str(workers)],
    ]
    
    for cmd in commands:
        try:
            print(f"尝试: {' '.join(cmd)}")
            subprocess.run(cmd, check=True)
            sys.exit(0)
        except (subprocess.CalledProcessError, FileNotFoundError):
            continue
        except KeyboardInterrupt:
            print("\n\nHuey Worker 已停止")
            sys.exit(0)
    
    # 如果所有方式都失败
    print("❌ 无法启动 Huey Worker")
    print("\n请尝试以下方式之一:")
    print("1. 安装 huey 命令行工具:")
    print("   pip install huey")
    print("   然后运行: huey src.tasks.task_queue --workers 2")
    print("\n2. 或者手动启动消费者（需要新开终端）:")
    print(f"   huey src.tasks.task_queue --workers {workers}")
    sys.exit(1)

