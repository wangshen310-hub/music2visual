# Contributing

1. Keep the core dependency-free where possible.
2. Add model integrations under an adapter boundary; do not commit weights.
3. Preserve frame-locked timeline invariants and add a regression test for
   every new compiler rule.
4. Use synthetic or clearly licensed fixtures only.
5. Update `THIRD_PARTY_NOTICES.md` and `MODEL_LICENSES.md` for new upstreams.
6. Run `python -m unittest discover -s tests -v` before opening a pull request.
