# Migration and rollback

Do not replace working charging policy or wholesale freshness checks during tariff
testing. This integration never changes EVSE states, inverter settings or automations.

1. Back up your existing November template and price templates, entity IDs and
   automations. Install ComEd Tariff alongside them using HACS or manual copy.
2. Choose the heating type, enter your ZIP code and confirm the suggested local area
   for automatic local-charge lookup. Optionally select an existing monthly-use sensor under Electricity use
   for automatic consumption-based tax changes; otherwise the first 2,000 kWh
   estimate applies. Leave wholesale price sensors optional initially.
3. Compare component diagnostics with the corresponding template coefficients.
   Check HPEA vs BES PEA, CFRA **total**, percent vs decimal, cents vs dollars and
   named billing-month applicability. Export diagnostics for your review record.
4. Validate one historical month and the current billing period before cutover.
   The offline tests cover October, November and December 2026. For the supplied
   November electric-heat tier-A estimate with explicit local taxes, both normal and legacy engines
   give **0.05332 USD/kWh**. December's same household/tier gives **0.03839 USD/kWh**
   using the researched November-filed ratebook. Confirm against the current
   official documents and your actual billing-period assignment, not this example alone.
5. After comparison, edit only the state expression in your existing
   `sensor.comed_variable_grid_adder` template to consume the new grid adder:

   ```yaml
   # Edit the existing template entity; retain its name, unique_id and entity ID.
   state: "{{ states('sensor.comed_tariff_grid_adder') }}"
   availability: "{{ is_number(states('sensor.comed_tariff_grid_adder')) }}"
   unit_of_measurement: USD/kWh
   ```

   Verify the new integration's actual HA-generated entity ID first. Preserve the
   existing unique ID and registry entry; do not create another entity with the
   same name. Never add a calendar-month expiration to the compatibility template,
   and never use `float(0)` as an availability fallback.
6. Leave `sensor.comed_actual_grid_price`, `sensor.comed_estimated_hourly_grid_price`
   and downstream references unchanged. Keep their 180-second wholesale freshness
   checks. Preserve `sensor.comed_fast_price`, `sensor.comed_electricity_price` and
   `sensor.comed_completed_hourly_price`. Completed-hour settlement remains separate.
7. Observe a failed tariff update and a month transition during a safe test period:
   the stale/update-failed diagnostics should change while the last valid adder
   remains numeric. Separately verify stale/missing wholesale still pauses your
   existing price-controlled charging behavior.

The existing Cost/Speed thresholds, Solar/Now branches and battery-reserve window
are downstream policy. They belong in your existing automations, not this integration.

## Rollback

Restore the saved state/availability expressions in the same existing grid-adder
template. Keep its entity ID and dependent price templates. Reload Template entities
or restart HA using the normal UI. Confirm the old calculation is numeric and its
expected wholesale freshness rules remain intact. Disable/remove ComEd Tariff only
after restoring the compatibility template. Restore a full HA backup if needed.
Historical coefficient rollback within the integration is described in
[configuration](configuration.md); never edit `.storage` by hand.
