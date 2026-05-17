#!/usr/bin/env python3
"""
知识库模块
负责知识卡片的存储、检索和相似问题匹配
支持多种存储后端：本地文件、SQLite、向量数据库
"""

import os
import json
import sqlite3
import logging
from typing import List, Dict, Optional, Any
from datetime import datetime
from dataclasses import asdict
import hashlib

import numpy as np

logger = logging.getLogger(__name__)


class KnowledgeBase:
    """
    知识库管理类
    负责审查报告和知识卡片的存储、检索
    """
    
    def __init__(self, db_path: str = "knowledge_base.db"):
        self.db_path = db_path
        self._init_database()
        
    def _init_database(self):
        """初始化数据库表"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        # 审查报告表
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS review_reports (
                id TEXT PRIMARY KEY,
                pr_id TEXT UNIQUE,
                repository TEXT,
                branch TEXT,
                author TEXT,
                created_at TEXT,
                status TEXT,
                summary TEXT,
                issues TEXT,
                knowledge_cards TEXT,
                similar_cases TEXT,
                raw_data TEXT
            )
        ''')
        
        # 知识卡片表
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS knowledge_cards (
                id TEXT PRIMARY KEY,
                title TEXT,
                category TEXT,
                content TEXT,
                related_issues TEXT,
                source_prs TEXT,
                created_at TEXT,
                updated_at TEXT,
                view_count INTEGER DEFAULT 0,
                helpful_count INTEGER DEFAULT 0
            )
        ''')
        
        # 问题模式表（用于相似匹配）
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS issue_patterns (
                id TEXT PRIMARY KEY,
                title TEXT,
                description TEXT,
                category TEXT,
                severity TEXT,
                file_path TEXT,
                code_snippet TEXT,
                solution TEXT,
                created_at TEXT,
                occurrence_count INTEGER DEFAULT 1
            )
        ''')
        
        # 创建索引
        cursor.execute('CREATE INDEX IF NOT EXISTS idx_reports_pr_id ON review_reports(pr_id)')
        cursor.execute('CREATE INDEX IF NOT EXISTS idx_reports_repo ON review_reports(repository)')
        cursor.execute('CREATE INDEX IF NOT EXISTS idx_cards_category ON knowledge_cards(category)')
        cursor.execute('CREATE INDEX IF NOT EXISTS idx_patterns_category ON issue_patterns(category)')
        
        conn.commit()
        conn.close()
        logger.info("知识库数据库初始化完成")
    
    async def save_review_report(self, report: Any) -> bool:
        """
        保存审查报告
        
        Args:
            report: ReviewReport 对象
            
        Returns:
            是否保存成功
        """
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            
            cursor.execute('''
                INSERT OR REPLACE INTO review_reports 
                (id, pr_id, repository, branch, author, created_at, status, 
                 summary, issues, knowledge_cards, similar_cases, raw_data)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ''', (
                report.pr_id,
                report.pr_id,
                report.repository,
                report.branch,
                report.author,
                report.created_at.isoformat(),
                report.status.value,
                json.dumps(report.summary, ensure_ascii=False),
                json.dumps([asdict(issue) if hasattr(issue, '__dataclass_fields__') else issue 
                          for issue in report.issues], ensure_ascii=False),
                json.dumps(report.knowledge_cards, ensure_ascii=False),
                json.dumps(report.similar_cases, ensure_ascii=False),
                json.dumps(asdict(report), ensure_ascii=False, default=str)
            ))
            
            conn.commit()
            conn.close()
            
            # 同时提取问题模式
            await self._extract_issue_patterns(report.issues)
            
            logger.info(f"审查报告已保存: {report.pr_id}")
            return True
            
        except Exception as e:
            logger.error(f"保存审查报告失败: {e}")
            return False
    
    async def get_review_report(self, pr_id: str) -> Optional[Dict]:
        """
        获取审查报告
        
        Args:
            pr_id: PR ID
            
        Returns:
            报告数据字典
        """
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            
            cursor.execute(
                'SELECT * FROM review_reports WHERE pr_id = ?', 
                (pr_id,)
            )
            row = cursor.fetchone()
            conn.close()
            
            if row:
                return {
                    'id': row[0],
                    'pr_id': row[1],
                    'repository': row[2],
                    'branch': row[3],
                    'author': row[4],
                    'created_at': row[5],
                    'status': row[6],
                    'summary': json.loads(row[7]),
                    'issues': json.loads(row[8]),
                    'knowledge_cards': json.loads(row[9]),
                    'similar_cases': json.loads(row[10])
                }
            return None
            
        except Exception as e:
            logger.error(f"获取审查报告失败: {e}")
            return None
    
    async def add_knowledge_card(self, card: Dict) -> bool:
        """
        添加知识卡片
        
        Args:
            card: 知识卡片字典
            
        Returns:
            是否添加成功
        """
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            
            card_id = hashlib.md5(
                card['title'].encode()
            ).hexdigest()[:12]
            
            cursor.execute('''
                INSERT OR REPLACE INTO knowledge_cards 
                (id, title, category, content, related_issues, source_prs, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            ''', (
                card_id,
                card['title'],
                card['category'],
                card['content'],
                json.dumps(card.get('related_issues', []), ensure_ascii=False),
                json.dumps(card.get('source_prs', []), ensure_ascii=False),
                card.get('created_at', datetime.now().isoformat()),
                datetime.now().isoformat()
            ))
            
            conn.commit()
            conn.close()
            
            logger.info(f"知识卡片已添加: {card['title']}")
            return True
            
        except Exception as e:
            logger.error(f"添加知识卡片失败: {e}")
            return False
    
    async def list_cards(self, category: Optional[str] = None) -> List[Dict]:
        """
        列出知识卡片
        
        Args:
            category: 可选的类别过滤
            
        Returns:
            知识卡片列表
        """
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            
            if category:
                cursor.execute(
                    'SELECT * FROM knowledge_cards WHERE category = ? ORDER BY created_at DESC',
                    (category,)
                )
            else:
                cursor.execute('SELECT * FROM knowledge_cards ORDER BY created_at DESC')
            
            rows = cursor.fetchall()
            conn.close()
            
            cards = []
            for row in rows:
                cards.append({
                    'id': row[0],
                    'title': row[1],
                    'category': row[2],
                    'content': row[3],
                    'related_issues': json.loads(row[4]),
                    'source_prs': json.loads(row[5]),
                    'created_at': row[6],
                    'updated_at': row[7],
                    'view_count': row[8],
                    'helpful_count': row[9]
                })
            
            return cards
            
        except Exception as e:
            logger.error(f"列出知识卡片失败: {e}")
            return []
    
    async def find_similar_issues(
        self, 
        title: str, 
        description: str, 
        top_k: int = 3
    ) -> List[Dict]:
        """
        查找相似的历史问题
        
        使用简单的文本相似度算法，生产环境可替换为向量相似度
        
        Args:
            title: 问题标题
            description: 问题描述
            top_k: 返回最相似的 K 个结果
            
        Returns:
            相似问题列表
        """
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            
            cursor.execute('SELECT * FROM issue_patterns ORDER BY created_at DESC LIMIT 100')
            rows = cursor.fetchall()
            conn.close()
            
            if not rows:
                return []
            
            # 计算相似度
            query_text = f"{title} {description}".lower()
            similarities = []
            
            for row in rows:
                pattern_text = f"{row[1]} {row[2]}".lower()
                similarity = self._calculate_similarity(query_text, pattern_text)
                
                similarities.append({
                    'id': row[0],
                    'title': row[1],
                    'description': row[2],
                    'category': row[3],
                    'severity': row[4],
                    'solution': row[6],
                    'occurrence_count': row[8],
                    'similarity': similarity
                })
            
            # 按相似度排序
            similarities.sort(key=lambda x: x['similarity'], reverse=True)
            
            # 过滤低相似度的结果
            results = [s for s in similarities[:top_k] if s['similarity'] > 0.3]
            
            return results
            
        except Exception as e:
            logger.error(f"查找相似问题失败: {e}")
            return []
    
    def _calculate_similarity(self, text1: str, text2: str) -> float:
        """
        计算两段文本的相似度（Jaccard 相似度）
        
        Args:
            text1: 文本1
            text2: 文本2
            
        Returns:
            相似度分数 (0-1)
        """
        # 简单的分词
        words1 = set(text1.split())
        words2 = set(text2.split())
        
        if not words1 or not words2:
            return 0.0
        
        intersection = words1 & words2
        union = words1 | words2
        
        return len(intersection) / len(union)
    
    async def _extract_issue_patterns(self, issues: List[Any]):
        """
        从问题列表中提取问题模式
        
        Args:
            issues: 问题列表
        """
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            
            for issue in issues:
                if hasattr(issue, '__dataclass_fields__'):
                    issue_dict = asdict(issue)
                else:
                    issue_dict = issue
                
                pattern_id = hashlib.md5(
                    f"{issue_dict.get('title', '')}_{issue_dict.get('category', '')}".encode()
                ).hexdigest()[:12]
                
                # 检查是否已存在
                cursor.execute(
                    'SELECT occurrence_count FROM issue_patterns WHERE id = ?',
                    (pattern_id,)
                )
                row = cursor.fetchone()
                
                if row:
                    # 更新出现次数
                    cursor.execute(
                        'UPDATE issue_patterns SET occurrence_count = ? WHERE id = ?',
                        (row[0] + 1, pattern_id)
                    )
                else:
                    # 插入新模式
                    cursor.execute('''
                        INSERT INTO issue_patterns 
                        (id, title, description, category, severity, file_path, code_snippet, solution, created_at, occurrence_count)
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    ''', (
                        pattern_id,
                        issue_dict.get('title', ''),
                        issue_dict.get('description', ''),
                        issue_dict.get('category', ''),
                        issue_dict.get('severity', ''),
                        issue_dict.get('file_path', ''),
                        issue_dict.get('code_snippet', '')[:1000],
                        issue_dict.get('suggestion', ''),
                        datetime.now().isoformat(),
                        1
                    ))
            
            conn.commit()
            conn.close()
            
        except Exception as e:
            logger.error(f"提取问题模式失败: {e}")
    
    async def get_statistics(self) -> Dict:
        """
        获取知识库统计信息
        
        Returns:
            统计数据字典
        """
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            
            # 审查报告统计
            cursor.execute('SELECT COUNT(*) FROM review_reports')
            total_reports = cursor.fetchone()[0]
            
            # 知识卡片统计
            cursor.execute('SELECT COUNT(*) FROM knowledge_cards')
            total_cards = cursor.fetchone()[0]
            
            cursor.execute('SELECT category, COUNT(*) FROM knowledge_cards GROUP BY category')
            cards_by_category = {row[0]: row[1] for row in cursor.fetchall()}
            
            # 问题模式统计
            cursor.execute('SELECT COUNT(*) FROM issue_patterns')
            total_patterns = cursor.fetchone()[0]
            
            cursor.execute('SELECT SUM(occurrence_count) FROM issue_patterns')
            total_occurrences = cursor.fetchone()[0] or 0
            
            # 最近的审查活动
            cursor.execute('''
                SELECT repository, COUNT(*) as count 
                FROM review_reports 
                GROUP BY repository 
                ORDER BY count DESC 
                LIMIT 5
            ''')
            top_repos = [{'repository': row[0], 'count': row[1]} for row in cursor.fetchall()]
            
            conn.close()
            
            return {
                'total_review_reports': total_reports,
                'total_knowledge_cards': total_cards,
                'cards_by_category': cards_by_category,
                'total_issue_patterns': total_patterns,
                'total_issue_occurrences': total_occurrences,
                'top_active_repositories': top_repos,
                'generated_at': datetime.now().isoformat()
            }
            
        except Exception as e:
            logger.error(f"获取统计信息失败: {e}")
            return {}
    
    async def export_to_markdown(self, output_dir: str = "wiki") -> bool:
        """
        将知识卡片导出为 Markdown 文件（用于 Wiki）
        
        Args:
            output_dir: 输出目录
            
        Returns:
            是否导出成功
        """
        try:
            os.makedirs(output_dir, exist_ok=True)
            
            cards = await self.list_cards()
            
            for card in cards:
                # 按类别组织文件夹
                category_dir = os.path.join(output_dir, card['category'])
                os.makedirs(category_dir, exist_ok=True)
                
                # 生成文件名
                safe_title = "".join(c if c.isalnum() or c in (' ', '-') else '_' 
                                     for c in card['title'])
                filename = f"{safe_title}.md"
                filepath = os.path.join(category_dir, filename)
                
                # 写入 Markdown
                with open(filepath, 'w', encoding='utf-8') as f:
                    f.write(f"# {card['title']}\n\n")
                    f.write(f"**类别**: {card['category']}\n\n")
                    f.write(f"**创建时间**: {card['created_at']}\n\n")
                    f.write(f"**查看次数**: {card['view_count']} | **有用数**: {card['helpful_count']}\n\n")
                    f.write("---\n\n")
                    f.write(card['content'])
                    f.write("\n\n---\n\n")
                    f.write("## 相关 PR\n\n")
                    for pr in card.get('source_prs', []):
                        f.write(f"- {pr}\n")
                
                logger.info(f"知识卡片已导出: {filepath}")
            
            return True
            
        except Exception as e:
            logger.error(f"导出 Markdown 失败: {e}")
            return False


# 向量存储支持（可选，用于更精确的相似度匹配）
class VectorStore:
    """
    向量存储类
    用于存储和检索文本的向量表示，支持语义相似度搜索
    """
    
    def __init__(self, dimension: int = 1536):
        self.dimension = dimension
        self.vectors = {}
        self.metadata = {}
        
    def add(self, id: str, vector: List[float], metadata: Dict):
        """添加向量"""
        self.vectors[id] = np.array(vector)
        self.metadata[id] = metadata
    
    def search(self, query_vector: List[float], top_k: int = 5) -> List[Dict]:
        """
        搜索最相似的向量
        
        使用余弦相似度
        """
        if not self.vectors:
            return []
        
        query = np.array(query_vector)
        
        # 计算余弦相似度
        similarities = {}
        for id, vec in self.vectors.items():
            similarity = np.dot(query, vec) / (np.linalg.norm(query) * np.linalg.norm(vec))
            similarities[id] = similarity
        
        # 排序并返回 top_k
        sorted_ids = sorted(similarities.items(), key=lambda x: x[1], reverse=True)
        
        results = []
        for id, score in sorted_ids[:top_k]:
            results.append({
                'id': id,
                'similarity': float(score),
                'metadata': self.metadata.get(id, {})
            })
        
        return results
