from pathlib import Path

from agno.agent import Agent
from agno.db.sqlite import SqliteDb
from agno.skills import Skills

from helper.model_selector import get_model
from helper.skill_loader import LocalSkills

from .tools.document import llm_write_file
from .tools.http import http_request
from .tools.video_clips import manage_video_clips

# 初始化SQLite数据库
session_db = SqliteDb(
    db_file=str("samples/agent.db"),
    session_table="agent_sessions",
    memory_table="user_memories",
    learnings_table="agent_learnings",
)

SYSTEM_PROMPT = (Path(__file__).parent / "skills" / "SYSTEM.md").read_text(
    encoding="utf-8"
)


def new_agent() -> Agent:
    return Agent(
        instructions=SYSTEM_PROMPT,
        name="peanut-agent",
        model=get_model("peanut"),
        db=session_db,
        skills=Skills(
            loaders=[
                LocalSkills("agent/skills/basic"),
                LocalSkills("agent/skills/extends"),
            ]
        ),
        tools=[
            llm_write_file,
            http_request,
            manage_video_clips,
        ],
        # ========== History & Context Management ==========
        add_history_to_context=True,  # Add conversation history to context
        num_history_messages=20,  # Keep last 20 messages in context
        cache_session=True,  # Cache session for better performance
        # ========== Memory Management (Optional) ==========
        enable_user_memories=True,  # Enable user memory feature
        add_memories_to_context=True,  # Add user memories to context
        update_memory_on_run=True,  # Update memories after each run
        # ========== Learning Feature (Optional) ==========
        learning=True,  # Enable learning from interactions
        add_learnings_to_context=True,  # Add learnings to context
        markdown=True,
        retries=3,  # Retry failed tool calls up to 3 times
        # ========== Debug & Error Handling ==========
        debug_mode=True,  # Enable debug logging
    )
