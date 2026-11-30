# Variation and diversity analysis (27 tasks)

* 7 behavioural families, 9 blueprints, 27 distinct behaviour-axis settings (one per task).
* Reference patches make 79 edits (diff hunks) and define 10 distinct functions/classes/methods: `ByteSize`, `Duration`, `KeyValue`, `__repr__`, `_describe_bounds`, `check_relations`, `convert`, `explicit`, `get_metavar`, `lookup`.
* Instruction text overlap (token Jaccard): mean 0.882 within a blueprint, 0.319 across blueprints, max 0.994 for any pair. Token sets are close within a blueprint because variants share vocabulary; at line level, a mean 0.314 (min 0.148) of instruction lines differ between two variants of the same blueprint.
* Reference code overlap (added-line Jaccard): mean 0.689 within a blueprint, 0.028 across blueprints - variants of one blueprint share structure but differ in rules.
* Difficulty tiers (terciles of a complexity score from added lines, edit sites, files, numbered requirements and F2P count), alongside each blueprint's authored difficulty label: {'hard': 9, 'medium': 9, 'easy': 9}.
* Partial credit: under 593 mutants of the reference, the mean share of feature tests still passing is 0.647; 528 mutants leave a feature-test share strictly between 0 and 1 (the reward such a solution would get if it kept the regression suite green; regressions are not re-run per mutant), so the grader gives graded partial credit rather than all-or-nothing.

| task | blueprint | authored | measured tier | complexity | added lines | edit sites | files | requirements | F2P |
|---|---|---|---|---|---|---|---|---|---|
| `click-bytesize-type-2b142042` | bytesize-type | medium | hard | 3.62 | 46 | 2 | 2 | 8 | 25 |
| `click-bytesize-type-b2749b0a` | bytesize-type | medium | hard | 2.91 | 43 | 2 | 2 | 7 | 25 |
| `click-bytesize-type-fced2bcd` | bytesize-type | medium | hard | 3.49 | 44 | 2 | 2 | 8 | 25 |
| `click-choice-aliases-15745212` | choice-aliases | medium | medium | -1.75 | 22 | 3 | 1 | 7 | 12 |
| `click-choice-aliases-7375445c` | choice-aliases | medium | medium | -1.88 | 20 | 3 | 1 | 7 | 12 |
| `click-choice-aliases-afef94d5` | choice-aliases | easy | easy | -3.19 | 16 | 2 | 1 | 7 | 11 |
| `click-command-abbreviations-239345b5` | command-abbreviations | hard | easy | -2.29 | 25 | 2 | 1 | 7 | 13 |
| `click-command-abbreviations-7bb6bbc2` | command-abbreviations | medium | easy | -2.44 | 25 | 2 | 1 | 7 | 12 |
| `click-command-abbreviations-fa936a92` | command-abbreviations | medium | easy | -2.44 | 25 | 2 | 1 | 7 | 12 |
| `click-command-aliases-b452a86a` | command-aliases | medium | medium | 0.0 | 22 | 5 | 1 | 6 | 15 |
| `click-command-aliases-dbf15a79` | command-aliases | hard | medium | 1.36 | 29 | 6 | 1 | 6 | 15 |
| `click-command-aliases-fe278a81` | command-aliases | medium | medium | 1.09 | 25 | 6 | 1 | 6 | 15 |
| `click-command-sections-1c239fce` | command-sections | medium | easy | -3.48 | 13 | 3 | 1 | 6 | 8 |
| `click-command-sections-3bd62031` | command-sections | medium | easy | -3.48 | 13 | 3 | 1 | 6 | 8 |
| `click-command-sections-51fee004` | command-sections | hard | medium | -2.01 | 17 | 4 | 1 | 6 | 10 |
| `click-duration-type-c8d6d45a` | duration-type | medium | hard | 4.36 | 65 | 3 | 2 | 4 | 29 |
| `click-duration-type-d069d941` | duration-type | hard | hard | 4.91 | 68 | 3 | 2 | 5 | 28 |
| `click-duration-type-e4159636` | duration-type | medium | hard | 3.72 | 60 | 3 | 2 | 4 | 27 |
| `click-keyvalue-type-7bbde7b1` | keyvalue-type | medium | hard | 3.35 | 38 | 2 | 2 | 11 | 17 |
| `click-keyvalue-type-7e4ab270` | keyvalue-type | easy | hard | 2.47 | 27 | 2 | 2 | 11 | 16 |
| `click-keyvalue-type-9c61059e` | keyvalue-type | medium | hard | 3.46 | 42 | 2 | 2 | 11 | 16 |
| `click-option-relations-7c4b239f` | option-relations | hard | medium | -0.93 | 48 | 3 | 1 | 4 | 16 |
| `click-option-relations-992d0433` | option-relations | medium | easy | -2.69 | 38 | 3 | 1 | 4 | 9 |
| `click-option-relations-aa9a64bf` | option-relations | medium | easy | -2.85 | 38 | 3 | 1 | 4 | 8 |
| `click-range-step-5fdb2add` | range-step | hard | medium | -1.64 | 20 | 3 | 1 | 5 | 20 |
| `click-range-step-a5755f20` | range-step | medium | medium | -1.65 | 24 | 3 | 1 | 6 | 15 |
| `click-range-step-f184f0cc` | range-step | medium | easy | -2.02 | 20 | 2 | 1 | 6 | 20 |
