"""平台库表模型（库 agentdock，与商城 hm-* 分离——spec 纪律）。

messages.role 三值语义：user/assistant 进模型上下文回放；tool 只存明细
（会话详情页 + P7 评测数据源），不回放进上下文——助手文本已含工具结果
摘要，全量回放纯烧 token（P1 决策①的子设计）。
"""
from datetime import datetime

from sqlalchemy import (JSON, BigInteger, DateTime, Integer, String, Text,
                        func)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    pass


class SessionRow(Base):
    __tablename__ = "sessions"

    id: Mapped[str] = mapped_column(String(36), primary_key=True)  # uuid4.hex
    agent: Mapped[str] = mapped_column(String(64), index=True)
    title: Mapped[str] = mapped_column(String(128), default="")
    # P4 鉴权预留：会话归属的调用方身份，P1 匿名阶段为 NULL
    client_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    # 时间戳由数据库生成（server_default）：绕过 ORM 的裸 INSERT 也有值
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), onupdate=func.now())


class MessageRow(Base):
    __tablename__ = "messages"

    # MySQL 用 BIGINT；sqlite 自增只认 INTEGER——with_variant 按 dialect 切换
    id: Mapped[int] = mapped_column(
        BigInteger().with_variant(Integer, "sqlite"),
        primary_key=True, autoincrement=True)
    session_id: Mapped[str] = mapped_column(String(36), index=True)
    role: Mapped[str] = mapped_column(String(16))  # user / assistant / tool
    content: Mapped[str] = mapped_column(Text, default="")
    tool_name: Mapped[str | None] = mapped_column(String(64), nullable=True)
    tool_args: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
