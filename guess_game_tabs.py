"""The screens of the game, shared by the Windows app and the website.

guess_game_app.py and guess_game_online.py each have their own kind of Page, for
the things that differ: where progress is saved, names, and how Online works.
"""

import secrets
import time
from datetime import datetime, timedelta
from types import SimpleNamespace

from nicegui import ui

import guess_game_guide as guide
from guess_game_logic import (
    ACHIEVEMENTS, BOT_LEVELS, DAILY_MAX, LIVES, MAX_NAME_LENGTH, MODES, ROUND_SECONDS,
    TIMED_BONUS, VERSUS_MAX,
    ComputerGuesser, Daily, Game, Versus,
    clean_name, daily_stats, guesses_needed, local_time, parse_guess, reset_progress, review, save_data,
)
from guess_game_parts import (
    BigNumber, button, make_guess_button, number_line, pills, show_players, show_progress,
)

BOT_THINKING_SECONDS = 1.3


# ---------- The page ----------

class Page:
    """Things every tab needs: the player's data, pop-ups, sounds and dialogs."""

    open_online = False   # True to start on the Online screen

    def __init__(self, data, memory):
        self.client = ui.context.client
        self.data = data
        self.settings = data['settings']
        self.memory = memory       # survives a page refresh, so a game can continue
        self.token = memory['page'] = secrets.token_hex(8)
        self.redraw_tabs = []      # run when a setting changes
        self.refresh_records = []  # run when stats or awards change
        self.build_dialogs()

    # The app and the website each have their own version of these.

    def build_corner(self):
        """Anything in the top right corner."""

    def build_player_settings(self):
        """The first part of the Settings tab."""

    def build_online(self):
        """The Online screen of the Versus tab."""

    # These are the same for both.

    def is_current(self):
        """False once this page has been refreshed, so that its old timers do nothing."""
        return self.memory.get('page') == self.token

    def notify(self, text, seconds=2):
        with self.client:
            ui.notify(text, position='top', timeout=seconds * 1000)

    def reload(self):
        self.client.run_javascript('location.reload()')

    def read_guess(self, text, max_num):
        """Returns the typed number, or None (with a message) if it isn't valid."""
        number = parse_guess(text, max_num)
        if number is None:
            self.notify(f'Please enter a whole number from 0 to {max_num}')
        return number

    def effects(self, sound, confetti=False, unlocked=()):
        if self.settings['sound'] and sound != 'start':
            self.client.run_javascript(f"playSound('{sound}')")
        if confetti:
            self.client.run_javascript('throwConfetti()')
        for name in unlocked:
            self.notify(f'★ Award unlocked: {name}', seconds=5)

    def focus(self, css_class):
        """Selects a button, so pressing Enter presses it.

        The short wait stops a quick double press from skipping the result.
        """
        self.client.run_javascript(
            f"setTimeout(() => document.querySelector('.{css_class}')?.focus(), 400)")

    def records_changed(self):
        for refresh in self.refresh_records:
            refresh()

    def settings_changed(self):
        save_data(self.data)
        for redraw in self.redraw_tabs:
            redraw()

    def build_dialogs(self):
        with ui.dialog() as self.confirm_dialog, ui.card():
            self.confirm_text = ui.label()
            with ui.row().classes('w-full justify-end items-center'):
                button('Cancel', lambda: self.confirm_dialog.submit(False), 'text-button')
                self.confirm_button = button('OK', lambda: self.confirm_dialog.submit(True))

        with ui.dialog() as self.review_dialog, ui.card().style('max-width: 560px'):
            self.review_body = ui.column().classes('gap-5')

    async def confirm(self, question, yes):
        self.confirm_text.text = question
        self.confirm_button.text = yes
        return bool(await self.confirm_dialog)

    def open_review(self, guesses, secret_number, max_num):
        styles = {'Great': 'won', 'Found it': 'won', 'Good': '', 'Risky': 'high', 'Wasted': 'lost'}
        self.review_body.clear()
        with self.review_body:
            ui.label('Round review').classes('title')
            with ui.element('div').classes('review-grid'):
                for heading in ('Your guess', 'It could be', 'Middle', 'Rating'):
                    ui.label(heading).classes('head')
                for row in review(guesses, secret_number, max_num):
                    ui.label(str(row['guess'])).classes('font-medium')
                    ui.label(f"{row['low']} to {row['high']}")
                    ui.label(str(row['best']))
                    ui.label(row['rating']).classes(f"font-medium {styles[row['rating']]}")
            ui.label(f'Guessing the middle each time finds any number from 0 to {max_num} '
                     f'in {guesses_needed(max_num)} guesses or fewer.').classes('muted')
            button('Close', self.review_dialog.close).classes('self-end')
        self.review_dialog.open()


def build_game(page):
    """The whole game: the menu and all the tabs."""
    def remember_tab(event):
        page.memory['tab'] = event.value

    first_tab = 'Versus' if page.open_online else page.memory.get('tab', 'Play')
    with ui.column().classes('shell'):
        with ui.tabs(on_change=remember_tab).props('no-caps dense').classes('menu') as tabs:
            for name in ('Play', 'Daily', 'Versus', 'Stats', 'Guide', 'Settings'):
                ui.tab(name)
        page.tabs = tabs
        page.build_corner()

        with ui.tab_panels(tabs, value=first_tab, animated=False):
            builders = {
                'Play': build_play_tab, 'Daily': build_daily_tab, 'Versus': build_versus_tab,
                'Stats': build_stats_tab, 'Guide': build_guide_tab, 'Settings': build_settings_tab,
            }
            for name, build in builders.items():
                with ui.tab_panel(name):
                    build(page)


def show_stat(name, value, style='stat'):
    with ui.column().classes('gap-0 items-center').style('flex: 1'):
        ui.label(str(value)).classes(style)
        ui.label(name).classes('muted text-sm text-center')


# ---------- Play tab ----------

def build_play_tab(page):
    settings = page.settings
    game = page.memory.get('game')
    if game:
        game.data = page.data   # carry on after a page refresh
    else:
        game = page.memory['game'] = Game(page.data)

    # @ui.refreshable lets us redraw a part by calling its refresh().
    @ui.refreshable
    def level_buttons():
        pills({mode: mode.capitalize() for mode in MODES}, game.level, change_level)

    @ui.refreshable
    def message():
        if game.mood == 'start' and not game.hint_used:
            text = f'Guess a number from 0 to {game.max_num}'
            if game.level == 'climb':
                text = f'Stage {game.stage}. {text}'
        else:
            text = game.message
        ui.label(text).classes(f'title {game.mood}').props('role=status')

    @ui.refreshable
    def progress():
        if settings['range_bar'] and game.guesses:
            game.saw_number_line = True   # even if it is switched off again
        show_progress(game, game.status == 'playing', settings['range_bar'])

    @ui.refreshable
    def scores():
        with ui.row().classes('stats no-wrap gap-2'):
            show_stat('Tries', game.tries)
            show_stat('Lives', '♥' * game.lives + '♡' * (LIVES - game.lives))
            show_stat('Streak', game.streak)
            show_stat('Cleared' if game.level == 'climb' else 'Score', game.score)
            show_stat('Best', game.high_score)

    def update_info():
        """The small line under the big number."""
        if game.status == 'game_over':
            if game.level == 'climb':
                stages = 'stage' if game.score == 1 else 'stages'
                info.text = f'Game over. You cleared {game.score} {stages}'
            else:
                info.text = f'Game over. Final score: {game.score}'
        elif game.status != 'playing':
            info.text = ''
        else:
            points = game.points_for_win(game.tries - 1)
            if game.level == 'climb':
                text = f'Find it to reach stage {game.stage + 1}'
            else:
                text = f'Get it now for {points} points' if points != 1 else 'Get it now for 1 point'
            if game.timed:
                text = f'{game.seconds_left():.0f} seconds left. {text}'
            elif game.clock_is_waiting():
                text = f'{ROUND_SECONDS} seconds from your first move. {text}'
            info.text = text

    def redraw():
        level_buttons.refresh()
        message.refresh()
        progress.refresh()
        scores.refresh()
        update_info()

    def update_screen():
        redraw()
        playing = game.status == 'playing'
        guess_button.set_visibility(playing)
        hint_button.set_visibility(playing)
        hint_button.set_enabled(game.can_use_hint())
        next_button.set_visibility(not playing)
        review_button.set_visibility(not playing)
        review_button.set_enabled(bool(game.guesses))
        if game.status == 'game_over':
            next_button.text = 'New game'
        elif game.status == 'won' and game.level == 'climb':
            next_button.text = 'Next stage'
        else:
            next_button.text = 'Next round'

        if playing:
            number.ask()
        else:
            number.show(game.secret_number, game.mood)
            page.records_changed()
            page.focus('next-round')

    def play_effects():
        finished = game.status != 'playing'
        page.effects(game.mood, confetti=game.status == 'won',
                     unlocked=game.unlocked if finished else ())

    def submit_guess():
        if game.status != 'playing':
            return
        if not game.check_time():
            guess = page.read_guess(number.box.value, game.max_num)
            if guess is None:
                return
            game.guess(guess)
        update_screen()
        play_effects()

    def take_hint():
        if game.can_use_hint():
            game.use_hint()
            update_screen()

    def next_round():
        if game.status == 'game_over':
            game.new_game(game.level)
        elif game.status != 'playing':
            game.new_round()
        update_screen()

    async def change_level(level):
        if level == game.level:
            return
        # Changing level starts a new game, so check before losing a score.
        if game.score > 0 and game.status != 'game_over':
            if not await page.confirm('Changing level starts a new game and resets your score.',
                                      'Change level'):
                return
        game.new_game(level)
        update_screen()

    def tick():
        if not page.is_current():
            return
        if game.check_time():
            update_screen()
            play_effects()
        else:
            update_info()

    with ui.column().classes('screen'):
        level_buttons()
        ui.space().style('max-height: 56px; min-height: 16px')
        message()
        number = BigNumber(submit_guess)
        info = ui.label().classes('muted text-center').style('min-height: 24px; margin-bottom: 28px')
        progress()
        guess_button = make_guess_button(submit_guess)
        next_button = button('Next round', next_round).classes('next-round')
        next_button.set_visibility(False)
        hint_button = button('Odd or even? Costs 1 try', take_hint, 'text-button').style('margin-top: 8px')
        review_button = button('Review', lambda: page.open_review(
            game.guesses, game.secret_number, game.max_num), 'text-button').style('margin-top: 8px')
        review_button.set_visibility(False)
        ui.space().style('max-height: 56px; min-height: 16px')
        scores()

    update_screen()
    ui.timer(0.25, tick)
    page.redraw_tabs.append(redraw)


# ---------- Daily tab ----------

def show_week(data):
    """Monday to Sunday of this week, with a ring around today."""
    results = daily_stats(data)['results']
    today = local_time(data).date()
    monday = today - timedelta(days=today.weekday())
    with ui.row().classes('gap-3 justify-center'):
        for i, letter in enumerate('MTWTFSS'):
            day = monday + timedelta(days=i)
            style = 'day today' if day == today else 'day'
            if day in results:
                style += ' win' if results[day] else ' loss'
            ui.label(letter).classes(style)


def build_daily_tab(page):
    state = SimpleNamespace(daily=Daily(page.data), keep_until=0)

    @ui.refreshable
    def top():
        daily = state.daily
        ui.label(f'{daily.day:%A} {daily.day.day} {daily.day:%B}').classes('muted')
        ui.space().style('max-height: 16px; min-height: 12px')
        show_week(page.data)
        ui.space().style('max-height: 40px; min-height: 16px')
        last = daily.hunt.guesses[-1] if daily.hunt.guesses else None
        text = {
            'start': f"Today's number is from 0 to {DAILY_MAX}",
            'high': f'{last} is too high',
            'low': f'{last} is too low',
            'won': f'Solved in {len(daily.hunt.guesses)}',
            'lost': 'Out of tries for today',
        }[daily.mood]
        ui.label(text).classes(f'title {daily.mood}').props('role=status')

    @ui.refreshable
    def progress():
        show_progress(state.daily.hunt, state.daily.status == 'playing', page.settings['range_bar'])

    @ui.refreshable
    def scores():
        stats = daily_stats(page.data)
        with ui.row().classes('stats no-wrap gap-2'):
            show_stat('Tries left', state.daily.tries)
            show_stat('Streak', stats['current_streak'])
            show_stat('Best streak', stats['best_streak'])

    def update_info():
        if state.daily.status == 'playing':
            info.text = 'One attempt per day'
        else:
            now = local_time(page.data)
            midnight = datetime.combine(now.date() + timedelta(days=1), datetime.min.time())
            minutes = int((midnight - now).total_seconds() // 60) + 1
            info.text = f'Next number in {minutes // 60} h {minutes % 60} min'

    def redraw():
        top.refresh()
        progress.refresh()
        scores.refresh()
        update_info()

    def update_screen():
        redraw()
        playing = state.daily.status == 'playing'
        guess_button.set_visibility(playing)
        finished_buttons.set_visibility(not playing)
        if playing:
            number.ask()
        else:
            number.show(state.daily.hunt.secret_number, state.daily.mood)

    def submit_guess():
        daily = state.daily
        if daily.status != 'playing':
            return
        guess = page.read_guess(number.box.value, DAILY_MAX)
        if guess is None:
            return
        daily.guess(guess)
        update_screen()
        if daily.status != 'playing':
            state.keep_until = time.monotonic() + 60
            page.records_changed()
        page.effects(daily.mood, confetti=daily.status == 'won', unlocked=daily.unlocked)

    def tick():
        # After midnight, bring in the new number, unless you are still playing
        # or have only just finished.
        daily = state.daily
        busy = daily.hunt.guesses if daily.status == 'playing' else time.monotonic() < state.keep_until
        if daily.day != local_time(page.data).date() and not busy:
            state.daily = Daily(page.data)
            update_screen()
            page.records_changed()
        else:
            update_info()

    def review_round():
        hunt = state.daily.hunt
        page.open_review(hunt.guesses, hunt.secret_number, DAILY_MAX)

    with ui.column().classes('screen'):
        top()
        number = BigNumber(submit_guess)
        info = ui.label().classes('muted text-center').style('min-height: 24px; margin-bottom: 28px')
        progress()
        guess_button = make_guess_button(submit_guess)
        with ui.row().classes('gap-3 justify-center') as finished_buttons:
            button('Review', review_round, 'side-button')
            button('Daily stats', lambda: page.show_stats('daily'))
        ui.space().style('max-height: 56px; min-height: 16px')
        scores()

    update_screen()
    ui.timer(5, tick)
    page.redraw_tabs.append(redraw)


# ---------- Versus tab ----------

def build_versus_tab(page):
    settings = page.settings
    state = page.memory.get('versus')
    if state:
        state.match.data = page.data   # carry on after a page refresh
    else:
        state = page.memory['versus'] = SimpleNamespace(
            mode='friend', bot='normal', match=None, bot_plays_at=None)
    if page.open_online:
        state.mode = 'online'

    def new_match():
        if state.mode == 'bot':
            state.match = Versus(page.data, [page.data['name'], 'Computer'], state.bot)
        else:
            state.match = Versus(page.data, [page.data['name'], settings['friend']])

    def computer_won():
        match = state.match
        return match.status != 'playing' and match.bot is not None and match.turn == 1

    @ui.refreshable
    def mode_buttons():
        pills({'friend': 'Two players', 'bot': 'Computer', 'online': 'Online', 'reverse': 'Reverse'},
              state.mode, change_mode)

    @ui.refreshable
    def bot_buttons():
        pills({level: level.capitalize() for level in BOT_LEVELS}, state.bot, change_bot)

    @ui.refreshable
    def message():
        match = state.match
        name = match.names[match.turn]
        if match.status == 'match_over':
            text = f'{name} wins the match'
        elif match.status == 'round_over':
            text = f'{name} found it'
        elif match.mood == 'start':
            text = f'{name} goes first, from 0 to {VERSUS_MAX}'
        else:
            text = f'{match.hunt.guesses[-1]} is too {match.mood}. {name} is next'
        style = 'lost' if computer_won() else match.mood
        ui.label(text).classes(f'title {style}').props('role=status')

    @ui.refreshable
    def progress():
        show_progress(state.match.hunt, state.match.status == 'playing', settings['range_bar'])

    @ui.refreshable
    def scores():
        show_players(state.match)

    def redraw():
        mode_buttons.refresh()
        bot_buttons.refresh()
        message.refresh()
        progress.refresh()
        scores.refresh()

    def update_screen():
        match = state.match
        redraw()
        match_area.set_visibility(state.mode in ('friend', 'bot'))
        reverse_area.set_visibility(state.mode == 'reverse')
        bot_options.set_visibility(state.mode == 'bot')
        friend_options.set_visibility(state.mode == 'friend')

        playing = match.status == 'playing'
        guess_button.set_visibility(playing)
        guess_button.set_enabled(not match.is_bot_turn())
        next_button.set_visibility(not playing)
        next_button.text = 'New match' if match.status == 'match_over' else 'Next round'

        state.bot_plays_at = None
        if match.is_bot_turn():
            number.show('…', 'muted')
            state.bot_plays_at = time.monotonic() + BOT_THINKING_SECONDS
        elif playing:
            number.ask()
        else:
            number.show(match.hunt.secret_number, 'lost' if computer_won() else 'won')
            page.focus('next-versus')

    def make_guess(guess):
        match = state.match
        match.guess(guess)
        update_screen()
        if match.status == 'match_over':
            page.records_changed()
        page.effects('lost' if computer_won() else match.mood,
                     confetti=match.status != 'playing' and not computer_won(),
                     unlocked=match.unlocked)

    def submit_guess():
        match = state.match
        if match.status != 'playing' or match.is_bot_turn():
            return
        guess = page.read_guess(number.box.value, VERSUS_MAX)
        if guess is not None:
            make_guess(guess)

    def tick():
        # The computer waits a moment before guessing, so you can follow along.
        if page.is_current() and state.bot_plays_at and time.monotonic() >= state.bot_plays_at:
            state.bot_plays_at = None
            make_guess(state.match.bot_choice())

    def next_round():
        if state.match.status == 'match_over':
            new_match()
        elif state.match.status == 'round_over':
            state.match.new_round()
        update_screen()

    async def may_leave_match():
        match = state.match
        started = match.hunt.guesses or any(match.wins)
        if state.mode in ('reverse', 'online') or match.status == 'match_over' or not started:
            return True
        return await page.confirm('This ends the current match.', 'End match')

    async def change_mode(mode):
        if mode != state.mode and await may_leave_match():
            state.mode = mode
            new_match()
            update_screen()
            online.refresh()

    async def change_bot(level):
        if level != state.bot and await may_leave_match():
            state.bot = level
            new_match()
            update_screen()

    def change_friend():
        name = clean_name(friend_input.value) or 'Guest'
        friend_input.value = name
        if name != settings['friend']:
            settings['friend'] = name
            save_data(page.data)
            if state.mode == 'friend':
                state.match.names[1] = name
                message.refresh()
                scores.refresh()

    @ui.refreshable
    def online():
        if state.mode == 'online':
            page.build_online()

    def settings_changed():
        state.match.names[0] = page.data['name']
        message.refresh()
        progress.refresh()
        scores.refresh()

    if state.match is None:
        new_match()
    with ui.column().classes('screen'):
        mode_buttons()
        with ui.column().classes('w-full items-center gap-0').style('flex: 1') as match_area:
            with ui.row().classes('items-center justify-center').style('height: 52px'):
                with ui.row().classes('items-center') as bot_options:
                    bot_buttons()
                with ui.row().classes('items-center gap-3') as friend_options:
                    ui.label('Playing against').classes('muted')
                    friend_input = ui.input(value=settings['friend']) \
                        .props(f'dense maxlength={MAX_NAME_LENGTH} aria-label="Name of the other player"') \
                        .classes('name-box').on('blur', change_friend).on('keydown.enter', change_friend)
            ui.space().style('max-height: 32px')
            message()
            number = BigNumber(submit_guess)
            ui.space().style('max-height: 28px; min-height: 12px')
            progress()
            guess_button = make_guess_button(submit_guess)
            next_button = button('Next round', next_round).classes('next-versus')
            ui.space().style('max-height: 56px; min-height: 16px')
            scores()
        with ui.column().classes('w-full items-center justify-center').style('flex: 1') as reverse_area:
            build_reverse(page)
        online()

    update_screen()
    ui.timer(0.2, tick)
    page.redraw_tabs.append(settings_changed)


def build_reverse(page):
    """You think of a number and the computer guesses it."""
    state = SimpleNamespace(computer=None)   # None until you press Start

    def start():
        state.computer = ComputerGuesser()
        view.refresh()

    def reply(answer):
        state.computer.answer(answer)
        view.refresh()
        if state.computer.status == 'found':
            page.effects('won')

    @ui.refreshable
    def view():
        computer = state.computer
        with ui.column().classes('w-full items-center').style('gap: 20px'):
            if computer is None:
                ui.label('Think of a number from 0 to 100').classes('title')
                ui.label('Keep it secret. The computer will find it in 7 guesses or fewer.') \
                    .classes('muted text-center')
                button('Start', start)

            elif computer.status == 'playing':
                ui.label(f'Guess {computer.count}. Is it this?').classes('title')
                ui.label(str(computer.number)).classes('hero')
                with ui.row().classes('justify-center gap-3'):
                    button('↓ Lower', lambda: reply('lower'), 'side-button')
                    button("That's it", lambda: reply('correct'))
                    button('↑ Higher', lambda: reply('higher'), 'side-button')
                ui.label(f'Between {computer.low} and {computer.high}').classes('muted')

            elif computer.status == 'found':
                guesses = 'guess' if computer.count == 1 else 'guesses'
                ui.label(f'Found in {computer.count} {guesses}').classes('title won')
                ui.label(str(computer.number)).classes('hero won')
                ui.label('It guesses the middle each time, which rules out half the numbers. '
                         'This is called binary search.').classes('muted text-center')
                button('Play again', start)

            else:
                ui.label('No number fits those answers').classes('title lost')
                ui.label('One of the replies must have been a mistake.').classes('muted')
                button('Play again', start)

    view()


# ---------- Stats tab ----------

def build_stats_tab(page):
    state = SimpleNamespace(view='overview')
    views = {'overview': show_overview, 'daily': show_daily_stats, 'awards': show_awards}

    def pick(view):
        state.view = view
        content.refresh()

    @ui.refreshable
    def content():
        pills({'overview': 'Overview', 'daily': 'Daily', 'awards': 'Awards'}, state.view, pick)
        with ui.column().classes('w-full items-center justify-center') \
                .style('flex: 1; gap: 32px; padding-top: 24px'):
            views[state.view](page.data)

    def show_stats(view):
        pick(view)
        page.tabs.set_value('Stats')

    with ui.column().classes('screen').style('max-width: 900px'):
        content()
    page.refresh_records.append(content.refresh)
    page.show_stats = show_stats


def show_overview(data):
    stats = data['stats']
    played, won = stats['played'], stats['won']
    with ui.row().classes('w-full no-wrap stat-row').style('max-width: 720px'):
        show_stat('Rounds played', played, 'stat-large')
        show_stat('Win rate', f'{won / played:.0%}' if played else '–', 'stat-large')
        show_stat('Best streak', stats['best_streak'], 'stat-large')
        show_stat('Guesses per win', f"{stats['guesses_in_wins'] / won:.1f}" if won else '–', 'stat-large')
    with ui.column().classes('stats gap-4 items-center').style('max-width: 720px; padding-top: 28px'):
        ui.label('Best scores').classes('font-medium')
        with ui.row().classes('w-full no-wrap stat-row'):
            for mode in MODES:
                show_stat(mode.capitalize(), data['high_scores'][mode])
    with ui.column().classes('stats gap-4 items-center').style('max-width: 720px; padding-top: 28px'):
        ui.label('Matches won and lost against the computer').classes('font-medium')
        with ui.row().classes('w-full no-wrap stat-row'):
            for level in BOT_LEVELS:
                record = data['versus'][level]
                show_stat(level.capitalize(), f"{record['won']} – {record['lost']}")


def show_daily_stats(data):
    stats = daily_stats(data)
    played, won = stats['played'], stats['won']
    show_week(data)
    with ui.row().classes('w-full no-wrap stat-row').style('max-width: 720px'):
        show_stat('Days played', played, 'stat-large')
        show_stat('Solved', f'{won / played:.0%}' if played else '–', 'stat-large')
        show_stat('Current streak', stats['current_streak'], 'stat-large')
        show_stat('Best streak', stats['best_streak'], 'stat-large')
    with ui.column().classes('stats gap-4 items-center').style('padding-top: 28px'):
        ui.label('The past year').classes('font-medium')
        with ui.element('div').classes('year-scroll'):
            ui.html(year_html(stats['results'], local_time(data).date()), sanitize=False)


def year_html(results, today):
    """One square per day. Each column is a week, from Monday to Sunday."""
    first = today - timedelta(days=today.weekday(), weeks=52)
    parts = []
    for row, name in ((2, 'Mon'), (4, 'Wed'), (6, 'Fri')):
        parts.append(f'<span style="grid-column: 1; grid-row: {row}">{name}</span>')
    for i in range((today - first).days + 1):
        day = first + timedelta(days=i)
        column, row = i // 7 + 2, i % 7 + 2
        if day.day == 1:
            parts.append(f'<span class="month" style="grid-column: {column}; grid-row: 1">{day:%b}</span>')
        style, text = '', 'not played'
        if day in results:
            style, text = ('win', 'solved') if results[day] else ('loss', 'not solved')
        parts.append(f'<i class="{style}" title="{day.day} {day:%b %Y}: {text}" '
                     f'style="grid-column: {column}; grid-row: {row}"></i>')
    return f'<div class="year">{"".join(parts)}</div>'


def show_awards(data):
    earned = data['achievements']
    count = sum(key in earned for key in ACHIEVEMENTS)
    ui.label(f'{count} of {len(ACHIEVEMENTS)} unlocked').classes('title')
    with ui.element('div').classes('awards'):
        for key, (name, description, _) in ACHIEVEMENTS.items():
            unlocked = key in earned
            with ui.row().classes('no-wrap items-center gap-4'):
                ui.label('★' if unlocked else '☆') \
                    .classes('award-star earned' if unlocked else 'award-star') \
                    .props(f'role=img aria-label="{"Unlocked" if unlocked else "Locked"}"')
                with ui.column().classes('gap-0'):
                    ui.label(name).classes('font-medium' if unlocked else 'font-medium muted')
                    ui.label(description).classes('muted text-sm')


# ---------- Guide tab ----------

def build_guide_tab(page):
    state = SimpleNamespace(view='basics')

    def pick(view):
        state.view = view
        content.refresh()

    @ui.refreshable
    def content():
        pills({'basics': 'How to play', 'scoring': 'Scoring', 'modes': 'Modes', 'better': 'Get better'},
              state.view, pick)
        with ui.column().classes('guide gap-0').style('padding: 32px 0'):
            if state.view == 'basics':
                ui.markdown(guide.BASICS)
            elif state.view == 'scoring':
                ui.markdown(guide.SCORING)
            elif state.view == 'modes':
                ui.markdown(guide.MODES_TEXT)
            else:
                ui.markdown(guide.STRATEGY)
                show_example(secret_number=37, max_num=50)
                ui.markdown(guide.STRATEGY_MORE)

    with ui.column().classes('screen').style('max-width: 640px; justify-content: flex-start'):
        content()


def show_example(secret_number, max_num):
    """Plays a perfect round and draws the number line before each guess."""
    with ui.column().classes('w-full gap-4').style('padding: 12px 0 28px'):
        ui.label(f'Example: finding {secret_number}').classes('font-medium')
        computer = ComputerGuesser(max_num)
        while computer.status == 'playing':
            number = computer.number
            if number == secret_number:
                text, reply, style = f'{number}, found it', 'correct', 'won'
            elif number > secret_number:
                text, reply, style = f'{number} is too high', 'lower', 'high'
            else:
                text, reply, style = f'{number} is too low', 'higher', 'low'
            with ui.column().classes('w-full gap-2'):
                with ui.row().classes('w-full justify-between text-sm'):
                    ui.label(f'{computer.low} to {computer.high}').classes('muted')
                    ui.label(text).classes(f'font-medium {style}')
                number_line(computer.low, computer.high, max_num)
            computer.answer(reply)


# ---------- Settings tab ----------

def build_settings_tab(page):
    data = page.data

    async def reset():
        if await page.confirm(f"Reset all scores, stats, awards and daily results for {data['name']}? "
                              "This can't be undone.", 'Reset'):
            page.memory.pop('game', None)
            page.memory.pop('versus', None)
            reset_progress(data)
            if data['unsaved']:
                page.notify("Couldn't save that yet. Still trying")
            else:
                page.reload()

    def add_switch(name, title, description):
        def change(event):
            data['settings'][name] = event.value
            page.settings_changed()

        with ui.row().classes('setting no-wrap items-center justify-between'):
            with ui.column().classes('gap-1'):
                ui.label(title).classes('font-medium')
                ui.label(description).classes('muted text-sm')
            ui.switch(value=data['settings'][name], on_change=change).props(f'aria-label="{title}"')

    with ui.column().classes('screen'):
        page.build_player_settings()

        add_switch('timed', 'Timed mode',
                   f'{ROUND_SECONDS} seconds per round, +{TIMED_BONUS} points for a win. '
                   'A round already under way is not affected.')
        add_switch('range_bar', 'Number line',
                   'Turn off for a tougher game where you track the range yourself.')
        add_switch('sound', 'Sound effects', 'Short tones for hints, wins and losses.')

        with ui.row().classes('setting no-wrap items-center justify-between'):
            with ui.column().classes('gap-1'):
                ui.label('Reset progress').classes('font-medium')
                ui.label('Start again from zero. Settings are kept.').classes('muted text-sm')
            button('Reset', reset, 'side-button danger')
