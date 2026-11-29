# Contributing

1. Branch from `main`: `feature/<what>` or `fix/<what>`. `main` only changes through a pull request.
2. `make install`, make your change, `make check`.
3. A new rule comes with a test that shows the points and the reason it adds. A rule that now adds fewer points needs a
   reason in the pull request.
4. The `ci` and `security` checks must be green.

No secrets in the repository, in tests either, not even made-up ones that look real: the secret scan cannot tell the
difference.
