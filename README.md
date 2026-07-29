# Gallery & Asset 场地租借与资产管理平台

这是一个可在本地直接运行的单页应用原型，覆盖场地预约、审批、资产目录、
套件借还、库存状态和新增资产等流程。前端已打包为单个 HTML 文件，后端使用
Python 标准库提供 HTTP 服务，并将完整业务状态保存到 SQLite。

## 项目结构

```text
.
├── app/
│   └── index.html              # 已打包的前端应用
├── data/
│   └── asset_management.db     # SQLite 业务数据
├── docs/
│   ├── 资产管理.docx
│   └── 资产管理和场地租借的系统网站要求.docx
├── server.py                   # 本地 Web 与数据接口服务
├── .gitignore
└── README.md
```

## 运行

项目仅需要 Python 3，无需安装第三方依赖：

```bash
python3 server.py
```

然后访问 <http://127.0.0.1:3000>。

首次进入会显示角色登录页：

- 借用人端：预约 Gallery、浏览资产和提交借用申请
- 审批端：审批申请、追踪归还、配置规则和维护资产列表

账号、密码哈希和登录会话均保存在 SQLite。借用人可以直接注册；审批人注册
需要服务端配置的注册码。启动时通过环境变量设置：

```bash
ASSET_APPROVER_CODE='请替换为内部注册码' python3 server.py
```

密码使用 PBKDF2-SHA256 加盐哈希保存，登录会话通过 HttpOnly Cookie 维持。

审批端的“资产列表”支持添加资产、将空闲资产设为不可外借、恢复外借和删除。
存在待审批、待取货或借用中记录的资产会锁定管理操作，避免破坏进行中的流程。

可通过环境变量调整监听地址、端口和数据库位置：

```bash
ASSET_HOST=0.0.0.0 ASSET_PORT=8080 ASSET_DB_PATH=/path/to/data.db python3 server.py
```

## 接口

- `GET /`：前端应用
- `GET /health`：健康检查
- `GET /api/state`：读取业务状态
- `PUT /api/state`：以 JSON 覆盖保存业务状态

## 当前架构说明

当前前端是不可直接维护的生产构建产物，React 组件、样式及依赖均内嵌在
`app/index.html` 中。SQLite 只保存一条完整 JSON 状态，适合演示和小规模单机
使用，但不适合多人并发、细粒度查询或审计。后续功能开发宜找回原始前端源码，
并将预约、资产和用户等数据拆分为独立数据表。
