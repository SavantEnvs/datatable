#!/usr/bin/env bash
# mayhem/build.sh — build datatable's fuzz harnesses and its test build.
#
# datatable's C++ core is one CPython extension (_datatable); it is built with upstream's
# own build library (ci/xbuild) through mayhem/build_ext.py, twice:
#   1) fuzz build: SANITIZER_FLAGS + DEBUG_FLAGS + fuzzer-no-link -> build/fuzzpkg/datatable
#   2) test build: normal flags, in place in src/datatable/lib (used by mayhem/test.sh)
# Each fuzz target is the same CPython-embedding libFuzzer harness (fuzz_datatable.cc)
# compiled with a different driver module from mayhem/harnesses/.
set -euo pipefail
[ -n "${SOURCE_DATE_EPOCH:-}" ] || unset SOURCE_DATE_EPOCH

: "${SANITIZER_FLAGS=-fsanitize=address,undefined -fno-sanitize-recover=all -fno-omit-frame-pointer}"
: "${DEBUG_FLAGS:=-g -gdwarf-3}"
: "${CC:=clang}" ; : "${CXX:=clang++}" ; : "${LIB_FUZZING_ENGINE:=-fsanitize=fuzzer}"
: "${MAYHEM_JOBS:=$(nproc)}"
: "${COVERAGE_FLAGS=}"
: "${SRC:=/mayhem}"
export SANITIZER_FLAGS DEBUG_FLAGS CC CXX LIB_FUZZING_ENGINE MAYHEM_JOBS COVERAGE_FLAGS SRC
export PYTHONDONTWRITEBYTECODE=1

cd "$SRC"
PY=python3.12   # built by mayhem/Dockerfile (datatable needs Python <= 3.12)

# 1) + 2) the extension, sanitized for fuzzing and plain for the tests.
$PY mayhem/build_ext.py fuzz
$PY mayhem/build_ext.py test

# 3) harnesses: fuzzer + standalone reproducer per target.
PYINC=$($PY -c 'import sysconfig; print(sysconfig.get_config_var("INCLUDEPY"))')
# libpython is static: link all of it (the dlopen'ed extension and stdlib modules use
# symbols the harness itself never references) and export it (--export-dynamic below).
PYLIBPL=$($PY -c 'import sysconfig; print(sysconfig.get_config_var("LIBPL"))')
PYLIBS="-Wl,--whole-archive $PYLIBPL/libpython3.12.a -Wl,--no-whole-archive -ldl -lm -lpthread -lutil"
$CC $SANITIZER_FLAGS $DEBUG_FLAGS -c "$STANDALONE_FUZZ_MAIN" -o build/standalone_main.o
$CXX $SANITIZER_FLAGS $DEBUG_FLAGS -c mayhem/lsan_off.cc -o build/lsan_off.o
for t in fread_csv fread_jay frame_repr frame_sort str_cast numpy_frame; do
  defs=(-DFUZZ_MODULE="\"fuzz_$t\"" -DFUZZ_PKG_DIR="\"$SRC/build/fuzzpkg\""
        -DFUZZ_SCRIPT_DIR="\"$SRC/mayhem/harnesses\"")
  $CXX $SANITIZER_FLAGS $DEBUG_FLAGS "${defs[@]}" -I"$PYINC" -c mayhem/fuzz_datatable.cc \
      -o "build/fuzz_$t.o"
  # --export-dynamic: _datatable.so is dlopen'ed and resolves the sanitizer and
  # libFuzzer coverage callbacks from the executable.
  $CXX $SANITIZER_FLAGS $DEBUG_FLAGS $LIB_FUZZING_ENGINE -Wl,--export-dynamic \
      "build/fuzz_$t.o" build/lsan_off.o $PYLIBS -o "$SRC/fuzz_$t"
  $CXX $SANITIZER_FLAGS $DEBUG_FLAGS -Wl,--export-dynamic \
      "build/fuzz_$t.o" build/standalone_main.o build/lsan_off.o $PYLIBS \
      -o "$SRC/fuzz_$t-standalone"
done
# 4) the interpreter mayhem/test.sh runs upstream's pytest suite with (normal flags).
$CC -O2 $COVERAGE_FLAGS -I"$PYINC" mayhem/pyrun.c -Wl,--export-dynamic $PYLIBS $COVERAGE_FLAGS \
    -o build/dt-python
echo "build.sh: done"
