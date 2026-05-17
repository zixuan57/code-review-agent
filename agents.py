#!/usr/bin/env python3
"""
多 Agent 分析引擎
包含安全 Agent、性能 Agent、代码规范 Agent
每个 Agent 基于 LLM 进行代码分析
"""

import os
import json
import logging
import re
from typing import List, Dict, Optional
from dataclasses import dataclass
from abc import ABC, abstractmethod
import uuid

from openai import AsyncOpenAI

logger = logging.getLogger(__name__)


@dataclass
class AnalysisResult:
    """分析结果"""
    has_issue: bool
    severity: str  # critical, high, medium, low
    category: str
    title: str
    description: str
    line_number: Optional[int]
    suggestion: str
    confidence: float


class BaseAgent(ABC):
    """Agent 基类"""
    
    def __init__(self, agent_type: str, model: str = "gpt-4"):
        self.agent_type = agent_type
        self.model = model
        self.client = AsyncOpenAI(api_key=os.getenv("OPENAI_API_KEY"))
        
    @abstractmethod
    def get_system_prompt(self) -> str:
        """获取 Agent 的系统提示词"""
        pass
    
    @abstractmethod
    def parse_response(self, response: str, file_path: str) -> List[AnalysisResult]:
        """解析 LLM 响应"""
        pass
    
    async def analyze(self, code_change: 'CodeChange') -> List[Dict]:
        """
        分析代码变更
        
        Args:
            code_change: 代码变更对象
            
        Returns:
            问题列表
        """
        try:
            # 构建提示词
            prompt = self._build_prompt(code_change)
            
            # 调用 LLM
            response = await self.client.chat.completions.create(
                model=self.model,
                messages=[
                    {"role": "system", "content": self.get_system_prompt()},
                    {"role": "user", "content": prompt}
                ],
                temperature=0.3,
                max_tokens=2000
            )
            
            content = response.choices[0].message.content
            
            # 解析结果
            results = self.parse_response(content, code_change.file_path)
            
            # 转换为标准格式
            issues = []
            for result in results:
                if result.has_issue:
                    issues.append({
                        'id': str(uuid.uuid4()),
                        'agent_type': self.agent_type,
                        'severity': result.severity,
                        'category': result.category,
                        'title': result.title,
                        'description': result.description,
                        'line_number': result.line_number,
                        'file_path': code_change.file_path,
                        'suggestion': result.suggestion,
                        'code_snippet': code_change.diff_content[:500],
                        'confidence': result.confidence
                    })
            
            logger.info(f"{self.agent_type} Agent 发现 {len(issues)} 个问题")
            return issues
            
        except Exception as e:
            logger.error(f"{self.agent_type} Agent 分析出错: {e}")
            return []
    
    def _build_prompt(self, code_change: 'CodeChange') -> str:
        """构建分析提示词"""
        return f"""请分析以下代码变更：

文件路径: {code_change.file_path}
编程语言: {code_change.language}
变更类型: {code_change.change_type}
新增行数: {code_change.additions}
删除行数: {code_change.deletions}

代码变更内容 (Diff):
```
{code_change.diff_content[:3000]}
```

请按照系统提示词中的要求进行分析，并以 JSON 格式返回结果。
"""


class SecurityAgent(BaseAgent):
    """安全分析 Agent"""
    
    def __init__(self, model: str = "gpt-4"):
        super().__init__("security", model)
    
    def get_system_prompt(self) -> str:
        return """你是一位资深的安全工程师，专门负责代码安全审查。

你的任务是分析代码变更，识别潜在的安全漏洞和风险。

重点关注以下安全问题：
1. **注入漏洞**: SQL 注入、命令注入、LDAP 注入、XPath 注入
2. **敏感数据泄露**: 硬编码密钥、密码、API Key、数据库连接字符串
3. **不安全的反序列化**: 反序列化未受信任的数据
4. **路径遍历**: 未验证的文件路径操作
5. **不安全的加密**: 弱加密算法、硬编码 IV、ECB 模式
6. **认证与授权**: 不安全的会话管理、权限绕过
7. **XSS 漏洞**: 未转义的输出、内联脚本
8. **CSRF 漏洞**: 缺少 CSRF 保护
9. **不安全的随机数**: 使用可预测的随机数生成器
10. **日志注入**: 未过滤的用户输入写入日志

分析原则：
- 只报告真实存在的安全问题，避免误报
- 对每种问题提供具体的修复建议
- 根据严重程度分级：critical > high > medium > low
- 如果代码安全，返回空 issues 数组

输出格式（JSON）：
{
    "issues": [
        {
            "has_issue": true,
            "severity": "critical|high|medium|low",
            "category": "具体安全类别",
            "title": "问题标题",
            "description": "详细描述",
            "line_number": 123,
            "suggestion": "修复建议",
            "confidence": 0.95
        }
    ]
}
"""
    
    def parse_response(self, response: str, file_path: str) -> List[AnalysisResult]:
        """解析安全分析响应"""
        try:
            # 提取 JSON
            json_match = re.search(r'\{.*\}', response, re.DOTALL)
            if json_match:
                data = json.loads(json_match.group())
                issues = data.get('issues', [])
                
                results = []
                for issue in issues:
                    if issue.get('has_issue'):
                        results.append(AnalysisResult(
                            has_issue=True,
                            severity=issue.get('severity', 'medium'),
                            category=issue.get('category', 'Security'),
                            title=issue.get('title', '安全问题'),
                            description=issue.get('description', ''),
                            line_number=issue.get('line_number'),
                            suggestion=issue.get('suggestion', ''),
                            confidence=issue.get('confidence', 0.8)
                        ))
                return results
            
            return []
        except Exception as e:
            logger.error(f"解析安全分析结果出错: {e}")
            return []


class PerformanceAgent(BaseAgent):
    """性能分析 Agent"""
    
    def __init__(self, model: str = "gpt-4"):
        super().__init__("performance", model)
    
    def get_system_prompt(self) -> str:
        return """你是一位资深性能优化专家，专门负责代码性能审查。

你的任务是分析代码变更，识别潜在的性能问题和优化机会。

重点关注以下性能问题：
1. **算法复杂度**: O(n²) 或更高复杂度的嵌套循环
2. **数据库查询**: N+1 查询问题、缺少索引、全表扫描
3. **内存泄漏**: 未释放的资源、循环引用、大对象缓存
4. **不必要的计算**: 重复计算、冗余的循环、死代码
5. **I/O 操作**: 同步阻塞 I/O、频繁的磁盘/网络访问
6. **字符串操作**: 循环中的字符串拼接、正则表达式滥用
7. **集合操作**: 低效的集合遍历、不恰当的数据结构选择
8. **并发问题**: 线程安全问题、锁粒度不当、资源竞争
9. **缓存策略**: 缺少缓存、缓存雪崩、缓存穿透
10. **资源管理**: 未关闭的文件句柄、数据库连接池耗尽

分析原则：
- 关注可量化的性能影响
- 区分微观优化和架构级问题
- 提供具体的性能数据和改进建议
- 如果代码性能良好，返回空 issues 数组

输出格式（JSON）：
{
    "issues": [
        {
            "has_issue": true,
            "severity": "critical|high|medium|low",
            "category": "具体性能类别",
            "title": "问题标题",
            "description": "详细描述，包括性能影响估算",
            "line_number": 123,
            "suggestion": "优化建议",
            "confidence": 0.9
        }
    ]
}
"""
    
    def parse_response(self, response: str, file_path: str) -> List[AnalysisResult]:
        """解析性能分析响应"""
        try:
            json_match = re.search(r'\{.*\}', response, re.DOTALL)
            if json_match:
                data = json.loads(json_match.group())
                issues = data.get('issues', [])
                
                results = []
                for issue in issues:
                    if issue.get('has_issue'):
                        results.append(AnalysisResult(
                            has_issue=True,
                            severity=issue.get('severity', 'medium'),
                            category=issue.get('category', 'Performance'),
                            title=issue.get('title', '性能问题'),
                            description=issue.get('description', ''),
                            line_number=issue.get('line_number'),
                            suggestion=issue.get('suggestion', ''),
                            confidence=issue.get('confidence', 0.8)
                        ))
                return results
            
            return []
        except Exception as e:
            logger.error(f"解析性能分析结果出错: {e}")
            return []


class StyleAgent(BaseAgent):
    """代码规范 Agent"""
    
    def __init__(self, model: str = "gpt-4"):
        super().__init__("style", model)
    
    def get_system_prompt(self) -> str:
        return """你是一位资深代码规范专家，专门负责代码质量和规范审查。

你的任务是分析代码变更，识别代码风格问题和可维护性问题。

重点关注以下规范问题：
1. **命名规范**: 不清晰/不一致的变量名、函数名、类名
2. **代码复杂度**: 函数过长、圈复杂度过高、嵌套过深
3. **注释质量**: 缺少必要注释、过时注释、无用注释
4. **代码重复**: 重复代码块、可以提取的公共逻辑
5. **错误处理**: 缺少异常处理、吞掉异常、不恰当的错误返回
6. **类型安全**: 缺少类型注解、不恰当的类型转换
7. **代码组织**: 过大的类、职责不单一、紧耦合
8. **可读性**: 魔术数字、复杂表达式、不直观的逻辑
9. **测试覆盖**: 缺少单元测试、测试不完整
10. **文档**: 缺少函数文档、API 文档

分析原则：
- 关注影响可维护性的问题
- 区分个人偏好和团队规范
- 提供重构示例
- 如果代码规范良好，返回空 issues 数组

输出格式（JSON）：
{
    "issues": [
        {
            "has_issue": true,
            "severity": "critical|high|medium|low",
            "category": "具体规范类别",
            "title": "问题标题",
            "description": "详细描述",
            "line_number": 123,
            "suggestion": "改进建议",
            "confidence": 0.85
        }
    ]
}
"""
    
    def parse_response(self, response: str, file_path: str) -> List[AnalysisResult]:
        """解析规范分析响应"""
        try:
            json_match = re.search(r'\{.*\}', response, re.DOTALL)
            if json_match:
                data = json.loads(json_match.group())
                issues = data.get('issues', [])
                
                results = []
                for issue in issues:
                    if issue.get('has_issue'):
                        results.append(AnalysisResult(
                            has_issue=True,
                            severity=issue.get('severity', 'low'),
                            category=issue.get('category', 'Style'),
                            title=issue.get('title', '规范问题'),
                            description=issue.get('description', ''),
                            line_number=issue.get('line_number'),
                            suggestion=issue.get('suggestion', ''),
                            confidence=issue.get('confidence', 0.8)
                        ))
                return results
            
            return []
        except Exception as e:
            logger.error(f"解析规范分析结果出错: {e}")
            return []


class AgentOrchestrator:
    """Agent 编排器 - 协调多个 Agent 的分析"""
    
    def __init__(self):
        self.agents = {
            'security': SecurityAgent(),
            'performance': PerformanceAgent(),
            'style': StyleAgent()
        }
    
    async def analyze_all(self, code_change: 'CodeChange') -> Dict[str, List[Dict]]:
        """
        使用所有 Agent 分析代码
        
        Args:
            code_change: 代码变更
            
        Returns:
            各 Agent 的分析结果
        """
        import asyncio
        
        tasks = {
            name: agent.analyze(code_change)
            for name, agent in self.agents.items()
        }
        
        results = await asyncio.gather(*tasks.values(), return_exceptions=True)
        
        return {
            name: result if not isinstance(result, Exception) else []
            for name, result in zip(tasks.keys(), results)
        }
    
    def get_agent_stats(self) -> Dict:
        """获取 Agent 统计信息"""
        return {
            'available_agents': list(self.agents.keys()),
            'total_agents': len(self.agents)
        }
