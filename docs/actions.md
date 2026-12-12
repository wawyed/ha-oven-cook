# Actions

Each targets one oven (its **State** sensor, or its device). Called in the wrong state, an action does nothing.

| Action                   | Does                                                | Works when                   |
| ------------------------ | --------------------------------------------------- | ---------------------------- |
| `oven_cook.set_plan`     | Plans a cook. Field `plan`.                         | idle, planned                |
| `oven_cook.start`        | Starts the first stage. Optional field `plan`.      | planned, or idle with a plan |
| `oven_cook.continue`     | Starts the next stage.                              | turn the food                |
| `oven_cook.finish_stage` | Ends the running stage now. Optional field `stage`. | cooking                      |
| `oven_cook.extend`       | Adds `minutes` (default 5, up to 60).               | cooking, done                |
| `oven_cook.clear`        | Cancels the plan or cook.                           | any                          |
| `oven_cook.dismiss`      | Dismisses a finished cook.                          | done                         |

A `plan` is minutes per stage joined with plus, such as `10+15+5`: one to five stages of 5 to 180 minutes.

A plan nobody starts is dropped after 3 hours. A finished cook clears when the oven has been off for 5 minutes.
