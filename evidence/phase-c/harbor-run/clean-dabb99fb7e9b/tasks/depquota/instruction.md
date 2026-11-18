# Task: Enforce the storage limit when adding usage, and add a human-readable usage line.

Implement the feature below in the repository at `/app`. Your changes to `/app` are graded as a diff against the starting commit. Hidden tests check every rule, including cases beyond the examples shown here.

## Interfaces

- `depquota.quota:Quota` (existing)
- `depquota.quota:Quota.add` (existing)
- `depquota.quota:Quota.remaining` (existing)
- `depquota.quota:Quota.usage_line` (new) — `usage_line(self) -> str`
- `depquota.errors:QuotaExceeded` (new) — `class QuotaExceeded(QuotaError)`

## Rules

### R1 (io-format)

usage_line() returns "<used> of <limit> (<pct>%)", where <used> and <limit> are humanize.naturalsize(...) of the bytes used and the limit, and <pct> is the integer percentage used, rounded down.

Examples:

Example S1a (positive):
```python
q = Quota(10000)
q.add(1500)
q.usage_line()   # == '1.5 kB of 10.0 kB (15%)'
```

Example S1b (negative) — an empty quota reports zero usage:
```python
q = Quota(1000)
q.usage_line()   # == '0 Bytes of 1.0 kB (0%)'
```

Example S1c (boundary) — the percentage is rounded down (2/3 -> 66):
```python
q = Quota(3)
q.add(2)
q.usage_line()   # == '2 Bytes of 3 Bytes (66%)'
```

### R2 (threshold)

add(n) raises depquota.errors.QuotaExceeded when used + n would be greater than the limit, leaving usage unchanged. Reaching exactly the limit is allowed.

Examples:

Example S2a (boundary) — reaching exactly the limit is allowed:
```python
q = Quota(100)
q.add(60)
q.add(40)
q.remaining()   # == 0
```

Example S2b (negative):
```python
q = Quota(100)
q.add(60)
q.add(41)   # raises depquota.errors.QuotaExceeded
q.remaining()   # == 40
```

Example S2c (positive):
```python
q = Quota(100)
q.add(99)
q.remaining()   # == 1
```

## Non-goals

- Changing describe(), remaining() or the constructor.
- Persisting quotas.
- Formatting sizes in any way other than humanize.naturalsize with its default arguments.
