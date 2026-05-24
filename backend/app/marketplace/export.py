"""
模板导入导出功能：支持模板的 JSON 导出、导入和分享链接生成
"""
import json
import uuid
from datetime import datetime
from typing import Optional, Dict, Any, List, Tuple

from app.marketplace.builtins import BUILTIN_AGENT_TEMPLATES, BUILTIN_WORKFLOW_TEMPLATES


EXPORT_VERSION = "1.0"
SHARE_CODE_LENGTH = 8


class TemplateExport:
    """导出的模板数据结构"""
    def __init__(
        self,
        version: str,
        template_type: str,
        name: str,
        exported_at: str,
        data: Dict[str, Any],
    ):
        self.version = version
        self.type = template_type
        self.name = name
        self.exported_at = exported_at
        self.data = data

    def to_dict(self) -> Dict[str, Any]:
        return {
            "version": self.version,
            "type": self.type,
            "name": self.name,
            "exported_at": self.exported_at,
            "data": self.data,
        }

    def to_json(self, indent: int = 2) -> str:
        return json.dumps(self.to_dict(), ensure_ascii=False, indent=indent)


class ImportResult:
    """导入结果"""
    def __init__(
        self,
        success: bool,
        message: str,
        template_id: Optional[str] = None,
        is_update: bool = False,
    ):
        self.success = success
        self.message = message
        self.template_id = template_id
        self.is_update = is_update

    def to_dict(self) -> Dict[str, Any]:
        return {
            "success": self.success,
            "message": self.message,
            "template_id": self.template_id,
            "is_update": self.is_update,
        }


class ShareLink:
    """分享链接"""
    def __init__(
        self,
        share_code: str,
        template_id: str,
        template_type: str,
        template_name: str,
        expires_at: Optional[str] = None,
    ):
        self.share_code = share_code
        self.template_id = template_id
        self.template_type = template_type
        self.template_name = template_name
        self.expires_at = expires_at

    def to_dict(self) -> Dict[str, Any]:
        result = {
            "share_code": self.share_code,
            "template_id": self.template_id,
            "template_type": self.template_type,
            "template_name": self.template_name,
        }
        if self.expires_at:
            result["expires_at"] = self.expires_at
        return result


def _generate_share_code() -> str:
    """生成短分享码"""
    import secrets
    import string
    alphabet = string.ascii_letters + string.digits
    return ''.join(secrets.choice(alphabet) for _ in range(SHARE_CODE_LENGTH))


def _collect_agent_template_data(template: Dict[str, Any]) -> Dict[str, Any]:
    """收集 Agent 模板数据用于导出"""
    return {
        "name": template["name"],
        "display_name": template.get("display_name", template["name"]),
        "description": template.get("description", ""),
        "version": template.get("version", "1.0.0"),
        "author": template.get("author", ""),
        "tags": template.get("tags", []),
        "agent_type": template["agent_type"],
        "model": template.get("model"),
        "system_prompt": template.get("system_prompt", ""),
        "skill_tags": template.get("skill_tags", []),
        "config_schema": template.get("config_schema"),
        "default_params": template.get("default_params"),
    }


def _collect_workflow_template_data(template: Dict[str, Any]) -> Dict[str, Any]:
    """收集工作流模板数据用于导出"""
    return {
        "name": template["name"],
        "display_name": template.get("display_name", template["name"]),
        "description": template.get("description", ""),
        "version": template.get("version", "1.0.0"),
        "author": template.get("author", ""),
        "tags": template.get("tags", []),
        "agents": template.get("agents", []),
        "execution_mode": template.get("execution_mode", "manual"),
        "pipeline_mode": template.get("pipeline_mode", "standard"),
        "parameters": template.get("parameters", []),
        "default_params": template.get("default_params", {}),
    }


def export_template_data(template_id: str, template_type: str) -> Optional[Dict[str, Any]]:
    """
    导出模板为字典数据（供数据库查询后使用）
    
    Args:
        template_id: 模板 ID
        template_type: "agent" 或 "workflow"
    
    Returns:
        导出的数据字典，如果没有找到返回 None
    """
    if template_type == "agent":
        for tpl in BUILTIN_AGENT_TEMPLATES:
            if tpl["name"] == template_id or tpl.get("display_name") == template_id:
                return _collect_agent_template_data(tpl)
    elif template_type == "workflow":
        for tpl in BUILTIN_WORKFLOW_TEMPLATES:
            if tpl["name"] == template_id or tpl.get("display_name") == template_id:
                return _collect_workflow_template_data(tpl)
    return None


def create_template_export(
    template_data: Dict[str, Any],
    template_type: str,
    name: str,
) -> TemplateExport:
    """
    从模板数据创建导出对象
    
    Args:
        template_data: 模板完整数据
        template_type: "agent" 或 "workflow"
        name: 模板名称
    
    Returns:
        TemplateExport 对象
    """
    exported_at = datetime.utcnow().isoformat()
    
    if template_type == "agent":
        data = _collect_agent_template_data(template_data)
    else:
        data = _collect_workflow_template_data(template_data)
    
    return TemplateExport(
        version=EXPORT_VERSION,
        template_type=template_type,
        name=name,
        exported_at=exported_at,
        data=data,
    )


def validate_import_json(export_json: str) -> Tuple[bool, Optional[Dict[str, Any]], str]:
    """
    验证导入 JSON 是否有效
    
    Returns:
        (是否有效, 解析后的数据, 错误消息)
    """
    try:
        data = json.loads(export_json)
    except json.JSONDecodeError as e:
        return False, None, f"JSON 解析失败: {str(e)}"
    
    if not isinstance(data, dict):
        return False, None, "根对象必须是字典"
    
    required_fields = ["version", "type", "name", "data"]
    for field in required_fields:
        if field not in data:
            return False, None, f"缺少必需字段: {field}"
    
    if data["type"] not in ("agent", "workflow"):
        return False, None, f"不支持的模板类型: {data['type']}，只支持 agent 或 workflow"
    
    if not isinstance(data.get("data"), dict):
        return False, None, "data 字段必须是对象"
    
    return True, data, ""


def prepare_import_data(
    validated_data: Dict[str, Any],
) -> Dict[str, Any]:
    """
    准备导入数据（清理和补全字段）
    
    Args:
        validated_data: 已验证的导入数据
    
    Returns:
        准备好的模板数据
    """
    data = validated_data["data"]
    template_type = validated_data["type"]
    
    result = {
        "name": data.get("name"),
        "display_name": data.get("display_name", data.get("name", "")),
        "description": data.get("description", ""),
        "version": data.get("version", "1.0.0"),
        "author": data.get("author", ""),
        "tags": data.get("tags", []),
        "is_builtin": False,
        "is_public": True,
    }
    
    if template_type == "agent":
        result.update({
            "agent_type": data.get("agent_type", "llm"),
            "model": data.get("model"),
            "system_prompt": data.get("system_prompt", ""),
            "skill_tags": data.get("skill_tags", []),
            "config_schema": data.get("config_schema"),
            "default_params": data.get("default_params"),
        })
    else:
        result.update({
            "agents": data.get("agents", []),
            "execution_mode": data.get("execution_mode", "manual"),
            "pipeline_mode": data.get("pipeline_mode", "standard"),
            "parameters": data.get("parameters", []),
            "default_params": data.get("default_params", {}),
        })
    
    return result


def generate_share_info(
    template_id: str,
    template_type: str,
    template_name: str,
    expires_hours: int = 168,
) -> ShareLink:
    """
    生成分享链接信息
    
    Args:
        template_id: 模板 ID
        template_type: "agent" 或 "workflow"
        template_name: 模板名称
        expires_hours: 过期时间（小时），默认 7 天
    
    Returns:
        ShareLink 对象
    """
    share_code = _generate_share_code()
    expires_at = None
    if expires_hours > 0:
        expires_at = (datetime.utcnow().timestamp() + expires_hours * 3600) * 1000
    
    return ShareLink(
        share_code=share_code,
        template_id=template_id,
        template_type=template_type,
        template_name=template_name,
        expires_at=expires_at,
    )
