# 本地预览与 GitHub 发布

项目使用 Python 标准库生成数据与文档；前端是静态 HTML、CSS 和 JavaScript。没有 npm 构建、数据库或必须配置的模型 API。

## 本地预览

```bash
python3 scripts/build.py
python3 -m unittest discover -s tests -v
python3 -m http.server 8000 --directory site
```

打开 http://localhost:8000 直接搜索和浏览论文；`/papers.html` 提供相同的清单入口。也可以直接打开 `site/index.html` 或 `site/papers.html`；搜索与对比使用本地 `catalog.js`，不依赖 fetch。前端结构与验证步骤见 `docs/FRONTEND.md`。

## 发布

1. 在目标 GitHub 账号或组织创建 `awesome-code-world-model`，并将此目录推送到 `main` 分支。
2. 打开仓库 Settings → Pages → Build and deployment，选择 **GitHub Actions**。
3. 执行 `Deploy research website` 工作流。站点地址通常是 `https://OWNER.github.io/awesome-code-world-model/`，实际以 deployment 输出为准。
4. 网页部署从 `github.repository` 生成正确的 GitHub 链接；本地构建默认读取 `data/site.json` 的仓库设置。
5. 在 `data/site.json` 设置实际的 `repository`（`OWNER/REPO`），运行 `python3 scripts/build.py` 并提交生成结果。构建会自动填充 README 的网站地址，保留模板中的 `{{SITE_URL}}`。不要手改自动生成的论文条目。

Actions 中的 `--repository OWNER/REPO` 只用于生成部署产物；提交到仓库的文件使用默认 `python3 scripts/build.py` 生成，与 CI 的 `--check` 保持一致。

仓库尚未绑定远端时不要声称网页已经上线。GitHub Actions 的远程运行需要完成推送与 Pages 设置后才能验证。

## 每日更新

`Daily research discovery` 在 **02:17 UTC / 10:17 Asia/Shanghai** 触发，也可手动执行。GitHub 可能延迟 scheduled jobs，且长期不活跃的公开仓库可能被暂停定时任务。

若需要自动建立审核 PR，在 Settings → Actions → General 中允许 GitHub Actions 创建 pull requests。组织策略可能限制此权限。如果仓库禁止自动创建 PR，工作流会验证候选分支包含本次生成的两个数据文件，并在运行摘要中提供人工创建审核 PR 的链接；其他发布错误仍会导致任务失败。已上传的 discovery artifact 也可用于审核。流程只提交候选，不直接修改正式目录。

项目不需要 personal access token；默认使用该仓库的 `GITHUB_TOKEN`。不应把任何私钥、个人 token 或模型密钥提交进代码。

## 持续维护

正式论文元数据在 `data/papers.json`；分类定义在 `data/taxonomy.json`；新闻公告在 `data/updates.json`。运行 `build.py` 会同步 README、网页和导出文件。CI 用 `--check` 检查是否忘记提交生成结果。

公开发布版本不会包含 `research/sources/` 的本地原文抓取缓存。可审计的来源 URL 与核验日期已经保存在数据记录中。
