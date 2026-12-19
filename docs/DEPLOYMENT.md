# 本地预览与 GitHub 发布

项目使用 Python、Jinja2、PyYAML 和 JSON Schema 生成文档与静态网页。前端无需 npm 构建、数据库或模型 API。

## 本地预览

```bash
pip install -r requirements.txt
python scripts/build.py --out dist
python -m http.server 8000 --directory dist
```

打开 http://localhost:8000 直接搜索和浏览论文；/papers.html 提供相同的清单入口。也可以直接打开 dist/index.html 或 dist/papers.html；搜索与对比使用本地 catalog.js。前端结构与验证步骤见 [前端维护](FRONTEND.md)。

## 发布

1. 在 GitHub 仓库 Settings → Pages → Build and deployment 选择 **GitHub Actions**。
2. main 分支更新时或手动执行 Publish research website 工作流。
3. 工作流按 github.repository 生成正确的网站链接，仅提交 README.md 和 docs/BENCHMARKS.md 的生成变动，然后部署 dist/。发布构建使用 --github-stars 批量读取仓库 Star 数，数据只写入 dist/。默认使用 GitHub Actions token；如需访问更多公开仓库，可选配置只读 STAR_GITHUB_TOKEN Secret。
4. 本地构建默认读取 data/site.json 的 repository；--repository OWNER/REPO 可覆盖。

## 持续维护

正式论文元数据在 data/papers/<id>.yaml；分类定义在 data/taxonomy.json；新闻公告在 data/news.json。CI 运行数据校验、pytest 和前端测试。

发现与巡检在本地按需执行，见 [发现流程](CRAWLER_HANDOFF.md)。维护者可给 paper Issue 加 to-pr 标签以创建草稿 PR。可选的 LLM_API_KEY Secret 和 LLM_BASE_URL、LLM_MODEL Variables 配置核验模型；无密钥时生成待人工补全的草稿。仓库需允许 GitHub Actions 创建 PR。

公开发布版本不会包含 research/sources/ 的本地原文缓存。历史研究日志归档于 archive/research-logs 分支。
