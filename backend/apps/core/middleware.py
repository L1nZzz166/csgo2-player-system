# -*- coding: utf-8 -*-
import logging

from apps.core.match_state import sync_match_states

logger = logging.getLogger(__name__)


class MatchStateSyncMiddleware:
    """接口请求前推进比赛状态（未开始 → 进行中 → 已结束），避免状态停留在数据生成时刻。"""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if request.path.startswith("/api/"):
            try:
                sync_match_states()
            except Exception:  # pragma: no cover - 状态同步失败不应影响主流程
                logger.exception("sync_match_states failed")
        return self.get_response(request)
