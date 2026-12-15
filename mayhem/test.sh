#!/usr/bin/env bash
#
# mayhem/test.sh — RUN this repo's OWN functional test suite (already built by mayhem/build.sh).
# exit 0 = pass. EDIT per repo. PATCH-grade oracle: after an agent patches the source, the grader
# rebuilds (build.sh) then runs this. DELETE this file if the repo has no meaningful tests.
#
# IMPORTANT:
#  * Must assert BEHAVIOR/OUTPUT, not just exit status. The oracle has to check asserted values /
#    golden-output diffs / known-answer results — so a PATCH that "fixes" a bug by making the program
#    exit(0) (or any no-op) FAILS here. Running inputs and checking only "exit 0 / didn't crash" is
#    NOT a functional test (it's trivially reward-hackable) — use the project's real assertion suite.
#  * Do NOT build here — mayhem/build.sh already compiled the test suite (with the project's normal
#    flags). This script only RUNS the pre-built tests and reports counts. If the test runner is
#    missing, that's a build.sh bug — fail loudly rather than silently rebuilding.
#  * REQUIRED OUTPUT — a CTRF (https://ctrf.io) summary so Mayhem/the PATCH grader reads the counts:
#      - writes a CTRF JSON report to ${CTRF_REPORT:-$SRC/ctrf-report.json}, and
#      - prints a one-line `CTRF {...}` marker to stdout (same JSON, compact).
#    Only `results.summary` (with tests/passed/failed/pending/skipped/other) is required.
#    Use the emit_ctrf helper below; it computes tests = passed+failed+skipped and sets the exit
#    code (0 iff failed==0). Map your framework's output to passed/failed/skipped.
set -uo pipefail
[ -n "${SOURCE_DATE_EPOCH:-}" ] || unset SOURCE_DATE_EPOCH
: "${MAYHEM_JOBS:=$(nproc)}"   # build parallelism; env-overridable, falls back to nproc (use -j"$MAYHEM_JOBS")
cd "$SRC"

# emit_ctrf <tool> <passed> <failed> [skipped] [pending] [other]
# Writes a CTRF report (file + stdout `CTRF {...}` marker) and returns non-zero iff failed>0.
emit_ctrf() {
  local tool="$1" passed="$2" failed="$3" skipped="${4:-0}" pending="${5:-0}" other="${6:-0}"
  local tests=$(( passed + failed + skipped + pending + other ))
  cat > "${CTRF_REPORT:-$SRC/ctrf-report.json}" <<JSON
{
  "results": {
    "tool": { "name": "$tool" },
    "summary": {
      "tests": $tests,
      "passed": $passed,
      "failed": $failed,
      "pending": $pending,
      "skipped": $skipped,
      "other": $other
    }
  }
}
JSON
  printf 'CTRF {"results":{"tool":{"name":"%s"},"summary":{"tests":%d,"passed":%d,"failed":%d,"pending":%d,"skipped":%d,"other":%d}}}\n' \
    "$tool" "$tests" "$passed" "$failed" "$pending" "$skipped" "$other"
  [ "$failed" -eq 0 ]
}

# Upstream's pytest suite for the code the fuzz targets reach (fread CSV reader, Jay,
# repr, sort/group/join, string casts, Frame creation), run against the normal-flags
# extension that build.sh built in place (src/datatable/lib) with build/dt-python.
# test_fread_from_s3 downloads from S3 and is deselected: the suite must run offline.
RUNNER="$SRC/build/dt-python"
[ -x "$RUNNER" ] || { echo "test.sh: $RUNNER missing (build.sh not run?)" >&2; emit_ctrf pytest 0 1; exit 1; }
JUNIT="${TMPDIR:-/tmp}/datatable-junit.$$.xml"
rm -f "$JUNIT"
PYTHONPATH="$SRC/src" PYTHONDONTWRITEBYTECODE=1 "$RUNNER" -m pytest -q -p no:cacheprovider \
    -o addopts= --junitxml="$JUNIT" \
    --deselect tests/fread/test-fread-api.py::test_fread_from_s3 \
    tests/fread tests/test-jay.py tests/frame/test-repr-text.py tests/ijby/test-sort.py \
    tests/test-groups.py tests/test-join.py tests/frame/test-create.py tests/types \
    tests/str 2>&1 | tail -n 15
if [ ! -s "$JUNIT" ]; then
  echo "test.sh: pytest produced no report" >&2
  emit_ctrf pytest 0 1
  exit 1
fi
read -r T F E S < <(python3 - "$JUNIT" <<'PY'
import sys, xml.etree.ElementTree as ET
r = ET.parse(sys.argv[1]).getroot()
suites = [r] if r.tag == "testsuite" else list(r)
g = lambda k: sum(int(s.get(k, 0)) for s in suites)
print(g("tests"), g("failures"), g("errors"), g("skipped"))
PY
)
rm -f "$JUNIT"
failed=$(( F + E ))
passed=$(( T - F - E - S ))
[ "$T" -gt 0 ] || failed=1
emit_ctrf pytest "$passed" "$failed" "$S"
