# Oven Cook

Plan, run and watch an oven cook in Home Assistant, using nothing but the oven's power draw.

![The card preheating, cooking stage 2 of 3, and waiting for the food to be turned](https://raw.githubusercontent.com/wawyed/ha-oven-cook/main/docs/images/card.png)

- **Phase from power.** Heating, preheated or off, worked out from a power sensor. No oven connection needed.
- **Staged cooks.** One time, or stages such as 10 minutes, turn the food, 10 minutes. A stage never starts by
  itself: after "Turn the food" it waits for **Continue**.
- **Phone notifications** with buttons: a live preheating timer, preheated (**Dinner in**), a live countdown (**Continue** or **Finish**), turn the food
  (**Continue**) and dinner's ready (**+5 min**).
- **Last cook.** With the oven off, the card shows when it was, its plan, how long it took and the electricity
  used. **Cook again** sets the same plan; nothing starts by itself.
- **The cook lives in Home Assistant.** Closing the dashboard or restarting does not lose it.
- **One install.** The integration brings its card; there are no helpers, scripts or automations to add.

> [!IMPORTANT]
> The oven's phase is guessed from how much power it draws.
> Don't rely on this to tell you the oven is off or that food is cooked. It is not a safety device.

Phone notifications are made for the Android companion app. On iPhone they arrive as plain messages with
buttons, without the live countdown; iPhone is untested.

## You need

- Home Assistant 2026.10 or newer.
- A power sensor on the oven alone, in W or kW, such as a smart plug or a clamp on its circuit.
- Optionally, the Home Assistant companion app for notifications.

<!-- ha-marketplace:exclude-start -->

## Install

1. In Marketplace, add `wawyed/ha-oven-cook` as a custom repository of type **Integration**, and download it.
2. Restart Home Assistant.
3. **Settings > Devices & services > Add integration > Oven Cook**, and pick the power sensor.
4. Edit a dashboard, **Add card**, **Oven cook card**.

<!-- ha-marketplace:exclude-end -->

## Documentation

[wawyed.github.io/ha-oven-cook](https://wawyed.github.io/ha-oven-cook/): installation, configuration,
notifications, actions and examples.

## Licence

MIT
