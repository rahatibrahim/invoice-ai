# Decisions

One short file per decision that took real work to make, named `NNNN-title.md`. Claude writes it when the decision is made; the project owner guides and approves. The first one is the extraction approach after the P2 spike.

```markdown
# NNNN — Title (YYYY-MM-DD)

**Decision:** what was chosen.
**Why:** the main reasons, in a sentence or two.
**Not tested:** options that were not tried, so nobody assumes they lost.
**Downside:** what this makes harder.
**Current numbers:** a link to the latest file in `docs/results/`, if there is one.
```

Keep test numbers in `docs/results/`, not here: they go out of date, but the decision does not change with each run.
