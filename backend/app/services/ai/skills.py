from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class Skill:
    name: str
    keywords: tuple[str, ...]
    body: str


# 说明文本，不是可执行代码。命中关键词才拼进当轮指令，避免每次把全部说明塞进上下文。
SKILLS: tuple[Skill, ...] = (
    Skill(
        name="water",
        keywords=("喝水", "饮水", "毫升"),
        body=(
            "记录饮水时调用 log_water，单位是毫升。"
            "调用后只说已经准备好、等用户确认，不要说已经记下。"
        ),
    ),
    Skill(
        name="todo",
        keywords=("待办", "提醒", "记得"),
        body=(
            "新建待办调用 create_todo。先确认标题和日期，缺日期就用今天。"
            "调用后只说已经准备好、等用户确认。"
        ),
    ),
    Skill(
        name="history",
        keywords=("之前聊", "上次说", "上传过", "那张图", "聊天记录"),
        body=(
            "跨会话的内容用 search_chats 查对话、search_files 查上传过的文件。"
            "当前对话窗口里没有，不代表用户没说过。"
        ),
    ),
)


def extra_instructions(message: str) -> str:
    matched = [skill.body for skill in SKILLS if any(word in message for word in skill.keywords)]
    return "\n".join(matched[:2])
