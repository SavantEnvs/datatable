// libFuzzer harness for datatable: datatable's C++ core is a CPython extension
// (_datatable) with no C++ API of its own, so this harness embeds CPython, imports
// the sanitizer-instrumented datatable package and hands every input to the
// `fuzz(data: bytes)` function of one driver module in mayhem/harnesses/
// (FUZZ_MODULE, chosen at compile time). Expected, documented errors (datatable's
// ValueError/TypeError/IOError...) are caught by the driver; any other Python
// exception escaping it is reported as a crash (abort).
#include <Python.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>

#ifndef FUZZ_MODULE
#error "define FUZZ_MODULE"
#endif
#ifndef FUZZ_PKG_DIR
#error "define FUZZ_PKG_DIR"
#endif
#ifndef FUZZ_SCRIPT_DIR
#error "define FUZZ_SCRIPT_DIR"
#endif

static PyObject* g_fuzz = nullptr;

static void die(const char* what) {
  fprintf(stderr, "fuzz_datatable: %s\n", what);
  if (PyErr_Occurred()) PyErr_Print();
  fflush(stderr);
  abort();
}

extern "C" int LLVMFuzzerInitialize(int*, char***) {
  // Use the system malloc for Python objects so ASan sees every allocation.
  PyPreConfig pre;
  PyPreConfig_InitIsolatedConfig(&pre);
  pre.allocator = PYMEM_ALLOCATOR_MALLOC;
  if (PyStatus_Exception(Py_PreInitialize(&pre))) die("Py_PreInitialize failed");

  PyConfig cfg;
  PyConfig_InitIsolatedConfig(&cfg);   // no env vars, no user site, no signal handlers
  cfg.write_bytecode = 0;              // the image is read-only under Mayhem
  cfg.site_import = 1;                 // Debian's site.py adds dist-packages (numpy)
  PyStatus st = Py_InitializeFromConfig(&cfg);
  PyConfig_Clear(&cfg);
  if (PyStatus_Exception(st)) die("Py_InitializeFromConfig failed");

  PyObject* path = PySys_GetObject("path");  // borrowed
  if (!path) die("no sys.path");
  PyObject* p1 = PyUnicode_FromString(FUZZ_PKG_DIR);
  PyObject* p2 = PyUnicode_FromString(FUZZ_SCRIPT_DIR);
  if (!p1 || !p2 || PyList_Insert(path, 0, p2) || PyList_Insert(path, 0, p1)) die("sys.path");
  Py_DECREF(p1);
  Py_DECREF(p2);

  PyObject* mod = PyImport_ImportModule(FUZZ_MODULE);
  if (!mod) die("cannot import driver module " FUZZ_MODULE);
  g_fuzz = PyObject_GetAttrString(mod, "fuzz");
  Py_DECREF(mod);
  if (!g_fuzz || !PyCallable_Check(g_fuzz)) die("driver has no fuzz()");
  return 0;
}

extern "C" int LLVMFuzzerTestOneInput(const uint8_t* data, size_t size) {
  PyObject* arg = PyBytes_FromStringAndSize(reinterpret_cast<const char*>(data),
                                            static_cast<Py_ssize_t>(size));
  if (!arg) die("PyBytes_FromStringAndSize");
  PyObject* res = PyObject_CallOneArg(g_fuzz, arg);
  Py_DECREF(arg);
  if (!res) die("uncaught Python exception from the fuzz driver");
  Py_DECREF(res);
  return 0;
}
