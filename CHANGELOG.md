# Changelog

## 0.1.0

- `risk`: a score from 0 to 100, a level (low, medium, high) and the reasons for one change, from a rules file.
  Nine rules: the tool, a sensitive namespace, one copy, copies not known, copies not healthy, outside working hours,
  a change freeze, changed recently, failures recently.
- The default pack, and `janus validate` to check a rules file.
- `janus assess`, with `--fail-at` to stop a pipeline and `--json` for other programs.
