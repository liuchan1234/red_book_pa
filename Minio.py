import os
import sys
from minio import Minio
from minio.error import S3Error

# ===================== 从环境变量读取配置（带默认值） =====================
MINIO_ENDPOINT = os.getenv("MINIO_ENDPOINT", "localhost:9000")
MINIO_ACCESS_KEY = os.getenv("MINIO_ACCESS_KEY", "minioadmin")
MINIO_SECRET_KEY = os.getenv("MINIO_SECRET_KEY", "minio@123456")
MINIO_SECURE = os.getenv("MINIO_SECURE", "False").strip().lower() == "true"
MINIO_BUCKET = os.getenv("MINIO_BUCKET", "video-bucket")
# 分片大小（MB转字节，默认10MB）
CHUNK_SIZE_MB = int(os.getenv("MINIO_CHUNK_SIZE_MB", 10))
CHUNK_SIZE = CHUNK_SIZE_MB * 1024 * 1024


def upload_single_file(local_file_path: str, minio_object_name: str):
    """
    上传单个文件到MinIO
    :param local_file_path: 本地文件绝对路径（如 /home/xxx/test.mp4 或 D:\\test.mp4）
    :param minio_object_name: MinIO中存储的文件名/路径（如 videos/test.mp4）
    """
    # 1. 校验本地文件是否存在
    if not os.path.exists(local_file_path):
        print(f"❌ 错误：本地文件不存在 → {local_file_path}")
        sys.exit(1)

    # 2. 初始化MinIO客户端
    try:
        client = Minio(
            endpoint=MINIO_ENDPOINT,
            access_key=MINIO_ACCESS_KEY,
            secret_key=MINIO_SECRET_KEY,
            secure=MINIO_SECURE
        )
    except Exception as e:
        print(f"❌ MinIO客户端初始化失败 → {str(e)}")
        sys.exit(1)

    # 3. 检查桶是否存在，不存在则创建
    try:
        if not client.bucket_exists(MINIO_BUCKET):
            client.make_bucket(MINIO_BUCKET)
            print(f"✅ 桶 {MINIO_BUCKET} 不存在，已创建")
        else:
            print(f"✅ 桶 {MINIO_BUCKET} 已存在")
    except S3Error as e:
        print(f"❌ 桶操作失败 → {e.code}：{e.message}")
        sys.exit(1)

    # 4. 上传文件
    try:
        # 获取文件大小
        file_size = os.path.getsize(local_file_path)
        print(f"📤 开始上传：{local_file_path}（大小：{file_size / 1024 / 1024:.2f}MB）")

        # 上传文件（自动分片）
        client.fput_object(
            bucket_name=MINIO_BUCKET,
            object_name=minio_object_name,
            file_path=local_file_path,
            # 自动识别文件MIME类型（视频/图片等通用）
            content_type=f"video/{local_file_path.split('.')[-1]}",
            part_size=CHUNK_SIZE
        )
        print(f"✅ 上传成功！MinIO路径：{MINIO_BUCKET}/{minio_object_name}")
    except S3Error as e:
        print(f"❌ 上传失败 → {e.code}：{e.message}")
        sys.exit(1)
    except Exception as e:
        print(f"❌ 上传异常 → {str(e)}")
        sys.exit(1)


if __name__ == "__main__":
    # 校验命令行参数
    if len(sys.argv) != 3:
        print("🔧 使用方法：python upload_single_file.py <本地文件路径> <MinIO存储名>")
        print("🔧 示例：python upload_single_file.py /home/xxx/test.mp4 videos/test.mp4")
        print("🔧 示例（Windows）：python upload_single_file.py D:\\test.mp4 videos/test.mp4")
        sys.exit(1)

    # 读取命令行参数
    local_file = sys.argv[1]
    minio_object = sys.argv[2]

    # 执行上传
    upload_single_file(local_file, minio_object)