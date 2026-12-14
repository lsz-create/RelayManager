# Contributing / 参与贡献

## 环境 / Setup

```bat
git clone <your-repository-url> RelayManager
cd RelayManager
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements-dev.txt
python src\main.py --mock
```

## 规则 / Rules

1. **禁止敏感信息**：不提交真实服务器 IP、SSH 别名、用户名、私钥、API Key、
   个人路径或生产日志。提交前运行 `docs/DEPENDENCIES.md` 中的元数据命令外，
   也请自行搜索 `43.`、`.ssh\`、`C:\Users\` 等模式。
2. **默认 mock**：所有界面开发与测试在 `--mock` 下进行，不连接真实服务器。
3. **沙箱数据**：测试与截图脚本自动把 `%APPDATA%` 重定向到 `.sandbox-appdata`，
   不要改为真实目录。
4. **保持许可兼容**：新增依赖前确认其许可证，更新 `docs/DEPENDENCIES.md` 与 `NOTICE`。
5. **真实记录**：不伪造提交历史、版本号、Star、下载量或用户数量。

## 提交前检查 / Before PR

```bat
python tests\test_smoke.py
python scripts\capture_screenshots.py
```

如果改动涉及界面，重新生成截图并确认截图中没有真实地址或密钥。

## 提交信息 / Commit message

使用简洁的中文或英文描述，例如 `Fix stale marker after reconnect`。
不需要强制 Conventional Commits，但请说明动机与影响范围。
