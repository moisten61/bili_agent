"""Skills 管理 API 路由"""

from pathlib import Path
from typing import Optional

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

# Skills 目录路径
SKILLS_DIR = Path(__file__).parent.parent / "agent" / "skills"

# 创建 Skills 路由器
router = APIRouter(prefix="/api/skills", tags=["skills"])


def get_directory_tree(path: Path, base_path: Path = None) -> dict:
    """递归获取目录树结构"""
    if base_path is None:
        base_path = path

    result = {
        "name": path.name,
        "path": str(path.relative_to(base_path.parent)),
        "type": "directory" if path.is_dir() else "file",
    }

    if path.is_dir():
        children = []
        for item in sorted(path.iterdir()):
            # 跳过 __pycache__ 等隐藏目录
            if item.name.startswith("__") or item.name.startswith("."):
                continue
            children.append(get_directory_tree(item, base_path))
        result["children"] = children

    return result


@router.get("")
async def get_skills_tree():
    """获取 skills 目录树结构"""
    try:
        if not SKILLS_DIR.exists():
            raise HTTPException(status_code=404, detail="Skills directory not found")

        tree = get_directory_tree(SKILLS_DIR)
        return {"success": True, "data": tree}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/file")
async def get_skill_file(path: str):
    """获取指定文件内容"""
    try:
        # 安全检查：确保路径在 skills 目录内
        file_path = SKILLS_DIR.parent / path
        if not file_path.exists():
            raise HTTPException(status_code=404, detail=f"File not found: {path}")

        # 确保路径在 skills 目录内（防止目录遍历攻击）
        try:
            file_path.resolve().relative_to(SKILLS_DIR.resolve())
        except ValueError:
            raise HTTPException(status_code=403, detail="Access denied")

        if file_path.is_dir():
            raise HTTPException(status_code=400, detail="Cannot read directory as file")

        content = file_path.read_text(encoding="utf-8")
        return {
            "success": True,
            "path": path,
            "name": file_path.name,
            "content": content,
        }
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


class SaveFileRequest(BaseModel):
    path: str
    content: str


@router.post("/file")
async def save_skill_file(request: SaveFileRequest):
    """保存文件内容"""
    try:
        file_path = SKILLS_DIR.parent / request.path

        # 确保路径在 skills 目录内
        try:
            file_path.resolve().relative_to(SKILLS_DIR.resolve())
        except ValueError:
            raise HTTPException(status_code=403, detail="Access denied")

        if not file_path.parent.exists():
            file_path.parent.mkdir(parents=True, exist_ok=True)

        file_path.write_text(request.content, encoding="utf-8")
        return {
            "success": True,
            "message": "File saved successfully",
            "path": request.path,
        }
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


class RenameRequest(BaseModel):
    old_path: str
    new_name: str


@router.post("/rename")
async def rename_skill_item(request: RenameRequest):
    """重命名文件或文件夹"""
    try:
        old_path = SKILLS_DIR.parent / request.old_path

        if not old_path.exists():
            raise HTTPException(
                status_code=404, detail=f"Path not found: {request.old_path}"
            )

        # 确保路径在 skills 目录内
        try:
            old_path.resolve().relative_to(SKILLS_DIR.resolve())
        except ValueError:
            raise HTTPException(status_code=403, detail="Access denied")

        new_path = old_path.parent / request.new_name

        if new_path.exists():
            raise HTTPException(
                status_code=400, detail=f"Target already exists: {request.new_name}"
            )

        old_path.rename(new_path)

        return {
            "success": True,
            "message": "Renamed successfully",
            "old_path": request.old_path,
            "new_path": str(new_path.relative_to(SKILLS_DIR.parent)),
        }
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


class CreateItemRequest(BaseModel):
    path: str
    type: str  # "file" or "directory"
    content: Optional[str] = ""


@router.post("/create")
async def create_skill_item(request: CreateItemRequest):
    """创建新文件或文件夹"""
    try:
        new_path = SKILLS_DIR.parent / request.path

        # 确保路径在 skills 目录内
        try:
            new_path.resolve().relative_to(SKILLS_DIR.resolve())
        except ValueError:
            raise HTTPException(status_code=403, detail="Access denied")

        if new_path.exists():
            raise HTTPException(
                status_code=400, detail=f"Path already exists: {request.path}"
            )

        if request.type == "directory":
            new_path.mkdir(parents=True, exist_ok=True)
        else:
            new_path.parent.mkdir(parents=True, exist_ok=True)
            new_path.write_text(request.content or "", encoding="utf-8")

        return {
            "success": True,
            "message": f"{'Directory' if request.type == 'directory' else 'File'} created successfully",
            "path": request.path,
        }
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


class DeleteRequest(BaseModel):
    path: str


@router.post("/delete")
async def delete_skill_item(request: DeleteRequest):
    """删除文件或文件夹"""
    try:
        target_path = SKILLS_DIR.parent / request.path

        if not target_path.exists():
            raise HTTPException(
                status_code=404, detail=f"Path not found: {request.path}"
            )

        # 确保路径在 skills 目录内
        try:
            target_path.resolve().relative_to(SKILLS_DIR.resolve())
        except ValueError:
            raise HTTPException(status_code=403, detail="Access denied")

        import shutil

        if target_path.is_dir():
            shutil.rmtree(target_path)
        else:
            target_path.unlink()

        return {
            "success": True,
            "message": "Deleted successfully",
            "path": request.path,
        }
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/restart")
async def restart_agent():
    """重启 agent 服务"""
    import os

    try:
        # 获取当前进程的 PID
        pid = os.getpid()

        # 使用 touch 触发 uvicorn 的 --reload 机制
        # 或者直接发送 HUP 信号让 gunicorn 重载
        main_file = Path(__file__).parent.parent / "main.py"
        main_file.touch()

        return {"success": True, "message": "Agent restart triggered", "pid": pid}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
