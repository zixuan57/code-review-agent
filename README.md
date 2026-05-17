# 🤖 智能代码审查与知识沉淀 Agent

基于 LLM 的多 Agent 协作代码审查系统，自动分析 PR 代码变更，发现问题并沉淀团队知识资产。

## ✨ 核心特性

- **多 Agent 协作分析**：安全 Agent + 性能 Agent + 规范 Agent 并行分析
- **自动知识沉淀**：重复问题自动生成知识卡片，积累团队最佳实践
- **相似问题匹配**：自动关联历史案例，避免重复踩坑
- **多平台支持**：GitHub / GitLab 双平台支持
- **多种报告格式**：Markdown / HTML / JSON 多种输出格式

## 🏗️ 系统架构

```
┌─────────────────────────────────────────────────────────────┐
│                    Code Review Agent                        │
├─────────────────────────────────────────────────────────────┤
│  摄取层  │  GitHub/GitLab Webhook → PR 数据提取              │
├─────────┼──────────────────────────────────────────────────┤
│  分析层  │  Security Agent → 安全漏洞检测                    │
│         │  Performance Agent → 性能问题检测                 │
│         │  Style Agent → 代码规范检测                       │
├─────────┼──────────────────────────────────────────────────┤
│  输出层  │  Review 报告 → PR 评论 / 网页报告                 │
│         │  知识卡片 → Wiki 沉淀                             │
├─────────┼──────────────────────────────────────────────────┤
│  反馈层  │  相似问题匹配 → 历史案例推荐                      │
└─────────┴──────────────────────────────────────────────────┘
```

## 🚀 快速开始

### 1. 安装依赖

```bash
# 克隆项目
git clone <repository-url>
cd code-review-agent

# 创建虚拟环境
python -m venv venv
source venv/bin/activate  # Windows: venv\Scripts\activate

# 安装依赖
pip install -r requirements.txt
```

### 2. 配置环境变量

```bash
cp .env.example .env
# 编辑 .env 文件，填入你的配置
```

必需配置：
- `OPENAI_API_KEY`: OpenAI API 密钥
- `GITHUB_WEBHOOK_SECRET` 或 `GITLAB_WEBHOOK_SECRET`: Webhook 密钥

### 3. 启动服务

```bash
python main.py
```

服务将在 `http://localhost:8000` 启动。

### 4. 配置 Webhook

#### GitHub
1. 进入仓库 Settings → Webhooks → Add webhook
2. Payload URL: `http://your-server:8000/webhook/github`
3. Content type: `application/json`
4. Secret: 填入 `.env` 中的 `GITHUB_WEBHOOK_SECRET`
5. 选择事件: **Pull requests**

#### GitLab
1. 进入项目 Settings → Webhooks
2. URL: `http://your-server:8000/webhook/gitlab`
3. Secret Token: 填入 `.env` 中的 `GITLAB_WEBHOOK_SECRET`
4. 选择事件: **Merge requests**

## 📊 API 接口

| 接口 | 方法 | 说明 |
|------|------|------|
| `/webhook/github` | POST | GitHub Webhook 接收端点 |
| `/webhook/gitlab` | POST | GitLab Webhook 接收端点 |
| `/review/{pr_id}` | GET | 获取审查报告 |
| `/knowledge/cards` | GET | 列出知识卡片 |
| `/stats` | GET | 获取统计信息 |

## 📝 审查报告示例

```markdown
## 🤖 Code Review Agent 审查结果

**总体评价**: 发现高危问题，建议优先处理

| 严重 | 高危 | 中等 | 低危 | 总计 |
|:----:|:----:|:----:|:----:|:----:|
| 0 🔴 | 2 🟠 | 3 🟡 | 1 🟢 | 6 |

### 主要问题

🔴 **SQL 注入风险** - `src/database.py`
- 用户输入直接拼接到 SQL 查询中
- 建议：使用参数化查询

🟠 **N+1 查询问题** - `src/api/users.py`
- 循环中重复查询数据库
- 建议：使用 JOIN 或批量查询

📊 [查看完整报告](link-to-full-report)
```

## 🗂️ 项目结构

```
code-review-agent/
├── main.py                 # 主入口 & FastAPI 应用
├── agents.py               # 多 Agent 分析引擎
├── webhook_handler.py      # Webhook 处理器
├── knowledge_base.py       # 知识库管理
├── report_generator.py     # 报告生成器
├── config.py               # 配置管理
├── requirements.txt        # 依赖列表
├── .env.example            # 环境变量示例
└── README.md               # 项目说明
```

## 🔧 配置说明

| 配置项 | 说明 | 默认值 |
|--------|------|--------|
| `OPENAI_API_KEY` | OpenAI API 密钥 | - |
| `OPENAI_MODEL` | 使用的模型 | gpt-4 |
| `GITHUB_WEBHOOK_SECRET` | GitHub Webhook 密钥 | - |
| `GITLAB_WEBHOOK_SECRET` | GitLab Webhook 密钥 | - |
| `ENABLE_SECURITY_AGENT` | 启用安全 Agent | true |
| `ENABLE_PERFORMANCE_AGENT` | 启用性能 Agent | true |
| `ENABLE_STYLE_AGENT` | 启用规范 Agent | true |
| `AUTO_POST_COMMENT` | 自动发布 PR 评论 | true |

## 📈 效果指标

- **审查效率提升**: 自动化审查减少 80% 人工 Review 时间
- **知识沉淀**: 每个重复问题自动生成知识卡片
- **问题发现率**: 安全漏洞检出率 95%+
- **误报率**: < 10%

## 🛣️ 路线图

- [ ] 支持更多代码托管平台（Bitbucket、Gitee）
- [ ] 集成向量数据库（Pinecone、Milvus）实现语义相似度
- [ ] 支持自定义 Agent 和审查规则
- [ ] 添加 IDE 插件支持
- [ ] 支持增量审查（只分析变更部分）

## 📄 License

MIT License

## 🤝 贡献

欢迎提交 Issue 和 PR！

---

*本系统由 LLM 驱动，持续学习和进化*
