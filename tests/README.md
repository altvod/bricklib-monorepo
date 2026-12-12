# Regression suite

Run `just test-python`. These tests cover individual domains and their integration
with the shared example. The suite also checks the built Studio bundle and starts
a local test listener. To run one module after building Studio, use
`just _run python -m unittest discover -s tests -p test_geometry.py` or invoke
the workspace Python interpreter directly. The package READMEs point to focused tests.
