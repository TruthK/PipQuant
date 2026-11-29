"""知乎市场情报插件。

一个独立的限界上下文：Python 负责抓取、时间窗、交接、Pi 调用和落盘；
Pi Skill 负责筛选、观点提取、查证、四节简报和自检。核心 PipQuant 包不导入本插件。
"""

from __future__ import annotations

__version__ = "0.1.0"
