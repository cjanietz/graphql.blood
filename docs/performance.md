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
