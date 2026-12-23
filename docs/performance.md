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
