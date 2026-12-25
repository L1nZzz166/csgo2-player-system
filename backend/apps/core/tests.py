import json
from datetime import datetime, timedelta
from decimal import Decimal
from pathlib import Path
from unittest.mock import patch

from django.conf import settings
from django.core.management import call_command
from django.test import TestCase, override_settings
from django.utils import timezone

from apps.core.exceptions import custom_exception_handler
from apps.core.models import CommunityPost, Event, Match, MatchReview, Player, Team, Transfer


class ApiContractTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_data")

    def test_overview_shape_and_volume(self):
        # 种子赛事日期固定，today 落在两届赛事之间时不会有进行中赛事；这里固定一条用于验证统计口径
        Event.objects.filter(pk=Event.objects.order_by("id").first().pk).update(status=Event.Status.ONGOING)
        response = self.client.get("/api/stats/overview/")
        self.assertEqual(response.status_code, 200)
        body = response.json()
        self.assertEqual(body["code"], 0)
        self.assertEqual(body["message"], "ok")
        data = body["data"]
        self.assertGreaterEqual(data["team_count"], 30)
        self.assertGreaterEqual(data["player_count"], 80)
        self.assertGreaterEqual(data["event_count"], 15)
        self.assertGreaterEqual(data["match_count"], 200)
        self.assertGreaterEqual(data["transfer_count"], 30)
        self.assertGreaterEqual(data["live_match_count"], 1)
        self.assertGreaterEqual(data["ongoing_event_count"], 1)

    def test_pagination_and_filters(self):
        response = self.client.get("/api/teams/?page=1&size=2&region=EU")
        body = response.json()
        self.assertEqual(body["code"], 0)
        self.assertEqual(len(body["data"]["list"]), 2)
        self.assertEqual(body["data"]["page"], 1)
        self.assertEqual(body["data"]["size"], 2)
        self.assertGreaterEqual(body["data"]["total"], 2)
        self.assertEqual(body["data"]["list"][0]["region"], "EU")

        keyword = self.client.get("/api/teams/?keyword=FURIA").json()
        self.assertTrue(any(item["short_name"] == "FURIA" for item in keyword["data"]["list"]))

        bad_size = self.client.get("/api/matches/?size=101")
        self.assertEqual(bad_size.status_code, 400)
        self.assertEqual(bad_size.json()["code"], 40001)
        self.assertEqual(bad_size.json()["message"], "参数错误")

        bad_page = self.client.get("/api/players/?page=0")
        self.assertEqual(bad_page.json()["code"], 40001)

        bad_date = self.client.get("/api/matches/?date=2026/01/01")
        self.assertEqual(bad_date.json()["code"], 40001)

    def test_details_and_missing(self):
        missing = self.client.get("/api/matches/999999/")
        self.assertEqual(missing.status_code, 404)
        self.assertEqual(missing.json()["code"], 40401)
        self.assertEqual(missing.json()["message"], "资源不存在")

        match = Match.objects.filter(status="finished").order_by("id").first()
        detail = self.client.get("/api/matches/%s/" % match.id).json()["data"]
        self.assertEqual(detail["id"], match.id)
        self.assertTrue(detail["stats"])
        self.assertIn("team1", detail)

        player = Player.objects.get(nickname="ZywOo")
        player_body = self.client.get("/api/players/%s/" % player.id).json()["data"]
        self.assertEqual(player_body["nickname"], "ZywOo")

    def test_stats_endpoints(self):
        trends = self.client.get("/api/stats/trends/").json()["data"]
        self.assertEqual(trends["categories"][0], "2025-01")
        self.assertEqual(trends["categories"][-1], "2026-12")
        self.assertEqual(len(trends["categories"]), 24)
        self.assertEqual(sum(trends["match_count"]), Match.objects.count())

        regions = self.client.get("/api/stats/region-dist/").json()["data"]
        self.assertEqual({item["region"] for item in regions["teams"]}, {"EU", "AM", "AS", "ALL"})

        maps = self.client.get("/api/stats/map-dist/").json()["data"]["items"]
        self.assertTrue(maps)
        self.assertIn("map_name", maps[0])

        ranking = self.client.get("/api/stats/team-ranking/?region=AS&size=5").json()["data"]
        self.assertEqual(ranking["list"][0]["rank"], 1)
        self.assertEqual(ranking["list"][0]["region"], "AS")

        mvp = self.client.get("/api/stats/mvp-ranking/?size=3").json()["data"]["list"]
        self.assertGreaterEqual(mvp[0]["mvp_count"], mvp[-1]["mvp_count"])

        player = Player.objects.get(nickname="donk")
        radar = self.client.get("/api/stats/radar/%s/" % player.id).json()["data"]
        self.assertEqual(len(radar["values"]), 7)
        self.assertEqual(len(radar["indicators"]), 7)
        self.assertEqual([item["name"] for item in radar["indicators"]], ["火力", "突破", "补枪", "开局", "残局", "狙击", "道具"])
        self.assertTrue(all(0 <= value <= 100 for value in radar["values"]))

        missing = self.client.get("/api/stats/radar/999999/")
        self.assertEqual(missing.json()["code"], 40401)

        trend = self.client.get("/api/stats/player-trend/%s/" % player.id).json()["data"]
        self.assertEqual(trend["player_id"], player.id)
        self.assertEqual(trend["count"], len(trend["points"]))
        self.assertTrue(trend["points"])
        missing_trend = self.client.get("/api/stats/player-trend/999999/")
        self.assertEqual(missing_trend.json()["code"], 40401)

        realtime = self.client.get("/api/stats/realtime/").json()["data"]
        self.assertGreaterEqual(realtime["live_count"], 1)
        self.assertTrue(realtime["live_matches"])

    def test_search_and_transfers(self):
        empty = self.client.get("/api/search/")
        self.assertEqual(empty.json()["code"], 40001)

        found = self.client.get("/api/search/?q=ZywOo").json()["data"]
        self.assertTrue(any(item["nickname"] == "ZywOo" for item in found["players"]))

        transfers = self.client.get("/api/transfers/?size=5").json()["data"]
        self.assertEqual(len(transfers["list"]), 5)
        self.assertGreaterEqual(transfers["total"], 30)

    @override_settings(REVIEW_ADMIN_TOKEN="test-review-token")
    def test_review_validation_permission_and_approve(self):
        match = Match.objects.filter(status="finished", format="bo3").order_by("id").first()
        self.assertIsNotNone(match)
        original_score = (match.score1, match.score2)
        bad = self.client.post(
            "/api/matches/review/",
            data={"match_id": match.id, "score1": 3, "score2": 0, "reviewer": "demo"},
            content_type="application/json",
        )
        self.assertEqual(bad.json()["code"], 40001)

        upcoming = Match.objects.filter(status="upcoming", format="bo3").order_by("id").first()
        denied_upcoming = self.client.post(
            "/api/matches/review/",
            data={"match_id": upcoming.id, "score1": 2, "score2": 1, "reviewer": "demo"},
            content_type="application/json",
        )
        self.assertEqual(denied_upcoming.json()["code"], 40001)

        forbidden = self.client.post(
            "/api/matches/review/",
            data={
                "match_id": match.id,
                "score1": 2,
                "score2": 0,
                "reviewer": "admin",
                "action": "approve",
            },
            content_type="application/json",
        )
        self.assertEqual(forbidden.status_code, 403)
        self.assertEqual(forbidden.json()["code"], 40301)
        self.assertEqual(forbidden.json()["message"], "无权限")
        self.assertEqual(MatchReview.objects.count(), 0)

        created = self.client.post(
            "/api/matches/review/",
            data={"match_id": match.id, "score1": 2, "score2": 1, "reviewer": "demo", "note": "小组赛复核"},
            content_type="application/json",
        )
        self.assertEqual(created.status_code, 200)
        self.assertEqual(created.json()["code"], 0)
        self.assertEqual(created.json()["data"]["status"], "pending")
        match.refresh_from_db()
        self.assertEqual((match.score1, match.score2), original_score)

        approved = self.client.post(
            "/api/matches/review/",
            data={
                "match_id": match.id,
                "score1": 2,
                "score2": 0,
                "reviewer": "admin",
                "action": "approve",
            },
            content_type="application/json",
            HTTP_X_ADMIN_TOKEN="test-review-token",
        )
        self.assertEqual(approved.json()["code"], 0)
        self.assertEqual(approved.json()["data"]["status"], "approved")
        match.refresh_from_db()
        self.assertEqual(match.score1, 2)
        self.assertEqual(match.score2, 0)
        self.assertEqual(match.status, "finished")

    def test_win_rates_sum_to_100(self):
        rate1, rate2 = Match.objects.values_list("win_rate1", "win_rate2").first()
        self.assertEqual(rate1 + rate2, Decimal("100.0"))

    def test_recommend_rule_fallback_and_validation(self):
        favorite = Team.objects.order_by("-ranking_points", "id").first()
        body = self.client.post(
            "/api/search/recommend/",
            data={"region": favorite.region, "favorite_team": favorite.short_name},
            content_type="application/json",
        )
        self.assertEqual(body.status_code, 200)
        payload = body.json()
        self.assertEqual(payload["code"], 0)
        data = payload["data"]
        self.assertEqual(data["engine"], "rule")
        self.assertTrue(data["items"])
        self.assertLessEqual(len(data["items"]), 3)
        first = data["items"][0]
        self.assertEqual(first["type"], "team")
        self.assertEqual(first["id"], favorite.id)
        self.assertIn("关注战队", first["reason"])
        self.assertIn("赛区匹配", first["reason"])

        bad_region = self.client.post(
            "/api/search/recommend/",
            data={"region": "MARS"},
            content_type="application/json",
        )
        self.assertEqual(bad_region.status_code, 400)
        self.assertEqual(bad_region.json()["code"], 40001)

        bad_type = self.client.post(
            "/api/search/recommend/",
            data=["not", "an", "object"],
            content_type="application/json",
        )
        self.assertEqual(bad_type.json()["code"], 40001)

    def test_recommend_llm_branch(self):
        team = Team.objects.order_by("-ranking_points", "id").first()
        with patch("apps.core.recommend.call_llm") as mocked:
            mocked.return_value = {
                "items": [{"id": team.id, "reason": "近期状态稳定", "score": 99.5}],
                "note": "mock",
            }
            response = self.client.post(
                "/api/search/recommend/",
                data={"region": team.region, "favorite_team": team.short_name},
                content_type="application/json",
            )
        data = response.json()["data"]
        self.assertEqual(data["engine"], "llm")
        self.assertEqual(data["items"][0]["id"], team.id)
        self.assertEqual(data["items"][0]["reason"], "近期状态稳定")
        mocked.assert_called_once()


    def test_maps_endpoint_and_real_map_assets(self):
        body = self.client.get("/api/maps/").json()
        self.assertEqual(body["code"], 0)
        data = body["data"]
        self.assertEqual(len(data["items"]), 8)
        self.assertEqual(data["total"], Match.objects.count())
        names = {item["name"] for item in data["items"]}
        self.assertEqual(names, {"Mirage", "Inferno", "Nuke", "Ancient", "Anubis", "Dust2", "Train", "Overpass"})
        public = Path(settings.BASE_DIR).parent / "frontend" / "public"
        for item in data["items"]:
            self.assertEqual(item["match_count"], Match.objects.filter(map_name=item["name"]).count())
            self.assertTrue(item["label"])
            self.assertTrue(item["name_cn"])
            self.assertTrue(item["icon"].startswith("/media/maps/"))
            self.assertTrue(item["radar"].startswith("/media/maps/"))
            self.assertTrue((public / item["icon"].lstrip("/")).is_file(), item["icon"])
            self.assertTrue((public / item["radar"].lstrip("/")).is_file(), item["radar"])

    def test_weapons_list_detail_and_assets(self):
        body = self.client.get("/api/weapons/").json()
        self.assertEqual(body["code"], 0)
        data = body["data"]
        self.assertEqual(data["all_total"], 55)
        self.assertEqual(data["total"], 55)
        self.assertEqual(data["gun_total"], 35)
        self.assertEqual(data["knife_total"], 20)
        self.assertEqual(len(data["categories"]), 9)  # 全部 + 8 个分类（含匕首）
        self.assertEqual(data["skin_total"], 2152)
        self.assertEqual(len(data["top_usage"]), 6)
        self.assertEqual(data["top_usage"][0]["slug"], "ak-47")

        ak = next(item for item in data["list"] if item["slug"] == "ak-47")
        self.assertEqual(ak["name"], "AK-47")
        self.assertEqual(ak["price"], 2700)
        self.assertEqual(ak["damage"], 36)
        self.assertEqual(ak["rpm"], 600)
        self.assertEqual(ak["magazine"], 30)
        self.assertEqual(ak["usage_rank"], 1)
        self.assertNotIn("skins", ak)
        self.assertEqual(ak["skin_count"], 61)

        # 分类筛选 + 排序 + 关键词
        rifles = self.client.get("/api/weapons/?category=rifle").json()["data"]
        self.assertEqual(rifles["total"], 7)
        cheapest = self.client.get("/api/weapons/?sort=price").json()["data"]["list"]
        self.assertEqual(cheapest[0]["price"], 200)
        # 匕首不可购买（price=0），价格升序时排在最后；枪械中 m249 最贵
        self.assertTrue(all(w["category"] == "knife" for w in cheapest[-20:]))
        self.assertEqual(cheapest[-21]["slug"], "m249")
        # 默认（使用率）排序：35 把枪在前，20 把匕首在后
        self.assertEqual(data["list"][0]["slug"], "ak-47")
        self.assertTrue(all(w["category"] == "knife" for w in data["list"][-20:]))
        self.assertEqual(data["list"][-20]["slug"], "karambit")
        fastest = self.client.get("/api/weapons/?sort=rpm").json()["data"]["list"]
        self.assertEqual(fastest[0]["slug"], "mp9")
        found = self.client.get("/api/weapons/?keyword=AWP").json()["data"]
        self.assertEqual([w["slug"] for w in found["list"]], ["awp"])
        bad_sort = self.client.get("/api/weapons/?sort=nope").json()
        self.assertEqual(bad_sort["code"], 40001)

        # 详情含皮肤、稀有度汇总与使用率 Top
        detail = self.client.get("/api/weapons/ak-47/").json()
        self.assertEqual(detail["code"], 0)
        weapon = detail["data"]
        self.assertEqual(len(weapon["skins"]), 61)
        self.assertEqual(weapon["skin_count"], 61)
        self.assertEqual(weapon["usage_total"], 35)
        self.assertGreaterEqual(len(weapon["rarities"]), 4)
        self.assertEqual(weapon["rarities"][0]["name"], "隐秘级")
        self.assertTrue(all(s["image"].startswith("/media/weapons/skins/") for s in weapon["skins"]))
        self.assertTrue(any(s["stattrak"] for s in weapon["skins"]))
        self.assertTrue(all(s["rarity"] and s["rarity_color"].startswith("#") for s in weapon["skins"]))
        self.assertTrue(any("传承" in s["name"] for s in weapon["skins"]))
        self.assertLessEqual(len(weapon["related"]), 4)
        self.assertTrue(all(item["category"] == "rifle" for item in weapon["related"]))

        # 静态资源：图标 + 抽检皮肤图
        public = Path(settings.BASE_DIR).parent / "frontend" / "public"
        for item in data["list"]:
            self.assertTrue(item["image"].startswith("/media/weapons/icons/"), item["slug"])
            self.assertTrue((public / item["image"].lstrip("/")).is_file(), item["image"])
        for skin in weapon["skins"][:10]:
            self.assertTrue((public / skin["image"].lstrip("/")).is_file(), skin["image"])

        # 宙斯电击枪为装备类单发武器
        zeus = self.client.get("/api/weapons/zeus/").json()["data"]
        self.assertEqual(zeus["category"], "equipment")
        self.assertEqual(zeus["damage"], 500)
        self.assertEqual(zeus["rpm"], 0)
        self.assertEqual(zeus["skin_count"], 7)

        missing = self.client.get("/api/weapons/not-a-gun/")
        self.assertEqual(missing.status_code, 404)
        self.assertEqual(missing.json()["code"], 40401)

    def test_agents_list_detail_and_assets(self):
        body = self.client.get("/api/agents/").json()
        self.assertEqual(body["code"], 0)
        data = body["data"]
        self.assertEqual(data["all_total"], 63)
        self.assertEqual(data["total"], 63)
        self.assertEqual(data["t_count"], 34)
        self.assertEqual(data["ct_count"], 29)
        self.assertEqual([(f["key"], f["count"]) for f in data["factions"]], [("", 63), ("T", 34), ("CT", 29)])
        self.assertEqual(len(data["rarities"]), 4)
        self.assertEqual([r["name"] for r in data["rarities"]], ["大师", "非凡", "卓越", "高级"])
        self.assertEqual(sum(r["count"] for r in data["rarities"]), 63)
        self.assertNotIn("description", data["list"][0])

        # 阵营筛选：T / CT 分开
        t_only = self.client.get("/api/agents/?faction=T").json()["data"]
        ct_only = self.client.get("/api/agents/?faction=CT").json()["data"]
        self.assertEqual(t_only["total"], 34)
        self.assertEqual(ct_only["total"], 29)
        self.assertTrue(all(a["faction"] == "T" and a["faction_label"] == "T 阵营" for a in t_only["list"]))
        self.assertTrue(all(a["faction"] == "CT" and a["faction_label"] == "CT 阵营" for a in ct_only["list"]))
        self.assertEqual(t_only["all_total"], 63)

        # 稀有度 + 关键词 + 排序
        masters = self.client.get("/api/agents/?rarity=大师").json()["data"]
        self.assertEqual(masters["total"], 16)
        self.assertTrue(all(a["rarity"] == "大师" for a in masters["list"]))
        swat = self.client.get("/api/agents/?keyword=特警").json()["data"]
        self.assertGreaterEqual(swat["total"], 3)
        self.assertTrue(all("特警" in (a["group"] + a["name"]) or "特警" in a["group_en"] for a in swat["list"]))
        by_faction = self.client.get("/api/agents/?sort=faction").json()["data"]["list"]
        self.assertEqual(by_faction[0]["faction"], "T")
        self.assertEqual(by_faction[-1]["faction"], "CT")
        bad = self.client.get("/api/agents/?faction=ALL")
        self.assertEqual(bad.status_code, 400)
        self.assertEqual(bad.json()["code"], 40001)

        # 详情
        sample = t_only["list"][0]
        detail = self.client.get("/api/agents/%s/" % sample["slug"]).json()
        self.assertEqual(detail["code"], 0)
        agent = detail["data"]
        self.assertEqual(agent["faction"], "T")
        self.assertTrue(agent["description"])
        self.assertTrue(agent["collection"])
        self.assertEqual(agent["faction_info"]["name"], "恐怖分子")
        self.assertEqual(agent["total"], 63)
        self.assertLessEqual(len(agent["related"]), 6)
        self.assertTrue(all(item["faction"] == "T" for item in agent["related"]))
        self.assertNotIn(sample["slug"], [item["slug"] for item in agent["related"]])

        # 资源：63 个头像文件且每条记录都有本地图片
        public = Path(settings.BASE_DIR).parent / "frontend" / "public"
        self.assertEqual(len(list((public / "media" / "agents").glob("*.webp"))), 63)
        for row in data["list"]:
            self.assertTrue(row["image"].startswith("/media/agents/"), row["slug"])
            self.assertTrue((public / row["image"].lstrip("/")).is_file(), row["image"])
        missing = self.client.get("/api/agents/not-an-agent/")
        self.assertEqual(missing.status_code, 404)
        self.assertEqual(missing.json()["code"], 40401)

    def test_players_use_real_local_avatars(self):
        body = self.client.get("/api/players/?page=1&size=100").json()
        self.assertEqual(body["code"], 0)
        rows = body["data"]["list"]
        self.assertEqual(len(rows), 100)
        public = Path(settings.BASE_DIR).parent / "frontend" / "public"
        for row in rows:
            self.assertTrue(row["avatar_url"].startswith("/media/players/"), row["nickname"])
            self.assertTrue(row["avatar_url"].endswith(".webp"))
            self.assertTrue((public / row["avatar_url"].lstrip("/")).is_file(), row["avatar_url"])
        by_nick = {row["nickname"]: row for row in rows}
        for nick in ("ZywOo", "donk", "s1mple", "NiKo", "m0NESY"):
            if nick in by_nick:
                self.assertNotIn("ui-avatars", by_nick[nick]["avatar_url"])

    def test_cors_for_frontend(self):
        response = self.client.get("/api/stats/overview/", HTTP_ORIGIN="http://localhost:5173")
        self.assertEqual(response["Access-Control-Allow-Origin"], "http://localhost:5173")

    def test_unhandled_exception_code(self):
        response = custom_exception_handler(RuntimeError("boom"), {})
        self.assertEqual(response.status_code, 500)
        self.assertEqual(response.data["code"], 50001)
        self.assertEqual(response.data["message"], "服务异常")
        self.assertIsNone(response.data["data"])


class MatchStateSyncTests(TestCase):
    """比赛状态按开赛时间自动推进：过期进行中/未开始 → 已结束，未来保持未开始。"""

    @classmethod
    def setUpTestData(cls):
        cls.team1 = Team.objects.create(name="Alpha", short_name="ALP", region="EU", country="瑞典", ranking_points=1000)
        cls.team2 = Team.objects.create(name="Beta", short_name="BET", region="EU", country="丹麦", ranking_points=900)
        cls.event = Event.objects.create(
            name="测试赛事",
            tier="A",
            prize_pool=100000,
            start_date=timezone.localdate() - timedelta(days=10),
            end_date=timezone.localdate() + timedelta(days=10),
            location="线上",
            status="ongoing",
        )

    def _make(self, start, status, score1=0, score2=0, series_format="bo3"):
        return Match.objects.create(
            event=self.event,
            team1=self.team1,
            team2=self.team2,
            start_time=start,
            format=series_format,
            status=status,
            score1=score1,
            score2=score2,
            win_rate1=Decimal("55.0"),
            win_rate2=Decimal("45.0"),
            map_name="Mirage",
            region="EU",
        )

    def _valid_final(self, match, score1, score2):
        need = {"bo1": 1, "bo3": 2, "bo5": 3}[match.format]
        high, low = max(score1, score2), min(score1, score2)
        return high == need and low < need and score1 != score2

    def test_yesterday_live_becomes_finished(self):
        now = timezone.now()
        stale_live = self._make(now - timedelta(hours=25), "live", 1, 1)
        stale_upcoming = self._make(now - timedelta(hours=20), "upcoming", 0, 0, "bo5")
        body = self.client.get("/api/matches/?status=live&size=100").json()["data"]
        self.assertNotIn(stale_live.id, [row["id"] for row in body["list"]])
        stale_live.refresh_from_db()
        stale_upcoming.refresh_from_db()
        self.assertEqual(stale_live.status, "finished")
        self.assertTrue(self._valid_final(stale_live, stale_live.score1, stale_live.score2))
        self.assertEqual(stale_upcoming.status, "finished")
        self.assertTrue(self._valid_final(stale_upcoming, stale_upcoming.score1, stale_upcoming.score2))

        finished = self.client.get("/api/matches/?status=finished&size=100").json()["data"]
        ids = [row["id"] for row in finished["list"]]
        self.assertIn(stale_live.id, ids)
        self.assertIn(stale_upcoming.id, ids)
        detail = self.client.get("/api/matches/%s/" % stale_live.id).json()["data"]
        self.assertEqual(detail["status"], "finished")
        self.assertEqual(detail["status_label"], "已结束")

    def test_running_live_stays_live_and_upcoming_starts(self):
        now = timezone.now()
        running = self._make(now - timedelta(hours=1), "live", 1, 0)
        starting = self._make(now - timedelta(minutes=10), "upcoming", 0, 0)
        future = self._make(now + timedelta(hours=3), "upcoming", 0, 0)
        live_rows = self.client.get("/api/matches/?status=live&size=100").json()["data"]["list"]
        live_ids = [row["id"] for row in live_rows]
        self.assertIn(running.id, live_ids)
        self.assertIn(starting.id, live_ids)
        self.assertNotIn(future.id, live_ids)
        running.refresh_from_db()
        starting.refresh_from_db()
        future.refresh_from_db()
        self.assertEqual((running.status, running.score1, running.score2), ("live", 1, 0))
        self.assertEqual((starting.status, starting.score1, starting.score2), ("live", 0, 0))
        self.assertEqual((future.status, future.score1, future.score2), ("upcoming", 0, 0))
        overview = self.client.get("/api/stats/overview/").json()["data"]
        self.assertEqual(overview["live_match_count"], 2)
        self.assertEqual(overview["upcoming_match_count"], 1)


class ScheduleApiTests(TestCase):
    """赛程接口：7 场真实赛程快照（12-17 ~ 12-19）+ 近半年站内赛事库比赛。"""

    @classmethod
    def setUpTestData(cls):
        call_command("seed_data")

    def test_schedule_list_matches_real_fixture(self):
        body = self.client.get("/api/schedule/").json()
        self.assertEqual(body["code"], 0)
        data = body["data"]
        self.assertEqual(data["total"], len(data["list"]))
        self.assertGreaterEqual(data["total"], 100)
        snapshot = [row for row in data["list"] if row["source"] == "snapshot"]
        history = [row for row in data["list"] if row["source"] == "database"]
        self.assertEqual(len(snapshot), 7)
        self.assertEqual(data["history_total"], len(history))
        self.assertEqual(len(snapshot) + len(history), data["total"])
        days = [row["start_time"][:10] for row in snapshot]
        self.assertEqual(days, ["2026-12-17", "2026-12-18", "2026-12-18", "2026-12-18", "2026-12-18", "2026-12-19", "2026-12-19"])
        names = [(row["team1"]["name"], row["team2"]["name"]) for row in snapshot]
        self.assertIn(("NEXVOID", "TYLOO"), names)
        self.assertIn(("FlyQuest", "Chinggis Warriors"), names)
        self.assertIn(("Lynn Vision", "100RA"), names)
        first = snapshot[0]
        self.assertEqual(first["status"], "finished")
        self.assertEqual((first["score1"], first["score2"]), (0, 2))
        self.assertEqual(first["team2"]["short_name"], "TYLOO")
        self.assertEqual(first["team2"]["logo_url"], "/media/teams/tyloo.webp")
        bo1 = [row for row in snapshot if row["format"] == "bo1"]
        self.assertEqual(len(bo1), 4)
        # 快照覆盖的 12-17 ~ 12-19 不再混入站内赛事库同一天的比赛
        snapshot_days = {row["start_time"][:10] for row in snapshot}
        self.assertFalse([row for row in history if row["start_time"][:10] in snapshot_days])
        for row in data["list"]:
            self.assertIn(row["status"], ("upcoming", "live", "finished"))
            self.assertTrue(row["status_label"])
            self.assertTrue(row["event_name"])
            self.assertTrue(row["team1"]["name"] and row["team2"]["name"])
        # 近半年覆盖：2026-07 ~ 2026-12 均有比赛，且缺省按开赛时间正序
        months = {row["start_time"][:7] for row in data["list"]}
        self.assertTrue({"2026-07", "2026-08", "2026-09", "2026-10", "2026-11", "2026-12"}.issubset(months))
        self.assertEqual([row["start_time"] for row in data["list"]], sorted(row["start_time"] for row in data["list"]))
        expected_since = (timezone.localtime() - timedelta(days=183)).date().isoformat()
        self.assertEqual(data["since"], expected_since)
        # 赛事聚合：快照 2 项 + 站内赛事库近半年赛事
        events = {event["id"]: event for event in data["events"]}
        self.assertEqual(events["zowie-extremesland-asia-2026"]["match_count"], 5)
        self.assertEqual(events["esl-challenger-asia-s52"]["match_count"], 2)
        self.assertEqual(len(data["events"]), 9)
        by_name = {event["name"]: event for event in data["events"]}
        self.assertIn(by_name["IEM Rio 2026"]["status"], ("upcoming", "ongoing"))
        self.assertEqual(by_name["IEM Rio 2026"]["match_count"], 15)
        self.assertEqual(by_name["IEM Cologne 2026"]["status"], "finished")
        self.assertEqual(by_name["IEM Cologne 2026"]["tier_label"], "S 级")

    def test_schedule_history_rows_and_team_matches(self):
        data = self.client.get("/api/schedule/").json()["data"]
        history = [row for row in data["list"] if row["source"] == "database"]
        self.assertGreaterEqual(len(history), 90)
        self.assertIsInstance(history[0]["id"], int)
        self.assertFalse(history[0]["external"])
        self.assertTrue(history[0]["event_location"])
        self.assertTrue(all(row["status"] in ("finished", "upcoming", "live") for row in history))
        # 按日期筛选可查到近半年历史场次
        july = self.client.get("/api/schedule/?date=2026-07-20").json()["data"]
        self.assertGreaterEqual(july["total"], 1)
        self.assertTrue(all(row["source"] == "database" for row in july["list"]))
        # 战队详情内嵌该队近半年比赛：站内赛事库 + 真实赛程快照，带胜负与对手
        vitality = Team.objects.get(short_name="Vitality")
        detail = self.client.get("/api/teams/%d/" % vitality.id).json()["data"]
        summary = detail["match_summary"]
        rows = detail["recent_matches"]
        self.assertGreaterEqual(summary["total"], 15)
        self.assertEqual(summary["total"], summary["finished"] + summary["upcoming"] + summary["live"])
        self.assertEqual(summary["wins"] + summary["losses"], summary["finished"])
        self.assertEqual(len(rows), min(30, summary["total"]))
        for row in rows:
            self.assertIn(row["result"], ("win", "loss", "upcoming", "live"))
            self.assertIn(row["team_side"], ("team1", "team2"))
            self.assertTrue(row["opponent"]["name"])
            self.assertIn("event_name", row)
            self.assertIn("result_label", row)
        finished = [row for row in rows if row["status"] == "finished"]
        self.assertTrue(finished)
        first = finished[0]
        self.assertEqual(first["result"], "win" if first["team_score"] > first["opponent_score"] else "loss")
        # 点击同一场比赛可进入详情（站内赛事库走 /api/matches/{id}/）
        click = self.client.get("/api/matches/%d/" % first["id"]).json()
        self.assertEqual(click["code"], 0)
        self.assertEqual(click["data"]["id"], first["id"])
        # TYLOO 同时包含真实赛程快照里的比赛，点击走 /api/schedule/{id}/
        tyloo = Team.objects.get(short_name="TYLOO")
        tdata = self.client.get("/api/teams/%d/" % tyloo.id).json()["data"]
        snapshot_rows = [row for row in tdata["recent_matches"] if row["source"] == "snapshot"]
        self.assertGreaterEqual(len(snapshot_rows), 3)
        rs = [row for row in snapshot_rows if row["id"] == "rs-20261218-esl-exalter-tyloo"][0]
        self.assertEqual(rs["result"], "win")
        self.assertEqual((rs["team_score"], rs["opponent_score"]), (3, 2))
        rs_detail = self.client.get("/api/schedule/%s/" % rs["id"]).json()
        self.assertEqual(rs_detail["code"], 0)

    def test_schedule_filters_and_detail(self):
        finished = self.client.get("/api/schedule/?status=finished").json()["data"]
        self.assertGreaterEqual(finished["total"], 4)
        self.assertTrue(all(row["status"] == "finished" for row in finished["list"]))
        day = self.client.get("/api/schedule/?date=2026-12-17").json()["data"]
        self.assertEqual(day["total"], 1)
        detail = self.client.get("/api/schedule/rs-20261218-extremesland-flyquest-cw/").json()["data"]
        self.assertEqual((detail["score1"], detail["score2"]), (2, 0))
        self.assertEqual(detail["status_label"], "已结束")
        self.assertEqual(detail["stats"], [])
        # 选手战绩对比（逐图 + 全场）与 B 站官方直播链接
        ps = detail["player_stats"]
        self.assertEqual(ps["source"], "HLTV / 虎扑电竞")
        self.assertEqual([m["name"] for m in ps["maps"]], ["Ancient", "Dust2"])
        self.assertEqual((ps["maps"][0]["score1"], ps["maps"][0]["score2"]), (13, 9))
        self.assertEqual(len(ps["all"]["team1"]), 5)
        self.assertEqual(len(ps["all"]["team2"]), 5)
        self.assertEqual(ps["all"]["rounds"], 36)
        top = ps["all"]["team1"][0]
        self.assertEqual((top["name"], top["k"], top["d"]), ("nettik", 43, 20))
        self.assertEqual([m["name"] for m in detail["map_scores"]], ["Ancient", "Dust2"])
        self.assertIn("live.bilibili.com/21622811", detail["stream"]["url"])
        self.assertIn("哔哩哔哩", detail["stream"]["label"])
        missing = self.client.get("/api/schedule/rs-not-exist/")
        self.assertEqual(missing.status_code, 404)
        self.assertEqual(missing.json()["code"], 40401)
        root = self.client.get("/api/").json()["data"]
        self.assertIn("GET /api/schedule/", root["endpoints"])
        self.assertIn("GET /api/community/posts/", root["endpoints"])
        self.assertEqual(len(root["endpoints"]), 39)

    def test_schedule_detail_bo3_and_bo5_player_stats(self):
        # 12-17 ESL：NEXVOID 0:2 TYLOO，两图逐图 K/D/A + 全场汇总
        d1 = self.client.get("/api/schedule/rs-20261217-esl-nexvoid-tyloo/").json()["data"]
        ps1 = d1["player_stats"]
        self.assertEqual([m["name"] for m in ps1["maps"]], ["Ancient", "Cache"])
        self.assertEqual((ps1["maps"][0]["score1"], ps1["maps"][0]["score2"]), (11, 13))
        self.assertEqual(ps1["all"]["rounds"], 42)
        series = {row["name"]: row for row in ps1["all"]["team2"]}
        self.assertEqual((series["JamYoung"]["k"], series["JamYoung"]["d"], series["JamYoung"]["a"]), (48, 31, 8))
        self.assertEqual(series["JamYoung"]["adr"], 119.1)
        self.assertEqual(len(ps1["maps"][1]["team1"]), 5)
        # 12-18 ESL BO5 决赛：含逐图比分（含进行中的图五）与全场 4 图汇总
        # 选手头像：真实选手映射到本地 /media/players/*.webp；无公开照片的选手为 null
        self.assertTrue(all(row["avatar_url"].startswith("/media/players/") for row in ps1["all"]["team2"]))
        self.assertTrue(all(row["avatar_url"].startswith("/media/players/") for row in ps1["all"]["team1"]))
        self.assertEqual(ps1["all"]["team2"][0]["avatar_url"], "/media/players/jamyoung.webp")
        d2 = self.client.get("/api/schedule/rs-20261218-esl-exalter-tyloo/").json()["data"]
        ps2 = d2["player_stats"]
        self.assertIsNone(ps2["all"]["team1"][3]["avatar_url"]) if ps2["all"]["team1"][3]["name"] == "Bloody" else None
        self.assertEqual(ps2["maps"][3]["team1"][0]["avatar_url"], "/media/players/shadiy.webp")
        self.assertEqual(len(ps2["maps"]), 5)
        self.assertTrue(ps2["maps"][-1]["live"])
        self.assertEqual(ps2["maps"][-1]["name"], "Inferno")
        self.assertEqual(ps2["all"]["rounds"], 87)
        self.assertEqual(sum(row["k"] for row in ps2["all"]["team2"]), 306)
        self.assertEqual(sum(row["k"] for row in ps2["all"]["team1"]), 287)
        self.assertTrue(d2["stream"]["url"].startswith("https://live.bilibili.com/"))
        # 12-19 未开赛：给首发阵容，没有战绩
        d3 = self.client.get("/api/schedule/rs-20261219-extremesland-lv-100ra/").json()["data"]
        self.assertNotIn("all", d3["player_stats"])
        self.assertEqual(d3["player_stats"]["lineup"]["team1"][0], "z4KR")
        self.assertEqual(d3["player_stats"]["lineup_avatars"]["team1"]["z4KR"], "/media/players/z4kr.webp")
        self.assertEqual(d3["player_stats"]["lineup_avatars"]["team2"]["Aceari"], "/media/players/aceari.webp")
        self.assertEqual(d3["player_stats"]["lineup_avatars"]["team2"]["anotherrr"], "/media/players/anotherrr.webp")
        # 状态随当前时间自动推进（快照 12-19 12:00 开赛 BO1，1.5 小时后收口为已结束）
        start = datetime.fromisoformat("2026-12-19T12:00:00+08:00")
        end = start + timedelta(hours=1, minutes=30)
        now = timezone.now()
        expected_status = "upcoming" if now < start else ("live" if now < end else "finished")
        self.assertEqual(d3["status"], expected_status)

    def test_schedule_player_avatar_files_exist(self):
        """真实赛程选手的头像文件必须真实存在（除无公开照片的 Bloody 外全部有本地照片）。"""
        public = Path(settings.BASE_DIR).parent / "frontend" / "public"
        stats = json.loads((Path(settings.BASE_DIR) / "apps" / "core" / "data" / "real_match_stats.json").read_text(encoding="utf-8"))
        names = set()
        for m in stats["matches"].values():
            for side in ("team1", "team2"):
                if "all" in m:
                    names.update(p["name"] for p in m["all"][side])
                if "lineup" in m:
                    names.update(m["lineup"][side])
        self.assertIn("Bloody", names)
        for mid in stats["matches"]:
            detail = self.client.get(f"/api/schedule/{mid}/").json()["data"]
            ps = detail["player_stats"]
            if ps.get("all"):
                for side in ("team1", "team2"):
                    for row in ps["all"][side]:
                        if row["name"] == "Bloody":
                            self.assertIsNone(row["avatar_url"])
                            continue
                        self.assertTrue(row["avatar_url"], row["name"])
                        self.assertTrue((public / row["avatar_url"].lstrip("/")).is_file(), row["avatar_url"])
            if ps.get("lineup_avatars"):
                for side, mapping in ps["lineup_avatars"].items():
                    for name, url in mapping.items():
                        self.assertTrue(url, name)
                        self.assertTrue((public / url.lstrip("/")).is_file(), url)


class PredictUtilityTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_data")

    def test_predict_validation_and_basic(self):
        missing = self.client.get("/api/predict/")
        self.assertEqual(missing.status_code, 400)
        self.assertEqual(missing.json()["code"], 40001)
        same = self.client.get("/api/predict/?team1=1&team2=1")
        self.assertEqual(same.status_code, 400)
        self.assertEqual(same.json()["code"], 40001)
        bad = self.client.get("/api/predict/?team1=abc&team2=2")
        self.assertEqual(bad.status_code, 400)
        unknown = self.client.get("/api/predict/?team1=9999&team2=2")
        self.assertEqual(unknown.status_code, 404)
        self.assertEqual(unknown.json()["code"], 40401)

        body = self.client.get("/api/predict/?team1=1&team2=2").json()
        self.assertEqual(body["code"], 0)
        data = body["data"]
        self.assertEqual(data["team1"]["id"], 1)
        self.assertEqual(data["team2"]["id"], 2)
        self.assertAlmostEqual(data["win_rate1"] + data["win_rate2"], 100.0, places=1)
        self.assertGreaterEqual(data["win_rate1"], 8)
        self.assertLessEqual(data["win_rate1"], 92)
        self.assertIn(data["predicted_score"], ("2:0", "2:1", "1:2", "0:2"))
        self.assertIn(data["predicted_winner"]["id"], (1, 2))
        self.assertEqual(len(data["factors"]), 5 if data["h2h"]["total"] else 4)
        self.assertEqual(data["sample"]["matches"], Match.objects.filter(status="finished").count())
        self.assertIn("method", data)
        self.assertIn("explanation", data)
        # 同参数结果稳定
        again = self.client.get("/api/predict/?team1=1&team2=2").json()["data"]
        self.assertEqual(again["win_rate1"], data["win_rate1"])

    def test_predict_h2h_and_underdog(self):
        sample = (
            Match.objects.filter(status="finished")
            .order_by("-start_time")
            .first()
        )
        data = self.client.get(f"/api/predict/?team1={sample.team1_id}&team2={sample.team2_id}").json()["data"]
        h2h = data["h2h"]
        self.assertGreaterEqual(h2h["total"], 1)
        self.assertEqual(h2h["team1_wins"] + h2h["team2_wins"], h2h["total"])
        self.assertTrue(any(row["key"] == "h2h" for row in data["factors"]))
        self.assertGreater(data["h2h_weight"], 0)
        # 强弱互换后胜率互补
        swapped = self.client.get(f"/api/predict/?team1={sample.team2_id}&team2={sample.team1_id}").json()["data"]
        self.assertAlmostEqual(data["win_rate1"], swapped["win_rate2"], places=1)
        self.assertAlmostEqual(data["win_rate2"], swapped["win_rate1"], places=1)
        # 低积分队 vs 榜首：强队胜率更高
        top = Team.objects.order_by("-ranking_points").first()
        low = Team.objects.order_by("ranking_points").first()
        pred = self.client.get(f"/api/predict/?team1={top.id}&team2={low.id}").json()["data"]
        self.assertGreater(pred["win_rate1"], 50)

    def test_map_utilities_payload(self):
        body = self.client.get("/api/maps/utilities/").json()
        self.assertEqual(body["code"], 0)
        data = body["data"]
        self.assertEqual(data["total"], 8)
        slugs = [item["slug"] for item in data["items"]]
        self.assertEqual(slugs, ["mirage", "inferno", "nuke", "ancient", "anubis", "dust2", "train", "overpass"])
        for item in data["items"]:
            self.assertGreaterEqual(item["callout_count"], 4, item["slug"])
            self.assertGreaterEqual(item["utility_count"], 8, item["slug"])
            for callout in item["callouts"]:
                self.assertTrue(0 < callout["x"] < 1 and 0 < callout["y"] < 1, callout["id"])
                self.assertTrue(callout["utilities"], callout["id"])
                # 道具教学视频：每个点位至少 1 条，type 对应 烟 / 闪 / 火 / 雷 / 综合
                self.assertGreaterEqual(len(callout["tutorials"]), 1, callout["id"])
                self.assertEqual(callout["tutorial_count"], len(callout["tutorials"]), callout["id"])
                for tut in callout["tutorials"]:
                    self.assertIn(tut["type"], ("all", "smoke", "flash", "molotov", "he"), callout["id"])
                    self.assertTrue(tut["label"], callout["id"])
                    self.assertEqual(tut["platform"], "bilibili", callout["id"])
                    self.assertTrue(tut["bvid"].startswith("BV"), callout["id"])
                    self.assertIn(tut["bvid"], tut["embed"], callout["id"])
                    self.assertIn("player.bilibili.com/player.html", tut["embed"], callout["id"])
                    self.assertTrue(tut["title"] and tut["author"], callout["id"])
                    self.assertGreater(tut["duration"], 0, callout["id"])
                    self.assertTrue(tut["url"].startswith("https://www.bilibili.com/video/"), callout["id"])
                for utility in callout["utilities"]:
                    self.assertIn(utility["type"], ("smoke", "flash", "molotov", "he"))
                    self.assertIn(utility["side"], ("T", "CT"))
                    self.assertTrue(utility["name"] and utility["desc"])
        mirage = data["items"][0]
        self.assertEqual(mirage["slug"], "mirage")
        self.assertEqual(mirage["callout_count"], 5)
        self.assertEqual(mirage["callouts"][0]["name"], "A 包点")
        self.assertTrue(data["highlight_note"])
        self.assertTrue(data["video_note"])
        self.assertEqual(data["video_total"], 40)
        # 每个点位另挂 B 站道具教学视频（v1.32.0）：40 个点位全覆盖
        self.assertTrue(data["tutorial_note"])
        self.assertGreaterEqual(data["tutorial_total"], 40)
        self.assertEqual(sum(i["tutorial_count"] for i in data["items"]), data["tutorial_total"])
        # 每个点位都带选手操作锦集：5 条/图 × 8 图 = 40 条
        ids = set()
        for item in data["items"]:
            self.assertEqual(item["highlight_count"], 5, item["slug"])
            for callout in item["callouts"]:
                self.assertEqual(len(callout["highlights"]), 1, callout["id"])
                for clip in callout["highlights"]:
                    self.assertNotIn(clip["id"], ids)
                    ids.add(clip["id"])
                    for key in ("player", "team", "role", "title", "tag", "weapon", "situation"):
                        self.assertTrue(clip[key], (clip["id"], key))
                    self.assertGreaterEqual(clip["duration"], 4000)
                    self.assertGreaterEqual(len(clip["steps"]), 3, clip["id"])
                    self.assertEqual(clip["actors"][0]["side"], "star")
                    self.assertEqual(clip["actors"][0]["label"], clip["player"])
                    for actor in clip["actors"]:
                        self.assertIn(actor["side"], ("star", "enemy", "mate"))
                        for t, dx, dy in actor["path"]:
                            self.assertTrue(0 <= t <= 1, (clip["id"], t))
                            self.assertTrue(-0.2 <= dx <= 0.2 and -0.2 <= dy <= 0.2, (clip["id"], dx, dy))
                    self.assertTrue(clip["events"], clip["id"])
                    for event in clip["events"]:
                        self.assertIn(event["type"], ("smoke", "flash", "molotov", "he", "kill"))
                        self.assertTrue(0 <= event["t"] <= 1, (clip["id"], event["t"]))
                        if event["type"] == "kill":
                            self.assertEqual(clip["actors"][event["target"]]["side"], "enemy", clip["id"])
                            self.assertTrue(abs(event["x"]) <= 0.2 and abs(event["y"]) <= 0.2, clip["id"])
                    video = clip.get("video") or {}
                    self.assertEqual(video.get("platform"), "bilibili", clip["id"])
                    self.assertTrue(video.get("bvid", "").startswith("BV"), clip["id"])
                    self.assertIn(video["bvid"], video.get("embed", ""), clip["id"])
                    self.assertIn("player.bilibili.com/player.html", video.get("embed", ""), clip["id"])
                    self.assertTrue(video.get("title") and video.get("author"), clip["id"])
                    self.assertGreater(video.get("duration", 0), 0, clip["id"])
                    self.assertTrue(video.get("url", "").startswith("https://www.bilibili.com/video/"), clip["id"])
        self.assertEqual(len(ids), 40)
        self.assertEqual(mirage["callouts"][0]["highlights"][0]["player"], "ZywOo")
        self.assertEqual(mirage["callouts"][0]["highlights"][0]["title"], "A 点 1v2 残局：三箱拉枪线")
        # 原 /api/maps/ 保持 8 张
        maps = self.client.get("/api/maps/").json()["data"]
        self.assertEqual(len(maps["items"]), 8)
        self.assertGreater(maps["total"], 0)

    def test_root_lists_new_endpoints(self):
        root = self.client.get("/api/").json()["data"]
        self.assertIn("GET /api/predict/?team1=&team2=", root["endpoints"])
        self.assertIn("GET /api/maps/utilities/", root["endpoints"])
        self.assertIn("POST /api/community/posts/<id>/like/".replace("<id>", "{id}"), root["endpoints"])
        self.assertIn("GET /api/weapons/options/", root["endpoints"])
        self.assertIn("GET /api/bp/?team1=&team2=&fmt=bo3", root["endpoints"])
        self.assertIn("GET /api/live/", root["endpoints"])
        self.assertEqual(len(root["endpoints"]), 39)

class CommunityApiTests(TestCase):
    """v1.21.0 社区落库：帖子 / 评论 / 点赞跨设备同步（不再只存浏览器 localStorage）。"""

    @classmethod
    def setUpTestData(cls):
        call_command("seed_data")
        cls.device_a = "device-aaaaaaaa"
        cls.device_b = "device-bbbbbbbb"

    def _list(self, client_id="", **params):
        query = {"size": 50}
        if client_id:
            query["client_id"] = client_id
        query.update(params)
        return self.client.get("/api/community/posts/", query)

    def _post(self, url, payload):
        return self.client.post(url, data=payload, content_type="application/json")

    def _new_post(self, client_id, author="小青大王", title="大家好能看到我的帖子吗"):
        return self._post(
            "/api/community/posts/",
            {
                "client_id": client_id,
                "author": author,
                "category": "闲聊",
                "title": title,
                "content": "这是一条用于验证社区跨设备同步的测试帖子。",
            },
        )

    def test_seed_posts_listed_with_comments_and_likes(self):
        body = self._list(self.device_a).json()
        self.assertEqual(body["code"], 0)
        data = body["data"]
        self.assertEqual(data["total"], 6)
        self.assertEqual(data["page"], 1)
        items = data["list"]
        self.assertEqual(len(items), 6)
        first = items[0]
        self.assertEqual(first["author"], "赛事观察员")
        self.assertEqual(first["likeCount"], 128)
        self.assertFalse(first["liked"])
        self.assertFalse(first["own"])
        self.assertEqual(first["commentCount"], 2)
        self.assertEqual(first["comments"][0]["author"], "夜猫子")
        self.assertEqual(first["attachment"]["type"], "match")
        self.assertEqual(first["attachment"]["id"], 356)
        self.assertIsNotNone(first["createdAt"])

        events = self._list(category="赛事").json()["data"]
        self.assertEqual(events["total"], 2)
        self.assertTrue(all(row["category"] == "赛事" for row in events["list"]))

        page = self.client.get("/api/community/posts/").json()["data"]
        self.assertEqual(page["size"], 20)
        self.assertEqual(self._list(category="不存在").status_code, 400)
        self.assertEqual(self._list(page=99).status_code, 400)
        self.assertEqual(self._list(size=101).status_code, 400)

    def test_post_create_and_cross_device_visibility(self):
        created = self._new_post(self.device_a)
        self.assertEqual(created.status_code, 201)
        post = created.json()["data"]
        self.assertTrue(post["own"])
        self.assertEqual(post["likeCount"], 0)
        self.assertEqual(post["level"], "社区新锐")
        post_id = post["id"]

        # 设备 A 自己看到「我的帖子」置顶
        a_items = self._list(self.device_a).json()["data"]["list"]
        self.assertEqual(a_items[0]["id"], post_id)
        self.assertTrue(a_items[0]["own"])
        # 设备 B 也能看到同一条帖子（旧版存 localStorage 时 B 根本看不到）
        b_items = self._list(self.device_b).json()["data"]["list"]
        self.assertEqual(b_items[0]["id"], post_id)
        self.assertEqual(b_items[0]["author"], "小青大王")
        self.assertFalse(b_items[0]["own"])
        self.assertEqual(self._list().json()["data"]["total"], 7)

        # 校验：标题过短 / 正文过短 / 分类非法 / 缺 client_id / client_id 非法
        self.assertEqual(self._new_post(self.device_a, title="短").status_code, 400)
        bad_content = self._post(
            "/api/community/posts/",
            {"client_id": self.device_a, "author": "A", "category": "闲聊", "title": "标题够长了吗", "content": "太短"},
        )
        self.assertEqual(bad_content.status_code, 400)
        self.assertEqual(bad_content.json()["code"], 40001)
        bad_category = self._post(
            "/api/community/posts/",
            {"client_id": self.device_a, "author": "A", "category": "灌水", "title": "标题够长了吗", "content": "正文内容写得足够长"},
        )
        self.assertEqual(bad_category.status_code, 400)
        no_client = self._post(
            "/api/community/posts/",
            {"author": "A", "category": "闲聊", "title": "标题够长了吗", "content": "正文内容写得足够长"},
        )
        self.assertEqual(no_client.status_code, 400)
        self.assertEqual(no_client.json()["code"], 40001)
        bad_client = self._new_post("bad id!!")
        self.assertEqual(bad_client.status_code, 400)

    def test_comment_sync_between_devices(self):
        post_id = self._new_post(self.device_a).json()["data"]["id"]
        url = "/api/community/posts/%d/comments/" % post_id
        resp = self._post(url, {"client_id": self.device_b, "author": "路过的观众B", "text": "B 设备来留言了，A 快看看"})
        self.assertEqual(resp.status_code, 201)
        data = resp.json()["data"]
        self.assertTrue(data["comment"]["own"])
        self.assertEqual(data["commentCount"], 1)

        # 设备 A 刷新列表即可看到设备 B 的留言
        row = next(item for item in self._list(self.device_a).json()["data"]["list"] if item["id"] == post_id)
        self.assertEqual(row["commentCount"], 1)
        self.assertEqual(row["comments"][0]["author"], "路过的观众B")
        self.assertEqual(row["comments"][0]["text"], "B 设备来留言了，A 快看看")
        self.assertFalse(row["comments"][0]["own"])
        self.assertTrue(row["own"])
        # 设备 B 看自己的留言 own=True
        row_b = next(item for item in self._list(self.device_b).json()["data"]["list"] if item["id"] == post_id)
        self.assertTrue(row_b["comments"][0]["own"])
        # 未带 client_id 的匿名列表也能看到留言（评论 own=False）
        row_guest = next(item for item in self._list().json()["data"]["list"] if item["id"] == post_id)
        self.assertEqual(row_guest["commentCount"], 1)
        self.assertFalse(row_guest["comments"][0]["own"])

        # 给官方种子帖留言同样落库
        seed_id = next(item["id"] for item in self._list().json()["data"]["list"] if item["author"] == "图池研究所")
        seed_resp = self._post(
            "/api/community/posts/%d/comments/" % seed_id,
            {"client_id": self.device_a, "author": "小青大王", "text": "学到了"},
        )
        self.assertEqual(seed_resp.status_code, 201)
        self.assertEqual(seed_resp.json()["data"]["commentCount"], 1)

        # 校验：空评论 400、帖子不存在 404
        empty = self._post(url, {"client_id": self.device_b, "author": "B", "text": "   "})
        self.assertEqual(empty.status_code, 400)
        missing = self._post("/api/community/posts/99999/comments/", {"client_id": self.device_b, "author": "B", "text": "hi"})
        self.assertEqual(missing.status_code, 404)
        self.assertEqual(missing.json()["code"], 40401)

    def test_like_toggle_and_persistence(self):
        seed_id = next(item["id"] for item in self._list().json()["data"]["list"] if item["author"] == "赛事观察员")
        url = "/api/community/posts/%d/like/" % seed_id
        first = self._post(url, {"client_id": self.device_a}).json()["data"]
        self.assertTrue(first["liked"])
        self.assertEqual(first["likeCount"], 129)

        row_a = next(item for item in self._list(self.device_a).json()["data"]["list"] if item["id"] == seed_id)
        self.assertTrue(row_a["liked"])
        self.assertEqual(row_a["likeCount"], 129)
        row_b = next(item for item in self._list(self.device_b).json()["data"]["list"] if item["id"] == seed_id)
        self.assertFalse(row_b["liked"])
        self.assertEqual(row_b["likeCount"], 129)

        second = self._post(url, {"client_id": self.device_b}).json()["data"]
        self.assertTrue(second["liked"])
        self.assertEqual(second["likeCount"], 130)

        cancel = self._post(url, {"client_id": self.device_a}).json()["data"]
        self.assertFalse(cancel["liked"])
        self.assertEqual(cancel["likeCount"], 129)

        missing = self._post("/api/community/posts/99999/like/", {"client_id": "device-x"})
        self.assertEqual(missing.status_code, 404)
        self.assertEqual(self._post(url, {}).status_code, 400)

    def test_community_only_seed_keeps_user_content(self):
        post_id = self._new_post(self.device_a).json()["data"]["id"]
        self._post(
            "/api/community/posts/%d/comments/" % post_id,
            {"client_id": self.device_b, "author": "路过的观众B", "text": "先留个言"},
        )
        call_command("seed_data", "--community-only")
        rows = self._list(self.device_a).json()["data"]["list"]
        self.assertEqual(len(rows), 7)
        self.assertEqual(sum(1 for row in rows if row["author"] == "赛事观察员"), 1)
        mine = next(row for row in rows if row["id"] == post_id)
        self.assertEqual(mine["commentCount"], 1)

        # 完整重建业务数据也不清空社区帖子与评论
        call_command("seed_data")
        rows = self._list(self.device_a).json()["data"]["list"]
        self.assertEqual(len(rows), 7)
        mine = next(row for row in rows if row["id"] == post_id)
        self.assertEqual(mine["commentCount"], 1)
        self.assertEqual(self._list().json()["data"]["list"][0]["author"], "小青大王")


class KnifeAndLoadoutTests(TestCase):
    """v1.22.0 匕首（近战武器）与皮肤参考估价、自定义橱窗选项接口。"""

    def test_knife_category_and_lists(self):
        body = self.client.get("/api/weapons/?category=knife").json()
        self.assertEqual(body["code"], 0)
        data = body["data"]
        self.assertEqual(data["total"], 20)
        self.assertEqual(data["knife_total"], 20)
        self.assertEqual(data["all_total"], 55)
        self.assertEqual(data["gun_total"], 35)
        self.assertEqual(data["skin_total"], 2152)
        self.assertIn("price_note", data)
        cats = {item["key"]: item["count"] for item in data["categories"]}
        self.assertEqual(cats["knife"], 20)
        self.assertEqual(cats[""], 55)
        self.assertEqual(len(cats), 9)
        self.assertEqual([w["slug"] for w in data["list"][:3]], ["karambit", "butterfly-knife", "m9-bayonet"])
        for weapon in data["list"]:
            self.assertEqual(weapon["category"], "knife")
            self.assertEqual(weapon["category_label"], "匕首")
            self.assertEqual(weapon["price"], 0)
            self.assertEqual(weapon["usage"], 0)
            self.assertEqual(weapon["usage_rank"], 0)
            self.assertGreaterEqual(weapon["skin_count"], 19)
            self.assertGreater(weapon["price_min"], 0)
            self.assertGreaterEqual(weapon["price_max"], weapon["price_min"])
            self.assertEqual(weapon["image"], "/media/weapons/icons/%s.webp" % weapon["slug"])

        found = self.client.get("/api/weapons/?keyword=蝴蝶").json()["data"]
        self.assertEqual([w["slug"] for w in found["list"]], ["butterfly-knife"])

        public = Path(settings.BASE_DIR).parent / "frontend" / "public"
        for weapon in data["list"]:
            self.assertTrue((public / weapon["image"].lstrip("/")).is_file(), weapon["image"])

    def test_knife_detail_and_prices(self):
        detail = self.client.get("/api/weapons/karambit/").json()["data"]
        self.assertTrue(detail["is_knife"])
        self.assertEqual(detail["category"], "knife")
        self.assertEqual(detail["skin_count"], 41)
        self.assertEqual(len(detail["skins"]), 41)
        self.assertTrue(all(s["price"] > 0 for s in detail["skins"]))
        self.assertEqual(detail["price_min"], min(s["price"] for s in detail["skins"]))
        self.assertEqual(detail["price_max"], max(s["price"] for s in detail["skins"]))
        self.assertTrue(any("虎牙" in s["name"] for s in detail["skins"]))
        # 匕首不参与枪械使用率 Top，也没有枪械数值
        top_usage = self.client.get("/api/weapons/").json()["data"]["top_usage"]
        self.assertEqual(detail["usage_top"], top_usage)
        self.assertTrue(all(item["rank"] > 0 for item in detail["usage_top"]))
        self.assertEqual(detail["usage_total"], 35)
        self.assertEqual(detail["damage"], 0)
        self.assertEqual(detail["rpm"], 0)
        self.assertEqual(detail["magazine"], 0)
        self.assertTrue(all(item["category"] == "knife" for item in detail["related"]))
        self.assertTrue(all(item["slug"] != "karambit" for item in detail["related"]))
        public = Path(settings.BASE_DIR).parent / "frontend" / "public"
        for skin in detail["skins"][:12]:
            self.assertTrue((public / skin["image"].lstrip("/")).is_file(), skin["image"])

        ak = self.client.get("/api/weapons/ak-47/").json()["data"]
        self.assertFalse(ak["is_knife"])
        self.assertEqual(ak["skin_count"], 61)
        self.assertTrue(all(s["price"] > 0 for s in ak["skins"]))
        self.assertEqual(ak["price_min"], min(s["price"] for s in ak["skins"]))
        self.assertIn("price_note", ak)
        secret = [s["price"] for s in ak["skins"] if s["rarity"] == "隐秘级"]
        mil = [s["price"] for s in ak["skins"] if s["rarity"] == "军规级"]
        self.assertGreater(min(secret), max(mil))

    def test_weapon_options_for_custom_loadout(self):
        body = self.client.get("/api/weapons/options/").json()
        self.assertEqual(body["code"], 0)
        data = body["data"]
        self.assertEqual(data["total_weapons"], 55)
        self.assertEqual(data["total_skins"], 2152)
        self.assertEqual([s["key"] for s in data["slots"]], ["primary", "secondary", "melee"])
        slots = {s["key"]: s for s in data["slots"]}
        self.assertIn("knife", slots["melee"]["categories"])
        self.assertIn("pistol", slots["secondary"]["categories"])
        self.assertIn("rifle", slots["primary"]["categories"])
        self.assertNotIn("knife", slots["primary"]["categories"])
        self.assertIn("price_note", data)
        weapons = data["weapons"]
        self.assertEqual(len(weapons), 55)
        self.assertEqual(sum(len(w["skins"]) for w in weapons), 2152)
        by_slug = {w["slug"]: w for w in weapons}
        self.assertIn("karambit", by_slug)
        self.assertTrue(by_slug["karambit"]["is_knife"])
        self.assertEqual(by_slug["karambit"]["category"], "knife")
        self.assertEqual(len(by_slug["karambit"]["skins"]), 41)
        for weapon in weapons:
            self.assertTrue(weapon["skins"], weapon["slug"])
            for skin in weapon["skins"]:
                self.assertTrue(
                    {"id", "name", "pattern", "image", "rarity", "rarity_color", "rarity_rank", "price"} <= set(skin)
                )
                self.assertGreater(skin["price"], 0, skin["id"])
        primary = [w for w in weapons if w["category"] in slots["primary"]["categories"]]
        secondary = [w for w in weapons if w["category"] in slots["secondary"]["categories"]]
        melee = [w for w in weapons if w["category"] in slots["melee"]["categories"]]
        self.assertEqual(len(primary), 24)
        self.assertEqual(len(secondary), 10)
        self.assertEqual(len(melee), 20)
        self.assertEqual(len(primary) + len(secondary) + len(melee), 54)
        self.assertEqual(self.client.get("/api/weapons/options/").status_code, 200)
        self.assertEqual(self.client.get("/api/weapons/not-a-knife/").status_code, 404)

class CurrentRosterTests(TestCase):
    """v1.23.0：按 2026-12-19 HLTV / Liquipedia 核对的现役名单（纠正旧的过时阵容）。"""

    @classmethod
    def setUpTestData(cls):
        call_command("seed_data")
        cls.public = Path(settings.BASE_DIR).parent / "frontend" / "public"

    def _names(self, short, status="active"):
        team = Team.objects.get(short_name=short)
        return set(team.players.filter(status=status).values_list("nickname", flat=True))

    def test_falcons_and_navi_current_rosters(self):
        # 截图反馈的 Falcons：现役只剩 NiKo / TeSeS / m0NESY，karrigan 与 kyousuke 在替补席
        self.assertEqual(self._names("Falcons"), {"NiKo", "TeSeS", "m0NESY"})
        self.assertEqual(self._names("Falcons", "benched"), {"karrigan", "kyousuke"})
        self.assertFalse(Player.objects.filter(team__short_name="Falcons", nickname__in=["degster", "Magisk", "kyxsan"]).exists())
        # NaVi：不再是 s1mple / jL 那套阵容
        self.assertEqual(self._names("NaVi"), {"b1t", "Aleksib", "iM", "w0nderful", "makazze"})
        self.assertFalse(Player.objects.filter(team__short_name="NaVi", nickname__in=["s1mple", "jL", "chopper"]).exists())
        # 其它变动较大的队伍
        self.assertEqual(self._names("MOUZ"), {"torzsi", "xertioN", "Spinx", "xelex", "PR"})
        self.assertEqual(self._names("G2"), {"huNter-", "HeavyGod", "MATYS", "NertZ", "r1nkle"})
        self.assertEqual(self._names("Spirit"), {"magixx", "zont1x", "donk", "sh1ro", "tN1R"})
        self.assertEqual(self._names("Aurora"), {"XANTARES", "Wicadia", "woxic", "Jimpphat", "kyxsan"})
        self.assertEqual(self._names("Astralis"), {"Staehr", "phzy", "ryu", "siuhy"})
        self.assertEqual(self._names("Astralis", "benched"), {"HooXi"})

    def test_teams_without_active_roster_and_global_counts(self):
        # 2026-12-19 核对时已没有现役 CS2 阵容的 6 家俱乐部：不登记选手，描述写明原因
        for short in ("3DMAX", "ENCE", "COL", "C9", "ATOX", "Passion"):
            team = Team.objects.get(short_name=short)
            self.assertEqual(team.players.count(), 0, short)
            self.assertIn("暂无现役阵容", team.description)
        self.assertEqual(Player.objects.count(), 164)
        self.assertEqual(Player.objects.filter(status="free_agent").count(), 0)
        # 同一昵称只能属于一支战队（不能同时出现在两支队）
        from django.db.models import Count
        dup = Player.objects.values("nickname").annotate(n=Count("id")).filter(n__gt=1)
        self.assertFalse(dup.exists())

    def test_every_player_avatar_is_local_and_exists(self):
        for player in Player.objects.all():
            self.assertTrue(player.avatar_url.startswith("/media/players/"), player.nickname)
            self.assertTrue((self.public / player.avatar_url.lstrip("/")).is_file(), player.avatar_url)

    def test_seed_posts_attachment_ids_resolve_after_reseed(self):
        # 重建种子数据（id 重置）后，社区种子帖的关联卡片仍指向真实存在的记录
        post1 = CommunityPost.objects.get(seed_key="seed-1")
        match_id = int(post1.attachment_json.split('"id": ')[1].split(",")[0])
        match = Match.objects.get(pk=match_id)
        sides = {match.team1.short_name, match.team2.short_name}
        self.assertEqual(sides, {"NaVi", "Astralis"})
        post2 = CommunityPost.objects.get(seed_key="seed-2")
        self.assertEqual(Player.objects.get(pk=1).nickname, "ZywOo")
        self.assertIn('"id": 1', post2.attachment_json)
        post4 = CommunityPost.objects.get(seed_key="seed-4")
        self.assertIn("karrigan", post4.title)
        transfer_id = int(post4.attachment_json.split('"id": ')[1].split(",")[0])
        row = Transfer.objects.get(pk=transfer_id)
        self.assertEqual(row.player.nickname, "karrigan")
        self.assertEqual(row.transfer_type, "benched")


class BpAndLiveTests(TestCase):
    """v1.24.0：BP 模拟器（地图禁用 / 选用推演）与实时大屏（/api/live/）。"""

    @classmethod
    def setUpTestData(cls):
        call_command("seed_data")

    def test_root_lists_bp_and_live(self):
        root = self.client.get("/api/").json()["data"]
        self.assertIn("GET /api/bp/?team1=&team2=&fmt=bo3", root["endpoints"])
        self.assertIn("GET /api/live/", root["endpoints"])
        self.assertEqual(len(root["endpoints"]), 39)

    def test_bp_bo3_veto_and_probabilities(self):
        body = self.client.get("/api/bp/", {"team1": 1, "team2": 2, "fmt": "bo3"}).json()
        self.assertEqual(body["code"], 0)
        data = body["data"]
        self.assertEqual(data["format"], "bo3")
        self.assertEqual(data["format_label"], "BO3")
        self.assertEqual(data["best_of"], 3)
        # 8 张图：5 次禁用 + 2 次选用 + 1 张决胜
        self.assertEqual(len(data["steps"]), 8)
        slugs = [step["map"]["slug"] for step in data["steps"]]
        self.assertEqual(len(set(slugs)), 8)
        actions = [step["action"] for step in data["steps"]]
        self.assertEqual(actions.count("pick"), 2)
        self.assertEqual(actions.count("ban"), 5)
        self.assertEqual(data["steps"][-1]["action"], "decider")
        for step in data["steps"]:
            self.assertTrue(step["reason"])
            self.assertTrue(step["map"]["icon"].startswith("/media/maps/"))
        statuses = [row["status"] for row in data["maps"]]
        self.assertEqual(statuses.count("pick"), 2)
        self.assertEqual(statuses.count("decider"), 1)
        self.assertEqual(statuses.count("ban"), 5)
        self.assertEqual(len(data["map_results"]), 3)
        self.assertEqual(data["map_results"][-1]["role"], "decider")
        self.assertAlmostEqual(data["win_rate1"] + data["win_rate2"], 100.0, places=1)
        self.assertAlmostEqual(sum(row["prob"] for row in data["score_distribution"]), 100.0, delta=0.5)
        self.assertIn(data["predicted_score"], ("2:0", "2:1", "1:2", "0:2"))
        # 样本量随当前日期推进（赛程状态会随时间从未开始转为已结束），与库内已结束场次保持一致
        expected_finished = Match.objects.filter(status=Match.Status.FINISHED).count()
        self.assertEqual(data["sample"]["matches"], expected_finished)
        self.assertGreaterEqual(data["sample"]["matches"], 300)
        self.assertEqual(data["sample"]["maps"], 8)
        self.assertTrue(data["method"])
        # 确定性：重复请求结果一致（generated_at 除外）
        again = self.client.get("/api/bp/", {"team1": 1, "team2": 2, "fmt": "bo3"}).json()["data"]
        self.assertEqual(again["steps"], data["steps"])
        self.assertEqual(again["win_rate1"], data["win_rate1"])
        self.assertEqual(again["predicted_score"], data["predicted_score"])

    def test_bp_bo1_and_bo5_formats(self):
        bo1 = self.client.get("/api/bp/", {"team1": 1, "team2": 2, "fmt": "bo1"}).json()["data"]
        self.assertEqual(bo1["best_of"], 1)
        self.assertEqual([s["action"] for s in bo1["steps"]].count("ban"), 7)
        self.assertEqual(len(bo1["map_results"]), 1)
        self.assertEqual(bo1["map_results"][0]["role"], "decider")
        self.assertIn(bo1["predicted_score"], ("1:0", "0:1"))

        default = self.client.get("/api/bp/", {"team1": 1, "team2": 2}).json()["data"]
        self.assertEqual(default["format"], "bo3")

        bo5 = self.client.get("/api/bp/", {"team1": 1, "team2": 2, "fmt": "bo5"}).json()["data"]
        self.assertEqual(bo5["best_of"], 5)
        self.assertEqual(len(bo5["map_results"]), 5)
        self.assertEqual([m["role"] for m in bo5["map_results"]].count("pick"), 4)
        self.assertEqual(bo5["map_results"][-1]["role"], "decider")
        score = bo5["predicted_score"]
        self.assertTrue(score.startswith("3:") or score.endswith(":3"))
        self.assertEqual(bo5["predicted_winner_side"] == "team1", score.startswith("3:"))
        self.assertAlmostEqual(sum(row["prob"] for row in bo5["score_distribution"]), 100.0, delta=0.5)
        self.assertEqual(len(bo5["score_distribution"]), 6)

    def test_bp_validation_and_team_without_roster(self):
        self.assertEqual(self.client.get("/api/bp/", {"team2": 2}).status_code, 400)
        missing = self.client.get("/api/bp/", {"team1": 1}).json()
        self.assertEqual(missing["code"], 40001)
        same = self.client.get("/api/bp/", {"team1": 1, "team2": 1})
        self.assertEqual(same.status_code, 400)
        bad_format = self.client.get("/api/bp/", {"team1": 1, "team2": 2, "fmt": "bo7"})
        self.assertEqual(bad_format.status_code, 400)
        unknown = self.client.get("/api/bp/", {"team1": 1, "team2": 99999})
        self.assertEqual(unknown.status_code, 404)
        self.assertEqual(unknown.json()["code"], 40401)
        # 无现役阵容的战队（Complexity）也能推演：只按历史数据与平滑先验估计
        col = Team.objects.get(short_name="COL")
        data = self.client.get("/api/bp/", {"team1": 1, "team2": col.id, "fmt": "bo3"}).json()["data"]
        self.assertEqual(data["team2"]["short_name"], "COL")
        self.assertEqual(data["team2"]["played"], 0)
        self.assertEqual(data["team2"]["avg_rating"], 1.0)
        self.assertTrue(data["method"])

    def test_live_center_payload(self):
        resp = self.client.get("/api/live/")
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp["Cache-Control"], "no-store")
        body = resp.json()
        self.assertEqual(body["code"], 0)
        data = body["data"]
        self.assertEqual(data["refresh_ms"], 5000)
        self.assertIn("time", data["clock"])
        self.assertIn("weekday", data["clock"])

        # 直播场次：真实赛程 + 演示联赛合并，每条都有 source / detail_id
        self.assertEqual(data["live"]["count"], len(data["live"]["matches"]))
        self.assertGreaterEqual(data["live"]["count"], 1)
        for match in data["live"]["matches"]:
            self.assertIn(match["source"], ("real", "demo"))
            self.assertEqual(match["status"], "live")
            self.assertTrue(match["detail_id"])
            self.assertTrue(match["team1"]["short_name"])
            self.assertTrue(match["team2"]["short_name"])
        today = data["live"]["today"]
        self.assertEqual(today["total"], today["real_total"] + today["demo_total"])
        self.assertEqual(today["total"], today["live"] + today["upcoming"] + today["finished"])
        self.assertGreaterEqual(today["total"], today["live"])

        # 热度曲线（演示口径）：12 个采样点、3 个赛区、8 张地图
        pulse = data["pulse"]
        self.assertEqual(pulse["mode"], "live")
        self.assertEqual(len(pulse["points"]), 12)
        self.assertEqual(len(pulse["regions"]), 3)
        self.assertEqual(len(pulse["maps"]), 8)
        self.assertGreater(pulse["viewers_total"], 0)
        self.assertGreater(pulse["events_per_sec"], 0)
        self.assertEqual(pulse["points"][-1]["viewers"], pulse["viewers_total"])
        self.assertTrue(all(m["icon"].startswith("/media/maps/") for m in pulse["maps"]))
        self.assertTrue(pulse["note"])

        # 动态流与统计
        self.assertTrue(1 <= len(data["feed"]) <= 12)
        kinds = {item["kind"] for item in data["feed"]}
        self.assertIn("pulse", kinds)
        self.assertIn("community", kinds)
        for item in data["feed"]:
            self.assertTrue(item["when"])
            self.assertTrue(item["text"])
        self.assertEqual(data["community"]["posts"], 6)
        self.assertEqual(data["db"]["teams"], 36)
        self.assertEqual(data["db"]["players"], 164)
        self.assertEqual(data["db"]["matches"], 375)

        # 数据链路快照：7 层 + 2 个流查询 + 当前接口数一致
        pipeline = data["pipeline"]
        self.assertEqual(len(pipeline["layers"]), 7)
        self.assertEqual([layer["code"] for layer in pipeline["layers"]], ["L1", "L2", "L3", "L4", "L5", "L6", "L7"])
        self.assertIn("39", pipeline["layers"][4]["headline"])
        self.assertEqual(len(pipeline["stream_queries"]), 2)
        self.assertEqual(sorted(q["mode"] for q in pipeline["stream_queries"]), ["append", "update"])
        self.assertEqual(pipeline["run"]["batches"], 65)
        self.assertTrue(pipeline["collected_at"])


# 官匹统计接口的构造响应（字段与量纲按 2026-12 实测响应校准）
OFFICIAL_FIXTURE = {
    "steamId": "76561198159976336",
    "nickName": "测试选手",
    "avatar": "https://cdn.wmpvp.com/avatars/test.jpg",
    "friendCode": "AG25Z-X7AQ",
    "hours": 1241,
    "rank": 22409,
    "historyWinCount": 695,
    "cnt": 100,
    "kd": 1.3,
    "winRate": 0.53,
    "rating": 1.27,
    "kills": 1827,
    "deaths": 1403,
    "assists": 558,
    "rws": 12.27,
    "adr": 97.37,
    "kast": 75,
    "endingWin": 43,
    "k3": 113,
    "k4": 41,
    "k5": 1,
    "headShotRatio": 0.553,
    "entryKillRatio": 0.16,
    "awpKillRatio": 0.04,
    "flashSuccessRatio": 0.6,
    "entryKillAvg": 2.99,
    "historyRatings": [1.14, 1.27, 1.02],
    "historyRanks": [22409, 22463, 0],
    "historyComprehensiveScores": [22409, 22463, 22093],
    "historyRws": [11.54, 11.19, 8.52],
    # 日期条数（100）与 30 条评分序列不对齐，不应被用于趋势标签
    "historyDates": ["2026-12-10 21:25:54"] * 5,
    "hotMaps": [
        {"map": "de_mirage", "mapName": "荒漠迷城", "totalMatch": 19, "winCount": 10, "totalKill": 331,
         "totalAdr": 1816.1, "ratingSum": 24.12, "headshotKillNum": 185, "firstKillNum": 48, "matchMvpNum": 5},
        {"map": "de_ancient", "mapName": "远古遗迹", "totalMatch": 22, "winCount": 14, "totalKill": 386,
         "totalAdr": 2214.1, "ratingSum": 28.66, "headshotKillNum": 203, "firstKillNum": 67, "matchMvpNum": 6},
        {"map": "de_cache", "mapName": "死城之谜", "totalMatch": 8, "winCount": 8, "totalKill": 162,
         "totalAdr": 801.6, "ratingSum": 10.6, "headshotKillNum": 86, "firstKillNum": 27, "matchMvpNum": 3},
    ],
    "hotWeapons": [
        {"weaponName": "M4A1消音型", "weaponKill": 406, "weaponHeadShot": 171, "totalMatch": 77},
        {"weaponName": "AK47", "weaponKill": 715, "weaponHeadShot": 416, "totalMatch": 96},
        {"weaponName": "弯刀", "weaponKill": 5, "weaponHeadShot": 0, "totalMatch": 5},
    ],
}


class MyStatsTests(TestCase):
    def setUp(self):
        from apps.core import player_stats

        player_stats._STATS_CACHE.clear()
        player_stats._AVATAR_CACHE.clear()

    def test_parse_steam_id_variants(self):
        from apps.core.player_stats import parse_steam_id

        cases = [
            "76561198159976336",
            " 76561198159976336 ",
            "https://steamcommunity.com/profiles/76561198159976336/",
            "steam.exe -login 76561198159976336",
            "我的好友代码是 76561198159976336 谢谢",
        ]
        for text in cases:
            steamid, error = parse_steam_id(text)
            self.assertEqual(steamid, "76561198159976336", text)
            self.assertIsNone(error, text)

        # 好友代码 = SteamID64 - 76561197960265728
        steamid, error = parse_steam_id("1234567890")
        self.assertEqual(steamid, str(1234567890 + 76561197960265728))
        self.assertIsNone(error)

        steamid, error = parse_steam_id("https://steamcommunity.com/id/customname/")
        self.assertIsNone(steamid)
        self.assertIn("自定义资料 ID", error)

        for bad in ("", "   ", "abc", "12345678901", "7656119815997633"):
            steamid, error = parse_steam_id(bad)
            self.assertIsNone(steamid, bad)
            self.assertTrue(error, bad)

    def test_build_official_stats_from_fixture(self):
        from apps.core.player_stats import build_official_stats

        data = build_official_stats(OFFICIAL_FIXTURE, "76561198159976336")
        self.assertTrue(data["has_data"])
        self.assertEqual(data["platform"], "official")
        self.assertIn("官匹", data["platform_label"])
        self.assertIn("不含完美平台 / 5EPlay", data["source_note"])
        self.assertEqual(data["profile"]["nickname"], "测试选手")
        self.assertEqual(data["profile"]["friend_code"], "AG25Z-X7AQ")
        self.assertEqual(data["score"]["rank"], 22409)
        self.assertEqual(data["score"]["career_wins"], 695)

        metrics = data["metrics"]
        self.assertEqual(metrics["matches"], 100)
        self.assertEqual(metrics["wins"], 53)
        self.assertEqual(metrics["losses"], 47)
        self.assertEqual(metrics["win_rate"], 53.0)
        self.assertEqual(metrics["hs_rate"], 55.3)  # 0.553 → 55.3%
        self.assertEqual(metrics["kast"], 75.0)  # 接口已是百分数
        self.assertEqual(metrics["entry_rate"], 16.0)
        self.assertEqual(metrics["rating"], 1.27)
        self.assertEqual(metrics["multi"], {"k3": 113, "k4": 41, "k5": 1})

        # 近 30 场序列按等长下标对齐，不带日期
        trend = data["trend"]
        self.assertEqual(len(trend), 3)
        self.assertEqual(trend[-1], {"index": 3, "rating": 1.02, "score": 22093, "rws": 8.52})

        # 地图按场次降序；现役图给图标，退役图（de_cache）不给
        maps = data["maps"]
        self.assertEqual([row["code"] for row in maps], ["de_ancient", "de_mirage", "de_cache"])
        ancient = maps[0]
        self.assertEqual(ancient["icon"], "/media/maps/ancient_icon.png")
        self.assertEqual(ancient["win_rate"], 63.6)
        self.assertEqual(ancient["rating"], 1.3)
        self.assertEqual(ancient["adr"], 100.6)
        self.assertEqual(ancient["hs_rate"], 52.6)
        self.assertEqual(ancient["mvp"], 6)
        self.assertEqual(maps[2]["icon"], "")
        self.assertEqual(maps[2]["win_rate"], 100.0)

        # 武器按击杀降序并匹配武器库图标（官匹名 M4A1消音型 → 武器库 m4a1-s）
        weapons = data["weapons"]
        self.assertEqual([row["name"] for row in weapons], ["AK47", "M4A1消音型", "弯刀"])
        self.assertEqual(weapons[0]["slug"], "ak-47")
        self.assertEqual(weapons[1]["slug"], "m4a1-s")
        self.assertTrue(weapons[1]["icon"].startswith("/media/weapons/icons/"))
        self.assertEqual(weapons[0]["hs_rate"], 58.2)

    def test_official_stats_endpoint_and_cache(self):
        with patch("apps.core.player_stats._post_stats", return_value=dict(OFFICIAL_FIXTURE)) as upstream:
            first = self.client.get("/api/mystats/official/", {"steamid": "76561198159976336"})
            self.assertEqual(first.status_code, 200)
            self.assertEqual(first["Cache-Control"], "no-store")
            body = first.json()
            self.assertEqual(body["code"], 0)
            self.assertEqual(body["data"]["profile"]["nickname"], "测试选手")
            self.assertEqual(body["data"]["metrics"]["matches"], 100)

            # 同一个 SteamID 再查一次命中缓存（上游只调一次）
            again = self.client.get("/api/mystats/official/", {"steamid": "76561198159976336"})
            self.assertEqual(again.status_code, 200)
            self.assertEqual(upstream.call_count, 1)

            # 好友代码也能查（换算成另一个 SteamID64，重新请求上游一次）
            friend = self.client.get("/api/mystats/official/", {"steamid": "1234567890"})
            self.assertEqual(friend.status_code, 200)
            self.assertEqual(friend.json()["code"], 0)
            self.assertEqual(upstream.call_count, 2)

    def test_official_stats_error_paths(self):
        resp = self.client.get("/api/mystats/official/", {"steamid": "not-a-steamid"})
        self.assertEqual(resp.status_code, 400)
        body = resp.json()
        self.assertEqual(body["code"], 40001)
        self.assertIn("steamid", body["data"]["errors"])

        resp = self.client.get("/api/mystats/official/")
        self.assertEqual(resp.status_code, 400)
        self.assertEqual(resp.json()["code"], 40001)

        from apps.core.player_stats import StatsFetchError

        with patch("apps.core.player_stats._post_stats", side_effect=StatsFetchError("官匹数据接口暂时无法访问")):
            resp = self.client.get("/api/mystats/official/", {"steamid": "76561198159976336"})
        self.assertEqual(resp.status_code, 500)
        self.assertEqual(resp.json()["code"], 50001)

    def test_avatar_proxy_whitelist_and_forward(self):
        from apps.core.player_stats import validate_avatar_url

        ok, error = validate_avatar_url("https://cdn.wmpvp.com/avatars/95b0b35a.jpg")
        self.assertTrue(ok, error)
        for bad in (
            "",
            "http://cdn.wmpvp.com/avatars/a.jpg",
            "https://evil.example.com/avatars/a.jpg",
            "https://cdn.wmpvp.com/other/a.jpg",
            "https://cdn.wmpvp.com/avatars/../secret.jpg",
            "https://cdn.wmpvp.com/avatars/a b.jpg",
        ):
            ok, error = validate_avatar_url(bad)
            self.assertFalse(ok, bad)
            self.assertTrue(error, bad)

        class _FakeResponse:
            headers = {"Content-Type": "image/jpeg"}

            def __init__(self, content):
                self._content = content

            def read(self, size=-1):
                return self._content

            def __enter__(self):
                return self

            def __exit__(self, *exc):
                return False

        url = "https://cdn.wmpvp.com/avatars/95b0b35a.jpg"
        with patch("apps.core.player_stats.urllib.request.urlopen", return_value=_FakeResponse(b"\xff\xd8avatar")) as mocked:
            resp = self.client.get("/api/mystats/avatar/", {"url": url})
            self.assertEqual(resp.status_code, 200)
            self.assertEqual(resp["Content-Type"], "image/jpeg")
            self.assertEqual(b"".join(resp.streaming_content) if resp.streaming else resp.content, b"\xff\xd8avatar")
            self.assertIn("max-age=3600", resp["Cache-Control"])
            self.assertIn("cdn.wmpvp.com", mocked.call_args[0][0].full_url)

            # 第二次命中内存缓存，不再访问上游
            again = self.client.get("/api/mystats/avatar/", {"url": url})
            self.assertEqual(again.status_code, 200)
            self.assertEqual(mocked.call_count, 1)

        resp = self.client.get("/api/mystats/avatar/", {"url": "https://evil.example.com/avatars/a.jpg"})
        self.assertEqual(resp.status_code, 400)
        self.assertEqual(resp.json()["code"], 40001)
