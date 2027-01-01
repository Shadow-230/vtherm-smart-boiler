# Literature

The sources behind Smart Boiler's rules and behind the corrections of step I13
([plan](../development/plans/plan-i13-literature.md)), as references only: the files are not kept in
the repository. Each line says what the plugin takes from the source.

## The water temperature

The comfort correction is not offered in this version (the scope says why); the entries below that
name it stay as the sources of its design.

- Åström, K. J., Hägglund, T. (1995). *PID Controllers: Theory, Design, and Tuning*, 2nd ed. ISA.
  Selectors and splitting one output between two loops: the most demanding circuit sets the
  water.
- Skogestad, S. (2023). Advanced control using decomposition and simple elements. *Annual Reviews
  in Control* 56, 100903. [doi:10.1016/j.arcontrol.2023.100903](https://doi.org/10.1016/j.arcontrol.2023.100903).
  Valve-position and mid-ranging control, a slow outer loop 4 to 10 times slower than the inner
  one: the comfort correction's pace.
- Hägglund, T. (2021). A feedforward approach to mid-ranging control. *Control Engineering
  Practice* 108, 104713. A valve held about 90 % open in steady state: "fully open" from 95 %.
- Boegli, M., Stauffer, Y., Koch, N., Gorecki, T., Langou, R., Hutter, A. (2022). Smart
  thermostatic valves based heat generator control to cut heating bills. CLIMA 2022.
  [doi:10.34641/clima.2022.413](https://doi.org/10.34641/clima.2022.413). Valves steering the
  water to the lowest temperature that meets demand: the correction's negative side.
- Dahlblom, M., Nordquist, B., Jensen, L. (2018). *Energy and Buildings* 166, 23–34.
  [doi:10.1016/j.enbuild.2018.01.013](https://doi.org/10.1016/j.enbuild.2018.01.013). Feedback
  on the mean indoor deviation on top of the outdoor curve: more than one room.
- Olsson, Filipsson, Trüschel (2023, 2024). *Energies* 16, 6747 and 17, 261.
  [doi:10.3390/en16186747](https://doi.org/10.3390/en16186747),
  [doi:10.3390/en17010261](https://doi.org/10.3390/en17010261). Feedback on the supply
  temperature in 107 buildings.
- ASHRAE Guideline 36, *High-Performance Sequences of Operation for HVAC Systems*: the hot-water
  supply temperature reset by trim and respond.
- Olesen, B. W. (2007). New European standards for design, dimensioning and testing embedded
  radiant heating and cooling systems. Clima 2007. The water side of an underfloor circuit is
  nearly linear: its exponent is about 1.0.
- Gritzki, R. et al. (2021). Can we still trust in EN 442? *REHVA Journal*. The radiator output
  formula and its exponent 1.3.
- Siemens. *LMS14 boiler management unit*, user documentation. A minimum off time between
  heating starts, and the outdoor temperature filtered over 10–20 hours: the outdoor mean. The
  filter is the building's, one for every circuit (§6.23.20 "Building model", pp. 437–438): one
  outdoor mean for the house (I28.2).
- Kull, T. M., Simson, R., Thalfeldt, M., Kurnitski, J. (2017). Influence of time constants on
  low energy buildings' heating control. 11th Nordic Symposium on Building Physics, *Energy
  Procedia* 132, 75–80. [doi:10.1016/j.egypro.2017.09.640](https://doi.org/10.1016/j.egypro.2017.09.640).
  Time constants from 1.9 to 94 hours, varying with the emitter, the building and the method, for
  tuning room control. It does not deal with the outdoor input of a heating curve: since I28 the
  outdoor mean rests on the makers' building time constants and on Kull et al. (2020), below.
  *Read again for I28 online (abstract only).*
- Hart-Davis, D., Liu, L., Leach, M. (2024). To zone or not to zone when upgrading a wet heating
  system from gas to heat pump. *Sustainability* 16, 4710.
  [doi:10.3390/su16114710](https://doi.org/10.3390/su16114710). Weather compensation beside
  zoned rooms.
- Siemens. *RVL482 heating controller, installation instructions*, p. 50: the maximum rise of the
  flow setpoint, 1–600 K/h, off by default, "prevents cracking noise in piping". Danfoss (2021).
  *ECL Comfort 210/296/310, application A231/A331*, AQ000086469805en, p. 72: the reference ramped
  up after a setback, against load peaks, off by default. Weil-McLain (2023). *NURO boiler
  controller, advanced manual*, SVF-725-3000, p. 26: the setpoint change limit, off or
  0.1–2 °F/s, against the burner's firing rate overreacting. The ramp's reasons and its 1 K a
  minute; none of these three sets a domestic default. Siemens (2002). *QAA73.110 room unit for
  OpenTherm boilers*, pp. 16 and 49: the one default found, a limit on the rise of the flow
  setpoint that is on as delivered, 5 K a minute (settable from 0 to 15 K a minute, the rise
  only). Where the plugin lets the water rise at once for a circuit that starts to call, it
  stands near that default. The makers limit only the rise and give no reason a
  fall must be immediate: the plugin slows the fall too, its own choice from its simulation
  (1.27 times the boiler's own starts with the ramp both ways against 1.46 upward only, the
  comfort correction on, a daily swing at −5 °C; measured on 2026-11-30 with a 30-s hold on VT's
  "off", before I17.1; the 1.27 now stands only in a comment in
  `tests/sim/test_control_loop.py`, the 1.46 is no longer in that file; since I17.1's 2-min hold
  the same case measures 0 to 0.05, the test's bounds).
- ASHRAE Guideline 36, Addendum y (2021), §5.21.4.1: the supply reset in 5-minute steps, at most
  +7 °F (3.9 K) a step up — the ramp's 1 K a minute lies near it; the lowest supply 90 °F (32 °C)
  for condensing plants and 155 °F (68 °C) for non-condensing ones — why a standard boiler gets
  no default lowest water (its manual's value is asked) and the setting reaches 75 °C.
- Danfoss. *Underfloor heating handbook*, AG000086464394en. EN 1264's floor surface limits: 29 °C,
  35 °C at the edges, 33 °C in bathrooms. Uponor. *Technical information Siccus 14* (1118340) and
  *Sport facilities* (1066458): a floor's design supply, the 29 °C surface passed above a supply
  of about 54 °C, and a temperature limiter on the supply "as a rule". The texts of an unmixed
  floor: its limit, and a limiter the plugin is not. *Read online (search extracts).*
- Council Directive 92/42/EEC on efficiency requirements for new hot-water boilers fired with liquid
  or gaseous fuels, Article 2: a low-temperature boiler runs continuously at a supply of 35–40 °C,
  possibly condensing at times; a standard boiler, a low-temperature boiler and a condensing
  boiler are its three types. The technology the plugin asks, and the low-temperature boiler's
  lowest water, 40 °C. *Read online (search extract).*
- Vaillant. *VRC 470 installation instructions*: heating curve 0.2–4.0, factory 1.2; minimum flow
  15–90 °C, default 15 °C. A condensing boiler's lowest water, 20 °C, a little warmer. *Read
  online (search extract).*

## Burner cycling

- Bennett, G., Elwell, C., Oreszczyn, T. (2019). Space heating operation of combination boilers in
  the UK. *Building Services Engineering Research and Technology* 40(1), 75–92.
  [doi:10.1177/0143624418794552](https://doi.org/10.1177/0143624418794552). 221 boilers: half
  started more than 50 times a day; 70 % of the boilers averaged heating starts under 10 minutes.
  The boilers' own temperature sensors are stated at ±2 °C by their maker: the margin by which a
  return above the flow names flow and return swapped (I19.11).
- Bennett, G., Elwell, C. (2020). Effect of boiler oversizing on efficiency: a dynamic simulation
  study. *Building Services Engineering Research and Technology* 41(6), 709–726.
  [doi:10.1177/0143624420927352](https://doi.org/10.1177/0143624420927352). Oversizing and
  efficiency in UK houses: the diagnosis's wording.
- Department for Energy Security and Net Zero (2023). *Lab testing – boiler cycling*, Home Energy
  Model validation HEM-VAL-05.
  [GOV.UK](https://assets.publishing.service.gov.uk/media/65785a000467eb000d55f5ce/hem-val-05-lab-testing-boiler-cycling.pdf).
  Efficiency below the boiler's minimum output: the modulation cap.
- Department for Energy Security and Net Zero (2026). *Boiler methane emissions report*.
  [GOV.UK](https://www.gov.uk/government/publications/boiler-methane-emissions-research).
  Unburnt methane at each start: the cost of frequent starts.
- BRE for the Department for Business, Energy and Industrial Strategy (2017). *Evidence gathering –
  compensation and TPI heating controls*. The TPI cycle time for gas boilers.
- Boháč, J. (2019). *Dynamic behaviour of heating appliances in relation to control of their heat
  output*. Doctoral thesis, Czech Technical University in Prague. Bartusek, J. (2014). *Dynamics
  of heating surfaces and radiators including control valves*. Master's thesis, Brno University of
  Technology. How long radiators keep their heat through a short stop: the restart pause.
- Honeywell (2008). *DT90 digital room thermostat, datasheet*, EN0H-8578, p. 6: gas boilers 6
  cycles an hour with 1 minute minimum on and off, oil boilers 3 cycles an hour with 4 minutes.
  The VT cycle warned about — 10 minutes for gas, 20 for oil — and VT's minimal activation the
  user guide suggests, 60 and 240 seconds.
- The boilers' own restart locks, by default: Wolf CGB-2, parameter HG09, 7 minutes (1–30; manual,
  search extract); Bosch and Buderus, code 202 for heat requests less than 10 minutes apart
  (EMS-ESP's `tips-and-tricks.md`); Vaillant ecoTEC plus, d.02, 20 minutes (2–60; installation
  manual 0020238195_08, §10.1). Why a gas boiler's VT cycle is not shorter than 10 minutes.

## Monitoring and the building

- Madsen, H., Bacher, P. et al. (2016). *Thermal performance characterisation using time series
  data – statistical guidelines*. IEA EBC Annex 58. Daily samples with correlated residuals give
  ranges too narrow: the building's range.
- Bacher, P., Madsen, H. (2011). Identifying suitable models for the heat dynamics of buildings.
  *Energy and Buildings* 43, 1511–1522.
- Leiria, D. et al. (2024). From showers to heaters: evaluating the different factors that play a
  role in buildings' energy signature.
  [doi:10.2139/ssrn.4900485](https://doi.org/10.2139/ssrn.4900485). What an energy signature
  leaves out.
- Phillips, G., Wilson, G. (2024). Investigating changes in natural gas demand across Great Britain
  for domestic heating using daily data. *Energies* 17, 4884.
  [doi:10.3390/en17194884](https://doi.org/10.3390/en17194884). Gas per degree-day and its
  scatter.
- Smertinas, Nielsen, Van Hove, Bacher, Madsen (2025). A Bayesian energy signature of 2,788
  Danish homes (subject, not the title). arXiv:2503.22321, preprint. Weighing what is known about
  houses beforehand together with the days: the early heat loss and heating threshold (W34).
- Department for Energy Security and Net Zero (2026). *Smart Meter Enabled Thermal Efficiency
  Ratings (SMETER)*: strategic guide, case studies and evidence base.
  [GOV.UK](https://www.gov.uk/government/publications/smart-meter-enabled-thermal-efficiency-ratings-smeter-strategic-guide).
- Hanmer, C. et al. (2026). *Buildings & Cities* 7(1), 176–195.
  [doi:10.5334/bc.670](https://doi.org/10.5334/bc.670).
- IEA EBC Annex 71 (2021). *Building energy performance assessment based on in-situ
  measurements*. About ±15 % at best for a measured heat loss: the range's floor.
- Meng, Q., Mourshed, M., Wei, S. (2018). Change-point regression of a building's heating base
  temperature (subject, not the title). *IEEE Access*. The heating threshold found from the days.
- Manfren, Liao, Nastasi (2026). *Applied Energy* 404 (title not recorded). Analytical
  change-point regression of a building's energy use: three-parameter heating, three-parameter
  cooling and five-parameter models. With Meng et al. (2018), the heating threshold is found as
  the change point of the days' energy against the outdoor temperature
  (`core/building.py`). *Read for I13.4 online (abstract only, from a search summary); the full
  text not read.*
- Gondian, Thiery (2026). The uncertainty of daily energy signatures with autocorrelated errors
  (subject, not the title). arXiv:2607.25382, preprint. The comparison's ranges.
- Lomas, K. J. et al. (2018). *Renewable and Sustainable Energy Reviews*. The independent evidence
  of savings from heating controls is weak: no difference shown where the ranges overlap.

## The monitor's alarms

Read for the owner's decision of 2026-11-30, "we update according to the publications".

- Makers' installation manuals on the anti-cycling time, the pause a boiler keeps after a heating
  burn: 3 min by default on Bosch Heatronic, Buderus, Worcester Bosch Greenstar CDi, Baxi,
  Potterton and Navien NCB boilers; 5 min on Weishaupt WTC-GB; 7 min on Wolf CGB-2. *Read online
  (search extracts).* With 2-minute burns a boiler starts at most 60 ÷ (that time + 2) times an
  hour, 12 with 3 minutes: the frequent-starts alarm, and the optional anti-cycling time.
- Vaillant (2021). *ecoTEC plus VU ..6/6-5 OVZ (H-GB) installation and maintenance instructions*,
  0020238195_08. The anti-cycling time d.02, 2–60 min, 20 by default, shortened as the flow
  setpoint rises (§10.1, p. 29); flue gas of 77–86 °C at full power with 80/60 °C water, and flue
  gas minus return of 2–7 K at the lowest power against 13–30 K at the highest, with 50/30 °C water
  (technical data): the anti-cycling time, the flue-gas warning at 90 °C, and the fouling warning
  judged within one modulation band. The same manual, d.18 (p. 40): the pump's mode, 1 "Comfort"
  (the factory value) a pump that runs on without a break, 3 "Eco" an intermittent one; a start
  goes fan, pump, ignition (S.01 to S.03, p. 42). Weil-McLain (2023). *NURO boiler controller,
  advanced manual*, SVF-725-3000: after a stop by temperature the pump runs its post time (0–300 s),
  then the boiler stands by until its anti-cycle timer ends. Bosch ZBR 16-3 (manualslib.com,
  page 67): pump modes, one of them continuous. *Read online.* Whether the pump stands in a
  boiler's wait differs by maker and by setting, so only the pump's own signal can tell: the
  boiler's own pauses, with the pump's signal believed only once seen running on after a burn.
- GASTEC at CRE, AECOM, EA Technology for the Energy Saving Trust (2010). *In-situ monitoring of
  efficiencies of condensing boilers – TPI control project extension*, GaC3700. The hour in 3 or 6
  TPI periods (p. 6): the starts warning's 6 an hour; a room thermostat's dead band of 0.5–1 °C
  (pp. 7–8): a room counts as short from 0.5 K.
- Seifert, J., Knorr, M., Zirngibl, J. (2015). The new EN 15316-2 – a standard for calculating the
  additional energy use of emission systems. *REHVA Journal* 05/2015, 45–48, Table 1. Rooms swing
  0.9–1.8 K under their controllers: a room counts as short from 0.5 K.
- Resideo and Honeywell radiator-thermostat data sheets: EN 215 lets a thermostatic valve's
  hysteresis reach 1 K. *Read online (search extracts).* A room counts as short from 0.5 K.
- GASTEC at CRE for the Energy Saving Trust (2009). *In-situ monitoring of efficiencies of
  condensing boilers and use of secondary heating*, GaC3563. A 60-second burn loses about 4 % to
  the purge (Table 3, p. 18); a combination boiler fires for seconds at a short tap (p. 17):
  hot-water burns are left out of unstable ignition.
- Makers' manuals and fault lists on ignition tries: a lockout after 5 failed ignitions on Ideal
  Logic+ and Vogue, Worcester C1, Baxi Heat 616 and Remeha Calenta boilers. *Read online (search
  extracts).* Remeha (2021). *Servicehandleiding Tzerra Ace*, 7680249 v.05: counters of failed
  starts and flame losses, a lockout after 5 flame losses. A lockout's tries: the counters' alarm,
  and the optional ignition tries.
- Technical Safety BC (2021). *Incident summary II-1271688-2021*. Boilers approved to ANSI Z21.13
  try 3 times, then lock out for an hour; a boiler logged 4 lockouts for failed ignition in 7
  weeks before a delayed ignition blew its flue apart: the counters' alarm at 3 rises a day, and
  the warning for rises on 2 days of 7.
- U.S. Department of Energy (2012). *Steam Tip Sheet #7: Clean boiler waterside heat transfer
  surfaces*, DOE/GO-102012-3597. Trend the flue gas at a constant firing rate; deposits raise it,
  about 1 % of efficiency per 40 °F (22 K): the fouling warning judged at like power.
- Poujoulat's notice on plastic flues, class T120 (EN 14471), and Wolf's installation manual, whose
  flue limiter trips at 110 °C. *Read online (search extracts).* The flue-gas alarm at 100 °C.
- World Health Organization (2018). *WHO Housing and health guidelines*, chapter 4 (NCBI Bookshelf
  NBK535294). Indoors at least 18 °C in the cold season, a strong recommendation; warmer for the
  old and the ill. *Read online (search extract).* The wall-thermostat warning below 18 °C.
- ASHRAE Guideline 36, Addendum y (2021), §5.21.11: a fault condition must persist for its alarm
  delay, 30 min by default, before an alarm, "to suppress false alarms"; the defaults lean towards
  fewer false alarms. One cause per long burn: another replaces it once found for 30 min without
  a break.
- Siemens (2021). *Alarm management* white paper on ISA-18.2, p. 8: a chattering alarm goes back
  and forth in a short time; an off-delay, its timer starting again when the alarm returns,
  turns it into one. *Read online.* The hold on the long burn's cause is such an off-delay.
- Siegenthaler, J. *Modern Hydronic Heating*, and his column in *PM Engineer*, October 2019
  ([pmmag.com](https://www.pmmag.com/ext/resources/PM/2019/October/014-020-1019-Siggy.pdf));
  the trade press on the point of no pressure change
  ([heatinghelp.com](https://heatinghelp.com/systems-help-center/the-point-of-no-pressure-change/),
  [Contractor](https://www.contractormag.com/management/article/20881400/what-is-the-point-of-no-pressure-change-and-why-should-you-care)).
  Where the expansion tank joins the circuit the pressure does not change when the pump starts;
  on the pump's outlet side it rises by about the pump's head — 4 m, about 0.4 bar —, near its
  inlet it can fall. *Read online (search extracts).* The pressure trend compares moments with the
  pump running and standing apart, whichever way the boiler's sensor moves (I31.10).
- EN 12828, *Heating systems in buildings — design for water-based heating systems*, its
  expansion vessel annex, with CIBSE Journal's comparison with BS 7074
  ([cibsejournal.com](https://www.cibsejournal.com/technical/beware-double-standards-pressurisation-design-and-expansion-vessel-sizing/)),
  and Siegenthaler's tank sizing from Boyle's law
  ([pmmag.com](https://www.pmmag.com/articles/106103-john-siegenthaler-why-geothermal-earth-loops-need-expansion-tanks)).
  How much the pressure rises with the water depends on the system's volume and its vessel: no
  fixed bar per kelvin. *Read online (search extracts).* The slope is fitted from each
  installation's own readings.
- Worcester Bosch. *How often should I need to top up the pressure in the heating system?* (FAQ,
  [worcester-bosch.co.uk](https://www.worcester-bosch.co.uk/support/troubleshooting/faqs/home-heating-faqs/how-often-should-i-need-to-top-up-the-pressure-in-the-heating-system));
  Ageas. *Everything about boiler pressure*. 1–1.5 bar cold; a top-up once or twice a year is
  normal; a rise of more than 1 bar when hot means the vessel needs its charge. *Read online
  (search extracts).* A drop of more than 0.2 bar in days is far beyond normal loss; a healthy
  system rises by about 0.02 bar/K at most, so the slope's 0.05 bar/K limit only rejects a fit
  that makes no sense.
- Patents on leak detection in closed hydronic loops: US 10677674, US 11293170, US 12000600
  (early detection of fluid loss) and US 12590711 (make-up water monitored for leaks). The
  pressure's time series looked at about once a day to estimate the leak rate; a pint lost can
  take a home system below its minimum pressure. *Read online (search extracts).* A fast leak is
  for the "add water" alarm; the trend is for slow ones, where a day or two of delay matters little.
- Tartakovsky, A., Nikiforov, I., Basseville, M. (2014). *Sequential Analysis: Hypothesis Testing
  and Changepoint Detection*. CRC Press; after Basseville, M., Nikiforov, I. (1993). *Detection of
  Abrupt Changes: Theory and Application*. Prentice Hall. A longer window or a higher threshold
  gives fewer false alarms and a later detection. *Read online (search extracts).* The pressure
  trend's recent window growing to 72 h with at least 15 samples: on a real boiler's history 10
  samples warned falsely for 45 hours (I31.10).
- ISA-18.2, *Management of Alarm Systems for the Process Industries*: an alarm "suppressed by
  design", among them one not meaningful in an operating state (state-based alarming) — a state of
  its own, not a normal one; as the Siemens white paper above and ISA's *InTech* (January 2019,
  "Applying alarm management") describe it. Schein, J., Bushby, S. T., Castro, N. S., House, J. M.
  (2006). A rule-based fault detection method for air handling units. *Energy and Buildings*
  38(12), 1485–1492 (NIST's APAR), and ASHRAE Guideline 36's fault detection: the operating mode
  picks the fault rules evaluated. *Read online (search extracts).* The hysteresis drift "does not
  apply" where the burns end with the call, and the Status tab shows an alarm that does not apply
  apart from the clear ones, with why (I31.10).
- GASTEC at CRE (2009), *In-situ monitoring*, above, p. 79, and BRE (2017), above, p. 25: the boiler
  cycling on its own thermostat while the room thermostat calls — the pauses the hysteresis drift
  measures —, and less cycling with compensation: few of those pauses under control is expected
  (I31.10).

## The boiler diagnosis

The sources of the diagnosis's values — the control verdict's until I15.3 (the owner's
decision of 2026-11-30, "we update according to the publications"). Works listed above are named
by author and year.

- GASTEC at CRE for the Energy Saving Trust (2009). *In-situ monitoring of efficiencies of
  condensing boilers and use of secondary heating*, final report GaC3563. Table 3 (p. 18) and its
  model in Appendix B (p. 89): each start loses about 3.2 s of the boiler's full input (purge and
  light-up), against the burn and its 17 s of light-up — 1.5 % at 3 minutes, 4.1 % at 1 minute.
  The fuel lost to starts, and burns under 3 minutes shown apart.
- GASTEC at CRE, AECOM, EA Technology for the Energy Saving Trust (2010). *In-situ monitoring
  of efficiencies of condensing boilers – TPI control project extension*, GaC3700. TPI needs a
  burn of at least 10 minutes (p. 63): the 10-minute short burn.
- Liu, S. T. (2002). *Proposed revisions of part of the test procedures for furnaces and boilers
  in ASHRAE Standard 103-1993*, NISTIR 6913. National Institute of Standards and Technology. The
  US test models a boiler at 2 cycles an hour at most, 1.4 at the season's mean load, 9.7 minutes
  on (pp. 4, 7): "few starts" up to 1.5 an hour, "frequent" above 3, the 10-minute short burn.
- U.S. Department of Energy (1997). Test procedures for furnaces and boilers, final rule.
  *Federal Register* 62(91), p. 26150. Boilers average 1.3 on-cycles an hour: "few starts".
- Bennett, Elwell, Oreszczyn (2019), above. About 4 starts an hour with heating, the UK field's
  median, which the study calls a concern: "frequent starts" above 3.
- Bennett and Elwell (2020), above. A plant size ratio above 3 at the design day costs 6–9 %;
  at a 1:6 turndown that is a lowest output of half the design load: the load below the
  boiler's minimum becomes a problem.
- HEM-VAL-05 (2023), above. Below its minimum the boiler cycles; the large losses came with fast
  cycles (73–83 % against 95 % modulating, pp. 12–13): below the minimum is a problem only where
  the boiler cycles fast, else information.
- BRE (2017), above. The savings of compensation "arise from having a lower water return
  temperature" (p. 10); less wear from reduced cycling (p. 25); control classes gain 1–4 %
  (p. 26): control changes mainly condensing, and 1 % lost to starts is a problem.
- Nesta, University of Salford (2022). *Salford Energy House boiler flow temperature testing:
  initial report*.
  [nesta.org.uk](https://www.nesta.org.uk/report/salford-energy-house-boiler-flow-temperature-testing-initial-report-october-2022).
  Rapid on/off cycling at 50 °C flow: lower water can add starts where the load is below the
  boiler's minimum.
- Beizaee, A., Allinson, D., Lomas, K. J., Foda, E., Loveday, D. L. (2015). Measuring the
  potential of zonal space heating controls to reduce energy use in UK homes. *Energy and
  Buildings* 92, 29–44. Zoning saved gas while the boiler's daily efficiency fell 2.4 points:
  room control lowers the boiler's load.
- Olson, R., Schoenbauer, B. (2018). *Quality installation and retrocommissioning of
  high-efficiency condensing boilers*. Center for Energy and Environment, for the Minnesota
  Department of Commerce. Tuning boilers that already condensed gained 1.9 % (p. 8), "not
  justified"; about the 1 % line.
- Arena, L. (2012). *In-field performance of condensing boilers*. Steven Winter Associates, US
  DOE Building America meeting. Condensing 59–69 % of the time with outdoor reset, over 96 % when
  optimised, about 3 % gained: little left to gain for a boiler that condenses.
- Arena, L. (2013). *Measure guideline: condensing boilers — control strategies …*. NREL, US DOE
  Building America. Dew points by fuel, 130 / 125 / 115 °F (54.4 / 51.7 / 46.1 °C): the
  condensing lines of natural gas, LPG and oil. The plugin's lines, 55 / 51 / 47 °C, rest on
  Bosch's whitepaper (55.6 / 51.4 °C and oil) and, for gas, on BEIS (2022), below; Arena's agree
  with them within 1 K.
- EN 15502-1, the European standard for gas-fired heating boilers (part 1: general requirements
  and tests). The plugin calculates nothing from it: a form's text on the flue-gas warning tells
  the user to compare it with the datasheet's value at full power with 80/60 °C water
  (`config.py`). The 80/60 °C test water is taken from boiler datasheets and the code's comment,
  not from the standard's own text, which was not read (paid).
- Butcher, T. A. (2004). *Hydronic baseboard thermal distribution system with outdoor reset
  control to enable the use of a condensing boiler*. Brookhaven National Laboratory. With outdoor
  reset, 96 / 90 / 80 % of the season's load condensing on gas / propane / oil: "good
  condensing" from 90 / 85 / 75 %, about 6 points under them.
- Department for Business, Energy and Industrial Strategy (2022). *Improving boiler standards and
  efficiency* (consultation).
  [GOV.UK](https://www.gov.uk/government/consultations/improving-boiler-standards-and-efficiency).
  The return below the dew point, about 55 °C, "for the majority of the year" (p. 15): the gas
  line, and "little condensing" below half the time.
- BRE for the Department for Business, Energy and Industrial Strategy (2023). *The Government's
  Standard Assessment Procedure for Energy Rating of Dwellings*, SAP 10.2, Tables D1–D3
  (pp. 58–60). A boiler's efficiency by its design return and fuel: the mean return shown beside
  the condensing share.
- Loughborough University et al. for the Department for Business, Energy and Industrial Strategy
  (2022). *Technical Evaluation of SMETER Technologies (TEST)*. In a blind trial of heat-loss
  meters, the 7-day method scattered ±33 %, the 21-day ones 15–28 % (p. 92): a diagnosis on fewer
  than 21 days with heating is provisional.
- Landry, R., Sui, D., Quinnell, J., Lutz, A. (2016). *Commercial condensing boiler
  optimization*. Center for Energy and Environment, for the Minnesota Department of Commerce.
  Results by 5 °F outdoor bins, weighted by a typical year's hours (p. 21): the diagnosis's
  outdoor bands, each weighed to a season's hours.
- Commission Delegated Regulation (EU) No 811/2013, Annex VII, Table 12, "European reference
  heating season under average, colder and warmer climate conditions", and Commission Regulation
  (EU) No 813/2013, Annex I. The average climate's 4,910 hours from −10 to +15 °C: the season the
  diagnosis weighs its outdoor bands to until a full year of days is kept. With the part-load
  ratio: over a season, 30 % of heating time below the boiler's minimum matches a minimum of about
  0.3 times the design load (derived); one month's share can differ from the season's by a
  factor of 2, so the load is judged over every kept day.

## Safety and data quality

- Adnan, N. A. (2013). *Performance assessment and systematic design of industrial alarm systems*.
  Doctoral thesis, University of Alberta.
  [doi:10.7939/R3930P582](https://doi.org/10.7939/R3930P582). Delay timers and deadbands: the
  alarms' delays, the link's recovery.
- Chen, W., Toueg, S., Aguilera, M. K. (2002). On the quality of service of failure detectors.
  *IEEE Transactions on Computers* 51(5). How fast a failure is detected against false alarms:
  the boiler link's loss.
- The OpenTherm Association (2003). *OpenTherm Protocol Specification* v2.2. The master's message
  interval.
- EEMUA 191, *Alarm systems – a guide to design, management and procurement*, 4th ed. (2024).
  Alarm hysteresis.
- Theben (2022). *KNX Handbuch EU 1 KNX*, pp. 14, 32. An outdoor value sent over the bus is
  monitored for 5 to 60 minutes, at least twice its sending cycle, then declared lost and the
  emergency programme runs: the outdoor hold of 1 hour, the repair issue after 15 minutes.
- Viessmann. *Fehlercodes für Vitodens 200-W und 300-W* (fault-code page), codes 10, 18, 19: on an
  outdoor sensor's fault, or a radio sensor's lost link, the boiler controls on 0 °C outside at
  once. Danfoss (2021). *ECL Comfort 210/296/310, application A231/A331*, AQ000086469805en, p. 25:
  0 °C on a missing or shorted sensor. tekmar. *Mixing Control 360*, D 360, p. 19: 0 °C. Siemens.
  *RVL470, basic documentation*, p. 11: a fixed 0 °C and a fault signal. No maker holds a reading
  for hours: the outdoor hold; most take 0 °C, which this plugin does not (the cold day).
- Buderus (2012). *Logamatic 4321/4322 Serviceanleitung*, 6 720 803 705, §23 p. 54 and §8.1 p. 18:
  on a sensor fault the minimum outdoor temperature (default −10 °C) is assumed. Remeha (2021).
  *Servicehandleiding Tzerra Ace*, 7680249 v.05, pp. 15, 19: without sensors, the curve's top
  point (CP010). The design point on a lost outdoor temperature: the cold-day value at −15 °C.
- Stiebel Eltron (2020). *EAC 5 charge controller, operation and installation*, pp. 10, 60: with the
  sensor and the forecast lost, the effective outdoor value it stores every 24 hours. The last
  day's mean after the hold.
- U.S. Integrated Ocean Observing System (2020). *Manual for Real-Time Quality Control of In-situ
  Temperature and Salinity Data*, v2.1, Test 8 "Flat Line Test", p. 19: each new reading is
  flagged while it repeats the ones before it within a tolerance, so the finding lasts as long as
  the value does and ends with the first reading beyond the tolerance, with no second source
  asked. A standard for sea water, used by analogy; the band of 0.1 K is the plugin's own. A
  sensor found stuck stays out until its reading moves.
- U.S. Integrated Ocean Observing System (2020). *Manual for the Use of Real-Time Oceanographic
  Data Quality Control Flags*, v1.2: "not evaluated, not available or unknown" is a flag apart
  from "pass". No verdict is no all-clear: a missing or failed check does not take a sensor back.
- Carbon Trust (2010). *Degree days for energy management*, CTG004. UK degree days use a base of
  15.5 °C for most buildings: above it no heating is needed. An outdoor reading at or above it
  all day while the house asks for heat is not outdoors (I19.11).
- IES. *Table 12: winter design temperatures and air changes*, VE 2024 help
  ([help.iesve.com](https://help.iesve.com/ve2024/table_12_winter_design_temperatures_and_air_changes.htm)).
  Flats and residences: living rooms 21 °C, bedrooms 18 °C, bathrooms 22 °C: 2 K either side of
  the span's middle, so a room's thermometer reads within 3 K of the rooms' mean: the band
  of an indoor sensor picked as outdoor (I19.11).
- Goldberg, D. (1991). What every computer scientist should know about floating-point
  arithmetic. *ACM Computing Surveys* 23(1), 5–48; the Stan user's guide, *Comparing
  floating-point numbers*
  ([mc-stan.org](https://mc-stan.org/docs/2_28/stan-users-guide/comparing-floating-point-numbers.html)),
  and Boost.Math's float comparison. A result is rounded to the nearest binary number, so an exact
  comparison is rarely right; where the scale is known, an absolute tolerance. *Read online
  (search extracts).* A trend's change is compared rounded to 6 decimals: a change of exactly its
  limit is never past it by a remainder (I31.10).
- Home Assistant, *Zigbee Home Automation* integration
  ([home-assistant.io/integrations/zha](https://www.home-assistant.io/integrations/zha/)): a
  battery device is called unavailable after 6 hours by default; and Zigbee2MQTT, *Device
  availability*
  ([zigbee2mqtt.io](https://www.zigbee2mqtt.io/guide/configuration/device-availability.html)):
  25 hours, and only where its availability check, off by default, is switched on. A flat battery
  leaves the last value standing for hours, so the warning about VT's outdoor sensor cannot tell
  it from a steady one before VT has cut the heat (W21).

## The boiler and the rooms' controllers

- Hägglund, T., Åström, K. J. (2000). Supervision of adaptive control algorithms. *Automatica*
  36(8), 1171–1180.
  [doi:10.1016/S0005-1098(00)00026-1](https://doi.org/10.1016/S0005-1098(00)00026-1). Learning
  held only while the controller asks for an input it does not get: the plugin publishes the
  "Gives no heat" signal; the user picks it in SmartPI as "heating unavailable". What SmartPI
  does with it is SmartPI's: 1.0 held its learning; from 1.1 it counts no heat delivered for
  that time.
- KipK/vtherm_smartpi, issue 51 (its author, 2026-12-19 to 2026-12-29). For a boiler that waits
  after every burn: "A better signal is the pump stopping" — the entity should be on while the
  pump is stopped, and off while it still pushes warm water; with pauses about 59 % of the time the
  integral "almost never gets to work", which "probably explains part of why" two rooms stay about
  0.6 °C below their target at night; calibration does not start with so many pauses. *Read
  online.* The boiler's own pauses ("Gives no heat" on while the pump stands) and the honest word
  that the gain rests on this author's data.
- Veronesi, M., Visioli, A. (2008). A technique for abrupt load disturbance detection in process
  control systems. 17th IFAC World Congress.
- Ramadane, M., Bohnet, M. (2026). Preventing parasitic learning in online identification of
  building RC thermal models. *Energy and Buildings* 369, 117997.
  [doi:10.1016/j.enbuild.2026.117997](https://doi.org/10.1016/j.enbuild.2026.117997).
  Unmeasured heat gains absorbed by a room model.
- U.S. Nuclear Regulatory Commission (2020). *Human-System Interface Design Review Guidelines*,
  NUREG-0700, Rev. 3, 1.1-15, 5.2-3, 5.2-4, 9.1-2 and 9.1-5: a display shows the equipment's actual
  status, apart from what is demanded; it gives no false indication of the plant's status;
  information that is not validated is shown as such; the interface shows the process in use and
  its reasoning, with the overall status first and the details one level down. Guidance for
  control rooms, used by analogy for the boiler's drawing: moving water is not drawn where every
  circuit is known closed, and is drawn as before where a circuit is not known. Also used for the
  reason of the hold after VT's "off": it says what the plugin does and why, not that VT asks for
  heat, and the hold's length stays in an attribute beside it.
- Vocke, H. (2018). *The Practical Test Pyramid*, martinfowler.com: tests are pushed as far down
  the pyramid as they can go; end-to-end tests are slow, need much maintenance and are flaky; a
  higher-level test covers only what the lower ones cannot. Used for where the drawn texts are
  checked: the page's own tests and the browser tests in CI check what the page draws from given
  states, and J4, on a real instance, checks only that the real plugin, VT and simulator produce
  those states.

## Airing and windows

- Umweltbundesamt (German Environment Agency). Right airing at home: in cold weather, burst airing
  of about 5 minutes per room, two or three times a day; a bedroom, a kitchen or a bathroom
  5–10 minutes; continuous tilting is unsuitable in winter. The room's temperature falls a few
  degrees and comes back quickly. A window open longer than 10 minutes is beyond that advice: the
  long burn's pause for an open window.
  [umweltbundesamt.de/node/83438](https://www.umweltbundesamt.de/node/83438),
  [the poster "Richtig lüften"](https://www.umweltbundesamt.de/system/files/medien/2294/dokumente/poster_richtigluften_uba_a3_cc.pdf).
- Umweltbundesamt. Right airing in schools: in winter 3–5 minutes every 20 minutes.
  [umweltbundesamt.de/richtig-lueften-in-schulen](https://www.umweltbundesamt.de/richtig-lueften-in-schulen).
  Not used for a value; it shows the same order of length.
- Klemke, M., Saeb Gilani, B., Kriegel, M. (2016). Dynamic Simulation and Experimental Validation
  of Unsteady State Operation of Floor Heating Systems. In *CLIMA 2016 – proceedings of the 12th
  REHVA World Congress*, volume 9, paper 228, Fig. 4. A cooled room over a conventional screed
  floor reaches 22 °C operative temperature after about 4.6 h with water of 35 °C, about 2.7 h
  with 45 °C and about 2 h with 55 °C. Taken: the order of size of a floor's answer; the 6 h
  longest wait after a window closes in an underfloor room covers the slowest of these, with a
  margin.
  [vbn.aau.dk, paper 228](https://vbn.aau.dk/ws/portalfiles/portal/233778820/paper_228.pdf).
- Ning, B., Schiavon, S., Bauman, F. S. (2017). A novel classification scheme for design and
  control of radiant system based on thermal response time. *Energy and Buildings* 137.
  Radiant systems with embedded pipes reach 95 % of their surface response in 1 to 9 h. Taken:
  the same range, as a check on the 6 h. Read in an extract only, not in full.
  [escholarship.org/uc/item/2j75g92w](https://escholarship.org/uc/item/2j75g92w).

## Stops, breaks and the journal

Read for step I20 ([plan](../development/plans/plan-i20-monitor.md)), the owner's rule of
2026-12-06: as the publications say.

- Department for Energy Security and Net Zero (2023), *Lab testing – boiler cycling*, above, p. 4:
  "When the demand on the boiler falls below the minimum output, the boiler begins cycle." A
  flame-off while heat is still asked for is the boiler cycling, never a stop (I20.1, I20.2).
- Bennett, Elwell, Oreszczyn (2019), above: the boiler's own functions end a burn "before the
  heating demand has been satisfied", the flow reaching its maximum (p. 15); anti-cycling limits
  the time between starts (p. 4). The boiler's anti-cycling time in the rest period (I20.1).
- Energy Saving Trust, GASTEC at CRE (2009), *In-situ monitoring*, phase 1, above, p. 79: the boiler "cycling upon its boiler
  thermostat" while the room thermostat calls — the boiler cycling under a standing call (I20.2).
- Gritzki et al. (2021), above: EN 442's power law, a radiator's output falling with the water's
  excess temperature over the room. With a room short while the boiler cycles under a call, the
  radiators cannot take the boiler's minimum output at this water temperature: the water too
  cold, beside DESNZ (2023, p. 4) above (I20.2).
- BRE (2017), above, p. 15: TPI "varies the on/off times within a constant cycle period"; p. 34:
  6 cycles an hour. Honeywell (2008), *DT90*, above, p. 6: 6 an hour for gas. A gap in the call
  longer than one period is a rest; 10 minutes at the least (I20.1, I20.2).
- Liu, S. T. (2002), NISTIR 6913, above, p. 19: ASHRAE 103's balance point temperature, above which
  the boiler at its minimum input covers the load — the crossover marked among the outdoor bands
  (I20.2), and the outdoor temperature at which the minimum flow temperature's estimate from the
  boiler's power reads the curve (W53).
- Landry et al. (2016), above, Table 4: burner on-time and cycles per hour by outdoor bin — the
  breaks counted by outdoor band (I20.2).
- Siemens (2021), *Alarm management* white paper, above, p. 14: alarm statistics need the time in
  alarm and between alarms — each alarm's start and end in the journal, with how long it lasted
  (I20.5).
- Sensirion. *SHT40* and *SHT30-DIS-B* product pages: relative humidity ±1.8 % and ±2 % typical
  ([SHT40](https://sensirion.com/products/catalog/SHT40),
  [SHT30-DIS-B](https://sensirion.com/products/catalog/SHT30-DIS-B)). Aqara. *Temperature and
  humidity sensor WSDCGQ11LM*, specifications: ±3 %
  ([aqara.cn](https://aqara.cn/us/product/temperature-humidity-sensor/specs)). A rise of more than
  twice the widest, 6 points within an hour, is named in the long burn's why (I20.4).
- Menon, R., Porteous, C. (2012). *Design Guide: Healthy Low Energy Home Laundering*. MEARU, The
  Glasgow School of Art, p. 11: one drying load gives 2–2.5 l of water to the room — drying among
  the general causes the why names (I20.4).
- Vaillant. *VRC 470*, above: "minimum flow temperature", the name of the sensor that proposes the
  curve's lowest water for mild weather (I20.6).

## A circuit behind a mixing valve

Read for step I28 ([plan](../development/plans/plan-i28-mixing-control.md)), the owner's rule of
2026-12-09: the literature decides the values. Page numbers are the printed ones. A line marked
*extract* rests on a search or page extract only, not on the source's own text.

**The boiler's water with several circuits, and the mixing margin**

- Siemens (2014). *Albatros2 zone controller RVS46.., AVS75.., AVS37.., User Manual*,
  CE1U2353en, 2014-07-30. Line 830/1130 "Mixing valve boost", 5 K (0–50 K), pp. 43, 74: "the
  value set here is added to the request"; line 834, the actuator's run time, 120 s (30–873 s);
  line 6110 "Time constant building", 15 h (0–50 h), among the controller's lines, not a
  circuit's, p. 49, and "10 - 20 hours: This setting can be used for most types of buildings",
  p. 103. The 5 K margin; the valve's run time; one outdoor mean for the house.
  [assets.new.siemens.com](https://assets.new.siemens.com/siemens/assets/api/uuid:79e08242-2d5a-485d-834d-35811dbbb3f4/en-2014-07-30-user-manual-rvs46--.pdf)
- Siemens (2015). *LMS14 boiler management unit, User Manual*, CC1U7471en. §6.5.31, p. 165: the
  mixing valve boost "added to the heat request"; §6.12.5, p. 262: "A maximum selection is made
  between requests for heat received from the heating circuits". The boiler's water the highest
  claim. *Read online (pages 165, 262, 437–438).*
- Brötje (2009). *System-Handbuch ISR-Plus*, Version 01.09. Line 830/1130 "Mischerüberhöhung",
  5 K, pp. 28, 125: the boiler's swings absorbed by the mixer. The 5 K margin.
- Buderus (2012). *Serviceanleitung Logamatic 4321/4322*, 6 720 803 705, above. §11.22, p. 40:
  "Anhebung Kessel", 5 K (0–20 K); §10.3.2–10.3.3, p. 30: the boiler pump's run-on and a minimum
  burner run time. The 5 K margin.
- Buderus (2016). *Bedieneinheit EMS plus RC310, Installationsanleitung*, 6720864703 (2016/11).
  p. 17: "Mischeranhebung" 5 K (0–20 K), "Mischerlaufzeit" 120 s (10–600 s); pp. 14–15:
  "Dämpfung" by building type, one setting for the system, changes acting "spätestens nach drei
  Stunden"; pp. 16, 19: the emitter type presets the curve and its maximum — underfloor 48 °C by
  default —, not the damping. The 5 K margin, the 120 s run time, one outdoor mean for the house,
  3 h without a floor.
  [meinhausshop.de](https://www.meinhausshop.de/media/pdf/meinhausshop-rc310installation.pdf)
- Buderus (2022). *Planungsunterlage Modulares Regelsystem Logamatic EMS plus*, 6 720 822 108,
  §2.3.5, p. 14: a building delays a swinging outdoor temperature by its heat storage, so its
  damped value decides the heat the rooms need. The damping is the building's. *Read: that
  section.*
- Kromschröder (Elster). *E8 Heizungsregler, Bedienungs- und Installationsanleitung*, DE 0605.
  p. 17: the boiler's setpoint the highest request, a mixed circuit asking its target plus
  "Heizkurvenabstand"; pp. 42–43: "KURVENABST" 5 K (0–50 K), for sensor tolerances and the losses
  up to the mixer; p. 45: pumps run on 5 min. The highest claim, the 5 K margin.
- Viessmann (2022). *Montage- und Serviceanleitung Vitodens 200-W Typ B2HA*, 5812676 DE 4/2022.
  pp. 46, 66, coding 9F: the unmixed circuit 8 K (0–40 K) above the mixed ones; p. 86: the mixer
  closed on a mixed flow sensor's fault. The highest claim; the margin's range.
- Wolf. *Montage- und Bedienungsanleitung Mischermodul MM*, 3061590_0809. p. 28: in parallel
  operation the highest requested level; p. 29: the boiler's maximum at least the mixed circuit's
  maximum, its margin and the burner's switching difference (HG08 ≥ MI02 + MI03 + HG01); pp. 30–31:
  MI03 "Heizkurvenabstand" 10 K (0–30 K), MI02 the mixed circuit's maximum 50 °C, no replacement
  for the maximum thermostat; p. 32: MI07 proportional band 12 K, no pulses under 1 K; p. 7:
  without a maximum thermostat a fault of the module can crack the floor, and on a condensing
  central the limiter locks the boiler. The highest claim, the margin's check, the second stage
  for a valve that does not close, the neutral zone.
- Weishaupt (2012). *Montage- und Betriebsanleitung WCM-FS 2.0 und WCM-EM 2.1*, 83277501
  3/2012-10. §6.5.16, p. 57: "Kess-MK Überh" 2 K (0–20 K) for the pipe's losses; too much costs
  condensing. The margin's cost.
- Vaillant. *VRC 700/4 installation instructions*, 0020200781_02. §8.6.10, p. 12, and the table,
  p. 27: the excess temperature 0 K (0–30 K); outside its time periods the circuit's pump off and
  its mixer closed. The margin's range; the valve closed while the circuit asks nothing.
- ASHRAE (2021). *Addendum y to ASHRAE Guideline 36-2018*, above. §5.21.2.2–5.21.2.3, p. 6: the
  plant enabled after 15 min off, disabled after 15 min on and 3 min at or below the ignored
  requests. An off-delay before a claim is dropped: the hold of 15 minutes or one VT cycle, the plugin's own value.

**One outdoor temperature for the house**

- Siemens (2000). *RVA63.242, RVA53.242 Kessel- und Heizkreisregler, Basisdokumentation*,
  CE1P2373D, 1.3. p. 29, setting 113 "Gebäudebauweise": one setting for both circuits; §6.7–6.8,
  pp. 211–212: the damped outdoor temperature mixed half and half (heavy) or three to one (light)
  with the current one. The damping is the building's, and the same both ways.
  [meinhausshop.de](https://meinhausshop.de/media/pdf/316132_regelung_siemens_rva63.242_bedienungsanleitung.pdf)
- Siemens (2007). *Synco 700 Modular Heating Controller RMH760B, Basic Documentation*,
  CE1P3133en, §9.5.1–9.5.2, pp. 124–125: the building time constant, 20 h (0–200 h), and the
  "proportion of windows", 50 %, set per heating circuit — still a building value. *Read online;
  the page's text came out partly scrambled.*
- Viessmann (2019). *Montage- und Serviceanleitung Vitotronic 200-H, Typ HK1B und HK3B*, 5727230
  DE 10/2019. p. 39, coding 90 in the general group, not a circuit's: 21.3 h (10 min to 33 h);
  pp. 48, 60: the damped outdoor temperature models the cooling of an average building. One
  outdoor mean for the house.
- Kull, T. M., Thalfeldt, M., Kurnitski, J. (2020). PI parameter influence on underfloor heating
  energy consumption and setpoint tracking in nZEBs. *Energies* 13(8), 2068.
  [doi:10.3390/en13082068](https://doi.org/10.3390/en13082068). §2.1, p. 3: time constants of
  about 12 h for setbacks and about 100 h for the whole building, "mainly due to the concrete
  floor and highly insulated building envelope". A house with screed floors is slow: 12 h for the
  whole house. *Read: §1–2.1.*

**The mixing valve's loop and its writes**

- Siemens (2000). *RVL470/RVL469 Basic Documentation*, CE1P2522E, 2.1, §9.2–9.5, lines 81–87: a
  three-position PI flow controller, P-band Xp 32 K, integral time Tn 120 s with a 120 s
  actuator; after five run times of pulses one way, further pulses locked; "These limitations
  cannot be used as safety functions." The loop's gain and integral time. *Extract (manualslib,
  pages 37–39).*
- Danfoss (2022). *Operating Guide ECL Comfort 210/296/310, application A230*,
  AQ163786479450en-010901. p. 25: a sensor not connected or short-circuited closes the valve;
  p. 28: without an actual flow value the valve closes; the parameter list: Xp 120 K, Tn 50 s, run
  time 60 s, neutral zone 3 K; an alarm 1–30 K above the desired flow after 10 min. The valve
  closed on a lost sensor; the neutral zone; the write deadband.
- Danfoss (2021). *Operating Guide ECL Comfort 110, application 130*, AQ188586469712en-010801,
  pp. 25–27: a long integral time for "a slow but stable reaction"; the run time from the stroke
  and the actuator's speed. The 240 s integral time, the cautious side.
- Elster Kromschröder (2013). *Heizungsregler Lago 0321*, 06.13, §5.7–5.8: the mixer circuit's
  maximum, set by the floor maker's data; the mixer's dynamics, opening 16 and closing 12 (5–25) —
  closing faster —; sampling 100 s; a run-time limit one way. Closing faster than opening.
- ESBE. *Controller Series 90C, instruction*, 98140423 B. An actuator of 120 s per 90°; the maximum
  flow 45 °C (30–105 °C) — above it the circuit off until the water is below it again; an extra
  limiting thermostat in series with the pumps "for safety"; the mixer's reaction updated once a
  minute. The 45 °C offered for a floor, the reopening at the maximum, the required limiter.
- ESBE. *Controller Series CRC110, technical description*, A: an actuator's run time of 30 s at its
  fastest; ESBE ARA600 three-point actuators of 30, 60, 120 or 240 s per 90° (*extract*).
  Actuators' run times.
- tekmar. *354 mixing control*, data brochure D 354, p. 11: a supply sensor short or open closes
  the mixing valve. The valve closed on a lost sensor. *Extract (quoted on Heating Help, 2018).*
- Bosch Thermotechnik / Buderus (2022). *Logamatic MM100 Installationsanleitung*, 6721842828
  (2022/07), pp. 3–5, 10: underfloor heating only with an extra temperature limiter that cuts the
  circuit's pump; on a fault the mixer set to a fixed position. The required limiter; why the
  plugin closes rather than leaves a position.
- Viessmann. *Fehlercodes Vitodens 200-W und 300-W*, above: codes 40, 44, 48 and 4C, a mixed
  circuit's flow sensor shorted or open: "Mischer wird zugefahren". The valve closed on a lost
  sensor.
- Viessmann. *Anlagenbeispiel Vitocal 200-A/200-S, Heizkreise mit und ohne Mischer*,
  4804107_2108_02: underfloor circuits must have a temperature limiter for their maximum. The
  required limiter.
- ESPHome. *Preferences component* ([esphome.io](https://esphome.io/components/preferences/)):
  stored values written to flash at most once a minute by default, against wear. Drive A's
  ordinary writes at most once a minute.
- Caparroz, M., Soltesz, K., Hägglund, T., Guzmán, J. L. (2026). Anti-windup in PID control:
  review, analysis, and new tuning directions. arXiv:2606.01959, preprint. Conditional
  integration and the incremental PI as standard answers to windup. Drive B's incremental loop.
- Åström, K. J., Hägglund, T. (2006). *Advanced PID Control*. ISA, ch. 3: integrator windup;
  incremental algorithms for motor-driven actuators. Drive B's incremental loop. *Not re-read for
  I28.*
- Skogestad, S. (2003). Simple analytic rules for model reduction and PID controller tuning.
  *Journal of Process Control* 13(4), 291–309.
  [doi:10.1016/S0959-1524(02)00062-8](https://doi.org/10.1016/S0959-1524(02)00062-8). The SIMC
  rules: a rough gain of 2.5–5 % per K for a mixing loop. *Not re-read for I28.*
- IEC 60751, platinum sensors: class B within ±(0.3 + 0.005·|t|) °C, about ±0.5 K at 40 °C — 2 K
  above the maximum is no sensor error. *Not re-read for I28.*

**The floor's protection**

- CEN. EN 1264-4:2021, *Water based surface embedded heating and cooling systems — Part 4:
  Installation*, §4.2.2.5.1 "Safety": a safety device, independent of the control unit and
  working without electric power, cuts the floor circuit's heat. The required limiter. *Read in
  the free preview of the final draft, kSIST FprEN 1264-4:2021; the published clause number may
  differ.*
- DIN 18560-2 with EN 1264-4, as summarised by Baunetz Wissen, *Estrichkonstruktion:
  Heizestrich*: the heating elements' zone at most 45 °C in mastic asphalt screed, 55 °C in
  calcium-sulphate and cement screeds. The 45 °C offered for a floor, and the 55 °C named.
  *Extract: a secondary source; the standards' own text not read.*
- BEAMA Underfloor Heating (2019). *BEAMA Underfloor Heating Controls Guide for Domestic
  Properties*, p. 5: a blending device for 40–55 °C water, and a high-limit thermostat where the
  heat source can exceed 60 °C. The floor's water and its limiter.
- EN 14597:2012, temperature control devices and limiters for heat generators: the classes TW,
  STW and STB. *Extract.*

**The valve while hot water heats, and after it** (W58, [plan](../development/plans/plan-w58-calm-valve.md))

Read in December 2026 for the rules of a valve the plugin runs. Pages are those of the PDF; a line
marked *extract* rests on a search or page extract only. No maker found sets a valve by the
boiler's measured water: that rule is the plugin's own.

- Viessmann. *Serviceanleitung*, 5681856, pp. 35, 52: with a sliding priority the mixer is closed
  only so far that the boiler's water reaches the tank's setpoint; while the tank is heated the
  mixer is closed and the pump runs. The valve only closes (R1).
- Sorel. *LHCC*, German manual, p. 40, "Brauchwasser Priorität": the setpoint goes to its minimum,
  so that the mixer drives to "closed". R1.
- TECH Sterowniki. *i-3 Plus OT*, pp. 22–23, and *ST-900*, p. 13 (Polish): in hot water the valves
  close to 0 %; the return protection opens a valve "do 5%" while the tank is short of heat. R1,
  and a valve that may open a little during priority (R4).
- Buderus (2022). *Planungsunterlage Logamatic EMS plus*, 6 720 822 108, p. 165: the actuators of
  regulated circuits are closed while hot water heats, set per circuit. R1, and the wording of the
  setting: with a three-way valve "parallel heating is not possible".
- GRDF Cegibat (2015). *Note 1A*, p. 3
  ([media.xpair.com](https://media.xpair.com/emailing/grdf_cegibat_1015/Note%201A.pdf)): the
  valve is there to avoid a plug of heat to the radiators when the boiler returns to heating; after
  a draw the boiler's water is at 80 °C and the valve "se rouvre donc partiellement" to mix a
  little of it with much return water. R2 in words.
- Shinskey, F. G. (1967). *Process Control Systems*, McGraw-Hill, ch. 8, p. 235: with a three-way
  valve the temperature is linear with the position, T = T1 + m (T2 − T1); the position for a new
  water follows from the ratio. R2 and R5.
- *SBZ Monteur* 06/2009, M. Streich, "Mischen gegen Hitzekoller", pp. 28–29: a pump or valve that
  only cuts out "kann nicht als geeignete Regelung angesehen werden"; setting a mixer by the mixing
  formula is "in der Praxis kaum einstellbar". Against R2 as a rule that sets the valve; here it
  only limits it, and the loop regulates.
- Honeywell. *SDC / DHC service handbook*, EN2H-0221GE51, pp. 189–190: priority with intermediate
  heating after 20 minutes of hot water, then 10 minutes of heating, then hot water again; plain
  priority with a limit of 4 hours gives only a message. R4.
- Danfoss. *ECL Comfort 210/296/310, application C37/C67*, line 43 (*extract*, manualslib 757068,
  p. 58): after 35 minutes of parallel operation, with the tank above its switch-on level, "the
  controller changes into heating operation". R4.
- Vaillant. *VRC 720/3*, above, p. 19: the heating is released after 60 minutes of tank heating
  (90 for a heat pump), or never. R4. Burnham. *K2* (*extract*, manualslib 2695936, p. 103): 60
  minutes by default, up to 120, then the boiler's whole output goes to heating. R4.
- Caleffi. *idronics* 14, above, p. 44: priority "such as one hour", then the other zones come on
  again, so that a priority zone that fails in the active mode cannot freeze the house. R4.
- Danfoss. *ECL Comfort application A266*, AQ156586461753en-010501, p. 91, line 11043 "Parallel
  operation", off by default: where hot water is too cool, the heating circuit's motor "will
  gradually close"; pp. 95, 159–160: a close time of 2 s against an open time of 4 s. A gradual
  correction first, and closing faster than opening (R5).
- ESBE. *VRG130*, with Danfoss VDKIK222 (03/2016), p. 3: the three-way valve's chart reads 3 % at
  10°, 15 % at 25°, 52 % at 45°, 80 % at 60° and 100 % at 90°, read off the chart. The power 0.6
  of the limit is one maker's valve.
- Siemens. *RVP201/211 Basic Documentation*, CE1P2464en (2017), pp. 26, 34: with underfloor or
  ceiling heating, absolute priority is "mandatory". Against turning the option off for a floor
  alone. Siemens. *RVS61 user manual*, CE1U2355en, p. 145: with a buffer tank the priority "should
  be set to None", else the heating circuits are "unnecessarily restricted". The setting's text
  names the plumbing, not the floor.
- Buderus. *RC310 Installationsanleitung*, p. 17: "parallel only if hydraulically possible".
  De Dietrich. *VM iSystem*, 300028025-001-01 (2012), p. 63: heating beside the tank "if the
  hydraulic connection allows. Risk of overheating in the direct circuit". Viessmann. *Vitodens
  200-W B2HE*, 6167813, p. 46: adjust only with a low-loss header.

## The outdoor cut-off

As references only. The outdoor cut-off holds central heating off above an outdoor temperature;
what the plugin takes from each source is on its line.

- EN 12098-1 (2013, 2017, 2022), *Energy performance of buildings — Controls for heating systems*,
  §3.14: the "summer/winter switch function", a seasonal switch of the heating on a function of the
  outside air temperature. The name and the idea of the cut-off. *Read in the free previews.*
- Danfoss (2021). *Operating Guide ECL Comfort 210/296/310, application A231/A331*,
  AQ000086469805en-010501, pp. 74–75 (parameter 1x179, "Summer, cut-out", 20 °C by default, per
  circuit) and p. 25: with no outdoor sensor the controller assumes 0 °C, so heating comes back.
  A lost sensor never keeps heating off.
- Honeywell. *Heating Controller SDC / Remote Heating Controller DHC, operating instructions*,
  EN2H-0220GE51, §4.2.3.4 and p. 55: the summer switch-off is undone on an outside-sensor defect.
- Vaillant. *sensoCOMFORT VRC 720/3, Betriebs- und Installationsanleitung*, 0020334315_06: the
  outdoor-temperature limit ("AT-Abschaltgrenze"), 21 °C by default, and the fault signal for an
  invalid outdoor sensor.
- Remeha. *Servicehandleiding Tzerra Ace*, 7680249 v.05 (2021): AP073 the summer outdoor
  temperature (22 °C by default, 10–30 °C) and AP074, which forces summer: central heating off,
  hot water on. The default and the range of the threshold.
- Siemens (2000). *RVL470/RVL469 Basic Documentation*, CE1P2522E, §8.2.2: the heating is switched
  off above the ECO limit, with a switching differential of 1 K. *Read online (a page extract).*
- Viessmann. *Vitotronic 200-H, Montage- und Serviceanleitung HK1B und HK3B*, 5727230 (10/2019),
  the economy functions A5 (on the current outdoor temperature) and A6 (on a damped one); and
  *Vitodens 200-W B2HE, Service*, 6167 813-04 (2021), codes 1395.1–1398.1: the heating limit per
  circuit, pump off 1 K above and on 1 K below. A lost sensor: control as at 0 °C.
- Buderus. *Logamatic 4000 (4211), Bedienungsanleitung*, 63019672 (04/2003), and *Logamatic RC310,
  Bedienungsanleitung*, 6721854430 (2021/01), p. 21: the summer/winter switch on a damped outdoor
  temperature, back 1 °C below, with the warning not to switch to summer when frost threatens;
  Bosch, *CR 400 / CW 400 / CW 800, operating instructions*, 6 720 820 871 (2016/12), pp. 25–26:
  the same, hot water independent. A sensor fault makes Logamatic 4000 heat on its design
  minimum.
- Siemens. *RVA63.242 / RVA53.242, Basisdokumentation*, CE1P2373D (2000), and *Albatros2 RVS46..,
  User Manual*, CE1U2353en (2014): heating limits with a differential of ±1 K.
- Brötje. *Bedienungsanleitung Gas-Brennwertkessel SGB 125 i – 300 i*, 7703250-03 (2019): the
  summer/winter heating limit, 20 °C by default, on the average outdoor temperature.
- Wolf. *BM-2 operating instructions*, 3064202_201602, §16.2.2: winter/summer changeover on the
  average outdoor temperature, 20 °C by default, 0–40 °C. *Read online.*
- Arena, L. (2013). *Measure Guideline: Condensing boilers — control strategies for optimizing
  performance and comfort in residential applications*. NREL / DOE Building America.
  <https://www.osti.gov/servlets/purl/1079734>. The "warm weather shutoff" on
  the current outdoor temperature, set at or above the room temperature (PDF pp. 22, 36), and the
  outdoor sensor's siting: out of the sun, away from vents (PDF p. 30).
- Teichmann, F., Pichlhöfer, A., Sulejmanovski, A., Korjenic, A. (2024). Measurement errors when
  measuring temperature in the sun. *Sensors* 24, 1564.
  [doi:10.3390/s24051564](https://doi.org/10.3390/s24051564). A shielded sensor in front of a
  façade reads up to 2.8 °C high, up to 5 K with no wind: mount the outdoor sensor in the shade.
- Loga, T. (2004). *Die Heizperiodenbilanz im Vergleich zum Monatsbilanzverfahren*. Institut
  Wohnen und Umwelt, Darmstadt, Tab. 1 (p. 7), and SwissEnergy / Swiss Federal Office of Energy
  (SFOE) (2022). *Operational optimisation – heating: Set the heating curve*, p. 3: the heating
  limit of a building, by its standard. It differs from house to house, so no single default
  fits all; the plugin shows what the monitor measured and never applies the building's own
  heating limit as a threshold. The cut-off itself is on by default at 20 °C. The limits run from
  10 °C (a passive house) to 18.3 °C (heating all year), which is why the early heating
  threshold starts from 15 °C with a spread of 2.5 K, 10 to 20 °C at 95 % — the plugin's own
  choice (W34).

## The water by the callers

As references only (W32, [plan](../development/plans/plan-w32-water-by-callers.md); the reviews are
in [`2026-12-24-heating-water`](../development/reviews/2026-12-24-heating-water/README.md)). What the
plugin takes from each source is on its line.

- Multibeton (08/2026 on the sheet). *Festwert-Regelset, Datenblatt*; Rossweiner Armaturen
  (11/2013). *Festwertregelset F36, Montage- und Betriebsanleitung*, 5395100; Uponor UK (July 2013).
  *UFH installation guide, technical information*: the water before a fixed thermostatic valve
  should be 10 to 15 K above the floor's (Uponor: at least 15 K), and too cool water before the
  valve is a cause of a floor that does not warm up. The first value of the excess before a fixed
  valve, 10 K.
- Makers' factory values for the excess of the boiler's water before a motor-driven mixer, from 0 to
  20 K, mostly 5 to 10 K ([part 13](../development/reviews/2026-12-24-heating-water/13-layouts-boiler-mixed-and-others.md),
  rows 22, 24, 37): the first value of 5 K and the field's range.
- Siemens (LMS14 §6.12.5), Kromschröder (E8), Wolf (MM) and Viessmann: the highest request sets the
  boiler's water. The rule that the group needing the warmest water sets it.
- The Danish flooring trade, the National Wood Flooring Association (2019, *Installation
  Guidelines: Radiant Heat*) and Superior Flooring (12/2023, *Radiant Heat Compliance Info*): the
  change of a floor's water in a day, 5 K, about 2.8 K and about 1.1 K, each stated without a
  measurement. The warning for a floor covering that stands beside radiators
  ([part 10](../development/reviews/2026-12-24-heating-water/10-floor-and-comfort.md), Q7.1).
- EN 1264-3:2021 (free preview, 11 pp.): a floor's surface limit, which the floor's highest water
  serves.

## The open valves and the flow

As references only (W61, [plan](../development/plans/plan-w61-enough-flow.md); the makers' values and
what was not found are in the plan's "Makers and literature"). What the plugin takes from each
source is on its line; where no source gives a number, the scope's table of fixed values says so.

- Danfoss (rev. 2025.09). *TWA-A thermal actuator, datasheet*, AI187386475671en: a spindle travel
  time of about 3 minutes, with no separate opening and closing figure. Other thermal actuators
  found (search extracts: Danfoss ABN A5 about 4, Afriso TSA 13 FO 3.5 and TSA 02 FO 5 to 6, Pettinaroli
  A204 about 3.5) open in 3 to 6 minutes. The first value of a relay's opening time, 3 minutes, and
  its range of 0 to 10. No maker gives a dead time in numbers; no opening time of a radiator head
  driven in percent was found.
- Salus. *PL07 manual*, p. 10, and Rehau. *STAR 20 manual*, p. 25: a jumper delays the pump and
  boiler relays by 3 minutes after a call (and the pump's overrun by 3). Danfoss. *Icon installation
  guide* (search extract): 180 seconds for the pump and the boiler's relay, "to prevent the pump
  running without flow due to the delay on the actuators". Uponor. *Smatrix Wave PULSE*, IOM 1095344,
  p. 12: "time to open and close an actuator may take a couple of minutes". Floor controllers wait 2
  to 5 minutes, mostly 3, before pump and boiler: the same first value, as the actuators' time.
- Intergas. *HReco installation instructions*, 88399809, §7.4 and 7.5: a least flow of 155 l/h at
  5.4 kW to 750 l/h at 26.2 kW, and the advice to "ensure a minimal water circulation". Viessmann
  (2015). *Vitodens 200-W*, 4605522 (search extract): 450 l/h at 12 to 60 kW, more at more; the
  300-W needs none (its own flow sensor). Worcester Bosch and Buderus. *GB162*, 6720813171: a least
  circulation of 0 l/h. Several makers give none, some give one, and none turns a valve's opening
  into litres: the limit of open valves promises no maker's flow, and the scope says so.
- Worcester Bosch (03/2022). *Technical bulletin TB 0159*: where zone valves or thermostatic
  valves can stop the circulation completely and the boiler has no bypass of its own, an automatic
  bypass is to be fitted, and a means of keeping circulation during the pump's overrun. The limit
  of open valves is no replacement for a bypass, and its form and guide say so.
- Pump overrun: Vaillant. *ecoTEC plus*, above, d.01, 5 minutes (1 to 60); Worcester Bosch and
  Buderus. *GB162*, above, 5 minutes (0 to 60, "do not set less than 5", 24 hours where radiators
  may freeze); Wolf. *COB* (search extract), 4 minutes; Raypak. *CPW* (search extract), 7 minutes
  (3 to 10), "adequate if the outlet does not rise more than 5 °F after the pump stops". An ATAG
  user saw about 15 minutes (a report, not a maker: issue 74 of `diyless/opentherm-thermostat` on
  GitHub); a VT user saw about 3 minutes (VT's issue 2345 and discussions 2368 and 2369). Taken
  from it: the low-flow warning comes 5 minutes after the flame goes out, the commonest overrun, so an
  overrun set longer than that against shut valves does warn. The last valves held open for the pump
  (W9) close 5 minutes after the burner where the pump's signal cannot be believed, and 20 minutes
  after heating at the latest, above the longest overrun found.
- The low-flow warning's 3 minutes while the burner burns rest on the thermal actuators' travel time,
  above: a valve told to shut as the burner lights still lets water through for about that long. No
  source gives a time after which such a burn harms a boiler.
- Lost input: Honeywell. *HC60NG / CM900* and *Lyric T4M* (search extract), the parameter "LC
  fail-safe": boiler off, or 20 % on with the radio lost; Heatmiser RF receivers (search extract):
  12 minutes of every hour after 40 minutes without a signal. Makers' answer to a lost room
  thermometer, not to a lost valve. Not taken: the limit counts an opening it cannot read as 0 and
  locks, the alarm says so, and the user can switch it off (scope §3, principle 12, exception 8).
- Bennett, Elwell, Oreszczyn (2019), above: a boiler that meets too little flow stops by itself,
  its pump running, and waits its anti-cycling time. What the limit keeps the boiler from.
- Users of VT (issue 2345 and discussion 2369 in VT's repository, December 2026): the opening up
  to which a radiator head stays cold was 11, 12, 20, 20 and 22 % for five radiators of one house,
  and one user's own automation started the boiler at a sum of 50 % counting only valves at 18 % or
  more. Reports, not makers; one house, no measurement given. The reason for a valve counting only
  above 5 % and for a limit in the first place.
- The makers' own waits after a burn, for the least pause (W4): Vaillant. *ecoTEC plus*, above,
  d.02: 20 minutes by default (2 to 60), but the real wait follows the flow temperature, 6 minutes
  at 60 °C and 1 minute at 75 °C with that setting; Intergas. *HReco* and *Xtreme* installation
  instructions, "Antipendeltijd CV": 5 minutes by default (0 to 15); Remeha. *Tzerra* and *Calenta*
  service manuals: an "AntiCyclus" wait after too many calls in a row, and a differential of 3 K by
  default; Lochinvar. *Knight*, KB-SER-08: 1 minute by default (0 to 40), bypassed where the water
  falls too fast; Bosch SSB85: 180 seconds, aborted where the supply falls far below its setpoint.
  Other makers: Ariston 2.5 minutes (search extract), Worcester Bosch 5 minutes (a forum). So most
  boilers wait 2.5 to 5 minutes by themselves; the pause's range of 3 to 10 minutes and its start
  value of 5 stand on that, and the user is told to look at the boiler's own wait first. Several
  makers end the wait early where the water falls fast; the plugin's pause does not, and says so.
  Heinz and Streicher (2006, TU Graz, simulation, a 12 kW condensing boiler with 7 litres of
  water): about 55,000, 25,000 and 13,000 starts a year with a pause of 2, 5 and 10 minutes.
  A simulation of one boiler, not a promise for any house. No published trial of a pause a user
  sets, with results in comfort and efficiency, was found; what a longer pause costs in comfort is
  small for panels and large for fan convectors, which cool in minutes.
