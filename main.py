#!/usr/bin/env python3
"""
智能代码审查与知识沉淀 Agent
Intelligent Code Review & Knowledge沉淀 Agent

核心功能：
1. 监听 GitHub/GitLab PR，自动提取代码变更
2. 多 Agent 协作分析（安全、性能、规范）
3. 生成结构化 Review 报告
4. 自动创建知识卡片沉淀到团队 Wiki
5. 相似问题自动关联历史案例
"""

import asyncio
import json
import logging
import os
from datetime import datetime
from typing import Dict, List, Optional
from dataclasses import dataclass, asdict
from enum import Enum

from fastapi import FastAPI, Request, BackgroundTasks
from fastapi.responses import JSONResponse
import uvicorn

from agents import SecurityAgent, PerformanceAgent, StyleAgent
from knowledge_base import KnowledgeBase
from report_generator import ReportGenerator
from webhook_handler import GitHubWebhookHandler, GitLabWebhookHandler
from config import Config

# 配置日志
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

app = FastAPI(title="Code Review Agent", version="1.0.0")

# 全局配置
config = Config()


class ReviewStatus(Enum):
    """审查状态"""
    PENDING = "pending"
    ANALYZING = "analyzing"
    COMPLETED = "completed"
    FAILED = "failed"


@dataclass
class CodeChange:
    """代码变更数据类"""
    file_path: str
    diff_content: str
    language: str
    change_type: str  # added, modified, deleted
    additions: int
    deletions: int


@dataclass
class ReviewIssue:
    """审查发现的问题"""
    id: str
    agent_type: str  # security, performance, style
    severity: str  # critical, high, medium, low
    category: str
    title: str
    description: str
    line_number: Optional[int]
    file_path: str
    suggestion: str
    code_snippet: str
    confidence: float


@dataclass
class ReviewReport:
    """审查报告"""
    pr_id: str
    repository: str
    branch: str
    author: str
    created_at: datetime
    status: ReviewStatus
    summary: Dict
    issues: List[ReviewIssue]
    knowledge_cards: List[Dict]
    similar_cases: List[Dict]


class CodeReviewOrchestrator:
    """
    代码审查编排器
    协调多个 Agent 完成代码审查流程
    """
    
    def __init__(self):
        self.security_agent = SecurityAgent()
        self.performance_agent = PerformanceAgent()
        self.style_agent = StyleAgent()
        self.knowledge_base = KnowledgeBase()
        self.report_generator = ReportGenerator()
        
    async def process_pr(self, pr_data: Dict) -> ReviewReport:
        """
        处理 PR 审查的主流程
        
        Args:
            pr_data: PR 相关数据
            
        Returns:
            ReviewReport: 完整的审查报告
        """
        logger.info(f"开始处理 PR: {pr_data.get('id')}")
        
        # 1. 摄取阶段：提取代码变更
        code_changes = await self._extract_changes(pr_data)
        logger.info(f"提取到 {len(code_changes)} 个文件变更")
        
        # 2. 分析阶段：多 Agent 协作分析
        all_issues = []
        analysis_tasks = []
        
        for change in code_changes:
            # 并行执行三个 Agent 的分析
            tasks = [
                self.security_agent.analyze(change),
                self.performance_agent.analyze(change),
                self.style_agent.analyze(change)
            ]
            results = await asyncio.gather(*tasks, return_exceptions=True)
            
            for result in results:
                if isinstance(result, list):
                    all_issues.extend(result)
                elif isinstance(result, Exception):
                    logger.error(f"Agent 分析出错: {result}")
        
        logger.info(f"共发现 {len(all_issues)} 个问题")
        
        # 3. 知识沉淀阶段：生成知识卡片
        knowledge_cards = await self._generate_knowledge_cards(all_issues, code_changes)
        
        # 4. 相似案例匹配
        similar_cases = await self._find_similar_cases(all_issues)
        
        # 5. 生成报告
        report = ReviewReport(
            pr_id=pr_data.get('id'),
            repository=pr_data.get('repository'),
            branch=pr_data.get('branch'),
            author=pr_data.get('author'),
            created_at=datetime.now(),
            status=ReviewStatus.COMPLETED,
            summary=self._generate_summary(all_issues),
            issues=all_issues,
            knowledge_cards=knowledge_cards,
            similar_cases=similar_cases
        )
        
        # 6. 保存到知识库
        await self.knowledge_base.save_review_report(report)
        
        logger.info(f"PR {pr_data.get('id')} 审查完成")
        return report
    
    async def _extract_changes(self, pr_data: Dict) -> List[CodeChange]:
        """从 PR 数据中提取代码变更"""
        changes = []
        
        for file in pr_data.get('files', []):
            # 跳过非代码文件
            if not self._is_code_file(file.get('filename')):
                continue
                
            change = CodeChange(
                file_path=file.get('filename'),
                diff_content=file.get('patch', ''),
                language=self._detect_language(file.get('filename')),
                change_type=file.get('status', 'modified'),
                additions=file.get('additions', 0),
                deletions=file.get('deletions', 0)
            )
            changes.append(change)
        
        return changes
    
    def _is_code_file(self, filename: str) -> bool:
        """检查是否为代码文件"""
        code_extensions = {
            '.py', '.js', '.ts', '.java', '.go', '.rs', '.cpp', '.c', '.h',
            '.cs', '.rb', '.php', '.swift', '.kt', '.scala', '.r', '.m'
        }
        ext = os.path.splitext(filename)[1].lower()
        return ext in code_extensions
    
    def _detect_language(self, filename: str) -> str:
        """检测编程语言"""
        ext_map = {
            '.py': 'python',
            '.js': 'javascript',
            '.ts': 'typescript',
            '.java': 'java',
            '.go': 'go',
            '.rs': 'rust',
            '.cpp': 'cpp',
            '.c': 'c',
            '.cs': 'csharp',
            '.rb': 'ruby',
            '.php': 'php',
            '.swift': 'swift',
            '.kt': 'kotlin'
        }
        ext = os.path.splitext(filename)[1].lower()
        return ext_map.get(ext, 'unknown')
    
    async def _generate_knowledge_cards(
        self, 
        issues: List[ReviewIssue], 
        changes: List[CodeChange]
    ) -> List[Dict]:
        """生成知识卡片"""
        cards = []
        
        # 按类别分组问题
        issues_by_category = {}
        for issue in issues:
            cat = issue.category
            if cat not in issues_by_category:
                issues_by_category[cat] = []
            issues_by_category[cat].append(issue)
        
        # 为每个有问题的类别生成知识卡片
        for category, cat_issues in issues_by_category.items():
            if len(cat_issues) >= 2:  # 只有重复出现的问题才值得沉淀
                card = {
                    'title': f"{category} - 常见问题与最佳实践",
                    'category': category,
                    'content': self._generate_card_content(cat_issues),
                    'related_issues': [i.id for i in cat_issues],
                    'created_at': datetime.now().isoformat(),
                    'source_prs': list(set(i.file_path for i in cat_issues))
                }
                cards.append(card)
                
                # 保存到知识库
                await self.knowledge_base.add_knowledge_card(card)
        
        return cards
    
    def _generate_card_content(self, issues: List[ReviewIssue]) -> str:
        """生成知识卡片内容"""
        content = f"## 问题描述\n\n"
        content += f"本类别共发现 {len(issues)} 个相关问题。\n\n"
        content += "### 典型问题\n\n"
        
        # 选择最具代表性的问题
        representative = sorted(
            issues, 
            key=lambda x: (x.severity == 'critical', x.confidence), 
            reverse=True
        )[:3]
        
        for issue in representative:
            content += f"**{issue.title}**\n"
            content += f"- 严重程度: {issue.severity}\n"
            content += f"- 问题描述: {issue.description}\n"
            content += f"- 修复建议: {issue.suggestion}\n\n"
        
        content += "### 最佳实践\n\n"
        content += self._extract_best_practices(issues)
        
        return content
    
    def _extract_best_practices(self, issues: List[ReviewIssue]) -> str:
        """从问题中提取最佳实践"""
        practices = set()
        for issue in issues:
            if issue.suggestion:
                practices.add(issue.suggestion)
        
        return '\n'.join(f"- {p}" for p in list(practices)[:5])
    
    async def _find_similar_cases(self, issues: List[ReviewIssue]) -> List[Dict]:
        """查找相似的历史案例"""
        similar_cases = []
        
        for issue in issues:
            # 在知识库中搜索相似问题
            matches = await self.knowledge_base.find_similar_issues(
                issue.title, 
                issue.description,
                top_k=3
            )
            
            if matches:
                similar_cases.append({
                    'current_issue_id': issue.id,
                    'current_issue_title': issue.title,
                    'matches': matches
                })
        
        return similar_cases
    
    def _generate_summary(self, issues: List[ReviewIssue]) -> Dict:
        """生成审查摘要"""
        severity_count = {'critical': 0, 'high': 0, 'medium': 0, 'low': 0}
        agent_count = {'security': 0, 'performance': 0, 'style': 0}
        
        for issue in issues:
            severity_count[issue.severity] = severity_count.get(issue.severity, 0) + 1
            agent_count[issue.agent_type] = agent_count.get(issue.agent_type, 0) + 1
        
        return {
            'total_issues': len(issues),
            'severity_distribution': severity_count,
            'agent_distribution': agent_count,
            'has_critical': severity_count['critical'] > 0,
            'recommendation': self._generate_recommendation(severity_count)
        }
    
    def _generate_recommendation(self, severity_count: Dict) -> str:
        """生成审查建议"""
        if severity_count['critical'] > 0:
            return "发现严重问题，建议立即修复后再合并"
        elif severity_count['high'] > 0:
            return "发现高危问题，建议优先处理"
        elif severity_count['medium'] > 3:
            return "发现多个中等问题，建议优化"
        else:
            return "代码质量良好，可以合并"


# 初始化编排器
orchestrator = CodeReviewOrchestrator()


@app.post("/webhook/github")
async def github_webhook(request: Request, background_tasks: BackgroundTasks):
    """GitHub Webhook 接收端点"""
    payload = await request.json()
    event_type = request.headers.get('X-GitHub-Event', '')
    
    if event_type == 'pull_request':
        action = payload.get('action')
        if action in ['opened', 'synchronize', 'reopened']:
            pr_data = GitHubWebhookHandler.parse_pr_payload(payload)
            background_tasks.add_task(orchestrator.process_pr, pr_data)
            return JSONResponse({"status": "processing", "pr_id": pr_data.get('id')})
    
    return JSONResponse({"status": "ignored", "event": event_type})


@app.post("/webhook/gitlab")
async def gitlab_webhook(request: Request, background_tasks: BackgroundTasks):
    """GitLab Webhook 接收端点"""
    payload = await request.json()
    event_type = request.headers.get('X-GitLab-Event', '')
    
    if event_type == 'Merge Request Hook':
        object_attributes = payload.get('object_attributes', {})
        if object_attributes.get('action') in ['open', 'update', 'reopen']:
            pr_data = GitLabWebhookHandler.parse_pr_payload(payload)
            background_tasks.add_task(orchestrator.process_pr, pr_data)
            return JSONResponse({"status": "processing", "pr_id": pr_data.get('id')})
    
    return JSONResponse({"status": "ignored", "event": event_type})


@app.get("/review/{pr_id}")
async def get_review_report(pr_id: str):
    """获取审查报告"""
    report = await orchestrator.knowledge_base.get_review_report(pr_id)
    if report:
        return JSONResponse(asdict(report))
    return JSONResponse({"error": "Report not found"}, status_code=404)


@app.get("/knowledge/cards")
async def list_knowledge_cards(category: Optional[str] = None):
    """列出知识卡片"""
    cards = await orchestrator.knowledge_base.list_cards(category)
    return JSONResponse({"cards": cards, "total": len(cards)})


@app.get("/stats")
async def get_statistics():
    """获取系统统计信息"""
    stats = await orchestrator.knowledge_base.get_statistics()
    return JSONResponse(stats)


if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=8000)
