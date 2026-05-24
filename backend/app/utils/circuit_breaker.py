"""
简单的熔断器实现，用于在 Agent 连续失败时暂时跳过。

状态机: CLOSED (正常) -> OPEN (熔断) -> HALF_OPEN (试探)
"""
import time
import logging
from typing import Dict, Optional

logger = logging.getLogger("agenthub.circuit_breaker")


class CircuitBreaker:
    """
    简单的熔断器。

    - 连续失败达到 threshold 次后，进入 OPEN 状态
    - OPEN 状态持续 recovery_timeout 秒后，进入 HALF_OPEN
    - HALF_OPEN 状态下允许一次请求，成功则 CLOSED，失败则重新 OPEN
    """

    CLOSED = "closed"
    OPEN = "open"
    HALF_OPEN = "half_open"

    def __init__(
        self,
        failure_threshold: int = 3,
        recovery_timeout: float = 60.0,
    ):
        self.failure_threshold = failure_threshold
        self.recovery_timeout = recovery_timeout
        self._states: Dict[str, dict] = {}

    def _get_state(self, key: str) -> dict:
        if key not in self._states:
            self._states[key] = {
                "state": self.CLOSED,
                "failure_count": 0,
                "last_failure_time": 0,
            }
        return self._states[key]

    def is_available(self, key: str) -> bool:
        """检查某个 key（如 agent_type）是否可用"""
        s = self._get_state(key)

        if s["state"] == self.CLOSED:
            return True

        if s["state"] == self.OPEN:
            # 检查是否已过恢复时间
            if time.time() - s["last_failure_time"] >= self.recovery_timeout:
                s["state"] = self.HALF_OPEN
                logger.info("[CircuitBreaker] %s -> HALF_OPEN (恢复试探)", key)
                return True
            return False

        # HALF_OPEN: 允许一次试探
        return True

    def record_success(self, key: str):
        """记录成功，重置熔断器"""
        s = self._get_state(key)
        if s["state"] != self.CLOSED:
            logger.info("[CircuitBreaker] %s -> CLOSED (恢复成功)", key)
        s["state"] = self.CLOSED
        s["failure_count"] = 0

    def record_failure(self, key: str):
        """记录失败，可能触发熔断"""
        s = self._get_state(key)
        s["failure_count"] += 1
        s["last_failure_time"] = time.time()

        if s["state"] == self.HALF_OPEN:
            # 试探失败，重新熔断
            s["state"] = self.OPEN
            logger.warning("[CircuitBreaker] %s -> OPEN (试探失败，重新熔断)", key)
        elif s["failure_count"] >= self.failure_threshold:
            s["state"] = self.OPEN
            logger.warning("[CircuitBreaker] %s -> OPEN (连续失败 %d 次，熔断 %ds)",
                           key, s["failure_count"], self.recovery_timeout)

    def get_status(self) -> Dict[str, dict]:
        """获取所有 key 的熔断状态"""
        return {
            k: {
                "state": v["state"],
                "failure_count": v["failure_count"],
                "remaining_seconds": max(0, self.recovery_timeout - (time.time() - v["last_failure_time"]))
                if v["state"] == self.OPEN else 0,
            }
            for k, v in self._states.items()
        }


# 全局实例
agent_circuit_breaker = CircuitBreaker(failure_threshold=3, recovery_timeout=60.0)
