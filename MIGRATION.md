# Migration log

- Imported the complete history through ffc3b45 into main.
- Registered projects/at-sets at e7bf5b0. Verified all 502 ignored models against the local originals.
- Baseline verification started in this checkout.
- Baseline ran 800 tests. One operation test raced temporary directory cleanup. Wait for completion before removing the directory.
- Extracted Python packages and moved examples. First workspace run passed 799 tests, with the remaining test still looking for the old CLI manifest. Corrected its path.
