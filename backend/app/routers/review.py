"""
代码审查路由

提供代码审查相关的 API 端点：
- POST /api/review/analyze - 执行代码审查
- POST /api/review/auto-fix - 自动修复问题
- GET /api/review/history/{session_id} - 获取审查历史
- GET /api/review/{review_id} - 获取审查详情
"""

import logging
from typing import List, Optional
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select, delete
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.database import get_db
from app.models.review import CodeReview, ReviewIssueEntity, ReviewFix
from app.schemas import ReviewAnalyzeRequest, ReviewAnalyzeResponse, ReviewHistoryResponse
from app.agents.review import (
    ReviewPipeline,
    AutoFixer,
    FullReviewResult,
    ReviewIssue,
    SeverityLevel,
)

logger = logging.getLogger("agenthub.review")
review_router = APIRouter()


# 全局审查流水线实例
_pipeline: Optional[ReviewPipeline] = None


def get_pipeline() -> ReviewPipeline:
    """获取审查流水线实例（单例）"""
    global _pipeline
    if _pipeline is None:
        _pipeline = ReviewPipeline()
    return _pipeline


@review_router.post("/analyze", response_model=ReviewAnalyzeResponse)
async def analyze_code(
    request: ReviewAnalyzeRequest,
    db: AsyncSession = Depends(get_db),
):
    """
    执行代码审查

    Args:
        request: 包含代码、语言、审查模式等参数
        db: 数据库会话

    Returns:
        审查结果
    """
    pipeline = get_pipeline()

    context = {
        "file_path": request.file_path or "",
        "session_id": request.session_id,
    }

    try:
        result = await pipeline.run_full_review(
            code=request.code,
            language=request.language,
            context=context,
            modes=request.modes if request.modes else None,
            parallel=True,
        )

        review_record = CodeReview(
            session_id=request.session_id,
            file_path=request.file_path or "",
            language=request.language,
            original_code=request.code,
            review_result_dict=result.to_dict(),
            scores_dict=result.calculate_scores(),
            modes_list=request.modes or ["security", "performance", "style", "coverage"],
            status="completed",
            execution_time_ms=result.total_execution_time_ms,
        )
        db.add(review_record)

        for result_item in result.results:
            for issue in result_item.issues:
                issue_entity = ReviewIssueEntity.from_review_issue(
                    review_id=review_record.id,
                    issue_dict=issue.to_dict(),
                )
                db.add(issue_entity)

        await db.commit()
        await db.refresh(review_record)

        return ReviewAnalyzeResponse(
            review_id=review_record.id,
            result=result.to_dict(),
            scores=result.calculate_scores(),
            summary=result.generate_summary(),
            execution_time_ms=result.total_execution_time_ms,
        )

    except Exception as e:
        logger.exception("审查失败: %s", str(e))
        raise HTTPException(status_code=500, detail=f"审查失败: {str(e)}")


@review_router.post("/auto-fix")
async def auto_fix_issues(
    review_id: str,
    issue_ids: List[str],
    db: AsyncSession = Depends(get_db),
):
    """
    自动修复指定的问题

    Args:
        review_id: 审查记录 ID
        issue_ids: 要修复的问题 ID 列表
        db: 数据库会话

    Returns:
        修复结果
    """
    result = await db.execute(
        select(CodeReview).where(CodeReview.id == review_id)
    )
    review_record = result.scalar_one_or_none()

    if review_record is None:
        raise HTTPException(status_code=404, detail="审查记录不存在")

    result_data = review_record.review_result_dict
    original_code = review_record.original_code

    all_issues = []
    for results_key in ["results"]:
        if results_key in result_data:
            for reviewer_result in result_data[results_key]:
                for issue in reviewer_result.get("issues", []):
                    all_issues.append(issue)

    issues_to_fix = [
        ReviewIssue.from_dict(issue)
        for issue in all_issues
        if issue.get("id") in issue_ids and issue.get("auto_fixable", False)
    ]

    if not issues_to_fix:
        return {
            "success": False,
            "message": "没有可自动修复的问题",
            "fixed_count": 0,
        }

    fixer = AutoFixer()
    fix_result = await fixer.fix_issues(
        original_code=original_code,
        issues=issues_to_fix,
        language=review_record.language,
    )

    for issue_id in issue_ids:
        fix_record = ReviewFix(
            review_id=review_id,
            issue_id=issue_id if issue_id in [i.id for i in issues_to_fix] else None,
            original_code=original_code,
            fixed_code=fix_result.fixed_code if issue_id in fix_result.fixed_issues else "",
            model_used=fix_result.model_used,
            status="completed" if issue_id in fix_result.fixed_issues else "failed",
            applied=False,
        )
        db.add(fix_record)

        issue_result = await db.execute(
            select(ReviewIssueEntity)
            .where(ReviewIssueEntity.review_id == review_id)
            .where(ReviewIssueEntity.external_id == issue_id)
        )
        issue_entity = issue_result.scalar_one_or_none()
        if issue_entity and issue_id in fix_result.fixed_issues:
            issue_entity.auto_fixed = True
            issue_entity.fixed_code = fix_result.fixed_code
            issue_entity.fixed_at = datetime.now(timezone.utc)

    await db.commit()

    return {
        "success": fix_result.success,
        "original_code": original_code,
        "fixed_code": fix_result.fixed_code,
        "fixed_count": len(fix_result.fixed_issues),
        "failed_count": len(fix_result.failed_issues),
        "model_used": fix_result.model_used,
        "message": f"成功修复 {len(fix_result.fixed_issues)} 个问题" if fix_result.success else "修复失败",
    }


@review_router.get("/history/{session_id}", response_model=List[ReviewHistoryResponse])
async def get_review_history(
    session_id: str,
    limit: int = 20,
    db: AsyncSession = Depends(get_db),
):
    """
    获取会话的审查历史

    Args:
        session_id: 会话 ID
        limit: 返回记录数量限制
        db: 数据库会话

    Returns:
        审查历史列表
    """
    result = await db.execute(
        select(CodeReview)
        .where(CodeReview.session_id == session_id)
        .order_by(CodeReview.created_at.desc())
        .limit(limit)
    )
    reviews = result.scalars().all()

    return [
        ReviewHistoryResponse(
            id=r.id,
            session_id=r.session_id,
            file_path=r.file_path,
            language=r.language,
            scores=r.scores_dict,
            modes=r.modes_list,
            status=r.status,
            execution_time_ms=r.execution_time_ms,
            created_at=r.created_at.isoformat() if r.created_at else None,
            issue_count=len(r.issues) if hasattr(r, 'issues') else 0,
        )
        for r in reviews
    ]


@review_router.get("/{review_id}")
async def get_review_detail(
    review_id: str,
    db: AsyncSession = Depends(get_db),
):
    """
    获取审查详情

    Args:
        review_id: 审查记录 ID
        db: 数据库会话

    Returns:
        审查详细信息
    """
    result = await db.execute(
        select(CodeReview)
        .options(selectinload(CodeReview.issues))
        .where(CodeReview.id == review_id)
    )
    review_record = result.scalar_one_or_none()

    if review_record is None:
        raise HTTPException(status_code=404, detail="审查记录不存在")

    return {
        "id": review_record.id,
        "session_id": review_record.session_id,
        "file_path": review_record.file_path,
        "language": review_record.language,
        "original_code": review_record.original_code,
        "review_result": review_record.review_result_dict,
        "scores": review_record.scores_dict,
        "modes": review_record.modes_list,
        "status": review_record.status,
        "execution_time_ms": review_record.execution_time_ms,
        "created_at": review_record.created_at.isoformat() if review_record.created_at else None,
        "updated_at": review_record.updated_at.isoformat() if review_record.updated_at else None,
        "issues": [issue.to_dict() for issue in review_record.issues],
    }


@review_router.delete("/{review_id}")
async def delete_review(
    review_id: str,
    db: AsyncSession = Depends(get_db),
):
    """
    删除审查记录

    Args:
        review_id: 审查记录 ID
        db: 数据库会话
    """
    result = await db.execute(
        delete(ReviewFix).where(ReviewFix.review_id == review_id)
    )
    result = await db.execute(
        delete(ReviewIssueEntity).where(ReviewIssueEntity.review_id == review_id)
    )
    result = await db.execute(
        delete(CodeReview).where(CodeReview.id == review_id)
    )
    await db.commit()

    return {"message": "删除成功"}


@review_router.post("/quick-check")
async def quick_security_check(
    code: str,
    language: str = "python",
    file_path: Optional[str] = None,
    db: AsyncSession = Depends(get_db),
):
    """
    快速安全审查（仅安全 + 性能）

    Args:
        code: 待审查的代码
        language: 编程语言
        file_path: 文件路径（可选）
        db: 数据库会话

    Returns:
        审查结果
    """
    pipeline = get_pipeline()

    context = {"file_path": file_path or ""}

    try:
        result = await pipeline.run_critical_only(
            code=code,
            language=language,
            context=context,
        )

        return {
            "success": True,
            "result": result.to_dict(),
            "scores": result.calculate_scores(),
            "summary": result.generate_summary(),
            "execution_time_ms": result.total_execution_time_ms,
        }

    except Exception as e:
        logger.exception("快速审查失败: %s", str(e))
        return {
            "success": False,
            "error": str(e),
        }


@review_router.get("/stats/overview")
async def get_review_stats(
    session_id: Optional[str] = None,
    db: AsyncSession = Depends(get_db),
):
    """
    获取审查统计信息

    Args:
        session_id: 可选的会话 ID 过滤
        db: 数据库会话

    Returns:
        统计信息
    """
    query = select(CodeReview)
    if session_id:
        query = query.where(CodeReview.session_id == session_id)

    result = await db.execute(query)
    reviews = result.scalars().all()

    total_reviews = len(reviews)
    total_issues = 0
    category_stats = {}
    severity_stats = {1: 0, 2: 0, 3: 0, 4: 0, 5: 0}

    for review in reviews:
        result_data = review.review_result_dict
        for results_key in ["results"]:
            if results_key in result_data:
                for reviewer_result in result_data[results_key]:
                    for issue in reviewer_result.get("issues", []):
                        total_issues += 1
                        category = issue.get("category", "unknown")
                        category_stats[category] = category_stats.get(category, 0) + 1
                        severity = issue.get("severity", 5)
                        severity_stats[severity] = severity_stats.get(severity, 0) + 1

    return {
        "total_reviews": total_reviews,
        "total_issues": total_issues,
        "avg_issues_per_review": total_issues / max(1, total_reviews),
        "category_stats": category_stats,
        "severity_stats": severity_stats,
    }
