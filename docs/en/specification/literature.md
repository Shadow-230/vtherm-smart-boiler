# Literature

The sources behind Smart Boiler's rules and behind the corrections of step I13
([plan](../development/plans/plan-0.2-i13.md)), as references only: the files are not kept in the
repository. Each line says what the plugin takes from the source.

## The water temperature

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
  heating starts, and the outdoor temperature filtered over 10–20 hours: the outdoor mean.
- Kull, T. M., Simson, R., Thalfeldt, M., Kurnitski, J. (2017). Influence of time constants on
  low energy buildings' heating control. 11th Nordic Symposium on Building Physics, *Energy
  Procedia* 132, 75–80. Rooms with underfloor
  heating respond over 20–70 hours: a longer outdoor mean.
- Hart-Davis, D., Liu, L., Leach, M. (2024). To zone or not to zone when upgrading a wet heating
  system from gas to heat pump. *Sustainability* 16, 4710.
  [doi:10.3390/su16114710](https://doi.org/10.3390/su16114710). Weather compensation beside
  zoned rooms.

## Burner cycling

- Bennett, G., Elwell, C., Oreszczyn, T. (2019). Space heating operation of combination boilers in
  the UK. *Building Services Engineering Research and Technology* 40(1), 75–92.
  [doi:10.1177/0143624418794552](https://doi.org/10.1177/0143624418794552). 221 boilers: half
  started more than 50 times a day; 70 % of the boilers averaged heating starts under 10 minutes.
- Bennett, G., Elwell, C. (2020). Effect of boiler oversizing on efficiency: a dynamic simulation
  study. *Building Services Engineering Research and Technology* 41(6), 709–726.
  [doi:10.1177/0143624420927352](https://doi.org/10.1177/0143624420927352). Oversizing and
  efficiency in UK houses: the verdict's wording.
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
  Danish homes (subject, not the title). arXiv:2503.22321, preprint.
- Department for Energy Security and Net Zero (2026). *Smart Meter Enabled Thermal Efficiency
  Ratings (SMETER)*: strategic guide, case studies and evidence base.
  [GOV.UK](https://www.gov.uk/government/publications/smart-meter-enabled-thermal-efficiency-ratings-smeter-strategic-guide).
- Hanmer, C. et al. (2026). *Buildings & Cities* 7(1), 176–195.
  [doi:10.5334/bc.670](https://doi.org/10.5334/bc.670).
- IEA EBC Annex 71 (2021). *Building energy performance assessment based on in-situ
  measurements*. About ±15 % at best for a measured heat loss: the range's floor.
- Meng, Q., Mourshed, M., Wei, S. (2018). Change-point regression of a building's heating base
  temperature (subject, not the title). *IEEE Access*. The heating threshold found from the days.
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
  judged within one modulation band.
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

## The boiler and the rooms' controllers

- Hägglund, T., Åström, K. J. (2000). Supervision of adaptive control algorithms. *Automatica*
  36(8), 1171–1180.
  [doi:10.1016/S0005-1098(00)00026-1](https://doi.org/10.1016/S0005-1098(00)00026-1). Learning
  held only while the controller asks for an input it does not get: "Gives no heat".
- Veronesi, M., Visioli, A. (2008). A technique for abrupt load disturbance detection in process
  control systems. 17th IFAC World Congress.
- Ramadane, M., Bohnet, M. (2026). Preventing parasitic learning in online identification of
  building RC thermal models. *Energy and Buildings* 369, 117997.
  [doi:10.1016/j.enbuild.2026.117997](https://doi.org/10.1016/j.enbuild.2026.117997).
  Unmeasured heat gains absorbed by a room model.
