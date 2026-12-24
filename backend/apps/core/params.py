import hmac
from datetime import datetime

from django.conf import settings
from rest_framework.exceptions import PermissionDenied, ValidationError

SERIES_WINS = {"bo1": 1, "bo3": 2, "bo5": 3}
TRUE_VALUES = {"1", "true", "yes", "y", "on"}
FALSE_VALUES = {"0", "false", "no", "n", "off"}


def parse_positive_int(value, name):
    if value is None or value == "":
        return None
    try:
        number = int(value)
    except (TypeError, ValueError):
        raise ValidationError({name: "%s 必须为整数" % name})
    if number < 1:
        raise ValidationError({name: "%s 必须大于 0" % name})
    return number


def parse_choice(value, name, choices):
    if value is None or value == "":
        return None
    if value not in choices:
        raise ValidationError({name: "%s 取值应为 %s" % (name, "、".join(choices))})
    return value


def parse_date(value, name):
    if value is None or value == "":
        return None
    try:
        return datetime.strptime(value, "%Y-%m-%d").date()
    except ValueError:
        raise ValidationError({name: "日期格式应为 YYYY-MM-DD"})


def parse_bool(value, name):
    if value is None or value == "":
        return False
    text = str(value).strip().lower()
    if text in TRUE_VALUES:
        return True
    if text in FALSE_VALUES:
        return False
    raise ValidationError({name: "%s 必须为布尔值" % name})


def parse_keyword(params):
    raw = params.get("keyword")
    if raw is None:
        raw = params.get("q")
    if raw is None:
        return None
    keyword = raw.strip()
    if keyword == "":
        return None
    if len(keyword) > 64:
        raise ValidationError({"keyword": "关键词过长"})
    return keyword


def assert_complete_score(series_format, score1, score2):
    need = SERIES_WINS.get(series_format)
    if need is None:
        raise ValidationError({"format": "未知赛制"})
    high = score1 if score1 >= score2 else score2
    low = score2 if score1 >= score2 else score1
    if score1 == score2 or high != need or low >= need:
        raise ValidationError(
            {"score1": "%s 赛果不完整，胜方需先到 %d 分且不能打平" % (series_format, need)}
        )


def ensure_review_admin(request):
    provided = request.headers.get("X-Admin-Token", "")
    expected = settings.REVIEW_ADMIN_TOKEN or ""
    if not provided or not expected or not hmac.compare_digest(str(provided), str(expected)):
        raise PermissionDenied("缺少或错误的管理凭证")
