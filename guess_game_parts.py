"""Small building blocks for the screen, used by all the screens."""

from nicegui import ui

from guess_game_logic import VERSUS_TARGET

# Holding Enter down repeats the key. Only the first press should count.
FIRST_PRESS_ONLY = '(event) => { if (!event.repeat) emit(); }'


def button(text, on_click, style='main-button'):
    # color=None stops NiceGUI adding its own colours, so the CSS decides.
    return ui.button(text, on_click=on_click, color=None) \
        .props('flat no-caps').classes(style)


def make_guess_button(on_click):
    # Without the second line, pressing it would close the keyboard on a phone.
    return button('Guess', on_click) \
        .on('mousedown', js_handler='(event) => event.preventDefault()')


def pills(options, current, on_pick):
    """A row of choices, such as the levels. options is {value: text}."""
    with ui.row().classes('gap-1 justify-center'):
        for value, text in options.items():
            style = f'level pick-{value}' + (' active' if value == current else '')
            button(text, lambda value=value: on_pick(value), style)


def number_line(low, high, max_num):
    left = low / (max_num + 1) * 100
    width = (high - low + 1) / (max_num + 1) * 100
    with ui.element('div').classes('track'):
        ui.element('div').classes('range').style(f'left: {left}%; width: {width}%')


def show_progress(hunt, playing, show_line=True):
    """The number line and the latest guesses. hunt is a Game or a Hunt."""
    with ui.column().classes('w-full gap-3').style('height: 84px'):
        if show_line:
            number_line(hunt.low, hunt.high, hunt.max_num)
            if playing:
                ui.label(f'{hunt.low} to {hunt.high}').classes('muted text-sm w-full text-center')
        # An arrow shows which way to go from each guess.
        with ui.row().classes('guesses w-full no-wrap'):
            for number in hunt.guesses[-8:]:
                if number > hunt.secret_number:
                    ui.label(f'{number} ↓').classes('high font-medium')
                elif number < hunt.secret_number:
                    ui.label(f'{number} ↑').classes('low font-medium')


def show_players(match):
    """Both names in a match, with a dot for each round won."""
    with ui.row().classes('stats no-wrap gap-2'):
        for player in (0, 1):
            active = match.turn == player
            with ui.column().classes('player active' if active else 'player'):
                ui.label(match.names[player]).classes('player-name')
                ui.label('●' * match.wins[player] + '○' * (VERSUS_TARGET - match.wins[player])) \
                    .classes('dots').props(f'role=img aria-label="{match.wins[player]} rounds won"')


class BigNumber:
    """The big number: a box you type in while playing, the answer afterwards."""

    def __init__(self, on_enter):
        self.box = ui.input(placeholder='?') \
            .props('borderless autofocus maxlength=3 inputmode=numeric autocomplete=off aria-label="Your guess"') \
            .classes('guess-box').on('keydown.enter', lambda: on_enter(), js_handler=FIRST_PRESS_ONLY)
        self.label = ui.label().classes('hero')
        self.label.set_visibility(False)

    def ask(self):
        self.box.value = ''
        self.label.text = ''   # never leave an old answer on the page
        self.label.set_visibility(False)
        self.box.set_visibility(True)
        self.box.run_method('focus')

    def show(self, text, style):
        self.label.text = str(text)
        self.label.classes(replace=f'hero {style}')
        self.label.set_visibility(True)   # must come after classes(replace=...)
        self.box.set_visibility(False)
