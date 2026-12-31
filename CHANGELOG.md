# Changelog

## 1.4.0

- **Set any number of minutes.** In **Custom…**, a tap on + or – changes a stage by 1 minute. Hold it to move in fives.
- A stage can now be as short as 1 minute (it was 5).
- Holding – no longer removes a stage. To remove one, tap – when it is at 1 minute.

## 1.3.2

- The same power sensor can no longer be added twice, which sent every notification double.
- Oven Cook is now in Marketplace: search for it, no custom repository needed.

## 1.3.1

- Listed under cooking appliances when browsing integrations.

## 1.3.0

- **Last cook on the card.** With the oven off, the card shows when the last cook was ready, its plan, how long it
  took and the electricity used.
- **Cook again** sets the same plan. Nothing starts by itself.
- The electricity is left out if the power sensor was unavailable, or Home Assistant or the integration restarted,
  while the cook was being measured.
- Only cooks finished after updating are recorded.

## 1.2.0

- **End a stage early** with **Continue**, or **Finish** on the last stage, from the card or the phone notification.
  Also available as the `oven_cook.finish_stage` action.
- **Preheating notification** on the phone, with a live timer.
- A double tap, or a tap on a button that has only just appeared, no longer ends a stage by accident.

## 1.1.0

- **Hover or drag over the graph** to see the time, power and phase at that point.

## 1.0.0

- First release: oven cook timer with stages, preheat detection from a power sensor, phone notifications and its own
  dashboard card.
