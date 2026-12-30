# hermes18 · 短链接管理器

Flask + SQLite 的短链接小工具：把长链接变成 **8 位 UUID 短链接**（不重复），
发给朋友后，朋友打开短链接页即可看到 **最终目标地址** 和 **备注**，点击按钮直达最终地址。

## 快速开始

双击 `run.bat`（首次自动建 `.venv` 并装依赖），或手动：

```bat
.venv\Scripts\python -m pip install -r requirements.txt
.venv\Scripts\python app.py
```

| 地址 | 说明 |
| --- | --- |
| `http://localhost:18018/` | 管理页：新建 / 编辑目标地址与备注 / 删除 / 复制链接 / 更改密码（初始密码 `admin123`，哈希存数据库，登录后可改可重置） |
| `http://localhost:18018/u/<code>` | 朋友页：显示最终目标 + 备注，点击「前往最终地址」直达，并计一次点击 |
| `/favicon.ico` `/icon.png` | 图标（`make_icons.py` 生成，纯 stdlib） |

端口 / 监听地址可用环境变量改：`PORT`（默认 18018）、`HOST`（默认 `0.0.0.0`，局域网朋友可直接访问）。
`ADMIN_PASSWORD`（默认 `admin123`）只是**首启种子**：第一次启动时哈希写入数据库 `settings` 表（`admin_hash`），之后改密码在管理页「更改密码」里做，改环境变量不再起作用（Docker 部署想换密码：先不设 env 启动一次，或在 compose 里设好再首启）。

## 短链接规则

- 创建时自动生成 8 位 `uuid4` hex 短码（如 `a3f9c1d8`），SQLite 查重 + 主键兜底，保证不重复。
- 目标地址不带 `http(s)://` 前缀时自动补 `https://`。
- 数据存于 `data/urls.db`（表 `links`：code / url / note / type / hits / created_at / updated_at）。
- **类型**：`搞笑 / 学习 / 已学 / 分享 / 下载 / 宝宝 / 其它`（表格彩色 pill，工具栏可按类型过滤）；也接受任意 ≤20 字文本，缺省「其它」；旧的「其他」自动迁移为「其它」。朋友页也会显示类型徽标。

## Docker 部署

```bat
docker compose up -d --build
```

或手动：

```bat
docker build -t shorturls .
docker run -d --name shorturls -p 18018:18018 -v %cd%\data:/app/data --restart unless-stopped shorturls
```

- 容器内用 gunicorn（2 worker × 4 线程）跑 `app:app`；`run.bat` 的 `python app.py` 是开发入口，二者等价。
- SQLite 在卷 `/app/data`（compose 映射到项目 `./data`），重建容器不丢数据。
- 环境变量：`ADMIN_PASSWORD`（管理密码）、`PORT`（默认 18018）、`HOST`。带健康检查（favicon 探活）。

## API

| 方法 | 路径 | 说明 |
| --- | --- | --- |
| POST | `/api/login` | `{password}` → 会话 cookie |
| POST | `/api/logout` | 退出 |
| GET | `/api/links?q=&type=` | 列表（需登录）：`q` 搜索码/地址/备注/类型，`type` 精确过滤；返回 `total` / `total_hits` |
| POST | `/api/links` | `{url, note, type}` → `{code, share}` |
| PUT | `/api/links/<code>` | `{url, note, type}` 编辑 |
| DELETE | `/api/links/<code>` | 删除 |
| PUT | `/api/password` | `{current, new}` 更改密码（新密码 ≥ 4 位） |
| POST | `/api/password/reset` | 重置回初始密码（需登录） |
| GET | `/api/db` | 下载数据库备份 `urls.db`（需登录，attachment） |

除 `/api/login` 外均需登录（session cookie）。

## 图标

`make_icons.py`：靛蓝→紫渐变圆角方块 + 白色链环（🔗 意象），纯 stdlib SDF 渲染，
输出 `favicon.{png,ico}`（16/32/48/256）与 `icon.{png,ico}`。改样式后重跑即可。

## 推到 GitHub

```bat
git remote add origin https://github.com/szptfjq-hub/hermes18.git
git push -u origin main
```

（`data/`、`.venv/` 已在 `.gitignore` 中忽略。）
