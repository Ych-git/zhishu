"""通用分页工具"""

from math import ceil


def paginate(page: int, size: int):
    """计算 offset 和 limit"""
    page = max(1, page)
    size = min(max(1, size), 100)  # 上限 100 条/页
    offset = (page - 1) * size
    return offset, size, page, size


def page_info(total: int, page: int, size: int) -> dict:
    return {
        "total": total,
        "page": page,
        "size": size,
        "pages": ceil(total / size) if total > 0 else 0,
    }
