# 官网发布与回退

网站地址为 [residualinertia.com](https://residualinertia.com/)。源码保存在 [SunnyF419/residual-inertia-site](https://github.com/SunnyF419/residual-inertia-site)，线上静态文件由 Cloudflare Worker `residual-inertia-site` 提供。

## 日常更新

- 继续使用原有看板同步和作者报告发布入口。它们向 `main` 提交审核过的公开内容。
- [Publish Residual Inertia](https://github.com/SunnyF419/residual-inertia-site/actions/workflows/pages.yml) 负责构建、完整性检查、单元测试、上传和线上检查。保留原工作流路径，旧链接仍可使用。
- 只有 `main` 可使用 GitHub 环境 `cloudflare-production`。手工重跑旧提交时，流程会检查当前分支头并跳过旧版上传。
- 上传前会校验 `dist/`。打包脚本只选取公开内容，移除旧主机控制文件并保留历史链接。部署目录为 `.runtime/worker-assets/`。仓库、研究数据、凭据和本地预览目录均不作为静态资源上传。
- GitHub 构建仅读取仓库中已导出的内容。更新了本地数据库后，仍须由原有同步流程把公开数据提交到仓库。

## 发布配置

1. 在 GitHub 仓库的 Environments 中，选中 `cloudflare-production`，仅允许分支 `main`。
2. 在 Cloudflare 的官网 Worker 设置中，使用 Builds 下的外部 CI/CD 令牌。只选 `residual-inertia-site` 的 Editor 范围。无需 DNS、Workers Routes 或其他 Worker 权限。
3. 在上述 GitHub 环境中设置两个加密值 `CLOUDFLARE_ACCOUNT_ID` 和 `CLOUDFLARE_API_TOKEN`。仅上传步骤使用它们。不要把它们写入配置文件、命令行、日志或聊天。
4. 推送前确认使用的是最新的正式分支，逐项核对待提交文件，避免带入未发布的界面或草稿。需要重新发布当前版本时，在 Actions 中选择 Run workflow 和 `main`。

## 验证与回退

- 构建或上传前检查失败时，线上沿用当前版本。发布完成后，自动检查中英文页面、CSS、站点地图、旧链接和 www 跳转。网页响应头 `X-RI-Revision` 应等于目标提交的完整 SHA。
- 若上传成功但线上检查失败，先核对响应头和错误链接。可在 Cloudflare → Workers & Pages → `residual-inertia-site` → Deployments 选择最近通过验证的完整版本回退。首次迁移中只有完整上传后的版本（前缀 `e30ca9ef`）可作为迁移基线，更早的测试分批版本缺少附件。
- 回退后在 GitHub 修复问题或还原有问题的提交，确保下一次推送不会重新引入故障。回退前确认没有新上传的正式报告或新快照需要保留。
- 轮换凭据时先更新 GitHub 环境中的值，运行发布并验证成功，再停用被替换的发布令牌。

## 域名和服务边界

- 根域名在 Cloudflare 中作为官网 Worker 的 Custom Domain。域名绑定由控制台管理，`wrangler.jsonc` 不声明域名或路由。只为官网提供正式域名入口。
- `www` 使用代理 CNAME 指向主域名。单条 308 规则将 www 和主域名 HTTP 请求送到 HTTPS 主域名，保留原路径和参数。切换版本无需更改 DNS 或降低 SSL 校验等级。
- `ri-main-account` 继续处理原有登录、账户和报告管理路由。保留 `global.residualinertia.com`、邮件和域名验证记录。日常静态发布无需操作 DigitalOcean。
- 旧 GitHub Pages 部署不再承担主站访问。切勿将域名直接指回证书无效的旧源站。
