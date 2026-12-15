#!/usr/bin/env python3
"""Build datatable's _datatable extension with mayhem's flags, using upstream's own
build library (ci/xbuild) and documentation generator (ci/ext.py), unmodified.

upstream's `ci/ext.py build|asan` hard-codes its flag sets, so this driver repeats its
Linux settings with two build modes:

  fuzz  SANITIZER_FLAGS + DEBUG_FLAGS (DWARF 3) + -fsanitize=fuzzer-no-link, output to
        build/fuzzpkg/datatable/lib/ (a copy of the python package the harnesses import)
  test  the project's normal optimized flags, output to src/datatable/lib/ (in place,
        where upstream's pytest suite imports it)

Both add a compatibility shim for the image's clang 19, with no upstream file edited:
build/<mode>-overlay/lib/flatbuffers/stl_emulation.h: a copy of upstream's header
    with `const size_type count_;` made non-const (span::operator= assigns it, which
    clang >= 19 rejects). It is regenerated from the upstream file on every build, so an
    edit to the upstream header still takes effect.
"""
import os
import shlex
import shutil
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.chdir(ROOT)
sys.path.insert(0, os.path.join(ROOT, "ci"))

import ext     # noqa: E402  (upstream ci/ext.py)
import xbuild  # noqa: E402


def write_overlay(mode):
    src = "src/core/lib/flatbuffers/stl_emulation.h"
    dst_dir = f"build/{mode}-overlay/lib/flatbuffers"
    os.makedirs(dst_dir, exist_ok=True)
    with open(src) as f:
        text = f.read()
    text = text.replace("const size_type count_;", "size_type count_;")
    dst = os.path.join(dst_dir, "stl_emulation.h")
    if not os.path.exists(dst) or open(dst).read() != text:
        with open(dst, "w") as f:
            f.write(text)
    return f"build/{mode}-overlay"


def main(mode):
    assert mode in ("fuzz", "test")
    ext.generate_build_info("build")
    e = xbuild.Extension()
    e.log = xbuild.Logger1()
    e.name = "_datatable"
    e.build_dir = "build/" + mode
    if mode == "fuzz":
        pkg = "build/fuzzpkg/datatable"
        # Fresh copy of the python package (keeps an already-built lib/ for incremental builds).
        for root, dirs, files in os.walk("src/datatable"):
            dirs[:] = [d for d in dirs if d not in ("lib", "__pycache__")]
            rel = os.path.relpath(root, "src/datatable")
            os.makedirs(os.path.join(pkg, rel), exist_ok=True)
            for fn in files:
                if fn.endswith(".py"):
                    shutil.copy2(os.path.join(root, fn), os.path.join(pkg, rel, fn))
        os.makedirs(pkg + "/lib", exist_ok=True)
        shutil.copy2("src/datatable/lib/__init__.py", pkg + "/lib/__init__.py")
        e.destination_dir = pkg + "/lib/"
    else:
        e.destination_dir = "src/datatable/lib/"
    e.add_sources("src/core/**/*.cc")

    cc = e.compiler
    cc.add_include_dir(write_overlay(mode))     # before src/core: overlay wins
    cc.add_include_dir("src/core")
    cc.add_default_python_include_dir()
    # -faligned-new: upstream's cache_aligned<T> is alignas(64); without C++17 aligned
    # allocation, `new` returns 16-byte aligned memory for it (UBSan: misaligned address).
    # -fno-sized-deallocation: Latent_ColumnImpl::materialize() placement-news a smaller
    # column class into its own storage (column/latent.cc), so a sized `delete` of it passes
    # the wrong size and ASan reports new-delete-type-mismatch on every reducer/groupby.
    # Sized deallocation is new by default in clang 19; upstream was written without it.
    cc.add_compiler_flag("-std=c++14", "-faligned-new", "-fno-sized-deallocation",
                         "-fPIC", "-pthread", "-w")
    cc.add_linker_flag("-shared", "-pthread", "-lstdc++")
    if mode == "fuzz":
        san = shlex.split(os.environ.get("SANITIZER_FLAGS", ""))
        dbg = shlex.split(os.environ.get("DEBUG_FLAGS", "-g -gdwarf-3"))
        cc.add_compiler_flag("-O1", *san, "-fsanitize=fuzzer-no-link", *dbg)
        cc.add_linker_flag(*san, "-fsanitize=fuzzer-no-link", *dbg)
    else:
        cov = shlex.split(os.environ.get("COVERAGE_FLAGS", ""))
        cc.add_compiler_flag("-O2", *cov)
        cc.add_linker_flag(*cov)
    e.add_prebuild_trigger(ext.generate_documentation)
    e.build()
    print(e.output_file)


if __name__ == "__main__":
    main(sys.argv[1])
