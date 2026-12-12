# Notifications

Sent to every phone chosen in the setup.

| When                                          | Message                                        | Button                              |
| --------------------------------------------- | ---------------------------------------------- | ----------------------------------- |
| The oven is switched on (once per use)        | "Oven is on. Tap to set the timer."            | **Start now**, if a plan is waiting |
| Preheating (after 3 minutes of heating)       | A live timer: down to the estimate, else up    | **Start now**, if a plan is waiting |
| Preheated (once per use, on the alarm stream) | "Oven is preheated"                            | **Dinner in**, if a plan is waiting |
| Cooking                                       | A live countdown with the time it will be done | **Continue**, or **Finish**         |
| A stage ends                                  | "Turn the food", with the next stage's length  | **Continue**                        |
| The last stage ends                           | "Dinner's ready"                               | **+5 min**                          |

- After **Finish**, "Dinner's ready" arrives quietly, without the alarm stream.
- The preheating notification replaces "Oven is on". Past the estimate it counts up and says "Ready soon".
  It goes when the oven is preheated or switched off, when a cook starts, or after 45 minutes. Swiped away,
  it stays away until the next use.
- A swiped cook notification comes back quietly. "Dinner's ready" goes when the oven is switched off.
- A preheat with no thermostat cut-out within 45 minutes is not announced.

## Android

Uses the companion app's live updates, chronometer and the notification channels `Oven quiet` and the alarm
stream. Some phones need live updates allowed for the app (on Samsung, a developer option called "Live
notifications for all apps").

## iPhone

The same messages and buttons, without the live countdown and the channels. Untested.
