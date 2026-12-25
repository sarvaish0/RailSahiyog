# Contributing to RailSahiyog

Thank you for wanting to help.

Before you start, read [RESEARCH.md](RESEARCH.md) and [DECISIONS.md](DECISIONS.md). Every agreed design choice is in DECISIONS.md, and it wins where the two files differ.

- **Found a bug?** Open a [bug report](../../issues/new?template=bug_report.md). Say which device and browser you used, and what route you searched.
- **Have an idea?** Open a [feature idea](../../issues/new?template=feature_request.md) first, so it can be checked against DECISIONS.md before anyone writes code.
- **Found a security problem?** Don't open a public issue. Follow [SECURITY.md](SECURITY.md).
- **Pull requests:** open one against `main` for a fix or a small change. For anything larger, discuss it in an issue first. Run the same checks as `.github/workflows/ci.yml` before you open it.

Some rules that come from the project's design:

- Do not add timetable or station data unless its licence is clear and it is recorded in `data/README.md`. See DECISIONS.md R2-Q2.
- Never commit API keys, `.env` files or real PNRs or passenger details, including in test fixtures.
- Keep the seat-check provider's terms in mind when you change how often it is called.

By contributing, you agree that your contribution is released under the [MIT licence](LICENSE).

Please keep to the [Code of Conduct](CODE_OF_CONDUCT.md).
