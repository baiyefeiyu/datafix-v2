"""
GPU 实时进度监控模块
支持实时进度、GPU 负载、动态预计时间
"""
import torch
import time
from datetime import timedelta


class ProgressTracker:
    """进度追踪器 - 支持动态预计时间"""

    def __init__(self, total_steps):
        self.total_steps = total_steps
        self.current_step = 0
        self.start_time = None
        self.step_times = []
        self.window_size = 10  # 滑动窗口大小

    def start(self):
        """开始追踪"""
        self.start_time = time.time()
        self.current_step = 0
        self.step_times = []

    def update(self, steps=1):
        """更新进度"""
        self.current_step += steps
        current_time = time.time()

        # 记录每步耗时
        if len(self.step_times) >= self.window_size:
            self.step_times.pop(0)

        if self.start_time and len(self.step_times) > 0:
            elapsed = current_time - self.start_time
            avg_step_time = elapsed / self.current_step if self.current_step > 0 else 0
            self.step_times.append(avg_step_time)

    def get_progress(self):
        """获取进度百分比"""
        if self.total_steps == 0:
            return 100.0
        return min(100.0, (self.current_step / self.total_steps) * 100)

    def get_elapsed_time(self):
        """获取已用时间"""
        if not self.start_time:
            return 0
        return time.time() - self.start_time

    def get_remaining_time(self):
        """获取预计剩余时间"""
        if not self.start_time or self.current_step == 0:
            return 0

        elapsed = time.time() - self.start_time
        avg_time_per_step = elapsed / self.current_step
        remaining_steps = self.total_steps - self.current_step
        return avg_time_per_step * remaining_steps

    def get_eta(self):
        """获取预计完成时间"""
        remaining = self.get_remaining_time()
        eta_time = time.time() + remaining
        return time.strftime("%H:%M:%S", time.localtime(eta_time))

    def get_status_dict(self):
        """获取状态字典"""
        elapsed = self.get_elapsed_time()
        remaining = self.get_remaining_time()

        return {
            'progress': self.get_progress(),
            'current': self.current_step,
            'total': self.total_steps,
            'elapsed': elapsed,
            'remaining': remaining,
            'eta': self.get_eta(),
            'items_per_second': self.current_step / elapsed if elapsed > 0 else 0
        }


def get_gpu_load():
    """获取 GPU 负载信息"""
    if not torch.cuda.is_available():
        return {
            'name': 'N/A',
            'utilization': 0,
            'memory_used': 0,
            'memory_total': 0,
            'temperature': 0,
            'power': 0
        }

    try:
        # 获取 GPU 使用率
        torch.cuda.synchronize()

        # 显存使用
        memory_used = torch.cuda.memory_allocated(0) / 1024**3
        memory_reserved = torch.cuda.memory_reserved(0) / 1024**3
        memory_total = torch.cuda.get_device_properties(0).total_memory / 1024**3

        # 估算利用率（基于显存使用和活跃计算）
        utilization = (memory_used / memory_total) * 100

        return {
            'name': torch.cuda.get_device_name(0),
            'utilization': utilization,
            'memory_used': memory_used,
            'memory_reserved': memory_reserved,
            'memory_total': memory_total,
            'temperature': 'N/A',  # 需要 nvidia-ml-py
            'power': 'N/A'
        }
    except Exception as e:
        return {
            'name': 'Error',
            'utilization': 0,
            'memory_used': 0,
            'memory_total': 0,
            'error': str(e)
        }


def format_time(seconds):
    """格式化时间为可读字符串"""
    if seconds < 60:
        return f"{int(seconds)}秒"
    elif seconds < 3600:
        minutes = int(seconds // 60)
        secs = int(seconds % 60)
        return f"{minutes}分{secs}秒"
    else:
        hours = int(seconds // 3600)
        minutes = int((seconds % 3600) // 60)
        return f"{hours}小时{minutes}分"
