/* A python3 executable built by mayhem/build.sh (build/dt-python): mayhem/test.sh runs
 * upstream's pytest suite through it, so the test runner is part of the project build. */
#include <Python.h>
int main(int argc, char** argv) { return Py_BytesMain(argc, argv); }
