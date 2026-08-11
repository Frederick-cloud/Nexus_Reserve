# Nexus Reserve

Nexus Reserve 使用统一账号与权限中心登录。本地密码登录、公开注册、审批人注册码和演示万能账号已停用。

## 安全模型

- 身份认证：统一账号中心，OIDC Authorization Code Flow + PKCE S256。
- 角色授权：`super`、`pmo`、`user`，每个账号只有一个角色。
- 系统范围：只有获得 `nexus-reserve` grant 的账号可登录。
- 业务权限：`super/pmo` 拥有原 approver 权限；`user` 只读写自己的预约、借用和追责记录。
- 会话：浏览器只保存 HttpOnly/SameSite Cookie；OIDC Token 加密保存在 Nexus 服务端。
- 立即失效：每次请求通过 UserInfo 校验账号状态、系统 grant 和 `role_version`。

## 安装与启动

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
cp .env.example .env
set -a; source .env; set +a
.venv/bin/python server.py
```

本地可使用 HTTP；生产必须使用 HTTPS 并设置 `NEXUS_COOKIE_SECURE=1`。真实 secret、私钥、密码和 Token 不得写入仓库。

## 数据迁移

统一中心的 `migrate_nexus_accounts` 命令执行：

- `borrower -> user`
- `approver -> pmo`
- 仅显式通过一次性 `bootstrap_super` 建立的邮箱为 `super`
- 建立 `account-{id} -> 统一 UUID` 映射
- 不改写 `state.data` 中的历史预约、借用、图片、责任人和追责记录
- 可重复执行，不重复创建账号或映射

正式迁移前必须使用 SQLite `.backup` 创建一致性备份，先不带 `--apply` 预检。

OIDC 切换和回滚窗口验收后，退役 Nexus 旧凭据：

```bash
# 默认只预检
.venv/bin/python scripts/retire_local_credentials.py \
  --db data/asset_management.db --backup-dir data/backups

# 高风险切换步骤：脚本先自动备份，然后在事务中退役凭据
.venv/bin/python scripts/retire_local_credentials.py \
  --db data/asset_management.db --backup-dir data/backups \
  --apply --confirm RETIRE_NEXUS_LOCAL_CREDENTIALS
```

## 测试

```bash
.venv/bin/python tests/test_auth.py -v
.venv/bin/python -m pip check
.venv/bin/python scripts/patch_frontend_oidc.py app/index.html app/index.html.tmpl
```

## 回滚

1. 停止入口流量，保留事故时点数据库。
2. 部署切换前的 Nexus 版本。
3. 使用切换前备份的副本恢复，不覆盖事故现场文件。
4. 如果旧凭据已退役，只能使用退役脚本生成的备份恢复，或在统一中心重置密码。

生产反向代理和 APM 必须对 OIDC authorize/logout/callback 路径禁止记录 query string。
