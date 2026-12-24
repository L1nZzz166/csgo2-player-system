# CSGO 赛事数据中心 API

Django 4 + Django REST Framework，本地演示后端。默认使用 SQLite，也可通过环境变量切到 MySQL。

## 启动

在 `backend` 目录执行：

```bash
pip install -r requirements.txt
python manage.py migrate
python manage.py seed_data
python manage.py runserver 0.0.0.0:8000
```

Windows PowerShell 5 不支持 `&&`，请逐行执行。项目虚拟环境已装好依赖，可用：

```powershell
.\.venv\Scripts\python manage.py migrate
.\.venv\Scripts\python manage.py seed_data
.\.venv\Scripts\python manage.py runserver 8000
```

接口根路径：<http://127.0.0.1:8000/api/>

`seed_data` 会清空并重建战队、选手、赛事、比赛、转会与对局明细，可重复执行。

## 验证

```powershell
.\.venv\Scripts\python manage.py test apps.core
```

或启动后请求：

```powershell
curl http://127.0.0.1:8000/api/stats/overview/
curl "http://127.0.0.1:8000/api/matches/?page=1&size=5&status=live"
curl -X POST http://127.0.0.1:8000/api/search/recommend/ -H "Content-Type: application/json" -d "{\"region\":\"EU\",\"favorite_team\":\"Vitality\"}"
```

接口说明见仓库 `docs/api.md`。

## 配置

| 环境变量 | 默认 | 说明 |
| --- | --- | --- |
| `DB_ENGINE` | `sqlite` | 设为 `mysql` 时改用 MySQL |
| `DB_NAME` / `DB_USER` / `DB_PASSWORD` / `DB_HOST` / `DB_PORT` | `csgo_data` / `root` / 空 / `127.0.0.1` / `3306` | MySQL 连接 |
| `REVIEW_ADMIN_TOKEN` | `CHANGE_ME_LONG_RANDOM_ADMIN_TOKEN` | 赛果审核“通过 / 驳回”所需请求头 `X-Admin-Token`，线上请改掉默认值 |
| `DJANGO_DEBUG` | `1` | 设为 `0` 关闭调试 |
| `LLM_API_BASE` | 空 | 大模型 OpenAI 兼容接口地址，如 `https://dashscope.aliyuncs.com/compatible-mode/v1` |
| `LLM_API_KEY` | 空 | 大模型密钥，只从环境变量读，不入库 |
| `LLM_MODEL` | 空 | 模型名，如 `qwen-plus`；三项任一为空则不请求外部模型 |
| `LLM_TIMEOUT` | `12` | 大模型调用超时秒数，失败自动退回规则推荐 |

使用 MySQL 前请另装驱动：`pip install PyMySQL`。

`POST /api/search/recommend/` 的 `engine` 返回 `llm` 或 `rule`，移动端页面不用改；未配置大模型时用积分与关注偏好规则兜底。

前端来源已允许 `http://localhost:5173` 与 `http://127.0.0.1:5173`。
