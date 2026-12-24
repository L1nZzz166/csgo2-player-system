from django.db import models
from django.utils import timezone


class Team(models.Model):
    class Region(models.TextChoices):
        EU = "EU", "欧洲"
        AM = "AM", "美洲"
        AS = "AS", "亚洲"
        ALL = "ALL", "全球"

    name = models.CharField("队名", max_length=64)
    short_name = models.CharField("简称", max_length=16, unique=True)
    region = models.CharField("赛区", max_length=8, choices=Region.choices, db_index=True)
    country = models.CharField("国家/地区", max_length=32)
    ranking_points = models.IntegerField("积分", default=0, db_index=True)
    logo_url = models.URLField("队徽", max_length=500, blank=True)
    description = models.TextField("简介", blank=True)
    created_at = models.DateTimeField("创建时间", auto_now_add=True)

    class Meta:
        verbose_name = "战队"
        verbose_name_plural = "战队"
        ordering = ["-ranking_points", "id"]

    def __str__(self):
        return self.short_name


class Player(models.Model):
    class Role(models.TextChoices):
        IGL = "IGL", "指挥"
        AWPER = "AWPer", "狙击手"
        ENTRY = "Entry", "突破手"
        RIFLER = "Rifler", "步枪手"
        SUPPORT = "Support", "辅助"
        LURKER = "Lurker", "游离"

    class Status(models.TextChoices):
        ACTIVE = "active", "现役"
        BENCHED = "benched", "板凳"
        INACTIVE = "inactive", "休赛"
        FREE_AGENT = "free_agent", "自由人"

    nickname = models.CharField("昵称", max_length=32, unique=True)
    real_name = models.CharField("真实姓名", max_length=64, blank=True)
    team = models.ForeignKey(
        Team,
        verbose_name="战队",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="players",
    )
    country = models.CharField("国家/地区", max_length=32)
    role = models.CharField("位置", max_length=16, choices=Role.choices)
    rating = models.DecimalField("Rating", max_digits=4, decimal_places=2, default=1)
    kpr = models.DecimalField("KPR", max_digits=4, decimal_places=2, default=0.7)
    adr = models.DecimalField("ADR", max_digits=5, decimal_places=1, default=75)
    kast = models.DecimalField("KAST", max_digits=5, decimal_places=1, default=70)
    survival_rate = models.DecimalField("存活率", max_digits=5, decimal_places=1, default=35)
    mvp_count = models.PositiveIntegerField("MVP 次数", default=0)
    avatar_url = models.URLField("头像", max_length=500, blank=True)
    status = models.CharField(
        "状态",
        max_length=16,
        choices=Status.choices,
        default=Status.ACTIVE,
        db_index=True,
    )

    class Meta:
        verbose_name = "选手"
        verbose_name_plural = "选手"
        ordering = ["-rating", "id"]

    def __str__(self):
        return self.nickname


class Event(models.Model):
    class Tier(models.TextChoices):
        S = "S", "S级"
        A = "A", "A级"
        B = "B", "B级"

    class Status(models.TextChoices):
        UPCOMING = "upcoming", "未开始"
        ONGOING = "ongoing", "进行中"
        FINISHED = "finished", "已结束"

    name = models.CharField("赛事名", max_length=128, unique=True)
    tier = models.CharField("级别", max_length=4, choices=Tier.choices)
    prize_pool = models.DecimalField("奖金池", max_digits=12, decimal_places=2)
    start_date = models.DateField("开始日期")
    end_date = models.DateField("结束日期")
    location = models.CharField("举办地", max_length=64)
    status = models.CharField("状态", max_length=16, choices=Status.choices, db_index=True)
    logo_url = models.URLField("图标", max_length=500, blank=True)
    description = models.TextField("简介", blank=True)

    class Meta:
        verbose_name = "赛事"
        verbose_name_plural = "赛事"
        ordering = ["-start_date", "id"]

    def __str__(self):
        return self.name


class Match(models.Model):
    class Format(models.TextChoices):
        BO1 = "bo1", "BO1"
        BO3 = "bo3", "BO3"
        BO5 = "bo5", "BO5"

    class Status(models.TextChoices):
        UPCOMING = "upcoming", "未开始"
        LIVE = "live", "进行中"
        FINISHED = "finished", "已结束"

    event = models.ForeignKey(
        Event,
        verbose_name="赛事",
        on_delete=models.CASCADE,
        related_name="matches",
    )
    team1 = models.ForeignKey(
        Team,
        verbose_name="主队",
        on_delete=models.PROTECT,
        related_name="matches_as_team1",
    )
    team2 = models.ForeignKey(
        Team,
        verbose_name="客队",
        on_delete=models.PROTECT,
        related_name="matches_as_team2",
    )
    start_time = models.DateTimeField("开赛时间", db_index=True)
    format = models.CharField("赛制", max_length=8, choices=Format.choices)
    status = models.CharField("状态", max_length=16, choices=Status.choices, db_index=True)
    score1 = models.PositiveSmallIntegerField("主队比分", default=0)
    score2 = models.PositiveSmallIntegerField("客队比分", default=0)
    win_rate1 = models.DecimalField("主队胜率", max_digits=5, decimal_places=1)
    win_rate2 = models.DecimalField("客队胜率", max_digits=5, decimal_places=1)
    map_name = models.CharField("地图", max_length=32)
    region = models.CharField("赛区", max_length=8, choices=Team.Region.choices, db_index=True)

    class Meta:
        verbose_name = "比赛"
        verbose_name_plural = "比赛"
        ordering = ["-start_time", "-id"]
        constraints = [
            models.CheckConstraint(
                check=~models.Q(team1=models.F("team2")),
                name="match_team1_ne_team2",
            ),
        ]
        indexes = [
            models.Index(fields=["status", "start_time"]),
            models.Index(fields=["region", "status"]),
        ]

    def __str__(self):
        return "%s vs %s" % (self.team1_id, self.team2_id)


class Transfer(models.Model):
    class Type(models.TextChoices):
        JOIN = "join", "加盟"
        LEAVE = "leave", "离队"
        LOAN = "loan", "租借"
        BENCHED = "benched", "下放板凳"

    player = models.ForeignKey(
        Player,
        verbose_name="选手",
        on_delete=models.CASCADE,
        related_name="transfers",
    )
    from_team = models.ForeignKey(
        Team,
        verbose_name="原战队",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="transfers_out",
    )
    to_team = models.ForeignKey(
        Team,
        verbose_name="新战队",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="transfers_in",
    )
    transfer_type = models.CharField("类型", max_length=16, choices=Type.choices)
    transfer_date = models.DateField("日期", db_index=True)
    note = models.CharField("备注", max_length=255, blank=True)

    class Meta:
        verbose_name = "转会"
        verbose_name_plural = "转会"
        ordering = ["-transfer_date", "-id"]

    def __str__(self):
        return "%s %s" % (self.player_id, self.transfer_type)


class MatchStat(models.Model):
    match = models.ForeignKey(
        Match,
        verbose_name="比赛",
        on_delete=models.CASCADE,
        related_name="stats",
    )
    player = models.ForeignKey(
        Player,
        verbose_name="选手",
        on_delete=models.CASCADE,
        related_name="match_stats",
    )
    kills = models.PositiveSmallIntegerField("击杀")
    deaths = models.PositiveSmallIntegerField("死亡")
    assists = models.PositiveSmallIntegerField("助攻")
    adr = models.DecimalField("ADR", max_digits=5, decimal_places=1)
    rating = models.DecimalField("Rating", max_digits=4, decimal_places=2)

    class Meta:
        verbose_name = "对局数据"
        verbose_name_plural = "对局数据"
        constraints = [
            models.UniqueConstraint(fields=["match", "player"], name="uniq_match_player_stat"),
        ]

    def __str__(self):
        return "%s #%s" % (self.player_id, self.match_id)


class MatchReview(models.Model):
    class Status(models.TextChoices):
        PENDING = "pending", "待审核"
        APPROVED = "approved", "已通过"
        REJECTED = "rejected", "已驳回"

    match = models.ForeignKey(
        Match,
        verbose_name="比赛",
        on_delete=models.CASCADE,
        related_name="reviews",
    )
    score1 = models.PositiveSmallIntegerField("主队比分")
    score2 = models.PositiveSmallIntegerField("客队比分")
    reviewer = models.CharField("提交人", max_length=64)
    note = models.CharField("备注", max_length=500, blank=True)
    status = models.CharField(
        "审核状态",
        max_length=16,
        choices=Status.choices,
        default=Status.PENDING,
    )
    created_at = models.DateTimeField("提交时间", auto_now_add=True)

    class Meta:
        verbose_name = "赛果审核"
        verbose_name_plural = "赛果审核"
        ordering = ["-created_at", "-id"]

    def __str__(self):
        return "%s %s-%s" % (self.match_id, self.score1, self.score2)


class CommunityPost(models.Model):
    """社区帖子（v1.21.0 起社区内容落库，多设备共享同一份帖子与评论）。"""

    class Category(models.TextChoices):
        MATCH = "赛事", "赛事"
        DATA = "数据", "数据"
        MAP = "地图", "地图"
        TRANSFER = "转会", "转会"
        CHAT = "闲聊", "闲聊"

    author = models.CharField("作者昵称", max_length=24)
    author_client = models.CharField("作者设备标识", max_length=64, blank=True, default="")
    level = models.CharField("头衔", max_length=16, blank=True, default="社区新锐")
    category = models.CharField(
        "分类", max_length=8, choices=Category.choices, default=Category.CHAT
    )
    title = models.CharField("标题", max_length=60)
    content = models.CharField("正文", max_length=500)
    attachment_json = models.TextField("关联卡片 JSON", blank=True, default="")
    base_likes = models.PositiveIntegerField("初始点赞数", default=0)
    seed_key = models.CharField("种子键", max_length=32, blank=True, default="", db_index=True)
    created_at = models.DateTimeField("发布时间", default=timezone.now)

    class Meta:
        verbose_name = "社区帖子"
        verbose_name_plural = "社区帖子"
        ordering = ["-created_at", "-id"]

    def __str__(self):
        return "%s#%s %s" % (self.author, self.id, self.title[:16])


class CommunityComment(models.Model):
    post = models.ForeignKey(
        CommunityPost,
        verbose_name="帖子",
        on_delete=models.CASCADE,
        related_name="comments",
    )
    author = models.CharField("评论者昵称", max_length=24)
    author_client = models.CharField("评论者设备标识", max_length=64, blank=True, default="")
    text = models.CharField("评论内容", max_length=240)
    created_at = models.DateTimeField("评论时间", default=timezone.now)

    class Meta:
        verbose_name = "社区评论"
        verbose_name_plural = "社区评论"
        ordering = ["created_at", "id"]

    def __str__(self):
        return "%s: %s" % (self.author, self.text[:16])


class CommunityLike(models.Model):
    post = models.ForeignKey(
        CommunityPost,
        verbose_name="帖子",
        on_delete=models.CASCADE,
        related_name="likes",
    )
    client_id = models.CharField("设备标识", max_length=64)
    created_at = models.DateTimeField("点赞时间", auto_now_add=True)

    class Meta:
        verbose_name = "社区点赞"
        verbose_name_plural = "社区点赞"
        constraints = [
            models.UniqueConstraint(fields=["post", "client_id"], name="uniq_community_like"),
        ]

    def __str__(self):
        return "post#%s by %s" % (self.post_id, self.client_id)
