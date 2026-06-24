# 本地开发

## 1. 初始化

```bash
./scripts/dev-init.sh
```

需 **Docker Desktop** 运行以启动 Postgres（端口 `5433`）和 Redis（`6380`）。

## 2. 配置环境变量

```bash
cp config/.env.example config/.env
```

| 变量 | 说明 |
|------|------|
| `DATABASE_URL` | PostgreSQL 连接串 |
| `APP_SECRET` | 应用密钥（JWT 等派生） |
| `ADMIN_USERNAME` | PC 管理端登录用户名（首次启动自动建号） |
| `ADMIN_PASSWORD` | PC 管理端登录密码 |
| `ENCRYPTION_KEY` | Fernet 密钥，加密库内 AppSecret 等（可选，生产必设） |

生成 Fernet 密钥：

```bash
python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
```

## 3. 启动 API

```bash
cd apps/server
source .venv/bin/activate
uvicorn api.main:app --reload --port 8088
```

- 文档：http://127.0.0.1:8088/docs
- 健康检查：http://127.0.0.1:8088/health

## 4. Docker 全栈（含 API 容器）

```bash
docker compose -f infra/docker-compose.yml up -d --build
```
