from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.cron import CronTrigger
from typing import Callable, Optional, Tuple, Dict

from core.worker_loop import worker_loop


class CronScheduler:
    """基于 APScheduler 的 cron 调度器。零业务耦合，直接丢进项目。

    target 是 async def（协程）。触发时把协程 submit 到常驻 worker loop 执行，
    保证任务引擎 worker_db 始终在同一个 loop 里使用，不跨 loop。
    """

    def __init__(self, timezone: str = "Asia/Shanghai"):
        # 默认中国时区；不指定 APScheduler 会用 UTC，时间会差 8 小时
        self._sched = BackgroundScheduler(timezone=timezone)

    def _wrap(self, target: Callable, args, kwargs):
        """把 async 任务包装成调度器能直接调用的同步函数：
        触发时 submit 协程到常驻 loop，并阻塞等结果（异常会在此冒出，进调度器日志）。"""

        def _job():
            coro = target(*args, **kwargs)
            future = worker_loop.submit(coro)
            future.result()  # 阻塞等待协程跑完；异常向上抛

        return _job

    def add(self, expr: str, target: Callable, *args,
            job_id: Optional[str] = None, **kwargs):
        """按 5 段 cron 表达式注册任务。
        expr 例: "0 9 * * *" = 每天 9:00
        """
        trigger = CronTrigger.from_crontab(expr)
        return self._sched.add_job(
            self._wrap(target, args, kwargs), trigger, id=job_id,
            max_instances=1,  # 同任务不重叠
            coalesce=True,  # 错过多次只补一次
            misfire_grace_time=300,  # 错过 5 分钟内仍补执行
        )

    def add_kw(self, target: Callable, *, minute="*", hour="*", day="*",
               month="*", day_of_week="*", job_id: Optional[str] = None,
               args: Tuple = (), kwargs: Optional[Dict] = None):
        """关键字形式，可读性更好，等效于 cron 表达式。
        例: add_kw(sync, hour=9, minute=0) == add("0 9 * * *", sync)
        """
        trigger = CronTrigger(minute=minute, hour=hour, day=day,
                              month=month, day_of_week=day_of_week)
        return self._sched.add_job(
            self._wrap(target, args, kwargs or {}), trigger, id=job_id,
            max_instances=1, coalesce=True, misfire_grace_time=300,
        )

    def start(self):
        # 幂等启动：已在跑就不重复 start
        if not self._sched.running:
            self._sched.start()

    def shutdown(self, wait: bool = True):
        # 幂等关闭：wait=True 等正在跑的任务结束
        if self._sched.running:
            self._sched.shutdown(wait=wait)

    @property
    def running(self) -> bool:
        # 只读暴露运行状态
        return self._sched.running
