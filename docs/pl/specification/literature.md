# Literatura

Źródła, na których opierają się reguły Smart Boilera i poprawki kroku I13
([plan](../../en/development/plans/plan-i13-literature.md), tylko po angielsku), wyłącznie jako
odnośniki: pliki nie są trzymane w repozytorium. Przy każdej pozycji: co wtyczka z niej bierze.

## Temperatura wody

Korekta komfortu nie jest oferowana w tej wersji (powód podaje zakres); pozycje niżej, które ją
nazywają, zostają jako źródła jej projektu.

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
  Filtr należy do budynku, jeden dla każdego obiegu (§6.23.20 „Building model”, s. 437–438): jedna
  średnia temperatury zewnętrznej dla domu (I28.2).
- Kull, T. M., Simson, R., Thalfeldt, M., Kurnitski, J. (2017). Influence of time constants on
  low energy buildings' heating control. 11th Nordic Symposium on Building Physics, *Energy
  Procedia* 132, 75–80. [doi:10.1016/j.egypro.2017.09.640](https://doi.org/10.1016/j.egypro.2017.09.640).
  Stałe czasowe od 1,9 do 94 godzin, zależne od odbiornika ciepła, budynku i metody, do strojenia
  regulacji pokojowej. Nie zajmuje się wejściem zewnętrznym krzywej grzewczej: od I28 średnia
  temperatury zewnętrznej opiera się na stałych czasowych budynku u producentów i na Kull i in.
  (2020), niżej. *Czytane ponownie dla I28 online (tylko streszczenie).*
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
  jej 1 K na minutę; żaden z tych trzech nie ma domyślnej wartości dla domów. Siemens (2002).
  *QAA73.110 room unit for OpenTherm boilers*, s. 16 i 49: jedyna znaleziona wartość domyślna,
  ograniczenie wzrostu nastawy zasilania włączone fabrycznie, 5 K na minutę (do ustawienia od 0
  do 15 K na minutę, tylko wzrost). Gdy wtyczka podnosi wodę od razu dla obiegu, który zaczyna
  wołać, mieści się blisko tej wartości. Producenci ograniczają tylko wzrost i
  nie podają powodu, by spadek był natychmiastowy: wtyczka spowalnia też spadek, to jej własny
  wybór z symulacji (1,27 razy więcej startów niż własna regulacja kotła z rampą w obie strony
  wobec 1,46 razy tylko przy wzroście, korekta komfortu włączona, dobowe wahanie przy −5 °C;
  zmierzone 30.11.2026 przy 30-sekundowym wstrzymaniu na „off” VT, przed I17.1; 1,27 stoi teraz
  tylko w komentarzu w `tests/sim/test_control_loop.py`, 1,46 nie ma już w tym pliku; od
  2-minutowego wstrzymania z I17.1 ten sam przypadek daje 0 do 0,05, granice testu).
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
  duńskich domów (temat, nie tytuł). arXiv:2503.22321, preprint. Ważenie tego, co o domach wiadomo
  z góry, razem z dniami: wstępne straty ciepła i próg grzania (W34).
- Department for Energy Security and Net Zero (2026). *Smart Meter Enabled Thermal Efficiency
  Ratings (SMETER)*: przewodnik, studia przypadków i podstawy.
  [GOV.UK](https://www.gov.uk/government/publications/smart-meter-enabled-thermal-efficiency-ratings-smeter-strategic-guide).
- Hanmer, C. i inni (2026). *Buildings & Cities* 7(1), 176–195.
  [doi:10.5334/bc.670](https://doi.org/10.5334/bc.670).
- IEA EBC Annex 71 (2021). *Building energy performance assessment based on in-situ
  measurements*. Najwyżej około ±15 % dla zmierzonych strat ciepła: dolna granica zakresu.
- Meng, Q., Mourshed, M., Wei, S. (2018). Regresja z punktem zmiany dla temperatury bazowej
  ogrzewania budynku (temat, nie tytuł). *IEEE Access*. Próg grzania wyznaczany z dni.
- Manfren, Liao, Nastasi (2026). *Applied Energy* 404 (tytułu nie zapisano). Analityczna regresja
  z punktem zmiany dla zużycia energii przez budynek: modele trójparametrowe dla ogrzewania i dla
  chłodzenia oraz pięcioparametrowy. Razem z Meng i in. (2018): próg grzania wyznaczany jako punkt
  zmiany dziennej energii względem temperatury zewnętrznej (`core/building.py`). *Czytane dla
  I13.4 online (tylko streszczenie, z podsumowania wyszukiwarki); pełnego tekstu nie czytano.*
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
  ostrzeżenie o zabrudzeniu oceniane w jednym paśmie modulacji. Ta sama instrukcja, d.18 (s. 40):
  tryb pompy, 1 „Comfort” (wartość fabryczna) to pompa pracująca bez przerwy, 3 „Eco” to pompa
  pracująca z przerwami; start idzie tak: wentylator, pompa, zapłon (S.01 do S.03, s. 42).
  Weil-McLain (2023). *NURO boiler controller, advanced manual*, SVF-725-3000: po zatrzymaniu
  przez temperaturę pompa pracuje swój czas po (0–300 s), potem kocioł czeka w stanie gotowości,
  aż skończy się jego czasomierz blokady taktowania. Bosch ZBR 16-3 (manualslib.com, strona 67):
  tryby pompy, jeden z nich ciągły. *Czytane online.* To, czy pompa stoi w oczekiwaniu kotła,
  zależy od producenta i ustawienia, więc rozstrzygnąć może tylko sygnał samej pompy: przerwy,
  które kocioł robi sam, i sygnał pompy, któremu wierzy się dopiero po tym, jak widziano ją
  pracującą po spalaniu.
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
- Siegenthaler, J. *Modern Hydronic Heating* oraz jego felieton w *PM Engineer*, październik 2019
  ([pmmag.com](https://www.pmmag.com/ext/resources/PM/2019/October/014-020-1019-Siggy.pdf));
  prasa branżowa o punkcie bez zmiany ciśnienia
  ([heatinghelp.com](https://heatinghelp.com/systems-help-center/the-point-of-no-pressure-change/),
  [Contractor](https://www.contractormag.com/management/article/20881400/what-is-the-point-of-no-pressure-change-and-why-should-you-care)).
  Tam, gdzie naczynie wzbiorcze łączy się z obiegiem, ciśnienie nie zmienia się po starcie pompy;
  za pompą rośnie mniej więcej o jej wysokość podnoszenia — 4 m to około 0,4 bar —, przed nią może
  spaść. *Czytane w sieci (wyciągi z wyszukiwania).* Trend ciśnienia porównuje osobno chwile
  z pracującą i ze stojącą pompą, niezależnie od tego, w którą stronę zmienia się odczyt czujnika
  kotła (I31.10).
- EN 12828, *Instalacje ogrzewcze w budynkach — projektowanie wodnych instalacji centralnego
  ogrzewania*, jej załącznik o naczyniu wzbiorczym, z porównaniem z BS 7074 w CIBSE Journal
  ([cibsejournal.com](https://www.cibsejournal.com/technical/beware-double-standards-pressurisation-design-and-expansion-vessel-sizing/))
  i doborem naczynia z prawa Boyle'a u Siegenthalera
  ([pmmag.com](https://www.pmmag.com/articles/106103-john-siegenthaler-why-geothermal-earth-loops-need-expansion-tanks)).
  O ile ciśnienie rośnie z temperaturą wody, zależy od ilości wody w instalacji i od naczynia: nie
  ma stałej wartości bar na kelwin. *Czytane w sieci (wyciągi z wyszukiwania).* Nachylenie jest
  wyliczane z odczytów każdej instalacji.
- Worcester Bosch. *How often should I need to top up the pressure in the heating system?* (FAQ,
  [worcester-bosch.co.uk](https://www.worcester-bosch.co.uk/support/troubleshooting/faqs/home-heating-faqs/how-often-should-i-need-to-top-up-the-pressure-in-the-heating-system));
  Ageas. *Everything about boiler pressure*. 1–1,5 bar na zimno; dolewanie raz lub dwa razy w roku
  jest normalne; wzrost o ponad 1 bar po nagrzaniu oznacza, że naczynie trzeba dopompować.
  *Czytane w sieci (wyciągi z wyszukiwania).* Spadek o ponad 0,2 bar w ciągu kilku dni to dużo
  więcej niż normalny ubytek; zdrowa instalacja rośnie najwyżej o około 0,02 bar/K, więc granica
  nachylenia 0,05 bar/K odrzuca tylko dopasowanie bez sensu.
- Patenty o wykrywaniu wycieków w zamkniętych instalacjach wodnych: US 10677674, US 11293170,
  US 12000600 (wczesne wykrycie utraty płynu) i US 12590711 (dolewana woda śledzona pod kątem
  wycieków). Przebieg ciśnienia oglądany mniej więcej raz na dobę, by ocenić tempo wycieku; utrata
  pół litra może zbić ciśnienie w domowej instalacji poniżej minimum. *Czytane w sieci (wyciągi
  z wyszukiwania).* Szybki wyciek to sprawa alarmu „dolej wody”; trend służy powolnym, przy których
  doba czy dwie opóźnienia niewiele zmienia.
- Tartakovsky, A., Nikiforov, I., Basseville, M. (2014). *Sequential Analysis: Hypothesis Testing
  and Changepoint Detection*. CRC Press; za Basseville, M., Nikiforov, I. (1993). *Detection of
  Abrupt Changes: Theory and Application*. Prentice Hall. Dłuższe okno albo wyższy próg dają mniej
  fałszywych alarmów i późniejsze wykrycie. *Czytane w sieci (wyciągi z wyszukiwania).* Okno
  ostatnie trendu ciśnienia rośnie do 72 h i wymaga co najmniej 15 próbek: na historii
  prawdziwego kotła 10 próbek fałszywie ostrzegało przez 45 godzin (I31.10).
- ISA-18.2, *Management of Alarm Systems for the Process Industries*: alarm „wyłączony z założenia”
  (suppressed by design), wśród nich taki, który w danym trybie pracy nie ma sensu (alarmy zależne
  od stanu) — to osobny stan, a nie normalny; tak opisują to white paper Siemensa wyżej i *InTech*
  ISA (styczeń 2019, „Applying alarm management”). Schein, J., Bushby, S. T., Castro, N. S., House,
  J. M. (2006). A rule-based fault detection method for air handling units. *Energy and Buildings*
  38(12), 1485–1492 (APAR z NIST), oraz wykrywanie usterek w ASHRAE Guideline 36: tryb pracy
  wybiera reguły usterek, które są sprawdzane. *Czytane w sieci (wyciągi z wyszukiwania).* Dryf
  histerezy „nie dotyczy”, gdy palenia kończą się z wezwaniem, a zakładka Stan pokazuje alarm, który
  nie dotyczy, osobno od tych bez problemu, z powodem (I31.10).
- GASTEC at CRE (2009), *In-situ monitoring*, wyżej, s. 79, i BRE (2017), wyżej, s. 25: kocioł
  taktujący na własnym termostacie, gdy termostat pokojowy woła — przerwy, które mierzy dryf
  histerezy —, i mniej taktowania przy krzywej grzewczej: niewiele takich przerw pod sterowaniem
  jest spodziewane (I31.10).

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
  kondensacji gazu ziemnego, LPG i oleju. Progi wtyczki, 55 / 51 / 47 °C, opierają się
  na białej księdze Boscha (55,6 / 51,4 °C i olej) oraz, dla gazu, na BEIS (2022), niżej; progi
  Areny zgadzają się z nimi w granicach 1 K.
- EN 15502-1, europejska norma dla gazowych kotłów grzewczych (część 1: wymagania ogólne i
  badania). Wtyczka nic z niej nie oblicza: tekst formularza o ostrzeżeniu spalin każe porównać je
  z wartością z karty katalogowej przy pełnej mocy dla wody 80/60 °C (`config.py`). Wodę badawczą
  80/60 °C wzięto z kart katalogowych kotłów i z komentarza w kodzie, nie z tekstu samej normy,
  którego nie czytano (płatna).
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
- U.S. Integrated Ocean Observing System (2020). *Manual for Real-Time Quality Control of In-situ
  Temperature and Salinity Data*, v2.1, test 8 „Flat Line Test”, s. 19: każdy nowy odczyt jest
  oznaczany, dopóki powtarza poprzednie w granicach tolerancji, więc ustalenie trwa tak długo jak
  wartość, a kończy je pierwszy odczyt poza tolerancją, bez pytania drugiego źródła. Norma dla
  wody morskiej, użyta przez analogię; pasmo 0,1 K jest własne wtyczki. Czujnik uznany za
  zawieszony zostaje pominięty, dopóki jego odczyt się nie ruszy.
- U.S. Integrated Ocean Observing System (2020). *Manual for the Use of Real-Time Oceanographic
  Data Quality Control Flags*, v1.2: „nie oceniono, niedostępne lub nieznane” to osobna flaga,
  różna od „pass”. Brak werdyktu to nie jest zgoda: brak albo nieudane sprawdzenie nie przywraca
  czujnika.
- Carbon Trust (2010). *Degree days for energy management*, CTG004. Brytyjskie stopniodni liczy
  się od podstawy 15,5 °C dla większości budynków: powyżej niej ogrzewanie nie jest potrzebne.
  Odczyt zewnętrzny na tym poziomie lub wyżej przez całą dobę, gdy dom prosi o ciepło, nie
  pochodzi z zewnątrz (I19.11).
- IES. *Table 12: winter design temperatures and air changes*, pomoc VE 2024
  ([help.iesve.com](https://help.iesve.com/ve2024/table_12_winter_design_temperatures_and_air_changes.htm)).
  Mieszkania: pokoje dzienne 21 °C, sypialnie 18 °C, łazienki 22 °C: po 2 K w obie strony od
  środka zakresu, więc termometr pokoju pokazuje do 3 K od średniej pokoi: pasmo
  czujnika wewnętrznego wybranego jako zewnętrzny (I19.11).
- Goldberg, D. (1991). What every computer scientist should know about floating-point
  arithmetic. *ACM Computing Surveys* 23(1), 5–48; podręcznik Stan, *Comparing floating-point
  numbers*
  ([mc-stan.org](https://mc-stan.org/docs/2_28/stan-users-guide/comparing-floating-point-numbers.html)),
  i porównywanie liczb w Boost.Math. Wynik jest zaokrąglany do najbliższej liczby binarnej, więc
  ścisłe porównanie rzadko jest dobre; przy znanej skali — tolerancja bezwzględna. *Czytane
  w sieci (wyciągi z wyszukiwania).* Zmiana trendu jest porównywana po zaokrągleniu do 6 miejsc po
  przecinku: zmiana równa granicy nigdy jej nie przekracza o resztę (I31.10).
- Home Assistant, integracja *Zigbee Home Automation*
  ([home-assistant.io/integrations/zha](https://www.home-assistant.io/integrations/zha/)):
  urządzenie bateryjne jest uznawane za niedostępne domyślnie po 6 godzinach; oraz Zigbee2MQTT,
  *Device availability*
  ([zigbee2mqtt.io](https://www.zigbee2mqtt.io/guide/configuration/device-availability.html)):
  25 godzin, i tylko gdy włączono jego sprawdzanie dostępności, domyślnie wyłączone. Rozładowana
  bateria zostawia ostatnią wartość na godziny, więc ostrzeżenie o czujniku zewnętrznym VT nie
  odróżni jej od stałej, zanim VT ograniczy ogrzewanie (W21).

## Kocioł i regulatory pokoi

- Hägglund, T., Åström, K. J. (2000). Supervision of adaptive control algorithms. *Automatica*
  36(8), 1171–1180.
  [doi:10.1016/S0005-1098(00)00026-1](https://doi.org/10.1016/S0005-1098(00)00026-1). Nauka
  wstrzymana tylko wtedy, gdy regulator prosi o wejście, którego nie dostaje: wtyczka publikuje
  sygnał „Nie daje ciepła”; użytkownik wybiera go w SmartPI jako „heating
  unavailable”. Co SmartPI z nim robi, to sprawa SmartPI: wersja 1.0 wstrzymywała naukę; od 1.1
  liczy, że przez ten czas nie dostarczono ciepła.
- KipK/vtherm_smartpi, zgłoszenie 51 (jego autor, od 2026-12-19 do 2026-12-29). Dla kotła, który
  czeka po każdym spalaniu: „A better signal is the pump stopping” — encja ma być włączona, gdy
  pompa stoi, a wyłączona, gdy jeszcze tłoczy ciepłą wodę; przy przerwach przez około 59 % czasu
  człon całkujący „almost never gets to work”, co „probably explains part of why” dwa pokoje
  zostają w nocy około 0,6 °C poniżej celu; kalibracja nie startuje przy tylu przerwach. *Czytane
  online.* Przerwy, które kocioł robi sam („Nie daje ciepła” włączony, gdy pompa stoi), i uczciwe
  zastrzeżenie, że zysk opiera się na danych tego autora.
- Veronesi, M., Visioli, A. (2008). A technique for abrupt load disturbance detection in process
  control systems. 17th IFAC World Congress.
- Ramadane, M., Bohnet, M. (2026). Preventing parasitic learning in online identification of
  building RC thermal models. *Energy and Buildings* 369, 117997.
  [doi:10.1016/j.enbuild.2026.117997](https://doi.org/10.1016/j.enbuild.2026.117997).
  Niezmierzone zyski ciepła wchłaniane przez model pokoju.
- U.S. Nuclear Regulatory Commission (2020). *Human-System Interface Design Review Guidelines*,
  NUREG-0700, Rev. 3, 1.1-15, 5.2-3, 5.2-4, 9.1-2 i 9.1-5: wyświetlacz pokazuje rzeczywisty stan
  urządzeń, osobno od tego, co jest żądane; nie daje fałszywego obrazu stanu instalacji; informacja
  niepotwierdzona jest pokazana jako taka; interfejs pokazuje stosowany proces i jego uzasadnienie,
  z ogólnym stanem na pierwszym miejscu i szczegółami piętro niżej. Wytyczne dla nastawni, użyte
  przez analogię do rysunku kotła: woda w ruchu nie jest rysowana, gdy każdy obieg jest znany jako
  zamknięty, a gdy obieg nie jest znany, jest rysowana jak dotąd. Użyte też dla powodu
  przytrzymania po „wyłącz” z VT: mówi, co wtyczka robi i dlaczego, a nie że VT prosi o ciepło, a
  długość przytrzymania zostaje w atrybucie obok.
- Vocke, H. (2018). *The Practical Test Pyramid*, martinfowler.com: testy przesuwa się w dół
  piramidy tak daleko, jak się da; testy od początku do końca są wolne, wymagają dużo utrzymania i
  bywają kapryśne; test wyższego poziomu obejmuje tylko to, czego niższe nie mogą. Użyte dla
  miejsca, w którym sprawdza się rysowane teksty: własne testy strony i testy w przeglądarce w CI
  sprawdzają, co strona rysuje z podanych stanów, a J4 na prawdziwej instancji sprawdza tylko, że
  prawdziwa wtyczka, VT i symulator te stany wytwarzają.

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
- Klemke, M., Saeb Gilani, B., Kriegel, M. (2016). Dynamic Simulation and Experimental Validation
  of Unsteady State Operation of Floor Heating Systems. W: *CLIMA 2016 – proceedings of the 12th
  REHVA World Congress*, tom 9, artykuł 228, rys. 4. Wychłodzony pokój nad tradycyjną wylewką
  osiąga 22 °C temperatury operatywnej po około 4,6 h przy wodzie 35 °C, po około 2,7 h przy 45 °C
  i po około 2 h przy 55 °C. Przyjęte: rząd wielkości odpowiedzi podłogi; najdłuższe 6 h czekania
  po zamknięciu okna w pokoju z ogrzewaniem podłogowym obejmuje najwolniejszy z tych przypadków,
  z zapasem.
  [vbn.aau.dk, artykuł 228](https://vbn.aau.dk/ws/portalfiles/portal/233778820/paper_228.pdf).
- Ning, B., Schiavon, S., Bauman, F. S. (2017). A novel classification scheme for design and
  control of radiant system based on thermal response time. *Energy and Buildings* 137.
  Systemy promieniujące z wbudowanymi rurami osiągają 95 % odpowiedzi powierzchni w 1–9 h.
  Przyjęte: ten sam zakres, jako sprawdzian 6 h. Czytane tylko we fragmencie, nie w całości.
  [escholarship.org/uc/item/2j75g92w](https://escholarship.org/uc/item/2j75g92w).

## Postoje, przerwy i dziennik

Czytane dla kroku I20 ([plan](../../en/development/plans/plan-i20-monitor.md)), według zasady
właściciela z 2026-12-06: tak, jak mówią publikacje.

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
  temperatury zewnętrznej (I20.2), oraz temperatura zewnętrzna, przy której szacunek minimalnej
  temperatury zasilania z mocy kotła odczytuje krzywą (W53).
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

## Obieg za zaworem mieszającym

Czytane dla kroku I28 ([plan](../../en/development/plans/plan-i28-mixing-control.md)), według zasady
właściciela z 2026-12-09: o wartościach decyduje literatura. Numery stron to numery drukowane.
Pozycja oznaczona *wyciąg* opiera się tylko na wyciągu z wyszukiwania albo ze strony, nie na
tekście samego źródła.

**Woda kotła przy kilku obiegach i zapas na mieszanie**

- Siemens (2014). *Albatros2 zone controller RVS46.., AVS75.., AVS37.., User Manual*,
  CE1U2353en, 2014-07-30. Linia 830/1130 „Mixing valve boost”, 5 K (0–50 K), s. 43, 74: „the
  value set here is added to the request”; linia 834, czas przebiegu siłownika, 120 s (30–873 s);
  linia 6110 „Time constant building”, 15 h (0–50 h), wśród linii regulatora, nie obiegu, s. 49,
  oraz „10 - 20 hours: This setting can be used for most types of buildings”, s. 103. Zapas 5 K;
  czas przebiegu zaworu; jedna średnia temperatury zewnętrznej dla domu.
  [assets.new.siemens.com](https://assets.new.siemens.com/siemens/assets/api/uuid:79e08242-2d5a-485d-834d-35811dbbb3f4/en-2014-07-30-user-manual-rvs46--.pdf)
- Siemens (2015). *LMS14 boiler management unit, User Manual*, CC1U7471en. §6.5.31, s. 165: zapas
  mieszacza „added to the heat request”; §6.12.5, s. 262: „A maximum selection is made between
  requests for heat received from the heating circuits”. Woda kotła to najwyższe roszczenie.
  *Czytane online (strony 165, 262, 437–438).*
- Brötje (2009). *System-Handbuch ISR-Plus*, wersja 01.09. Linia 830/1130 „Mischerüberhöhung”,
  5 K, s. 28, 125: wahania kotła pochłania mieszacz. Zapas 5 K.
- Buderus (2012). *Serviceanleitung Logamatic 4321/4322*, 6 720 803 705, wyżej. §11.22, s. 40:
  „Anhebung Kessel”, 5 K (0–20 K); §10.3.2–10.3.3, s. 30: wybieg pompy kotła i minimalny czas
  pracy palnika. Zapas 5 K.
- Buderus (2016). *Bedieneinheit EMS plus RC310, Installationsanleitung*, 6720864703 (2016/11).
  s. 17: „Mischeranhebung” 5 K (0–20 K), „Mischerlaufzeit” 120 s (10–600 s); s. 14–15: „Dämpfung”
  według rodzaju budynku, jedno ustawienie dla instalacji, zmiany działają „spätestens nach drei
  Stunden”; s. 16, 19: rodzaj odbiornika ciepła ustawia krzywą i jej maksimum — dla podłogówki
  domyślnie 48 °C —, a nie tłumienie. Zapas 5 K, czas przebiegu 120 s, jedna średnia temperatury
  zewnętrznej dla domu, 3 h bez podłogi.
  [meinhausshop.de](https://www.meinhausshop.de/media/pdf/meinhausshop-rc310installation.pdf)
- Buderus (2022). *Planungsunterlage Modulares Regelsystem Logamatic EMS plus*, 6 720 822 108,
  §2.3.5, s. 14: budynek opóźnia wahania temperatury zewnętrznej swoją pojemnością cieplną, więc o
  cieple potrzebnym pokojom decyduje wartość stłumiona. Tłumienie należy do budynku. *Czytane: ten
  rozdział.*
- Kromschröder (Elster). *E8 Heizungsregler, Bedienungs- und Installationsanleitung*, DE 0605.
  s. 17: nastawa kotła to najwyższe żądanie, obieg mieszany prosi o swoją wodę plus
  „Heizkurvenabstand”; s. 42–43: „KURVENABST” 5 K (0–50 K), na tolerancje czujników i straty do
  mieszacza; s. 45: pompy mają wybieg 5 min. Najwyższe roszczenie, zapas 5 K.
- Viessmann (2022). *Montage- und Serviceanleitung Vitodens 200-W Typ B2HA*, 5812676 DE 4/2022.
  s. 46, 66, kodowanie 9F: obieg niemieszany 8 K (0–40 K) ponad mieszane; s. 86: mieszacz
  zamykany przy usterce czujnika zasilania obiegu mieszanego. Najwyższe roszczenie; zakres zapasu.
- Wolf. *Montage- und Bedienungsanleitung Mischermodul MM*, 3061590_0809. s. 28: w pracy
  równoległej obowiązuje najwyższy żądany poziom; s. 29: maksimum kotła co najmniej maksimum
  obiegu mieszanego, jego zapas i różnica załączania palnika (HG08 ≥ MI02 + MI03 + HG01);
  s. 30–31: MI03 „Heizkurvenabstand” 10 K (0–30 K), MI02 maksimum obiegu mieszanego 50 °C, które
  nie zastępuje termostatu maksymalnego; s. 32: MI07 pasmo proporcjonalności 12 K, bez impulsów
  poniżej 1 K; s. 7: bez termostatu maksymalnego usterka modułu może popękać podłogę, a w centrali
  kondensacyjnej ogranicznik blokuje kocioł. Najwyższe roszczenie, sprawdzenie zapasu, drugi
  stopień dla zaworu, który się nie zamyka, strefa nieczułości.
- Weishaupt (2012). *Montage- und Betriebsanleitung WCM-FS 2.0 und WCM-EM 2.1*, 83277501
  3/2012-10. §6.5.16, s. 57: „Kess-MK Überh” 2 K (0–20 K) na straty w rurach; za dużo kosztuje
  kondensację. Koszt zapasu.
- Vaillant. *VRC 700/4 installation instructions*, 0020200781_02. §8.6.10, s. 12, i tabela, s. 27:
  nadwyżka temperatury 0 K (0–30 K); poza okresami czasowymi pompa obiegu wyłączona, a jego
  mieszacz zamknięty. Zakres zapasu; zawór zamknięty, gdy obieg o nic nie prosi.
- ASHRAE (2021). *Addendum y to ASHRAE Guideline 36-2018*, wyżej. §5.21.2.2–5.21.2.3, s. 6:
  instalacja włączana po 15 min wyłączenia, wyłączana po 15 min pracy i 3 min przy pomijanej liczbie
  żądań lub poniżej. Opóźnienie przed porzuceniem roszczenia: podtrzymanie przez 15 minut albo jeden
  cykl VT, własna wartość wtyczki.

**Jedna temperatura zewnętrzna dla domu**

- Siemens (2000). *RVA63.242, RVA53.242 Kessel- und Heizkreisregler, Basisdokumentation*,
  CE1P2373D, 1.3. s. 29, ustawienie 113 „Gebäudebauweise”: jedno ustawienie dla obu obiegów;
  §6.7–6.8, s. 211–212: stłumiona temperatura zewnętrzna mieszana z bieżącą pół na pół (budynek
  ciężki) albo trzy do jednego (lekki). Tłumienie należy do budynku i działa tak samo w obie strony.
  [meinhausshop.de](https://meinhausshop.de/media/pdf/316132_regelung_siemens_rva63.242_bedienungsanleitung.pdf)
- Siemens (2007). *Synco 700 Modular Heating Controller RMH760B, Basic Documentation*,
  CE1P3133en, §9.5.1–9.5.2, s. 124–125: stała czasowa budynku, 20 h (0–200 h), i „proportion of
  windows”, 50 %, ustawiane dla każdego obiegu — nadal jako wartość budynku. *Czytane online; tekst
  strony był częściowo pomieszany.*
- Viessmann (2019). *Montage- und Serviceanleitung Vitotronic 200-H, Typ HK1B und HK3B*, 5727230
  DE 10/2019. s. 39, kodowanie 90 w grupie ogólnej, nie obiegu: 21,3 h (10 min do 33 h); s. 48, 60:
  stłumiona temperatura zewnętrzna odwzorowuje stygnięcie przeciętnego budynku. Jedna średnia
  temperatury zewnętrznej dla domu.
- Kull, T. M., Thalfeldt, M., Kurnitski, J. (2020). PI parameter influence on underfloor heating
  energy consumption and setpoint tracking in nZEBs. *Energies* 13(8), 2068.
  [doi:10.3390/en13082068](https://doi.org/10.3390/en13082068). §2.1, s. 3: stałe czasowe około
  12 h dla obniżeń i około 100 h dla całego budynku, „mainly due to the concrete floor and highly
  insulated building envelope”. Dom z jastrychami jest powolny: 12 h dla całego domu. *Czytane:
  §1–2.1.*

**Pętla zaworu mieszającego i jej zapisy**

- Siemens (2000). *RVL470/RVL469 Basic Documentation*, CE1P2522E, 2.1, §9.2–9.5, linie 81–87:
  trójpunktowy regulator PI zasilania, pasmo Xp 32 K, czas całkowania Tn 120 s przy siłowniku
  120 s; po impulsach w jedną stronę przez pięć czasów przebiegu kolejne są blokowane; „These
  limitations cannot be used as safety functions.” Wzmocnienie i czas całkowania pętli. *Wyciąg
  (manualslib, strony 37–39).*
- Danfoss (2022). *Operating Guide ECL Comfort 210/296/310, application A230*,
  AQ163786479450en-010901. s. 25: czujnik niepodłączony albo zwarty zamyka zawór; s. 28: bez
  bieżącej wartości zasilania zawór się zamyka; lista parametrów: Xp 120 K, Tn 50 s, czas przebiegu
  60 s, strefa nieczułości 3 K; alarm 1–30 K powyżej żądanego zasilania po 10 min. Zawór
  zamykany przy utraconym czujniku; strefa nieczułości; próg zmiany zapisu.
- Danfoss (2021). *Operating Guide ECL Comfort 110, application 130*, AQ188586469712en-010801,
  s. 25–27: długi czas całkowania dla „a slow but stable reaction”; czas przebiegu z kąta obrotu i
  prędkości siłownika. Czas całkowania 240 s, strona ostrożna.
- Elster Kromschröder (2013). *Heizungsregler Lago 0321*, 06.13, §5.7–5.8: maksimum obiegu
  mieszacza ustawiane według danych producenta podłogi; dynamika mieszacza, otwieranie 16 i
  zamykanie 12 (5–25) — zamykanie szybsze —; próbkowanie 100 s; ograniczenie czasu ruchu w jedną
  stronę. Zamykanie szybsze niż otwieranie.
- ESBE. *Controller Series 90C, instruction*, 98140423 B. Siłownik 120 s na 90°; maksymalne
  zasilanie 45 °C (30–105 °C) — powyżej obieg wyłączony, aż woda spadnie poniżej; dodatkowy
  termostat ograniczający szeregowo z pompami „for safety”; reakcja mieszacza aktualizowana raz na
  minutę. Proponowane 45 °C dla podłogi, ponowne otwarcie przy maksimum, wymagany ogranicznik.
- ESBE. *Controller Series CRC110, technical description*, A: czas przebiegu siłownika 30 s przy
  największej prędkości; siłowniki trójpunktowe ESBE ARA600 30, 60, 120 albo 240 s na 90°
  (*wyciąg*). Czasy przebiegu siłowników.
- tekmar. *354 mixing control*, data brochure D 354, s. 11: zwarcie albo przerwa czujnika zasilania
  zamyka zawór mieszający. Zawór zamykany przy utraconym czujniku. *Wyciąg (cytowany na Heating
  Help, 2018).*
- Bosch Thermotechnik / Buderus (2022). *Logamatic MM100 Installationsanleitung*, 6721842828
  (2022/07), s. 3–5, 10: ogrzewanie podłogowe tylko z dodatkowym ogranicznikiem temperatury, który
  odcina pompę obiegu; przy usterce mieszacz ustawiany w stałym położeniu. Wymagany ogranicznik;
  dlaczego wtyczka zamyka zawór zamiast zostawić położenie.
- Viessmann. *Fehlercodes Vitodens 200-W und 300-W*, wyżej: kody 40, 44, 48 i 4C, zwarcie albo
  przerwa czujnika zasilania obiegu mieszanego: „Mischer wird zugefahren”. Zawór zamykany przy
  utraconym czujniku.
- Viessmann. *Anlagenbeispiel Vitocal 200-A/200-S, Heizkreise mit und ohne Mischer*,
  4804107_2108_02: obiegi podłogowe muszą mieć ogranicznik temperatury maksymalnej. Wymagany
  ogranicznik.
- ESPHome. *Preferences component* ([esphome.io](https://esphome.io/components/preferences/)):
  zapisane wartości trafiają do flash domyślnie najwyżej raz na minutę, przeciw zużyciu. Zwykłe
  zapisy napędu A najwyżej raz na minutę.
- Caparroz, M., Soltesz, K., Hägglund, T., Guzmán, J. L. (2026). Anti-windup in PID control:
  review, analysis, and new tuning directions. arXiv:2606.01959, preprint. Całkowanie warunkowe i
  przyrostowy PI jako standardowe odpowiedzi na nasycenie całki. Przyrostowa pętla napędu B.
- Åström, K. J., Hägglund, T. (2006). *Advanced PID Control*. ISA, rozdz. 3: nasycenie całki;
  algorytmy przyrostowe dla siłowników z silnikiem. Przyrostowa pętla napędu B. *Nie czytane
  ponownie dla I28.*
- Skogestad, S. (2003). Simple analytic rules for model reduction and PID controller tuning.
  *Journal of Process Control* 13(4), 291–309.
  [doi:10.1016/S0959-1524(02)00062-8](https://doi.org/10.1016/S0959-1524(02)00062-8). Reguły SIMC:
  zgrubne wzmocnienie 2,5–5 % na K dla pętli mieszania. *Nie czytane ponownie dla I28.*
- IEC 60751, czujniki platynowe: klasa B w granicach ±(0,3 + 0,005·|t|) °C, około ±0,5 K przy
  40 °C — 2 K powyżej maksimum to nie błąd czujnika. *Nie czytane ponownie dla I28.*

**Ochrona podłogi**

- CEN. EN 1264-4:2021, *Water based surface embedded heating and cooling systems — Part 4:
  Installation*, §4.2.2.5.1 „Safety”: urządzenie bezpieczeństwa, niezależne od sterownika i
  działające bez zasilania elektrycznego, odcina ciepło obiegu podłogi. Wymagany ogranicznik.
  *Czytane w bezpłatnym podglądzie projektu końcowego, kSIST FprEN 1264-4:2021; numer punktu w
  wydanej normie może być inny.*
- DIN 18560-2 z EN 1264-4, w streszczeniu Baunetz Wissen, *Estrichkonstruktion: Heizestrich*:
  strefa elementów grzejnych najwyżej 45 °C w jastrychu z asfaltu lanego, 55 °C w jastrychach
  anhydrytowych i cementowych. Proponowane 45 °C dla podłogi i podane 55 °C. *Wyciąg: źródło
  wtórne; tekstu samych norm nie czytano.*
- BEAMA Underfloor Heating (2019). *BEAMA Underfloor Heating Controls Guide for Domestic
  Properties*, s. 5: urządzenie mieszające dla wody 40–55 °C i termostat górnej granicy, gdy źródło
  ciepła może przekroczyć 60 °C. Woda podłogi i jej ogranicznik.
- EN 14597:2012, urządzenia regulacji temperatury i ograniczniki dla źródeł ciepła: klasy TW, STW
  i STB. *Wyciąg.*

**Zawór, gdy grzeje się ciepła woda, i po niej** (W58, [plan](../../en/development/plans/plan-w58-calm-valve.md))

Czytane w grudniu 2026 dla reguł zaworu, który prowadzi wtyczka. Strony to strony pliku PDF;
pozycja oznaczona *wyciąg* opiera się tylko na wyciągu z wyszukiwania albo ze strony. Żaden
znaleziony producent nie ustawia zaworu według zmierzonej wody kotła: ta reguła jest własną regułą
wtyczki.

- Viessmann. *Serviceanleitung*, 5681856, s. 35, 52: przy płynnym priorytecie mieszacz jest
  zamykany tylko tak, by woda kotła osiągnęła nastawę zasobnika; gdy grzeje się zasobnik, mieszacz
  jest zamknięty, a pompa pracuje. Zawór tylko się zamyka (R1).
- Sorel. *LHCC*, niemiecka instrukcja, s. 40, „Brauchwasser Priorität”: nastawa spada do
  minimum, więc mieszacz jedzie do „zamknięty”. R1.
- TECH Sterowniki. *i-3 Plus OT*, s. 22–23, i *ST-900*, s. 13 (po polsku): przy c.w.u. zawory
  zamykają się do 0 %; ochrona powrotu otwiera zawór „do 5%”, gdy zasobnikowi brakuje ciepła. R1
  i zawór, który podczas priorytetu może się trochę otworzyć (R4).
- Buderus (2022). *Planungsunterlage Logamatic EMS plus*, 6 720 822 108, s. 165: człony nastawcze
  obiegów regulowanych są zamknięte, gdy grzeje się ciepła woda, ustawiane osobno dla obiegu. R1 i
  brzmienie ustawienia: przy zaworze trójdrogowym „parallel heating is not possible”.
- GRDF Cegibat (2015). *Note 1A*, s. 3
  ([media.xpair.com](https://media.xpair.com/emailing/grdf_cegibat_1015/Note%201A.pdf)): zawór ma
  uniknąć fali ciepła do grzejników, gdy kocioł wraca do ogrzewania; po poborze woda kotła ma
  80 °C, a zawór „se rouvre donc partiellement”, by zmieszać trochę tej wody z dużą ilością wody z
  powrotu. R2 słowami.
- Shinskey, F. G. (1967). *Process Control Systems*, McGraw-Hill, rozdz. 8, s. 235: przy zaworze
  trójdrogowym temperatura jest liniowa względem położenia, T = T1 + m (T2 − T1); położenie dla
  nowej wody wynika ze stosunku. R2 i R5.
- *SBZ Monteur* 06/2009, M. Streich, „Mischen gegen Hitzekoller”, s. 28–29: pompa lub zawór, który
  tylko wyłącza, „kann nicht als geeignete Regelung angesehen werden”; ustawianie mieszacza według
  wzoru na mieszanie jest „in der Praxis kaum einstellbar”. Przeciw R2 jako regule, która ustawia
  zawór; tu tylko go ogranicza, a reguluje pętla.
- Honeywell. *SDC / DHC service handbook*, EN2H-0221GE51, s. 189–190: priorytet z ogrzewaniem
  pośrednim po 20 minutach c.w.u., potem 10 minut ogrzewania, potem znów c.w.u.; zwykły priorytet z
  limitem 4 godzin daje tylko komunikat. R4.
- Danfoss. *ECL Comfort 210/296/310, aplikacja C37/C67*, linia 43 (*wyciąg*, manualslib 757068,
  s. 58): po 35 minutach pracy równoległej, gdy zasobnik jest powyżej poziomu załączenia, „the
  controller changes into heating operation”. R4.
- Vaillant. *VRC 720/3*, wyżej, s. 19: ogrzewanie jest zwalniane po 60 minutach grzania zasobnika
  (90 dla pompy ciepła) albo nigdy. R4. Burnham. *K2* (*wyciąg*, manualslib 2695936, s. 103):
  domyślnie 60 minut, do 120, potem cała moc kotła idzie na ogrzewanie. R4.
- Caleffi. *idronics* 14, wyżej, s. 44: priorytet „such as one hour”, potem inne strefy włączają
  się znów, by strefa z priorytetem, która zawiedzie w stanie aktywnym, nie zamroziła domu. R4.
- Danfoss. *ECL Comfort aplikacja A266*, AQ156586461753en-010501, s. 91, linia 11043 „Parallel
  operation”, domyślnie wyłączona: gdy c.w.u. jest za chłodna, silnik obiegu grzewczego „will
  gradually close”; s. 95, 159–160: czas zamykania 2 s wobec czasu otwierania 4 s. Najpierw
  korekta stopniowa i zamykanie szybsze niż otwieranie (R5).
- ESBE. *VRG130*, z Danfoss VDKIK222 (03/2016), s. 3: wykres zaworu trójdrogowego daje 3 % przy
  10°, 15 % przy 25°, 52 % przy 45°, 80 % przy 60° i 100 % przy 90°, odczytane z wykresu. Potęga
  0,6 w ograniczeniu to zawór jednego producenta.
- Siemens. *RVP201/211 Basic Documentation*, CE1P2464en (2017), s. 26, 34: przy ogrzewaniu
  podłogowym lub sufitowym absolutny priorytet jest „mandatory”. Przeciw wyłączaniu opcji tylko
  dlatego, że jest podłoga. Siemens. *RVS61 user manual*, CE1U2355en, s. 145: przy zbiorniku
  buforowym priorytet „should be set to None”, inaczej obiegi grzewcze są „unnecessarily
  restricted”. Tekst ustawienia nazywa instalację hydrauliczną, nie podłogę.
- Buderus. *RC310 Installationsanleitung*, s. 17: „parallel only if hydraulically possible”.
  De Dietrich. *VM iSystem*, 300028025-001-01 (2012), s. 63: ogrzewanie obok zasobnika „if the
  hydraulic connection allows. Risk of overheating in the direct circuit”. Viessmann. *Vitodens
  200-W B2HE*, 6167813, s. 46: nastawiać tylko z rozdzielaczem hydraulicznym (low loss header).

## Odcięcie zewnętrzne

Wyłącznie jako odnośniki. Odcięcie zewnętrzne wstrzymuje centralne ogrzewanie powyżej pewnej
temperatury na zewnątrz; przy każdej pozycji: co wtyczka z niej bierze.

- EN 12098-1 (2013, 2017, 2022), *Energy performance of buildings — Controls for heating systems*,
  §3.14: „funkcja przełącznika lato/zima”, sezonowe włączanie i wyłączanie ogrzewania zależnie od
  temperatury powietrza zewnętrznego. Nazwa i pomysł odcięcia. *Czytane w darmowych
  fragmentach.*
- Danfoss (2021). *Operating Guide ECL Comfort 210/296/310, application A231/A331*,
  AQ000086469805en-010501, s. 74–75 (parametr 1x179, „Summer, cut-out”, domyślnie 20 °C, dla
  każdego obiegu) i s. 25: bez czujnika zewnętrznego sterownik zakłada 0 °C, więc ogrzewanie
  wraca. Utracony czujnik nigdy nie trzyma ogrzewania wyłączonego.
- Honeywell. *Heating Controller SDC / Remote Heating Controller DHC, operating instructions*,
  EN2H-0220GE51, §4.2.3.4 i s. 55: letnie wyłączenie jest cofane przy usterce czujnika
  zewnętrznego.
- Vaillant. *sensoCOMFORT VRC 720/3, Betriebs- und Installationsanleitung*, 0020334315_06: granica
  temperatury zewnętrznej („AT-Abschaltgrenze”), domyślnie 21 °C, i sygnał usterki dla
  nieprawidłowego czujnika zewnętrznego.
- Remeha. *Servicehandleiding Tzerra Ace*, 7680249 v.05 (2021): AP073 letnia temperatura
  zewnętrzna (domyślnie 22 °C, 10–30 °C) i AP074, które wymusza lato: c.o. wyłączone, ciepła woda
  włączona. Wartość domyślna i zakres progu.
- Siemens (2000). *RVL470/RVL469 Basic Documentation*, CE1P2522E, §8.2.2: ogrzewanie jest
  wyłączane powyżej granicy ECO, z różnicą przełączania 1 K. *Czytane w internecie (wyciąg ze
  strony).*
- Viessmann. *Vitotronic 200-H, Montage- und Serviceanleitung HK1B und HK3B*, 5727230 (10/2019),
  funkcje oszczędzania A5 (na bieżącej temperaturze zewnętrznej) i A6 (na wygładzonej) oraz
  *Vitodens 200-W B2HE, Service*, 6167 813-04 (2021), kody 1395.1–1398.1: granica ogrzewania dla
  obiegu, pompa wyłączona 1 K powyżej i włączona 1 K poniżej. Utracony czujnik: regulacja jak
  przy 0 °C.
- Buderus. *Logamatic 4000 (4211), Bedienungsanleitung*, 63019672 (04/2003), i *Logamatic RC310,
  Bedienungsanleitung*, 6721854430 (2021/01), s. 21: przełącznik lato/zima na wygładzonej
  temperaturze zewnętrznej, powrót 1 °C niżej, z ostrzeżeniem, by nie przełączać na lato, gdy
  grozi mróz; Bosch, *CR 400 / CW 400 / CW 800, operating instructions*, 6 720 820 871 (2016/12),
  s. 25–26: to samo, ciepła woda niezależna. Przy usterce czujnika Logamatic 4000 grzeje według
  minimum projektowego.
- Siemens. *RVA63.242 / RVA53.242, Basisdokumentation*, CE1P2373D (2000), i *Albatros2 RVS46..,
  User Manual*, CE1U2353en (2014): granice ogrzewania z różnicą ±1 K.
- Brötje. *Bedienungsanleitung Gas-Brennwertkessel SGB 125 i – 300 i*, 7703250-03 (2019): granica
  ogrzewania lato/zima, domyślnie 20 °C, na średniej temperaturze zewnętrznej.
- Wolf. *BM-2 operating instructions*, 3064202_201602, §16.2.2: przełączenie zima/lato na średniej
  temperaturze zewnętrznej, domyślnie 20 °C, 0–40 °C. *Czytane w internecie.*
- Arena, L. (2013). *Measure Guideline: Condensing boilers — control strategies for optimizing
  performance and comfort in residential applications*. NREL / DOE Building America.
  <https://www.osti.gov/servlets/purl/1079734>. „Warm weather shutoff” na
  bieżącej temperaturze zewnętrznej, ustawiony na poziomie temperatury pokoju lub wyżej (PDF
  s. 22, 36), oraz miejsce czujnika zewnętrznego: poza słońcem, z dala od wylotów powietrza (PDF
  s. 30).
- Teichmann, F., Pichlhöfer, A., Sulejmanovski, A., Korjenic, A. (2024). Measurement errors when
  measuring temperature in the sun. *Sensors* 24, 1564.
  [doi:10.3390/s24051564](https://doi.org/10.3390/s24051564). Osłonięty czujnik przed elewacją
  pokazuje do 2,8 °C za dużo, do 5 K bez wiatru: czujnik zewnętrzny montuj w cieniu.
- Loga, T. (2004). *Die Heizperiodenbilanz im Vergleich zum Monatsbilanzverfahren*. Institut
  Wohnen und Umwelt, Darmstadt, tab. 1 (s. 7), oraz SwissEnergy / Swiss Federal Office of Energy
  (SFOE) (2022). *Operational optimisation – heating: Set the heating curve*, s. 3: granica
  ogrzewania budynku, zależnie od jego standardu. Różni się między domami, więc jedna wartość
  domyślna nie pasuje do wszystkich; wtyczka pokazuje to, co zmierzył monitor, i nigdy nie stosuje
  własnej granicy ogrzewania budynku jako progu. Samo odcięcie jest domyślnie włączone przy 20 °C.
  Granice leżą od 10 °C (dom pasywny) do 18,3 °C (grzanie przez cały rok), dlatego wstępny próg
  grzania zaczyna od 15 °C z rozrzutem 2,5 K, przy 95 % od 10 do 20 °C — to własny wybór wtyczki
  (W34).

## Woda według wzywających

Tylko jako odnośniki (W32, [plan](../../en/development/plans/plan-w32-water-by-callers.md); przeglądy
są w [`2026-12-24-heating-water`](../../en/development/reviews/2026-12-24-heating-water/README.md)).
Co wtyczka bierze z każdego źródła, mówi jego wiersz.

- Multibeton (08/2026 na arkuszu). *Festwert-Regelset, Datenblatt*; Rossweiner Armaturen
  (11/2013). *Festwertregelset F36, Montage- und Betriebsanleitung*, 5395100; Uponor UK (lipiec
  2013). *UFH installation guide, technical information*: woda przed stałym zaworem
  termostatycznym powinna być o 10 do 15 K cieplejsza niż woda podłogi (Uponor: co najmniej 15 K),
  a zbyt chłodna woda przed zaworem to przyczyna podłogi, która się nie nagrzewa. Pierwsza wartość
  zapasu przed stałym zaworem, 10 K.
- Fabryczne wartości producentów dla zapasu wody kotła przed mieszaczem z silnikiem, od 0 do
  20 K, najczęściej 5 do 10 K ([część 13](../../en/development/reviews/2026-12-24-heating-water/13-layouts-boiler-mixed-and-others.md),
  wiersze 22, 24, 37): pierwsza wartość 5 K i zakres pola.
- Siemens (LMS14 §6.12.5), Kromschröder (E8), Wolf (MM) i Viessmann: najwyższe żądanie ustala wodę
  kotła. Reguła, że wodę ustala grupa, która potrzebuje najcieplejszej.
- Duński handel podłogami, National Wood Flooring Association (2019, *Installation Guidelines:
  Radiant Heat*) i Superior Flooring (12/2023, *Radiant Heat Compliance Info*): zmiana wody
  podłogi w ciągu doby, 5 K, około 2,8 K i około 1,1 K, każda podana bez pomiaru. Ostrzeżenie dla
  okładziny podłogi stojącej obok grzejników
  ([część 10](../../en/development/reviews/2026-12-24-heating-water/10-floor-and-comfort.md), Q7.1).
- EN 1264-3:2021 (bezpłatny podgląd, 11 s.): granica temperatury powierzchni podłogi, której służy
  najwyższa woda podłogi.

## Otwarte zawory i przepływ

Tylko jako odniesienia (W61, [plan](../../en/development/plans/plan-w61-enough-flow.md); wartości
producentów i to, czego nie znaleziono, są w części planu „Makers and literature”). Przy każdym
źródle napisano, co wtyczka z niego bierze; gdzie żadne źródło nie podaje liczby, mówi o tym
tabela stałych wartości w zakresie.

- Danfoss (wyd. 2025.09). *TWA-A thermal actuator, datasheet*, AI187386475671en: czas przesuwu
  trzpienia około 3 minut, bez osobnej liczby dla otwierania i zamykania. Inne siłowniki
  termiczne (wyciągi z wyszukiwarki: Danfoss ABN A5 około 4, Afriso TSA 13 FO 3,5 i TSA 02 FO od 5 do
  6, Pettinaroli A204 około 3,5) otwierają się w 3 do 6 minut. Pierwsza wartość czasu otwierania
  przekaźnika, 3 minuty, i jego granice od 0 do 10. Żaden producent nie podaje czasu martwego w
  liczbach; nie znaleziono czasu otwierania głowicy grzejnikowej sterowanej w procentach.
- Salus. *PL07 manual*, s. 10, i Rehau. *STAR 20 manual*, s. 25: zworka opóźnia przekaźniki pompy i
  kotła o 3 minuty po wezwaniu (a wybieg pompy o 3). Danfoss. *Icon installation guide* (wyciąg z
  wyszukiwarki): 180 sekund dla pompy i przekaźnika kotła, „żeby pompa nie pracowała bez przepływu
  z powodu opóźnienia siłowników”. Uponor. *Smatrix Wave PULSE*, IOM 1095344, s. 12: „czas
  otwierania i zamykania siłownika może trwać kilka minut”. Sterowniki podłogówki czekają od 2 do 5
  minut, najczęściej 3, przed pompą i kotłem: ta sama pierwsza wartość, co czas siłowników.
- Intergas. *HReco installation instructions*, 88399809, §7.4 i 7.5: najmniejszy przepływ od 155 l/h
  przy 5,4 kW do 750 l/h przy 26,2 kW i zalecenie, by „zapewnić minimalny obieg wody”. Viessmann
  (2015). *Vitodens 200-W*, 4605522 (wyciąg z wyszukiwarki): 450 l/h przy 12 do 60 kW, więcej przy
  większej mocy; 300-W nie potrzebuje żadnego (ma własny czujnik przepływu). Worcester Bosch i
  Buderus. *GB162*, 6720813171: najmniejszy obieg 0 l/h. Kilku producentów nie podaje nic, inni
  podają, a żaden nie przelicza otwarcia zaworu na litry: limit otwartych zaworów nie obiecuje
  przepływu żadnego producenta i zakres mówi o tym wprost.
- Worcester Bosch (03/2022). *Technical bulletin TB 0159*: gdzie zawory strefowe lub termostatyczne
  mogą całkiem zatrzymać obieg, a kocioł nie ma własnego obejścia, trzeba dać automatyczne
  obejście i sposób na utrzymanie obiegu w czasie wybiegu pompy. Limit otwartych zaworów nie
  zastępuje obejścia; mówią o tym jego formularz i przewodnik.
- Wybieg pompy: Vaillant. *ecoTEC plus*, wyżej, d.01, 5 minut (1 do 60); Worcester Bosch i Buderus.
  *GB162*, wyżej, 5 minut (0 do 60, „nie ustawiać mniej niż 5”, 24 godziny tam, gdzie grzejniki mogą
  zamarznąć); Wolf. *COB* (wyciąg z wyszukiwarki), 4 minuty; Raypak. *CPW* (wyciąg z wyszukiwarki),
  7 minut (3 do 10), „wystarczy, jeśli temperatura na wylocie nie rośnie o więcej niż 5 °F po zatrzymaniu pompy”.
  Jeden użytkownik ATAG widział około 15 minut (relacja, nie producent: zgłoszenie 74 w
  `diyless/opentherm-thermostat` na GitHubie); użytkownik VT widział około 3 minut (zgłoszenie 2345
  i dyskusje 2368 i 2369 w repozytorium VT). Co z tego wzięto: ostrzeżenie o małym przepływie
  przychodzi 5 minut po zgaśnięciu płomienia, czyli po najczęstszym wybiegu, więc wybieg ustawiony na
  dłużej, na zamknięte zawory, ostrzega. Ostatnie zawory trzymane otwarte dla pompy (W9) zamykają się
  5 minut po palniku, gdy sygnałowi pompy nie można wierzyć, a najpóźniej 20 minut po końcu grzania,
  czyli po czasie dłuższym niż najdłuższy znaleziony wybieg.
- 3 minuty ostrzeżenia o małym przepływie podczas palenia opierają się na czasie przesuwu siłowników
  termicznych, wyżej: zawór, który dostał polecenie zamknięcia, gdy palnik się zapala, przepuszcza
  wodę jeszcze mniej więcej tak długo. Żadne źródło nie podaje czasu, po którym takie palenie szkodzi
  kotłowi.
- Utracone wejście: Honeywell. *HC60NG / CM900* i *Lyric T4M* (wyciąg z wyszukiwarki), parametr „LC
  fail-safe”: kocioł wyłączony albo 20 % czasu włączony przy utraconym radiu; odbiorniki Heatmiser
  RF (wyciąg z wyszukiwarki): 12 minut z każdej godziny po 40 minutach bez sygnału. To odpowiedź
  producentów na utracony termometr pokoju, nie na utracony zawór. Nie wzięte: limit liczy otwarcie,
  którego nie może odczytać, jako 0 i blokuje, alarm o tym mówi, a użytkownik może go wyłączyć
  (zakres §3, zasada 12, wyjątek 8).
- Bennett, Elwell, Oreszczyn (2019), wyżej: kocioł, który dostaje za mało przepływu, sam staje, z
  pracującą pompą, i czeka swoją przerwę między startami (czas antycyklingu). Przed tym limit chroni kocioł.
- Użytkownicy VT (zgłoszenie 2345 i dyskusja 2369 w repozytorium VT, grudzień 2026): otwarcie, do
  którego głowica grzejnika zostaje zimna, wynosiło 11, 12, 20, 20 i 22 % dla pięciu grzejników jednego
  domu, a automatyka jednego użytkownika włączała kocioł przy sumie 50 %, licząc tylko zawory od 18 %.
  Relacje, nie producenci; jeden dom, bez pomiaru. Powód, dla którego zawór liczy się dopiero powyżej
  5 % i w ogóle dla limitu.
- Własne czekanie producentów po paleniu, dla najkrótszej przerwy (W4): Vaillant. *ecoTEC plus*,
  wyżej, d.02: domyślnie 20 minut (2 do 60), ale prawdziwe czekanie zależy od temperatury zasilania,
  6 minut przy 60 °C i 1 minuta przy 75 °C przy tym ustawieniu; Intergas. Instrukcje instalacji
  *HReco* i *Xtreme*, „Antipendeltijd CV”: domyślnie 5 minut (0 do 15); Remeha. Instrukcje serwisowe
  *Tzerra* i *Calenta*: czekanie „AntiCyclus” po zbyt wielu wezwaniach z rzędu oraz różnica 3 K
  domyślnie; Lochinvar. *Knight*, KB-SER-08: domyślnie 1 minuta (0 do 40), pomijana, gdy woda spada
  zbyt szybko; Bosch SSB85: 180 sekund, przerywane, gdy zasilanie spada daleko poniżej nastawy.
  Inni: Ariston 2,5 minuty (wyciąg z wyszukiwarki), Worcester Bosch 5 minut (forum). Więc większość
  kotłów czeka sama 2,5 do 5 minut; zakres przerwy 3 do 10 minut i jej wartość startowa 5 na tym
  stoją, a użytkownikowi mówi się, by najpierw sprawdził własne czekanie kotła. Kilku producentów
  kończy czekanie wcześniej, gdy woda szybko spada; przerwa wtyczki tego nie robi i mówi o tym.
  Heinz i Streicher (2006, TU Graz, symulacja, kocioł kondensacyjny 12 kW z 7 litrami wody): około
  55 000, 25 000 i 13 000 startów rocznie przy przerwie 2, 5 i 10 minut. Symulacja jednego kotła,
  nie obietnica dla żadnego domu. Nie znaleziono opublikowanej próby przerwy ustawianej przez
  użytkownika, z wynikami dla komfortu i sprawności; to, co dłuższa przerwa kosztuje w komforcie,
  jest małe dla paneli i duże dla klimakonwektorów, które stygną w parę minut.
