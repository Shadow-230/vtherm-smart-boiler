# Literatura

Źródła, na których opierają się reguły Smart Boilera i poprawki kroku I13
([plan](../../en/development/plans/plan-0.2-i13.md), tylko po angielsku), wyłącznie jako odnośniki:
pliki nie są trzymane w repozytorium. Przy każdej pozycji: co wtyczka z niej bierze.

## Temperatura wody

- Åström, K. J., Hägglund, T. (1995). *PID Controllers: Theory, Design, and Tuning*, wyd. 2. ISA.
  Selektory i podział jednego wyjścia między dwie pętle: wodę ustawia najbardziej wymagający obieg.
- Skogestad, S. (2023). Advanced control using decomposition and simple elements. *Annual Reviews
  in Control* 56, 100903. [doi:10.1016/j.arcontrol.2023.100903](https://doi.org/10.1016/j.arcontrol.2023.100903).
  Sterowanie położeniem zaworu i środkiem zakresu, wolna pętla zewnętrzna 4–10 razy wolniejsza od
  wewnętrznej: tempo korekty komfortu.
- Hägglund, T. (2021). A feedforward approach to mid-ranging control. *Control Engineering
  Practice* 108, 104713. Zawór w stanie ustalonym otwarty w około 90 %: „pełne otwarcie” od 95 %.
- Boegli, M., Stauffer, Y., Koch, N., Gorecki, T., Langou, R., Hutter, A. (2022). Smart
  thermostatic valves based heat generator control to cut heating bills. CLIMA 2022.
  [doi:10.34641/clima.2022.413](https://doi.org/10.34641/clima.2022.413). Zawory prowadzą wodę do
  najniższej temperatury, która pokrywa potrzeby: ujemna strona korekty.
- Dahlblom, M., Nordquist, B., Jensen, L. (2018). *Energy and Buildings* 166, 23–34.
  [doi:10.1016/j.enbuild.2018.01.013](https://doi.org/10.1016/j.enbuild.2018.01.013). Sprzężenie
  od średniego odchylenia temperatury wewnątrz, nałożone na krzywą pogodową: więcej niż jeden
  pokój.
- Olsson, Filipsson, Trüschel (2023, 2024). *Energies* 16, 6747 i 17, 261.
  [doi:10.3390/en16186747](https://doi.org/10.3390/en16186747),
  [doi:10.3390/en17010261](https://doi.org/10.3390/en17010261). Sprzężenie zwrotne na temperaturę
  zasilania w 107 budynkach.
- ASHRAE Guideline 36, *High-Performance Sequences of Operation for HVAC Systems*: przestawianie
  temperatury zasilania metodą „trim and respond”.
- Olesen, B. W. (2007). New European standards for design, dimensioning and testing embedded
  radiant heating and cooling systems. Clima 2007. Po stronie wody obieg podłogowy jest prawie
  liniowy: jego wykładnik to około 1,0.
- Gritzki, R. i inni (2021). Can we still trust in EN 442? *REHVA Journal*. Wzór na moc grzejnika i
  jego wykładnik 1,3.
- Siemens. *LMS14 boiler management unit*, dokumentacja. Minimalny czas postoju między startami
  grzania i temperatura zewnętrzna filtrowana przez 10–20 godzin: średnia temperatury zewnętrznej.
- Kull, T. M., Simson, R., Thalfeldt, M., Kurnitski, J. (2017). Influence of time constants on
  low energy buildings' heating control. 11th Nordic Symposium on Building Physics, *Energy
  Procedia* 132, 75–80. Pokoje z podłogówką reagują w ciągu 20–70 godzin: dłuższa średnia
  temperatury zewnętrznej.
- Hart-Davis, D., Liu, L., Leach, M. (2024). To zone or not to zone when upgrading a wet heating
  system from gas to heat pump. *Sustainability* 16, 4710.
  [doi:10.3390/su16114710](https://doi.org/10.3390/su16114710). Regulacja pogodowa obok pokoi z
  własną regulacją.
- Siemens. *RVL482 heating controller, instrukcja instalacji*, s. 50: największy wzrost nastawy
  zasilania, 1–600 K/h, domyślnie wyłączony, „zapobiega trzaskom w rurach”. Danfoss (2021). *ECL
  Comfort 210/296/310, aplikacja A231/A331*, AQ000086469805en, s. 72: wartość zadana podnoszona
  stopniowo po obniżeniu nocnym, przeciw szczytom obciążenia, domyślnie wyłączone. Weil-McLain
  (2023). *NURO boiler controller, advanced manual*, SVF-725-3000, s. 26: ograniczenie zmiany
  nastawy, wyłączone albo 0,1–2 °F/s, przeciw nadmiernej reakcji mocy palnika. Powody rampy i
  jej 1 K na minutę; żaden z nich nie ma domyślnej wartości dla domów. Ograniczają tylko wzrost i
  nie podają powodu, by spadek był natychmiastowy: wtyczka spowalnia też spadek, to jej własny
  wybór z symulacji (1,27 razy więcej startów niż własna regulacja kotła z rampą w obie strony
  wobec 1,46 razy tylko przy wzroście, korekta komfortu włączona, dobowe wahanie przy −5 °C;
  `tests/sim/test_control_loop.py`).
- ASHRAE Guideline 36, Addendum y (2021), §5.21.4.1: przestawianie temperatury zasilania co
  5 minut, najwyżej +7 °F (3,9 K) na krok w górę — rampa 1 K na minutę jest blisko tego;
  najniższe zasilanie 90 °F (32 °C) dla instalacji kondensacyjnych i 155 °F (68 °C) dla
  pozostałych — dlaczego kocioł standardowy nie ma domyślnej najniższej wody (pytamy o wartość z
  instrukcji), a ustawienie sięga 75 °C.
- Danfoss. *Underfloor heating handbook*, AG000086464394en. Granice powierzchni podłogi z EN 1264:
  29 °C, 35 °C przy krawędziach, 33 °C w łazienkach. Uponor. *Technical information Siccus 14*
  (1118340) i *Sport facilities* (1066458): projektowe zasilanie podłogi, 29 °C na powierzchni
  przekroczone powyżej zasilania około 54 °C i ogranicznik temperatury na zasilaniu „z reguły”.
  Teksty niemieszanej podłogi: jej granica i ogranicznik, którym wtyczka nie jest. *Czytane
  online (wyciągi z wyszukiwania).*
- Dyrektywa Rady 92/42/EWG w sprawie wymogów sprawności dla nowych kotłów wodnych opalanych
  paliwem ciekłym lub gazowym, art. 2: kocioł niskotemperaturowy pracuje stale przy zasilaniu
  35–40 °C, czasem z kondensacją; kocioł standardowy, niskotemperaturowy i kondensacyjny to jej
  trzy rodzaje. Technologia, o którą pyta wtyczka, i najniższa woda kotła niskotemperaturowego,
  40 °C. *Czytane online (wyciąg z wyszukiwania).*
- Vaillant. *VRC 470, instrukcja instalacji*: krzywa grzewcza 0,2–4,0, fabrycznie 1,2; minimalne
  zasilanie 15–90 °C, domyślnie 15 °C. Najniższa woda kotła kondensacyjnego, 20 °C, trochę
  cieplej. *Czytane online (wyciąg z wyszukiwania).*

## Taktowanie palnika

- Bennett, G., Elwell, C., Oreszczyn, T. (2019). Space heating operation of combination boilers in
  the UK. *Building Services Engineering Research and Technology* 40(1), 75–92.
  [doi:10.1177/0143624418794552](https://doi.org/10.1177/0143624418794552). 221 kotłów: połowa
  startowała ponad 50 razy na dobę; u 70 % kotłów średni start na grzanie trwał krócej niż
  10 minut. Własne czujniki temperatury kotłów mają według producenta dokładność ±2 °C: stąd
  margines, o który powrót wyższy od zasilania wskazuje zamienione zasilanie i powrót (I19.11).
- Bennett, G., Elwell, C. (2020). Effect of boiler oversizing on efficiency: a dynamic simulation
  study. *Building Services Engineering Research and Technology* 41(6), 709–726.
  [doi:10.1177/0143624420927352](https://doi.org/10.1177/0143624420927352). Przewymiarowanie i
  sprawność w domach brytyjskich: brzmienie diagnozy.
- Department for Energy Security and Net Zero (2023). *Lab testing – boiler cycling*, walidacja
  Home Energy Model HEM-VAL-05.
  [GOV.UK](https://assets.publishing.service.gov.uk/media/65785a000467eb000d55f5ce/hem-val-05-lab-testing-boiler-cycling.pdf).
  Sprawność poniżej najmniejszej mocy kotła: ograniczenie modulacji.
- Department for Energy Security and Net Zero (2026). *Boiler methane emissions report*.
  [GOV.UK](https://www.gov.uk/government/publications/boiler-methane-emissions-research).
  Niespalony metan przy każdym starcie: koszt częstych startów.
- BRE dla Department for Business, Energy and Industrial Strategy (2017). *Evidence gathering –
  compensation and TPI heating controls*. Czas cyklu TPI dla kotłów gazowych.
- Boháč, J. (2019). *Dynamic behaviour of heating appliances in relation to control of their heat
  output*. Praca doktorska, Politechnika Czeska w Pradze. Bartusek, J. (2014). *Dynamics of
  heating surfaces and radiators including control valves*. Praca magisterska, Politechnika w Brnie.
  Jak długo grzejniki trzymają ciepło przez krótki postój: przerwa przed ponownym startem.
- Honeywell (2008). *DT90 digital room thermostat, karta katalogowa*, EN0H-8578, s. 6: kotły gazowe
  6 cykli na godzinę z minimum 1 minutą pracy i postoju, olejowe 3 cykle na godzinę z 4 minutami.
  Cykl VT, przed którym wtyczka ostrzega — 10 minut dla gazu, 20 dla oleju — i minimalny czas
  włączenia w VT, który podsuwa instrukcja, 60 i 240 sekund.
- Własne blokady ponownego startu kotłów, domyślnie: Wolf CGB-2, parametr HG09, 7 minut (1–30;
  instrukcja, wyciąg z wyszukiwania); Bosch i Buderus, kod 202 dla wezwań do grzania w odstępach
  krótszych niż 10 minut (`tips-and-tricks.md` EMS-ESP); Vaillant ecoTEC plus, d.02, 20 minut
  (2–60; instrukcja instalacji 0020238195_08, §10.1). Dlaczego cykl VT kotła gazowego nie jest
  krótszy niż 10 minut.

## Monitorowanie i budynek

- Madsen, H., Bacher, P. i inni (2016). *Thermal performance characterisation using time series
  data – statistical guidelines*. IEA EBC Annex 58. Próbki dzienne ze skorelowanymi resztami dają
  za wąskie przedziały: przedział dla budynku.
- Bacher, P., Madsen, H. (2011). Identifying suitable models for the heat dynamics of buildings.
  *Energy and Buildings* 43, 1511–1522.
- Leiria, D. i inni (2024). From showers to heaters: evaluating the different factors that play a
  role in buildings' energy signature.
  [doi:10.2139/ssrn.4900485](https://doi.org/10.2139/ssrn.4900485). Czego nie uwzględnia sygnatura
  energetyczna.
- Phillips, G., Wilson, G. (2024). Investigating changes in natural gas demand across Great Britain
  for domestic heating using daily data. *Energies* 17, 4884.
  [doi:10.3390/en17194884](https://doi.org/10.3390/en17194884). Gaz na stopniodzień i jego rozrzut.
- Smertinas, Nielsen, Van Hove, Bacher, Madsen (2025). Bayesowska sygnatura energetyczna 2788
  duńskich domów (temat, nie tytuł). arXiv:2503.22321, preprint.
- Department for Energy Security and Net Zero (2026). *Smart Meter Enabled Thermal Efficiency
  Ratings (SMETER)*: przewodnik, studia przypadków i podstawy.
  [GOV.UK](https://www.gov.uk/government/publications/smart-meter-enabled-thermal-efficiency-ratings-smeter-strategic-guide).
- Hanmer, C. i inni (2026). *Buildings & Cities* 7(1), 176–195.
  [doi:10.5334/bc.670](https://doi.org/10.5334/bc.670).
- IEA EBC Annex 71 (2021). *Building energy performance assessment based on in-situ
  measurements*. Najwyżej około ±15 % dla zmierzonych strat ciepła: dolna granica zakresu.
- Meng, Q., Mourshed, M., Wei, S. (2018). Regresja z punktem zmiany dla temperatury bazowej
  ogrzewania budynku (temat, nie tytuł). *IEEE Access*. Próg grzania wyznaczany z dni.
- Gondian, Thiery (2026). Niepewność dziennych sygnatur energetycznych przy błędach powiązanych
  w czasie (temat, nie tytuł). arXiv:2607.25382, preprint. Zakresy porównania.
- Lomas, K. J. i inni (2018). *Renewable and Sustainable Energy Reviews*. Niezależne dowody
  oszczędności z regulacji ogrzewania są słabe: różnicy nie widać, gdy zakresy zachodzą na siebie.

## Alarmy monitora

Przeczytane do decyzji właściciela z 2026-11-30: „aktualizujemy według publikacji”.

- Instrukcje instalacji producentów o czasie blokady taktowania, czyli przerwie, którą kocioł
  robi po paleniu na ogrzewanie: domyślnie 3 min w kotłach Bosch Heatronic, Buderus, Worcester
  Bosch Greenstar CDi, Baxi, Potterton i Navien NCB; 5 min w Weishaupt WTC-GB; 7 min w Wolf
  CGB-2. *Czytane w sieci (wyciągi z wyszukiwania).* Przy paleniach po 2 minuty kocioł startuje
  najwyżej 60 ÷ (ten czas + 2) razy na godzinę, 12 przy 3 minutach: alarm częstych startów i
  opcjonalny czas blokady taktowania.
- Vaillant (2021). *ecoTEC plus VU ..6/6-5 OVZ (H-GB) installation and maintenance instructions*,
  0020238195_08. Czas blokady taktowania d.02, 2–60 min, domyślnie 20, skracany, gdy rośnie
  nastawa zasilania (§10.1, s. 29); spaliny 77–86 °C przy pełnej mocy i wodzie 80/60 °C oraz
  różnica spaliny minus powrót 2–7 K przy najmniejszej mocy wobec 13–30 K przy największej, przy
  wodzie 50/30 °C (dane techniczne): czas blokady taktowania, ostrzeżenie spalin przy 90 °C i
  ostrzeżenie o zabrudzeniu oceniane w jednym paśmie modulacji.
- GASTEC at CRE, AECOM, EA Technology dla Energy Saving Trust (2010). *In-situ monitoring of
  efficiencies of condensing boilers – TPI control project extension*, GaC3700. Godzina dzielona
  na 3 albo 6 okresów TPI (s. 6): 6 na godzinę w ostrzeżeniu o startach; strefa nieczułości
  termostatu pokojowego 0,5–1 °C (s. 7–8): pokój liczy się jako niedogrzany od 0,5 K.
- Seifert, J., Knorr, M., Zirngibl, J. (2015). The new EN 15316-2 – a standard for calculating the
  additional energy use of emission systems. *REHVA Journal* 05/2015, 45–48, tabela 1. Pokoje
  wahają się o 0,9–1,8 K pod swoimi regulatorami: pokój liczy się jako niedogrzany od 0,5 K.
- Karty katalogowe głowic termostatycznych Resideo i Honeywell: EN 215 pozwala na histerezę zaworu
  termostatycznego do 1 K. *Czytane w sieci (wyciągi z wyszukiwania).* Pokój liczy się jako
  niedogrzany od 0,5 K.
- GASTEC at CRE dla Energy Saving Trust (2009). *In-situ monitoring of efficiencies of condensing
  boilers and use of secondary heating*, GaC3563. Palenie 60-sekundowe traci około 4 % na
  przedmuch (tabela 3, s. 18); kocioł dwufunkcyjny pali kilka sekund przy krótkim poborze z kranu
  (s. 17): palenia na ciepłą wodę nie liczą się do niestabilnego zapłonu.
- Instrukcje i listy usterek producentów o próbach zapłonu: blokada po 5 nieudanych zapłonach w
  kotłach Ideal Logic+ i Vogue, Worcester C1, Baxi Heat 616 i Remeha Calenta. *Czytane w sieci
  (wyciągi z wyszukiwania).* Remeha (2021). *Servicehandleiding Tzerra Ace*, 7680249 v.05:
  liczniki nieudanych startów i zaników płomienia, blokada po 5 zanikach płomienia. Próby przed
  jedną blokadą: alarm liczników i opcjonalna liczba prób zapłonu.
- Technical Safety BC (2021). *Incident summary II-1271688-2021*. Kotły dopuszczone według ANSI
  Z21.13 próbują 3 razy, potem blokują się na godzinę; kocioł zapisał 4 blokady z powodu
  nieudanego zapłonu w 7 tygodni, zanim opóźniony zapłon rozerwał mu przewód spalinowy: alarm
  liczników przy 3 wzrostach na dobę i ostrzeżenie przy wzrostach w 2 dniach z 7.
- U.S. Department of Energy (2012). *Steam Tip Sheet #7: Clean boiler waterside heat transfer
  surfaces*, DOE/GO-102012-3597. Śledzić temperaturę spalin przy stałej mocy palnika; osady ją
  podnoszą, około 1 % sprawności na 40 °F (22 K): ostrzeżenie o zabrudzeniu oceniane przy
  podobnej mocy.
- Nota Poujoulat o plastikowych przewodach spalinowych, klasa T120 (EN 14471), i instrukcja
  instalacji Wolf, w której ogranicznik temperatury spalin zadziała przy 110 °C. *Czytane w sieci
  (wyciągi z wyszukiwania).* Alarm spalin przy 100 °C.
- World Health Organization (2018). *WHO Housing and health guidelines*, rozdział 4 (NCBI
  Bookshelf NBK535294). W domu co najmniej 18 °C w sezonie grzewczym, silne zalecenie; cieplej
  dla starszych i chorych. *Czytane w sieci (wyciąg z wyszukiwania).* Ostrzeżenie o termostacie
  ściennym poniżej 18 °C.
- ASHRAE Guideline 36, Addendum y (2021), §5.21.11: stan usterki musi trwać przez opóźnienie
  alarmu, domyślnie 30 min, zanim pojawi się alarm, „by tłumić fałszywe alarmy”; wartości
  domyślne sprzyjają mniejszej liczbie fałszywych alarmów. Jedna przyczyna na długie palenie:
  inna zastępuje ją, gdy jest znajdowana bez przerwy przez 30 min.
- Siemens (2021). White paper *Alarm management* o ISA-18.2, s. 8: alarm migający przechodzi tam
  i z powrotem w krótkim czasie; opóźnienie wyłączenia, którego licznik rusza od nowa, gdy alarm
  wraca, zamienia go w jeden. *Czytane w sieci.* Trzymanie przyczyny długiego palenia to takie
  opóźnienie wyłączenia.

## Diagnoza kotła

Źródła wartości diagnozy — do I15.3 werdyktu sterowania (decyzja właściciela z
2026-11-30: „aktualizujemy zgodnie z publikacjami”). Prace wymienione wyżej są podane z autorem
i rokiem.

- GASTEC at CRE dla Energy Saving Trust (2009). *In-situ monitoring of efficiencies of
  condensing boilers and use of secondary heating*, raport końcowy GaC3563. Tabela 3 (s. 18) i jej
  model w załączniku B (s. 89): każdy start traci około 3,2 s pełnej mocy wejściowej kotła
  (przedmuch i rozpalanie), wobec palenia i jego 17 s rozpalania — 1,5 % przy 3 minutach, 4,1 %
  przy 1 minucie. Paliwo tracone na startach i palenia krótsze niż 3 minuty pokazane osobno.
- GASTEC at CRE, AECOM, EA Technology dla Energy Saving Trust (2010). *In-situ monitoring
  of efficiencies of condensing boilers – TPI control project extension*, GaC3700. TPI potrzebuje
  palenia co najmniej 10 minut (s. 63): 10-minutowe krótkie palenie.
- Liu, S. T. (2002). *Proposed revisions of part of the test procedures for furnaces and boilers
  in ASHRAE Standard 103-1993*, NISTIR 6913. National Institute of Standards and Technology.
  Amerykański test zakłada kocioł z najwyżej 2 cyklami na godzinę, 1,4 przy średnim obciążeniu
  sezonu, 9,7 minuty pracy (s. 4, 7): „mało startów” do 1,5 na godzinę, „częste” powyżej 3,
  10-minutowe krótkie palenie.
- U.S. Department of Energy (1997). Test procedures for furnaces and boilers, final rule.
  *Federal Register* 62(91), s. 26150. Kotły mają średnio 1,3 cyklu pracy na godzinę: „mało
  startów”.
- Bennett, Elwell, Oreszczyn (2019), wyżej. Około 4 startów na godzinę z grzaniem, mediana z
  brytyjskich domów, którą badanie uznaje za powód do niepokoju: „częste starty” powyżej 3.
- Bennett i Elwell (2020), wyżej. Stosunek mocy kotła do obciążenia projektowego powyżej 3
  kosztuje 6–9 %; przy zakresie modulacji 1:6 to najniższa moc równa połowie obciążenia
  projektowego: obciążenie poniżej mocy minimalnej staje się problemem.
- HEM-VAL-05 (2023), wyżej. Poniżej mocy minimalnej kocioł taktuje; duże straty przyszły z
  szybkim taktowaniem (73–83 % wobec 95 % przy modulacji, s. 12–13): obciążenie poniżej mocy
  minimalnej to problem tylko przy szybkim taktowaniu, w innym razie informacja.
- BRE (2017), wyżej. Oszczędności z kompensacji pogodowej „wynikają z niższej temperatury
  powrotu” (s. 10); mniejsze zużycie przez rzadsze taktowanie (s. 25); klasy regulacji dają
  1–4 % (s. 26): sterowanie zmienia głównie kondensację, a 1 % tracony na startach to problem.
- Nesta, University of Salford (2022). *Salford Energy House boiler flow temperature testing:
  initial report*.
  [nesta.org.uk](https://www.nesta.org.uk/report/salford-energy-house-boiler-flow-temperature-testing-initial-report-october-2022).
  Szybkie włączanie i wyłączanie przy zasilaniu 50 °C: niższa woda może dodać starty, gdy
  obciążenie jest poniżej mocy minimalnej kotła.
- Beizaee, A., Allinson, D., Lomas, K. J., Foda, E., Loveday, D. L. (2015). Measuring the
  potential of zonal space heating controls to reduce energy use in UK homes. *Energy and
  Buildings* 92, 29–44. Strefy oszczędziły gaz, a dzienna sprawność kotła spadła o 2,4 punktu:
  regulacja pokoi obniża obciążenie kotła.
- Olson, R., Schoenbauer, B. (2018). *Quality installation and retrocommissioning of
  high-efficiency condensing boilers*. Center for Energy and Environment, dla Minnesota
  Department of Commerce. Strojenie kotłów, które już kondensowały, dało 1,9 % (s. 8), „nie
  uzasadnione”; w pobliżu granicy 1 %.
- Arena, L. (2012). *In-field performance of condensing boilers*. Steven Winter Associates,
  spotkanie US DOE Building America. Kondensacja przez 59–69 % czasu z kompensacją pogodową,
  ponad 96 % po optymalizacji, zysk około 3 %: kotłowi, który kondensuje, zostaje niewiele.
- Arena, L. (2013). *Measure guideline: condensing boilers — control strategies …*. NREL, US DOE
  Building America. Punkty rosy według paliwa, 130 / 125 / 115 °F (54,4 / 51,7 / 46,1 °C): progi
  kondensacji gazu ziemnego, LPG i oleju.
- Butcher, T. A. (2004). *Hydronic baseboard thermal distribution system with outdoor reset
  control to enable the use of a condensing boiler*. Brookhaven National Laboratory. Z
  kompensacją pogodową kondensowało 96 / 90 / 80 % sezonowego obciążenia na gazie / propanie /
  oleju: „dobra kondensacja” od 90 / 85 / 75 %, około 6 punktów niżej.
- Department for Business, Energy and Industrial Strategy (2022). *Improving boiler standards and
  efficiency* (konsultacje).
  [GOV.UK](https://www.gov.uk/government/consultations/improving-boiler-standards-and-efficiency).
  Powrót poniżej punktu rosy, około 55 °C, „przez większą część roku” (s. 15): próg gazu i „mało
  kondensacji” poniżej połowy czasu.
- BRE dla Department for Business, Energy and Industrial Strategy (2023). *The Government's
  Standard Assessment Procedure for Energy Rating of Dwellings*, SAP 10.2, tabele D1–D3
  (s. 58–60). Sprawność kotła według projektowej temperatury powrotu i paliwa: średni powrót
  pokazany obok udziału kondensacji.
- Loughborough University i inni dla Department for Business, Energy and Industrial Strategy
  (2022). *Technical Evaluation of SMETER Technologies (TEST)*. W ślepej próbie mierników strat
  ciepła metoda 7-dniowa rozrzucała się o ±33 %, 21-dniowe o 15–28 % (s. 92): diagnoza z mniej niż
  21 dni z ogrzewaniem jest wstępna.
- Landry, R., Sui, D., Quinnell, J., Lutz, A. (2016). *Commercial condensing boiler
  optimization*. Center for Energy and Environment, dla Minnesota Department of Commerce. Wyniki
  w pasmach temperatury zewnętrznej co 5 °F, ważone godzinami typowego roku (s. 21): pasma
  temperatury zewnętrznej diagnozy, każde ważone godzinami sezonu.
- Rozporządzenie delegowane Komisji (UE) nr 811/2013, załącznik VII, tabela 12, „European
  reference heating season under average, colder and warmer climate conditions”, i rozporządzenie
  Komisji (UE) nr 813/2013, załącznik I. 4 910 godzin klimatu przeciętnego od −10 do +15 °C:
  sezon, do którego diagnoza waży swoje pasma, dopóki nie zachowa pełnego roku dni. Z obciążeniem
  częściowym: w sezonie 30 % czasu grzania poniżej mocy minimalnej odpowiada mocy minimalnej około
  0,3 obciążenia projektowego (wyliczone); udział z jednego miesiąca może różnić się od sezonowego
  dwukrotnie, więc obciążenie ocenia się ze wszystkich zachowanych dni.

## Bezpieczeństwo i jakość danych

- Adnan, N. A. (2013). *Performance assessment and systematic design of industrial alarm systems*.
  Praca doktorska, University of Alberta.
  [doi:10.7939/R3930P582](https://doi.org/10.7939/R3930P582). Opóźnienia potwierdzenia i strefy
  nieczułości: opóźnienia alarmów, powrót połączenia.
- Chen, W., Toueg, S., Aguilera, M. K. (2002). On the quality of service of failure detectors.
  *IEEE Transactions on Computers* 51(5). Szybkość wykrycia awarii a fałszywe alarmy: utrata
  połączenia z kotłem.
- The OpenTherm Association (2003). *OpenTherm Protocol Specification* v2.2. Odstęp między
  wiadomościami mastera.
- EEMUA 191, *Alarm systems – a guide to design, management and procurement*, wyd. 4 (2024).
  Histereza alarmów.
- Theben (2022). *KNX Handbuch EU 1 KNX*, s. 14, 32. Temperatura zewnętrzna wysyłana po magistrali
  jest nadzorowana przez 5 do 60 minut, co najmniej dwa razy dłużej niż jej cykl wysyłania, potem
  uznana za utraconą i rusza program awaryjny: utrzymanie temperatury zewnętrznej przez 1 godzinę,
  zgłoszenie naprawy po 15 minutach.
- Viessmann. *Fehlercodes für Vitodens 200-W und 300-W* (strona kodów błędów), kody 10, 18, 19: przy
  uszkodzeniu czujnika zewnętrznego albo utracie łączności czujnika radiowego kocioł od razu
  reguluje według 0 °C na zewnątrz. Danfoss (2021). *ECL Comfort 210/296/310, aplikacja
  A231/A331*, AQ000086469805en, s. 25: 0 °C przy braku lub zwarciu czujnika. tekmar. *Mixing
  Control 360*, D 360, s. 19: 0 °C. Siemens. *RVL470, dokumentacja podstawowa*, s. 11: stałe 0 °C i
  sygnał błędu. Żaden producent nie trzyma odczytu przez godziny: utrzymanie temperatury
  zewnętrznej; większość przyjmuje 0 °C, czego ta wtyczka nie robi (mroźny dzień).
- Buderus (2012). *Logamatic 4321/4322 Serviceanleitung*, 6 720 803 705, §23 s. 54 i §8.1 s. 18:
  przy uszkodzeniu czujnika przyjmowana jest minimalna temperatura zewnętrzna (domyślnie −10 °C).
  Remeha (2021). *Servicehandleiding Tzerra Ace*, 7680249 v.05, s. 15, 19: bez czujników górny
  punkt krzywej (CP010). Punkt projektowy przy utracie temperatury zewnętrznej: wartość na mroźny
  dzień przy −15 °C.
- Stiebel Eltron (2020). *EAC 5 charge controller, operation and installation*, s. 10, 60: po utracie
  czujnika i prognozy efektywna temperatura zewnętrzna zapisywana co 24 godziny. Średnia z
  ostatniej doby po utrzymaniu.
- Carbon Trust (2010). *Degree days for energy management*, CTG004. Brytyjskie stopniodni liczy
  się od podstawy 15,5 °C dla większości budynków: powyżej niej ogrzewanie nie jest potrzebne.
  Odczyt zewnętrzny na tym poziomie lub wyżej przez całą dobę, gdy dom prosi o ciepło, nie
  pochodzi z zewnątrz (I19.11).
- IES. *Table 12: winter design temperatures and air changes*, pomoc VE 2024
  ([help.iesve.com](https://help.iesve.com/ve2024/table_12_winter_design_temperatures_and_air_changes.htm)).
  Mieszkania: pokoje dzienne 21 °C, sypialnie 18 °C, łazienki 22 °C: po 2 K w obie strony od
  środka zakresu, więc termometr pokoju pokazuje do 3 K od średniej pokoi: pasmo
  czujnika wewnętrznego wybranego jako zewnętrzny (I19.11).

## Kocioł i regulatory pokoi

- Hägglund, T., Åström, K. J. (2000). Supervision of adaptive control algorithms. *Automatica*
  36(8), 1171–1180.
  [doi:10.1016/S0005-1098(00)00026-1](https://doi.org/10.1016/S0005-1098(00)00026-1). Nauka
  wstrzymana tylko wtedy, gdy regulator prosi o wejście, którego nie dostaje: „Nie daje ciepła”.
- Veronesi, M., Visioli, A. (2008). A technique for abrupt load disturbance detection in process
  control systems. 17th IFAC World Congress.
- Ramadane, M., Bohnet, M. (2026). Preventing parasitic learning in online identification of
  building RC thermal models. *Energy and Buildings* 369, 117997.
  [doi:10.1016/j.enbuild.2026.117997](https://doi.org/10.1016/j.enbuild.2026.117997).
  Niezmierzone zyski ciepła wchłaniane przez model pokoju.

## Wietrzenie i okna

- Umweltbundesamt (niemiecki Urząd Środowiska). Właściwe wietrzenie w domu: przy zimnej pogodzie
  krótkie, intensywne wietrzenie, około 5 minut na pokój, dwa lub trzy razy dziennie; sypialnia,
  kuchnia i łazienka 5–10 minut; stałe uchylenie okna jest zimą nieodpowiednie. Temperatura
  pokoju spada o kilka stopni i szybko wraca. Okno otwarte dłużej niż 10 minut wykracza poza tę
  poradę: pauza długiego palenia przy otwartym oknie.
  [umweltbundesamt.de/node/83438](https://www.umweltbundesamt.de/node/83438),
  [plakat „Richtig lüften”](https://www.umweltbundesamt.de/system/files/medien/2294/dokumente/poster_richtigluften_uba_a3_cc.pdf).
- Umweltbundesamt. Właściwe wietrzenie w szkołach: zimą 3–5 minut co 20 minut.
  [umweltbundesamt.de/richtig-lueften-in-schulen](https://www.umweltbundesamt.de/richtig-lueften-in-schulen).
  Nie służy do żadnej wartości; pokazuje ten sam rząd wielkości.

## Postoje, przerwy i dziennik

Czytane dla kroku I20 ([plan](../../en/development/plans/plan-0.2-i20.md)), według zasady właściciela
z 2026-12-06: tak, jak mówią publikacje.

- Department for Energy Security and Net Zero (2023), *Lab testing – boiler cycling*, wyżej, s. 4:
  kocioł zaczyna taktować, gdy zapotrzebowanie spada poniżej jego mocy minimalnej. Zgaśnięcie
  płomienia, gdy ciepło jest nadal potrzebne, to taktowanie kotła, nigdy postój (I20.1, I20.2).
- Bennett, Elwell, Oreszczyn (2019), wyżej: automatyka kotła kończy palenie, zanim zapotrzebowanie
  zostanie zaspokojone, gdy woda dochodzi do maksimum (s. 15); blokada taktowania ogranicza czas
  między startami (s. 4). Czas blokady kotła w okresie postoju (I20.1).
- Energy Saving Trust, GASTEC at CRE (2009), *In-situ monitoring*, faza 1, wyżej, s. 79: kocioł taktujący na własnym termostacie,
  gdy termostat pokojowy woła — taktowanie przy trwającym wołaniu (I20.2).
- Gritzki i inni (2021), wyżej: wzór potęgowy z EN 442, moc grzejnika maleje wraz z nadwyżką
  temperatury wody nad pomieszczeniem. Gdy pomieszczenie jest niedogrzane, a kocioł taktuje przy
  wezwaniu, grzejniki przy tej temperaturze wody nie odbiorą mocy minimalnej kotła: woda za
  zimna, obok DESNZ (2023, s. 4) wyżej (I20.2).
- BRE (2017), wyżej, s. 15: TPI zmienia czasy włączenia i wyłączenia w stałym okresie cyklu; s. 34:
  6 cykli na godzinę. Honeywell (2008), *DT90*, wyżej, s. 6: 6 na godzinę dla gazu. Przerwa w
  wołaniu dłuższa niż jeden okres to postój; co najmniej 10 minut (I20.1, I20.2).
- Liu, S. T. (2002), NISTIR 6913, wyżej, s. 19: temperatura punktu równowagi z ASHRAE 103, powyżej
  której kocioł na mocy minimalnej pokrywa zapotrzebowanie — granica zaznaczona wśród przedziałów
  temperatury zewnętrznej (I20.2).
- Landry i in. (2016), wyżej, tabela 4: czas palenia i cykle na godzinę według przedziałów
  temperatury zewnętrznej — przerwy liczone według przedziałów (I20.2).
- Siemens (2021), white paper *Alarm management*, wyżej, s. 14: statystyki alarmów wymagają czasu
  trwania alarmu i czasu między alarmami — początek i koniec każdego alarmu w dzienniku, z czasem
  trwania (I20.5).
- Sensirion. Strony produktów *SHT40* i *SHT30-DIS-B*: wilgotność względna ±1,8 % i ±2 % typowo
  ([SHT40](https://sensirion.com/products/catalog/SHT40),
  [SHT30-DIS-B](https://sensirion.com/products/catalog/SHT30-DIS-B)). Aqara. *Czujnik temperatury i
  wilgotności WSDCGQ11LM*, dane techniczne: ±3 %
  ([aqara.cn](https://aqara.cn/us/product/temperature-humidity-sensor/specs)). Wzrost o ponad
  dwukrotność największej, 6 punktów w ciągu godziny, jest wskazany w uzasadnieniu długiego
  palenia (I20.4).
- Menon, R., Porteous, C. (2012). *Design Guide: Healthy Low Energy Home Laundering*. MEARU, The
  Glasgow School of Art, s. 11: jedno pranie suszone w pokoju oddaje 2–2,5 l wody — suszenie wśród
  ogólnych przyczyn, które wskazuje uzasadnienie (I20.4).
- Vaillant. *VRC 470*, wyżej: „minimum flow temperature” (minimalna temperatura zasilania) — nazwa
  czujnika, który proponuje najniższą wodę krzywej na łagodną pogodę (I20.6).
