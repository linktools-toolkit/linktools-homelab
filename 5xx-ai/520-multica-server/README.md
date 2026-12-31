# Multica Server

## 渠道加密密钥

`fields` 为飞书、Slack、钉钉、企业微信和 Telegram 提供默认加密密钥，由 Compose 显式注入：
`MULTICA_LARK_SECRET_KEY`、`MULTICA_SLACK_SECRET_KEY`、`MULTICA_DINGTALK_SECRET_KEY`、`MULTICA_WECOM_SECRET_KEY`、`MULTICA_TELEGRAM_SECRET_KEY`。
首次使用时各自生成独立的 32 字节随机值并进行 Base64 编码，缓存到配置中，后续部署复用；已有配置优先，不会被覆盖。显式配置空字符串可禁用对应渠道集成。

执行 `ct-cntr up multica-server` 后注入后端。仍需在界面填写各平台的应用或机器人凭据并完成连接。已保存渠道凭据后请保留这些加密密钥，删除或更换会导致原凭据无法解密。

## 动态环境变量

GitHub App 使用 `fields` 中的 `MULTICA_GITHUB_APP_SLUG`、`MULTICA_GITHUB_WEBHOOK_SECRET`、`MULTICA_GITHUB_APP_ID` 和 `MULTICA_GITHUB_APP_PRIVATE_KEY`，Compose 将它们映射为后端要求的 `GITHUB_*`。Webhook secret 默认随机生成并缓存，也可设置为创建 App 时填写的同一密钥。私钥填写完整 PEM（保留换行和 BEGIN/END 行）。

在 GitHub Developer settings → GitHub Apps 创建 App：Homepage URL 填 Multica 公开地址，Callback URL 留空，Setup URL 填 `<公开地址>/api/github/setup` 并启用 Redirect on update，Webhook URL 填 `<公开地址>/api/webhooks/github`。授予 Metadata、Pull requests、Checks、Commit statuses 只读权限，订阅 Pull request、Check suite、Check run、Status 事件。配置并重新部署后，在 Multica 的 GitHub 设置中连接并授权仓库。详见[上游说明](https://github.com/multica-ai/multica/blob/main/apps/docs/content/docs/github-integration.mdx)。

额外的后端环境变量统一配置在 `MULTICA_SERVER_ENV`（JSON 对象）中，不再按 `MULTICA_` 前缀自动搜集全局配置。变量名与后端实际读取的原生名称一致，支持字符串、布尔值和数字。

```bash
ct-cntr config set 'MULTICA_SERVER_ENV={"MULTICA_WECOM_KEY":"your-key"}'
```

升级时，将原来用于动态注入的独立扩展项移入该对象；已有命名字段和密钥保持原配置。对象整体按敏感配置处理，避免日志展示其中的凭据。仅在明确需要时覆盖后端环境变量，公开 URL 默认取实际声明的 Nginx 站点。该改造不自动部署、修改渠道权限或轮换密钥。
