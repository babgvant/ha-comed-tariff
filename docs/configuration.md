# Configuration

One integration entry serves one residential service configuration. Configure it
through the HA UI; options changes reload the integration. Domain `comed_tariff`.

| Option | Meaning |
|---|---|
| Service class | Single family with or without electric space heat; BESH supply only |
| Tax tier | 0–9 corresponds to A–J; use the tier of the **next** kWh in the named monthly billing period |
| Municipal/franchise arrays | Ten explicit USD/kWh rates, one per tier; zero means no charge, not missing data |
| Refresh hours | 1–168; default 24, with an additional local midnight check |
| Wholesale sensors | Optional current/estimated sources; units must be USD/kWh, $/kWh, ¢/kWh, c/kWh or cents/kWh |
| Ratebook URL | Optional HTTPS `www.comed.com` source; leave blank for public current-rate discovery |
| Overrides | JSON mapping coefficient keys to USD/kWh or decimal factors; active until removed |
| Initial fallback | Complete manual dataset, used only if no validated active snapshot exists |
| Material change | Absolute adder delta in USD/kWh; default 0.05 |
| Require approval | Disabled by default; quarantine otherwise valid material changes when enabled |

The state excise tax and municipal/franchise categories use the next kWh tier:

| Tier/index | Cumulative usage range (kWh) |
|---|---|
| A/0 | 0 to below 2,000 |
| B/1 | 2,000 to below 50,000 |
| C/2 | 50,000 to below 100,000 |
| D/3 | 100,000 to below 500,000 |
| E/4 | 500,000 to below 1,000,000 |
| F/5 | 1,000,000 to below 3,000,000 |
| G/6 | 3,000,000 to below 5,000,000 |
| H/7 | 5,000,000 to below 10,000,000 |
| I/8 | 10,000,000 to below 20,000,000 |
| J/9 | 20,000,000 and above |

Consumption-sensor-driven tier selection is not implemented. Select the applicable
tier in options. The price represents that tier, not an average across tier bands
or a prorated calculation for an increment crossing the boundary.

## Municipality examples

The legacy regression uses the following example municipal and franchise arrays,
normalized to USD/kWh. These are test inputs; configure your own local rates:

```json
{"municipal_rates": [0.00610,0.00400,0.00360,0.00350,0.00340,0.00320,0.00315,0.00310,0.00305,0.00300],
 "franchise_rates": [0.00130,0.00048,0.00045,0.00044,0.00043,0.00042,0.00040,0.00035,0.00009,0.00009]}
```

Paste each array in its respective UI field after confirming your municipality
and tariff. Other municipalities may charge a percentage of a different billing
base or impose exemptions. This release supports explicit consumption-based rates;
percentage-based municipal/franchise charges require a documented equivalent
marginal override and are not automatically inferred. No automatic municipality lookup.

## Manual overrides and initial fallback

Overrides replace only named coefficients, for example:

```json
{"hpea":"0.01193", "carbon_free":"-0.02503"}
```

Keys are `distribution_base`, `iedt_base`, `dg_rebate`, `transmission`, `procurement`,
`hpea`, `carbon_free`, `environmental`, `efficiency`, `renewable_portfolio`,
`coal_solar`, `zero_emission`, `energy_transition`, `state_tax`, `municipal_tax`,
`franchise`, and the factors `distribution_uncollectible`, `delivery_reconciliation`,
`deferred_tax`, `total_plan`, `revenue_balancing`. Factors use decimal format:
6.1625% is `0.061625`; IDUF is the full multiplier, e.g. `1.0217`.

Remove an override key to restore the official value on the next successful
refresh. An active last-known-good snapshot retains its original override flag
until replaced by a complete validated dataset. Reversal does not erase history.

Fallback must explicitly supply **all** coefficients. No missing field becomes zero.
This is the supplied November 2026 electric-heat example with explicit local taxes, not a current
rate default or automatic account-specific verification:

```json
{
  "period":"2026-11",
  "rates":{
    "distribution_base":"0.02712", "iedt_base":"0.00124",
    "distribution_uncollectible":"1.0217", "delivery_reconciliation":"0.001391",
    "deferred_tax":"0", "total_plan":"0.029432", "revenue_balancing":"0.061625",
    "dg_rebate":"0.00062", "transmission":"0.01075", "procurement":"0.00226",
    "hpea":"0.01193", "carbon_free":"-0.02503", "environmental":"0.00007",
    "efficiency":"0.00369", "renewable_portfolio":"0.00516", "coal_solar":"0.00008",
    "zero_emission":"0.00069", "energy_transition":"0.00084", "state_tax":"0.00330",
    "municipal_tax":"0.00610", "franchise":"0.00130"
  }
}
```

A future-only fallback is not used prematurely. Once a snapshot is active, editing
the fallback does not replace it; use explicit overrides or refresh. Diagnostics
identify manual values. If options change while offline, the prior snapshot and
its original service-class/tax attribution remain visible until a complete new
snapshot succeeds; inspect both configured and active classes in diagnostics.

## Approval and rollback

A large change is not evidence of an invalid rate. With approval disabled, every
complete structurally validated dataset is eligible regardless of delta. With
approval enabled, a current candidate exceeding the threshold is stored in
quarantine. Inspect it in diagnostics and press **Approve update** to activate.
An ambiguous/malformed extraction has no approvable candidate: correct the parser
or explicitly supply verified overrides. Approval expires when its billing period
is no longer current.

For rollback, export the desired historical snapshot's coefficient values from
diagnostics into overrides or restore an HA backup. Keep original source references
with your review notes. There is no automatic rollback button and no direct editing
of HA `.storage` files. Uninstall by removing the config entry and HACS files.
