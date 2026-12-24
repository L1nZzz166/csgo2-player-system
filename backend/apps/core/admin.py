from django.contrib import admin

from apps.core.models import Event, Match, MatchReview, MatchStat, Player, Team, Transfer

admin.site.site_header = "CSGO 赛事数据中心"
admin.site.site_title = "CSGO 数据中心"
admin.site.index_title = "数据管理"


@admin.register(Team)
class TeamAdmin(admin.ModelAdmin):
    list_display = ("short_name", "name", "region", "country", "ranking_points")
    search_fields = ("name", "short_name", "country")
    list_filter = ("region",)


@admin.register(Player)
class PlayerAdmin(admin.ModelAdmin):
    list_display = ("nickname", "real_name", "team", "role", "rating", "mvp_count", "status")
    search_fields = ("nickname", "real_name", "country")
    list_filter = ("role", "status", "country")


@admin.register(Event)
class EventAdmin(admin.ModelAdmin):
    list_display = ("name", "tier", "status", "start_date", "end_date", "prize_pool", "location")
    search_fields = ("name", "location")
    list_filter = ("tier", "status")


@admin.register(Match)
class MatchAdmin(admin.ModelAdmin):
    list_display = ("id", "event", "team1", "team2", "start_time", "format", "status", "score1", "score2")
    list_filter = ("status", "format", "region")
    search_fields = ("map_name",)


@admin.register(Transfer)
class TransferAdmin(admin.ModelAdmin):
    list_display = ("player", "from_team", "to_team", "transfer_type", "transfer_date")
    list_filter = ("transfer_type",)
    search_fields = ("player__nickname", "note")


@admin.register(MatchStat)
class MatchStatAdmin(admin.ModelAdmin):
    list_display = ("match", "player", "kills", "deaths", "assists", "adr", "rating")


@admin.register(MatchReview)
class MatchReviewAdmin(admin.ModelAdmin):
    list_display = ("match", "score1", "score2", "reviewer", "status", "created_at")
    list_filter = ("status",)
