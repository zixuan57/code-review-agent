#!/usr/bin/env python3
"""
报告生成器模块
生成结构化的代码审查报告，支持多种输出格式
"""

import json
import logging
from typing import List, Dict, Any
from datetime import datetime

logger = logging.getLogger(__name__)


class ReportGenerator:
    """报告生成器"""
    
    def __init__(self, template: str = "detailed"):
        self.template = template
    
    def generate_markdown_report(self, report_data: Dict) -> str:
        """
        生成 Markdown 格式的审查报告
        
        Args:
            report_data: 报告数据
            
        Returns:
            Markdown 格式的报告
        """
        summary = report_data.get('summary', {})
        issues = report_data.get('issues', [])
        
        md = f"""# 代码审查报告

## 基本信息

| 项目 | 内容 |
|------|------|
| PR | #{report_data.get('pr_id')} |
| 仓库 | {report_data.get('repository')} |
| 分支 | {report_data.get('branch')} |
| 作者 | {report_data.get('author')} |
| 审查时间 | {report_data.get('created_at')} |
| 状态 | {report_data.get('status')} |

## 审查摘要

**总体评价**: {summary.get('recommendation', 'N/A')}

**问题统计**:
- 严重 (Critical): {summary.get('severity_distribution', {}).get('critical', 0)}
- 高危 (High): {summary.get('severity_distribution', {}).get('high', 0)}
- 中等 (Medium): {summary.get('severity_distribution', {}).get('medium', 0)}
- 低危 (Low): {summary.get('severity_distribution', {}).get('low', 0)}

**Agent 分布**:
- 安全: {summary.get('agent_distribution', {}).get('security', 0)}
- 性能: {summary.get('agent_distribution', {}).get('performance', 0)}
- 规范: {summary.get('agent_distribution', {}).get('style', 0)}

## 详细问题列表

"""
        
        # 按严重程度排序
        severity_order = {'critical': 0, 'high': 1, 'medium': 2, 'low': 3}
        sorted_issues = sorted(
            issues, 
            key=lambda x: severity_order.get(x.get('severity', 'low'), 4)
        )
        
        for i, issue in enumerate(sorted_issues, 1):
            severity_emoji = {
                'critical': '🔴',
                'high': '🟠',
                'medium': '🟡',
                'low': '🟢'
            }.get(issue.get('severity'), '⚪')
            
            md += f"""### {i}. {severity_emoji} {issue.get('title', '未命名问题')}

| 属性 | 值 |
|------|-----|
| 严重程度 | {issue.get('severity', 'N/A')} |
| 类别 | {issue.get('category', 'N/A')} |
| Agent | {issue.get('agent_type', 'N/A')} |
| 文件 | `{issue.get('file_path', 'N/A')}` |
| 行号 | {issue.get('line_number', 'N/A')} |
| 置信度 | {issue.get('confidence', 0):.0%} |

**问题描述**:
{issue.get('description', '无描述')}

**修复建议**:
{issue.get('suggestion', '无建议')}

"""
            if issue.get('code_snippet'):
                md += f"""**相关代码**:
```
{issue.get('code_snippet')[:300]}
```

"""
            md += "---\n\n"
        
        # 相似案例
        similar_cases = report_data.get('similar_cases', [])
        if similar_cases:
            md += "## 相似历史案例\n\n"
            for case in similar_cases:
                md += f"**{case.get('current_issue_title')}**:\n"
                for match in case.get('matches', []):
                    md += f"- 相似度 {match.get('similarity', 0):.0%}: {match.get('title')}\n"
                md += "\n"
        
        # 知识卡片
        knowledge_cards = report_data.get('knowledge_cards', [])
        if knowledge_cards:
            md += "## 生成的知识卡片\n\n"
            for card in knowledge_cards:
                md += f"- **{card.get('title')}** ({card.get('category')})\n"
        
        md += "\n---\n\n*本报告由 Code Review Agent 自动生成*"
        
        return md
    
    def generate_pr_comment(self, report_data: Dict, template: str = "detailed") -> str:
        """
        生成适合 PR 评论的格式
        
        Args:
            report_data: 报告数据
            template: 模板类型 (simple/detailed)
            
        Returns:
            PR 评论内容
        """
        summary = report_data.get('summary', {})
        issues = report_data.get('issues', [])
        
        if template == "simple":
            return self._generate_simple_comment(summary, issues)
        else:
            return self._generate_detailed_comment(report_data)
    
    def _generate_simple_comment(self, summary: Dict, issues: List[Dict]) -> str:
        """生成简洁版评论"""
        severity = summary.get('severity_distribution', {})
        
        comment = f"""## 🤖 Code Review Agent 审查结果

**总体评价**: {summary.get('recommendation', 'N/A')}

| 严重 | 高危 | 中等 | 低危 | 总计 |
|:----:|:----:|:----:|:----:|:----:|
| {severity.get('critical', 0)} 🔴 | {severity.get('high', 0)} 🟠 | {severity.get('medium', 0)} 🟡 | {severity.get('low', 0)} 🟢 | {summary.get('total_issues', 0)} |

"""
        
        if issues:
            comment += "### 主要问题\n\n"
            # 只显示严重和高危问题
            critical_high = [i for i in issues if i.get('severity') in ['critical', 'high']]
            for issue in critical_high[:5]:
                emoji = '🔴' if issue.get('severity') == 'critical' else '🟠'
                comment += f"{emoji} **{issue.get('title')}** - `{issue.get('file_path')}`\n"
        
        comment += "\n📊 [查看完整报告](link-to-full-report)"
        
        return comment
    
    def _generate_detailed_comment(self, report_data: Dict) -> str:
        """生成详细版评论"""
        return self.generate_markdown_report(report_data)
    
    def generate_json_report(self, report_data: Dict) -> str:
        """
        生成 JSON 格式的报告
        
        Args:
            report_data: 报告数据
            
        Returns:
            JSON 字符串
        """
        return json.dumps(report_data, ensure_ascii=False, indent=2, default=str)
    
    def generate_html_report(self, report_data: Dict) -> str:
        """
        生成 HTML 格式的报告
        
        Args:
            report_data: 报告数据
            
        Returns:
            HTML 字符串
        """
        summary = report_data.get('summary', {})
        issues = report_data.get('issues', [])
        
        html = f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
    <meta charset="UTF-8">
    <title>代码审查报告 - PR #{report_data.get('pr_id')}</title>
    <style>
        body {{
            font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;
            max-width: 1200px;
            margin: 0 auto;
            padding: 20px;
            background: #f5f5f5;
        }}
        .header {{
            background: white;
            padding: 24px;
            border-radius: 8px;
            margin-bottom: 20px;
            box-shadow: 0 2px 4px rgba(0,0,0,0.1);
        }}
        .summary {{
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(200px, 1fr));
            gap: 16px;
            margin: 20px 0;
        }}
        .stat-card {{
            background: white;
            padding: 16px;
            border-radius: 8px;
            text-align: center;
            box-shadow: 0 2px 4px rgba(0,0,0,0.1);
        }}
        .stat-number {{
            font-size: 32px;
            font-weight: bold;
            color: #333;
        }}
        .stat-label {{
            color: #666;
            font-size: 14px;
        }}
        .issue {{
            background: white;
            padding: 20px;
            border-radius: 8px;
            margin-bottom: 16px;
            box-shadow: 0 2px 4px rgba(0,0,0,0.1);
        }}
        .issue-header {{
            display: flex;
            align-items: center;
            gap: 8px;
            margin-bottom: 12px;
        }}
        .severity {{
            padding: 4px 12px;
            border-radius: 4px;
            font-size: 12px;
            font-weight: bold;
            text-transform: uppercase;
        }}
        .severity-critical {{ background: #ffebee; color: #c62828; }}
        .severity-high {{ background: #fff3e0; color: #ef6c00; }}
        .severity-medium {{ background: #fffde7; color: #f9a825; }}
        .severity-low {{ background: #e8f5e9; color: #2e7d32; }}
        .code-snippet {{
            background: #f5f5f5;
            padding: 12px;
            border-radius: 4px;
            font-family: 'Monaco', 'Consolas', monospace;
            font-size: 13px;
            overflow-x: auto;
            margin: 12px 0;
        }}
        .suggestion {{
            background: #e3f2fd;
            padding: 12px;
            border-radius: 4px;
            border-left: 4px solid #2196f3;
        }}
    </style>
</head>
<body>
    <div class="header">
        <h1>代码审查报告</h1>
        <p>PR #{report_data.get('pr_id')} | {report_data.get('repository')} | {report_data.get('branch')}</p>
        <p><strong>{summary.get('recommendation', '')}</strong></p>
    </div>
    
    <div class="summary">
        <div class="stat-card">
            <div class="stat-number" style="color: #c62828;">{summary.get('severity_distribution', {}).get('critical', 0)}</div>
            <div class="stat-label">严重问题</div>
        </div>
        <div class="stat-card">
            <div class="stat-number" style="color: #ef6c00;">{summary.get('severity_distribution', {}).get('high', 0)}</div>
            <div class="stat-label">高危问题</div>
        </div>
        <div class="stat-card">
            <div class="stat-number" style="color: #f9a825;">{summary.get('severity_distribution', {}).get('medium', 0)}</div>
            <div class="stat-label">中等问题</div>
        </div>
        <div class="stat-card">
            <div class="stat-number" style="color: #2e7d32;">{summary.get('severity_distribution', {}).get('low', 0)}</div>
            <div class="stat-label">低危问题</div>
        </div>
    </div>
"""
        
        # 按严重程度排序
        severity_order = {'critical': 0, 'high': 1, 'medium': 2, 'low': 3}
        sorted_issues = sorted(
            issues, 
            key=lambda x: severity_order.get(x.get('severity', 'low'), 4)
        )
        
        for issue in sorted_issues:
            severity = issue.get('severity', 'low')
            html += f"""
    <div class="issue">
        <div class="issue-header">
            <span class="severity severity-{severity}">{severity.upper()}</span>
            <strong>{issue.get('title', '未命名问题')}</strong>
        </div>
        <p><strong>类别:</strong> {issue.get('category', 'N/A')} | 
           <strong>Agent:</strong> {issue.get('agent_type', 'N/A')} | 
           <strong>文件:</strong> {issue.get('file_path', 'N/A')}</p>
        <p>{issue.get('description', '无描述')}</p>
        {f'<div class="code-snippet">{issue.get("code_snippet", "")[:300]}</div>' if issue.get('code_snippet') else ''}
        <div class="suggestion">
            <strong>修复建议:</strong> {issue.get('suggestion', '无建议')}
        </div>
    </div>
"""
        
        html += """
</body>
</html>
"""
        
        return html
