# Authoritative tariff sources and interpretation

Research date: December 1, 2026. Primary ComEd ratebook text, table layouts and
public website JSON were inspected, along with the requested projects' source code.

## Discovery and publication

- [Official rates page](https://www.comed.com/current-rates-tariffs). The older
  `/MyAccount/MyBillUsage/Pages/CurrentRatesTariffs.aspx` path redirects here. The
  initial HTML is a JavaScript shell without tariff links.
- [Public website configuration](https://www.comed.com/api/GetConfig) identifies
  `contentApiBaseUrl=https://eudapi.comed.com/content-api`, product `other`, environment `live`.
- [Public rates-page JSON](https://eudapi.comed.com/content-api/api/content/products/other/pages?url=%2Fcurrent-rates-tariffs&environment=live)
  provides document links without credentials or API keys. It is structured
  **discovery**, not machine-readable tariff coefficients.
- [Current downloaded ratebook](https://www.comed.com/cdn/assets/v3/assets/blt3ebb3fed6084be2a/blt86ebee5fe6ed02f8/6b05f03c5a4d22f448a5ffd5/2026_Ratebook.pdf?branch=prod_alias)
  contains November filings with December factors.
- [October-filed ratebook for the legacy fixture](https://www.comed.com/cdn/assets/v3/assets/blt3ebb3fed6084be2a/blt86ebee5fe6ed02f8/6ad911e1630c34d7f475f5cd/2026_Ratebook.pdf).
- [ICC ComEd filings](https://icc.illinois.gov/emdb/ucdb/entity/U295/filing-list?ft=3&year=2026)
  and [filing search](https://icc.illinois.gov/chief-clerk-office/filings/list) publish
  stamped tariff pages and filing/effective dates. ERM #26-058, filed April 16 and
  effective April 17, covers **May 2026 billing-period** HPEA; ERM #26-059, filed
  April 17 and effective April 18, covers CFRA. These independently corroborate the
  distinction between legal filing dates and named billing-month applicability.

CDN URLs contain both asset identity and a revision-dependent path segment. A
previously copied URL is not a verified stable latest-revision endpoint. Public
CMS discovery is undocumented and may change; source failure then preserves LKG.

Individual documents exist, including:

- [Cumulative 2026 HPEA/PEA record](https://www.comed.com/cdn/assets/v3/assets/blt3ebb3fed6084be2a/bltd0031ae7271bf238/6ae0f7cb8ea45760cd279082/2026_PEA_record_for_rate_book.pdf?branch=prod_alias).
  Separate PEA and HPEA cents/kWh columns; never substitute fixed-price BES PEA.
- [BESH PJM services, sheet 5](https://www.comed.com/cdn/assets/v3/assets/blt3ebb3fed6084be2a/blte3de1d3252ac6246/6ae0fb30649b08333f6f4753/44_PJM_Services_Charge_-_Info_Sheet_5.pdf?branch=prod_alias).
- [Procurement, sheet 6](https://www.comed.com/cdn/assets/v3/assets/blt3ebb3fed6084be2a/blt28a4291d0948ecad/6ae0fbb7c50899b55a0fbcb8/45_Misc_Procurement_Components_Charge_-_Info_Sheet_6.pdf?branch=prod_alias).
- [CFRA sheet 36.1 linked by the public index](https://www.comed.com/cdn/assets/v3/assets/blt3ebb3fed6084be2a/bltad9c638b99bc5016/6ae230fc1a0041391ff26333/Info_Sheet_36.1_-_10-19-2026_-_Final.pdf?branch=prod_alias).

The individual carbon-free link was still October-filed while the **full ratebook
already contained November's December reconciliation**. Several distribution sheets
also lack standalone links in that page. This release therefore discovers and
conditionally downloads the full ratebook. Individual-sheet optimization needs a
complete revision-aware inventory; it must not assume all linked sheets are current.

No supported public API for the complete residential BESH tariff was established.
Wholesale pricing has a separate API. These PDFs have text layers: no OCR is needed.
pypdf's pure-Python extraction worked for both researched revisions. pdfplumber
offers richer geometry at higher dependency cost; it was not needed for this layout.

## Components, units and cadence

Identifiers are **informational sheets** unless marked ordinary. Page indices are
not sheet IDs. Components have independent validity windows; long-lived rates do
not require monthly republication. Cents/kWh and percentages are divided by 100.

| Component | Source | Original units | Publication/applicability |
|---|---|---|---|
| HPEA | 7, BESH/PPO | cents/kWh | Monthly, named billing-period boxes |
| Transmission/PJM services | 5 | cents/kWh | Usually annual with revisions; present sheet Oct–Dec 2026 |
| Miscellaneous procurement | 6 | cents/kWh | Independently revised; Oct–Dec 2026 range |
| Environmental recovery | 8, ECR | cents/kWh | Multi-month windows, Aug–Dec 2026 rate |
| Delivery reconciliation DRAF | 9 | percent | Nov–Dec 2026 separately from Jan 2027 onward |
| Revenue balancing RBAF | 18 | percent | Service-class rows, multiple period columns |
| Residential uncollectible IDUFR | 20 | decimal factor | Sept 2026–May 2027 separately from June–Aug |
| Renewable portfolio | 36, REA | cents/kWh | June–May windows with possible revisions |
| Carbon free | 36.1, CFRA | cents/kWh | Monthly CFR + CFRMR; total verified; TBD is missing |
| Zero emission | 37, ZEA | cents/kWh | Residential row, June–Aug and Sept–May windows |
| Energy efficiency | 38, EEPP | cents/kWh | Residential calendar-year sections |
| Energy transition | 39, ETAC | cents/kWh | Jan–Dec applicability |
| DG rebate | 56 | cents/kWh residential | Calendar-year residential row; other classes may use demand units |
| Excess deferred income tax | 62, EDITA | decimal factor | Explicit month/beginning-month; not percent |
| Coal to solar/storage | 63, CTS | cents/kWh | Explicit multi-month ranges |
| Base distribution DFC, IEDT | 64.1, MRPP | USD/kWh | Service-class blocks, separate year columns |
| Delivery equations/definitions | 64.17/64.18 | formula | Independently filed; arithmetic source below |
| Total plan TPAF | 65 | percent | Jan–Oct and Nov–Dec 2026 windows |
| State excise | ordinary TAX 258 | cents/kWh | Ten consumption tiers; filed effective Nov 5, 2021 |
| Municipal tax | ordinary TAX 259–266 | cents/kWh | Automatic city lookup; explicit manual override optional |
| Franchise | ordinary FCA 249.1 and informational 10–17 | cents/kWh or percent | Automatic city lookup; annual percentage windows |

A sheet legally effective October 20 can prescribe the November billing-period
value. Activating that value October 20 would be premature. The integration uses
the current local calendar month's **billing-month label** as an operational estimate.
Actual meter-read cycles and billing-day prorations are not inferred. Validate
account-specific billing-period assignment during migration.

## November regression and current period

The October-filed ratebook confirms all supplied coefficients for the electric-heat
tier-A legacy example with explicitly configured municipal and franchise charges:

| Group | Verified values |
|---|---|
| Distribution | DFC $0.02712; IDUF 1.0217; DRAF 0.1391%; EDAF 0; TPAF 2.9432%; RBAF 6.1625%; DG $0.00062 |
| IEDT | $0.00124 × (IDUF + RBAF) |
| Supply | PJM $0.01075; procurement $0.00226; HPEA $0.01193 |
| Carbon free | (1.148)¢ + (1.355)¢ = (2.503)¢ = −$0.02503 |
| Other variable | ECR $0.00007; EE $0.00369; REA $0.00516; CTS $0.00008; ZEA $0.00069; ETAC $0.00084 |
| Consumption taxes | State $0.00330; configured municipal tax $0.00610; configured franchise $0.00130 |

Sheet 64.17 prescribes:

```
DFC adjusted = DFC × (IDUF + DRAF + EDAF + TPAF + RBAF) + DG rebate
IEDT adjusted = IEDT × (IDUF + RBAF)
```

Legacy intermediate rounding gives distribution 0.03084 and IEDT 0.00134 USD/kWh;
the final adder is **0.05332 USD/kWh**. Preserving intermediate Decimal precision
and rounding once yields the same final value. No coefficient discrepancy was
established for this example. It remains an explicit legacy compatibility test,
with a separate normal calculation that does not round intermediate components.

October 2026 HPEA is −2.296¢ and carbon-free total −0.115¢. The November filing
keeps November's rates and adds December HPEA **−2.346¢**, carbon-free **−0.457¢**.
These provide historical positive/negative HPEA, changing CFRA and revised-document
fixtures. December's electric-heat adder with explicit zero municipal/franchise
charges is **0.03099 USD/kWh**. The legacy example's local charges add 0.00740 USD/kWh. These examples
are not universal defaults. Original document hashes accompany offline excerpts.

Version 0.2.0 additionally looks up city charges directly. Ordinary TAX sheets
259–266 provide consumption-based municipal rates; ordinary FCA 249.1 provides
flat maintenance fees. Informational sheets 10–17 provide franchise percentages
with June–May windows. The equation on ordinary FCA sheet 251 was visually checked:
`FCA = FC% / 100 × (CC + SMSC + DFA + TA + IEDTA + R)`. For residential marginal
import, only variable distribution and IEDT enter this base; customer, meter and
fixed rental costs stay excluded. For Arlington Heights, the current source gives
0.628¢/kWh municipal tax and 3.738% franchise addition. The December electric-heat,
first-consumption-range adder is **0.03847 USD/kWh**, verified by live retrieval.

## Capacity, wholesale and remaining settlement questions

BESH ordinary sheets 33–34 apply monthly capacity charges to the customer's
capacity obligation rather than each incremental kWh. Peak-coincident usage can
affect a later capacity obligation. A universal flat kWh factor cannot represent
this customer-specific future effect. Capacity, customer, meter and fixed LID
charges are excluded and never allocated using invented average consumption.

Ordinary BESH sheet 34 applies base/incremental supply uncollectible and distribution
loss factors to LMP in its billed hourly energy charge. The optional existing-source
plus-adder sensors reproduce the requested operational model, **not full bill
settlement**. The core HA ComEd integration exposes cents/kWh wholesale feeds and
can include a user-defined offset. Select an unadjusted source to avoid counting
an existing offset twice. No unverified universal LMP multiplier is applied here.

Account-specific net-metering vintage, export credits, tax exemptions, charges outside
the published municipal tables and meter-cycle settlement require separate validation. Imported
energy, average billed cost and solar export compensation are distinct.
The researched BESH transmission/procurement structure expressly ends December
2026: 2027 restructuring may need new parsers. Missing 2027 components must retain
the stale last-known-good estimate, not create a guessed new rate.

## Related implementation and license review

No third-party code was copied. MIT covers this integration's own implementation.

- [cbetz/ratebook](https://github.com/cbetz/ratebook), main tree
  `d6acd29dafadcb51d5786ee7b6aa350dd2646780`: Apache-2.0 code, CC0 published data.
  Its deterministic Decimal engine is relevant conceptually, but its LLM extraction
  pipeline is unsuitable for this production requirement. The inspected ComEd JSON
  covers fixed-price BES single-family without heat, effective 2025, with no source
  documents or last verification in its provenance; it is not current BESH data.
- [cbetz/ratebook-homeassistant](https://github.com/cbetz/ratebook-homeassistant), main
  tree `b8d5adc3d94620898204e81756b2bebb3520dafe`: Apache-2.0. Loads local tariffs and
  recomputes time-of-use schedules through a coordinator; useful packaging patterns,
  no authoritative monthly ComEd retrieval to reuse.
- [PastaPastaPasta/comed-hourly-dashboard](https://github.com/PastaPastaPasta/comed-hourly-dashboard),
  branch `feat/comed-hourly-dashboard`, tree `dab9f24d21f67e68b29e3fe71579f3f261c62b2a`:
  TypeScript wholesale feed/dashboard code exists. API license metadata is null and
  the inspected tree has no LICENSE. Public visibility is not permission to copy;
  no code reused. Relevant as a reference for separating feed observations from tariffs.
- [HA core ComEd integration](https://github.com/home-assistant/core/tree/dev/homeassistant/components/comed_hourly_pricing):
  core Apache-2.0 code supplies five-minute/current-hour-average wholesale values
  in cents/kWh, without this tariff pipeline. Preserve it as the wholesale producer.
