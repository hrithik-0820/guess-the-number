"""The rules of the game. Nothing in this file knows about the screen."""

import json
import random
import re
import time
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace
from urllib.parse import urlsplit

DATA_FILE = Path(__file__).parent / 'game_data.json'

LEVELS = {
    'easy': {'tries': 8, 'max_num': 50, 'points': 1},
    'medium': {'tries': 6, 'max_num': 75, 'points': 3},
    'difficult': {'tries': 5, 'max_num': 100, 'points': 5},
    'extreme': {'tries': 5, 'max_num': 150, 'points': 10},
    'impossible': {'tries': 3, 'max_num': 200, 'points': 50},
}

# Climb mode: every win moves you to the next, harder stage.
CLIMB_STAGES = [
    {'tries': 5, 'max_num': 20},
    {'tries': 6, 'max_num': 50},
    {'tries': 6, 'max_num': 75},
    {'tries': 6, 'max_num': 100},
    {'tries': 6, 'max_num': 150},
    {'tries': 6, 'max_num': 200},
]
MODES = [*LEVELS, 'climb']

DAILY_MAX = 100
DAILY_TRIES = 7

VERSUS_MAX = 100
VERSUS_TARGET = 3    # first to win this many rounds wins the match
BOT_LEVELS = ['easy', 'normal', 'hard']

LIVES = 3
ROUND_SECONDS = 30   # time limit in timed mode
TIMED_BONUS = 2      # extra points for winning a timed round


def climb_stage(stage):
    if stage <= len(CLIMB_STAGES):
        return CLIMB_STAGES[stage - 1]
    # Past the last stage the range stays at 200, but you keep losing a try.
    extra = stage - len(CLIMB_STAGES)
    return {'tries': max(3, 6 - extra), 'max_num': 200}


def local_time(data):
    """The time where the player is. The online server can be in another time zone,
    so on the website data['utc_offset'] says how many minutes to add."""
    if 'utc_offset' not in data:
        return datetime.now()
    return datetime.now(timezone.utc).replace(tzinfo=None) + timedelta(minutes=data['utc_offset'])


# ---------- Checking what people type ----------

def parse_guess(text, max_num):
    """Returns the typed text as a number, or None if it isn't a valid guess."""
    text = str(text or '').strip()
    if text.isdecimal() and len(text) <= 3 and int(text) <= max_num:
        return int(text)
    return None


def clean_name(name):
    """Removes invisible characters and extra spaces, and shortens long names."""
    visible = ''.join(c for c in str(name or '') if c.isprintable())
    return ' '.join(visible.split())[:MAX_NAME_LENGTH].strip()


# ---------- Achievements ----------
# Each one has a name, a description, and a test that is run after every round.
# To add your own, copy a line, give it a new key and change the test.

def best(game, mode):
    return game.data['high_scores'][mode]


def just_won(game):
    return game.status == 'won'


ACHIEVEMENTS = {
    'first_win': ('Off the mark', 'Win a round',
                  lambda g: g.data['stats']['won'] >= 1),
    'close_call': ('Close call', 'Win on your very last try',
                   lambda g: just_won(g) and g.tries == 0),
    'psychic': ('Psychic', 'Find the number on your first guess',
                lambda g: just_won(g) and len(g.guesses) == 1),
    'quick': ('Quick thinker', 'Win a timed round with 20 seconds to spare',
              lambda g: just_won(g) and g.timed and g.seconds_left() >= 20),
    'blind': ('Flying blind', 'Win on Medium or harder with the number line off',
              lambda g: just_won(g) and g.max_num >= 75 and not g.saw_number_line),
    'streak_5': ('On a roll', 'Win 5 rounds in a row',
                 lambda g: g.data['stats']['best_streak'] >= 5),
    'streak_10': ('Unstoppable', 'Win 10 rounds in a row',
                  lambda g: g.data['stats']['best_streak'] >= 10),
    'played_100': ('Dedicated', 'Play 100 rounds',
                   lambda g: g.data['stats']['played'] >= 100),
    'easy_100': ('Easy street', 'Score 100 in one Easy game',
                 lambda g: best(g, 'easy') >= 100),
    'medium_100': ('Happy medium', 'Score 100 in one Medium game',
                   lambda g: best(g, 'medium') >= 100),
    'difficult_30': ('Hard worker', 'Score 30 in one Difficult game',
                     lambda g: best(g, 'difficult') >= 30),
    'extreme_win': ('Against the odds', 'Win a round on Extreme',
                    lambda g: best(g, 'extreme') > 0),
    'impossible_win': ('So you say', 'Win a round on Impossible',
                       lambda g: best(g, 'impossible') > 0),
    'climb_3': ('Base camp', 'Clear 3 stages in Climb',
                lambda g: best(g, 'climb') >= 3),
    'climb_6': ('Summit', 'Clear all 6 main stages in Climb',
                lambda g: best(g, 'climb') >= 6),
    'climb_8': ('Thin air', 'Clear 8 stages in Climb',
                lambda g: best(g, 'climb') >= 8),
    'daily_1': ('Number of the day', 'Solve a daily number',
                lambda g: daily_stats(g.data)['won'] >= 1),
    'daily_7': ('Seven for seven', 'Solve the daily number 7 days in a row',
                lambda g: daily_stats(g.data)['best_streak'] >= 7),
    'beat_bot': ('Circuit breaker', 'Win a match against the computer',
                 lambda g: any(r['won'] for r in g.data['versus'].values())),
    'beat_hard': ('Machine beater', 'Win a match against the Hard computer',
                  lambda g: g.data['versus']['hard']['won'] >= 1),
}


def unlock_achievements(game):
    """Saves any newly earned achievements and returns their names."""
    names = []
    for key, (name, description, is_earned) in ACHIEVEMENTS.items():
        if key not in game.data['achievements'] and is_earned(game):
            game.data['achievements'][key] = local_time(game.data).date().isoformat()
            names.append(name)
    return names


def unlock_from_records(data):
    """For Daily and Versus: checks totals only, not how a round was played."""
    return unlock_achievements(SimpleNamespace(data=data, status=None))


# ---------- Profiles, saving and loading ----------
# The save file looks like this ("online" is the address of the online server):
#   {"current": "Sam", "profiles": {"Sam": {...}, "Alex": {...}}, "online": "https://..."}

FIRST_PROFILE = 'Player 1'
MAX_NAME_LENGTH = 16


def empty_records():
    """Everything that "Reset progress" clears."""
    return {
        'high_scores': {mode: 0 for mode in MODES},
        'stats': {'played': 0, 'won': 0, 'guesses_in_wins': 0, 'best_streak': 0},
        'achievements': {},   # the key of each unlocked achievement and the date
        'daily': {},          # one entry per day: {"guesses": [...], "won": true}
        'versus': {level: {'won': 0, 'lost': 0} for level in BOT_LEVELS},
    }


def empty_profile():
    return {
        **empty_records(),
        'settings': {'sound': True, 'range_bar': True, 'timed': False, 'friend': 'Guest'},
    }


def keep_trying(action):
    """OneDrive or a virus scanner can lock the file for a moment, so try a few times."""
    for _ in range(5):
        try:
            return action()
        except PermissionError:
            time.sleep(0.1)
    return action()


def read_file():
    try:
        file = json.loads(keep_trying(lambda: DATA_FILE.read_text(encoding='utf-8')))
        if 'profiles' not in file:
            # A save from before profiles existed becomes the first profile.
            file = {'current': FIRST_PROFILE, 'profiles': {FIRST_PROFILE: file}}
        for profile in file['profiles'].values():
            if not all(isinstance(section, dict) for section in profile.values()):
                raise TypeError('a section of the save file is not readable')
        if file.get('current') not in file['profiles']:
            file['current'] = next(iter(file['profiles']))
        return file
    except FileNotFoundError:
        pass
    except (ValueError, TypeError, KeyError, AttributeError, StopIteration):
        # The file is damaged. Keep a copy instead of writing over it.
        keep_trying(lambda: DATA_FILE.replace(DATA_FILE.with_suffix('.damaged.json')))
    return {'current': FIRST_PROFILE, 'profiles': {FIRST_PROFILE: {}}}


def write_file(file):
    # Write a new file first and then swap it in, so that a crash or a power cut
    # halfway through can never leave you with half a save.
    new_file = DATA_FILE.with_suffix('.new.json')
    keep_trying(lambda: new_file.write_text(json.dumps(file, indent=2), encoding='utf-8'))
    keep_trying(lambda: new_file.replace(DATA_FILE))


def is_count(value):
    return type(value) is int and 0 <= value < 10 ** 9


def is_daily_result(day, result):
    try:
        return (date.fromisoformat(day).isoformat() == day
                and result['won'] in (True, False, None)
                and len(result['guesses']) <= DAILY_TRIES
                and all(is_count(number) and number <= DAILY_MAX for number in result['guesses']))
    except (ValueError, TypeError, KeyError):
        return False


def fill_in(defaults, saved):
    """Copies saved values over the defaults, skipping any that make no sense."""
    for key, default in defaults.items():
        value = saved.get(key)
        if isinstance(default, dict):
            if isinstance(value, dict):
                fill_in(default, value)
        elif is_count(value) if type(default) is int else type(value) is type(default):
            defaults[key] = value


def load_profile(saved):
    """Turns a saved profile into usable data, with defaults for anything missing or wrong."""
    sections = {name: section for name, section in saved.items() if isinstance(section, dict)}
    data = empty_profile()
    fill_in(data, sections)
    data['achievements'] = {key: day for key, day in sections.get('achievements', {}).items()
                            if key in ACHIEVEMENTS and isinstance(day, str)}
    data['daily'] = {day: result for day, result in sections.get('daily', {}).items()
                     if is_daily_result(day, result)}
    data['settings']['friend'] = clean_name(data['settings']['friend']) or 'Guest'
    data['unsaved'] = False
    return data


def load_data():
    """Returns the current profile from the save file."""
    file = read_file()
    data = load_profile(file['profiles'][file['current']])
    data['name'] = file['current']
    return data


def save_data(data):
    """Saves the profile. The website puts its own save function in data['save']."""
    data.get('save', save_to_file)(data)


def save_to_file(data):
    """If this fails, data['unsaved'] is True and the app tries again."""
    try:
        file = read_file()
        if DATA_FILE.exists() and data['name'] not in file['profiles']:
            data['unsaved'] = False
            return   # this profile was renamed or deleted in the meantime
        file['profiles'][data['name']] = {key: data[key] for key in empty_profile()}
        write_file(file)
        data['unsaved'] = False
    except OSError:
        data['unsaved'] = True


def online_address():
    """The web address of the online server, or '' if it hasn't been set up."""
    address = read_file().get('online', '')
    return address if tidy_address(address) else ''


def set_online_address(address):
    file = read_file()
    file['online'] = address
    write_file(file)


def tidy_address(text):
    """Returns a complete web address, or None if the text isn't one."""
    text = str(text or '').strip()
    if '://' not in text:
        text = 'https://' + text
    try:
        parts = urlsplit(text)
        host, port = parts.hostname or '', parts.port
    except ValueError:
        return None
    if parts.username is not None or not re.fullmatch(r'[a-z0-9.-]+', host):
        return None
    is_this_computer = host in ('localhost', '127.0.0.1')
    if not (is_this_computer and parts.scheme == 'http' or '.' in host and parts.scheme == 'https'):
        return None
    return f'{parts.scheme}://{host}' + (f':{port}' if port else '')


def profile_names():
    return list(read_file()['profiles'])


def name_problem(name):
    """Says what is wrong with a new profile name, or returns None if it is fine."""
    if not name:
        return 'Please enter a name'
    if len(name) > MAX_NAME_LENGTH:
        return f'Please use {MAX_NAME_LENGTH} characters or fewer'
    if name.lower() in [other.lower() for other in profile_names()]:
        return 'That name is already taken'
    return None


def add_profile(name):
    file = read_file()
    file['profiles'][name] = {}
    file['current'] = name
    write_file(file)


def switch_profile(name):
    file = read_file()
    file['current'] = name
    write_file(file)


def rename_profile(old, new):
    file = read_file()
    # Rebuilding the dictionary keeps the profiles in the same order.
    file['profiles'] = {new if name == old else name: profile
                        for name, profile in file['profiles'].items()}
    if file['current'] == old:
        file['current'] = new
    write_file(file)


def delete_profile(name):
    file = read_file()
    if len(file['profiles']) > 1:
        del file['profiles'][name]
        if file['current'] == name:
            file['current'] = next(iter(file['profiles']))
        write_file(file)


def reset_progress(data):
    """Clears scores, stats, awards and daily results, but keeps the settings."""
    data.update(empty_records())
    save_data(data)


# ---------- You guess the computer's number ----------

class Game:
    """One game lasts until you lose all your lives. It is made of many rounds."""

    def __init__(self, data):
        self.data = data
        self.new_game('easy')
        # Give credit for anything earned before achievements existed.
        if unlock_achievements(self):
            save_data(self.data)

    def new_game(self, level):
        self.level = level
        self.score = 0
        self.streak = 0
        self.lives = LIVES
        self.stage = 1              # only used in Climb
        self.new_round()

    def new_round(self):
        rules = climb_stage(self.stage) if self.level == 'climb' else LEVELS[self.level]
        self.max_num = rules['max_num']
        self.tries = rules['tries']
        self.secret_number = random.randint(0, self.max_num)
        self.guesses = []
        self.low = 0                # lowest number it could still be
        self.high = self.max_num    # highest number it could still be
        self.hint_used = False
        self.saw_number_line = False
        self.unlocked = []          # names of achievements earned this round
        self.timed = False
        self.deadline = None        # when the clock runs out (timed mode only)
        self.status = 'playing'     # 'playing', 'won', 'lost' or 'game_over'
        self.mood = 'start'         # decides the message colour
        self.message = 'Make your first guess'

    @property
    def high_score(self):
        return self.data['high_scores'][self.level]

    def clock_is_waiting(self):
        """True in timed mode until you make your first move."""
        first_move = not self.guesses and not self.hint_used
        return first_move and self.data['settings']['timed']

    def points_for_win(self, unused_tries):
        if self.level == 'climb':
            return 1   # in Climb, your score is the number of stages cleared
        # Unused tries multiply the points, so quick wins are worth more.
        points = LEVELS[self.level]['points'] * (1 + unused_tries)
        if self.timed or self.clock_is_waiting():
            points += TIMED_BONUS
        return points

    def start_clock(self):
        """The clock starts on your first move, so you are never caught unready."""
        if self.clock_is_waiting():
            self.timed = True
            self.deadline = time.monotonic() + ROUND_SECONDS

    def seconds_left(self):
        return max(0, self.deadline - time.monotonic())

    def check_time(self):
        """Ends the round and returns True if the clock has run out."""
        if self.status == 'playing' and self.timed and self.seconds_left() == 0:
            self.lose_round("Time's up!")
            return True
        return False

    def guess(self, number):
        self.start_clock()
        if self.data['settings']['range_bar']:
            self.saw_number_line = True
        self.guesses.append(number)
        self.tries -= 1

        if number == self.secret_number:
            self.low = self.high = number
            self.win_round()
            return

        if number > self.secret_number:
            self.mood = 'high'
            self.message = f'{number} is too high'
            self.high = min(self.high, number - 1)
        else:
            self.mood = 'low'
            self.message = f'{number} is too low'
            self.low = max(self.low, number + 1)

        if self.tries == 0:
            self.lose_round('Out of tries!')

    def can_use_hint(self):
        return self.status == 'playing' and not self.hint_used and self.tries > 1

    def use_hint(self):
        self.start_clock()
        self.hint_used = True
        self.tries -= 1
        kind = 'even' if self.secret_number % 2 == 0 else 'odd'
        self.mood = 'start'
        self.message = f'The number is {kind}'

    def win_round(self):
        points = self.points_for_win(self.tries)
        self.score += points
        self.streak += 1
        self.status = self.mood = 'won'
        if self.level == 'climb':
            self.message = f'Stage {self.stage} cleared'
            self.stage += 1
        else:
            self.message = f'You found it! +{points}'

        stats = self.data['stats']
        stats['played'] += 1
        stats['won'] += 1
        stats['guesses_in_wins'] += len(self.guesses)
        stats['best_streak'] = max(stats['best_streak'], self.streak)
        if self.score > self.high_score:
            self.data['high_scores'][self.level] = self.score
            self.message += ', a new best'
        self.unlocked = unlock_achievements(self)
        save_data(self.data)

    def lose_round(self, reason):
        self.lives -= 1
        self.streak = 0
        self.mood = 'lost'
        self.status = 'lost' if self.lives > 0 else 'game_over'
        self.message = f'{reason} It was {self.secret_number}'
        self.data['stats']['played'] += 1
        self.unlocked = unlock_achievements(self)
        save_data(self.data)


# ---------- The computer guesses your number ----------

class ComputerGuesser:
    """Binary search: always guess the middle, then throw away the wrong half."""

    def __init__(self, max_num=100):
        self.low = 0
        self.high = max_num
        self.count = 0
        self.status = 'playing'     # 'playing', 'found' or 'impossible'
        self.next_guess()

    def next_guess(self):
        if self.low > self.high:
            self.status = 'impossible'   # the answers contradict each other
            return
        self.number = (self.low + self.high) // 2
        self.count += 1

    def answer(self, reply):
        if reply == 'correct':
            self.status = 'found'
        elif reply == 'higher':
            self.low = self.number + 1
            self.next_guess()
        elif reply == 'lower':
            self.high = self.number - 1
            self.next_guess()


# ---------- One hidden number, shared by Daily and Versus ----------

class Hunt:
    def __init__(self, secret_number, max_num):
        self.secret_number = secret_number
        self.max_num = max_num
        self.guesses = []
        self.low = 0
        self.high = max_num

    def guess(self, number):
        """Returns 'high', 'low' or 'won'."""
        self.guesses.append(number)
        if number > self.secret_number:
            self.high = min(self.high, number - 1)
            return 'high'
        if number < self.secret_number:
            self.low = max(self.low, number + 1)
            return 'low'
        self.low = self.high = number
        return 'won'


# ---------- Daily number ----------

def daily_number(day):
    # Starting the random generator from the date gives everyone the same number.
    return random.Random(f'guess the number {day.isoformat()}').randint(0, DAILY_MAX)


class Daily:
    """One number and one attempt per day. Every guess is saved as you make it."""

    def __init__(self, data):
        self.data = data
        self.day = local_time(data).date()
        self.unlocked = []
        self.hunt = Hunt(daily_number(self.day), DAILY_MAX)
        self.mood = 'start'
        saved = data['daily'].get(self.day.isoformat(), {'guesses': []})
        for number in saved['guesses']:
            self.mood = self.hunt.guess(number)
        self.update_status()

    @property
    def tries(self):
        return DAILY_TRIES - len(self.hunt.guesses)

    def update_status(self):
        if self.mood == 'won':
            self.status = 'won'
        elif self.tries <= 0:
            self.status = self.mood = 'lost'
        else:
            self.status = 'playing'

    def guess(self, number):
        self.mood = self.hunt.guess(number)
        self.update_status()
        won = None if self.status == 'playing' else self.status == 'won'
        self.data['daily'][self.day.isoformat()] = {'guesses': self.hunt.guesses, 'won': won}
        if self.status != 'playing':
            self.unlocked = unlock_from_records(self.data)
        save_data(self.data)


def daily_stats(data, today=None):
    today = today or local_time(data).date()
    # An attempt you never finished counts as a loss once its day is over.
    results = {}
    for day, result in data['daily'].items():
        day = date.fromisoformat(day)
        if result['won'] is not None or day < today:
            results[day] = bool(result['won'])

    best_streak = streak = 0
    previous = None
    for day in sorted(results):
        follows_on = previous == day - timedelta(days=1)
        streak = (streak + 1 if follows_on else 1) if results[day] else 0
        best_streak = max(best_streak, streak)
        previous = day

    # Today only counts once it is finished, so start from yesterday until then.
    day = today if today in results else today - timedelta(days=1)
    current_streak = 0
    while results.get(day):
        current_streak += 1
        day -= timedelta(days=1)

    return {
        'results': results,
        'played': len(results),
        'won': sum(results.values()),
        'current_streak': current_streak,
        'best_streak': best_streak,
    }


# ---------- Versus: take turns, first to find the number wins the round ----------

def best_versus_guess(low, high):
    """The perfect guess when the other player moves next.

    The trick is to leave them an EVEN amount of numbers, whichever way the hint
    goes. Of the guesses that do that, take the one closest to the middle.
    """
    middle = (low + high) // 2
    amount = high - low + 1
    amount_below = middle - low
    if amount % 2 == 1 and amount_below % 2 == 1:
        return middle - 1
    return middle


def bot_guess(level, low, high):
    if level == 'easy':
        # Forgetful: sometimes guesses a number the hints have already ruled out.
        return random.randint(max(0, low - 8), min(VERSUS_MAX, high + 8))
    if level == 'normal':
        return random.randint(low, high)
    return best_versus_guess(low, high)


class Versus:
    """A match of several rounds. bot is a level name, or None for two people."""

    def __init__(self, data, names, bot=None):
        self.data = data
        self.names = names
        self.bot = bot
        self.wins = [0, 0]
        self.starter = random.randint(0, 1)
        self.unlocked = []
        self.new_round()

    def new_round(self):
        self.hunt = Hunt(random.randint(0, VERSUS_MAX), VERSUS_MAX)
        self.turn = self.starter
        self.starter = 1 - self.starter    # take turns at going first
        self.who_guessed = []              # 0 or 1 for each guess made
        self.mood = 'start'
        self.status = 'playing'            # 'playing', 'round_over' or 'match_over'

    def is_bot_turn(self):
        return self.bot is not None and self.turn == 1 and self.status == 'playing'

    def bot_choice(self):
        return bot_guess(self.bot, self.hunt.low, self.hunt.high)

    def guess(self, number):
        self.who_guessed.append(self.turn)
        self.mood = self.hunt.guess(number)
        if self.mood != 'won':
            self.turn = 1 - self.turn
            return
        # self.turn stays on the player who found it.
        self.wins[self.turn] += 1
        self.status = 'round_over'
        if self.wins[self.turn] == VERSUS_TARGET:
            self.status = 'match_over'
            if self.bot:
                self.data['versus'][self.bot]['won' if self.turn == 0 else 'lost'] += 1
                self.unlocked = unlock_from_records(self.data)
                save_data(self.data)


# ---------- Round review ----------

def review(guesses, secret_number, max_num):
    """Looks back at each guess: what was possible, the best guess, and a rating."""
    hunt = Hunt(secret_number, max_num)
    rows = []
    for number in guesses:
        low, high = hunt.low, hunt.high
        size = high - low + 1
        middle = (low + high) // 2
        if number == secret_number:
            rating = 'Found it'
        elif not low <= number <= high:
            rating = 'Wasted'       # the hints had already ruled it out
        else:
            # How many numbers could be left if this guess went badly?
            worst_case = max(number - low, high - number)
            if worst_case <= size // 2 + size * 0.1:
                rating = 'Great'
            elif worst_case <= size * 0.75:
                rating = 'Good'
            else:
                rating = 'Risky'
        rows.append({'guess': number, 'low': low, 'high': high, 'best': middle, 'rating': rating})
        hunt.guess(number)
    return rows


def guesses_needed(max_num):
    """The most guesses a perfect player ever needs: each one halves the range."""
    return (max_num + 1).bit_length()


def win_chance(max_num, tries):
    return min(1, (2 ** tries - 1) / (max_num + 1))
