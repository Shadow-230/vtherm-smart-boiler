[English version](../../en/development/plan.md)

# Plan rozwoju

Status: aktualny.

Zakres: `docs/pl/specification/scope.md`. Własna ocena autora dotycząca jego instalacji: `home-assessment.md`
(prywatna) — nigdy źródło wartości dla kodu, ustawień domyślnych, testów ani dokumentacji.

## Podejście — jedno jądro, trzy źródła danych

Czysta logika w `core/` pracuje na jednym formacie szeregów czasowych (płomień, zasilanie, powrót, modulacja, c.w.u.,
pogoda, migawki prognozy, obiegi, strefy). Ten sam kod dostaje dane z:

1. wyeksportowanej historii — odtwarzanie w testach,
2. symulatora — testowanie praw sterowania,
3. żywego HA — przez warstwę integracji.

Ocena, monitor i sterowanie to jedna baza kodu, a nie trzy projekty. Model obiegów
(kocioł → obiegi → strefy) jest częścią jądra od 0.1; w 0.2 jedna krzywa obsługuje jeden zapisywany
obieg, obieg za zaworem mieszającym prowadzonym przez wtyczkę ma od I28 własny cel, a krzywe dla
obiegów prowadzonych przez kocioł przychodzą z CH2 (`docs/pl/specification/scope.md` §5).

## Ścieżki

| Ścieżka | Zawartość | Działa na |
|---|---|---|
| A. Jądro | wykrywanie cykli palenia, metryki (starty, palenia, kondensacja, gaz, stopniodni), wykrywanie c.w.u., model obiegów, model parametrów ze źródłem i pewnością, oszacowanie budynku, prawa sterowania i nauki | Python 3.14 |
| B. Dane | wspólny format, importer historii, magazyn migawek prognozy, werdykt oceny z danych na żywo i wyeksportowanych | Python 3.14 |
| C. Symulator | kocioł (minimalna moc, histereza, objętość wody), dom jako jedna masa, jedna niemieszana pętla (`sim/custom_components/boiler_sim/profiles.py`), strefy; ogólne profile dla klasy kotła; obiegi mieszane i sterowane osobno od 0.3 | Python 3.14 |
| D. Integracja z HA | własny szkielet (`vtherm_hysteresis` jako wzór), config flow z poziomami prosty/zaawansowany, encje, tłumaczenia, rejestracja w `vtherm_api`, transport przez encje (odczyt; zapis od 0.2), wbudowana obsługa OTGW | środowisko testowe |
| E. Wydanie | dokumentacja, licencja, HACS (od Home Assistanta 2026.11 Marketplace), zgłoszenie na listę wtyczek VT | — |

## Środowisko testowe

Trzy warstwy:

1. Testy `core/` — zwykły pytest, bez Home Assistanta.
2. Testy integracji — `pytest-homeassistant` (Home Assistant 2026.11.3), a na najstarszej
   obsługiwanej wersji `pytest-homeassistant` 2026.11.0 (`pytest-homeassistant-custom-component`,
   2026.10.4, do 2026-12-15): Home Assistant działa wewnątrz procesu testowego; bez instancji, bez
   sieci.
3. Testowy HA — dedykowany LXC w Proxmox z oficjalnym kontenerem Home Assistanta w przypiętej wersji,
   przygotowany przez użytkownika (`devenv/`). Wtyczka, VT i SmartPI pochodzą z tego projektu;
   kocioł, pokoje i pogoda pochodzą z naszego własnego symulatora fizyki, komponentu tylko do testów
   (`sim/custom_components/boiler_sim`), z prawdziwymi termostatami VT sterującymi zaworami jego stref.
   Testowy LXC nie sięga do żadnego urządzenia w sieci domowej — w tym do produkcyjnego HA, jego brokera MQTT
   i prawdziwej bramki: blokuje to zapora sieciowa (firewall) na hoście Proxmox, niedostępna z wnętrza LXC
   (2026-10-08). Claude łączy się tylko z tą instancją (`CLAUDE.md`).

Sterowanie jest testowane tylko na symulatorze: scenariusze akceptacyjne działają najpierw w jednym procesie,
potem w testowym HA. Szczegóły: `docs/en/development/plans/plan-0.2.md`, faza J.

Testy działają na najnowszych wydanych wersjach VT, SmartPI i `vtherm_api` (reguła właściciela,
2026-12-07): dziś VT 12.1.1, SmartPI 1.1.3 i `vtherm_api` 0.14.1 (VT 12.0.0 i SmartPI 1.0.2 do
2026-12-15). CI pobiera VT i SmartPI na
serwerach GitHub po commitach ich wydań, więc testy z prawdziwym VT działają przy każdej zmianie
(`docs/en/development/plans/plan-0.2.2.md`, decyzja 14). Wczesne ostrzeżenia sprawdzają najnowsze
wydania: gdy któreś nie przejdzie na nowym wydaniu, wersje przechodzą na nie razem z testami, które
nowe wydanie zmienia. Te same wersje trafiają na testowy HA.

Każde miejsce, którym dane wchodzą do wtyczki, ma testy negatywne (właściciel, 2026-12-05/06;
`docs/en/development/plans/plan-0.2-i19.md`). Te miejsca to pliki urządzeń, formularze, zapisane
ustawienia i magazyny danych, odczyty encji i wiadomości MQTT, dane VT, usługi oraz strona i jej
polecenia. Każde ma testy dla danych błędnych (typ, zakres, jednostka, NaN), brakujących
(nieobecne, niedostępne, puste, nieaktualne) i pomieszanych (zamienione, zdublowane, sprzeczne).
Gdy w grę wchodzi sterowanie, test sprawdza wynik przy kotle: nic złego nie jest zapisane, przychodzi
blokada albo oddanie kotła, gdy trzeba, komunikat jest jasny, nic się nie wysypuje.

Strona Smart Boiler i części wtyczki w VTherm Dashboard mają własne testy, w `frontend/`
(`docs/en/development/plans/plan-dashboard-ui.md`, „The automated tests”):

- testy jednostkowe (`npm test`, vitest), wśród nich każda część, którą pokazuje panel, osadzona
  tak, jak osadza ją panel 0.3.1, ze wszystkim, co przekazuje (T1);
- testy w przeglądarce (`npm run e2e`, Playwright, Chromium bez okna): widoki strony Smart Boiler (T3)
  i wtyczka w prawdziwym VTherm Dashboard 0.3.1 — jego wydanym frontendzie, pobranym przez
  `scripts/bootstrap_dashboard.sh` i sprawdzonym jego SHA-256 — z zastępczym Home Assistantem,
  którego dane pochodzą z własnych poleceń wtyczki (T2). Każdy widok przy 1280 i 390 px: nic, czego
  panel nie umie pokazać, żadnego błędu, sprawdzenie układu (karty w wierszu równej wysokości, nic
  szerszego niż jego karta, żaden tekst ucięty, marginesy, rozmiar schematu), zrzut ekranu;
- na testowym HA te same widoki w prawdziwym panelu, pokazane właścicielowi (T4), dla każdej
  wersji, która dotyka panelu.

## Wydania

0.1 jest publikowane razem z 0.2 — to pierwsze wydanie, beta: 0.2.3-beta.1, wydanie wstępne
(pre-release) na GitHubie (użytkownik, 2026-11-29; `docs/en/development/plans/plan-0.2.2.md` decyzja 16), ze sterowaniem, testowane jako całość; 0.2.1, 0.2.2 i
0.2.3 poprawiają 0.2 po jego przeglądach (`docs/en/development/plans/plan-0.2.1.md`, `docs/en/development/plans/plan-0.2.2.md`,
`docs/en/development/plans/plan-0.2.3.md`).
Potem wydawać wcześnie i małymi krokami: każde wydanie zbiera dane dla następnego.

| Wydanie | Zawartość | Gotowe, gdy | Termin |
|---|---|---|---|
| Krok 0 | Python 3.14 i narzędzia wewnątrz projektu (`.tools/`, `.venv/`, `.tmp/`, `scripts/env.sh`), układ repozytorium; lokalny git (od 2026-09-24) | — | teraz |
| 0.1 Monitor (tylko odczyt) — gotowe 2026-09-24, publikowane z 0.2 | jądro: wspólny format, model obiegów, model parametrów, oszacowanie obciążenia budynku, wykrywanie cykli palenia i c.w.u., metryki; config flow (prosty / zaawansowany) z polami encji — użytkownik wskazuje, która encja dostarcza każdy sygnał, jak w VT; tylko odczyt; możliwości wynikają z wypełnionych pól; dane stref przez VT; encje: metryki, łączność, dla każdej strefy dostępne c.w.u. i współczynnik mocy odbiornika ciepła, strefa krytyczna, pokój odniesienia (`docs/pl/specification/scope.md` §5), werdykt; kontrola sygnałów; obce ciepło (pokój odniesienia, encje dla stref i obce ciepło usunięte w I8); alarmy, wczesne ostrzeżenie, raport wyjaśniający zmiany; FC0; pobieranie diagnostyki HA; tłumaczenia EN + PL; minimalny symulator, importer historii, testy integracji | wszystkie testy i `ruff` przechodzą ✅ | wrzesień |
| 0.2 Podstawa sterowania — pierwsze wydanie (0.2.3-beta.1, beta; użytkownik, 2026-11-29) | monitor z 0.1 plus sterowanie: na życzenie użytkownika, dostępne od pierwszego dnia — żaden okres monitorowania go nie wstrzymuje (decyzja użytkownika z 2026-10-08), werdykt po 7 dniach danych; każda opcja z ostrożną wartością domyślną i opisem ryzyka; grzanie włącza się i wyłącza tak, jak decyduje kocioł centralny VT, przez pomocnika, za którym wtyczka idzie od razu, i nic liczonego ani odmierzanego nie wstrzymuje grzania wbrew VT (I12); stała krzywa (wpisana; jedna dla zapisywanego obiegu, osobna dla każdego obiegu z CH2); najniższa i najwyższa temperatura wody; okresy rozpoznania i karencji (wymienione wyjątki zasady 12); ochrona przed mrozem zostawiona VT (I12); korekta komfortu w twardych granicach (domyślnie włączona przy pełnym sterowaniu od G11); zapisy każdą drogą: encja wskazana przez użytkownika, wbudowany OTGW przez `opentherm_gw` albo jego firmware przez MQTT, albo przekaźnik dla kotła włącz/wyłącz (klasa 3, 0.2.2); sterowanie tylko ze znanym oddaniem sterowania; nastawa powtarzana co 30 s tam, gdzie nadpisanie wygasa (wbudowany OTGW, wskazana encja zadeklarowana jako wygasająca); wartość, którą urządzenie trzyma (zadeklarowana jako trzymana), wysyłana przy zmianie, po powrocie urządzenia i co 5 min; nic nie jest zapisywane do pamięci trwałej kotła (cel zadeklarowany jako zapisywany na stałe albo o nieznanym typie zapisu zostawia sterowanie wyłączone); żadnych zapisów bez świeżych danych; odczyt zwrotny każdego zapisu; bezpieczne oddanie sterowania przy każdym wyjściu, ponawiane do potwierdzenia; czyste przeładowanie; bezpieczna nastawa awaryjna przy awarii czujnika zewnętrznego; bit włączenia c.w.u. zostawiony taki, jaki był; strażnicy zapisu (strażnik tempa zapisu przed pętlą wymykającą się spod kontroli; zmiany widoczne w odczycie zwrotnym oceniane przez cztery klasy — zgubione polecenie, ignorowane od początku, obcięte, inny sterownik; oddanie sterowania nigdy niewstrzymywane); reakcje alarmów jak w decyzji 7; reguła braku danych; w trybie nastawy zasilania sterowanie tylko ze źródłem potwierdzonej nastawy; jeden obieg zasilany prosto z kotła, z obiegami za stałym zaworem albo sterowanymi przez inną automatykę obok niego (CH2 później); ostrzeżenie o niskim przepływie; lato i zima z VT; rampa temperatury wody; czujnik „nie daje ciepła” dla algorytmów stref (I12); topologia bramki (tryb i to, co jest podłączone do zacisków termostatu) decyduje, czy sterowanie jest dozwolone i do czego prowadzi oddanie sterowania; pole wyboru „własny sterownik pokojowy”; sterowanie w trybie nastawy zasilania (tryb podobny do termostatu w 0.3); menedżer funkcji VT jako kanał, którym VT przekazuje swoje termostaty (I12); korekta komfortu domyślnie włączona przy pełnym sterowaniu, w granicach limitu użytkownika, z ostrzeżeniem, gdy krzywa jest za niska dla pokoju; temperatura pokojowa krzywej Auto (nastawa najcieplejszej strefy) albo Ręczna; długie palenie bez ocieplenia zgłaszane użytkownikowi (krok G11, `docs/en/development/plans/plan-0.2-g11.md`); obiegi tak, jak widzi je kocioł — każdy ze swoimi strefami, swoją najwyższą temperaturą wody oraz własną krzywą i korektą, obieg sterowany przez inną automatykę prosi o ciepło i ustawia dolną granicę temperatury wody, woda kotła obsługuje najbardziej wymagający obieg, który prosi o ciepło; opcje jako pojedyncze formularze bez podmenu, każde pole widoczne tylko tam, gdzie może działać, teksty krótkie i proste (krok I8, `docs/en/development/plans/plan-0.2-i8.md`, który usuwa też to, co należy do pokoi i stref: pokój odniesienia, obsługę okien, obce ciepło, encje dla stref); strona „Smart Boiler” w menu bocznym i te same części jako karty — stan, kafelki, schemat hydrauliczny z obiegami, które biorą wodę, krzywa z podglądem i zapisem przez administratora, ostatnie 24 h, palnik, zużycie, analizy, dziennik decyzji, stan i alarmy (krok I10, `docs/en/development/plans/plan-0.2-i10.md`; decyzje użytkownika z 2026-11-18); pliki wydania (`LICENSE`, README, `hacs.json`, akcja HACS, Hassfest); **środowisko testowe**: testowy HA w swoim LXC, własny symulator fizyki, scenariusze akceptacyjne (najpierw w jednym procesie, potem w testowym HA) | każdy scenariusz akceptacyjny przechodzi w testowym HA; instalacja autora monitoruje przez 7 dni, potem pracuje ze sterowaniem bez błędów; użytkownik przejrzał 0.1 i 0.2; opublikowane | druga połowa listopada |
| 0.2.5 Poprawki przed 0.3 | „Kocioł teraz” pokazuje kocioł zgodnie z prawdą (wezwanie to nie grzanie; woda płynie tylko tam, gdzie mówi o tym sygnał pompy); krzywa grzania ze zwykłymi osiami; słowo „eksperymentalne” usunięte z tekstów i dokumentów; zapis ustawień bez oddawania kotła tam, gdzie polecenie samo wygasa (I23.5); usunięty stary kod zwalniania limitu modulacji; dokumenty zgodne ze stanem; przykładowe automatyzacje „podgrzej ciepłą wodę teraz” dla każdej drogi do kotła; testy na VT 12.1.1 i SmartPI 1.1.3, Home Assistant 2026.11.0 lub nowszy, nazwy wydań — w [`plan-0.2.5.md`](../../en/development/plans/plan-0.2.5.md) (właściciel, 2026-12-15) | rysunek i teksty mówią, co robi kocioł; brak dodatkowego startu przy zapisie ustawień | grudzień–styczeń |
| 0.2.6 „Kocioł teraz” — wydane 2026-12-16 | płynąca woda rysowana, gdy pali się palnik, tam gdzie nie wybrano sygnału pompy (W35, w [`plan-0.2.6.md`](../../en/development/plans/plan-0.2.6.md); właściciel, 2026-12-16) | rysunek pokazuje płynącą wodę w większości instalacji | grudzień |
| Wydania z `main` bez zmiany plików — zbudowane 2026-12-17, pierwsze w 0.2.7 | `manifest.json` w repozytorium ma wersję `0.0.0`; workflow wydania wpisuje wersję z tagu do zipa, który instalują HACS i Marketplace; notatki pochodzą z sekcji `[Unreleased]` changeloga, a porządki po zwykłym wydaniu idą potem do `dev` (W36, w [`plan-0.2.6-w36.md`](../../en/development/plans/plan-0.2.6-w36.md); właściciel, 2026-12-17) | wydanie to tag na `main` i opublikowany szkic, bez PR przed nim; pierwsza aktualizacja z zipa sprawdzona na testowym Home Assistant (W36-Q1) | grudzień |
| 0.2.7 Wyłączenie c.o. powyżej temperatury zewnętrznej — wydane 2026-12-19 | funkcja w samym Smart Boiler: centralne ogrzewanie wyłączane powyżej temperatury zewnętrznej ustawionej przez użytkownika; tylko c.o. — ciepła woda użytkowa działa jak dotąd; odwraca dawną regułę, że lato i zima pochodzą tylko z VT (skreślenie właściciela z 2026-10-10, próg lata usunięty w 0.2.1), a jej plan mówi jak — w [`plan-0.2.6.md`](../../en/development/plans/plan-0.2.6.md); zbudowane jako W33, krok po kroku w [`plan-0.2.6-w33.md`](../../en/development/plans/plan-0.2.6-w33.md): domyślnie włączone przy 20 °C z pasmem 1 K, w „Trybie sterowania” (właściciel, 2026-12-16 i 2026-12-18); wydane razem z W36 jako 0.2.7 | c.o. zostaje wyłączone powyżej ustawionej temperatury, a ciepła woda działa jak dotąd; zmiana reguły jest zapisana | grudzień |
| 0.3 Dane z kotła | tylko odczyt i pokazanie, jako sygnały opcjonalne: moc elektryczna i prąd kotła, jego własne liczniki, prąd jonizacji płomienia, jego najwyższa nastawa grzania jako podpowiedź, kody producenta, stan bramki; w propozycji: ostrzeżenie przed trybem bezpiecznym VT, bieżące zapotrzebowanie wobec progów VT, wykres modulacji palnika w VTherm Dashboard za ostatnimi 24 h (W38, właściciel, 2026-12-19); przy bramce OpenTherm wtyczka sama pyta o liczniki nieudanych zapłonów i zaników płomienia (ID 113, 114), na końcu — w [`plan-0.3.md`](../../en/development/plans/plan-0.3.md), „Releases after 0.2.5” (właściciel, 2026-12-15) | każdy sygnał kotła pokazany i oceniony; liczba startów wtyczki zgodna z licznikiem kotła | styczeń |
| 0.4 Skąd biorą się starty | tylko obserwacja: każdy start i każda minuta palnika z przyczyną — wybieg pompy i jej praca przy mrozie, koszt przytrzymań —, oraz policzone, ile startów oszczędziłoby przeciwdziałanie częstym startom (najkrótsze palenie, praca w cyklach, znajomość impulsów stref z wyprzedzeniem); przed nią symulator uczy się kryterium mocy VT, bypassu i podłogówki na długim cyklu | każdy start wyjaśniony; zysk z przeciwdziałania częstym startom zmierzony, zanim cokolwiek zacznie działać | styczeń–luty |
| Później | kolejność ustalana przy planowaniu (`plan-0.3.md`, „Releases after 0.2.5”): drugi obieg przez kocioł i woda dopasowana do odbiorników, które wołają, w każdym układzie; więcej zaworów mieszających i pomp, zawory pokoi otwarte w czasie wybiegu pompy; temperatura wody; tryb podobny do termostatu; lepsza znajomość kotła (odczyt jego ustawień, gaz z jego mocy); doradca; nauka po stronie wody — najpierw przesunięcie krzywej, jej nachylenie dopiero przy różnych temperaturach zewnętrznych; prognoza dla wolnych obiegów; bez trybu monitorowania dla całej wtyczki; po wydaniu VTherm Fine-Grained Demand: Smart Boiler dostosowany do niej oraz mniej startów — działające przeciwdziałanie częstym startom, z wyboru, gdy właściciel zdecyduje; odłożone: ładowanie c.w.u., wbudowana obsługa kolejnych urządzeń, polecenia przekaźnika poza włącznikiem, jeśli ktoś poprosi | niższy powrót, mniej gazu na stopniodzień; mniej startów przy tym samym komforcie | 2027 |

Terminy są celami, nie zobowiązaniami. Symulator pozostaje minimalny: wystarczy, by przyjąć 0.2, zanim trafi
do prawdziwego kotła.
Żadne wydanie nie trafia do prawdziwego kotła, zanim przejdzie w środowisku testowym. Testy automatyczne działają
w jednym procesie; Claude łączy się tylko z testowym HA.

## Przed 0.2

Kontrole przed kodem sterowania: `docs/en/development/plans/plan-0.2.md`, faza F (zrobiona 2026-09-24; odpowiedzi w `docs/pl/specification/scope.md` §11).

## Przed pierwszym wydaniem — do przeglądu (K4)

Dodane 2026-11-16, po sprawdzeniu najnowszego Home Assistanta i VT oraz po przeglądzie
opublikowanych badań (notatki `research/2026-11-16-*`, poza repozytorium). Każdy punkt czeka na
decyzję użytkownika w K4.

**Jak wtyczka jest publikowana.** Od Home Assistanta 2026.11 HACS jest częścią Home Assistanta
i nazywa się Marketplace. Repozytorium spoza jego listy nadal można dodać z linku.

- Kod trafił na `main` (z `qas`) przed wydaniem, 2026-11-29: Marketplace może instalować właśnie
  z niego.
- Pierwsze wydanie to beta, `0.2.3-beta.1`, z tagiem `v0.2.3-beta.1`, wydanie wstępne
  (pre-release) na GitHubie (użytkownik, 2026-11-29). Kolejne bety to `-beta.N`, kandydaci do
  wydania (RC) `-rc.N`, potem wydanie `0.2.3`. Wydanie wstępne jest ukryte, dopóki użytkownik nie
  włączy wydań wstępnych dla tego repozytorium, a dopóki nie ma zwykłego wydania, Marketplace może
  zamiast niego instalować gałąź domyślną. Raport z testów zostaje `unreleased.md` przez bety i
  kandydatów do wydania; zwykłe wydanie zmienia mu nazwę. Tag właściciela przygotowuje szkic
  wydania (akcja **Release**, zgoda użytkownika z 2026-11-29; `CONTRIBUTING.md`).
- Po instalacji trzeba zrestartować Home Assistanta albo przeładować VT: VT znajduje wtyczkę
  dopiero, gdy uruchamia swoje termostaty.
- Instrukcja (§2) i README opisują obie drogi instalacji: HACS do Home Assistanta 2026.10,
  Marketplace od 2026.11 (zrobione dla bety). HACS na 2026.10 tylko dla 0.2.4 i starszych: minimum
  idzie za VT 12.1.1 do 2026.11.0 (właściciel, 2026-12-15).
- Domyślna lista Marketplace (`hacs/default`) wymaga wydania, przechodzących kontroli i licencji
  open source (AGPL-3.0 przechodzi, jak wcześniej Apache-2.0); kolejka trwa miesiące. Lista wtyczek VT to formularz na
  stronie VT.

**Wersje.** Testy przechodzą na najnowsze wersje; kod wtyczki musi z nimi działać (decyzja
użytkownika, 2026-11-16). VT 10.6.5 i `vtherm_api` 0.9.0 weszły z I12.6; SmartPI wyszedł z testów z
I12.9, bo wtyczka nic z niego nie czyta. Home Assistant 2026.11.3 jest wersją testowaną od
2026-11-26, z nowym narzędziem testowym `pytest-homeassistant`. Najstarszy obsługiwany Home
Assistant idzie za najnowszym VT (użytkownik, 2026-11-17; `hacs.json`, dwie wersje środowiska
testowego w CI): 2026.11.0, jak wymaga VT 12.1.1 (właściciel, 2026-12-15); wcześniej 2026.10.4, jak
wymagały VT 12.0.0 i 10.6.5.

**Home Assistant 2027.11** usuwa pięć starych interfejsów. Wtyczka używała jednego — starego
sposobu zmiany ID encji — i jest gotowa na nowy (#147, 2026-11-16). VT 10.6.5 nadal używa starych
właściwości temperatury termostatów, które w 2027.11 przestają działać; strefy wtyczki zależą od
tego, czy VT je zmieni. Sprawdzane przy każdym przebiegu wczesnego ostrzegania; bez zgłaszania do
VT (decyzja użytkownika, 2026-11-16).

**Z badań.** Propozycje; każda zmienia ustawienie domyślne albo regułę. **Postanowione przez
użytkownika 2026-11-17** (`research/2026-11-17-k4-literature-proposals.md`): od 1 do 6 i tekst
werdyktu zbudowane — 1 w #149, 2 w #150 (ostrzeżenie o cyklu w VT; kryterium J4: najwyżej ×1,10
startów własnej regulacji kotła albo najwyżej 6 na godzinę przy medianie palenia 10 min), 3 w #151,
4 w #152, 5 i 6 z tekstem o przewymiarowaniu w #153 (gaz na stopniodzień był już z 7 dni); od 7 do
10 w ich wydaniach (niżej, „Wydania” i „Przed 0.3”); przerwę przed ponownym startem z 7 postanawia
się przy jej planowaniu. Zostaje to, co zbudowane, tam, gdzie badania się zgadzają, oraz tymczasowe wartości,
o których badania nic nie mówią (progi zapłonu i spalin, mróz, rampa, czasy).

1. Korekta komfortu domyślnie wyłączona, przynajmniej gdy strefy działają na TPI z VT, a zamiast
   tego proponowana przez doradcę. W badaniach to przesunięcie krzywej na podstawie jednego pokoju
   wzorcowego bez zaworu termostatycznego, proporcjonalne do niedogrzania pokoju — a nie korekta,
   która rośnie do swojego limitu na pokojach dławionych przez VT. Zgadzają się z tym starty z J4,
   od ×1,30 do ×4,42 (F8). To odwraca decyzję z 2026-10-10 (G11).
2. Zalecić cykl TPI co najmniej 10 minut dla stref, które wołają kocioł (domyślnie w VT 5). Dodatkowe
   starty przy −5 °C (F9) biorą się z przerw między impulsami VT, przy obciążeniu, przy którym kocioł
   z modulacją rzadko by gasł. Praktyka brytyjska dla kotłów gazowych to 6 cykli na godzinę.
3. Częste starty w dwóch stopniach: informacja powyżej około 6 na godzinę przez kilka godzin, alarm
   powyżej 12 (dziś tylko 12).
4. Straty ciepła budynku uznawane za znane dopiero po około 3 tygodniach grzania i pokazywane
   z zakresem.
5. Gaz na stopniodzień z 7 dni; zmiana względem poprzedniego dnia z pasmem na szum.
6. Tekst werdyktu wskazuje przewymiarowany kocioł jako główną przyczynę krótkich paleń.
7. Później: krótka przerwa przed ponownym startem palnika (3 do 5 minut), skracana przy dużym
   niedogrzaniu albo ciepłej wodzie i nigdy nieopóźniająca wyłączenia. Jest
   sprzeczna z zasadą 12 (grzanie od razu za VT), więc decyduje użytkownik. Razem z nią korekta
   proporcjonalna do niedogrzania: tylko z pokoi przy pełnym zapotrzebowaniu przez całe cykle, poza
   strefą martwą, z co najmniej dwóch pokoi, najwyżej 1 do 2 K.
8. Później: najpierw uczyć się przesunięcia krzywej, a jej nachylenia dopiero przy różnych
   temperaturach zewnętrznych; domyślnie „proponuj”; przestać obniżać wodę, gdy starty rosną albo
   palenia się skracają; pokazywać zmierzony skutek każdej zmiany.
9. Później: wyprzedzanie w prostej formie — ograniczona temperatura zewnętrzna „z wyprzedzeniem”
   tylko dla wolnych obiegów; słońce tylko obniża wodę i tylko trochę. Badania pokazują mały zysk
   z prognoz tam, gdzie pokoje mają już własne sterowanie.
10. Później: średnia temperatura powrotu albo udział poniżej około 45 °C obok udziału poniżej
    55 °C.

Badania zgadzają się z tym, co jest zbudowane: kształt krzywej, najwyższa temperatura wody obiegu,
woda ustawiana przez najbardziej wymagający obieg, krótkie palenia liczone poniżej 10 minut, ciepła
woda rozpoznawana z sygnałów samego kotła. Nie mówią nic o: zapobieganiu taktowaniu na podstawie
prognozy (FC2), progach zapłonu i spalin, paśmie strojenia 3 / 8 / 15 % ani o tym, czy prawdziwe
kotły używają identyfikatorów OpenTherm 16 i 24 (tryb „jak termostat”).

**K4 zamknięty 2026-12-08** (właściciel), przed pierwszym uruchomieniem sterowania na prawdziwym
kotle: każda tymczasowa decyzja i wartość zostaje taka, jak ją zbudowano, i każdą sprawdzamy
ponownie na danych tego kotła; blokady zostają; oddanie kotła, które zatrzymuje grzanie, jak przy
bramce bez termostatu, przyjęte tak, jak zaprojektowano (`docs/en/specification/scope.md` §11).

**Pierwsze uruchomienie sterowania na prawdziwym kotle**, w instalacji właściciela, od 2026-12-08.
Sesja z dostępem do tego Home Assistanta zapisuje raporty w `research/`: znalezione konflikty,
diagnostykę, oddanie kotła i restart bramki. Każde ustalenie sprawdzamy w kodzie, zanim stanie się
krokiem. Pierwsze są w `docs/en/development/plans/plan-0.2-i22.md`.

**Droga do 0.2.3** (właściciel, 2026-12-09):

1. I26 (`docs/en/development/plans/plan-0.2-i26.md`) i I27
   (`docs/en/development/plans/plan-0.2-i27.md`: wykres w Przeglądzie czytelny na telefonie, po
   zrzucie ekranu właściciela i zatwierdzonej makiecie), wydane razem jako następna beta
   (właściciel: budowane naraz, więc w jednej becie) i od razu wgrane na kocioł właściciela, dla
   poprawki podtrzymania. Potem I28 (`docs/en/development/plans/plan-0.2-i28.md`: obieg za
   zaworem mieszającym sterowany przez wtyczkę), wydane jako kolejna beta (właściciel,
   2026-12-09). I28 był zbudowany i przeszedł J4, zanim tamta beta wyszła, więc wszystkie trzy
   wyszły razem jako 0.2.3-beta.8, z I29 (obieg z zaworem mieszającym na każdym widoku) na słowo
   właściciela (właściciel, 2026-12-11).
2. Beta z I28 steruje kotłem właściciela przez 3 do 7 spokojnych dni, bez zmian ustawień: I28
   przepisuje liczenie wody z kotła, więc tydzień liczy się od niej (właściciel, 2026-12-09). Nie
   czekamy na nie: instalacja właściciela się nie zmieniła (właściciel, 2026-12-11;
   `docs/en/development/plans/plan-0.2-i31.md`).
3. Po tych dniach jedno sprawdzenie tylko do odczytu przez sesję z dostępem do Home Assistanta
   właściciela daje liczby z kroku 4 — w osobnej sesji właściciela, z promptem podanym
   2026-12-11 —, w tym gaz metodą z rozbicia (gaz na stopniodzień wobec
   wcześniejszej logiki przy tej samej pogodzie); pełne rozbicie palnika i gazu powtarzane jest
   tylko wtedy, gdy gaz albo starty nie spełniają kryterium (właściciel, 2026-12-09).
4. Kocioł właściciela pracuje „bez błędów” (wiersz 0.2), gdy przez tydzień na wersji do wydania:
   żaden alarm sterowania bez wyjaśnionej przyczyny, nastawa zawsze potwierdzona, żadne
   nieplanowane oddanie kotła; najwyżej 6 startów na godzinę przy medianie palenia co najmniej
   10 min (kryterium J4); żaden pokój nie jest niżej niż 0,5 °C pod nastawą dłużej niż godzinę;
   jedno celowe oddanie kotła (wyłączenie sterowania); i nie wyraźnie więcej gazu niż wcześniejsza
   logika właściciela przy tej samej pogodzie.
5. I22.16 po tygodniu sterowania, na słowo właściciela. Zrobione 2026-12-11 na słowo właściciela,
   po trzech dniach: kocioł właściciela już działa tą drogą (I31.3).
6. Pełny J4 na najnowszych Home Assistant, VT, SmartPI i VTherm Dashboard — w tym przekaźnik poza
   R1 i R19, awarie bramki, droga przez encję i kryterium startów — na `qas` z kodem następnej bety,
   uruchomiony w czasie jej spokojnych dni na kotle właściciela (właściciel, 2026-12-09: równolegle,
   nie po nich). Nie uruchamiamy go ponownie: pełny pakiet na `qas` bdc1a78 i scenariusze zmian od
   tamtej pory wystarczą (właściciel, 2026-12-11). Potem kandydat do wydania, `0.2.3-rc.1`: ten kod
   z I22.16, I31 i numerem wersji, a jego J4 tylko to, co one zmieniają. Wydany jako 0.2.3-rc.1 z
   `qas` 582a19b z numerem wersji i #472 (właściciel, 2026-12-12: „wypychamy i publikujemy wersję
   RC”); tydzień z kroku 4 liczy się na nim, z celowym oddaniem kotła i odczytami gazomierza (kontrola tylko do odczytu z
   2026-12-12, `plan-0.2-i31.md`).
7. Wydanie (K7): numer wersji, raport z testów kompletny i przemianowany, żadne otwarte ustalenie
   dotyczące wtyczki, przeredagowana uwaga „Beta” w README i instrukcji, zwykłe wydanie. 0.2.3 to
   pierwsze wydanie wtyczki, a nie kolejny krok po betach: jego sekcja w changelogu — notatki
   wydania — opisuje całą wtyczkę (czym jest i co robi, wymagania, instalację, aktualizację z bety,
   co przetestowano i jej granice), tak jak już robi to sekcja rc.1 (właściciel, 2026-12-12).
   Przygotowane 2026-12-13 z `qas` 1ff1d19 — kodu kandydata do wydania z #482, #483, #486
   i #489 (poprawkę F39, #476, już miał) —, jego J4 to kody aj, ak i al: żadne otwarte ustalenie dotyczące wtyczki. Kryteria
   sprawdzone na kotle właściciela (`plan-0.2-i31.md`): 1–3, 5, 8 i 9 spełnione; 4 i 7 w obecnym
   kształcie, bo za palenia odpowiada też logika SmartPI (właściciel, 2026-12-13); 6 pokazane przez
   awarię serwera, oddania kotła przy każdym zatrzymaniu i stanowisko (właściciel, 2026-12-13). Od
   następnego wydania notatki mają format Changed / Fixed / Diagnostics podany przez właściciela
   (CLAUDE.md, „How a release is made”). Wydane jako 0.2.3 2026-12-13. Potem 0.2.4: kod 0.2.3 na
   licencji AGPL-3.0, darmowej tylko dla projektów open source (właściciel, 2026-12-14); 0.2.3
   i wcześniejsze wydania wstępne, na Apache License 2.0, właściciel usunął ze strony wydań.
   Potem 0.2.5, przygotowane 2026-12-16 z `qas` 46eb16c2, jego kody J4 to am i an.
   Potem 0.2.6, przygotowane 2026-12-16 z `main` ee92986d: sam „Kocioł teraz”, bez J4
   (właściciel, 2026-12-16). Od W36 (2026-12-17) wydanie powstaje z `main` bez zmiany plików:
   tag właściciela, szkic z workflow i porządki w `dev` po zwykłym wydaniu (CLAUDE.md, „How a
   release is made”). Potem 0.2.7, pierwsze zwykłe wydanie zrobione w ten sposób, z tagiem na
   `main` 2d51c2ba z 2026-12-19, po wydaniu kandydującym 0.2.7-rc.1: wyłączenie c.o. przy
   cieple na zewnątrz (W33) i W36, jego kody J4 to ao i ap.

**Odłożone przez właściciela (2026-12-08):** zgłoszenie do autora SmartPI. SmartPI 1.0 czyta swój
czujnik wody jako zwykłą liczbę ze stałymi w °C (`smartpi/water_curve.py`, `water_value`), więc
Home Assistant w °F dostaje zły współczynnik (`research/2026-12-08-smartpi-1-0-2-options.md`,
sekcja 6).

## Przed 0.3

- Punkt decyzyjny po 2–4 tygodniach danych grzewczych z 0.2: pełny zakres, odchudzony zakres albo
  zatrzymanie po 0.2.
- W tym punkcie (K4, 2026-11-17): przerwa 3–5 min przed ponownym startem po zatrzymaniu grzania —
  skracana przy dużym niedogrzaniu albo ciepłej wodzie, nigdy nieopóźniająca
  wyłączenia (Siemens LMS14, czas przeciw taktowaniu w kotłach Vaillant; około 0,04 K przy −5 °C) —
  oraz histereza wezwania do grzania (ASHRAE Guideline 36). Obie są sprzeczne z zasadą 12 (grzanie
  od razu za VT): decyduje użytkownik. Przerwę przed ponownym startem sprawdzono w symulatorze w
  I13.6 (2026-11-26) i jej nie zbudowano: nie zmniejszyła liczby startów (zakres, §11).
- **Tryb podobny do termostatu przez encję termostatu kotła** (decyzja właściciela z 2026-12-06):
  postać, o którą proszono VT w
  [versatile_thermostat#2154](https://github.com/jmcollin78/versatile_thermostat/issues/2154), gdzie
  dwóch użytkowników pisze, że ta sama zasada działa u nich z pompą ciepła i z kotłem
  (`research/2026-12-06-discussion-211-vtherm-dashboard.md`). Dziś wtyczka tylko przełącza taką
  encję między grzaniem a wyłączeniem, jak przekaźnik. Do rozstrzygnięcia przy szczegółowym planie
  trybu, a potem do wpisania w zakresie, §5: strefa i jej niedogrzanie jak w dwóch pozostałych
  rodzajach; nastawa w granicach i z krokiem samej encji; wysyłana tylko przy zmianie i nie za
  często; co przywraca oddanie sterowania (pierwszy pomysł: nastawa, którą encja miała przed
  sterowaniem); jak użytkownik widzi, czy kocioł na nią reaguje.
- **Szablony urządzeń** (decyzje użytkownika z 2026-11-22, właściciela z 2026-11-30): to, czym
  różnią się połączenia kotła, przechodzi do jednego pliku YAML na urządzenie, w trzech warstwach:
  protokół, zachowanie i drogi do urządzenia. Po obecnych zmianach, które opierają wartości wtyczki
  na opublikowanych dowodach, przed pracami nad 0.3:
  [`plan-device-templates-2.md`](../../en/development/plans/plan-device-templates-2.md), który
  zastępuje pierwszy plan; ankieta wśród testerów czeka, aż będą testerzy. Pola i obecne karty są w
  [`device-connections.md`](../specification/device-connections.md).
- **Pomysły z `vtherm_api`** (przeczytane 2026-11-22), żaden nie jest potrzebny do bety:
  - *Impulsy stref znane z wyprzedzeniem.* VT mówi menedżerowi funkcji, kiedy zaczyna się cykl każdej
    strefy i jak długo grzeje (`async_on_underlying_power`, od `vtherm_api` 0.9.0). Wtyczka mogłaby
    odróżnić krótką przerwę między strefami od prawdziwego końca zapotrzebowania, czyli przerwę,
    która gasi palnik przy 5-minutowym cyklu VT. To jest sprzeczne z zasadą 12, więc decyduje
    użytkownik, a zysk trzeba najpierw zmierzyć w symulatorze.
  - *Ostrzeżenie przed trybem bezpiecznym VT.* Zegary świeżości VT (`vtherm_api` 0.12.0, wydane
    2026-11-23; VT 12.1.1 je wypełnia) pozwalają powiedzieć, że czujnik milczy przez większą część
    opóźnienia bezpieczeństwa VT: w propozycji do 0.3 (`plan-0.3.md`, W21).
  - *Jeden sygnał dla każdego algorytmu strefy: „ta strefa dostaje teraz ciepło”.* Autor SmartPI
    zaproponował interfejs na tym poziomie 2026-11-22. Byłaby to mała, opcjonalna umowa w
    `vtherm_api`, najpierw omówiona z autorami VT i SmartPI, z działającą wtyczką jako dowodem i bez
    pull requesta przed ich zgodą.
- **MCP dla wtyczki** (właściciel, 2026-12-06): zaplanowane i zbudowane 2026-12-07 —
  [`plan-mcp.md`](../../en/development/plans/plan-mcp.md).
- **Ławka do porównywania sterowania wtyczki** (właściciel, 2026-12-10): wersje sterowania
  porównywane w symulatorze na wielu kotłach i domach, według reguł spisanych przed uruchomieniem —
  metoda z `vtherm_bench` KipKa, nie jego kod — prawdopodobnie w osobnym repozytorium. Zaplanowana
  w [`plan-bench.md`](../../en/development/plans/plan-bench.md); czeka na decyzje właściciela (B0)
  i niczego nie wstrzymuje. Pierwsze użycie: część A planu 0.3.
- **Testy na GitHubie, od gałęzi roboczej do wydania** (właściciel, 2026-12-19/20): zmiana
  powstaje na własnej gałęzi roboczej i trafia do `qas`, gdy przejdzie na niej cały zestaw testów;
  `main` bierze ten sam kod z `qas`, a testy nie idą drugi raz tam, gdzie kod i to, od czego
  zależy, są te same; gałąź `dev` znika. Zaplanowane w
  [`plan-ci-stages.md`](../../en/development/plans/plan-ci-stages.md) (W37), zatwierdzone przez
  właściciela 2026-12-20; zatrzymuje się dla właściciela przed zmianą workflow i przed usunięciem
  `dev`, niczego nie wstrzymuje.
- **Dokumentacja doprowadzona do zgodności z kodem i z samą sobą** (właściciel, 2026-12-20): po
  analizie wszystkich dokumentów — przewodnik użytkownika, README i dokument techniczny
  przeczytane zdanie po zdaniu z kodem — błędne i brakujące opisy są poprawiane, historia znika z
  bieżących dokumentów, ten plan staje się jedną tablicą tego, co zrobione i co zostało, a
  dokumentów pilnuje test. Zaplanowane w
  [`plan-docs-corrections.md`](../../en/development/plans/plan-docs-corrections.md),
  zatwierdzone przez właściciela 2026-12-20; tylko dokumenty, część po części; niczego nie
  wstrzymuje.
- **Przejście VTherm Dashboard do VT** (jego autor, 2026-12-07, dyskusja #211): wersja 1.0 nie
  jest planowana; panel może zostać wbudowany w Versatile Thermostat; jego SDK i hooki zostają
  standardem. Gdy się przeniesie, sprawdzić, z jaką wersją porównywane są wtyczki, i poszerzyć
  `DASHBOARD_VERSIONS` (`dashboard.py`, dziś `>=0.3.0-0,<1.0`), zanim nasze części znikną.

## Plany wydań

- 0.1 — `docs/en/development/plans/plan-0.1.md`
- 0.2 — `docs/en/development/plans/plan-0.2.md`
- 0.2.1 — `docs/en/development/plans/plan-0.2.1.md`: poprawki po przeglądzie z 2026-09-24 i decyzje
  użytkownika z 2026-09-25, przed testowym HA
- 0.2.2 — `docs/en/development/plans/plan-0.2.2.md` (szczegóły: `docs/en/development/plans/plan-0.2.2-details.md`): poprawki
  po przeglądzie z 2026-09-26 i decyzje użytkownika z 2026-09-26/27; pierwsza wersja do
  opublikowania (tymczasowo)
- 0.2, krok I6 — `docs/en/development/plans/plan-0.2-i6.md`: konfiguracja zaczyna się od tego, jak jest podłączony kocioł,
  trybu sterowania, źródła ciepła i typu kotła (decyzje użytkownika z 2026-10-08 i
  2026-10-09)
- 0.2, krok G11 — `docs/en/development/plans/plan-0.2-g11.md`: korekta komfortu domyślnie włączona, temperatura pokojowa
  krzywej Auto albo Ręczna, reguła długiego palenia i strażnik okna (decyzje użytkownika
  z 2026-10-10)
- 0.2, krok I7 — `docs/en/development/plans/plan-0.2-i7.md`: konfiguracja i opcje przechodzą przez menu sekcji,
  zapisywane raz na końcu, jak w Versatile Thermostat (decyzje użytkownika z
  2026-10-10)
- 0.2, krok I8 — `docs/en/development/plans/plan-0.2-i8.md`: wtyczka kotła, jeden formularz na pozycję menu — to, co należy
  do pokoi i stref, odpada, obiegi i łańcuch sterowania stają się pozycjami menu, teksty krótkie i
  proste (decyzje użytkownika z 2026-10-10)
- 0.2, krok I10 — `docs/en/development/plans/plan-0.2-i10.md`: strona „Smart Boiler” w menu bocznym i te
  same części jako karty, zmiana krzywej ze strony z tymi samymi sprawdzeniami co w ustawieniach
  (decyzje użytkownika z 2026-11-18)
- 0.2, krok I11 — `docs/en/development/plans/plan-0.2-i11.md`: sterowanie włącza i wyłącza tylko
  administrator w ustawieniach wtyczki, oraz automatyzacje; przełącznik „Sterowanie” staje się
  samym pokazaniem stanu (decyzje użytkownika z 2026-11-22, po F19 z J4)
- 0.2, krok I12 — `docs/en/development/plans/plan-0.2-i12.md`: integracja z VT tylko przez
  `vtherm_api`; o grzaniu decyduje centralny kocioł VT przez pomocnika, za którym idzie wtyczka;
  bez pauz nauki, interfejsu wody i własnej ochrony przed mrozem; pokoje z VT; VT 10.6.5 jako
  najstarsza obsługiwana wersja (decyzje użytkownika z 2026-11-24 i 2026-11-25)
- 0.2, krok I13 — `docs/en/development/plans/plan-0.2-i13.md`: poprawki z literatury — „Nie daje
  ciepła” tylko wtedy, gdy pokojowi brakuje ciepła, połączenie z kotłem bez migania, tempo
  korekty komfortu, przedział dla budynku i werdykt, liczby monitora, przerwa przed ponownym
  startem (sprawdzona, niezbudowana), ograniczenie modulacji (na życzenie), dłuższa średnia
  temperatury zewnętrznej dla ciężkich domów, dokumenty (decyzja użytkownika z 2026-11-26)
- 0.2, krok I14 — `docs/en/development/plans/plan-0.2-i14.md`: poprawki po pierwszej konfiguracji
  bety przez właściciela — podłogówka bez mieszacza pytana wprost, bezpieczny odczyt °F,
  ograniczenie modulacji usunięte na stałe; konfiguracja w dwóch częściach i prostsze formularze;
  termostaty celowo pominięte przez kocioł centralny VT; krzywa z nachylenia i przesunięcia, jej
  liczby na stronie Smart Boiler, jednostki Home Assistanta; oceny monitora bez ustawień, kocioł
  stający, gdy pokoje są ciepłe, stany kotła na stronie; ciepła woda tak, jak robi to kocioł;
  pamięć wtyczki (decyzje właściciela z 2026-11-29/30; pierwsza część wydana jako 0.2.3-beta.2,
  reszta jako 0.2.3-beta.3, przed szablonami urządzeń)
- 0.2, krok I15 — `docs/en/development/plans/plan-0.2-i15.md`: ustawienia i strona Smart Boiler po
  przeglądzie bety przez właściciela — sygnały kotła w panelach, bez sekcji Kocioł i bez limitów
  świeżości, poziom szczegółowości na początku, każdy ekran najpierw ze stanem, krótkie teksty,
  ekran diagnostyczny zamiast werdyktu, pompy na schemacie, krzywa przy wyłączonym sterowaniu,
  poprawki pakietu testów (decyzje właściciela z 2026-11-30, przed szablonami urządzeń)
- 0.2, krok I16 — `docs/en/development/plans/plan-0.2-i16.md`: dlaczego kocioł tak zrobił —
  reguła długiego palenia poprawiona po analizie prawdziwych przebiegów, dowody zdarzenia w
  dzienniku, częste starty według ich przyczyny z progami VT, strefy, które same nie wezwą kotła
  (decyzje właściciela z 2026-12-01)
- 0.2, krok I17 — `docs/en/development/plans/plan-0.2-i17.md`: poprawki po pełnym J4 na `qas`
  9924a54 — „wyłącz” z VT po 2 minutach, kontrola czujnika zewnętrznego po zmianie jednostek,
  „Sterowanie włączone” zapisane mimo blokady, zbyt wczesne ustąpienie, pakiet testów (decyzja
  właściciela z 2026-12-03); I15, I16 i I17 wydane jako 0.2.3-beta.4
- 0.2, krok I18 — `docs/en/development/plans/plan-0.2-i18.md`: zakresy czasu w zakładce Palnik i
  w Przeglądzie — ostatnie 24 h, dziś, wczoraj, 7 dni i własny zakres w obrębie 8 dni, przy kilku
  dniach słupki dzień po dniu (decyzje właściciela z 2026-12-05); wydane jako 0.2.3-beta.5 razem
  z szablonami urządzeń T3–T11
- 0.2, krok I19 — `docs/en/development/plans/plan-0.2-i19.md`: dane błędne, brakujące i pomieszane,
  wszędzie — zasada dla każdego wejścia do wtyczki, poprawki tam, gdzie wtyczka nie obsługuje
  przypadku (nastawa ogrzewania będąca nastawą ciepłej wody, zablokowany sygnał ciepłej wody,
  wiadomości MQTT, zamrożony pokój, ustawienia zapisane na zmianie z międzyczasu), testy, które
  pilnują reszty (właściciel, 2026-12-05/06); wydane jako 0.2.3-beta.6
- 0.2, krok I20 — `docs/en/development/plans/plan-0.2-i20.md`: co mówi monitor, po prawdziwych
  danych właściciela — zatrzymanie to odpoczynek kotła, przerwy według przyczyny i temperatury
  zewnętrznej, jedna przyczyna na długie palenie, wilgotność jako podpowiedź, pełny dziennik, nowa
  nazwa dolnej granicy krzywej, cichy termometr wskazany tam, gdzie ma znaczenie (decyzje
  właściciela z 2026-12-06); wydane jako 0.2.3-beta.6
- 0.2, krok I21 — `docs/en/development/plans/plan-0.2-i21.md`: nowe wejścia SmartPI 1.0 —
  instrukcja zaleca jego ogrzewanie wodne z zasilaniem obiegu jako czujnikiem wody, mówi, co robi
  z „Nie daje ciepła”, ostrzega przed automatyzacją dla 0.6.x, podaje szablon dla trybu tylko
  monitorowania; opóźnienie włączenia VT już nie jest „Nie daje ciepła” (decyzje właściciela z
  2026-12-08); wydane jako 0.2.3-beta.6
- 0.2, krok I22 — `docs/en/development/plans/plan-0.2-i22.md`: „grzej wodę teraz” jako żądanie —
  1 lub 0 od wtyczki, logika w automatyzacjach użytkownika, wtyczka zeruje je, gdy ładowanie
  ruszy albo minie limit; wbudowane dogrzewanie i pole skryptu usunięte (decyzje właściciela z
  2026-12-08); poprawki strony po sprawdzeniu na produkcji; to, co pokazało pierwsze uruchomienie
  sterowania na prawdziwym kotle — bramka bez termostatu trzyma „grzanie wyłączone” po wtyczce, a
  droga MQTT do OTGW oznaczona jako sprawdzona na prawdziwym kotle po tygodniu; ustawienia widoczne
  dla analiz — „było → jest” w dzienniku i narzędzie „Ustawienia” tylko do odczytu dla asystentów
  AI; budowane na słowo właściciela; wydane jako 0.2.3-beta.7, I22.16 czeka
- 0.2, krok I23 — `docs/en/development/plans/plan-0.2-i23.md`: opóźnienie włączenia VT w trakcie
  grzania przez wtyczkę — grzanie trwa przez nie, także po restarcie, więc palnik nie staje na
  czas oczekiwania VT (decyzja właściciela z 2026-12-08); po I22, na słowo właściciela; wydane
  jako 0.2.3-beta.7
- 0.2, krok I24 — `docs/en/development/plans/plan-0.2-i24.md`: ostrzeżenia, które trwają —
  porady przetrwają przeładowanie i restart, a „Ignoruj” zostaje; osobne ostrzeżenie dla każdego
  pokoju, który nie może sam uruchomić kotła (decyzje właściciela z 2026-12-08); wydane jako
  0.2.3-beta.7
- 0.2, krok I25 — `docs/en/development/plans/plan-0.2-i25.md`: przywracanie nastawy ciepłej wody,
  które nie może narastać — wtyczka zgłasza każde zakończenie żądania, przykład z instrukcji
  przywraca stałą normalną wartość, także po awarii — E5 w J4 oceniane po bramce i DB1 w J4 dla
  VTherm Dashboard (decyzje właściciela z 2026-12-09); wydane jako 0.2.3-beta.7
- 0.2, krok I26 — `docs/en/development/plans/plan-0.2-i26.md`: podtrzymanie po „wyłącz” od VT —
  nigdy nie zapala palnika, tylko przedłuża trwające palenie, a jego długość wtyczka dobiera z
  danych instalacji, z wartością domyślną (decyzje właściciela z 2026-12-09); przed kandydatem do
  wydania 0.2.3; wydane jako 0.2.3-beta.8
- 0.2, krok I27 — `docs/en/development/plans/plan-0.2-i27.md`: wykres w Przeglądzie czytelny na
  telefonie — trzy wykresy na jednej osi czasu (woda kotła, ciepła woda, praca kotła), zasilanie
  jako pasmo, osie dopasowane do wartości, prośba wtyczki nazwana „zadana” (decyzje właściciela z
  2026-12-09, z zatwierdzoną makietą); w następnej becie, razem z I26; wydane jako 0.2.3-beta.8
- 0.2, krok I28 — `docs/en/development/plans/plan-0.2-i28.md`: obieg za zaworem mieszającym,
  sterowany przez wtyczkę — stała temperatura albo własna krzywa, woda z kotła jako najwyższa
  potrzeba wołających obiegów, zawór przez temperaturę docelową sterownika albo pozycję z własną
  pętlą wtyczki (decyzje właściciela z 2026-12-09); beta po I26 i I27; wydane razem z nimi jako
  0.2.3-beta.8
- 0.2, krok I29 — `docs/en/development/plans/plan-0.2-i29.md`: obieg z zaworem mieszającym na
  każdym widoku — własny wykres i tor zaworu w ostatnich 24 h, kafelek, jego woda i krzywa w
  „Kocioł teraz”, jego czujnik wśród sygnałów, jego zadana zapisywana w historii i nazwana
  „zadana” (decyzje właściciela z 2026-12-11), z poprawkami po J4 na `qas` bdc1a78 (F35, L52, L53,
  baza podłogi, MV8, V8); wydane razem z I26, I27 i I28 jako 0.2.3-beta.8
- 0.2, krok I30 — `docs/en/development/plans/plan-0.2-i30.md`: zasilanie i powrót każdego obiegu —
  obiegu prosto z kotła to kocioł, każdego innego własny czujnik zasilania i nowy czujnik powrotu,
  tylko do wyświetlania (decyzje właściciela z 2026-12-11); wydane razem z I26–I29 jako 0.2.3-beta.8
- 0.2, krok I31 — `docs/en/development/plans/plan-0.2-i31.md`: przed kandydatem do wydania —
  „za mało pełnych paleń” na karcie Palnik, podsumowanie alarmów z nazwą punktu kontrolnego,
  I22.16 na słowo właściciela, ucięte palenia na karcie Palnik bez błędu wtyczki, F37 (decyzje
  właściciela z 2026-12-11); po J4 do a3c6d52 F38, scenariusz V9 i DB1, który tylko ogląda
  (2026-12-12); wydane jako 0.2.3-rc.1
- 0.2.5 — `docs/en/development/plans/plan-0.2.5.md`: poprawki przed 0.3 (decyzje właściciela z
  2026-12-15; osie krzywej grzewczej w `plan-0.2.5-w30.md`, usunięte „eksperymentalne” w
  `plan-0.2.5-experimental.md`, zapis ustawień bez oddania w `plan-0.2.5-i23-5.md`, usunięte
  dawne zdejmowanie ograniczenia modulacji w `plan-0.2.5-w18.md`); po 0.2.4
- 0.2.6 — `docs/en/development/plans/plan-0.2.6.md`: „Kocioł teraz” znów rysuje płynącą wodę
  (W35), wydane jako 0.2.6; wydanie z `main` bez zmiany plików (W36,
  `docs/en/development/plans/plan-0.2.6-w36.md`; decyzje właściciela z 2026-12-17), zbudowane
  2026-12-17; oraz wyłączenie centralnego ogrzewania powyżej temperatury zewnętrznej (W33),
  funkcja w samym Smart Boiler, ciepła woda użytkowa jak dotąd (decyzje właściciela z 2026-12-16),
  zbudowane 2026-12-18 (`docs/en/development/plans/plan-0.2.6-w33.md`), wydane razem z W36 jako
  0.2.7 2026-12-19, przed 0.3 (właściciel, 2026-12-18)
- 0.3 i dalej — `docs/en/development/plans/plan-0.3.md`: zebrany zakres po 0.2.5 — dane z kotła
  (0.3), skąd biorą się starty (0.4) i dalsze wydania —, z decyzjami właściciela, dowodami z jego
  kotła i otwartymi pytaniami (właściciel, 2026-12-09, przebudowany 2026-12-14/15); po 0.2.7
- Szablony urządzeń, pierwszy plan — `docs/en/development/plans/plan-device-templates.md`: jeden
  plik parametrów na urządzenie kotła, po pierwszym wydaniu (decyzje użytkownika z 2026-11-22);
  zastąpiony planem poniżej
- Szablony urządzeń — `docs/en/development/plans/plan-device-templates-2.md`: pierwszy plan
  dopasowany do kodu — najpierw zapis dzisiejszego zachowania, potem pliki przejmują je krok po
  kroku, encje najpierw dla urządzeń nieznanych; ankieta wśród testerów czeka, aż będą testerzy
  (decyzje właściciela z 2026-11-30)
- VTherm Dashboard — `docs/en/development/plans/plan-vtherm-dashboard.md`: wtyczka w panelu VT
  tam, gdzie jest zainstalowany — alarmy, kocioł teraz, instalacja i ostatnie 24 h na jego
  przeglądzie, własna zakładka, kafelek przy każdym termostacie, ustawienia — bez zmian tam, gdzie
  go nie ma; zbudowany 2026-12-06/07 (decyzje właściciela z 2026-12-06); wydane jako 0.2.3-beta.6
- Dane kotła dla asystentów AI — `docs/en/development/plans/plan-mcp.md`: siedem narzędzi tylko do
  odczytu w zestawie „Assist” Home Assistanta, tak jak robi to VT, dostępnych, gdy któraś encja
  wtyczki jest udostępniona asystentom głosowym (decyzje właściciela z 2026-12-07); wydane jako 0.2.3-beta.6
- Wygląd w VTherm Dashboard i na stronie „Smart Boiler” — `docs/en/development/plans/plan-dashboard-ui.md`:
  dwa kafelki, które nie pokazywały się w prawdziwym panelu (F33), układ widoków, jeden wybierak
  zakresu czasu i testy automatyczne, które renderują wtyczkę w prawdziwym panelu 0.3.1 (decyzje
  właściciela z 2026-12-07); wydane jako 0.2.3-beta.6
- Kocioł teraz z rysunkiem instalacji — `docs/en/development/plans/plan-dashboard-boiler-now.md`:
  „Kocioł teraz” i „Instalacja” w panelu jako jedna karta, rysunek obok wartości kotła i obiegi z
  pokojami, na telefonie jedno pod drugim (decyzja właściciela z 2026-12-07); wydane jako 0.2.3-beta.6
- Ławka do porównywania sterowania wtyczki — `docs/en/development/plans/plan-bench.md`: wersje
  sterowania porównywane w symulatorze na wielu kotłach i domach, według reguł spisanych przed
  uruchomieniem, prawdopodobnie w osobnym repozytorium (prośba właściciela z 2026-12-10); czeka na
  decyzje właściciela (B0)
- Testy na GitHubie, od gałęzi roboczej do wydania —
  `docs/en/development/plans/plan-ci-stages.md`: gałąź robocza na każdą zmianę, `qas` i `main`;
  cały zestaw testów raz na zmianę i potwierdzenie zamiast drugiego przebiegu w drodze do `main`;
  gałąź `dev` znika (W37; decyzje właściciela z 2026-12-19/20); w budowie, z przystankami dla
  właściciela
- Dokumentacja doprowadzona do zgodności z kodem i z samą sobą —
  `docs/en/development/plans/plan-docs-corrections.md`: błędne i brakujące opisy, historia poza
  bieżącymi dokumentami, jedna tablica tego, co zrobione i co zostało, nazwy plików planów, test
  dokumentów (decyzje właściciela z 2026-12-20); w budowie, część po części
