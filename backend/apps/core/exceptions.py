import logging
import sys

from rest_framework.response import Response
from rest_framework.views import exception_handler

logger = logging.getLogger("apps.core")

MESSAGES = {
    40001: "参数错误",
    40301: "无权限",
    40401: "资源不存在",
    50001: "服务异常",
}


def _code_for_status(status_code):
    if status_code == 404:
        return 40401
    if status_code in (401, 403):
        return 40301
    if status_code >= 500:
        return 50001
    return 40001


def _stringify(detail):
    if detail is None:
        return ""
    if isinstance(detail, dict):
        parts = []
        for key, value in detail.items():
            text = _stringify(value)
            if not text:
                continue
            if key == "non_field_errors":
                parts.append(text)
            else:
                parts.append("%s: %s" % (key, text))
        return "；".join(parts)
    if isinstance(detail, (list, tuple)):
        return "；".join(text for text in (_stringify(item) for item in detail) if text)
    return str(detail)


def _jsonable(value):
    if isinstance(value, dict):
        return {str(key): _jsonable(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_jsonable(item) for item in value]
    if value is None or isinstance(value, (int, float, bool)):
        return value
    return str(value)


def custom_exception_handler(exc, context):
    response = exception_handler(exc, context)
    if response is None:
        exc_info = sys.exc_info()
        logger.error("服务异常: %s", exc, exc_info=exc_info if exc_info[0] else None)
        return Response({"code": 50001, "message": MESSAGES[50001], "data": None}, status=500)

    code = _code_for_status(response.status_code)
    data = None
    if code != 50001:
        payload = {}
        detail = _stringify(getattr(exc, "detail", None))
        if detail:
            payload["detail"] = detail
        if code == 40001:
            payload["errors"] = _jsonable(response.data)
        if payload:
            data = payload
    response.data = {"code": code, "message": MESSAGES[code], "data": data}
    return response
