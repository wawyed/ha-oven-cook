# Installation

You need Home Assistant 2026.10 or newer and a power sensor (W or kW) that measures the oven alone.

## Marketplace

1. Open Marketplace, add `https://github.com/wawyed/ha-oven-cook` as a custom repository of type **Integration**.
2. Download **Oven Cook** and restart Home Assistant.
3. Go to **Settings > Devices & services > Add integration** and pick **Oven Cook**.

## Manual

Copy `custom_components/oven_cook` from a release into your `config/custom_components` folder and restart.

## The card

The integration loads the card itself, so there is no dashboard resource to add. Edit a dashboard, choose
**Add card** and pick **Oven cook card**. If it is not listed yet, reload the browser page.

## More than one oven

Add the integration once per oven, each with its own name and power sensor.

## Removing

Delete the entry under **Settings > Devices & services**. Its stored cook and preheat times go with it.
