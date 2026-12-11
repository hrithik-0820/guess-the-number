"""The rooms of the online server. Nothing in this file knows about the screen.

A room has two seats. When both are taken, a Versus match starts. Rooms are only
kept in memory, so restarting the server ends every match.
"""

import random
import secrets
import time

from guess_game_logic import MAX_NAME_LENGTH, Versus, clean_name

LETTERS = 'BCDFGHJKMNPQRSTVWXZ'   # no vowels, so a code can't spell a rude word
CODE_LENGTH = 5
MAX_ROOMS = 200
AWAY_SECONDS = 8          # after this long without contact, say the player is away
GONE_SECONDS = 10 * 60    # after this long, give their seat to someone else


class RoomError(Exception):
    """Something the player should be told, such as a wrong code."""


class Seat:
    def __init__(self, name):
        self.name = name
        self.key = secrets.token_hex(16)   # proves who you are after a page refresh
        self.last_seen = time.monotonic()

    def is_away(self):
        return time.monotonic() - self.last_seen > AWAY_SECONDS

    def is_gone(self):
        return time.monotonic() - self.last_seen > GONE_SECONDS


class Room:
    def __init__(self, code):
        self.code = code
        self.seats = [None, None]
        self.match = None
        self.notice = ''
        self.version = 0   # goes up with every change, so the pages know when to redraw

    def seat_number(self, key):
        """0 or 1, or None if this key has no seat here."""
        for number, seat in enumerate(self.seats):
            if seat and seat.key == key:
                return number
        return None

    def sit_down(self, name):
        if None not in self.seats:
            raise RoomError('That room is already full')
        name = clean_name(name) or 'Player'
        if any(seat and seat.name.lower() == name.lower() for seat in self.seats):
            name = name[:MAX_NAME_LENGTH - 2] + ' 2'
        seat = Seat(name)
        self.seats[self.seats.index(None)] = seat
        self.notice = ''
        if None not in self.seats:
            self.start_match()
        self.version += 1
        return seat

    def start_match(self):
        self.match = Versus(None, [seat.name for seat in self.seats])

    def stand_up(self, number):
        self.notice = f'{self.seats[number].name} left the room'
        self.seats[number] = None
        self.match = None
        self.version += 1

    def guess(self, number, guess):
        """Ignored unless it really is this player's turn."""
        if self.match and self.match.status == 'playing' and self.match.turn == number:
            self.match.guess(guess)
            self.version += 1

    def next_round(self):
        """If both players press the button, only the first press counts."""
        if self.match and self.match.status == 'round_over':
            self.match.new_round()
            self.version += 1
        elif self.match and self.match.status == 'match_over':
            self.start_match()
            self.version += 1


class Rooms:
    def __init__(self):
        self.rooms = {}

    def clean_up(self):
        """Frees the seats of people who have gone, and removes empty rooms."""
        for room in list(self.rooms.values()):
            for number, seat in enumerate(room.seats):
                if seat and seat.is_gone():
                    room.stand_up(number)
            if room.seats == [None, None]:
                del self.rooms[room.code]

    def create(self, name):
        self.clean_up()
        if len(self.rooms) >= MAX_ROOMS:
            raise RoomError('The server is full. Please try again later')
        code = None
        while code is None or code in self.rooms:
            code = ''.join(random.choices(LETTERS, k=CODE_LENGTH))
        room = self.rooms[code] = Room(code)
        return room, room.sit_down(name)

    def join(self, code, name):
        self.clean_up()
        room = self.rooms.get(str(code or '').strip().upper())
        if room is None:
            raise RoomError('There is no room with that code')
        return room, room.sit_down(name)

    def find(self, code, key):
        """The room you were in before a page refresh, or None."""
        room = self.rooms.get(code)
        return room if room and room.seat_number(key) is not None else None

    def leave(self, code, key):
        room = self.find(code, key)
        if room:
            room.stand_up(room.seat_number(key))
            self.clean_up()
