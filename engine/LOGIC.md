# Thinking Through Logic

EasyScript can make the syntax easier, but syntax is only half of programming.
The other half is deciding what should happen, in what order, and what special
cases need handling. This guide is about that second half.

You do not need to invent a whole function at once. Build it from a few plain
English answers.

## The four questions

Before writing code, answer these:

1. **What goes in?** What data does the function receive?
2. **What is the special case?** What should happen when the input is empty,
   missing, invalid, or already finished?
3. **What repeats?** Is there one step that happens again for every item?
4. **What comes out?** Does the function print something, return a value, or
   both?

## Start with a skeleton

```text
function name(input):
    // 1. Handle the special case.
    if ...:
        ...
        give back

    // 2. Do the repeated work.
    for each item in ...:
        ...

    // 3. Finish the job.
    give back ...
```

This is not a rule you must follow forever. It is a place to start when the
blank page feels intimidating.

## Worked example: `show_guesses`

Here is the function from `tests/test.ez`:

```easyscript
function show_guesses(guesses):
    if length(guesses) is 0:
        say "You didn't make any guesses."
        give back
    say "Your guesses:"
    for each guess in reverse(guesses):
        say "  - " + text(guess)
```

### Answer the four questions

**What goes in?** A list called `guesses`. Each item in the list is a number.

**What is the special case?** If the list is empty, there is nothing to show. The
function should say so and stop early.

**What repeats?** Printing one guess. This happens once for each item in the
list.

**What comes out?** The function prints lines. It does not return a value.

### Why the lines are there

- `length(guesses) is 0` checks for the empty-list case.
- `give back` leaves the function immediately. The rest of the function is
  skipped. This is called a **guard clause**.
- `say "Your guesses:"` prints the heading only when there is something to show.
- `reverse(guesses)` creates a reversed copy. It does not change the original
  `guesses` list.
- `for each guess in reverse(guesses):` visits every item, one at a time.
- `text(guess)` turns a number into text so it can be joined with the dash.
- `say "  - " + text(guess)` prints the formatted line.

The output for `[7, 3, 9]` is:

```text
Your guesses:
  - 9
  - 3
  - 7
```

The newest guess is first because the loop walks through the reversed list.

### Build it in small passes

Instead of typing the whole function at once:

1. Write the function header and call it with an empty list.
2. Add the empty-list message and `give back`.
3. Add the heading.
4. Add the loop that prints the raw guesses.
5. Add `reverse` to choose the order.
6. Add the dash and `text` formatting.
7. Test with zero, one, and several guesses.

Each pass should be small enough that you can tell whether it worked.

## Reusable logic patterns

### Guard clause

Handle the unusual case first, then continue with the normal case.

```easyscript
function show_name(name):
    if trim(name) is "":
        say "No name yet."
        give back
    say "Hello, " + trim(name) + "!"
```

### Accumulator

Start with a value, update it inside the loop, then return it.

```easyscript
function total_of(numbers):
    set total = 0
    for each value in numbers:
        set total = total + value
    give back total
```

### Counter

Start at zero and add one whenever something matches.

```easyscript
function count_even(numbers):
    set count = 0
    for each value in numbers:
        if value % 2 is 0:
            set count = count + 1
    give back count
```

### Search

Look through items until one matches. Return early when it does.

```easyscript
function find_name(names, wanted):
    for each name in names:
        if name is wanted:
            give back name
    give back nothing
```

### Build a new list

Start with an empty list, add to it in the loop, then return it.

```easyscript
function doubled(numbers):
    set result = []
    for each value in numbers:
        push(result, value * 2)
    give back result
```

### Ask until the answer is valid

Put the question inside `while true`, and `give back` only when the input passes
the check.

```easyscript
function ask_positive_number():
    while true:
        set value = ask_number("Positive number: ")
        if value > 0:
            give back value
        say "Try again."
```

### Replay or menu loop

Use a boolean variable to say whether the loop should keep going.

```easyscript
set playing = true
while playing:
    say "1. Play"
    set choice = ask "Choose: "
    if choice is "1":
        say "You chose play."
    else:
        set playing = false
```

## Translating English into code

| What you want to say | EasyScript idea |
| --- | --- |
| "If there is nothing..." | an `if` guard using `length(...) is 0` |
| "For every item..." | `for each item in items:` |
| "Keep track of..." | `set total = 0` before the loop |
| "Newest first" | `reverse(items)` |
| "Build a new list" | `set result = []`, then `push(result, value)` |
| "Stop early" | `give back` |
| "Skip this turn" | `skip` inside a loop |
| "Stop the loop" | `stop` inside a loop |
| "Ask again" | `while true` around `ask` or `ask_number` |

## When you do not know where to start

Try this order:

1. Write the **name** of the function in a comment.
2. Write the **input** and **output** in a comment.
3. Write the **special case** first.
4. Write a loop only after the special case works.
5. Print a temporary value with `say` to check what your variables contain.
6. Run the code after each small change.

For example, start with this:

```easyscript
function show_guesses(guesses):
    say "DEBUG guesses: " + text(guesses)
```

Call it with `[]`, `[7]`, and `[7, 3, 9]`. Once you can see the input, add one
piece at a time.

## Debugging checklist

- Does the empty input case work?
- Does a one-item input work?
- Does a many-item input work?
- Are you changing the original list when you did not mean to?
- Are you checking `length(items) is 0` before reading `items[0]`?
- Are you returning too early or too late?
- Are you using `give back` when you only need to `say` something?

## A naming trap to know about

Some very natural variable names are already built-in commands. For example,
`number`, `text`, `length`, `sum`, `sort`, `min` and `max` cannot be used as
variable, parameter or loop names. If EasyScript says a name is a built-in
command, choose a more specific name such as `value`, `item`, `guess` or
`total`.

## Keep the functions small

If you can describe a block with a short name, such as "show guesses" or "count
wins", it can probably be its own function. Small functions are easier to test,
understand, and reuse. `show_guesses` is a good example: it knows how to print a
list of guesses, and `play_round` does not need to know how that printing works.

See [`SYNTAX.md`](SYNTAX.md) for the full language reference and
[`tests/test.ez`](tests/test.ez) for the complete game.

