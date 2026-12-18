# ShopFlow Order Service

轻量订单与发票后端示例（纯 Python 3 标准库 + SQLite，无第三方依赖）。

## 启动服务

```bash
python3 -m app.server --port 8080
```

## 运行单元测试

```bash
python3 -m unittest discover -s tests -v
```

## 目录说明

- `app/auth.py`：内存会话鉴权中间件（`Authorization: Bearer <token>`）
- `app/db.py`：SQLite 数据访问层
- `app/server.py`：REST HTTP API 入口
- `data/invoices/`：订单发票文件存储目录
- `tests/test_orders.py`：核心接口单元测试
