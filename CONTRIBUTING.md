# Contributing

## Disputing a verdict

Open an issue or a pull request that changes the row in `data/ledger.csv`. Include:

- the claim `id`
- the verdict you propose
- a link to evidence (the outcome, a market resolution, or an independent review)

## Adding a claim

A claim belongs in the ledger if it is:

1. **Made publicly** by the person, in their own words, with a date you can link to.
2. **Checkable:** it says what will happen and by when, closely enough that two people would agree on whether it came true.
3. **About AI:** capabilities, adoption, economics, policy or risk.

Add one row per claim with both source columns filled in. Leave `graded_by` as your own name or handle unless an independent reviewer graded it. Use:

- `Pending` if the deadline hasn't passed
- `Not scorable` if the claim is too vague or is only a probability
- the same `repeat_group` as an earlier claim if it restates the same prediction (for example, the same forecast moved to a later year)

Please add a person's full public record rather than only their hits or only their misses.

## After editing

Run `python scripts/score.py` and commit the updated `data/summary.csv` along with your changes. If the ranked table changes, update it in the README with `python scripts/score.py --markdown`.
