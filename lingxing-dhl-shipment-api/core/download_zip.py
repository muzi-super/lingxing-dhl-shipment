import base64
import io
import zipfile
from typing import List

from core.logger import get_logger

logger = get_logger(__name__)


async def create_zip(base64_files: List[str], file_names: List[str]) -> bytes | None:
    logger.info("开始创建zip文件")
    if not base64_files or not file_names or len(base64_files) != len(file_names):
        logger.error(f"创建zip文件失败，参数错误 | {base64_files, file_names}")
        return None
    bytes_ram = io.BytesIO()
    with zipfile.ZipFile(bytes_ram, "a") as zipf:
        for base64_file, file_name in zip(base64_files, file_names):
            file_bytes = base64.b64decode(base64_file)
            zipf.writestr(file_name, file_bytes)
            logger.info(f"已添加文件: {file_name}")
    # bytes_ram.seek(0)     # 将指针移至文件开头，以便读取，.getvalue()会将全部数据返回
    logger.info("zip文件创建完成")

    return bytes_ram.getvalue()
