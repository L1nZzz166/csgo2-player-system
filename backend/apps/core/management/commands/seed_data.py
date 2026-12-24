import random
from datetime import date, datetime, time, timedelta
from decimal import ROUND_HALF_UP, Decimal
from urllib.parse import quote

from django.core.management.base import BaseCommand, CommandError
from django.db import connection, transaction
from django.db.models import Avg, F
from django.utils import timezone

from apps.core.community import ensure_seed_posts, seed_post_count
from apps.core.media_assets import PLAYER_AVATARS, team_logo_url
from apps.core.models import Event, Match, MatchReview, MatchStat, Player, Team, Transfer

MAPS = ["Mirage", "Inferno", "Nuke", "Ancient", "Anubis", "Dust2", "Train", "Overpass"]
ROLES = ["IGL", "AWPer", "Entry", "Rifler", "Support"]
ROLE_BIAS = {"AWPer": 0.05, "Rifler": 0.03, "Entry": 0.01, "Lurker": 0.02, "IGL": -0.03, "Support": -0.04}
STAR_RATING = {
    "ZywOo": 1.38,
    "donk": 1.36,
    "s1mple": 1.31,
    "m0NESY": 1.28,
    "NiKo": 1.24,
    "sh1ro": 1.21,
    "ropz": 1.18,
    "device": 1.15,
    "frozen": 1.14,
    "KSCERATO": 1.13,
    "broky": 1.12,
    "bLitz": 1.12,
    "JamYoung": 1.10,
}
REGION_BG = {"EU": "1d4ed8", "AM": "b45309", "AS": "b91c1c", "ALL": "334155"}
AVATAR_BG = ["0f172a", "1e3a8a", "7c2d12", "14532d", "4c1d95", "831843", "134e4a", "1e293b"]

# short, name, region, country, points
TEAMS = [
    ("Vitality", "Team Vitality", "EU", "法国", 1960),
    ("Spirit", "Team Spirit", "EU", "俄罗斯", 1890),
    ("MOUZ", "MOUZ", "EU", "德国", 1820),
    ("NaVi", "Natus Vincere", "EU", "乌克兰", 1760),
    ("Falcons", "Falcons", "AS", "沙特阿拉伯", 1700),
    ("G2", "G2 Esports", "EU", "德国", 1640),
    ("FURIA", "FURIA", "AM", "巴西", 1580),
    ("MongolZ", "The MongolZ", "AS", "蒙古", 1520),
    ("TYLOO", "TYLOO", "AS", "中国", 1470),
    ("Astralis", "Astralis", "EU", "丹麦", 1410),
    ("FaZe", "FaZe Clan", "ALL", "美国", 1360),
    ("paiN", "paiN Gaming", "AM", "巴西", 1310),
    ("Liquid", "Team Liquid", "AM", "美国", 1260),
    ("LV", "Lynn Vision", "AS", "中国", 1210),
    ("NIP", "NIP", "EU", "瑞典", 1160),
    ("HEROIC", "HEROIC", "EU", "丹麦", 1120),
    ("SAW", "SAW", "EU", "葡萄牙", 1080),
    ("3DMAX", "3DMAX", "EU", "法国", 1040),
    ("MIBR", "MIBR", "AM", "巴西", 1000),
    ("ENCE", "ENCE", "EU", "芬兰", 960),
    ("COL", "Complexity", "AM", "美国", 930),
    ("VP", "Virtus.pro", "EU", "俄罗斯", 900),
    ("BIG", "BIG", "EU", "德国", 870),
    ("RA", "Rare Atom", "AS", "中国", 840),
    ("BetBoom", "BetBoom", "EU", "俄罗斯", 810),
    ("Aurora", "Aurora", "EU", "土耳其", 780),
    ("C9", "Cloud9", "AM", "美国", 750),
    ("Imperial", "Imperial", "AM", "巴西", 720),
    ("M80", "M80", "AM", "美国", 690),
    ("fnatic", "Fnatic", "EU", "瑞典", 660),
    ("ATOX", "ATOX", "AS", "蒙古", 630),
    ("B8", "B8", "EU", "乌克兰", 600),
    ("PARI", "PARIVISION", "EU", "俄罗斯", 570),
    ("WC", "Wildcard", "AM", "美国", 540),
    ("Passion", "Passion UA", "EU", "乌克兰", 510),
    ("9z", "9z Team", "AM", "阿根廷", 480),
]

TEAM_DESC = {
    "Vitality": "法国豪门，ZywOo 领衔的火力集团长期占据积分榜前列。",
    "Spirit": "独联体劲旅，donk 的爆发力决定了队伍上限。",
    "MOUZ": "德国青年军，步枪群与指挥节奏都非常完整。",
    "NaVi": "乌克兰传统强队，Aleksib 指挥，b1t、iM、w0nderful 与新人 makazze 组成现役阵容。",
    "Falcons": "沙特资本打造的全明星阵容，NiKo 负责中期火力。",
    "G2": "欧洲人气战队，huNter- 转型指挥，HeavyGod、MATYS、NertZ 与新援 r1nkle 组成现役阵容。",
    "FURIA": "巴西风格鲜明，前压与默认转换都很快。",
    "MongolZ": "蒙古黑马，团队默认与残局处理都很硬。",
    "TYLOO": "中国赛区旗帜，完美系列赛的常客。",
    "Astralis": "丹麦王朝班底，体系与道具依然有辨识度。",
    "FaZe": "跨国全明星，经验与火力并存。",
    "paiN": "巴西新生代，小组赛强度很高。",
    "Liquid": "北美代表，EliGE 与 NAF 的双核仍在。",
    "LV": "Lynn Vision，中国赛区上升最快的一支。",
    "3DMAX": "法国俱乐部 3DMAX，CS2 阵容已于 2026 年停止运营（选手离队或租借），当前暂无现役阵容。",
    "ENCE": "芬兰俱乐部 ENCE，2026-10 破产后 CS2 阵容全部离队，当前暂无现役阵容。",
    "COL": "北美老牌俱乐部 Complexity，CS2 阵容 2025-08 已解散（JT、Grim、hallzerk 等转投他队），当前暂无现役阵容。",
    "C9": "Cloud9 的 CS2 分部当前暂无现役阵容（原阵容 2025 年初已陆续离队）。",
    "ATOX": "蒙古俱乐部 ATOX Esports，原 CS2 阵容 2025 年已解散，当前暂无现役阵容。",
    "Passion": "乌克兰俱乐部 Passion UA，原 CS2 阵容 2026 年中已全部离队，当前暂无现役阵容。",
}

ROSTERS = {
    "Vitality": [
        ("ZywOo", "Mathieu Herbaut", "法国", "AWPer"),
        ("apEX", "Dan Madesclaire", "法国", "IGL"),
        ("flameZ", "Shahar Shushan", "以色列", "Entry"),
        ("mezii", "William Merriman", "英国", "Support"),
        ("ropz", "Robin Kool", "爱沙尼亚", "Rifler"),
    ],
    "Spirit": [
        ("magixx", "Boris Vorobyev", "俄罗斯", "IGL"),
        ("zont1x", "Myroslav Plakhotia", "乌克兰", "Entry"),
        ("donk", "Danil Kryshkovets", "俄罗斯", "Support"),
        ("sh1ro", "Dmitriy Sokolov", "俄罗斯", "AWPer"),
        ("tN1R", "Andrey Tatarinovich", "白俄罗斯", "Rifler"),
    ],
    "MOUZ": [
        ("torzsi", "Ádám Torzsás", "匈牙利", "AWPer"),
        ("xertioN", "Dorian Berman", "以色列", "IGL"),
        ("Spinx", "Lotan Giladi", "以色列", "Entry"),
        ("xelex", "Adrian Vincze", "匈牙利", "Support"),
        ("PR", "Oldřich Nový", "捷克", "Rifler"),
    ],
    "NaVi": [
        ("b1t", "Valerii Vakhovskyi", "乌克兰", "Entry"),
        ("Aleksib", "Aleksi Virolainen", "芬兰", "IGL"),
        ("iM", "Mihai Ivan", "罗马尼亚", "Support"),
        ("w0nderful", "Ihor Zhdanov", "乌克兰", "AWPer"),
        ("makazze", "Drin Shaqiri", "科索沃", "Rifler"),
    ],
    "Falcons": [
        ("NiKo", "Nikola Kovač", "波黑", "IGL"),
        ("TeSeS", "René Madsen", "丹麦", "Entry"),
        ("m0NESY", "Ilya Osipov", "俄罗斯", "AWPer"),
    ],
    "G2": [
        ("huNter-", "Nemanja Kovač", "波黑", "IGL"),
        ("HeavyGod", "Nikita Martynenko", "以色列", "Entry"),
        ("MATYS", "Matúš Šimko", "斯洛伐克", "Support"),
        ("NertZ", "Guy Iluz", "以色列", "Rifler"),
        ("r1nkle", "Artem Moroz", "乌克兰", "AWPer"),
    ],
    "FURIA": [
        ("yuurih", "Yuri Boian", "巴西", "Entry"),
        ("KSCERATO", "Kaike Cerato", "巴西", "Support"),
        ("FalleN", "Gabriel Toledo", "巴西", "IGL"),
        ("molodoy", "Danil Golubenko", "哈萨克斯坦", "AWPer"),
        ("YEKINDAR", "Mareks Gaļinskis", "拉脱维亚", "Rifler"),
    ],
    "MongolZ": [
        ("bLitz", "Garidmagnai Byambasuren", "蒙古", "IGL"),
        ("Techno4K", "Sodbayar Munkhbold", "蒙古", "Entry"),
        ("910", "Usukhbayar Banzragch", "蒙古", "AWPer"),
        ("cobrazera", "Anarbileg Uuganbayar", "蒙古", "Support"),
        ("nin9", "Yesuntumur Gantulga", "蒙古", "Rifler"),
    ],
    "TYLOO": [
        ("JamYoung", "Yang Yi", "中国", "Entry"),
        ("Mercury", "Wang Jingxiang", "中国", "IGL"),
        ("Jee", "Ji Dongkai", "中国", "AWPer"),
        ("Zero", "Su Jingshen", "中国", "Support"),
        ("L1haNg", "Li Yihang", "中国", "Rifler"),
    ],
    "Astralis": [
        ("Staehr", "Victor Staehr", "丹麦", "Entry"),
        ("phzy", "Love Smidebrant", "瑞典", "AWPer"),
        ("ryu", "Gytis Glušauskas", "立陶宛", "Support"),
        ("siuhy", "Kamil Szkaradek", "波兰", "IGL"),
    ],
    "FaZe": [
        ("frozen", "David Čerňanský", "斯洛伐克", "Entry"),
        ("jcobbb", "Jakub Pietruszewski", "波兰", "Support"),
        ("Twistzz", "Russel Van Dulken", "加拿大", "IGL"),
        ("JBOEN", "Jason Nielsen", "丹麦", "AWPer"),
        ("Neityu", "Ryan Aubry", "法国", "Rifler"),
    ],
    "paiN": [
        ("biguzera", "Rodrigo Bittencourt", "巴西", "Entry"),
        ("snow", "João Vinicius", "巴西", "Support"),
        ("saffee", "Rafael Costa", "巴西", "AWPer"),
        ("Rkzinho", "Rickson Dias", "巴西", "Rifler"),
        ("gtw", "Gustavo Porfirio", "巴西", "Rifler"),
    ],
    "Liquid": [
        ("NAF", "Keith Markovic", "加拿大", "Entry"),
        ("EliGE", "Jonathan Jablonowski", "美国", "Support"),
        ("malbsMd", "Mario Samayoa", "危地马拉", "Rifler"),
        ("Jorko", "Georgi Mitev", "保加利亚", "AWPer"),
        ("JT", "Johnny Theodosiou", "南非", "IGL"),
    ],
    "LV": [
        ("Westmelon", "Niu Zhe", "中国", "IGL"),
        ("z4kr", "Zhang Sike", "中国", "Entry"),
        ("EmiliaQAQ", "Tang Junjie", "中国", "Support"),
        ("Starry", "Ye Lizhi", "中国", "Rifler"),
        ("C4LLM3SU3", "Su Qihao", "中国", "Rifler"),
    ],
    "NIP": [
        ("sjuush", "Rasmus Beck", "丹麦", "Entry"),
        ("xKacpersky", "Kacper Gabara", "波兰", "AWPer"),
        ("stavn", "Martin Lund", "丹麦", "Support"),
        ("Krimbo", "Karim Moussa", "德国", "IGL"),
        ("adamb", "Adam Ångström", "瑞典", "Rifler"),
    ],
    "HEROIC": [
        ("nilo", "Linus Bergman", "瑞典", "AWPer"),
        ("Chr1zN", "Christoffer Storgaard", "丹麦", "IGL"),
        ("susp", "Tim Ångström", "瑞典", "Entry"),
        ("Martinez", "Antonio Martínez", "西班牙", "Support"),
        ("Brollan", "Ludvig Brolin", "瑞典", "Rifler"),
    ],
    "SAW": [
        ("ewjerkz", "Michel Magalhães", "葡萄牙", "Entry"),
        ("MUTiRiS", "Christopher Fernandes", "葡萄牙", "IGL"),
        ("krazy", "Adones Nobre", "葡萄牙", "Support"),
        ("story", "João Vieira", "葡萄牙", "AWPer"),
        ("Jayy2s", "Gonçalo Machado", "葡萄牙", "Rifler"),
    ],
    "3DMAX": [],
    "MIBR": [
        ("insani", "Felipe Yuji", "巴西", "Entry"),
        ("LNZ", "Linus Holtäng", "瑞典", "IGL"),
        ("venomzera", "Carlos Eduardo", "巴西", "Support"),
        ("nqz", "Lucas Soares", "巴西", "AWPer"),
        ("tomaszin", "Martín Corna", "阿根廷", "Rifler"),
    ],
    "ENCE": [],
    "COL": [],
    "VP": [
        ("tO0RO", "Vadim Arkov", "俄罗斯", "Entry"),
        ("b1st", "Vladimir Krasikov", "俄罗斯", "AWPer"),
        ("mir", "Nikolay Bityukov", "俄罗斯", "IGL"),
        ("AquaRS", "Aleksandr Kovalev", "俄罗斯", "Support"),
        ("Patsi", "Robert Isyanov", "俄罗斯", "Rifler"),
    ],
    "BIG": [
        ("tabseN", "Johannes Wodarz", "德国", "Entry"),
        ("JDC", "Jon de Castro", "德国", "Support"),
        ("gr1ks", "Gleb Gazin", "白俄罗斯", "AWPer"),
        ("blameF", "Benjamin Bremer", "丹麦", "IGL"),
        ("faveN", "Josef Baumann", "德国", "Rifler"),
    ],
    "RA": [
        ("Summer", "Cai Yulun", "中国", "IGL"),
        ("chengking", "Zu Shengxuan", "中国", "AWPer"),
        ("Trash", "Tian Aojie", "中国", "Entry"),
    ],
    "BetBoom": [
        ("s1ren", "Pavel Ogloblin", "俄罗斯", "Entry"),
        ("zorte", "Aleksandr Zagodyrenko", "俄罗斯", "AWPer"),
        ("Magnojez", "Kirill Rodnov", "俄罗斯", "Support"),
        ("Boombl4", "Kirill Mikhaylov", "俄罗斯", "IGL"),
        ("d1Ledez", "Daniil Kustov", "俄罗斯", "Rifler"),
    ],
    "Aurora": [
        ("XANTARES", "İsmailcan Dörtkardeş", "土耳其", "Entry"),
        ("Wicadia", "Ali Haydar Yalçın", "土耳其", "Support"),
        ("woxic", "Özgür Eker", "土耳其", "AWPer"),
        ("Jimpphat", "Jimi Salo", "芬兰", "Rifler"),
        ("kyxsan", "Damjan Stoilkovski", "北马其顿", "IGL"),
    ],
    "C9": [],
    "Imperial": [
        ("VINI", "Vinicius Figueiredo", "巴西", "IGL"),
        ("noway", "Kaiky Santos", "巴西", "AWPer"),
        ("chelo", "Marcelo Cespedes", "巴西", "Entry"),
        ("decenty", "Lucas Bacelar", "巴西", "Support"),
        ("saadzin", "Guilherme Pacheco", "巴西", "Rifler"),
    ],
    "M80": [
        ("Swisher", "Michael Schmid", "美国", "AWPer"),
        ("slaxz-", "Fritz Dietrich", "德国", "Entry"),
        ("s1n", "Elias Stein", "德国", "IGL"),
        ("Lake", "Mason Sanderson", "美国", "Support"),
        ("JBa", "Joshua Barutt", "美国", "Rifler"),
    ],
    "fnatic": [
        ("fEAR", "Rodion Smyk", "乌克兰", "IGL"),
        ("jambo", "Dmytro Semera", "乌克兰", "AWPer"),
        ("jackasmo", "Mykyta Skyba", "乌克兰", "Entry"),
        ("cairne", "Artem Mushynskyi", "乌克兰", "Support"),
        ("mazay", "Volodymyr Iorhachov", "乌克兰", "Rifler"),
    ],
    "ATOX": [],
    "B8": [
        ("npl", "Andrii Kukharskyi", "乌克兰", "Entry"),
        ("esenthial", "Dmytro Tsvir", "乌克兰", "Support"),
        ("alex666", "Oleksii Yarmoshchuk", "乌克兰", "IGL"),
        ("kensizor", "Artem Kapran", "乌克兰", "AWPer"),
        ("s1zzi", "Danylo Vinnyk", "乌克兰", "Rifler"),
    ],
    "PARI": [
        ("Jame", "Dzhami Ali", "俄罗斯", "IGL"),
        ("xiELO", "Vladislav Lysov", "俄罗斯", "AWPer"),
        ("zweih", "Ivan Gogin", "俄罗斯", "Entry"),
        ("FL1T", "Evgeniy Lebedev", "俄罗斯", "Support"),
        ("HObbit", "Abay Khassenov", "哈萨克斯坦", "Rifler"),
    ],
    "WC": [
        ("reck", "Ethan Serrano", "美国", "Entry"),
        ("HexT", "Jadan Postma", "加拿大", "AWPer"),
        ("nEMANHA", "Nemanja Đukić", "塞尔维亚", "IGL"),
        ("Cxzi", "Danny Strzelczyk", "美国", "Support"),
    ],
    "Passion": [],
    "9z": [
        ("max", "Maximiliano Gonzalez", "乌拉圭", "IGL"),
        ("HUASOPEEK", "Matías Ibañez", "智利", "Entry"),
        ("luchov", "Luciano Herrera", "阿根廷", "Support"),
        ("dgt", "Franco Garcia", "乌拉圭", "AWPer"),
    ],
}

# 板凳 / 替补（HLTV BENCHED / Liquipedia Inactive；2026-12-19 核对）
BENCH = {
    "Falcons": [
        ("kyousuke", "Maksim Lukin", "俄罗斯", "Rifler"),
        ("karrigan", "Finn Andersen", "丹麦", "IGL"),
    ],
    "MongolZ": [
        ("DarkMeister", "Ireedui Dugarsuren", "蒙古", "Rifler"),
    ],
    "TYLOO": [
        ("Moseyuh", "Chen Qianhao", "中国", "Rifler"),
        ("DANK1NG", "Lyu Zhenghao", "中国", "AWPer"),
    ],
    "Astralis": [
        ("HooXi", "Rasmus Nielsen", "丹麦", "IGL"),
    ],
    "FaZe": [
        ("broky", "Helvijs Saukants", "拉脱维亚", "AWPer"),
    ],
    "paiN": [
        ("Tatu", "Lucas Santana", "巴西", "Rifler"),
        ("piriajr", "Guilherme Barbosa", "巴西", "Rifler"),
        ("v$m", "Vinicius Moreira", "巴西", "Rifler"),
    ],
    "NIP": [
        ("n0te", "Roman Hamze", "比利时", "Rifler"),
    ],
    "HEROIC": [
        ("Alkaren", "Älımjan Bıtımbai", "哈萨克斯坦", "Rifler"),
    ],
    "SAW": [
        ("NOPEEj", "Filipe Dias", "葡萄牙", "Rifler"),
    ],
    "VP": [
        ("F0R3VER", "Dias Kutubay", "哈萨克斯坦", "Rifler"),
        ("ICY", "Kaisar Faiznurov", "哈萨克斯坦", "Rifler"),
    ],
    "Aurora": [
        ("MAJ3R", "Engin Küpeli", "土耳其", "IGL"),
        ("deko", "Denis Zhukov", "俄罗斯", "Rifler"),
    ],
    "Imperial": [
        ("skullz", "Felipe Medeiros", "巴西", "Rifler"),
    ],
    "PARI": [
        ("slaxejezzz", "Vyacheslav Vinokurov", "俄罗斯", "Rifler"),
        ("Jerry", "Andrey Mekhryakov", "俄罗斯", "Rifler"),
    ],
    "9z": [
        ("meyern", "Ignacio Meyer", "阿根廷", "AWPer"),
    ],
}

# 暂无现役 CS2 阵容的俱乐部（2026-12-19 核对：HLTV 名单表为空，Liquipedia 仅剩 Former / Inactive）
NO_ROSTER = ["3DMAX", "ENCE", "COL", "C9", "ATOX", "Passion"]

# 当前无登记自由人（原 4 名「自由人」经核对 3 人已退役、1 人已加盟其它战队）
FREE_AGENTS = []

# name, tier, prize, start, end, location, region
EVENTS = [
    ("BLAST Bounty 2025 春季赛", "S", 250000, date(2025, 1, 13), date(2025, 1, 26), "哥本哈根", "EU"),
    ("IEM Katowice 2025", "S", 1000000, date(2025, 2, 3), date(2025, 2, 9), "卡托维兹", "EU"),
    ("PGL Bucharest 2025", "A", 500000, date(2025, 3, 17), date(2025, 3, 30), "布加勒斯特", "EU"),
    ("BLAST Open Lisbon 2025", "A", 300000, date(2025, 4, 7), date(2025, 4, 20), "里斯本", "EU"),
    ("IEM Dallas 2025", "S", 1000000, date(2025, 5, 19), date(2025, 5, 25), "达拉斯", "AM"),
    ("ESL Pro League S21", "S", 850000, date(2025, 6, 2), date(2025, 6, 15), "马耳他", "EU"),
    ("IEM Cologne 2025", "S", 1000000, date(2025, 7, 21), date(2025, 8, 3), "科隆", "EU"),
    ("电竞世界杯 2025", "S", 2000000, date(2025, 8, 14), date(2025, 8, 24), "利雅得", "AS"),
    ("Thunderpick 世界赛 2025", "B", 150000, date(2025, 9, 8), date(2025, 9, 14), "线上", "EU"),
    ("CCT 全球总决赛 2025", "B", 80000, date(2025, 10, 6), date(2025, 10, 12), "线上", "EU"),
    ("BLAST 世界总决赛 2025", "S", 1000000, date(2025, 11, 12), date(2025, 11, 16), "新加坡", "AS"),
    ("完美世界上海 Major 2025", "S", 1250000, date(2025, 12, 4), date(2025, 12, 14), "上海", "AS"),
    ("BLAST Bounty 2026", "A", 250000, date(2026, 1, 12), date(2026, 1, 25), "哥本哈根", "EU"),
    ("IEM Katowice 2026", "S", 1000000, date(2026, 2, 2), date(2026, 2, 15), "卡托维兹", "EU"),
    ("PGL Bucharest 2026", "A", 500000, date(2026, 3, 16), date(2026, 3, 29), "布加勒斯特", "EU"),
    ("PGL Astana 2026", "A", 500000, date(2026, 4, 6), date(2026, 4, 19), "阿斯塔纳", "AS"),
    ("IEM Dallas 2026", "S", 1000000, date(2026, 5, 18), date(2026, 5, 24), "达拉斯", "AM"),
    ("YaLLa Compass 2026", "B", 100000, date(2026, 6, 8), date(2026, 6, 14), "线上", "EU"),
    ("IEM Cologne 2026", "S", 1000000, date(2026, 7, 20), date(2026, 8, 2), "科隆", "EU"),
    ("完美世界亚洲邀请赛 2026", "A", 350000, date(2026, 8, 18), date(2026, 8, 30), "成都", "AS"),
    ("ESL Pro League S24", "S", 850000, date(2026, 9, 7), date(2026, 9, 20), "马耳他", "EU"),
    ("Thunderpick 世界赛 2026", "B", 150000, date(2026, 10, 5), date(2026, 10, 11), "线上", "EU"),
    ("ESL Challenger 斯德哥尔摩 2026", "B", 120000, date(2026, 11, 2), date(2026, 11, 8), "斯德哥尔摩", "EU"),
    ("BLAST Premier 总决赛 2026", "S", 1000000, date(2026, 12, 10), date(2026, 12, 20), "阿布扎比", "AS"),
    ("IEM Rio 2026", "A", 250000, date(2026, 12, 26), date(2026, 12, 31), "里约热内卢", "AM"),
]

EVENT_DESC = {
    "完美世界上海 Major 2025": "完美世界主办的 CS Major，亚洲赛区年度焦点。",
    "完美世界亚洲邀请赛 2026": "成都线下邀请赛，中国观众最容易看到的国际赛事之一。",
    "IEM Katowice 2026": "卡托维兹体育馆的传统豪门对决。",
    "BLAST Premier 总决赛 2026": "年末总决赛，正在阿布扎比进行。",
}


class Draft(object):
    def __init__(self, event, team1, team2, start_time, series_format, status, score1, score2, win_rate1, win_rate2, map_name, region):
        self.event = event
        self.team1 = team1
        self.team2 = team2
        self.start_time = start_time
        self.series_format = series_format
        self.status = status
        self.score1 = score1
        self.score2 = score2
        self.win_rate1 = win_rate1
        self.win_rate2 = win_rate2
        self.map_name = map_name
        self.region = region


def logo_url(name, bg):
    return (
        "https://ui-avatars.com/api/?name="
        + quote(name)
        + "&background="
        + bg
        + "&color=ffffff&size=128&bold=true&format=png"
    )


def pick_bg(text):
    total = 0
    for char in text:
        total += ord(char)
    return AVATAR_BG[total % len(AVATAR_BG)]


def money(value):
    return Decimal(value).quantize(Decimal("0.01"))


def dec(value, places):
    quant = Decimal("1").scaleb(-places)
    return Decimal(str(value)).quantize(quant)


def build_player_numbers(nick, points, role):
    seed = sum(ord(char) for char in nick) + int(points) + len(role) * 17
    rng = random.Random(seed)
    base = 0.86 + (points - 500) / 5200.0
    rating = base + ROLE_BIAS.get(role, 0) + rng.uniform(-0.04, 0.04)
    if nick in STAR_RATING:
        rating = STAR_RATING[nick]
    if rating < 0.82:
        rating = 0.82
    if rating > 1.40:
        rating = 1.40
    kpr = 0.52 + (rating - 0.85) * 0.58 + rng.uniform(-0.02, 0.02)
    adr = 64 + (rating - 0.85) * 48 + rng.uniform(-2.5, 2.5)
    kast = 67 + (rating - 0.85) * 20 + rng.uniform(-1.2, 1.2)
    survival = 30 + (rating - 0.85) * 18 + rng.uniform(-1.5, 1.5)
    kpr = min(0.92, max(0.48, kpr))
    adr = min(102, max(62, adr))
    kast = min(83, max(65, kast))
    survival = min(49, max(27, survival))
    mvp = int(max(0, (rating - 0.95) * 70)) + rng.randint(0, 5)
    if nick in STAR_RATING:
        mvp += 18
    mvp = min(80, mvp)
    return rating, kpr, adr, kast, survival, mvp


def make_player(nick, real_name, team, country, role, status):
    points = team.ranking_points if team is not None else 1000
    rating, kpr, adr, kast, survival, mvp = build_player_numbers(nick, points, role)
    if status != Player.Status.ACTIVE:
        mvp = min(mvp, 6)
    return Player(
        nickname=nick,
        real_name=real_name or "",
        team=team,
        country=country,
        role=role,
        rating=dec(round(rating, 2), 2),
        kpr=dec(round(kpr, 2), 2),
        adr=dec(round(adr, 1), 1),
        kast=dec(round(kast, 1), 1),
        survival_rate=dec(round(survival, 1), 1),
        mvp_count=int(mvp),
        avatar_url=PLAYER_AVATARS.get(nick, logo_url(nick, pick_bg(nick))),
        status=status,
    )


def win_rates(points1, points2, rng):
    diff = points1 - points2
    expected = 1.0 / (1.0 + 10 ** (-diff / 450.0))
    expected += rng.uniform(-0.02, 0.02)
    if expected < 0.18:
        expected = 0.18
    if expected > 0.82:
        expected = 0.82
    rate1 = (Decimal(str(expected)) * Decimal("100")).quantize(Decimal("0.1"), rounding=ROUND_HALF_UP)
    rate2 = (Decimal("100.0") - rate1).quantize(Decimal("0.1"))
    return rate1, rate2


def full_score(series_format, probability, rng):
    need = {"bo1": 1, "bo3": 2, "bo5": 3}[series_format]
    score1 = 0
    score2 = 0
    while score1 < need and score2 < need:
        if rng.random() < probability:
            score1 += 1
        else:
            score2 += 1
    return score1, score2


def partial_score(series_format, rng):
    options = {
        "bo1": [(0, 0)],
        "bo3": [(0, 0), (1, 0), (0, 1), (1, 1)],
        "bo5": [(0, 0), (1, 0), (0, 1), (1, 1), (2, 0), (0, 2), (2, 1), (1, 2), (2, 2)],
    }
    return rng.choice(options[series_format])


def classify(start, series_format, probability, rng, now):
    if start > now:
        return Match.Status.UPCOMING, 0, 0
    if now - start <= timedelta(hours=3):
        score1, score2 = partial_score(series_format, rng)
        return Match.Status.LIVE, score1, score2
    score1, score2 = full_score(series_format, probability, rng)
    return Match.Status.FINISHED, score1, score2


def spread_times(start_date, end_date, count):
    tz = timezone.get_current_timezone()
    start_dt = timezone.make_aware(datetime.combine(start_date, time(10, 0)), tz)
    end_dt = timezone.make_aware(datetime.combine(end_date, time(21, 0)), tz)
    span = (end_dt - start_dt).total_seconds()
    if span <= 0:
        span = 3600.0 * count
    times = []
    for index in range(count):
        offset = span * ((index + 0.5) / float(count))
        times.append(start_dt + timedelta(seconds=offset))
    return times


def order_sides(team_a, team_b):
    if team_a.ranking_points > team_b.ranking_points:
        return team_a, team_b
    if team_b.ranking_points > team_a.ranking_points:
        return team_b, team_a
    if team_a.id <= team_b.id:
        return team_a, team_b
    return team_b, team_a


def pairs(group):
    found = []
    for i in range(len(group)):
        for j in range(i + 1, len(group)):
            found.append((group[i], group[j]))
    return found


def winner_of(draft):
    if draft.status == Match.Status.FINISHED and draft.score1 != draft.score2:
        return draft.team1 if draft.score1 > draft.score2 else draft.team2
    if draft.win_rate1 >= draft.win_rate2:
        return draft.team1
    return draft.team2


def standings(group, matches):
    wins = {}
    for team in group:
        wins[team.id] = 0
    for draft in matches:
        if draft.status != Match.Status.FINISHED:
            continue
        winner = winner_of(draft)
        if winner.id in wins:
            wins[winner.id] += 1
    return sorted(group, key=lambda team: (-wins[team.id], -team.ranking_points, team.id))


def pick_eight(teams, region, rng):
    ranked = sorted(teams, key=lambda team: (-team.ranking_points, team.id))
    if region == "ALL":
        regional = list(ranked)
    else:
        regional = [team for team in ranked if team.region == region]
    picked = []
    for team in regional:
        if len(picked) >= 3:
            break
        picked.append(team)
    pool = [team for team in ranked if team not in picked]
    head = list(pool[:14])
    rng.shuffle(head)
    ordered = head + pool[14:]
    for team in ordered:
        if len(picked) >= 8:
            break
        picked.append(team)
    if len(picked) < 8:
        raise CommandError("可用战队不足 8 支")
    return picked


def make_draft(event, team_a, team_b, start, series_format, rng, now):
    team1, team2 = order_sides(team_a, team_b)
    if team1.id == team2.id:
        raise CommandError("对阵双方相同")
    rate1, rate2 = win_rates(team1.ranking_points, team2.ranking_points, rng)
    status, score1, score2 = classify(start, series_format, float(rate1) / 100.0, rng, now)
    return Draft(
        event=event,
        team1=team1,
        team2=team2,
        start_time=start,
        series_format=series_format,
        status=status,
        score1=score1,
        score2=score2,
        win_rate1=rate1,
        win_rate2=rate2,
        map_name=rng.choice(MAPS),
        region=event.host_region,
    )


def build_event_matches(event, teams, rng, now):
    picked = pick_eight(teams, event.host_region, rng)
    picked_sorted = sorted(picked, key=lambda team: (-team.ranking_points, team.id))
    group_a = [picked_sorted[0], picked_sorted[3], picked_sorted[4], picked_sorted[7]]
    group_b = [picked_sorted[1], picked_sorted[2], picked_sorted[5], picked_sorted[6]]
    times = iter(spread_times(event.start_date, event.end_date, 15))
    group_format = "bo1" if event.tier == Event.Tier.B else "bo3"
    drafts = []
    group_matches = []
    for group in (group_a, group_b):
        matchups = pairs(group)
        rng.shuffle(matchups)
        for team_a, team_b in matchups:
            draft = make_draft(event, team_a, team_b, next(times), group_format, rng, now)
            drafts.append(draft)
            group_matches.append(draft)
    rank_a = standings(group_a, [item for item in group_matches if item.team1 in group_a or item.team2 in group_a])
    rank_b = standings(group_b, [item for item in group_matches if item.team1 in group_b or item.team2 in group_b])
    semi1 = make_draft(event, rank_a[0], rank_b[1], next(times), "bo3", rng, now)
    semi2 = make_draft(event, rank_b[0], rank_a[1], next(times), "bo3", rng, now)
    drafts.extend([semi1, semi2])
    final_format = "bo5" if event.tier == Event.Tier.S else "bo3"
    drafts.append(make_draft(event, winner_of(semi1), winner_of(semi2), next(times), final_format, rng, now))
    return drafts


def ensure_showcase(drafts, rng):
    now = timezone.now()
    pool = [draft for draft in drafts if draft.event.status == Event.Status.ONGOING]
    if len(pool) < 5:
        latest = max((draft.event for draft in drafts), key=lambda event: (event.end_date, event.id))
        pool = [draft for draft in drafts if draft.event.id == latest.id]
    pool_sorted = sorted(pool, key=lambda draft: (draft.start_time, draft.team1.id, draft.team2.id))
    chosen = pool_sorted[-5:] if len(pool_sorted) >= 5 else list(pool_sorted)
    live_count = min(3, len(chosen))
    live_offsets = (30, 75, 120)
    for index, draft in enumerate(chosen[:live_count]):
        draft.start_time = now - timedelta(minutes=live_offsets[index])
        draft.status = Match.Status.LIVE
        draft.score1, draft.score2 = partial_score(draft.series_format, rng)
    upcoming_hours = (2, 4)
    for index, draft in enumerate(chosen[live_count:live_count + 2]):
        draft.start_time = now + timedelta(hours=upcoming_hours[index])
        draft.status = Match.Status.UPCOMING
        draft.score1 = 0
        draft.score2 = 0


def stat_numbers(player, maps_played, won, rng):
    rating = float(player.rating)
    kills = 0
    deaths = 0
    assists = 0
    for _ in range(maps_played):
        kill_roll = int(round(rng.gauss(15.5 * rating, 2.4)))
        death_roll = int(round(rng.gauss(16.5 / max(rating, 0.75), 2.2)))
        if won:
            kill_roll += rng.randint(0, 3)
            death_roll -= 1
        else:
            death_roll += rng.randint(0, 2)
        kills += max(4, kill_roll)
        deaths += max(4, death_roll)
        assists += rng.randint(2, 7)
    adr = float(player.adr) + rng.uniform(-6, 6)
    adr = min(125, max(48, adr))
    series_rating = rating + rng.uniform(-0.12, 0.12)
    if won:
        series_rating += 0.05
    series_rating = min(1.75, max(0.55, series_rating))
    return {
        "kills": kills,
        "deaths": deaths,
        "assists": assists,
        "adr": dec(round(adr, 1), 1),
        "rating": dec(round(series_rating, 2), 2),
    }


def wipe():
    MatchReview.objects.all().delete()
    MatchStat.objects.all().delete()
    Transfer.objects.all().delete()
    Match.objects.all().delete()
    Player.objects.all().delete()
    Event.objects.all().delete()
    Team.objects.all().delete()
    # 重置核心表自增序列：每次重建后 id 固定（社区种子帖里的关联卡片 id 依赖稳定的种子顺序）；
    # 社区表（帖子 / 评论 / 点赞）不清空、也不重置。
    if connection.vendor == "sqlite":
        with connection.cursor() as cursor:
            cursor.execute(
                "DELETE FROM sqlite_sequence WHERE name IN ("
                "'core_team','core_player','core_event','core_match','core_matchstat','core_transfer','core_matchreview')"
            )


def create_teams():
    now = timezone.now()
    rows = []
    for index, (short, name, region, country, points) in enumerate(TEAMS):
        description = TEAM_DESC.get(short) or ("%s 是一支来自%s的职业战队，当前世界积分 %d。" % (name, country, points))
        rows.append(
            Team(
                name=name,
                short_name=short,
                region=region,
                country=country,
                ranking_points=points,
                logo_url=team_logo_url(short) or logo_url(short, REGION_BG.get(region, "111827")),
                description=description,
                created_at=now - timedelta(days=420 - index * 4),
            )
        )
    Team.objects.bulk_create(rows, batch_size=100)
    return {team.short_name: team for team in Team.objects.all()}


def create_players(team_map):
    used = set()
    for roster in ROSTERS.values():
        for nick, _real, _country, _role in roster:
            if nick in used:
                raise CommandError("选手昵称重复: %s" % nick)
            used.add(nick)
    for rows_ in BENCH.values():
        for nick, _real, _country, _role in rows_:
            if nick in used:
                raise CommandError("选手昵称重复: %s" % nick)
            used.add(nick)
    for nick, _real, _country in FREE_AGENTS:
        used.add(nick)
    missing = [key for key in ROSTERS if key not in team_map]
    if missing:
        raise CommandError("名单战队不存在: %s" % ",".join(missing))
    for short in NO_ROSTER:
        if ROSTERS.get(short) or BENCH.get(short):
            raise CommandError("无现役阵容的战队不应登记选手: %s" % short)

    rows = []
    for short, _name, _region, _country, _points in TEAMS:
        team = team_map[short]
        roster = ROSTERS.get(short)
        if roster is None:
            raise CommandError("缺少真实选手名单: %s" % short)
        for nick, real_name, country, role in roster:
            rows.append(make_player(nick, real_name, team, country, role, Player.Status.ACTIVE))
        for nick, real_name, country, role in BENCH.get(short, []):
            rows.append(make_player(nick, real_name, team, country, role, Player.Status.BENCHED))
    for index, (nick, real_name, country) in enumerate(FREE_AGENTS):
        rows.append(make_player(nick, real_name, None, country, "Rifler", Player.Status.FREE_AGENT))
    Player.objects.bulk_create(rows, batch_size=200)


def create_events():
    today = timezone.localdate()
    region_of = {}
    rows = []
    for name, tier, prize, start, end, location, region in EVENTS:
        if end < today:
            status = Event.Status.FINISHED
        elif start > today:
            status = Event.Status.UPCOMING
        else:
            status = Event.Status.ONGOING
        description = EVENT_DESC.get(name) or ("%s，%s级赛事，举办地%s，奖金池 %d 美元。" % (name, tier, location, prize))
        region_of[name] = region
        rows.append(
            Event(
                name=name,
                tier=tier,
                prize_pool=money(prize),
                start_date=start,
                end_date=end,
                location=location,
                status=status,
                logo_url=logo_url(name, "0f172a"),
                description=description,
            )
        )
    Event.objects.bulk_create(rows, batch_size=50)
    events = []
    for event in Event.objects.order_by("start_date", "id"):
        event.host_region = region_of[event.name]
        events.append(event)
    return events


def create_matches(teams, events):
    rng = random.Random(42)
    now = timezone.now()
    drafts = []
    for event in events:
        drafts.extend(build_event_matches(event, teams, rng, now))
    ensure_showcase(drafts, rng)
    rows = []
    for draft in drafts:
        rows.append(
            Match(
                event_id=draft.event.id,
                team1_id=draft.team1.id,
                team2_id=draft.team2.id,
                start_time=draft.start_time,
                format=draft.series_format,
                status=draft.status,
                score1=draft.score1,
                score2=draft.score2,
                win_rate1=draft.win_rate1,
                win_rate2=draft.win_rate2,
                map_name=draft.map_name,
                region=draft.region,
            )
        )
    Match.objects.bulk_create(rows, batch_size=200)


def create_stats():
    roster = {}
    for player in Player.objects.filter(status=Player.Status.ACTIVE).exclude(team_id=None):
        roster.setdefault(player.team_id, []).append(player)
    rows = []
    matches = Match.objects.filter(status__in=[Match.Status.FINISHED, Match.Status.LIVE]).only(
        "id", "team1_id", "team2_id", "score1", "score2", "status"
    )
    for match in matches.iterator():
        maps_played = match.score1 + match.score2
        if maps_played <= 0:
            maps_played = 1
        winner_id = None
        if match.status == Match.Status.FINISHED:
            winner_id = match.team1_id if match.score1 > match.score2 else match.team2_id
        for team_id in (match.team1_id, match.team2_id):
            won = winner_id == team_id
            for player in roster.get(team_id, []):
                rng = random.Random(match.id * 10007 + player.id * 97)
                numbers = stat_numbers(player, maps_played, won, rng)
                rows.append(MatchStat(match_id=match.id, player_id=player.id, **numbers))
    MatchStat.objects.bulk_create(rows, batch_size=500)
    return len(rows)


def create_transfers():
    teams = list(Team.objects.order_by("id"))
    players = list(Player.objects.all())
    active = [player for player in players if player.status == Player.Status.ACTIVE and player.team_id]
    active.sort(key=lambda player: player.id)
    free_agents = [player for player in players if player.status == Player.Status.FREE_AGENT]
    benched = [player for player in players if player.status == Player.Status.BENCHED]
    rows = []
    base = date(2025, 1, 8)
    for index, player in enumerate(active[:24]):
        others = [team for team in teams if team.id != player.team_id]
        source = None if index % 6 == 0 else others[index % len(others)]
        rows.append(
            Transfer(
                player_id=player.id,
                from_team_id=source.id if source else None,
                to_team_id=player.team_id,
                transfer_type=Transfer.Type.JOIN,
                transfer_date=base + timedelta(days=16 * index),
                note="以自由人身份加盟" if source is None else "自 %s 转会加盟" % source.short_name,
            )
        )
    for index, player in enumerate(free_agents):
        source = teams[(index * 4 + 1) % len(teams)]
        rows.append(
            Transfer(
                player_id=player.id,
                from_team_id=source.id,
                to_team_id=None,
                transfer_type=Transfer.Type.LEAVE,
                transfer_date=date(2025, 6, 1) + timedelta(days=40 * index),
                note="合同到期，离开 %s" % source.short_name,
            )
        )
    for index, player in enumerate(active[24:28]):
        dest = teams[(index + 7) % len(teams)]
        if dest.id == player.team_id:
            dest = teams[(index + 8) % len(teams)]
        rows.append(
            Transfer(
                player_id=player.id,
                from_team_id=player.team_id,
                to_team_id=dest.id,
                transfer_type=Transfer.Type.LOAN,
                transfer_date=date(2026, 3, 2) + timedelta(days=21 * index),
                note="租借至 %s，阶段结束后回归" % dest.short_name,
            )
        )
    bench_source = benched if len(benched) >= 4 else active[28:32]
    for index, player in enumerate(bench_source[:4]):
        rows.append(
            Transfer(
                player_id=player.id,
                from_team_id=player.team_id,
                to_team_id=player.team_id,
                transfer_type=Transfer.Type.BENCHED,
                transfer_date=date(2026, 5, 12) + timedelta(days=18 * index),
                note="竞争失利，进入替补席",
            )
        )
    Transfer.objects.bulk_create(rows, batch_size=100)
    return len(rows)


def verify():
    team_count = Team.objects.count()
    player_count = Player.objects.count()
    event_count = Event.objects.count()
    match_count = Match.objects.count()
    transfer_count = Transfer.objects.count()
    if team_count < 30:
        raise CommandError("战队数量不足: %s" % team_count)
    if player_count < 80:
        raise CommandError("选手数量不足: %s" % player_count)
    if event_count < 15:
        raise CommandError("赛事数量不足: %s" % event_count)
    if match_count < 200:
        raise CommandError("比赛数量不足: %s" % match_count)
    if transfer_count < 30:
        raise CommandError("转会数量不足: %s" % transfer_count)
    for status in (Match.Status.UPCOMING, Match.Status.LIVE, Match.Status.FINISHED):
        if not Match.objects.filter(status=status).exists():
            raise CommandError("比赛缺少状态: %s" % status)
    months = set()
    for start_time in Match.objects.values_list("start_time", flat=True).iterator():
        months.add(timezone.localtime(start_time).strftime("%Y-%m"))
    if "2025-01" not in months or "2026-12" not in months:
        raise CommandError("比赛月份未覆盖 2025-01 到 2026-12")
    for nick in ("ZywOo", "donk", "NiKo", "m0NESY", "Aleksib"):
        if not Player.objects.filter(nickname=nick).exists():
            raise CommandError("缺少选手 %s" % nick)
    missing_avatar = Player.objects.exclude(avatar_url__startswith="/media/players/").count()
    if missing_avatar:
        raise CommandError("有 %d 名选手没有匹配真实头像" % missing_avatar)
    bad_maps = set(Match.objects.values_list("map_name", flat=True)) - set(MAPS)
    if bad_maps:
        raise CommandError("存在未登记地图: %s" % ",".join(sorted(bad_maps)))
    for team in Team.objects.all():
        active_count = team.players.filter(status=Player.Status.ACTIVE).count()
        if team.short_name in NO_ROSTER:
            if team.players.exists():
                raise CommandError("%s 当前无现役阵容，不应登记选手" % team.short_name)
        elif active_count < 3:
            raise CommandError("%s 现役不足 3 人" % team.short_name)
    if Match.objects.filter(team1_id=F("team2_id")).exists():
        raise CommandError("存在相同对阵双方")
    if Match.objects.filter(status=Match.Status.UPCOMING).exclude(score1=0, score2=0).exists():
        raise CommandError("未开始比赛不应有比分")
    series_need = {"bo1": 1, "bo3": 2, "bo5": 3}
    for series_format, score1, score2, status in Match.objects.values_list("format", "score1", "score2", "status").iterator():
        need = series_need[series_format]
        high = score1 if score1 >= score2 else score2
        low = score2 if score1 >= score2 else score1
        if status == Match.Status.FINISHED and (high != need or low >= need or score1 == score2):
            raise CommandError("已结束比赛比分不合法: %s %s-%s" % (series_format, score1, score2))
        if status == Match.Status.LIVE and high >= need:
            raise CommandError("进行中比赛比分已结束系列赛: %s %s-%s" % (series_format, score1, score2))
    for rate1, rate2 in Match.objects.values_list("win_rate1", "win_rate2").iterator():
        if rate1 + rate2 != Decimal("100.0"):
            raise CommandError("胜率之和不为 100: %s + %s" % (rate1, rate2))
    average = Match.objects.aggregate(value=Avg("win_rate1"))["value"]
    if average is None or average < 50:
        raise CommandError("主队胜率均值异常")
    for series_format in ("bo1", "bo3", "bo5"):
        if not Match.objects.filter(format=series_format).exists():
            raise CommandError("缺少赛制 %s" % series_format)


def run_seed():
    with transaction.atomic():
        wipe()
        team_map = create_teams()
        create_players(team_map)
        events = create_events()
        teams = list(Team.objects.order_by("-ranking_points", "id"))
        create_matches(teams, events)
        create_stats()
        create_transfers()
        # 社区帖子/评论/点赞不随 wipe 清空（保留真实用户留言），只在缺失时补官方种子帖
        ensure_seed_posts()
        verify()
    return {
        "teams": Team.objects.count(),
        "players": Player.objects.count(),
        "events": Event.objects.count(),
        "matches": Match.objects.count(),
        "transfers": Transfer.objects.count(),
        "stats": MatchStat.objects.count(),
        "live": Match.objects.filter(status=Match.Status.LIVE).count(),
        "upcoming": Match.objects.filter(status=Match.Status.UPCOMING).count(),
        "finished": Match.objects.filter(status=Match.Status.FINISHED).count(),
    }


class Command(BaseCommand):
    help = "初始化 CSGO 赛事演示数据（会清空核心业务表后重建，社区帖子/评论保留）"

    def add_arguments(self, parser):
        parser.add_argument(
            "--community-only",
            action="store_true",
            help="只补齐社区官方种子帖（不动赛事数据，也不删除用户帖子/评论）",
        )

    def handle(self, *args, **options):
        if options.get("community_only"):
            created = ensure_seed_posts()
            self.stdout.write(
                self.style.SUCCESS(
                    "社区种子帖完成：新建 %d 条，现有种子帖 %d 条" % (created, seed_post_count())
                )
            )
            return
        counts = run_seed()
        self.stdout.write(
            self.style.SUCCESS(
                "种子数据完成：战队 %(teams)d，选手 %(players)d，赛事 %(events)d，比赛 %(matches)d"
                "（已结束 %(finished)d / 进行中 %(live)d / 未开始 %(upcoming)d），转会 %(transfers)d，对局明细 %(stats)d"
                % counts
            )
        )
