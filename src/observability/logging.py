import logging
import re

EMAIL_RE = re.compile(r"([^@\s]{2})[^@\s]*(@[^@\s]+)")


def mask_pii(value: str) -> str:
    """脱敏日志文本中的邮箱地址，避免记录完整 PII。"""
    # 关键点：只保留邮箱前两位和域名，便于排查同时降低隐私风险。
    return EMAIL_RE.sub(r"\1***\2", value)


def get_logger(name: str) -> logging.Logger:
    """获取项目 logger，并设置基础日志级别。"""
    # 关键点：集中初始化日志配置，后续可替换为结构化日志实现。
    logging.basicConfig(level=logging.INFO)
    return logging.getLogger(name)
