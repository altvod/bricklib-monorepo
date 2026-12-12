# Migration log

- Imported the complete history through ffc3b45 into main.
- Registered projects/at-sets at e7bf5b0. Verified all 502 ignored models against the local originals.
- Baseline verification started in this checkout.
- Baseline ran 800 tests. One operation test raced temporary directory cleanup. Wait for completion before removing the directory.
- Extracted Python packages and moved examples. First workspace run passed 799 tests, with the remaining test still looking for the old CLI manifest. Corrected its path.
- Extracted HTTP routes and launched brickserver separately. Shared scheduler supports native processes and HTTP leases. Python and Studio dependency checks passed.
- Native PNG and container preview, DOCX and MP4 passed. EGL lost its display during export, so headless workers use OSMesa. The smoke copy uses 180p at 2 fps.
- Studio uses typed API and icon helpers with JS editor modules. Chrome opened the sample brick and switched all five panels. Selected 8764 to coexist with another service on 5173.
- Both projects validated. The at-sets window-floor-connector-demo manual executed 16 steps. All 802 Python tests passed after extracting the adapters.
