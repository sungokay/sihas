# Device-family ownership and similarity map

This directory contains device-family semantic owners.

This README is a **review aid**, not independent protocol evidence. Its purpose is to record where two or more device families have a bounded common compatibility contract
or a related surface worth reviewing so a change to one family triggers an explicit review of the related families.

Similarity does **not** require shared implementation. Short duplication is preferred when it keeps family ownership independent.

## Ownership rules

- One device family owns its own register semantics, state decoding, pure encoding and family command intent/policy.
- A small family may use one module. A family with several meaningful semantic files may use a sub-package.
- Family semantic modules should not import sibling family semantic modules.
- Upper routers/orchestrators such as `state.py`, HA platforms and command dispatch may know multiple families.
- Every functional family publishes a `DeviceDefinition` whose features hold all of its command policies. The static registry in
  `custom_components/sihas/families/` associates each type identifier with its preparation, runtime facts, Diagnostics interpretation and HA
  presentation; nothing under `devices/**` routes families. `commands.py` executes the published definition's policy and never branches on device type.
- Shared helpers are reserved for genuinely family-neutral primitives. A helper needing a concrete family/`device_type` branch is not family-neutral.
- When a relationship below changes, review the listed peers. A peer review may conclude **no change required**.
- When evidence diverges, update this table instead of forcing both families to keep identical code.

The ownership table below records the current implementation; no removed or superseded module retains a compatibility wrapper.

## Relationship classes

| Class | Meaning |
|---|---|
| Verified common contract | The listed semantic behavior is currently supported by evidence/tests for each listed family. Review peers when changing it. |
| Similar / cross-review | Implementations or layouts overlap, but differences already exist or full equivalence is not established. Keep family ownership separate. |
| Independent / no shared contract | The listed families are independent semantic owners with no shared protocol contract between them. Only the explicitly documented common-contract or cross-review rows in this table establish a relationship; a change to one independent family does not imply a corresponding change in another. |

## Current cross-family review relationships

| Families | Surface | Class | Review note |
|---|---|---|---|
| HCM, HVM | Bounded legacy packed-room decode and power/target edits | Verified common contract | Existing compatibility paths share R52-based words, bit0 power, current/target masks, the nonzero-R59 scale fallback, at most seven rooms (R52..R58; a larger count fails decoding) and the six-bit target bound (code 0..63, rejected before any write). This records code/regression evidence, not physical qualification of every model. Each has its own short implementation. |
| HCM, HVM | Whole summary/profile/detail interpretation | Similar / cross-review | Room counts use R18 versus R21. Strict HVM observation accepts only R59=0/1 and is consumed by read-only Diagnostics, separate from legacy fallback. The coordinator's HVM decoder publishes this same observation with its climate-limit and control qualification; HVM climate min/max and HVM controls consume it directly. It does not establish HCM detail semantics or summary/detail equivalence. |
| HCM, HVM, HQM | Packed multi-room summary concepts | Similar / cross-review | HQM uses R23-based words (seven rooms, R23..R29), R16 count, fixed 0.5 scale and separate standalone behavior; it applies the same seven-room and six-bit target bounds. Shared masks do not make the complete layout/units equivalent. Keep local records/bit helpers and review the affected surface in each family. |
| STM, SBM, SQM | Current per-channel switch compatibility path | Verified common contract | Existing routing and regressions use config as channel count, raw==1 state and channel-index register with 0/1 command. Three local implementations preserve that bounded contract; it does not qualify additional physical states/models. |
| AQM, PMM | Environmental measurement vs. power metering | Independent / no shared contract | Environmental measurements/metadata and power metering use independent registers, units and state; no semantic equivalence should be inferred between them. |
| CCM, GCM, RBM, STM, SBM, SQM, SDM | Outlet / gas valve / cover / switch / dimmer command semantics | Independent / no shared contract | Outlet, gas valve, cover, switch and dimmer semantics differ across these families. Only the explicit STM/SBM/SQM row above establishes a common current contract; the others remain fully independent. |
| ACM, BCM, HCM, HVM, HQM, TCM | Off-step climate target quantization policy | Similar / cross-review (policy only) | Each writer rounds an off-step request to the nearest step of its own grid, an exact midpoint selecting the higher temperature, through a short local Decimal helper. Grids and encodings stay family-owned: ACM/BCM 1.0 C; HCM/HVM the R59-selected 1.0 or 0.5 C room step; HQM rooms 0.5 C; HQM standalone and TCM 0.1 C. On-step values encode exactly. Review the other copies when this policy changes; it establishes no shared register semantics. |
| HCM, HVM, HQM | Heating semantics beyond the documented room/summary rows | Independent / no shared contract | Only the explicitly bounded common/cross-review rows above apply to these families; no further equivalence should be inferred beyond them. |
| HVM, BCM | Toggle/setting control policy (enable-bit toggles, ordered limit ranges, setting selects/numbers) | Verified common contract (policy only) | Both families apply the shared rules of `controls.py` (`StoredToggle`, `NumberRange`, ordered limit ranges) and the shared HA control entities. Each family keeps its own register addresses, masks, options, ranges, qualification gate and stored-entry existence rule (HVM periodic banks: a valid 0/0 exists; HVM/BCM general slots and BCM interval: a non-enable bit is required); a policy change reviews both consumers. |
| AQM, BCM, HVM | Setting selects/numbers (`NumberRange`, shared HA control entities, select-then-write-then-refresh policy) | Similar / cross-review (policy only) | AQM settings use `NumberRange` and the shared `SihasControlNumber`/`SihasControlSelect` entities. Each family owns its definition policy and current-state selection. HVM refreshes only after successful command-list execution; BCM and AQM settings refresh on success or final mutation failure. BCM can retain ordered register writes or group a command list; AQM settings send singleton command lists. Registers, ranges, grouping and options remain family-owned; shared policy changes review all three consumers. |
| AQM, BCM, HVM | `DeviceDefinition` infrastructure | Similar / cross-review (architecture only) | Shared definition/execution contracts and the `Feature.read_supported` / `can_write` support vocabulary require all three consumers, the HA projections and command admission to be reviewed when infrastructure changes. `can_write` means an attached command policy, not physical acceptance. The AQM feature map lists its command policies; its seven measurements do not depend on it. HVM enumerates its 21 extension commands while legacy room commands stay separate. Their register semantics, identity and qualification remain independent; a family-specific change alone does not require the other to change. |
| AQM, BCM, HVM | Setup preparation (`prepare`) | Similar / cross-review (architecture only) | Each family interprets its configured facts once per loaded runtime; the result is bound into its decoder/definitions and reused by its Diagnostics projection. BCM and HVM keep separate firmware-text parsers and separate schedule-layout decisions; AQM records firmware text as metadata only. A change to the preparation contract reviews all three; a family's version or eligibility rule changes only in that family. |

## Current family ownership

Paths are relative to this directory. Packages contain multiple meaningful semantic owners, and their `__init__.py` files are docstring-only namespaces.

| Family | Canonical current owner |
|---|---|
| ACM | acm.py |
| AQM | aqm/: state.py, metadata.py, actions.py, controls.py (setting command selection and policies), link_toggle.py (toggle-only link transaction), definition.py, link.py, settings.py, trend.py, version.py, diagnostics.py |
| BCM | bcm/: state.py (published projection), definition.py (setup preparation and controller-gated composition), controls.py (command selection and policies), settings.py, schedule.py, diagnostics.py (capture-time interpretation), metadata.py (device-information display from decoded identity) |
| CCM | ccm.py |
| GCM | gcm.py (read-only state; close is the only command) |
| RBM | rbm.py |
| STM | stm.py with local switch callables |
| SBM | sbm.py with local switch callables |
| SQM | sqm.py with local switch callables |
| SDM | sdm.py |
| PMM | pmm.py |
| HCM | hcm.py with local RoomState/packed helpers |
| HQM | hqm.py with local RoomState/packed helpers |
| HVM | hvm/: summary.py (legacy room summary), definition.py (setup preparation and extension command composition), observation.py (strict/pure decode, published observation, single-room climate-limit and control-context policy), controls.py (bounded command selection and success-only refresh policy), schedule.py (pure codecs), diagnostics.py (capture-time interpretation) |
| TCM | tcm.py |
| RCM | Identifier-only; no active semantic owner |

`state.py` owns only the neutral `DeviceSnapshot` and `DeviceBinding` contracts (definition resolver, the family-owned prepared record and an
optional device-information display callable); each family's registration in `families/` builds its binding and the family owns its state type. `metadata.py` is the neutral display contract (`DeviceMetadata`); a family without a
display callable uses the common defaults, and display values never feed decoding, capability or command decisions.
Firmware text is interpreted only inside a family's own `prepare`; the runtime retains the binding for polling, commands and Diagnostics. `definition.py` is neutral definition/execution infrastructure (`DeviceDefinition`, `Feature`, `CommandExecution`) shared by every
functional family (`register_writes` and `fixed` cover simple register-write families); `numeric.py` retains the three neutral arithmetic primitives; `controls.py` holds the
cross-family control policy primitives (exact tenths, public number ranges, the ordered limit-range policy, weekday names and the stored
enable-bit toggle) whose register locations and values each family supplies. Neither infrastructure use nor numeric or policy reuse implies
family-semantic equivalence. Runtime execution, commands and HA platforms retain their existing upper responsibilities. No
family module imports another family's semantic module.

## Command ownership

Family-specific command sequencing, value selection and per-family command routing are owned by the family module, not by the shared
runtime. `commands.py` (the ConfigEntry's command transaction owner) is limited to transaction admission/serialization, quiesce/resume/shutdown
lifecycle, cancellation-safe I/O draining, invoking the physical writes/waits a family policy requests, coordinator refresh, and generic execution
of whichever device-owned policy the published definition selects. For example: ACM/TCM own their own mode/power sequencing, and
every ACM write is followed by a settle wait inside its transaction because each one sends an infrared command; CCM owns its
single-attempt/failure-propagation policy; SDM owns its on-command-versus-explicit-level selection; HCM/HVM/HQM own their own `room_<n>_*` room
intent; STM/SBM/SQM own their own `channel_<n>` switch intent. Simple single-register commands use `definition.register_writes`.
HVM extension HA projections submit feature keys and semantic values through `async_execute`; the published definition selects a family policy.
HVM owns schedule-pair grouping and companion preservation, requests `multi_control`, and refreshes only on success.
Room power/target are `room_<n>_power` / `room_<n>_target` features: one packed-summary register write (`summary`), then one refresh.
BCM controls are definition feature policies (`bcm/controls.py`): each selects intents from the transaction-start publication.
The definition selects ordered register writes for power/targets/program/preset/hot-water level or the manufacturer command-list operation for extensions.
BCM and AQM settings stop on final mutation failure and request refresh on success or failure before propagating it.
These reconciliation differences remain family-owned. `write` and `multi_control` identify semantic operations; client/protocol owns their
current FC06/FC25 wire realization. No effect is inferred from pair count and no effect falls back to another.
The AQM link toggle (`aqm/link_toggle.py`) additionally uses the neutral `read` effect, an unpublished fresh register read inside
the already-held transaction, to verify its selector and paired enable bits; the runtime knows no link register or rule meaning.

## Diagnostics ownership

HVM, BCM and AQM Diagnostics reuse common collection/export/lifecycle. Each family owns only its own capture-time projection, which consumes
that family's prepared record from the loaded runtime and interprets the fresh capture on its own (for BCM, including the capture's controller
identity); no family imports a sibling family's diagnostics helpers. AQM owns the explicit R55-R57 linked-MAC range and decoded aliases
applied by the common export path. Their similar JSON shape establishes no shared register or schedule semantics between families.

## HA climate/heating platform routing

`climate.py::async_setup_entry()` adds the climate entities that the family registration builds from the current publication. After each later
publication it adds the ones that are new, such as an added room. A room entity (HCM, HVM, HQM) or HQM standalone thermostat that the device no
longer reports becomes unavailable and recovers under the same identity when it is reported again. HCM owns
`Hcm300`/`HcmVirtualThermostat`; HVM owns `Hvm300`/`HvmVirtualThermostat`; HQM owns `Hqm300`/`HqmVirtualThermostat`/`HqmStandaloneThermostat`.
Virtual thermostat classes directly inherit the family-neutral HA projection boundary and `ClimateEntity`, never a sibling-family thermostat.
Entity groups do not select sibling families; short local projection copies preserve each family's own state, identity, services and packet
contracts. A value-identical `ROOM_SUPPORTED_FEATURES` constant is neutral HA metadata, not a semantic owner. HVM's single-room dynamic/fallback
climate bounds are derived from the same normal coordinator snapshot as its other state; platform routing does not change semantic packages or
commands. The bounded similarity rows above are cross-review information; they do not require shared implementation or moving HA entities into
device packages.

## Change-review procedure

When changing a family semantic module:

1. Identify the changed semantic surface.
2. Check this README for related families.
3. Review the peer family's evidence/tests for that surface.
4. Either:
   - make the corresponding peer change because the verified contract is still shared;
   - make no peer code change and record that the contracts remain different; or
   - update this README because the relationship has converged/diverged.
5. Do not introduce a shared family helper solely to keep two short implementations synchronized.

The README should evolve with evidence. It should never be used to promote a merely similar implementation into a qualified protocol contract.
