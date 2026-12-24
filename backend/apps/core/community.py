# -*- coding: utf-8 -*-
"""社区：帖子 / 评论 / 点赞全部落库（跨设备、跨浏览器同步）。

历史背景：v1.8.0 ~ v1.20.0 社区数据只存在浏览器 localStorage，换设备或清缓存后
别人发出的帖子与留言都看不到。v1.21.0 起改为 Django 数据库存储：
- 首次访问 / 初始化（seed_data 或 seed_data --community-only）写入 6 条官方种子帖；
- 前端用随机生成的设备标识 client_id 标记「我的帖子 / 我的评论 / 已点赞」，无需登录；
- 列表按发布时间倒序返回，热榜由前端按 likeCount 排序。
"""
import json
import math
import re
from datetime import timedelta

from django.db import transaction
from django.db.models import Count
from django.utils import timezone
from rest_framework.exceptions import NotFound, ValidationError

from apps.core.models import CommunityComment, CommunityLike, CommunityPost, Transfer

CATEGORIES = ("赛事", "数据", "地图", "转会", "闲聊")
CLIENT_ID_PATTERN = re.compile(r"^[A-Za-z0-9_-]{1,64}$")
DEFAULT_LEVEL = "社区新锐"

SEED_POSTS = [
    {
        "key": "seed-1",
        "author": "赛事观察员",
        "level": "认证创作者",
        "category": "赛事",
        "title": "BLAST 总决赛进入白热化：NaVi 与 Astralis 谁能笑到最后？",
        "content": "阿布扎比现场气氛已经拉满。NaVi 的默认道具和残局处理更稳，Astralis 则靠中期转点咬住比分。三张图的 BP 基本决定了走势，你更看好哪一边？",
        "minutes": 18,
        "likes": 128,
        "comments": [
            ("夜猫子", "NaVi 最近残局太稳了，投 NaVi 一票。"),
            ("小镇狙神", "看地图吧，拿到 Nuke 的话 Astralis 也有机会。"),
        ],
        "attachment": {
            "type": "match",
            "id": 356,
            "title": "NaVi vs Astralis · BO3",
            "sub": "BLAST Premier 总决赛 2026 · 进行中",
        },
    },
    {
        "key": "seed-2",
        "author": "数据帝",
        "level": "数据党",
        "category": "数据",
        "title": "Vitality 1960 分领跑积分榜，ZywOo 53 次 MVP 是什么概念？",
        "content": "把本赛季榜单拉出来看，Vitality 的积分优势已经比较明显；ZywOo 个人 Rating 1.38、53 次 MVP，稳定得有点夸张。大家觉得这支 Vitality 的巅峰期还能持续多久？",
        "minutes": 52,
        "likes": 96,
        "comments": [("ropz 的粉丝", "关键是下限太高，几乎不拉胯。")],
        "attachment": {
            "type": "player",
            "id": 1,
            "title": "ZywOo · Team Vitality",
            "sub": "Rating 1.38 · 53 次 MVP",
        },
    },
    {
        "key": "seed-3",
        "author": "图池研究所",
        "level": "地图控",
        "category": "地图",
        "title": "Anubis 出场 53 次排第一，为什么职业队都爱选这张图？",
        "content": "本赛季图池数据里，Anubis、Overpass、Inferno 稳居前三。Anubis 的中路和水下控制权让强队有更多战术展开空间，弱队也能靠枪法乱拳打死老师傅，BP 价值自然水涨船高。",
        "minutes": 96,
        "likes": 74,
        "comments": [],
        "attachment": {
            "type": "map",
            "id": "anubis",
            "title": "Anubis · 阿努比斯",
            "sub": "本赛季出场 53 次 · 占比 14.1%",
        },
    },
    {
        "key": "seed-4",
        "author": "转会情报站",
        "level": "资讯搬运",
        "category": "转会",
        "title": "Falcons 阵容调整：karrigan 与 kyousuke 进入替补席",
        "content": "最新名单显示 Falcons 将 karrigan 与 kyousuke 列为替补，现役首发只剩 NiKo、TeSeS、m0NESY 三人。老将指挥转替补，这支全明星阵容后续怎么补强值得关注。",
        "minutes": 180,
        "likes": 41,
        "comments": [],
        "attachment": {
            "type": "transfer",
            "id": 0,
            "resolve": "bench_transfer:karrigan",
            "title": "karrigan · Falcons → Falcons",
            "sub": "下放板凳",
        },
    },
    {
        "key": "seed-5",
        "author": "萌新求带",
        "level": "新晋观众",
        "category": "闲聊",
        "title": "刚入坑 CS2，想系统补课应该从哪场经典比赛看起？",
        "content": "以前只看过集锦，最近开始认真看比赛，地图和道具都还认不全。有没有那种节奏快、解说清楚的比赛推荐？顺便问下 BO3 的图是怎么定的？",
        "minutes": 260,
        "likes": 23,
        "comments": [("老观众", "先看地图图池，再挑一场三图拉满的决赛，效果最好。")],
        "attachment": None,
    },
    {
        "key": "seed-6",
        "author": "Major 前瞻",
        "level": "赛事评论",
        "category": "赛事",
        "title": "IEM Rio 2026 月底开打，15 场比赛有哪些看点？",
        "content": "里约的线下氛围不用多说，这次 IEM Rio 2026 共 15 场比赛，奖金池 25 万美元。休赛期之后各队状态如何，值得持续关注。",
        "minutes": 420,
        "likes": 67,
        "comments": [],
        "attachment": {
            "type": "team",
            "id": 2,
            "title": "Team Spirit",
            "sub": "积分 1890 · 欧洲赛区",
        },
    },
]



def _dump_attachment(attachment):
    if not attachment:
        return ""
    return json.dumps(attachment, ensure_ascii=False)


def _resolve_attachment(attachment):
    """种子帖附件：按当前库里的真实记录解析 id（如「下放板凳」的转会记录），避免种子重排后 id 失效。"""
    if not attachment:
        return attachment
    data = dict(attachment)
    rule = data.pop("resolve", "")
    if rule.startswith("bench_transfer:"):
        nick = rule.split(":", 1)[1]
        row = (
            Transfer.objects.filter(player__nickname=nick, transfer_type=Transfer.Type.BENCHED)
            .order_by("id")
            .first()
        )
        if row is not None:
            data["id"] = row.id
    return data


def _load_attachment(raw):
    if not raw:
        return None
    try:
        return json.loads(raw)
    except (TypeError, ValueError):
        return None

def _iso(value):
    return timezone.localtime(value).isoformat()


def ensure_seed_posts(now=None):
    """写入官方种子帖（已存在则跳过，不重复、不影响用户帖子）。返回新建数量。"""
    now = now or timezone.now()
    created = 0
    for item in SEED_POSTS:
        if CommunityPost.objects.filter(seed_key=item["key"]).exists():
            continue
        post = CommunityPost.objects.create(
            seed_key=item["key"],
            author=item["author"],
            level=item["level"],
            category=item["category"],
            title=item["title"],
            content=item["content"],
            attachment_json=_dump_attachment(_resolve_attachment(item.get("attachment"))),
            base_likes=item.get("likes", 0),
            created_at=now - timedelta(minutes=item.get("minutes", 0)),
        )
        for index, (author, text) in enumerate(item.get("comments", [])):
            CommunityComment.objects.create(
                post=post,
                author=author,
                text=text,
                created_at=post.created_at + timedelta(minutes=2 + index * 3),
            )
        created += 1
    return created


def seed_post_count():
    return CommunityPost.objects.filter(seed_key__startswith="seed-").count()


def parse_client_id(raw, required=True):
    value = str(raw or "").strip()
    if not value:
        if required:
            raise ValidationError({"client_id": "缺少设备标识 client_id"})
        return ""
    if not CLIENT_ID_PATTERN.match(value):
        raise ValidationError({"client_id": "client_id 只能包含字母、数字、下划线或短横线，最长 64 位"})
    return value


def _clean_text(raw, field, label, min_len, max_len):
    text = str(raw or "").strip()
    if len(text) < min_len:
        raise ValidationError({field: "%s至少 %d 个字" % (label, min_len)})
    if len(text) > max_len:
        raise ValidationError({field: "%s不能超过 %d 个字" % (label, max_len)})
    return text


def _get_post(post_id):
    post = CommunityPost.objects.filter(pk=post_id).first()
    if post is None:
        raise NotFound("帖子不存在")
    return post


def _serialize_comment(comment, client_id):
    return {
        "id": comment.id,
        "author": comment.author,
        "text": comment.text,
        "createdAt": _iso(comment.created_at),
        "own": bool(client_id) and comment.author_client == client_id,
    }


def _serialize_post(post, client_id, liked, like_count, comments):
    rows = list(comments)
    return {
        "id": post.id,
        "author": post.author,
        "level": post.level,
        "category": post.category,
        "title": post.title,
        "content": post.content,
        "createdAt": _iso(post.created_at),
        "likes": like_count,
        "likeCount": like_count,
        "liked": bool(liked),
        "own": bool(client_id) and post.author_client == client_id,
        "attachment": _load_attachment(post.attachment_json),
        "comments": [_serialize_comment(row, client_id) for row in rows],
        "commentCount": len(rows),
    }


def list_posts(client_id="", category="", page=1, size=20):
    ensure_seed_posts()
    queryset = CommunityPost.objects.annotate(like_count=Count("likes")).prefetch_related("comments")
    category = (category or "").strip()
    if category and category != "全部":
        if category not in CATEGORIES:
            raise ValidationError({"category": "分类只能是：%s" % "、".join(CATEGORIES)})
        queryset = queryset.filter(category=category)
    total = queryset.count()
    pages = max(1, math.ceil(total / size)) if total else 1
    if page > pages:
        raise ValidationError({"page": "页码超出范围"})
    start = (page - 1) * size
    rows = list(queryset.order_by("-created_at", "-id")[start:start + size])
    liked_ids = set()
    if client_id and rows:
        liked_ids = set(
            CommunityLike.objects.filter(client_id=client_id, post_id__in=[row.id for row in rows]).values_list("post_id", flat=True)
        )
    items = [
        _serialize_post(row, client_id, row.id in liked_ids, row.base_likes + row.like_count, row.comments.all())
        for row in rows
    ]
    return {
        "total": total,
        "page": page,
        "size": size,
        "category": category or "全部",
        "list": items,
    }


def create_post(payload):
    client_id = parse_client_id(payload.get("client_id"))
    author = _clean_text(payload.get("author"), "author", "昵称", 1, 24)
    category = str(payload.get("category") or "闲聊").strip()
    if category not in CATEGORIES:
        raise ValidationError({"category": "分类只能是：%s" % "、".join(CATEGORIES)})
    title = _clean_text(payload.get("title"), "title", "标题", 4, 60)
    content = _clean_text(payload.get("content"), "content", "正文", 8, 500)
    ensure_seed_posts()
    with transaction.atomic():
        post = CommunityPost.objects.create(
            author=author,
            author_client=client_id,
            level=DEFAULT_LEVEL,
            category=category,
            title=title,
            content=content,
        )
    return _serialize_post(post, client_id, False, 0, [])


def create_comment(post_id, payload):
    post = _get_post(post_id)
    client_id = parse_client_id(payload.get("client_id"))
    author = _clean_text(payload.get("author"), "author", "昵称", 1, 24)
    text = _clean_text(payload.get("text"), "text", "评论内容", 1, 240)
    with transaction.atomic():
        comment = CommunityComment.objects.create(
            post=post,
            author=author,
            author_client=client_id,
            text=text,
        )
    return {
        "comment": _serialize_comment(comment, client_id),
        "commentCount": post.comments.count(),
        "postId": post.id,
    }


def toggle_like(post_id, payload):
    post = _get_post(post_id)
    client_id = parse_client_id(payload.get("client_id"))
    with transaction.atomic():
        like, created = CommunityLike.objects.get_or_create(post=post, client_id=client_id)
        if not created:
            like.delete()
    liked = created
    like_count = post.base_likes + post.likes.count()
    return {
        "postId": post.id,
        "liked": liked,
        "likeCount": like_count,
    }
