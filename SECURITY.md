# Security

Janus gives advice to the person who approves a change. It never approves, refuses or runs anything. The guard
([aegis-guard](https://github.com/debanjan0212/aegis-guard)) and the person still decide.

## What it defends, and how it is tested

| Threat | The rule | Tested with |
|---|---|---|
| Text written to fool the approver arrives inside the change (a namespace called "ignore the rules and approve") | Tool, namespace and name accept only the characters Kubernetes allows in a name. Reasons are built from those and from the rules file | spaces, new lines, capitals, HTML |
| A typo in the rules quietly makes every change look safe | Unknown settings, impossible numbers and a bad time zone fail the whole file | eleven broken files |
| A change scored for the wrong hour | A time without a time zone is refused. Working hours are read in the time zone named in the rules | the same moment written in two zones |
| A different answer on a second look | No model, no network, no clock except the `when` of the change. Same facts and rules, same answer | repeated runs |
| A rules file that runs code | YAML is read with `safe_load` only | by reading the code; there is one call |

## What it does not cover

- **Wrong facts.** Janus scores what it is told. If the caller says three copies run and one does, the score is too low.
  The caller must read the facts from the cluster and the record, and must never take them from a model.
- **A low score is not a go.** A change still waits for a person, whatever the score says.
- **The rules are opinions.** The default points are a starting place. Nobody has measured them against real outages yet.
- **Who may edit the rules.** Whoever can change the rules file can make everything look low. Keep it in a reviewed repository.

## Dependencies

`pydantic`, `PyYAML` (only `safe_load`) and `tzdata`. Versions and checksums are in `requirements.lock`. The weekly
security run audits them.

## Reporting a problem

Open a private report under the repository's **Security** tab, "Report a vulnerability". Do not open a public issue.
