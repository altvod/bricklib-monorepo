# Worker protocol

The private listener uses JSON POST requests on port 8766 inside Compose.
The public Studio proxy exposes only the application API. Run the workers on
a trusted network. Leases and operations live in server memory.

| Path | Request and response |
| --- | --- |
| `/claim` | Send `pool`, `worker` and `pid`. Receive an empty object or `lease` and `task`. |
| `/heartbeat` | Send the lease every second. Stop when `cancel` is true. |
| `/progress` | Send the lease and a progress record with stage ID, label and optional counts. |
| `/finish` | Send the lease and a result with `kind` and `data`. Expired attempts cannot publish a result. |

[TaskSpec](../../src/python/libs/execution/src/bricklib_execution/model.py)
carries a unique task ID, type, optional label, payload, required capabilities,
timeout and retry overrides. Use JSON values and absolute shared paths. A task
can only run in a pool covering all required capabilities. The [task catalogue](../../src/python/libs/tasks/src/bricklib_tasks/worker_task_types.py)
defines current names and routing. A worker runs one task at a time.

`TaskSucceeded` returns a payload. `TaskFailed` carries a message and optional
detail. `TaskDeferred` supplies children and a resume task. Collect child results
in submission order, then resume with `child_results`. This frees the encoder
while frame ranges render. Unclaimed attempts expire after 90 seconds without contact from a compatible pool. A claimed
attempt expires after 30 seconds without contact. The scheduler retries according
to policy. Restarting the server loses outstanding work.
