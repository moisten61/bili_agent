"""文件服务模块，用于处理文件上传到 BOSS (S3)"""

from storage import boss


def upload_plan_document(session_id: str, plan_content: str) -> str:
    """
    上传计划文档到 BOSS (S3)

    Args:
        plan_content: 计划文档内容

    Returns:
        上传后的文档 URL

    Raises:
        Exception: 上传失败时抛出异常
    """
    # 生成唯一的文件 ID 和 key
    file_key = f"peanut-cut/plans/{session_id}.md"

    # 将文档内容转换为字节并上传
    plan_bytes = plan_content.encode("utf-8")
    boss.put_object(file_key, plan_bytes)

    # 生成并返回资源 URL
    return boss.gen_resource_url(file_key)
