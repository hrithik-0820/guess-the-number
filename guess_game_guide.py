"""The text of the Guide. Numbers come from the rules, so they are always up to date."""

from guess_game_logic import (
    CLIMB_STAGES, DAILY_MAX, DAILY_TRIES, LEVELS, LIVES, ROUND_SECONDS,
    TIMED_BONUS, VERSUS_TARGET, guesses_needed, win_chance,
)


def percent(chance):
    return f'{chance:.0%}' if chance > 0.05 else f'{chance:.1%}'


level_table = '\n'.join(
    f"| {name.capitalize()} | 0 to {level['max_num']} | {level['tries']} | "
    f"{level['points']} × (1 + unused tries) | {percent(win_chance(level['max_num'], level['tries']))} |"
    for name, level in LEVELS.items())

climb_table = '\n'.join(
    f"| {number} | 0 to {stage['max_num']} | {stage['tries']} |"
    for number, stage in enumerate(CLIMB_STAGES, start=1))

medium = LEVELS['medium']
example_unused = 2
example_points = medium['points'] * (1 + example_unused)

BASICS = f'''
### The goal
The game hides a number. Find it before you run out of tries.

### How a round works
1. Type a number and press **Guess** or the Enter key.
2. The game tells you if your guess was too high or too low.
3. Guess again, using what you learned, until you find it or run out of tries.

### Reading the screen
- **The line** shows every number that is still possible. It shrinks with each hint.
- **45 ↓** means 45 was too high, so go down. **20 ↑** means 20 was too low, so go up.
- **Odd or even?** gives you an extra hint once per round, but costs 1 try.

### Lives and streaks
You have **{LIVES} lives** per game. Running out of tries costs a life and resets your streak.
When you have no lives left, the game is over and your score starts again from 0.
Changing level also starts a new game.
'''

SCORING = f'''
### Points for a win
The faster you find the number, the more it is worth: every unused try multiplies your points.

| Level | Range | Tries | Points | Best possible chance |
|---|---|---|---|---|
{level_table}

**Example:** you win on Medium with {example_unused} tries left.
That is {medium['points']} × (1 + {example_unused}) = **{example_points} points**.

The last column is how often a perfect player would win a round. Don't feel bad about Impossible.

### Timed mode
Turn it on in Settings. You get {ROUND_SECONDS} seconds per round, starting on your first move,
and each win earns **{TIMED_BONUS} extra points**. If time runs out, you lose a life.

### Best scores
Your best score is saved separately for every level. In Climb, it is the number of stages you cleared.
'''

MODES_TEXT = f'''
### Climb
Every win takes you to a harder stage. You have {LIVES} lives for the whole climb,
and losing a round means trying the same stage again.

| Stage | Range | Tries |
|---|---|---|
{climb_table}

After stage {len(CLIMB_STAGES)}, you get one try fewer each stage, down to 3.

### Daily
One number from 0 to {DAILY_MAX} each day, with {DAILY_TRIES} tries and a single attempt.
Everyone gets the same number, so you can compare with other people.
Solve it every day to build a streak. An attempt you don't finish counts as a loss.

### Versus
Two players hunt for the **same** number, taking turns. Whoever finds it wins the round,
and the first to win {VERSUS_TARGET} rounds wins the match. You take turns at going first.

- **Two players:** share one screen and take turns.
- **Computer:** Easy is forgetful, Normal guesses at random from what is possible, and Hard plays perfectly.
- **Online:** play a friend anywhere. One of you creates a room, and the other joins with its code or link.
  Friends only need a web browser.
- **Reverse:** you think of a number and the computer finds it.
'''

STRATEGY = f'''
### Guess the middle
Guessing the middle rules out **half** of the numbers, whatever the answer is.
A guess near the edge might get lucky, but usually rules out very little.

To find the middle, add the lowest and highest possible numbers and divide by 2.
With 21 to 44 left, that is (21 + 44) ÷ 2 = 32.5, so guess 32 or 33.

Played this way, you never need more than **{guesses_needed(50)} guesses** for 0 to 50,
or **{guesses_needed(100)}** for 0 to 100. This method is called binary search.
'''

STRATEGY_MORE = '''
### Learn from your rounds
After a round, press **Review** to see how each guess did:

- **Great:** close to the middle.
- **Good:** useful, but the middle would have been safer.
- **Risky:** could have left most of the numbers still possible.
- **Wasted:** the hints had already ruled that number out.

### When to use the hint
Odd or even also halves the numbers, so it is worth about the same as a good guess.
But a guess can win the round and a hint can't, so guess the middle when you can.

### Winning at Versus
Here the middle isn't always best, because a hint helps your opponent too.
The trick is to leave them an **even** amount of possible numbers.

With 3 numbers left, don't take the middle one: that leaves exactly one, and they win.
Guess one of the ends instead. If you miss, they have to choose between two.
'''
