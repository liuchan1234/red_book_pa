# 小红书爬虫系统

一个基于 FastAPI 的 RESTful API 服务，用于批量爬取小红书平台上的笔记数据。系统采用异步任务处理机制，支持关键词批量爬取、数据入库、图片下载等功能。

## ✨ 功能特性

- 🔍 **批量关键词爬取**：支持多个关键词的批量爬取任务
- 💾 **数据入库**：自动将爬取的数据存储到 MySQL 数据库
- 📥 **图片下载**：自动下载笔记中的图片到本地文件系统
- 💬 **评论爬取**：支持多页评论数据的爬取
- ⚡ **异步任务处理**：后台异步执行爬取任务，不阻塞 API 响应
- 🔎 **任务状态查询**：提供关键词列表和爬取结果查询接口
- 📤 **MinIO 文件上传**：支持将文件上传到 MinIO 对象存储服务

## 🛠️ 技术栈

- **Web 框架**：FastAPI
- **浏览器自动化**：DrissionPage
- **数据库**：MySQL (PyMySQL)
- **HTTP 请求**：Requests
- **数据验证**：Pydantic
- **ASGI 服务器**：Uvicorn
- **对象存储**：MinIO

## 📋 环境要求

- Python 3.8+
- MySQL 5.7+ 或 MySQL 8.0+
- Chrome/Chromium 浏览器（用于 DrissionPage）
- MinIO 服务器（可选，用于文件上传功能）

## 🚀 安装步骤

### 1. 克隆项目

```bash
git clone <repository-url>
cd redbook
```

### 2. 安装依赖

```bash
pip install -r requirements.txt
```

如果没有 `requirements.txt` 文件，请手动安装以下依赖：

```bash
pip install fastapi uvicorn drissionpage pymysql requests pydantic minio
```

### 3. 配置环境变量

创建 `.env` 文件或设置系统环境变量：

```bash
# 数据库配置
HOST=localhost
PORT=3306
USER=root
PASSWORD=your_password
DB_NAME=xiaohongshu

# 小红书爬虫配置
COOKIE_RED_BOOK=your_cookie_here
USER_AGENT=your_user_agent_here

# MinIO 配置（可选）
MINIO_ENDPOINT=localhost:9000
MINIO_ACCESS_KEY=minioadmin
MINIO_SECRET_KEY=minio@123456
MINIO_SECURE=False
MINIO_BUCKET=video-bucket
MINIO_CHUNK_SIZE_MB=10
```

### 4. 创建数据库表

在 MySQL 中执行以下 SQL 创建表结构：

```sql
CREATE DATABASE IF NOT EXISTS xiaohongshu DEFAULT CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;

USE xiaohongshu;

CREATE TABLE IF NOT EXISTS xiaohongshu_note (
    id INT AUTO_INCREMENT PRIMARY KEY,
    title VARCHAR(500) COMMENT '笔记标题',
    image_list TEXT COMMENT '图片列表（逗号分隔的URL）',
    wenanbiji TEXT COMMENT '文案笔记内容',
    ping_lun INT DEFAULT 0 COMMENT '评论数',
    dian_zan INT DEFAULT 0 COMMENT '点赞数',
    shou_cang INT DEFAULT 0 COMMENT '收藏数',
    comment TEXT COMMENT '评论内容（换行分隔）',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间'
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
```

## 📖 使用方法

### 启动 API 服务

```bash
python pa_chong.py
```

服务将在 `http://0.0.0.0:8000` 启动。

### API 接口文档

启动服务后，访问以下地址查看自动生成的 API 文档：

- Swagger UI: `http://localhost:8000/docs`
- ReDoc: `http://localhost:8000/redoc`

### 主要接口

#### 1. 触发爬取任务

**POST** `/api/crawl/task`

请求体示例：

```json
{
  "keyword_list": ["美食", "旅游"],
  "select_list": ["筛选", "最多评论", "半年内"],
  "comment_page_num": 3,
  "delay": 6
}
```

响应示例：

```json
{
  "code": 200,
  "message": "爬取任务已触发，关键词：美食,旅游",
  "data": {
    "task_id": "task_1234567890"
  }
}
```

#### 2. 查询已执行的关键词列表

**GET** `/api/crawl/keywords`

响应示例：

```json
{
  "code": 200,
  "message": "查询成功",
  "data": {
    "keywords": ["美食", "旅游"]
  }
}
```

#### 3. 查询指定关键词的爬取结果

**GET** `/api/crawl/result?keyword=美食`

响应示例：

```json
{
  "code": 200,
  "message": "关键词【美食】查询成功，共10条数据",
  "data": {
    "result": [
      {
        "title": ["笔记标题"],
        "image_list": ["图片URL1", "图片URL2"],
        "wenanbiji": ["文案内容"],
        "ping_lun": ["1000"],
        "dian_zan": ["5000"],
        "shou_cang": ["200"],
        "comment": ["评论1", "评论2"],
        "note_id": "笔记ID",
        "keyword": "美食"
      }
    ]
  }
}
```

### MinIO 文件上传

使用 `Minio.py` 脚本上传文件到 MinIO：

```bash
python Minio.py <本地文件路径> <MinIO存储名>
```

示例：

```bash
# Linux/Mac
python Minio.py /home/user/test.mp4 videos/test.mp4

# Windows
python Minio.py D:\test.mp4 videos/test.mp4
```

## 📁 项目结构

```
redbook/
├── pa_chong.py          # 主爬虫API服务
├── Minio.py             # MinIO文件上传工具
├── DESIGN.md            # 系统设计文档
├── README.md            # 项目说明文档
└── xiaohongshu_data/    # 图片存储目录（自动创建）
    └── {note_id}/       # 按笔记ID分类存储
        └── image_*.jpg   # 下载的图片文件
```

## ⚙️ 配置说明

### 爬虫默认配置

- `select_list`: `['筛选', '最多评论', '半年内']` - 筛选条件
- `comment_page_num`: `3` - 评论爬取页数
- `delay`: `6` - 关键词间隔延时（秒）

### MinIO 默认配置

- `MINIO_ENDPOINT`: `localhost:9000`
- `MINIO_ACCESS_KEY`: `minioadmin`
- `MINIO_SECRET_KEY`: `minio@123456`
- `MINIO_SECURE`: `False`
- `MINIO_BUCKET`: `video-bucket`
- `MINIO_CHUNK_SIZE_MB`: `10`

所有配置均可通过环境变量覆盖。

## ⚠️ 注意事项

1. **Cookie 配置**：需要配置有效的小红书 Cookie，否则可能无法正常爬取数据
2. **请求频率**：建议设置合理的 `delay` 参数，避免请求过于频繁导致被封禁
3. **浏览器资源**：每个爬取任务会创建独立的浏览器实例，注意系统资源占用
4. **数据存储**：当前任务状态存储在内存中，服务重启后会丢失，生产环境建议使用 Redis
5. **图片存储**：图片默认存储在 `./xiaohongshu_data/` 目录，注意磁盘空间
6. **数据库连接**：确保数据库连接配置正确，表结构已创建
7. **网络环境**：确保能够访问小红书网站，可能需要配置代理



## 📝 许可证

本项目仅供学习和研究使用，请遵守相关法律法规和网站使用条款。

## 🤝 贡献

欢迎提交 Issue 和 Pull Request！

## 📧 联系方式

如有问题或建议，请通过 Issue 反馈。

