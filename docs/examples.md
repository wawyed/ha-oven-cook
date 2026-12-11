# Examples

## A button that plans 20 minutes

```yaml
type: button
name: Pizza, 20 min
tap_action:
  action: perform-action
  perform_action: oven_cook.set_plan
  target:
    entity_id: sensor.oven_state
  data:
    plan: "20"
```

## Flash a light when dinner is ready

```yaml
triggers:
  - trigger: state
    entity_id: sensor.oven_state
    to: done
actions:
  - action: light.turn_on
    target:
      entity_id: light.kitchen
    data:
      flash: long
```
