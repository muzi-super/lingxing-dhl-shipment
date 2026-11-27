import logging
import sys
from core.config import settings
from logging.handlers import TimedRotatingFileHandler
from pathlib import Path


class Logger:
    """
    日志类
    """
    LOG_DIR = Path(settings.LOG_DIR)
    LOG_PATH = LOG_DIR / settings.LOG_FILE
    _configured = False

    def __init__(self, name: str = __name__):
        self.logger = logging.getLogger(name)
        self._setup()

    @staticmethod
    def _setup():
        """
        配置日志
        """
        # 全局只配置一次 root，子 logger 通过 propagate 复用，避免 handler 叠加
        if Logger._configured:
            return
        Logger._configured = True

        root = logging.getLogger()
        root.setLevel(settings.LOG_LEVEL)
        root.handlers.clear()

        formatter = logging.Formatter(settings.LOG_FORMAT, datefmt=settings.LOG_DATE_FORMAT)

        console_handler = logging.StreamHandler(sys.stdout)
        console_handler.setFormatter(formatter)
        console_handler.setLevel(settings.LOG_LEVEL)
        root.addHandler(console_handler)

        Logger.LOG_DIR.mkdir(parents=True, exist_ok=True)
        file_handler = TimedRotatingFileHandler(
            filename=Logger.LOG_PATH,
            when=settings.LOG_WHEN,
            backupCount=settings.LOG_BACKUP_COUNT,
            encoding=settings.LOG_ENCODING,
        )
        file_handler.suffix = "%Y-%m-%d"
        file_handler.setFormatter(formatter)
        file_handler.setLevel(settings.LOG_LEVEL)
        root.addHandler(file_handler)


# 模块导入时执行一次，完成 root logger 的全局配置
Logger(__name__)


def get_logger(name: str = __name__) -> logging.Logger:
    """
    用法：
        from core.logger import get_logger
        logger = get_logger(__name__)
    """
    return logging.getLogger(name)
