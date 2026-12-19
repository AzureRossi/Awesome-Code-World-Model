# 本地论文发现与巡检

## 候选发现

```bash
python scripts/discover.py --days 14
python scripts/discover.py --skip-github --output /tmp/cwm-candidates.json
python scripts/discover.py --fixture tests/fixtures/arxiv.xml
```

- arXiv Atom 按首次提交日期分页检索，GitHub 查询分页读取公开仓库。
- 检查 arXiv ID、规范化标题与资源 URL 去重；项目创建日期不作论文发布日期。
- JSON 报告包含来源健康状态、返回数量、截断标记、候选与低置信度规则建议。
- 结合 [分类说明](TAXONOMY.md) 和原始来源人工筛选高相关候选。正式记录遵循 schema/paper.schema.json，并通过 python scripts/build.py --check-data。
- 发现结果不会自动修改正式目录。

## 投稿草稿

维护者给 arXiv 投稿 Issue 加 to-pr 标签后，issue_to_pr.py 拉取确定性的 arXiv 元数据，并可选使用只读 Pydantic AI 核验分类和资源。输出 draft YAML 与证据清单供审核。核验提示词位于 scripts/prompts/classify.md。

## 资源巡检

```bash
python scripts/audit.py
python scripts/audit.py --format json
```

报告区分 HTTP 状态、超时及连接失败；缺少 code 链接且距资源核验超过 60 天的论文列为人工复查候选。404 或连接失败需结合官方来源检查，修正记录时更新 resources_checked。
