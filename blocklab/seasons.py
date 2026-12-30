"""The time of year. A world has a year: 0 is the first day of spring, 0.25 of summer, 0.5 of fall and 0.75 of winter. It
goes by as people play, a season every few days of the game (the world setting 'seasonDays'), or stays at one season
(the setting 'season').

The browsers draw it (web/js/seasons.js): leaves, grass, flowers and snow. Here it makes some weather likelier, and says
which animals are about and how many. How much of it a place gets depends on its climate: a forest changes the most, a
desert or a jungle hardly at all, and where it's cold there's snow all year.
"""

import math

NAMES = ('spring', 'summer', 'fall', 'winter')
SETTINGS = ('cycle', *NAMES, 'none')  # 'none': no seasons at all
MIDDLE = {'spring': 0.13, 'summer': 0.36, 'fall': 0.63, 'winter': 0.88}  # what each looks like at its best
START = 0.13
DAYS = 6  # days of the game in a season: about an hour
DAY_SECONDS = 600

# how much likelier each kind of weather is (1: as usual)
WEATHER = {
    'spring': {'rain': 2, 'drizzle': 2, 'fog': 1.2, 'windy': 0.8},
    'summer': {'clear': 1.8, 'storm': 1.6, 'rain': 0.6, 'drizzle': 0.5, 'fog': 0.4},
    'fall': {'windy': 2.2, 'fog': 2, 'cloudy': 1.4, 'storm': 0.6},
    'winter': {'cloudy': 1.6, 'drizzle': 1.6, 'rain': 1.4, 'storm': 0.6, 'windy': 1.2},
}

ASLEEP = {'bear', 'hedgehog', 'frog', 'snake', 'turtle', 'raccoon', 'lizard'}  # all winter, wherever there is one
AWAY = {'duck', 'goose', 'bee', 'butterfly', 'flamingo'}  # gone, or not hatched yet
MANY = {'spring': 1.15, 'summer': 1.2, 'fall': 0.9, 'winter': 0.35}  # how many animals, against the usual


def name(year):
    return NAMES[int(year * 4) % 4]


def change(t):
    """How much a place's looks change with the season, from its climate (0 the coldest, 1 the hottest)."""
    return max(0.12, min(1.0, 1 - (t - 0.58) / 0.16))


def warmth(year):
    """How much warmer than usual it is, from -1 in the middle of winter to 1 in the middle of summer."""
    return math.cos(2 * math.pi * (year - 0.4))


class Seasons:
    def __init__(self, room):
        self.room = room
        self.year = START

    @property
    def setting(self):
        s = self.room.world.settings.get('season', 'cycle') if self.room.world else 'none'
        return s if s in SETTINGS else 'cycle'

    @property
    def on(self):
        return self.setting != 'none'

    @property
    def now(self):
        """The time of year, or None in a world that has none."""
        s = self.setting
        return None if s == 'none' else self.year if s == 'cycle' else MIDDLE[s]

    @property
    def name(self):
        return name(self.now) if self.on else None

    def load(self, saved):
        self.year = float(saved) % 1 if isinstance(saved, (int, float)) else START

    def tick(self, dt):
        if self.setting == 'cycle':
            days = float(self.room.world.settings.get('seasonDays') or DAYS)
            self.year = (self.year + dt / (4 * max(0.05, days) * DAY_SECONDS)) % 1

    def go_to(self, season):
        """Jumps to a season. If the world stays at one, it stays at this one from now on."""
        self.year = MIDDLE[season]
        if self.setting != 'cycle':
            self.room.world.settings['season'] = season

    def weather(self, odds):
        """The odds of what comes next, for the time of year."""
        more = WEATHER.get(self.name, {})
        return {k: v * more.get(k, 1) for k, v in odds.items()}

    def snows(self, t):
        """Whether what falls is snow where the climate is like this."""
        return self.on and self.now > 0.72 and 0.62 > t

    def about(self, kind, t):
        """How likely an animal is to be about, against the usual (1), where the climate is like this."""
        s, k = self.name, change(t)
        if s is None or t < 0.2:  # (where it's always cold, they're used to it)
            return 1
        if s == 'winter' and k > 0.5 and (kind in ASLEEP or kind in AWAY):
            return 0
        if s == 'fall' and self.now > 0.68 and kind in ('bee', 'butterfly'):
            return 0
        more = {'bee': 1.6, 'butterfly': 1.6, 'bird': 1.3}.get(kind, 1) if s in ('spring', 'summer') else 1
        return (1 + (MANY[s] - 1) * k) * more
