"""The website: the whole game in a browser, plus matches against friends anywhere.

It runs on a hosting service, not on your computer. To try it at home, run this
file and open http://localhost:8080.

Progress is saved in each visitor's own browser. The server stores nothing.

The host needs every guess_game file except guess_game_app.py, and requirements.txt.
"""

import json
import os
import time
from pathlib import Path
from types import SimpleNamespace

from nicegui import app, ui

from guess_game_logic import (
    FIRST_PROFILE, MAX_NAME_LENGTH, VERSUS_MAX, VERSUS_TARGET, clean_name, empty_profile, load_profile,
)
from guess_game_parts import (
    FIRST_PRESS_ONLY, BigNumber, button, make_guess_button, show_players, show_progress,
)
from guess_game_rooms import CODE_LENGTH, RoomError, Rooms
from guess_game_style import CSS, JAVASCRIPT
from guess_game_tabs import Page, build_game

ICON = Path(__file__).parent / 'guess_game_icon.ico'
rooms = Rooms()
app.timer(60, rooms.clean_up)
app.storage.max_tab_storage_age = 24 * 60 * 60   # forget unfinished games after a day

# Only the browser can reach its own storage and clipboard, so these parts are JavaScript.
PROGRESS_SCRIPT = '''
<script>
const SAVE_NAME = 'guess-the-number';
function loadProgress() {
  const offset = -new Date().getTimezoneOffset();
  try {
    localStorage.setItem(SAVE_NAME + '-test', '1');
    localStorage.removeItem(SAVE_NAME + '-test');
    return { works: true, offset, saved: localStorage.getItem(SAVE_NAME) };
  } catch { return { works: false, offset, saved: null }; }
}
function saveProgress(text) {
  try { localStorage.setItem(SAVE_NAME, text); } catch { }
}
// If another tab saves something, show it here too instead of overwriting it later.
addEventListener('storage', (event) => { if (event.key === SAVE_NAME) location.reload(); });
</script>
'''
COPY_LINK = '''async () => {
  const link = location.origin + '/?room=' + document.querySelector('.room-code').textContent;
  try { await navigator.clipboard.writeText(link); emit(true); } catch { emit(false); }
}'''


# ---------- Loading and saving in the browser ----------

def read_progress(answer):
    """Turns the browser's answer into the player's data. Never trusts what it says."""
    try:
        saved = json.loads(answer['saved'] or '{}')
    except (ValueError, TypeError, RecursionError):
        saved = {}
    if not isinstance(saved, dict):
        saved = {}
    data = load_profile(saved)
    data['name'] = clean_name(saved.get('name')) or FIRST_PROFILE
    offset = answer.get('offset')
    if not isinstance(offset, (int, float)) or not -14 * 60 <= offset <= 14 * 60:
        offset = 0
    data['utc_offset'] = offset
    return data


def save_in_browser(client):
    """Returns a save function for this visitor."""
    def save(data):
        progress = {key: data[key] for key in empty_profile()}
        text = json.dumps({**progress, 'name': data['name']})
        client.run_javascript(f'saveProgress({json.dumps(text)})')
    return save


# ---------- The website's own parts of the game ----------

class WebPage(Page):
    def __init__(self, data, memory, invited_to='', embedded=False):
        super().__init__(data, memory)
        self.invited_to = invited_to
        self.embedded = embedded    # True inside the Windows app
        in_a_room = rooms.find(memory.get('code'), memory.get('key')) is not None
        self.open_online = bool(invited_to) or in_a_room

    def set_name(self, name):
        name = clean_name(name) or FIRST_PROFILE
        if name != self.data['name']:
            self.data['name'] = name
            self.settings_changed()

    def build_player_settings(self):
        def change():
            self.set_name(name_input.value)
            name_input.value = self.data['name']

        with ui.row().classes('setting no-wrap items-center justify-between'):
            with ui.column().classes('gap-1'):
                ui.label('Your name').classes('font-medium')
                ui.label('Progress is saved in this browser, on this device only.').classes('muted text-sm')
            name_input = ui.input(value=self.data['name']) \
                .props(f'dense maxlength={MAX_NAME_LENGTH} autocomplete=off aria-label="Your name"') \
                .classes('name-box').on('blur', change).on('keydown.enter', change)
        self.redraw_tabs.append(lambda: name_input.set_value(self.data['name']))

    def build_online(self):
        build_online_screen(self)


@ui.page('/')
async def website(room: str = '', name: str = '', sound: str = '1', embed: str = ''):
    ui.add_css(CSS)
    ui.add_head_html(JAVASCRIPT)
    if not embed:
        ui.add_head_html(PROGRESS_SCRIPT)
    loading = ui.label('Loading…').classes('muted loading')
    client = ui.context.client
    await client.connected()
    if not client.has_socket_connection:
        return   # not a real browser, such as the host checking that the page works
    memory = app.storage.tab   # belongs to this browser tab, and survives a refresh
    invited_to = room.strip().upper()[:CODE_LENGTH]

    if embed:
        # The Windows app saves its own progress, so there is nothing to load or save here.
        data = load_profile({'settings': {'sound': sound != '0'}})
        data.update(name=clean_name(name) or FIRST_PROFILE, save=lambda data: None)
        loading.delete()
        with ui.column().classes('shell online'):
            WebPage(data, memory, embedded=True).build_online()
        return

    try:
        answer = await client.run_javascript('return loadProgress()', timeout=20)
    except TimeoutError:
        loading.text = "Couldn't load the game. Please refresh the page."
        return
    data = read_progress(answer)
    data['save'] = save_in_browser(client)
    # An unfinished game stays in memory for a day. Don't let it keep the closed page too.
    client.on_delete(lambda: data.update(save=lambda data: None))
    loading.delete()
    page = WebPage(data, memory, invited_to)
    build_game(page)
    if not answer['works']:
        page.notify("This browser isn't letting the game save your progress", seconds=6)


# ---------- Online matches ----------

def build_online_screen(page):
    memory = page.memory
    state = SimpleNamespace(room=rooms.find(memory.get('code'), memory.get('key')), version=None)
    if state.room and page.invited_to and page.invited_to != state.room.code:
        state.room = None   # you opened an invitation to a different room

    def me():
        return state.room.seat_number(memory.get('key'))

    def forget_seat():
        memory.pop('code', None)
        memory.pop('key', None)
        state.room = None

    # ---------- Things you can do ----------

    def enter(find_room):
        """find_room creates or joins a room, and returns it with your seat."""
        try:
            new_room, seat = find_room(clean_name(name_input.value))
        except RoomError as problem:
            page.notify(str(problem))
            return
        rooms.leave(memory.get('code'), memory.get('key'))
        memory.update(code=new_room.code, key=seat.key)
        state.room = new_room
        page.set_name(name_input.value)
        update_screen()

    def create():
        if has_name():
            enter(rooms.create)

    def join():
        if not (code_input.value or '').strip():
            page.notify('Please enter the room code')
        elif has_name():
            enter(lambda player: rooms.join(code_input.value, player))

    def has_name():
        if clean_name(name_input.value):
            return True
        page.notify('Please enter your name')
        name_input.run_method('focus')
        return False

    async def leave():
        if state.room and state.room.match:
            if not await page.confirm('Leaving ends the match for both of you.', 'Leave'):
                return
        if state.room:
            rooms.leave(state.room.code, memory.get('key'))
        forget_seat()
        update_screen()

    def submit_guess():
        if not state.room or me() is None or not is_my_turn():
            return
        guess = page.read_guess(number.box.value, VERSUS_MAX)
        if guess is not None:
            state.room.guess(me(), guess)
            tick()

    def next_round():
        if state.room and me() is not None:
            state.room.next_round()
            tick()

    def is_my_turn():
        match = state.room.match
        return match is not None and match.status == 'playing' and match.turn == me()

    # ---------- Drawing ----------

    @ui.refreshable
    def message():
        match = state.room.match if state.room else None
        if match is None:
            return
        mine = match.turn == me()
        player = match.names[match.turn]
        if match.status == 'match_over':
            text = 'You win the match' if mine else f'{player} wins the match'
        elif match.status == 'round_over':
            text = 'You found it' if mine else f'{player} found it'
        elif match.mood == 'start':
            text = f"{'You go' if mine else player + ' goes'} first, from 0 to {VERSUS_MAX}"
        else:
            text = f"{match.hunt.guesses[-1]} is too {match.mood}. {'Your turn' if mine else player + ' is next'}"
        style = 'lost' if match.status != 'playing' and not mine else match.mood
        ui.label(text).classes(f'title {style}').props('role=status')

    @ui.refreshable
    def progress():
        if state.room and state.room.match:
            show_progress(state.room.match.hunt, state.room.match.status == 'playing')

    @ui.refreshable
    def scores():
        if state.room and state.room.match:
            show_players(state.room.match)

    def update_screen():
        current = state.room
        match = current.match if current else None
        state.version = current.version if current else None
        message.refresh()
        progress.refresh()
        scores.refresh()
        lobby.set_visibility(current is None)
        waiting.set_visibility(current is not None and match is None)
        match_area.set_visibility(match is not None)
        if match is None:
            number.label.text = ''
            if current:
                code_label.text = current.code
                notice_label.text = current.notice or 'Send this code to a friend'
            return
        playing = match.status == 'playing'
        guess_button.set_visibility(playing)
        guess_button.set_enabled(is_my_turn())
        next_button.set_visibility(not playing)
        next_button.text = 'New match' if match.status == 'match_over' else 'Next round'
        if is_my_turn():
            number.ask()
        elif playing:
            number.show('…', 'muted')
        else:
            number.show(match.hunt.secret_number, 'won' if match.turn == me() else 'lost')
        update_presence()

    def update_presence():
        other = state.room.seats[1 - me()]
        presence.text = f'{other.name} has lost connection. Waiting for them to come back' \
            if other and other.is_away() else ''

    def play_effects():
        match = state.room.match
        if match:
            finished, mine = match.status != 'playing', match.turn == me()
            page.effects('lost' if finished and not mine else match.mood, confetti=finished and mine)

    def tick():
        """Runs a few times a second, to notice what the other player did."""
        if state.room is None:
            return
        if me() is None:   # you were away for so long that your seat was freed
            forget_seat()
            page.notify('You were away too long and left the room')
            update_screen()
            return
        if page.client.has_socket_connection:
            state.room.seats[me()].last_seen = time.monotonic()
        if state.room.version != state.version:
            update_screen()
            play_effects()
        elif state.room.match:
            update_presence()

    # ---------- The screen ----------

    with ui.column().classes('screen stage').style('gap: 16px') as lobby:
        ui.label('Play with friends anywhere').classes('title')
        ui.label(f'Take turns hunting for the same number. First to win {VERSUS_TARGET} rounds wins.') \
            .classes('muted text-center')
        name = page.data['name']
        name_input = ui.input('Your name', value=name if page.embedded or name != FIRST_PROFILE else '') \
            .props(f'maxlength={MAX_NAME_LENGTH} autocomplete=off').classes('lobby-box') \
            .on('keydown.enter', lambda: join() if code_input.value else create(),
                js_handler=FIRST_PRESS_ONLY)
        create_button = button('Create a room', create)
        ui.label('or join a friend').classes('muted')
        code_input = ui.input('Room code', value=page.invited_to) \
            .props(f'maxlength={CODE_LENGTH} autocomplete=off autocapitalize=characters spellcheck=false') \
            .classes('lobby-box code-box').on('keydown.enter', lambda: join(), js_handler=FIRST_PRESS_ONLY)
        join_button = button('Join room', join, 'side-button')
        if page.invited_to:   # joining is now the main thing to do
            create_button.classes(replace='side-button')
            join_button.classes(replace='main-button')

    with ui.column().classes('screen stage').style('gap: 16px') as waiting:
        notice_label = ui.label().classes('title').props('role=status')
        code_label = ui.label().classes('room-code')
        button('Copy invite link', None).on(
            'click', lambda event: page.notify('Link copied. Send it to your friend' if event.args
                                               else "Couldn't copy. Send them the code instead"),
            js_handler=COPY_LINK)
        ui.label('The match starts as soon as someone joins.').classes('muted text-center')
        button('Leave room', leave, 'text-button')

    with ui.column().classes('screen') as match_area:
        with ui.column().classes('stage'):
            message()
            number = BigNumber(submit_guess)
            presence = ui.label().classes('info')
            progress()
        guess_button = make_guess_button(submit_guess).style('margin-top: 18px')
        next_button = button('Next round', next_round).style('margin-top: 18px')
        ui.space().style('max-height: 32px; min-height: 12px')
        scores()
        button('Leave room', leave, 'text-button').style('margin-top: 10px')

    update_screen()
    ui.timer(0.3, tick)


if __name__ == '__main__':
    # The hosting service says which port to use. At home it is 8080.
    # reconnect_timeout gives phones time to come back after losing signal.
    ui.run(title='Guess the Number', host='0.0.0.0', port=int(os.environ.get('PORT', 8080)),
           show=False, reload=False, dark=True, favicon=ICON, reconnect_timeout=30)
