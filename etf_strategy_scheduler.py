"""
ETF智策定时分析服务
支持盘前/盘后自动分析与通知
"""

import schedule
import threading
import time
from datetime import datetime

from etf_strategy_data import ETFStrategyDataFetcher
from etf_strategy_engine import ETFStrategyEngine
from notification_service import notification_service


class ETFStrategyScheduler:
    """ETF智策定时分析调度器"""

    def __init__(self):
        self.running = False
        self.thread = None
        self.pre_market_time = "08:45"
        self.post_market_time = "15:30"
        self.enabled = False
        self.last_run_time = None
        self.last_result = None
        self.last_notification_time = None
        self._analysis_lock = threading.Lock()
        print("[ETF智策定时] 调度器初始化完成")

    def start(self, pre_market_time: str = "08:45", post_market_time: str = "15:30"):
        if self.running:
            print("[ETF智策定时] 调度器已在运行中")
            return False

        self.pre_market_time = pre_market_time
        self.post_market_time = post_market_time
        self.enabled = True

        try:
            jobs_to_remove = [job for job in schedule.jobs if 'etf_strategy' in job.tags]
            for job in jobs_to_remove:
                schedule.cancel_job(job)
            print(f"[ETF智策定时] 清除了 {len(jobs_to_remove)} 个旧任务")
        except Exception as e:
            print(f"[ETF智策定时] 清除旧任务时出错: {e}")

        schedule.every().day.at(pre_market_time).do(self._run_analysis_safe, label='盘前').tag('etf_strategy')
        schedule.every().day.at(post_market_time).do(self._run_analysis_safe, label='盘后').tag('etf_strategy')
        print(f"[ETF智策定时] 添加新任务: 盘前 {pre_market_time} | 盘后 {post_market_time}")

        self.running = True
        self.thread = threading.Thread(target=self._schedule_loop, daemon=True)
        self.thread.start()

        print("[ETF智策定时] ✓ 定时任务已启动")
        return True

    def stop(self):
        if not self.running:
            print("[ETF智策定时] 调度器未运行")
            return False

        self.running = False
        self.enabled = False
        jobs_to_remove = [job for job in schedule.jobs if 'etf_strategy' in job.tags]
        for job in jobs_to_remove:
            schedule.cancel_job(job)
        print(f"[ETF智策定时] 清除了 {len(jobs_to_remove)} 个任务")
        print("[ETF智策定时] ✓ 定时任务已停止")
        return True

    def _schedule_loop(self):
        print("[ETF智策定时] 后台线程已启动")
        while self.running:
            try:
                schedule.run_pending()
                time.sleep(60)
            except Exception as e:
                print(f"[ETF智策定时] ✗ 调度循环出错: {e}")
                time.sleep(60)

    def _run_analysis_safe(self, label: str = "盘前"):
        if not self._analysis_lock.acquire(blocking=False):
            print("[ETF智策定时] ⚠️ 上一次分析还未完成，跳过本次执行")
            return
        try:
            self._run_analysis(label)
        finally:
            self._analysis_lock.release()

    def _run_analysis(self, label: str):
        print("\n" + "=" * 60)
        print(f"[ETF智策定时] 开始{label}分析 - {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        print("=" * 60)

        try:
            print("[ETF智策定时] [1/3] 获取ETF数据...")
            fetcher = ETFStrategyDataFetcher()
            data = fetcher.get_all_etf_data()

            if not data.get("success"):
                print("[ETF智策定时] ✗ 数据获取失败")
                self._send_error_notification("数据获取失败")
                return

            print("[ETF智策定时] ✓ 数据获取成功")

            print("[ETF智策定时] [2/3] AI智能体分析中...")
            engine = ETFStrategyEngine(model="deepseek-chat")
            result = engine.run_comprehensive_analysis(data)

            if not result.get("success"):
                print("[ETF智策定时] ✗ 分析失败")
                self._send_error_notification("AI分析失败")
                return

            print("[ETF智策定时] ✓ 分析完成")

            print("[ETF智策定时] [3/3] 发送通知...")
            self._send_analysis_notification(result, label)

            self.last_run_time = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
            self.last_result = result

            print("=" * 60)
            print("[ETF智策定时] ✓ 定时分析完成！")
            print("=" * 60 + "\n")

        except Exception as e:
            print(f"[ETF智策定时] ✗ 分析过程出错: {e}")
            self._send_error_notification(f"分析异常: {str(e)}")

    def _send_analysis_notification(self, result: dict, label: str):
        try:
            current_time = datetime.now()
            if self.last_notification_time:
                time_diff = (current_time - self.last_notification_time).total_seconds()
                if time_diff < 300:
                    print(f"[ETF智策定时] ⚠️ 距离上次通知仅{time_diff:.0f}秒，跳过重复发送")
                    return

            config = notification_service.config
            predictions = result.get("final_predictions", {})
            timestamp = result.get("timestamp", datetime.now().strftime('%Y-%m-%d %H:%M:%S'))

            sent_count = 0

            if config.get('webhook_enabled') and config.get('webhook_url'):
                webhook_success = self._send_webhook_direct(predictions, timestamp, label)
                if webhook_success:
                    sent_count += 1

            if config.get('email_enabled') and all([
                config.get('smtp_server'),
                config.get('email_from'),
                config.get('email_password'),
                config.get('email_to')
            ]):
                subject = f"ETF智策{label}分析报告 - {timestamp}"
                body = self._format_email_body(predictions, timestamp, label)
                email_success = self._send_email_direct(subject, body)
                if email_success:
                    sent_count += 1

            if sent_count > 0:
                self.last_notification_time = current_time

        except Exception as e:
            print(f"[ETF智策定时] 发送通知失败: {e}")

    def _send_error_notification(self, message: str):
        config = notification_service.config
        if config.get('email_enabled') and all([
            config.get('smtp_server'),
            config.get('email_from'),
            config.get('email_password'),
            config.get('email_to')
        ]):
            subject = "ETF智策分析失败通知"
            body = f"ETF智策定时分析失败: {message}"
            self._send_email_direct(subject, body)

    def _send_email_direct(self, subject: str, body: str) -> bool:
        return notification_service.send_email(subject, body)

    def _send_webhook_direct(self, predictions: dict, timestamp: str, label: str) -> bool:
        payload = {
            "title": f"ETF智策{label}报告",
            "timestamp": timestamp,
            "summary": predictions.get('prediction_text', '')
        }
        return notification_service.send_webhook(payload)

    def _format_email_body(self, predictions: dict, timestamp: str, label: str) -> str:
        return (
            f"ETF智策{label}分析报告\n"
            f"生成时间: {timestamp}\n\n"
            f"{predictions.get('prediction_text', '')}"
        )


etf_strategy_scheduler = ETFStrategyScheduler()
