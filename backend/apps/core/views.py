from django.db import transaction
from django.http import HttpResponse
from django.db.models import Count, Prefetch, Q
from rest_framework.exceptions import APIException, NotFound, ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.core.agents import FACTION_CHOICES as AGENT_FACTIONS
from apps.core.agents import RARITY_CHOICES as AGENT_RARITIES
from apps.core.agents import SORT_CHOICES as AGENT_SORT_CHOICES
from apps.core.agents import get_agent, list_agents
from apps.core.bp import FORMAT_CHOICES as BP_FORMAT_CHOICES
from apps.core.bp import simulate as simulate_bp
from apps.core.analytics import map_dist, overview, player_trend, radar, realtime_context, region_dist, trends
from apps.core.community import create_comment, create_post, list_posts, parse_client_id, toggle_like
from apps.core.maps import map_list, map_utilities
from apps.core.models import Event, Match, MatchReview, MatchStat, Player, Team, Transfer
from apps.core.pagination import StandardPagination
from apps.core.params import (
    assert_complete_score,
    ensure_review_admin,
    parse_bool,
    parse_choice,
    parse_date,
    parse_keyword,
    parse_positive_int,
)
from apps.core.player_stats import StatsFetchError
from apps.core.player_stats import fetch_avatar as fetch_stats_avatar
from apps.core.player_stats import get_official_stats, parse_steam_id, validate_avatar_url
from apps.core.predict import predict as predict_match
from apps.core.realtime import live_center
from apps.core.recommend import build_recommendations
from apps.core.schedule import schedule_detail, schedule_payload, team_matches
from apps.core.weapons import SORT_CHOICES as WEAPON_SORT_CHOICES
from apps.core.weapons import weapon_detail, weapon_list, weapon_options
from apps.core.serializers import (
    EventDetailSerializer,
    EventListSerializer,
    MatchDetailSerializer,
    MatchListSerializer,
    MatchReviewCreateSerializer,
    MatchReviewSerializer,
    MvpRankSerializer,
    PlayerDetailSerializer,
    PlayerListSerializer,
    TeamDetailSerializer,
    TeamListSerializer,
    TeamRankSerializer,
    TransferListSerializer,
)

ENDPOINTS = [
    "GET /api/matches/",
    "GET /api/matches/{id}/",
    "POST /api/matches/review/",
    "GET /api/teams/",
    "GET /api/teams/{id}/",
    "GET /api/players/",
    "GET /api/players/{id}/",
    "GET /api/events/",
    "GET /api/events/{id}/",
    "GET /api/transfers/",
    "GET /api/search/?q=",
    "POST /api/search/recommend/",
    "GET /api/stats/overview/",
    "GET /api/stats/team-ranking/",
    "GET /api/stats/mvp-ranking/",
    "GET /api/stats/radar/{player_id}/",
    "GET /api/stats/player-trend/{player_id}/",
    "GET /api/stats/trends/",
    "GET /api/stats/region-dist/",
    "GET /api/stats/map-dist/",
    "GET /api/stats/realtime/",
    "GET /api/maps/",
    "GET /api/weapons/",
    "GET /api/weapons/{slug}/",
    "GET /api/weapons/options/",
    "GET /api/agents/",
    "GET /api/agents/{slug}/",
    "GET /api/schedule/",
    "GET /api/schedule/{id}/",
    "GET /api/predict/?team1=&team2=",
    "GET /api/bp/?team1=&team2=&fmt=bo3",
    "GET /api/maps/utilities/",
    "GET /api/live/",
    "GET /api/community/posts/",
    "POST /api/community/posts/",
    "POST /api/community/posts/{id}/comments/",
    "POST /api/community/posts/{id}/like/",
    "GET /api/mystats/official/?steamid=",
    "GET /api/mystats/avatar/?url=",
]


def paginate(request, queryset, serializer_cls):
    paginator = StandardPagination()
    page = paginator.paginate_queryset(queryset, request)
    data = serializer_cls(page, many=True).data
    return paginator.get_paginated_response(data)


def paginate_ranked(request, queryset, serializer_cls):
    paginator = StandardPagination()
    page = paginator.paginate_queryset(queryset, request)
    rows = serializer_cls(page, many=True).data
    size = paginator.page.paginator.per_page
    offset = (paginator.page.number - 1) * size
    ranked = []
    for index, row in enumerate(rows):
        item = {"rank": offset + index + 1}
        item.update(row)
        ranked.append(item)
    return paginator.get_paginated_response(ranked)


class ApiRootView(APIView):
    def get(self, request):
        return Response({"name": "CSGO 赛事数据中心", "version": "1.0.0", "endpoints": ENDPOINTS})


class MatchListView(APIView):
    def get(self, request):
        params = request.query_params
        status = parse_choice(params.get("status"), "status", ("upcoming", "live", "finished"))
        live_only = parse_bool(params.get("live_only"), "live_only")
        if live_only and status and status != "live":
            raise ValidationError({"live_only": "与 status 冲突"})
        event_id = parse_positive_int(params.get("event_id"), "event_id")
        region = parse_choice(params.get("region"), "region", ("EU", "AM", "AS", "ALL"))
        day = parse_date(params.get("date"), "date")

        queryset = Match.objects.select_related("event", "team1", "team2")
        if live_only:
            queryset = queryset.filter(status=Match.Status.LIVE)
        elif status:
            queryset = queryset.filter(status=status)
        if event_id is not None:
            if not Event.objects.filter(pk=event_id).exists():
                raise NotFound("赛事不存在")
            queryset = queryset.filter(event_id=event_id)
        if region:
            queryset = queryset.filter(region=region)
        if day:
            queryset = queryset.filter(start_time__date=day)
        queryset = queryset.order_by("-start_time", "-id")
        return paginate(request, queryset, MatchListSerializer)


class MatchDetailView(APIView):
    def get(self, request, pk):
        match = (
            Match.objects.select_related("event", "team1", "team2")
            .prefetch_related(
                Prefetch(
                    "stats",
                    queryset=MatchStat.objects.select_related("player").order_by("-rating", "-kills"),
                ),
                Prefetch(
                    "reviews",
                    queryset=MatchReview.objects.order_by("-created_at", "-id"),
                ),
            )
            .filter(pk=pk)
            .first()
        )
        if match is None:
            raise NotFound("比赛不存在")
        return Response(MatchDetailSerializer(match).data)


class MatchReviewCreateView(APIView):
    def post(self, request):
        serializer = MatchReviewCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        payload = serializer.validated_data
        match = Match.objects.filter(pk=payload["match_id"]).first()
        if match is None:
            raise NotFound("比赛不存在")
        if match.status == Match.Status.UPCOMING:
            raise ValidationError({"match_id": "比赛尚未开始，不能提交赛果"})
        assert_complete_score(match.format, payload["score1"], payload["score2"])
        action = payload["action"]
        if action in ("approve", "reject"):
            ensure_review_admin(request)
        review_status = {
            "submit": MatchReview.Status.PENDING,
            "approve": MatchReview.Status.APPROVED,
            "reject": MatchReview.Status.REJECTED,
        }[action]
        with transaction.atomic():
            review = MatchReview.objects.create(
                match=match,
                score1=payload["score1"],
                score2=payload["score2"],
                reviewer=payload["reviewer"],
                note=payload.get("note") or "",
                status=review_status,
            )
            if action == "approve":
                match.score1 = payload["score1"]
                match.score2 = payload["score2"]
                match.status = Match.Status.FINISHED
                match.save(update_fields=["score1", "score2", "status"])
        return Response(MatchReviewSerializer(review).data)


class TeamListView(APIView):
    def get(self, request):
        region = parse_choice(request.query_params.get("region"), "region", ("EU", "AM", "AS", "ALL"))
        keyword = parse_keyword(request.query_params)
        queryset = Team.objects.annotate(player_count=Count("players"))
        if region:
            queryset = queryset.filter(region=region)
        if keyword:
            queryset = queryset.filter(
                Q(name__icontains=keyword)
                | Q(short_name__icontains=keyword)
                | Q(country__icontains=keyword)
            )
        queryset = queryset.order_by("-ranking_points", "id")
        return paginate(request, queryset, TeamListSerializer)


class TeamDetailView(APIView):
    def get(self, request, pk):
        team = Team.objects.filter(pk=pk).first()
        if team is None:
            raise NotFound("战队不存在")
        data = TeamDetailSerializer(team).data
        bundle = team_matches(team)
        data["recent_matches"] = bundle["items"]
        data["match_summary"] = bundle["summary"]
        return Response(data)


class PlayerListView(APIView):
    def get(self, request):
        keyword = parse_keyword(request.query_params)
        team_id = parse_positive_int(request.query_params.get("team_id"), "team_id")
        status = parse_choice(
            request.query_params.get("status"),
            "status",
            ("active", "benched", "inactive", "free_agent"),
        )
        queryset = Player.objects.select_related("team")
        if team_id is not None:
            if not Team.objects.filter(pk=team_id).exists():
                raise NotFound("战队不存在")
            queryset = queryset.filter(team_id=team_id)
        if status:
            queryset = queryset.filter(status=status)
        if keyword:
            queryset = queryset.filter(
                Q(nickname__icontains=keyword) | Q(real_name__icontains=keyword)
            )
        queryset = queryset.order_by("-rating", "id")
        return paginate(request, queryset, PlayerListSerializer)


class PlayerDetailView(APIView):
    def get(self, request, pk):
        player = Player.objects.select_related("team").filter(pk=pk).first()
        if player is None:
            raise NotFound("选手不存在")
        return Response(PlayerDetailSerializer(player).data)


class EventListView(APIView):
    def get(self, request):
        status = parse_choice(
            request.query_params.get("status"),
            "status",
            ("upcoming", "ongoing", "finished"),
        )
        queryset = Event.objects.annotate(match_count=Count("matches"))
        if status:
            queryset = queryset.filter(status=status)
        queryset = queryset.order_by("-start_date", "id")
        return paginate(request, queryset, EventListSerializer)


class EventDetailView(APIView):
    def get(self, request, pk):
        event = Event.objects.filter(pk=pk).first()
        if event is None:
            raise NotFound("赛事不存在")
        return Response(EventDetailSerializer(event).data)


class TransferListView(APIView):
    def get(self, request):
        params = request.query_params
        player_id = parse_positive_int(params.get("player_id"), "player_id")
        team_id = parse_positive_int(params.get("team_id"), "team_id")
        transfer_type = parse_choice(
            params.get("transfer_type"),
            "transfer_type",
            ("join", "leave", "loan", "benched"),
        )
        queryset = Transfer.objects.select_related("player", "from_team", "to_team")
        if player_id is not None:
            if not Player.objects.filter(pk=player_id).exists():
                raise NotFound("选手不存在")
            queryset = queryset.filter(player_id=player_id)
        if team_id is not None:
            if not Team.objects.filter(pk=team_id).exists():
                raise NotFound("战队不存在")
            queryset = queryset.filter(Q(from_team_id=team_id) | Q(to_team_id=team_id))
        if transfer_type:
            queryset = queryset.filter(transfer_type=transfer_type)
        queryset = queryset.order_by("-transfer_date", "-id")
        return paginate(request, queryset, TransferListSerializer)


class SearchView(APIView):
    def get(self, request):
        keyword = (request.query_params.get("q") or "").strip()
        if not keyword:
            raise ValidationError({"q": "请提供搜索关键词 q"})
        if len(keyword) > 64:
            raise ValidationError({"q": "关键词过长"})
        players = Player.objects.select_related("team").filter(
            Q(nickname__icontains=keyword) | Q(real_name__icontains=keyword)
        ).order_by("-rating", "id")[:8]
        teams = Team.objects.filter(
            Q(name__icontains=keyword) | Q(short_name__icontains=keyword)
        ).order_by("-ranking_points", "id")[:8]
        events = Event.objects.filter(
            Q(name__icontains=keyword) | Q(location__icontains=keyword)
        ).order_by("-start_date", "id")[:8]
        return Response(
            {
                "keyword": keyword,
                "players": PlayerListSerializer(players, many=True).data,
                "teams": TeamListSerializer(teams, many=True).data,
                "events": EventListSerializer(events, many=True).data,
            }
        )


class SearchRecommendView(APIView):
    """移动端智能推荐：优先大模型，未配置时退回规则。"""

    def post(self, request):
        return Response(build_recommendations(request.data))


class OverviewView(APIView):
    def get(self, request):
        return Response(overview())


class TeamRankingView(APIView):
    def get(self, request):
        region = parse_choice(request.query_params.get("region"), "region", ("EU", "AM", "AS", "ALL"))
        queryset = Team.objects.all().order_by("-ranking_points", "id")
        if region:
            queryset = queryset.filter(region=region)
        return paginate_ranked(request, queryset, TeamRankSerializer)


class MvpRankingView(APIView):
    def get(self, request):
        queryset = Player.objects.select_related("team").order_by("-mvp_count", "-rating", "id")
        return paginate_ranked(request, queryset, MvpRankSerializer)


class RadarView(APIView):
    def get(self, request, player_id):
        player = Player.objects.select_related("team").filter(pk=player_id).first()
        if player is None:
            raise NotFound("选手不存在")
        return Response(radar(player))


class PlayerTrendView(APIView):
    def get(self, request, player_id):
        data = player_trend(player_id)
        if data is None:
            raise NotFound("选手不存在")
        return Response(data)


class TrendsView(APIView):
    def get(self, request):
        return Response(trends())


class RegionDistView(APIView):
    def get(self, request):
        return Response(region_dist())


class MapDistView(APIView):
    def get(self, request):
        return Response(map_dist())


class MapListView(APIView):
    def get(self, request):
        return Response(map_list())


class ScheduleListView(APIView):
    """真实赛程快照（HLTV / 虎扑），按当前时间自动推进 未开始 → 进行中 → 已结束。"""

    def get(self, request):
        params = request.query_params
        status = parse_choice(params.get("status"), "status", ("upcoming", "live", "finished"))
        region = parse_choice(params.get("region"), "region", ("EU", "AM", "AS", "ALL"))
        day = parse_date(params.get("date"), "date")
        data = schedule_payload()
        rows = data["list"]
        if status:
            rows = [row for row in rows if row["status"] == status]
        if region:
            rows = [row for row in rows if row.get("region") == region]
        if day:
            rows = [row for row in rows if row["start_time"][:10] == str(day)]
        data["total"] = len(rows)
        data["list"] = rows
        return Response(data)


class ScheduleDetailView(APIView):
    def get(self, request, match_id):
        data = schedule_detail(match_id)
        if data is None:
            raise NotFound("比赛不存在")
        return Response(data)


class WeaponListView(APIView):
    def get(self, request):
        params = request.query_params
        category = parse_choice(
            params.get("category"),
            "category",
            ("rifle", "sniper", "smg", "pistol", "shotgun", "machinegun", "equipment", "knife"),
        )
        sort = parse_choice(params.get("sort"), "sort", WEAPON_SORT_CHOICES) or "default"
        keyword = parse_keyword(params)
        return Response(weapon_list(category=category or "", sort=sort, keyword=keyword))


class WeaponDetailView(APIView):
    def get(self, request, slug):
        data = weapon_detail(slug)
        if data is None:
            raise NotFound("武器不存在")
        return Response(data)


class WeaponOptionsView(APIView):
    """自定义橱窗：全部武器（含匕首）与皮肤概览，供前端搭配自己的武器 / 皮肤 / 探员。"""

    def get(self, request):
        return Response(weapon_options())


class AgentListView(APIView):
    def get(self, request):
        params = request.query_params
        faction = parse_choice(params.get("faction"), "faction", AGENT_FACTIONS)
        rarity = parse_choice(params.get("rarity"), "rarity", AGENT_RARITIES)
        sort = parse_choice(params.get("sort"), "sort", AGENT_SORT_CHOICES) or "default"
        keyword = parse_keyword(params)
        return Response(
            list_agents(faction=faction or "", rarity=rarity or "", keyword=keyword, sort=sort)
        )


class AgentDetailView(APIView):
    def get(self, request, slug):
        data = get_agent(slug)
        if data is None:
            raise NotFound("探员不存在")
        return Response(data)


class RealtimeView(APIView):
    def get(self, request):
        payload = realtime_context()
        payload["live_matches"] = MatchListSerializer(payload["live_matches"], many=True).data
        payload["recent_matches"] = MatchListSerializer(payload["recent_matches"], many=True).data
        return Response(payload)


class PredictView(APIView):
    """胜负猜测：按历史比赛数据预测两队交手胜率（BO3 比分与可解释因子）。"""

    def get(self, request):
        team1_id = parse_positive_int(request.query_params.get("team1"), "team1")
        team2_id = parse_positive_int(request.query_params.get("team2"), "team2")
        if team1_id is None:
            raise ValidationError({"team1": "请选择主队 team1"})
        if team2_id is None:
            raise ValidationError({"team2": "请选择客队 team2"})
        if team1_id == team2_id:
            raise ValidationError({"team2": "两支队伍不能相同"})
        result = predict_match(team1_id, team2_id)
        if result is None:
            raise NotFound("战队不存在")
        return Response(result)


class MapUtilitiesView(APIView):
    """地图点位：全部 8 张现役地图 + 可点击点位 + 对应道具。"""

    def get(self, request):
        return Response(map_utilities())


class BpSimulationView(APIView):
    """BP 模拟器：按历史地图战绩推演 BO1 / BO3 / BO5 的禁用、选用与系列赛比分。"""

    def get(self, request):
        params = request.query_params
        team1_id = parse_positive_int(params.get("team1"), "team1")
        team2_id = parse_positive_int(params.get("team2"), "team2")
        if team1_id is None:
            raise ValidationError({"team1": "请选择主队 team1"})
        if team2_id is None:
            raise ValidationError({"team2": "请选择客队 team2"})
        if team1_id == team2_id:
            raise ValidationError({"team2": "两支队伍不能相同"})
        series_format = parse_choice(params.get("fmt") or "bo3", "fmt", BP_FORMAT_CHOICES)
        result = simulate_bp(team1_id, team2_id, series_format or "bo3")
        if result is None:
            raise NotFound("战队不存在")
        return Response(result)


class LiveCenterView(APIView):
    """直播数据中心：直播场次、今日赛程、热度曲线（演示口径）、社区动态与数据链路快照。"""

    def get(self, request):
        response = Response(live_center())
        response["Cache-Control"] = "no-store"
        return response


class CommunityPostListView(APIView):
    """社区帖子列表（数据库持久化，多设备互通）与发帖。"""

    def get(self, request):
        params = request.query_params
        client_id = parse_client_id(params.get("client_id"), required=False)
        page = parse_positive_int(params.get("page"), "page") or 1
        size = parse_positive_int(params.get("size"), "size") or 20
        if size > 100:
            raise ValidationError({"size": "size 不能超过 100"})
        category = (params.get("category") or "").strip()
        return Response(list_posts(client_id=client_id, category=category, page=page, size=size))

    def post(self, request):
        return Response(create_post(request.data or {}), status=201)


class CommunityCommentCreateView(APIView):
    """给帖子发表评论（落库，所有设备可见）。"""

    def post(self, request, post_id):
        return Response(create_comment(post_id, request.data or {}), status=201)


class CommunityLikeView(APIView):
    """点赞 / 取消点赞（按设备标识去重，可反复切换）。"""

    def post(self, request, post_id):
        return Response(toggle_like(post_id, request.data or {}))


class OfficialStatsView(APIView):
    """我的战绩：CS2 官方匹配（官匹）个人数据（SteamID64 / 好友代码 / 资料链接 → 官匹数据中心接口）。"""

    def get(self, request):
        params = request.query_params
        raw_text = params.get("steamid") or params.get("steam_id") or ""
        steamid, error = parse_steam_id(raw_text)
        if error or not steamid:
            raise ValidationError({"steamid": error or "SteamID64 格式不正确"})
        try:
            data = get_official_stats(steamid)
        except StatsFetchError as exc:
            raise APIException(str(exc)) from exc
        response = Response(data)
        response["Cache-Control"] = "no-store"
        return response


class StatsAvatarView(APIView):
    """官匹头像代理：cdn.wmpvp.com 校验 Referer（浏览器直连带我方 Referer 会 403），
    由后端补 Referer 转发并做 1 小时内存缓存；仅放行 cdn.wmpvp.com/avatars/ 下的图片文件。"""

    def get(self, request):
        url = (request.query_params.get("url") or "").strip()
        ok, error = validate_avatar_url(url)
        if not ok:
            raise ValidationError({"url": error})
        try:
            content, content_type = fetch_stats_avatar(url)
        except StatsFetchError as exc:
            raise APIException(str(exc)) from exc
        response = HttpResponse(content, content_type=content_type)
        response["Cache-Control"] = "public, max-age=3600"
        return response
