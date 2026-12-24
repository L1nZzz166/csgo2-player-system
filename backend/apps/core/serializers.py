from django.db.models import Q
from rest_framework import serializers

from apps.core.models import Event, Match, MatchReview, MatchStat, Player, Team, Transfer


class FloatDecimalField(serializers.DecimalField):
    def to_representation(self, value):
        if value is None:
            return None
        return float(value)


class TeamBriefSerializer(serializers.ModelSerializer):
    class Meta:
        model = Team
        fields = ["id", "name", "short_name", "logo_url", "region", "country"]


class TeamListSerializer(serializers.ModelSerializer):
    region_label = serializers.CharField(source="get_region_display", read_only=True)
    player_count = serializers.SerializerMethodField()

    class Meta:
        model = Team
        fields = [
            "id",
            "name",
            "short_name",
            "region",
            "region_label",
            "country",
            "ranking_points",
            "logo_url",
            "description",
            "created_at",
            "player_count",
        ]

    def get_player_count(self, obj):
        value = getattr(obj, "player_count", None)
        if isinstance(value, int):
            return value
        return obj.players.count()


class PlayerListSerializer(serializers.ModelSerializer):
    team_id = serializers.IntegerField(read_only=True)
    team_name = serializers.SerializerMethodField()
    team_short_name = serializers.SerializerMethodField()
    role_label = serializers.CharField(source="get_role_display", read_only=True)
    status_label = serializers.CharField(source="get_status_display", read_only=True)
    rating = FloatDecimalField(max_digits=4, decimal_places=2)
    kpr = FloatDecimalField(max_digits=4, decimal_places=2)
    adr = FloatDecimalField(max_digits=5, decimal_places=1)
    kast = FloatDecimalField(max_digits=5, decimal_places=1)
    survival_rate = FloatDecimalField(max_digits=5, decimal_places=1)

    class Meta:
        model = Player
        fields = [
            "id",
            "nickname",
            "real_name",
            "team_id",
            "team_name",
            "team_short_name",
            "country",
            "role",
            "role_label",
            "rating",
            "kpr",
            "adr",
            "kast",
            "survival_rate",
            "mvp_count",
            "avatar_url",
            "status",
            "status_label",
        ]

    def get_team_name(self, obj):
        if obj.team_id and getattr(obj, "team", None):
            return obj.team.name
        return None

    def get_team_short_name(self, obj):
        if obj.team_id and getattr(obj, "team", None):
            return obj.team.short_name
        return None


class EventListSerializer(serializers.ModelSerializer):
    tier_label = serializers.CharField(source="get_tier_display", read_only=True)
    status_label = serializers.CharField(source="get_status_display", read_only=True)
    prize_pool = FloatDecimalField(max_digits=12, decimal_places=2)
    match_count = serializers.SerializerMethodField()

    class Meta:
        model = Event
        fields = [
            "id",
            "name",
            "tier",
            "tier_label",
            "prize_pool",
            "start_date",
            "end_date",
            "location",
            "status",
            "status_label",
            "logo_url",
            "description",
            "match_count",
        ]

    def get_match_count(self, obj):
        value = getattr(obj, "match_count", None)
        if isinstance(value, int):
            return value
        return obj.matches.count()


class MatchListSerializer(serializers.ModelSerializer):
    event_name = serializers.CharField(source="event.name", read_only=True)
    event_tier = serializers.CharField(source="event.tier", read_only=True)
    team1 = TeamBriefSerializer(read_only=True)
    team2 = TeamBriefSerializer(read_only=True)
    win_rate1 = FloatDecimalField(max_digits=5, decimal_places=1)
    win_rate2 = FloatDecimalField(max_digits=5, decimal_places=1)
    status_label = serializers.CharField(source="get_status_display", read_only=True)
    format_label = serializers.CharField(source="get_format_display", read_only=True)
    region_label = serializers.CharField(source="get_region_display", read_only=True)

    class Meta:
        model = Match
        fields = [
            "id",
            "event_id",
            "event_name",
            "event_tier",
            "team1",
            "team2",
            "start_time",
            "format",
            "format_label",
            "status",
            "status_label",
            "score1",
            "score2",
            "win_rate1",
            "win_rate2",
            "map_name",
            "region",
            "region_label",
        ]


class MatchStatSerializer(serializers.ModelSerializer):
    player_id = serializers.IntegerField(source="player.id", read_only=True)
    nickname = serializers.CharField(source="player.nickname", read_only=True)
    team_id = serializers.IntegerField(source="player.team_id", allow_null=True, read_only=True)
    adr = FloatDecimalField(max_digits=5, decimal_places=1)
    rating = FloatDecimalField(max_digits=4, decimal_places=2)

    class Meta:
        model = MatchStat
        fields = [
            "id",
            "player_id",
            "nickname",
            "team_id",
            "kills",
            "deaths",
            "assists",
            "adr",
            "rating",
        ]


class MatchReviewSerializer(serializers.ModelSerializer):
    status_label = serializers.CharField(source="get_status_display", read_only=True)

    class Meta:
        model = MatchReview
        fields = [
            "id",
            "match_id",
            "score1",
            "score2",
            "reviewer",
            "note",
            "status",
            "status_label",
            "created_at",
        ]


class MatchDetailSerializer(MatchListSerializer):
    event_location = serializers.CharField(source="event.location", read_only=True)
    stats = MatchStatSerializer(many=True, read_only=True)
    reviews = MatchReviewSerializer(many=True, read_only=True)

    class Meta(MatchListSerializer.Meta):
        fields = MatchListSerializer.Meta.fields + ["event_location", "stats", "reviews"]


class TransferListSerializer(serializers.ModelSerializer):
    player_nickname = serializers.CharField(source="player.nickname", read_only=True)
    from_team_id = serializers.IntegerField(read_only=True)
    to_team_id = serializers.IntegerField(read_only=True)
    from_team_name = serializers.SerializerMethodField()
    to_team_name = serializers.SerializerMethodField()
    transfer_type_label = serializers.CharField(source="get_transfer_type_display", read_only=True)

    class Meta:
        model = Transfer
        fields = [
            "id",
            "player_id",
            "player_nickname",
            "from_team_id",
            "from_team_name",
            "to_team_id",
            "to_team_name",
            "transfer_type",
            "transfer_type_label",
            "transfer_date",
            "note",
        ]

    def get_from_team_name(self, obj):
        if obj.from_team_id and getattr(obj, "from_team", None):
            return obj.from_team.short_name
        return None

    def get_to_team_name(self, obj):
        if obj.to_team_id and getattr(obj, "to_team", None):
            return obj.to_team.short_name
        return None


class PlayerDetailSerializer(PlayerListSerializer):
    transfers = serializers.SerializerMethodField()

    class Meta(PlayerListSerializer.Meta):
        fields = PlayerListSerializer.Meta.fields + ["transfers"]

    def get_transfers(self, obj):
        rows = obj.transfers.select_related("from_team", "to_team", "player").order_by(
            "-transfer_date", "-id"
        )[:10]
        return TransferListSerializer(rows, many=True).data


class TeamDetailSerializer(TeamListSerializer):
    players = serializers.SerializerMethodField()
    recent_matches = serializers.SerializerMethodField()

    class Meta(TeamListSerializer.Meta):
        fields = TeamListSerializer.Meta.fields + ["players", "recent_matches"]

    def get_players(self, obj):
        # 现役（active）在前按 Rating 降序，板凳/休赛在后，方便「战队阵容」先展示首发
        rows = sorted(
            obj.players.select_related("team"),
            key=lambda p: (0 if p.status == "active" else 1, -float(p.rating), p.id),
        )
        return PlayerListSerializer(rows, many=True).data

    def get_recent_matches(self, obj):
        rows = (
            Match.objects.filter(Q(team1=obj) | Q(team2=obj))
            .select_related("event", "team1", "team2")
            .order_by("-start_time", "-id")[:8]
        )
        return MatchListSerializer(rows, many=True).data


class EventDetailSerializer(EventListSerializer):
    matches = serializers.SerializerMethodField()

    class Meta(EventListSerializer.Meta):
        fields = EventListSerializer.Meta.fields + ["matches"]

    def get_matches(self, obj):
        rows = obj.matches.select_related("event", "team1", "team2").order_by("start_time", "id")
        return MatchListSerializer(rows, many=True).data


class TeamRankSerializer(serializers.ModelSerializer):
    region_label = serializers.CharField(source="get_region_display", read_only=True)

    class Meta:
        model = Team
        fields = [
            "id",
            "name",
            "short_name",
            "region",
            "region_label",
            "country",
            "ranking_points",
            "logo_url",
        ]


class MvpRankSerializer(serializers.ModelSerializer):
    team_id = serializers.IntegerField(read_only=True)
    team_name = serializers.SerializerMethodField()
    team_short_name = serializers.SerializerMethodField()
    rating = FloatDecimalField(max_digits=4, decimal_places=2)

    class Meta:
        model = Player
        fields = [
            "id",
            "nickname",
            "real_name",
            "country",
            "team_id",
            "team_name",
            "team_short_name",
            "mvp_count",
            "rating",
            "avatar_url",
        ]

    def get_team_name(self, obj):
        if obj.team_id and getattr(obj, "team", None):
            return obj.team.name
        return None

    def get_team_short_name(self, obj):
        if obj.team_id and getattr(obj, "team", None):
            return obj.team.short_name
        return None


class MatchReviewCreateSerializer(serializers.Serializer):
    match_id = serializers.IntegerField(
        min_value=1,
        error_messages={
            "required": "请填写 match_id",
            "invalid": "match_id 必须为整数",
            "min_value": "match_id 必须大于 0",
        },
    )
    score1 = serializers.IntegerField(
        min_value=0,
        max_value=3,
        error_messages={
            "required": "请填写 score1",
            "invalid": "score1 必须为整数",
            "min_value": "score1 不能小于 0",
            "max_value": "score1 不能大于 3",
        },
    )
    score2 = serializers.IntegerField(
        min_value=0,
        max_value=3,
        error_messages={
            "required": "请填写 score2",
            "invalid": "score2 必须为整数",
            "min_value": "score2 不能小于 0",
            "max_value": "score2 不能大于 3",
        },
    )
    reviewer = serializers.CharField(
        min_length=2,
        max_length=64,
        trim_whitespace=True,
        error_messages={
            "required": "请填写 reviewer",
            "blank": "请填写 reviewer",
            "min_length": "reviewer 至少 2 个字符",
            "max_length": "reviewer 不能超过 64 个字符",
        },
    )
    note = serializers.CharField(
        required=False,
        allow_blank=True,
        max_length=500,
        default="",
        error_messages={"max_length": "note 不能超过 500 个字符"},
    )
    action = serializers.ChoiceField(
        choices=["submit", "approve", "reject"],
        default="submit",
        error_messages={"invalid_choice": "action 只能是 submit、approve 或 reject"},
    )
