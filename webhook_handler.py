#!/usr/bin/env python3
"""
Webhook 处理器模块
处理 GitHub 和 GitLab 的 Webhook 请求，解析 PR/MR 数据
"""

import hashlib
import hmac
import json
import logging
from typing import Dict, List, Optional
from dataclasses import dataclass

logger = logging.getLogger(__name__)


@dataclass
class PRFile:
    """PR 文件变更"""
    filename: str
    status: str  # added, removed, modified, renamed
    additions: int
    deletions: int
    changes: int
    patch: str
    previous_filename: Optional[str] = None


@dataclass
class PRData:
    """PR 数据"""
    id: str
    number: int
    title: str
    description: str
    repository: str
    branch: str
    base_branch: str
    author: str
    author_email: Optional[str]
    state: str
    created_at: str
    updated_at: str
    files: List[PRFile]
    commits: int
    url: str


class GitHubWebhookHandler:
    """GitHub Webhook 处理器"""
    
    @staticmethod
    def verify_signature(payload: bytes, signature: str, secret: str) -> bool:
        """验证 GitHub Webhook 签名"""
        if not signature or not secret:
            return False
        
        # GitHub 签名格式: sha256=<hex>
        expected_signature = 'sha256=' + hmac.new(
            secret.encode(),
            payload,
            hashlib.sha256
        ).hexdigest()
        
        return hmac.compare_digest(expected_signature, signature)
    
    @staticmethod
    def parse_pr_payload(payload: Dict) -> Dict:
        """
        解析 GitHub PR Webhook Payload
        
        Args:
            payload: GitHub webhook payload
            
        Returns:
            标准化的 PR 数据字典
        """
        pull_request = payload.get('pull_request', {})
        repository = payload.get('repository', {})
        
        # 提取文件变更信息
        files = pull_request.get('files', [])
        if not files:
            # 如果没有文件信息，尝试从其他字段获取
            files = []
        
        pr_files = []
        for file in files:
            pr_files.append({
                'filename': file.get('filename'),
                'status': file.get('status', 'modified'),
                'additions': file.get('additions', 0),
                'deletions': file.get('deletions', 0),
                'changes': file.get('changes', 0),
                'patch': file.get('patch', ''),
                'previous_filename': file.get('previous_filename')
            })
        
        pr_data = {
            'id': str(pull_request.get('id')),
            'number': pull_request.get('number'),
            'title': pull_request.get('title', ''),
            'description': pull_request.get('body', ''),
            'repository': repository.get('full_name', ''),
            'branch': pull_request.get('head', {}).get('ref', ''),
            'base_branch': pull_request.get('base', {}).get('ref', ''),
            'author': pull_request.get('user', {}).get('login', ''),
            'author_email': None,  # GitHub webhook 不直接提供邮箱
            'state': pull_request.get('state', ''),
            'created_at': pull_request.get('created_at', ''),
            'updated_at': pull_request.get('updated_at', ''),
            'files': pr_files,
            'commits': pull_request.get('commits', 0),
            'url': pull_request.get('html_url', ''),
            'action': payload.get('action', '')
        }
        
        logger.info(f"解析 GitHub PR: {pr_data['repository']}#{pr_data['number']}")
        return pr_data
    
    @staticmethod
    def should_process(payload: Dict) -> bool:
        """判断是否应该处理该事件"""
        action = payload.get('action', '')
        # 处理 PR 创建、更新、重新打开
        return action in ['opened', 'synchronize', 'reopened', 'edited']


class GitLabWebhookHandler:
    """GitLab Webhook 处理器"""
    
    @staticmethod
    def verify_token(payload: bytes, token: str, secret: str) -> bool:
        """验证 GitLab Webhook Token"""
        if not token or not secret:
            return False
        return token == secret
    
    @staticmethod
    def parse_pr_payload(payload: Dict) -> Dict:
        """
        解析 GitLab MR Webhook Payload
        
        Args:
            payload: GitLab webhook payload
            
        Returns:
            标准化的 PR 数据字典
        """
        object_attributes = payload.get('object_attributes', {})
        project = payload.get('project', {})
        
        # 提取文件变更信息（GitLab 可能在不同字段中提供）
        changes = payload.get('changes', {})
        files = []
        
        # GitLab 的 changes 字段可能包含文件列表
        if 'files' in changes:
            for file in changes['files']:
                files.append({
                    'filename': file.get('new_path', file.get('old_path')),
                    'status': GitLabWebhookHandler._map_file_status(file.get('action')),
                    'additions': file.get('additions', 0),
                    'deletions': file.get('deletions', 0),
                    'changes': file.get('changes', 0),
                    'patch': file.get('diff', ''),
                    'previous_filename': file.get('old_path') if file.get('action') == 'renamed' else None
                })
        
        pr_data = {
            'id': str(object_attributes.get('id')),
            'number': object_attributes.get('iid'),
            'title': object_attributes.get('title', ''),
            'description': object_attributes.get('description', ''),
            'repository': project.get('path_with_namespace', ''),
            'branch': object_attributes.get('source_branch', ''),
            'base_branch': object_attributes.get('target_branch', ''),
            'author': object_attributes.get('author_id'),
            'author_email': None,
            'state': object_attributes.get('state', ''),
            'created_at': object_attributes.get('created_at', ''),
            'updated_at': object_attributes.get('updated_at', ''),
            'files': files,
            'commits': object_attributes.get('commits_count', 0),
            'url': object_attributes.get('url', ''),
            'action': object_attributes.get('action', '')
        }
        
        logger.info(f"解析 GitLab MR: {pr_data['repository']}#{pr_data['number']}")
        return pr_data
    
    @staticmethod
    def _map_file_status(gitlab_action: str) -> str:
        """映射 GitLab 文件操作到标准状态"""
        status_map = {
            'added': 'added',
            'removed': 'removed',
            'modified': 'modified',
            'renamed': 'renamed'
        }
        return status_map.get(gitlab_action, 'modified')
    
    @staticmethod
    def should_process(payload: Dict) -> bool:
        """判断是否应该处理该事件"""
        object_kind = payload.get('object_kind', '')
        if object_kind != 'merge_request':
            return False
        
        object_attributes = payload.get('object_attributes', {})
        action = object_attributes.get('action', '')
        
        # 处理 MR 创建、更新、重新打开
        return action in ['open', 'update', 'reopen']


class WebhookValidator:
    """Webhook 验证工具"""
    
    @staticmethod
    def validate_github_request(request_headers: Dict, payload: bytes, secret: str) -> bool:
        """验证 GitHub 请求"""
        signature = request_headers.get('X-Hub-Signature-256', '')
        return GitHubWebhookHandler.verify_signature(payload, signature, secret)
    
    @staticmethod
    def validate_gitlab_request(request_headers: Dict, secret: str) -> bool:
        """验证 GitLab 请求"""
        token = request_headers.get('X-Gitlab-Token', '')
        return token == secret
    
    @staticmethod
    def get_event_type(request_headers: Dict, platform: str) -> str:
        """获取事件类型"""
        if platform == 'github':
            return request_headers.get('X-GitHub-Event', '')
        elif platform == 'gitlab':
            return request_headers.get('X-Gitlab-Event', '')
        return ''


# 用于获取 PR 详细信息的 API 客户端
class GitHubAPIClient:
    """GitHub API 客户端"""
    
    def __init__(self, token: str):
        self.token = token
        self.base_url = "https://api.github.com"
        self.headers = {
            "Authorization": f"token {token}",
            "Accept": "application/vnd.github.v3+json"
        }
    
    async def get_pr_files(self, owner: str, repo: str, pr_number: int) -> List[Dict]:
        """获取 PR 的文件列表"""
        import aiohttp
        
        url = f"{self.base_url}/repos/{owner}/{repo}/pulls/{pr_number}/files"
        
        async with aiohttp.ClientSession() as session:
            async with session.get(url, headers=self.headers) as response:
                if response.status == 200:
                    return await response.json()
                else:
                    logger.error(f"获取 GitHub PR 文件失败: {response.status}")
                    return []
    
    async def post_pr_comment(self, owner: str, repo: str, pr_number: int, body: str) -> bool:
        """在 PR 下发表评论"""
        import aiohttp
        
        url = f"{self.base_url}/repos/{owner}/{repo}/issues/{pr_number}/comments"
        
        async with aiohttp.ClientSession() as session:
            async with session.post(
                url, 
                headers=self.headers, 
                json={"body": body}
            ) as response:
                success = response.status == 201
                if not success:
                    logger.error(f"发表评论失败: {response.status}")
                return success


class GitLabAPIClient:
    """GitLab API 客户端"""
    
    def __init__(self, token: str, base_url: str = "https://gitlab.com"):
        self.token = token
        self.base_url = base_url.rstrip('/')
        self.headers = {"PRIVATE-TOKEN": token}
    
    async def get_mr_changes(self, project_id: str, mr_iid: int) -> List[Dict]:
        """获取 MR 的变更列表"""
        import aiohttp
        
        url = f"{self.base_url}/api/v4/projects/{project_id}/merge_requests/{mr_iid}/changes"
        
        async with aiohttp.ClientSession() as session:
            async with session.get(url, headers=self.headers) as response:
                if response.status == 200:
                    data = await response.json()
                    return data.get('changes', [])
                else:
                    logger.error(f"获取 GitLab MR 变更失败: {response.status}")
                    return []
    
    async def post_mr_comment(self, project_id: str, mr_iid: int, body: str) -> bool:
        """在 MR 下发表评论"""
        import aiohttp
        
        url = f"{self.base_url}/api/v4/projects/{project_id}/merge_requests/{mr_iid}/notes"
        
        async with aiohttp.ClientSession() as session:
            async with session.post(
                url,
                headers=self.headers,
                json={"body": body}
            ) as response:
                success = response.status == 201
                if not success:
                    logger.error(f"发表评论失败: {response.status}")
                return success
