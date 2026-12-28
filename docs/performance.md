# Parser benchmark baseline

Run from the root with Python 3 and Blood 0.0.20 on PATH.

```sh
mkdir -p build
python3 tests/bench.py >build/first.log
python3 tests/bench.py >build/second.log
```

The driver copies the library into a temporary package and runs release
preflight tests before invoking blood bench --samples 7 --warmup-ms 50
--min-ms 50. Add --inject to the Python command to check that both small
query expectations fail before timing starts. Each iteration borrows a
prebuilt input, parses it, consumes the outcome and drops the result.
The malformed case measures rejection. Labels end in location mode and
UTF-8 byte length. Timing differences are informational.

Baseline for parser revision 2458291c27ce8f0231e409626b577b4f6ab4046c
on Darwin arm64, Apple M4 Max, Blood 0.0.20 (#9858feae), -O3.
Rates use input bytes times 1000 divided by median nanoseconds (decimal MB/s).

| Workload | Bytes | Locations | Median ns (1 / 2) | MB/s (1 / 2) |
| --- | ---: | --- | ---: | ---: |
| complex | 119 | off | 1157.6 / 1169.6 | 102.80 / 101.74 |
| complex | 119 | on | 1145.3 / 1150.2 | 103.90 / 103.46 |
| constant | 20 | off | 217.0 / 230.6 | 92.17 / 86.73 |
| constant | 20 | on | 213.8 / 228.6 | 93.55 / 87.49 |
| coordinate | 18 | off | 122.9 / 123.8 | 146.46 / 145.40 |
| coordinate | 18 | on | 129.5 / 124.8 | 139.00 / 144.23 |
| deep | 240 | off | 5950.0 / 5470.5 | 40.34 / 43.87 |
| deep | 240 | on | 5782.3 / 5604.0 | 41.51 / 42.83 |
| escaped | 1804 | off | 3831.0 / 3916.7 | 470.90 / 460.59 |
| escaped | 1804 | on | 3867.3 / 3832.6 | 466.48 / 470.70 |
| large | 4245 | off | 69369.0 / 61055.0 | 61.19 / 69.53 |
| large | 4245 | on | 62057.0 / 61667.0 | 68.40 / 68.84 |
| malformed | 23 | off | 319.1 / 311.8 | 72.08 / 73.77 |
| malformed | 23 | on | 313.9 / 313.5 | 73.27 / 73.37 |
| schema | 5010 | off | 77747.0 / 79603.0 | 64.44 / 62.94 |
| schema | 5010 | on | 77813.0 / 79063.0 | 64.39 / 63.37 |
| small | 19 | off | 220.5 / 223.9 | 86.17 / 84.86 |
| small | 19 | on | 218.0 / 225.6 | 87.16 / 84.22 |
| type | 9 | off | 219.3 / 217.7 | 41.04 / 41.34 |
| type | 9 | on | 219.5 / 231.2 | 41.00 / 38.93 |
| value | 19 | off | 257.4 / 255.9 | 73.82 / 74.25 |
| value | 19 | on | 246.8 / 248.0 | 76.99 / 76.61 |

## Document tools comparison

Compared the working tree with revision `95299a033f2f51950d8b1d82413a66bfbc24420e`
on the same Apple M4 Max using Blood 0.0.20 (#9858feae) in release mode.
The manifest is unchanged and the client grants no capabilities.

### Clean parser-only build

```sh
python3 -B tests/bench_consumer.py 95299a033f2f51950d8b1d82413a66bfbc24420e
```

The [driver](../tests/bench_consumer.py) creates a fresh two-package
workspace for every build. The client calls only `graphql.parse` and
checks the root and operation kinds. Ten pairs alternate which revision
builds first. Timing covers `blood build client.main --release -o query`.
Each executable runs after timing. All 20 returned success.

| Revision | Median wall time | Median executable bytes |
| --- | ---: | ---: |
| Before | 391.4 ms | 201,042 |
| With document tools | 387.7 ms | 201,042 |

### Parser workloads

Ran the unchanged [parser driver](../tests/bench.py) four times in the
order baseline, working tree, working tree, baseline. The baseline was a
clean Git archive. All four sets of 22 preflight tests passed. Each pair
below gives the two median times in nanoseconds per iteration. Change
compares their arithmetic means. Negative values indicate less elapsed time.

| Workload | Locations | Before (ns) | With document tools (ns) | Change |
| --- | --- | ---: | ---: | ---: |
| complex | off | 1182.4 / 1163.1 | 1142.6 / 1160.7 | -1.80% |
| complex | on | 1155.2 / 1185.5 | 1158.1 / 1184.8 | 0.09% |
| constant | off | 226.5 / 221.2 | 227.1 / 225.4 | 1.07% |
| constant | on | 215.1 / 219.2 | 222.4 / 220.6 | 2.00% |
| coordinate | off | 123.2 / 122.6 | 124.2 / 121.4 | -0.08% |
| coordinate | on | 122.7 / 123.1 | 123.0 / 123.7 | 0.37% |
| deep | off | 5626.0 / 5954.9 | 5498.6 / 5592.9 | -4.23% |
| deep | on | 5570.4 / 5617.5 | 5660.0 / 5649.8 | 1.09% |
| escaped | off | 3777.1 / 3648.9 | 3710.2 / 3729.3 | 0.18% |
| escaped | on | 3644.7 / 3843.4 | 3734.4 / 3646.6 | -1.43% |
| large | off | 62281.0 / 62924.0 | 62859.0 / 63139.0 | 0.63% |
| large | on | 63583.0 / 63923.0 | 61945.0 / 63217.0 | -1.84% |
| malformed | off | 315.9 / 327.1 | 317.4 / 317.7 | -1.23% |
| malformed | on | 327.5 / 321.1 | 317.3 / 321.1 | -1.57% |
| schema | off | 78670.0 / 77609.0 | 80059.0 / 76269.0 | 0.03% |
| schema | on | 78084.0 / 78443.0 | 79646.0 / 77273.0 | 0.25% |
| small | off | 225.8 / 220.1 | 221.6 / 219.9 | -0.99% |
| small | on | 223.5 / 222.0 | 230.5 / 225.2 | 2.29% |
| type | off | 223.8 / 221.4 | 222.1 / 226.2 | 0.70% |
| type | on | 223.8 / 223.3 | 225.0 / 220.9 | -0.27% |
| value | off | 248.1 / 247.3 | 249.5 / 249.8 | 0.79% |
| value | on | 249.1 / 248.9 | 248.6 / 249.3 | -0.02% |

Across the 22 workloads the median change was +0.06%. Individual changes
ranged from −4.23% to +2.29%. The biggest increase was the small query
with locations enabled, about 5 ns. Peak reported RSS stayed at or below
2.7 MiB. These local runs show no material parser regression. Timing
variation limits conclusions about small differences.

## Printer comparison

The pre-printer baseline is `a6b49140cdee26c4e2c3453594934cdd2dcdbbe7`.
The candidate adds format version 1. Both used the same Apple M4 Max
and Blood 0.0.20 (#9858feae). The package manifest and both benchmark
drivers are unchanged. The printer adds no package dependencies or host
grants. SHA-256 runs only in the fixture tests.

### Clean parser-only client

```sh
python3 -B tests/bench_consumer.py a6b49140cdee26c4e2c3453594934cdd2dcdbbe7
```

Ran the [consumer driver](../tests/bench_consumer.py) three times for 30
pairs, alternating which revision built first. All 60 executables passed
and had the same size of 201,042 bytes. The client calls only
`graphql.parse` with an empty capability list.

| Ten-pair batch | Before, median ms | With printer, median ms |
| --- | ---: | ---: |
| 1 | 406.6 | 423.7 |
| 2 | 668.7 | 672.2 |
| 3 | 611.9 | 476.7 |

The median of the 30 within-pair differences was **+5.7 ms**. Individual
builds ranged from 362 ms to 1,075 ms. The timing variation limits the
precision of that estimate.

### Parser workload comparison

Ran the [parser driver](../tests/bench.py) six times per revision using
a clean Git archive of the baseline and a clean copy of the candidate.
Each four-run group used the order A, B, B, A. The baseline was A for
the first and third groups and B for the second. All 12 sets of 22 release
preflight checks passed. The time columns give the median of the six
reported medians in nanoseconds per iteration. The separate-run change
compares these medians. Negative changes indicate lower elapsed time.

Some timings varied considerably between processes. To check for a
regression, a temporary release harness compiled the same two source
trees under distinct namespaces in one process. It alternated which parser
ran first in batches of roughly 4 ms with the same iteration count for
each parser. Three runs each discarded two warmup pairs and retained
40 pairs per workload. The last column gives the median of those 120
within-pair percentage changes.

| Workload | Locations | Before (ns) | With printer (ns) | Separate runs | Paired check |
| --- | --- | ---: | ---: | ---: | ---: |
| complex | off | 1253.3 | 1236.2 | -1.36% | -1.32% |
| complex | on | 1230.3 | 1238.1 | +0.63% | -0.86% |
| constant | off | 236.8 | 228.0 | -3.72% | -0.12% |
| constant | on | 231.9 | 222.1 | -4.25% | -2.04% |
| coordinate | off | 130.6 | 124.6 | -4.63% | -0.22% |
| coordinate | on | 130.5 | 124.0 | -4.98% | +0.12% |
| deep | off | 5791.7 | 5710.6 | -1.40% | +0.88% |
| deep | on | 5645.1 | 5709.6 | +1.14% | +0.08% |
| escaped | off | 3751.2 | 3877.9 | +3.37% | +0.25% |
| escaped | on | 3722.6 | 3808.4 | +2.31% | +0.01% |
| large | off | 65260.0 | 65585.0 | +0.50% | -0.80% |
| large | on | 64121.0 | 65673.5 | +2.42% | -0.55% |
| malformed | off | 322.4 | 347.7 | +7.83% | -1.36% |
| malformed | on | 323.9 | 353.4 | +9.11% | -1.23% |
| schema | off | 81571.5 | 88424.0 | +8.40% | -0.88% |
| schema | on | 80835.0 | 83481.0 | +3.27% | -0.02% |
| small | off | 253.1 | 226.8 | -10.41% | -0.56% |
| small | on | 262.3 | 240.9 | -8.14% | -1.25% |
| type | off | 254.2 | 227.3 | -10.58% | +0.49% |
| type | on | 282.2 | 229.9 | -18.55% | -0.83% |
| value | off | 306.7 | 248.8 | -18.88% | -0.03% |
| value | on | 297.6 | 250.2 | -15.94% | -2.39% |

Peak reported RSS was at most 2.7 MiB. The median change across the 22
separate-run comparisons was −1.38%, with a wide range from −18.88%
to +9.11%. The largest increases for malformed queries and schemas did
not recur in the paired check. Within pairs, the median change across
workloads was −0.56%, ranging from −2.39% to +0.88%. Heap allocation
counts and allocated bytes matched in every measured pair. These checks
found no reproducible material parser slowdown on this host.

## Schema compiler comparison

Compared the milestone 3 working tree with its parent
`2ea5b3a9ea41352bf232fabbfdf0cd536b7b89ef` on an Apple M4 Max running
macOS 27.2.1, arm64, Apple Clang 21.0.0 and Blood 0.0.20 (#9858feae).
These are release measurements on one machine. Timing results vary
with host load.

```sh
export BLOOD_NO_VERDICT_CACHE=1 BLOOD_TEST_TIMEOUT_MS=60000
python3 -B tests/bench_schema.py
python3 -B tests/bench_consumer.py 2ea5b3a9ea41352bf232fabbfdf0cd536b7b89ef
python3 -B tests/bench.py
```

### Compilation and navigation

The [schema driver](../tests/bench_schema.py) uses the two in-memory
[Profile files](../examples/compiled_schema.blood.example). The expanded
case adds `interface Node`, 128 objects implementing it and 128 extensions
linking the objects in a ring. Preflight checks confirm the number of
types, the extension field's original text and the result of navigation.
Passing `--inject` changes both expected type counts. Both preflights
failed and timing stopped as intended.

For each compilation the driver loads the sources before starting the
clock and consumes the returned schema after stopping it. This includes
catalog construction, linking, validation and index creation. Source
parsing and destruction of the completed schema are outside the interval.
Each process discards ten warmups and measures 100 fresh compilations per
fixture. The lookup loop borrows a single compiled schema and follows the
query root, `Query.user`, its named type, `User.posts` and its `first`
argument. It checks the return type, nullability and requiredness. It
discards two warmup batches and times ten batches of 50,000 traversals.

The table reports the median of five process medians, per compilation
or per traversal. Allocated bytes are cumulative heap traffic during
each measured operation. They do not measure retained schema size.

| Fixture | Application types | Operation | Time | Allocations | Allocated bytes |
| --- | ---: | --- | ---: | ---: | ---: |
| Profile | 3 | Compile | 15.6 µs | 484 | 282,298 |
| Expanded | 132 | Compile | 94.7 µs | 2,313 | 1,541,158 |
| Profile | 3 | Traverse | 87.9 ns | 0 | 0 |
| Expanded | 132 | Traverse | 88.5 ns | 0 | 0 |

All 100 timed traversal batches had zero heap allocations. Compilation
medians ranged from 15.3 to 18.3 µs for Profile and 93.5 to 119.6 µs for
the expanded fixture.

### Parser-only consumer

The unchanged [client driver](../tests/bench_consumer.py) ran three
ten-pair batches, alternating the first revision in each pair. The
60 fresh two-package builds all executed successfully with empty
dependency grants. Every binary was **201,042 bytes**. Median build
time was 359.8 ms before and 363.7 ms with the compiler sources. The
median within-pair change was +3.45 ms, with individual builds spanning
336.3 to 714.6 ms.

### Parser timings with the compiler sources

Ran the unchanged [parser workloads](../tests/bench.py) six times per
revision using a Git archive for the baseline and a clean source copy for
the candidate. All 12 sets of 22 preflights passed. Run order was ABBA,
BAAB, ABBA with the baseline as A. The time columns are medians of the
six process medians, in nanoseconds per iteration. A positive change
means more time. The paired column repeats the [printer comparison](#parser-workload-comparison)
method with the two parsers in one process. Three runs each retained
40 alternating pairs per workload after two warmup pairs.

| Workload | Locations | Before (ns) | With compiler (ns) | Separate runs | Paired check |
| --- | --- | ---: | ---: | ---: | ---: |
| complex | off | 1184.0 | 1186.8 | +0.23% | -2.11% |
| complex | on | 1171.8 | 1162.2 | -0.82% | -1.23% |
| constant | off | 220.6 | 220.8 | +0.07% | +0.39% |
| constant | on | 221.1 | 218.4 | -1.20% | +0.19% |
| coordinate | off | 124.4 | 126.8 | +1.89% | +0.84% |
| coordinate | on | 124.2 | 125.5 | +1.09% | +0.86% |
| deep | off | 5720.9 | 5834.7 | +1.99% | -0.47% |
| deep | on | 5663.3 | 5710.9 | +0.84% | -0.37% |
| escaped | off | 3839.1 | 3742.0 | -2.53% | +0.91% |
| escaped | on | 3869.4 | 3908.7 | +1.02% | +1.98% |
| large | off | 63833.5 | 66077.5 | +3.52% | +0.27% |
| large | on | 63448.0 | 63728.0 | +0.44% | 0.00% |
| malformed | off | 319.6 | 319.1 | -0.16% | +0.14% |
| malformed | on | 319.7 | 315.9 | -1.20% | +0.75% |
| schema | off | 78337.0 | 78334.0 | 0.00% | +0.99% |
| schema | on | 78673.0 | 78884.5 | +0.27% | +1.16% |
| small | off | 226.5 | 223.6 | -1.28% | +1.00% |
| small | on | 225.9 | 224.8 | -0.51% | +1.10% |
| type | off | 223.8 | 222.9 | -0.36% | +0.41% |
| type | on | 222.8 | 222.1 | -0.36% | -0.14% |
| value | off | 248.4 | 246.9 | -0.60% | +0.45% |
| value | on | 247.2 | 247.5 | +0.14% | +0.26% |

Across workloads the median change was +0.03% in separate runs and
+0.40% in paired runs. The largest separate increase, +3.52% on the
large query without locations, was +0.27% in pairs. Paired medians
ranged from −2.11% to +1.98%. The two parsers allocated the same number
of blocks and bytes in all 2,640 measured pairs. Maximum reported RSS
in separate runs was 2.7 MiB. These checks found no reproducible
material parser slowdown on this host.

## Operation validation

Compared the milestone 4 sources against the schema compiler revision
`fca46aacfd425a35200c6e79dceb75e6338c8e40` on Darwin arm64, Apple M4 Max,
Blood 0.0.20 (`9858feae`), Apple Clang 21.0.0. The measured candidate is
identified by the [comparison driver's](../tests/upstream/validation-differential.mjs)
library digest `7e4ca252af883fd2cc638d90b26866dfff746345e15e76cfb8bc62767945b09f`.
It hashes the concatenated SHA-256 hex digests of the root Blood files
in filename order.

```sh
export BLOOD_NO_VERDICT_CACHE=1 BLOOD_TEST_TIMEOUT_MS=60000
python3 -B tests/bench_validation.py
python3 -B tests/bench_consumer.py fca46aa
python3 -B tests/bench.py
```

### Indexed and detached inputs

The [validation driver](../tests/bench_validation.py) compiles a schema,
loads and indexes named inputs, and prepares location-free syntax before
timing. It measures the validation call alone, including fresh detached
grammar and graph checks or failure report construction. Printing, result
inspection and destruction fall outside the interval. Each of five release
processes discards ten calls and measures 100 per workload and input form.
All 20 workload preflights passed. `--inject` failed the Profile preflight
before timing. The table gives medians of process medians. Allocated bytes are
cumulative traffic per call.

| Fixture | Input | Time (µs) | Allocations | Allocated bytes |
| --- | --- | ---: | ---: | ---: |
| Profile | Indexed | 1.54 | 70 | 12,094 |
| Profile | Detached | 1.79 | 80 | 13,191 |
| Missing `first` | Indexed | 1.50 | 83 | 14,621 |
| Missing `first` | Detached | 1.71 | 88 | 14,774 |
| 64 diamonds | Indexed | 71.40 | 1,830 | 599,084 |
| 64 diamonds | Detached | 95.54 | 2,079 | 692,622 |
| 64 equal aliases | Indexed | 115.96 | 65 | 321,651 |
| 64 equal aliases | Detached | 116.94 | 70 | 321,932 |

Profile uses the 111-byte operation and two SDL files. The error fixture
retains a real extension declaration for both forms. The diamonds visit
257 spread edges. The repeated alias group compares all 2,016 distinct
pairs, so the pair budget matters even on one shallow selection set.
See [work accounting](api.md#choosing-validation-limits).

An additional release preflight uses [two branches](../tests/validation_deep_tests.blood)
of 1,000 levels each. It checks success at 26,026 units and 1,001 pairs,
the two independent one-short failures and a conflict at the deepest
leaf. This preflight has no timed samples.

### Clean parser-only builds

Three ten-pair runs of [the consumer driver](../tests/bench_consumer.py)
alternated which revision built first. All 60 executables passed and
measured **201,042 bytes**. Wall-clock medians were 389.1 ms before and
423.4 ms with the validator. The median within-pair change was +15.45 ms,
with individual times ranging from 343.8 ms to 831.0 ms.

A further 30 alternating pairs using the same build function measured
both elapsed time and child-process user plus system CPU time via Python's
`resource.getrusage(RUSAGE_CHILDREN)`. Elapsed medians were 344.0 and
349.1 ms with a median paired increase of 5.1 ms. CPU medians were 533.1
and 544.8 ms with a median paired increase of 6.0 ms. The candidate adds
six root source files. Allow for a small clean build cost and substantial
timing variation. The parser-only binary size stayed constant in all 120
builds.

### Parser workloads with validation available

The unchanged [parser driver](../tests/bench.py) ran six times per revision
in order ABBA, BAAB, ABBA, with the baseline archive as A. All 264 release
preflight checks passed. The table gives median nanoseconds per iteration
across the six process medians. Positive changes indicate more time.

| Workload | Locations | Before (ns) | With validator (ns) | Change |
| --- | --- | ---: | ---: | ---: |
| complex | off | 1186.7 | 1172.8 | -1.17% |
| complex | on | 1188.9 | 1190.3 | +0.12% |
| constant | off | 223.3 | 222.9 | -0.20% |
| constant | on | 221.2 | 220.6 | -0.32% |
| coordinate | off | 123.0 | 123.3 | +0.24% |
| coordinate | on | 125.4 | 124.8 | -0.48% |
| deep | off | 5628.1 | 5611.4 | -0.30% |
| deep | on | 5601.4 | 5599.5 | -0.03% |
| escaped | off | 3786.7 | 3730.8 | -1.48% |
| escaped | on | 3778.2 | 3791.4 | +0.35% |
| large | off | 62593.5 | 63218.5 | +1.00% |
| large | on | 63531.5 | 63734.0 | +0.32% |
| malformed | off | 321.2 | 323.6 | +0.72% |
| malformed | on | 319.8 | 320.0 | +0.08% |
| schema | off | 78361.0 | 78624.0 | +0.34% |
| schema | on | 78652.0 | 78333.5 | -0.40% |
| small | off | 222.2 | 226.4 | +1.91% |
| small | on | 226.6 | 227.2 | +0.29% |
| type | off | 224.6 | 223.0 | -0.71% |
| type | on | 226.8 | 221.9 | -2.12% |
| value | off | 251.7 | 249.5 | -0.87% |
| value | on | 248.6 | 249.6 | +0.38% |

The median change across workloads was +0.02%. The largest increase was
+1.91% on the small query without locations. Its six medians ranged from
219.1 to 228.8 ns before and 221.7 to 228.9 ns with the validator. The
overlap and the mixed direction across workloads provide little evidence
of a systematic parser throughput change on this host.

## Operation analysis

The baseline is the pre-analysis validation revision
`671104643bdb6a1ff11fcedc92cc8c54308e047f`. The [analysis comparison
driver](../tests/upstream/analysis-differential.mjs) identifies the measured
candidate by the library digest
`cc187bf93ed22af701a41a12cda0e112a60e6796308f9904052042c069dfbd74`.
As above, the machine was an Apple M4 Max running Darwin arm64, Blood
0.0.20 (`9858feae`) and Apple Clang 21.0.0.

```sh
export BLOOD_NO_VERDICT_CACHE=1 BLOOD_TEST_TIMEOUT_MS=60000
python3 -B tests/bench_analysis.py
python3 -B tests/bench_consumer.py 6711046
python3 -B tests/bench.py
```

### Planning a validated operation

The [planning driver](../tests/bench_analysis.py) validates an indexed
document with source spans and a detached, location-free tree before
starting the clock. Each sample measures one `.Sole` call, including
selection and table construction. Loading, validation, inspection,
destruction and printing are outside the interval. Five release runs
each discarded ten warm-ups and timed 100 plans per input form and
fixture. All 25 preflight tests passed. Passing `--inject` supplied a
wrong expected Profile key and failed before timing.

The table reports medians of the five process medians. Allocations and
cumulative allocated bytes per plan were identical for the two input forms.

| Fixture | Indexed (µs) | Detached (µs) | Allocations | Allocated bytes |
| --- | ---: | ---: | ---: | ---: |
| Two-file Profile | 1.71 | 1.71 | 93 | 15,560 |
| Pet union with a conditional alias | 2.08 | 2.08 | 110 | 17,760 |
| 64 equal aliases | 6.38 | 6.33 | 63 | 34,304 |
| 64 diamonds | 19.67 | 19.88 | 490 | 224,464 |
| 1,000-fragment chain | 76.00 | 77.42 | 2,098 | 704,632 |

Each run checked the selected fields, presence and spread count after
timing. The union has two branches and an unconditional discriminator.
The diamonds have 257 edges and 193 distinct fragments. The chain and
diamonds both produce a single field. Aggregating the aliases reuses
the validator's field compatibility decision.

### Clean builds of the parser consumer

Three batches of ten [paired builds](../tests/bench_consumer.py)
alternated which revision built first. All 60 executables ran successfully
and measured **201,042 bytes**. Wall-clock medians were 355.7 ms at the
baseline and 353.3 ms with analysis available. The median within-pair
difference was −2.7 ms. The ranges overlapped substantially, from
345.5 to 705.1 ms and 341.1 to 689.8 ms respectively. These measurements
do not establish a build speedup.

### Cost of retaining validation facts

Validation now retains the resolved uses and per-definition ranges needed
by analysis, even for a caller that never requests a plan. The
[validation driver](../tests/bench_validation.py) ran three times per
revision in alternating pairs. Allocation counts and volumes were stable.
The separate runs column compares medians of the three process medians.
A second temporary release check used both implementations in one process
under different namespaces. Each batch measured only the validation calls
against prebuilt inputs, checked each result and alternated which revision
ran first. Three runs each discarded two warm-up pairs and kept 40 pairs
per row. The last column gives the median percentage change across those
120 batch pairs.

| Validation input | Added allocations | Added bytes | Separate runs | Paired check |
| --- | ---: | ---: | ---: | ---: |
| Profile, indexed | 3 | 2,200 | +10.5% | +9.46% |
| Profile, detached | 3 | 2,200 | +9.1% | +8.99% |
| Missing argument, indexed | 2 | 1,168 | +5.6% | +9.05% |
| Missing argument, detached | 2 | 1,168 | +7.5% | +7.07% |
| 64 diamonds, indexed | 15 | 70,256 | +7.4% | +10.63% |
| 64 diamonds, detached | 15 | 70,256 | +6.8% | +9.24% |
| 64 equal aliases, indexed | 5 | 8,232 | +1.2% | −6.99% |
| 64 equal aliases, detached | 5 | 8,232 | +2.8% | −7.16% |

These are additional allocated bytes per validation call. The same
validated document can serve multiple plans without repeating validation.
Profile validation took about 0.16 to 0.19 µs longer in the paired check.
The diamonds had the largest increase in allocated bytes. The two timing
methods disagree on the direction of the change for equal aliases.

### Parser workloads with analysis available

The unchanged [parser driver](../tests/bench.py) ran six times per revision
in order ABBA, BAAB, ABBA, with the baseline archive as A. All 264 release
preflight checks passed. The two time columns are medians of the six
process medians in nanoseconds per iteration. The last column uses the
same workloads in a temporary release harness with both revisions in one
process. It alternated the first parser in equal iteration batches of
roughly 4 ms. Three runs each discarded two warm-up pairs and kept 40
pairs. The column gives the median of 120 within-pair changes per row.
Positive changes indicate more time.

| Workload | Locations | Before (ns) | With analysis (ns) | Separate runs | Paired check |
| --- | --- | ---: | ---: | ---: | ---: |
| complex | off | 1167.7 | 1165.7 | -0.17% | +0.33% |
| complex | on | 1160.9 | 1165.9 | +0.43% | -0.30% |
| constant | off | 219.4 | 219.4 | +0.00% | -1.25% |
| constant | on | 218.4 | 218.2 | -0.05% | -0.08% |
| coordinate | off | 121.5 | 121.6 | +0.04% | +1.75% |
| coordinate | on | 122.6 | 124.1 | +1.22% | +1.83% |
| deep | off | 5555.1 | 5614.0 | +1.06% | +0.03% |
| deep | on | 5600.0 | 5581.6 | -0.33% | +0.02% |
| escaped | off | 3756.4 | 3816.6 | +1.60% | +1.57% |
| escaped | on | 3778.7 | 3714.3 | -1.70% | -1.03% |
| large | off | 62545.0 | 63460.5 | +1.46% | +0.05% |
| large | on | 62684.0 | 62881.5 | +0.32% | +3.65% |
| malformed | off | 317.8 | 315.3 | -0.79% | +0.04% |
| malformed | on | 320.2 | 314.0 | -1.95% | +0.17% |
| schema | off | 78968.5 | 77362.5 | -2.03% | -0.94% |
| schema | on | 77921.0 | 77773.0 | -0.19% | -0.46% |
| small | off | 223.6 | 223.0 | -0.25% | +0.41% |
| small | on | 224.2 | 222.1 | -0.89% | -0.55% |
| type | off | 223.5 | 219.7 | -1.72% | -0.74% |
| type | on | 226.0 | 221.8 | -1.88% | -0.94% |
| value | off | 249.9 | 248.8 | -0.48% | -0.70% |
| value | on | 250.7 | 244.7 | -2.39% | +0.46% |

Across the 22 workloads the median time change was −0.22% in separate
runs and +0.02% for the paired check. The largest paired increase was
+3.65% for the large query with locations, compared with +0.32% in
separate runs. The escaped string without locations took about 1.6%
longer in both checks. The paired check can also reflect the different
code layout of the two namespaces. The parser source itself is unchanged.

## Introspection import

Measured on an Apple M4 Max running macOS 27.2.1 arm64, Blood 0.0.20
(`9858feae`), Apple Clang 21.0.0. These are local release measurements
with `BLOOD_NO_VERDICT_CACHE=1`. Times and allocator traffic vary by host.

```sh
python3 -B tests/bench_introspection.py
python3 -B tests/bench_consumer.py 3076ae1
python3 -B tests/bench.py
```

The [import benchmark](../tests/bench_introspection.py) embeds Profile and
an expanded schema with one interface and 256 implementations linked in a
ring. The expanded response also lists the interface's possible types.
A timed import includes JSON decoding, schema reconstruction, source
retention, linking and checking. Input construction and destruction of the
returned schema are outside the interval. Lookup reuses one borrowed view
and follows `Query.user` to `User.posts`, `Post` and the required `first`
argument, including a metadata coverage check.

| Response | UTF-8 bytes | Application types | Import | Allocations | Allocated bytes | Lookup |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Profile | 1,118 | 3 | 25.8 µs | 737 | 362,816 | 101.3 ns |
| Expanded | 83,411 | 260 | 738.3 µs | 19,332 | 7,702,144 | 100.6 ns |

Each cell is the median of three process medians. Each process discarded ten
warm-up imports and retained 100, then discarded two warm-up lookup batches
and retained ten of 50,000 calls each. All measured lookup batches recorded
zero allocations and zero allocated bytes. Import byte counts measure total
allocation traffic. They do not measure peak or retained memory. Both
size checks failed as intended when `--inject` changed the expected type
counts. A separate release preflight exercises the same [chain tests](../tests/import_chain_tests.blood)
at 1,000 vertices for both required inputs and expanding defaults.

### Parser comparison with the importer available

The [parser-only consumer](../tests/bench_consumer.py) built and ran ten
alternating pairs against `3076ae1`. Both release executables were 201,042
bytes. Median build time was 0.3377 s on the baseline and 0.3442 s with
the importer. The first current build took 0.6642 s. Each build used a new
workspace and shared the machine's compiler store.

The unchanged [parser workloads](../tests/bench.py) ran four times on each
revision in order ABBA, BAAB with the baseline archive as A. We repeated
the comparison after the final import diagnostic changes. Each comparison
passed all 176 preflight checks. Across the 22 workloads with locations on
and off, the median time change was +0.63% initially and +0.95% on repeat.
The repeat ranged from −1.19% for the escaped string without locations to
+3.21% for the complex operation with locations. Each table entry is the
median of the four process medians from the repeat, in ns per iteration.
Small differences in these separate runs can reflect host noise.

| Workload | Locations | Baseline | With importer |
| --- | --- | ---: | ---: |
| Small query | On | 222.5 | 223.3 |
| Complex query | On | 1,185.2 | 1,223.2 |
| Large query | On | 62,489.5 | 64,409.5 |
| Schema | On | 77,602.5 | 78,410.0 |
| Schema | Off | 77,512.0 | 78,183.0 |
| Escaped string | Off | 3,730.4 | 3,685.9 |

## Blood 0.0.25

The 2026-12-27 series used the graphql.blood v0.1.1 candidate based on
`f5f2c9b95fd5315c3f3ade92e078b600c3786c38`. The [source digest](conformance.md#blood-0025)
identifies the measured library and manifest independently of documentation
edits. The host was an Apple M4 Max running macOS 27.2.1 arm64, Apple Clang
21.0.0, Python 3.9.6 and Blood 0.0.25 with its bundled store (`e480e909`).

**These timings were taken under contention.** The one-minute load average
at driver start ranged from 65 to 109. Across the 22 parser workloads,
the median ratio of the slower run to the faster run was 1.69. The
earlier series used different revisions and cache
conditions, and no old pin was rebuilt. The timings describe these runs
only. A compiler regression estimate would require comparable host load
and inputs.

Each group started with a private cache and reused compiled objects where
available. Every driver created temporary packages. Verdict reuse was
disabled, the per-test timeout was 60 seconds and both `BLOOD_JOBS` and
`BLOOD_THREADS` were 2, except for the client control described below.
Reproduce from a clean checkout of v0.1.1 with the [verified Blood 0.0.25 environment](https://github.com/cjanietz/graphql.blood/blob/v0.1.1/CONTRIBUTING.md).

```sh
python3 -B tests/bench.py
python3 -B tests/bench.py
for i in 1 2 3 4 5; do
  python3 -B tests/bench_schema.py
  python3 -B tests/bench_validation.py
  python3 -B tests/bench_analysis.py
  if [ "$i" -le 3 ]; then python3 -B tests/bench_introspection.py; fi
done
BLOOD_JOBS=1 BLOOD_THREADS=1 python3 -B tests/bench_consumer.py HEAD
```

### Parser measurements

Both runs passed all 22 release preflights, including rejection of the
malformed query. Each median uses seven samples at `-O3` after 50 ms
of warm-up with a 50 ms minimum sample time. Peak RSS ranged from
2.0 to 2.7 MiB. A separate rehearsal of the scheduled pipeline also
passed. With `--inject`, both small-query expectations failed before
timing and the pipeline returned a failure while retaining the log.

| Workload | UTF-8 bytes | Locations off (ns, runs 1 / 2) | Locations on (ns, runs 1 / 2) |
| --- | ---: | ---: | ---: |
| complex | 119 | 3,253.5 / 9,080.3 | 3,040.0 / 7,691.4 |
| constant | 20 | 554.3 / 453.8 | 1,022.8 / 2,422.8 |
| coordinate | 18 | 768.2 / 679.7 | 261.1 / 533.2 |
| deep | 240 | 21,063.0 / 55,515.0 | 11,507.0 / 44,218.0 |
| escaped | 1,804 | 15,946.0 / 11,469.0 | 13,206.0 / 11,041.0 |
| large | 4,245 | 121,613.0 / 284,191.0 | 322,745.0 / 235,108.0 |
| malformed | 23 | 528.8 / 550.4 | 1,328.1 / 725.2 |
| schema | 5,010 | 350,543.0 / 234,208.0 | 194,141.0 / 301,387.0 |
| small | 19 | 1,619.3 / 1,838.6 | 1,639.5 / 4,288.7 |
| type | 9 | 904.0 / 2,695.9 | 749.6 / 1,073.4 |
| value | 19 | 616.7 / 1,874.8 | 612.4 / 643.3 |

### Schema and operation measurements

Each process ran release preflights, discarded ten warm-ups and timed 100
calls per input. The tables give medians of five process medians for schema
compilation, validation and analysis, and three for imports. Allocated bytes
measure cumulative traffic per call. Allocation counts and bytes were stable
across the repeats. Lookups used ten batches of 50,000 calls after two warm-up
batches. All lookup batches recorded zero allocations and zero allocated bytes.

| Workload | Application types | Time (µs) | Allocations | Allocated bytes | Lookup (ns) |
| --- | ---: | ---: | ---: | ---: | ---: |
| Compile Profile | 3 | 26.65 | 469 | 278,242 | 202.9 |
| Compile expanded schema | 132 | 171.50 | 2,298 | 1,537,102 | 545.5 |
| Import Profile | 3 | 41.38 | 722 | 358,760 | 199.8 |
| Import expanded schema | 260 | 1,226.44 | 19,317 | 7,698,088 | 503.0 |

The JSON inputs were 1,118 and 83,411 bytes. The release preflights also
checked 1,000-level field comparisons, exact work limits and 1,000-vertex
input and default chains, including cycles. Analysis used an already
validated operation. Validation included the expected missing-argument report.

| Workload | Input | Time (µs) | Allocations | Allocated bytes |
| --- | --- | ---: | ---: | ---: |
| Validate · Profile | Indexed | 2.62 | 73 | 14,294 |
| Validate · Profile | Detached | 3.08 | 83 | 15,391 |
| Validate · Missing `first` | Indexed | 2.50 | 85 | 16,301 |
| Validate · Missing `first` | Detached | 2.83 | 90 | 16,454 |
| Validate · 64 diamonds | Indexed | 126.58 | 1,845 | 669,340 |
| Validate · 64 diamonds | Detached | 164.27 | 2,094 | 762,878 |
| Validate · 64 aliases | Indexed | 206.00 | 70 | 329,883 |
| Validate · 64 aliases | Detached | 206.19 | 75 | 330,164 |
| Analyze · Profile | Indexed | 2.92 | 93 | 15,560 |
| Analyze · Profile | Detached | 2.88 | 93 | 15,560 |
| Analyze · Pet union | Indexed | 3.50 | 110 | 17,760 |
| Analyze · Pet union | Detached | 4.58 | 110 | 17,760 |
| Analyze · 64 aliases | Indexed | 14.33 | 63 | 34,304 |
| Analyze · 64 aliases | Detached | 10.60 | 63 | 34,304 |
| Analyze · 64 diamonds | Indexed | 36.73 | 491 | 226,520 |
| Analyze · 64 diamonds | Detached | 36.44 | 491 | 226,520 |
| Analyze · 1,000 fragments | Indexed | 138.60 | 2,099 | 712,640 |
| Analyze · 1,000 fragments | Detached | 138.48 | 2,099 | 712,640 |

The [earlier analysis series](#planning-a-validated-operation) recorded
the same allocation counts for Profile, the union and the aliases. The
diamond and chain workloads each used one more allocation per plan in
these runs, adding 2,056 and 8,008 bytes respectively. This persisted
across all five processes in both input forms. The historical library
revision and compiler both differ, so these results cannot isolate the
cause. No extra allocation appeared in the lookup loops.

### Same-input client control

The [client driver](../tests/bench_consumer.py) compared a disposable Git
snapshot with a byte-identical working copy of all 56 root Blood files.
It alternated build order across ten pairs. All 20 release builds ran the
query successfully and produced 252,354-byte executables. The median build
times were 4.7343 seconds for the Git input and 3.2457 seconds for the
working copy. Each build used a fresh workspace and the same private
compiler cache with one job and one thread. The two labels identify
identical candidate inputs, so the timing spread measures run variability.
