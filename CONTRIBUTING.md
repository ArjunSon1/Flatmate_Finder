# Coding guidelines

Based on ideas from *Clean Code* by Robert C. Martin, adapted to Python and to this project.
They are guidelines. Break one when the code gets clearer, and say why in the PR.

## Names
- Say what it is or does: `list_active_cities`, not `get_data`.
- One word per idea. Repositories use `find_` (may return nothing) and `list_`.
- Functions are verbs, classes are nouns, booleans start with `is_`, `has_` or `can_`.

## Functions
- Do one thing, at one level of detail. If you can pull out a well-named step, do it.
- Aim for under 20 lines and 3 arguments. Lint stops at 5 arguments.
- No true/false arguments that switch behaviour. Write two functions.
- Either change something or answer a question, not both.
- Put helpers below the function that uses them.

## Structure
- Routes handle HTTP. Services hold business rules. Repositories hold queries.
- A module has one reason to change. `app/main.py` only puts the parts together.
- Every business rule lives in one place. Limits and weights are named constants or settings.
- Use enums for statuses, never loose strings.

## Errors and outside services
- Services raise named errors, such as `ListingLimitReached`. Routes turn them into messages.
- Wrap each outside service (email, images, ID files) in our own small interface.
- Return an empty list, not `None`. Use `X | None` only when "not found" is normal.

## Comments
- Explain why, never what. Delete commented-out code.

## Tests
- One idea per test, and a name that states the rule.
- Fast, independent, repeatable. Test the edges: 4 and 5 photos, request 10 and 11.
- Write the test together with the code, in the same PR.

## Where we differ from the book
- Explicit imports, not wildcards. Wildcards are bad practice in Python.
- No interface or class until there is a second version or an outside service.
- Do not split code that already reads clearly just to make functions shorter.
- Money is stored as whole rupees, so it needs no special class.

## Before you push

`uv run python -m scripts.check`
