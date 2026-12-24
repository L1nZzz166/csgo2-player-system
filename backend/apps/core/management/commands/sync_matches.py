# -*- coding: utf-8 -*-
from django.core.management.base import BaseCommand

from apps.core.match_state import sync_match_states


class Command(BaseCommand):
    help = "按当前时间推进比赛状态（未开始 → 进行中 → 已结束），并补全已过期比赛的终局比分"

    def handle(self, *args, **options):
        changed = sync_match_states()
        for match in changed:
            self.stdout.write(
                "match %s -> %s %s:%s" % (match.id, match.status, match.score1, match.score2)
            )
        self.stdout.write(self.style.SUCCESS("已更新 %d 场比赛状态" % len(changed)))
