# janus-change-risk

How risky is this change, right now? Janus takes the plain facts about one change and gives back a score from 0 to 100,
a level (`low`, `medium`, `high`) and the reasons, so the person who approves knows what they are saying yes to.

It is a library and one command. No model is asked, nothing is fetched and nothing is stored. The same facts always get
the same answer.

| What makes a change riskier | Points in the default rules |
|---|---|
| The tool itself. A restart starts at 20. A tool the rules do not know starts at 40 | 20 or 40 |
| The namespace is marked sensitive (`prod*`, `kube-system` and so on) | 30 |
| Only one copy runs, so nothing takes over while it changes | 25 |
| Nobody checked how many copies run | 10 |
| Some copies are not healthy now | 10 |
| It is outside working hours | 15 |
| A change freeze is on | 40 |
| The same target was already changed in the last hour | 15 |
| Runs failed in the last hour | 10 |

From 30 the level is `medium`. From 60 it is `high`. All of this lives in one YAML file you can change.

Part of the Aegis family: [aegis-guard](https://github.com/debanjan0212/aegis-guard) decides whether a change may be
asked for at all, and a person approves it. Janus only tells that person how careful to be.

## Score a change

### Before you start

- Python 3.11 or newer.
- The facts about the change. Read them from the cluster and from the record of past runs. Never take them from a model.

### Do it

1. Install.

   ```bash
   python3 -m venv .venv && . .venv/bin/activate
   pip install "janus-change-risk @ https://github.com/debanjan0212/janus-change-risk/archive/<commit>.tar.gz"
   ```

2. Write the change to a file. Only `tool` is required. A fact you leave out is treated as not known.

   ```json
   {
     "tool": "kubernetes.restart_deployment",
     "namespace": "shop",
     "name": "cart",
     "replicas": 1,
     "ready": 1,
     "when": "2026-12-02T12:00:00+00:00",
     "changes_last_hour": 0,
     "failures_last_hour": 0
   }
   ```

3. Ask.

   ```bash
   janus assess change.json
   ```

   ```text
   medium risk, 45 of 100
     +20  kubernetes.restart_deployment starts at 20
     +25  only one copy runs, so there is nothing to take over while it changes
   ```

### After

- The exit code is 0. With `--fail-at high` it is 2 when the level is high, which stops a pipeline.
- `--json` prints the same answer for another program to read.
- Run it twice. The answer is the same.

## Use it in a service

```python
from janus_risk.risk import Change, assess, load

rules = load("rules.yaml")  # no path: the default pack
risk = assess(Change(tool="kubernetes.restart_deployment", namespace="shop", name="cart", replicas=1, ready=1), rules)

risk.level  # "medium"
risk.score  # 45
risk.reasons  # each one has .points and .why. Show them next to the Approve button
```

`when` is the moment the change would run. Leave it out and it is now.

## Write your own rules

### Before you start

Start from the default pack, [`janus_risk/packs/default.yaml`](janus_risk/packs/default.yaml). Decide your working
hours and time zone, which namespaces hurt the most, and whether a freeze is coming.

### Do it

```yaml
tools:
  kubernetes.restart_deployment: 20

sensitive: ["prod*", "payments"]

working_hours:
  timezone: Asia/Kolkata
  start: 9
  end: 19
  days: [0, 1, 2, 3, 4]        # Monday is 0

freezes:
  - { start: "2026-12-24T00:00:00+05:30", end: "2027-01-02T00:00:00+05:30", why: "year-end freeze" }

points:
  one_copy: 40                 # anything you leave out keeps its default
```

```bash
janus validate my-rules.yaml
janus assess change.json --rules my-rules.yaml
```

### After

- `janus validate` prints `valid` with the counts and exits 0. Run it in CI on the repository that holds the file.
- A misspelt setting (`sensitve`) is an error. It never quietly becomes a default.

## Work on this package

```bash
python3 -m venv .venv && . .venv/bin/activate
make install     # exact versions, checked against their checksums
make check       # lint, the default rules, and the tests
```

## If something goes wrong

| What you see | Why | What to do |
|---|---|---|
| `NOT valid ... Extra inputs are not permitted` | A setting in the rules file is misspelt or not known | Fix the name. The line above the message says which |
| `NOT valid ... is not a time zone name` | The time zone is not one the system knows | Use a name like `UTC`, `Asia/Kolkata` or `Europe/London` |
| `not a change Janus can read ... String should match pattern` | A tool, namespace or name holds capitals, spaces or other text | Send the real Kubernetes name. Janus refuses free text on purpose |
| `not a change Janus can read ... timezone` | `when` has no time zone | Add one: `2026-12-02T12:00:00+00:00` |
| Every change says "is not in the rules" | The tool is missing under `tools` | Add it with its starting points |
| "outside working hours" at the wrong time | The rules use another time zone than yours | Set `working_hours.timezone` |
| The pipeline stops with exit code 2 | `--fail-at` was reached. This is the rule working | Read the reasons, then decide with a person |

## What is not here yet

- Nothing in Aegis calls Janus yet. The agent service still shows the fixed risk from the policy file. Wiring Janus
  into the approval card is the next step.
- Janus does not collect the facts. The caller reads the copies from the cluster and the last hour from the record.
- The points are a first opinion. They have not been measured against real incidents.

Security notes are in [SECURITY.md](SECURITY.md).
