# Configuration

## The integration

Set when you add it; change later with **Configure** on the integration.

| Field                                | Default  | What it does                                                    |
| ------------------------------------ | -------- | --------------------------------------------------------------- |
| Name                                 | `Oven`   | Names the device and the notifications.                         |
| Power sensor                         | required | The oven's power, in W or kW.                                   |
| Phones to notify                     | none     | Companion app devices.                                          |
| Page a notification opens            | empty    | A dashboard path such as `/lovelace/oven`. Empty means no link. |
| Tell me when the oven is switched on | on       | The "Oven is on" message.                                       |
| Heating above                        | 1500 W   | An element is on at full power.                                 |
| Preheated below                      | 300 W    | The first reading under this after heating means preheated.     |
| Off below                            | 60 W     | The oven is off.                                                |

Off must be below preheated, and preheated below heating.

## How the phase is worked out

- **Preheating**: over "heating above" for 3 minutes.
- **Preheated**: the first reading under "preheated below" after that. Later thermostat cycles stay preheated.
- **Off**: any reading under "off below". Many ovens draw some tens of watts between thermostat cycles, so
  check yours and set "off below" between its idle draw and its switched-off draw.

The usual preheat time is the median of your last 14 preheats; the card counts down from it.

## The card

| Key               | Default       | What it does                                                 |
| ----------------- | ------------- | ------------------------------------------------------------ |
| `entity`          | the only oven | The oven's **State** sensor. Needed with more than one oven. |
| `history_minutes` | `90`          | Minutes shown in the graph, 10 to 360.                       |

```yaml
type: custom:oven-cook-card
```

```yaml
type: custom:oven-cook-card
entity: sensor.oven_state
history_minutes: 60
```
