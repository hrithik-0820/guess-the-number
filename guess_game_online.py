"""The online server: a small website where two people play Versus from anywhere.

It runs on a hosting service, not on your computer. To try it at home, run this
file and open http://localhost:8080 in two browser windows.

The host needs these files:
    guess_game_online.py   guess_game_rooms.py   guess_game_logic.py
    guess_game_parts.py    guess_game_style.py   guess_game_icon.ico
    requirements.txt
"""

import os
import time
from pathlib import Path
from types import SimpleNamespace

from nicegui import app, ui

from guess_game_logic import MAX_NAME_LENGTH, VERSUS_MAX, VERSUS_TARGET, clean_name, parse_guess
from guess_game_parts import FIRST_PRESS_ONLY, BigNumber, button, show_players, show_progress
from guess_game_rooms import CODE_LENGTH, RoomError, Rooms
from guess_game_style import CSS, JAVASCRIPT

ICON = Path(__file__).parent / 'guess_game_icon.ico'
rooms = Rooms()
app.timer(60, rooms.clean_up)

# Runs in the browser, because only the browser can reach the clipboard.
COPY_LINK = '''async () => {
  const link = location.origin + '/?room=' + document.querySelector('.room-code').textContent;
  try { await navigator.clipboard.writeText(link); emit(true); } catch { emit(false); }
}'''


@ui.page('/')
async def online_page(room: str = '', name: str = '', sound: str = '1'):
    ui.add_css(CSS)
    ui.add_head_html(JAVASCRIPT)
    ui.add_head_html('<meta name="robots" content="noindex">')
    client = ui.context.client
    await client.connected()
    if not client.has_socket_connection:
        return   # not a real browser, such as the host checking that the page works

    # Each browser tab remembers its seat, so refreshing the page doesn't lose it.
    memory = app.storage.tab
    invited_to = room.strip().upper()[:CODE_LENGTH]
    state = SimpleNamespace(room=rooms.find(memory.get('code'), memory.get('key')), version=None)
    if state.room and invited_to and invited_to != state.room.code:
        state.room = None   # you opened an invitation to a different room

    def me():
        return state.room.seat_number(memory.get('key'))

    def notify(text):
        with client:
            ui.notify(text, position='top', timeout=2500)

    # ---------- Things you can do ----------

    def enter(find_room):
        """find_room creates or joins a room, and returns it with your seat."""
        try:
            new_room, seat = find_room(clean_name(name_input.value))
        except RoomError as problem:
            notify(str(problem))
            return
        rooms.leave(memory.get('code'), memory.get('key'))
        memory.update(code=new_room.code, key=seat.key)
        state.room = new_room
        update_screen()

    def create():
        if has_name():
            enter(rooms.create)

    def join():
        if not (code_input.value or '').strip():
            notify('Please enter the room code')
        elif has_name():
            enter(lambda player: rooms.join(code_input.value, player))

    def has_name():
        if clean_name(name_input.value):
            return True
        notify('Please enter your name')
        name_input.run_method('focus')
        return False

    async def leave():
        if state.room and state.room.match and not await leave_dialog:
            return
        if state.room:
            rooms.leave(state.room.code, memory.get('key'))
        memory.clear()
        state.room = None
        update_screen()

    def submit_guess():
        if not state.room or me() is None or not is_my_turn():
            return
        guess = parse_guess(number.box.value, VERSUS_MAX)
        if guess is None:
            notify(f'Please enter a whole number from 0 to {VERSUS_MAX}')
            return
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
        if match is None or match.mood == 'start':
            return
        i_won = match.status != 'playing' and match.turn == me()
        mood = 'lost' if match.status != 'playing' and not i_won else match.mood
        if sound != '0':
            client.run_javascript(f"playSound('{mood}')")
        if i_won:
            client.run_javascript('throwConfetti()')

    def tick():
        """Runs a few times a second, to notice what the other player did."""
        if state.room is None:
            return
        if me() is None:   # you were away for so long that your seat was freed
            state.room = None
            memory.clear()
            notify('You were away too long and left the room')
            update_screen()
            return
        if client.has_socket_connection:
            state.room.seats[me()].last_seen = time.monotonic()
        if state.room.version != state.version:
            update_screen()
            play_effects()
        elif state.room.match:
            update_presence()

    # ---------- The page ----------

    with ui.dialog() as leave_dialog, ui.card():
        ui.label('Leaving ends the match for both of you.')
        with ui.row().classes('w-full justify-end items-center'):
            button('Cancel', lambda: leave_dialog.submit(False), 'text-button')
            button('Leave', lambda: leave_dialog.submit(True))

    with ui.column().classes('shell online'):
        with ui.column().classes('screen').style('gap: 16px') as lobby:
            ui.label('Guess the Number').classes('title')
            ui.label(f'Take turns hunting for the same number. First to win {VERSUS_TARGET} rounds wins.') \
                .classes('muted text-center')
            name_input = ui.input('Your name', value=clean_name(name)) \
                .props(f'maxlength={MAX_NAME_LENGTH} autocomplete=off').classes('lobby-box') \
                .on('keydown.enter', lambda: join() if code_input.value else create(),
                    js_handler=FIRST_PRESS_ONLY)
            create_button = button('Create a room', create)
            ui.label('or join a friend').classes('muted')
            code_input = ui.input('Room code', value=invited_to) \
                .props(f'maxlength={CODE_LENGTH} autocomplete=off autocapitalize=characters spellcheck=false') \
                .classes('lobby-box code-box').on('keydown.enter', lambda: join(), js_handler=FIRST_PRESS_ONLY)
            join_button = button('Join room', join, 'side-button')
            if invited_to:   # joining is now the main thing to do
                create_button.classes(replace='side-button')
                join_button.classes(replace='main-button')

        with ui.column().classes('screen').style('gap: 16px') as waiting:
            notice_label = ui.label().classes('title').props('role=status')
            code_label = ui.label().classes('room-code')
            button('Copy invite link', None).on(
                'click', lambda event: notify('Link copied. Send it to your friend' if event.args
                                              else "Couldn't copy. Send them the code instead"),
                js_handler=COPY_LINK)
            ui.label('The match starts as soon as someone joins.').classes('muted text-center')
            button('Leave room', leave, 'text-button')

        with ui.column().classes('screen') as match_area:
            message()
            number = BigNumber(submit_guess)
            presence = ui.label().classes('muted text-center').style('min-height: 24px; margin-bottom: 16px')
            progress()
            guess_button = button('Guess', submit_guess)
            next_button = button('Next round', next_round)
            ui.space().style('max-height: 56px; min-height: 16px')
            scores()
            button('Leave room', leave, 'text-button').style('margin-top: 16px')

    update_screen()
    ui.timer(0.3, tick)


if __name__ == '__main__':
    # The hosting service says which port to use. At home it is 8080.
    # reconnect_timeout gives phones time to come back after losing signal.
    ui.run(title='Guess the Number', host='0.0.0.0', port=int(os.environ.get('PORT', 8080)),
           show=False, reload=False, dark=None, favicon=ICON, reconnect_timeout=30)
