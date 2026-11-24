# Discovery: pallets/click

base `cf19179e8e2fd54c601378cec9e0d21bb12b6fb1`; upstream `origin/main` = `08b803cf32ce` (28 commits after the base)  
suite health: 2434 stable pass, 0 flaky, 0 failing -> healthy  
discovery_sha256 `82d3e28a43b0bb9c161acb1d2ee679644aa3c5ceb638ac1d217e9a1fbd389249`

| Rank | Id | Candidate | Area | Total /40 | Upstream (auto) | Rejected |
|---|---|---|---|---|---|---|
| 1 | M1 | Response files: expand @file arguments into command-line arguments | command line entry / argument expansion | 37 | absent | - |
| 2 | M4 | Conflicting options: conflicts_with | option interactions | 37 | absent | - |
| 3 | M2 | Duration parameter type returning datetime.timedelta | parameter types | 36 | absent | - |
| 4 | M3 | Choice: accept an unambiguous prefix of a choice | Choice matching | 36 | absent | - |
| 5 | M6 | Sensitive options: keep secret values out of output | security / output | 34 | absent | - |
| 6 | M5 | Limit how many times a multiple option may be given | option validation | 32 | absent | - |
| 7 | M7 | Command aliases for group subcommands | command dispatch / help | 30 | absent | - |

## Scores

### M1: Response files: expand @file arguments into command-line arguments (37/40)

A new context setting `response_file_prefix` (e.g. "@"). When set, any argument that starts with the prefix is replaced by the lines of that file, one argument per line, before parsing. Covers blank lines, nested response files, cycle/depth protection, a missing-file usage error, `--` ending expansion and a doubled prefix as an escape for a literal value.

* refs: `src/click/core.py:1534`, `src/click/core.py:1464`, `src/click/core.py:345`, `src/click/parser.py:333`
* upstream (manual note): absent at 8.5.1 and on main 08b803c (no fromfile/response file code); no open or closed PR; no issue found
* practical_relevance: **5**, long argument lists (build tools, CI) are a real need; argparse has fromfile_prefix_chars
* novel_behaviour: **5**, nothing like it in click; new pre-parse stage
* repository_fit: **4**, fits Context settings and main(); touches the entry path every command uses
* feasibility: **4**, one well-bounded transformation of args; ~60-120 lines
* independent_testability: **5**, CliRunner.isolated_filesystem + files; outputs are exact argv echoes
* edge_case_richness: **5**, nesting, cycles, '--', escaping, empty lines, missing files, prefix unset
* regression_risk: **4**, default None keeps every existing behaviour; risk only if expansion leaks when unset
* evaluation_value: **5**, rules interact (escape vs nesting vs '--'), so shallow solutions score partially

### M2: Duration parameter type returning datetime.timedelta (36/40)

A new `click.Duration` type that converts strings such as `90s`, `1h30m`, `2d` or `250ms` into `datetime.timedelta`, with optional `min`/`max` bounds (inclusive), clear error messages for bad units or empty values, an existing timedelta passed through, metavar and `to_info_dict` support, exported from `click`.

* refs: `src/click/types.py:522`, `src/click/types.py:642`, `src/click/types.py:122`, `src/click/__init__.py:58`
* upstream (manual note): absent at 8.5.1 and on main (no timedelta/Duration); issue #603 'Add Date-related parameter types' closed long ago; no PR
* practical_relevance: **4**, timeouts, intervals and retention flags are common in CLIs
* novel_behaviour: **4**, new type; follows the existing DateTime and range patterns
* repository_fit: **5**, ParamType is click's designed extension point
* feasibility: **5**, self-contained in types.py
* independent_testability: **5**, pure conversion plus CliRunner error output
* edge_case_richness: **4**, unit order, repeats, whitespace, zero, bounds, overflow-free combinations
* regression_risk: **5**, additive; no existing code path changes
* evaluation_value: **4**, grammar precision separates careful solutions, but the shape is familiar

### M3: Choice: accept an unambiguous prefix of a choice (36/40)

`Choice(..., allow_prefix=True)` accepts any unique prefix of a choice (`dev` -> `development`). An exact match always wins over a prefix match; an ambiguous prefix fails with a message naming the matching choices; it combines with `case_sensitive=False` and enum choices; the default (False) is unchanged.

* refs: `src/click/types.py:342`, `src/click/types.py:375`, `src/click/types.py:454`, `src/click/types.py:478`
* upstream (manual note): absent at 8.5.1 and on main; no PR or issue found for prefix/abbreviation matching
* practical_relevance: **4**, abbreviated values are common in CLIs (git, kubectl style)
* novel_behaviour: **4**, new matching mode inside an existing type
* repository_fit: **5**, extends Choice's normalisation machinery directly
* feasibility: **5**, localised in Choice.convert and the error message
* independent_testability: **5**, CliRunner with a handful of choices
* edge_case_richness: **4**, exact vs prefix, ambiguity, case folding, enums, empty string
* regression_risk: **5**, off by default
* evaluation_value: **4**, the exact-wins and ambiguity rules catch naive startswith solutions

### M4: Conflicting options: conflicts_with (37/40)

`Option(conflicts_with=[...])` names other parameters that cannot be supplied together with this one. The conflict applies only when both values come from the command line or an environment variable (not defaults or default_map); it is symmetric when declared on one side only; the error is a UsageError naming both options as the user spells them; help shows the conflict; an unknown name raises at parse time with a clear message.

* refs: `src/click/core.py:2763`, `src/click/core.py:174`, `src/click/core.py:941`, `src/click/core.py:3423`, `src/click/core.py:2983`
* upstream (manual note): absent at 8.5.1 and on main; requested repeatedly (issues #257, #509, #2252), all closed without a core feature; no PR
* practical_relevance: **5**, one of click's most requested features (three closed issues)
* novel_behaviour: **5**, cross-parameter validation does not exist in core
* repository_fit: **4**, uses ParameterSource and context params; needs a post-parse hook
* feasibility: **4**, moderate: ordering of parameter processing matters
* independent_testability: **5**, CliRunner with flags, env vars and defaults
* edge_case_richness: **5**, sources (cli/env/default/default_map), symmetry, flags, multiple, help, unknown names
* regression_risk: **4**, off unless declared; risk in parse ordering
* evaluation_value: **5**, the source rules defeat solutions that just check 'both not None'

### M5: Limit how many times a multiple option may be given (32/40)

`Option(multiple=True, min_count=..., max_count=...)` bounds the number of values. Counts include values from the command line or an environment variable; defaults are not checked; errors are BadParameter with an exact message; using the bounds without `multiple=True` or with min_count > max_count raises TypeError at declaration; help shows the bounds.

* refs: `src/click/core.py:2983`, `src/click/core.py:3683`, `src/click/core.py:2622`, `src/click/core.py:3579`
* upstream (manual note): absent at 8.5.1 and on main; no PR or issue found
* practical_relevance: **3**, useful but less common than the others
* novel_behaviour: **3**, a new constraint, close in spirit to required=True
* repository_fit: **5**, sits naturally in Option.__init__ and process_value
* feasibility: **5**, small and local
* independent_testability: **5**, CliRunner counts and messages
* edge_case_richness: **3**, env var splitting and declaration errors, otherwise simple
* regression_risk: **5**, off by default
* evaluation_value: **3**, most solutions will get it right; limited spread

### M6: Sensitive options: keep secret values out of output (34/40)

`Option(sensitive=True)` for secrets. The value never appears in click's own output: an invalid value reports a fixed message without echoing it, `show_default` never prints the default, `to_info_dict` reports the default as hidden, and a prompt hides input by default. Non-sensitive options are unchanged.

* refs: `src/click/core.py:2983`, `src/click/core.py:3028`, `src/click/core.py:3423`, `src/click/core.py:3200`, `src/click/exceptions.py:114`
* upstream (manual note): absent at 8.5.1 and on main; no PR or issue found for redaction
* practical_relevance: **4**, tokens and passwords leak through error messages and help defaults today
* novel_behaviour: **4**, new cross-cutting guarantee
* repository_fit: **4**, touches several output paths (errors, help, info dict, prompt)
* feasibility: **4**, several small changes in known places
* independent_testability: **5**, assert the secret string never occurs in output
* edge_case_richness: **4**, conversion errors, callbacks raising BadParameter, env values, multiple, prompts
* regression_risk: **4**, off by default; error paths are shared code
* evaluation_value: **5**, a leak through any one path is caught by a 'never appears' test

### M7: Command aliases for group subcommands (30/40)

`@group.command(aliases=[...])` and `Group.add_command(cmd, aliases=...)`. An alias invokes the command; help lists each command once with its aliases; an alias may not collide with a command name or another alias (ValueError at registration); NoSuchCommand suggestions and shell completion include aliases.

* refs: `src/click/core.py:2088`, `src/click/core.py:1803`, `src/click/core.py:1978`, `src/click/exceptions.py:268`, `src/click/core.py:1730`
* upstream (manual note): absent at 8.5.1 and on main; PR #1675 'Integrate alias feature into core' was CLOSED: maintainers declined it for core (click-aliases exists in click-contrib)
* practical_relevance: **4**, commonly wanted (ls/list, rm/remove)
* novel_behaviour: **4**, new dispatch behaviour
* repository_fit: **2**, maintainers explicitly declined it for core (PR #1675); a judge may see it as against the project's direction
* feasibility: **4**, registration, resolution and help formatting
* independent_testability: **5**, CliRunner invocations and help text
* edge_case_richness: **4**, collisions, help formatting, completion, suggestions
* regression_risk: **3**, touches command registration used everywhere
* evaluation_value: **4**, help formatting and collision rules spread solutions

