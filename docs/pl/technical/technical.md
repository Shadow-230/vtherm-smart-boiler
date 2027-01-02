[English version](../../en/technical/technical.md)

# Smart Boiler for Versatile Thermostat — dokumentacja techniczna

Status: aktualny.

Ten dokument opisuje budowę integracji: jej części, jeden krok sterowania, cykl życia, to, co
zapisuje, i sposób testowania. Co integracja robi dla użytkownika, opisuje
[przewodnik użytkownika](../user-guide/user-guide.md); wszystkie zasady i decyzje są w
[`docs/pl/specification/scope.md`](../specification/scope.md). Skróty: Home Assistant (HA), Versatile Thermostat
(VT), OpenTherm Gateway (OTGW), Message Queuing Telemetry Transport (MQTT).

## Spis treści

1. [Przegląd](#1-przegląd)
2. [Struktura repozytorium](#2-struktura-repozytorium)
3. [Zadania komponentów](#3-zadania-komponentów)
4. [Jeden krok sterowania](#4-jeden-krok-sterowania)
5. [Cykl życia](#5-cykl-życia)
6. [Stan trwały](#6-stan-trwały)
7. [Testowanie](#7-testowanie)

## 1. Przegląd

Integracja (domena `vtherm_smart_boiler`) jest wtyczką VT. Kocioł centralny VT decyduje, kiedy
kocioł grzeje, przez pomocnika, za którym idzie wtyczka; wtyczka decyduje, jak ciepła jest woda,
zapisuje to do kotła i oddaje kocioł przy każdym wyjściu, poza zapisem ustawień, gdy nastawa sama
wygasa i sterowanie zostaje włączone. Trzy rzeczy wstrzymują grzanie wbrew wezwaniu VT: odcięcie
zewnętrzne, limit otwartych zaworów i najkrótsza przerwa po grzaniu (dwie ostatnie włącza użytkownik).
Przy opcji, która trzyma ostatnie zawory otwarte dla pompy (W9), wezwanie samych tych zaworów też nie
daje ciepła. Tam, gdzie VT pyta wtyczki o swój kocioł (VT 14), wtyczka mówi VT „bez ciepła”, gdy wstrzymuje grzanie, żeby VT nie uczył się z
cykli, które nie mogą grzać (część 3, „Limit otwartych zaworów”).

- **Czysta logika w `core/`.** Każde prawo sterowania i uczenia, analiza monitora i diagnoza kotła
  to czysty Python bez importów HA — test parsuje importy `core/`, żeby to wymusić. Ten sam rdzeń
  działa w testach jednostkowych, w symulatorze i w HA.
- **Strona HA** wokół niego zbiera dane wejściowe z encji wybranych przez użytkownika, uruchamia
  rdzeń na timerach i przy zmianach stanu, wykonuje jego zapisy i publikuje czujniki, czujniki
  binarne, przełączniki, przyciski i zgłoszenia w Naprawach.
- **`vtherm_link.py` to jedyne wejście do danych stref.** Czyta każdą strefę wyłącznie przez
  `vtherm_api` (zasada użytkownika, 2026-11-24/25; I12.7). Pokoje to termostaty przekazane przez
  VT modułowi funkcji wtyczki, których `entry_infos` mówią, że liczy je kocioł centralny VT
  (`used_by_controls_central_boiler`; I12.11); wtyczka nie prowadzi własnej listy. Termostat
  przekazany, a nieliczony, nie jest pokojem, i wymienia go jego własne informacyjne zgłoszenie
  w Naprawach. Gdy VT nie trzyma termostatu pokoju, który wtyczka znała — VT go przeładowuje
  albo po ponownym starcie jeszcze go nie uruchomił (pokoje zapisane we własnym magazynie wtyczki) —
  pokój zostaje, jako nieznany, więc okres rozpoznania i okres karencji z decyzji 3 nadal
  działają; znika, gdy VT przekaże go jako nieliczony albo gdy rejestr Home Assistanta nie zna
  już jego encji. Strefę rozpoznaje się po zadeklarowanym `entity_id`, a nazywa zadeklarowanym
  `name`; gdy VT nie trzyma jej termostatu, ostatnim znanym (do ponownego startu Home Assistanta).
  Z termostatu:
  temperatura pokoju i czas jej pomiaru przez VT, nastawa, tryb, czy strefa grzeje i czy jej
  urządzenie pracuje oraz powód, dla którego VT trzyma ją wyłączoną (tylko okno). Z jego
  `entry_infos`: typ, cykl i urządzenia, czy liczy go centralny kocioł VT, termometr i czujnik
  okna pokoju, jego opóźnienie bezpieczeństwa (`safety_delay_min`; pomiar starszy od niego
  wskazuje pokój, z wiekiem pomiaru, w uzasadnieniu długiego palenia — bez zgłoszenia naprawy — i
  nigdy nie pomija pokoju — płaski odczyt może oznaczać pokój nasycony; I19.5, I20.7,
  `core/quiet_thermometer.py`) oraz ustawienia centralnego kotła VT. Z wywołań VT na module funkcji: strefa liczy
  się jako uruchomiona od pierwszego `refresh_state` od VT, a jej wypełnienie i otwarcie zaworu to
  to, co ostatnio podał hak mocy VT jako zastosowane. Strefa, której termostatu VT nie przekazał,
  jest nieznana; nic z encji klimatu VT jej nie zastępuje. Historia pokoi to to, co odczytał,
  przechowywane przez samą wtyczkę (zobacz [Stan trwały](#6-stan-trwały)); nic z encji klimatu VT
  do niej nie trafia. Nic z encji klimatu VT nie jest czytane, ani tryb centralny VT. To, co
  bierze z Home Assistanta o VT, to informacja Home Assistanta, nie dane VT: czy VT jest wczytany
  i jego wersja (integracje i wpisy konfiguracji) oraz rejestr encji — czy VT ma encje klimatu
  (zgłoszenie o przeładowaniu niżej) i obszar encji (skrót obszaru w obiegu). Nie czyta niczego
  ze SmartPI. Żaden inny moduł nie odczytuje stanu strefy po nazwie encji, a test
  (`tests/test_vt_boundary.py`) wymienia każde miejsce integracji, które czyta stan, historię
  stanu albo wpis konfiguracji, i czyja to encja: żadna nie jest encją VT, z jednym wyjątkiem niżej.
- **Co analizy czytają ponadto** (I16, decyzje właściciela z 2026-12-01). Z `entry_infos` każdego
  termostatu, tylko dla analiz i porad: moc urządzenia i jej jednostkę (`device_power`,
  `power_unit`), sterowane encje (`underlying_entity_ids`), typ (`thermostat_type`), tryb
  automatycznej regulacji (`auto_regulation_mode`), minimalne opóźnienie aktywacji
  (`minimal_activation_delay`) i, z części wpisu centralnego, opóźnienie aktywacji centralnego
  kotła (`central_boiler_activation_delay_sec`). Dają obciążenie każdego pokoju i jego miejsce
  w regule VT (`ZoneLoad`, `core/zone_call.py`) oraz czekanie, które VT dodaje przed wezwaniem
  (`core/starts.py`). Opóźnienie aktywacji liczy się też w sterowaniu: ogranicza, jak długo
  grzanie, które dała wtyczka, trwa, gdy VT odlicza to opóźnienie (I23, `core/controller.py`),
  i jest odejmowane od każdego powrotu w próbkach przytrzymania „wyłącz” VT — gdy nie jest znane,
  przytrzymanie zostaje przy wartości domyślnej (I26.2).
  Okno pokoju jest czytane z tego, że VT trzyma strefę wyłączoną
  (`hvac_off_reason`), z automatycznego wykrywania okna VT (jego zdarzenie) i z czujnika okna,
  który nazywa jego `entry_infos` — własnego urządzenia użytkownika, którego stan jest czytany
  z Home Assistanta, a jego ostatnia zmiana mówi, od kiedy okno jest otwarte. **Wyjątek:** dwa
  progi centralnego kotła VT (urządzeń, mocy) są czytane z encji `number`, które użytkownik
  wskazuje w **Powiązaniu z Versatile Thermostat** (I14.12), bo `vtherm_api` 0.13.1 nie niesie
  ani ich, ani stanu okna. Służą tylko analizom i poradom (`core/zone_call.py`,
  `core/starts.py`), nigdy sterowaniu. `read_vt_thresholds` czyta każdy tak, jak ocenia go
  działający VT: liczbę urządzeń jako `int()` wartości w VT; próg mocy w watach z wartości w jej
  jednostce, z częścią ułamkową od VT 13 (i gdy wersja VT nie jest znana), a przed tym jako `int()`
  tej wartości w VT — więc 1,5 kW to 1500 W w VT 13 i 1000 W w VT 12, a 0,8 kW to 800 W i 0
  (wyłączone). Prośba do autora VT o oba w API została napisana i nigdy
  nie wysłana; jeśli API VT kiedyś je poda, wyjątek zniknie.
- **Wezwanie ciepła Zone Boiler Demand, tylko do pokazania.** Gdy jej wtyczka ma wpis konfiguracji,
  który nie jest wyłączony, `vtherm_link.read_zone_boiler_demand` czyta stan i atrybuty encji jej
  wezwania ciepła, znalezionej w rejestrze encji po platformie i unikalnym identyfikatorze, a
  `core/zone_boiler_demand.demand_now` sortuje je na trzy przypadki: decyduje (jej atrybut
  `control` to `active`, a stan to włączony albo wyłączony), teraz nie decyduje (`control` to inny
  znany kod albo `active` przy stanie nieznanym) albo jej odpowiedzi nie da się odczytać (brak
  encji, nieznany stan lub `control`, albo `answer` sprzeczny ze stanem). Pokazują to strona,
  narzędzie stanu asystentów (`control.zone_boiler_demand`, bez nazwy żadnej strefy) i pobrana
  diagnostyka. Sterowanie nigdy tego nie czyta, a wtyczka niczego nie zapisuje w Zone Boiler Demand.
- **Cisza czujnika zewnętrznego, tylko dla ostrzeżenia** (W21, `core/vt_safety.py`; nigdy
  sterowanie). Wtyczka czyta, osobno od `ZoneState` pokoi i `RUNTIME_MEMBERS`, które nic z tego nie
  zawierają: z `entry_infos` każdego termostatu czujnik zewnętrzny, który wskazuje VT
  (`external_temperature_sensor_entity_id`), jego opóźnienie bezpieczeństwa (`safety_delay_min`,
  bez wymyślonej wartości dla brakującego) i minimum bezpieczeństwa (`safety_min_on_percent`,
  0,5 VT, gdy go brak); z termostatu, przez `runtime_readings`, zegar zewnętrzny VT
  (`last_ext_temperature_measure`), jego tryb i działanie oraz powód wyłączenia
  `hvac_off_safety_detection`; oraz stan czujnika z Home Assistanta (własne urządzenie
  użytkownika). Reguła, czysta, ocenia tylko pokoje na przełącznikach lub zaworach (nigdy na
  klimatach, także regulowanych zaworem): pokój się liczy, gdy VT go ograniczył — według
  zdarzenia bezpieczeństwa VT `start` (`VThermLink._on_safety_start`, drugi nasłuch obok zaufania
  do pokoi) albo według jego powodu wyłączenia — a zegar zewnętrzny jest starszy niż opóźnienie
  (starszy niż 1,5 raza, gdy czujnik nadal się odczytuje; ograniczony pokój liczy się od razu,
  bez względu na jego obecny cykl pracy, gdy czujnika nie ma od połowy opóźnienia, także zanim
  jego zegar przekroczy opóźnienie); albo, gdy czujnika nie ma od połowy
  opóźnienia, a pokój prosi o co najmniej minimum bezpieczeństwa, zanim VT go ograniczy. Ustalenie
  (`OutdoorSilence`) jest śledzone przy każdym odświeżeniu w `try`, który zapisuje błąd raz na
  serię awarii. Obserwacja, którą trzyma (ostatni `start` VT dla pokoju i od kiedy czujnika nie
  ma), zostaje w `hass.data` przez przeładowania wtyczki. Czujnik, który trzyma ostatnią wartość,
  jest zgłaszany dopiero po ograniczeniu przez VT; opóźnienie skrócone przez `set_safety` VT nie
  jest widoczne.
- **Czujnik wskaźnika restartu w formularzu** (W29.3, `config_flow.restart_indicator_error`).
  Gdy użytkownik wybiera inny czujnik niż zapisany i ma on wartość, formularz go odrzuca
  (`restart_entity_no_restart`), chyba że jego klasa urządzenia to czas albo czas trwania, albo
  jest liczbą w jednostce czasu, albo liczbą bez jednostki i bez klasy stanu `measurement`.
  Zapisanego nie ocenia.
- **Droga dla wody, tylko dla alarmu braku przepływu.** `ZoneState.water_path` (od 0 do 1,
  `None`, gdy nieznana) mówi, jak otwarta jest droga wody pokoju; `ZoneState.water_path_told` mówi,
  czy pokój w ogóle potrafi to powiedzieć — po typie termostatu i encjach, które wskazują jego
  ustawienia, nigdy po chwilowym odczycie. Zawór jest czytany z własnej encji (stan względem jej
  atrybutu `max`, 100, gdy go nie ma), wskazanej w `entry_infos`: `underlying_entity_ids` dla
  `over_valve`, `opening_degree_entity_ids` dla `over_climate` z regulowanym zaworem. Przekaźnik
  jest otwarty, gdy VT mówi, że urządzenie jest aktywne, a zamknięty, gdy VT już wystartował ten
  termostat, nie zgłasza aktywnego urządzenia i każdy jego przekaźnik jest wyłączony
  (`inverse_switch_command` oznacza przekaźnik działający odwrotnie). Encja
  jest własnym urządzeniem użytkownika, czytanym z Home Assistanta tak jak czujnik okna, a nie
  hakiem zaworu z `vtherm_api`: hak nic nie mówi o `over_valve` ani o przekaźniku, a otwarcie,
  które VT zapisuje, różni się od udziału, który podaje (minimalne otwarcie, maksymalne
  zamknięcie, próg otwarcia). Reguły są czyste, w `core/water_path.py`. `valve_open` zostaje
  udziałem VT: sterowanie, historia pokoi i analizy czytają go jak dotąd.
- **Otwarcia zaworów w pokojach, dla limitu otwartych zaworów** (W61, `VThermLink.openings`, które
  daje `RoomOpenings` dla każdego pokoju; sterowanie czyta je tylko przy włączonym limicie albo opcji
  W9, część 3). Zawór trzymany otwarty ma `Opening.held`, a jego pokój `ZoneState.valve_held`.
  Każde urządzenie, które termostat podaje jako drogę wody (ta sama lista co wyżej: zawory
  `over_valve` albo regulowanego `over_climate`, przekaźniki `over_switch`), to jedno `Opening`
  (`core/valve_guard.py`): zawór z własnej encji, w procentach jej maksimum
  (`core.water_path.valve_reading`); przekaźnik z własnego stanu, z uwzględnieniem „odwrócony”, z
  chwilą ostatniej zmiany; `None`, gdy encji nie da się odczytać. Z `entry_infos` także zamknięta
  pozycja VT (`max_closing_degree`: zawór na poziomie 100 minus ta wartość lub niżej liczy się jako
  0), największe otwarcie każdego zaworu (`max_opening_degrees`, tylko do uwag w formularzu:
  tekst, którego nie da się odczytać, liczy się jako 100 i jest wymieniony), cykl i to, czy VT
  reguluje zawory. Urządzenia, które pokój ostatnio podał, zostają w `hass.data`, gdy VT nie ma
  dla niego termostatu, i są dalej czytane z własnego stanu; znikają, gdy pokój przestaje być
  pokojem wtyczki. Rodzic nad innymi termostatami jest pomijany, tak jak robi to `zone_loads`, więc
  żadne urządzenie nie liczy się dwa razy. `vt_delay_last_told` zachowuje ostatnie opóźnienie
  podane przez VT, gdy VT nie ma termostatu (`vt_activation_delay` nie podaje wtedy żadnego):
  korzysta z niego tylko czas otwierania limitu. Encje
  są własnymi urządzeniami użytkownika, czytanymi z Home Assistanta jak czujnik okna;
  `tests/test_vt_boundary.py` wymienia każdy odczyt.
- **Moduł funkcji (feature manager) zarejestrowany w VT** (`feature_manager.py`, przez
  `register_feature_manager` z `vtherm_api`) to kanał, którym VT przekazuje każdy termostat.
  Zachowuje to, co mówi mu VT — jego `refresh_state` i hak mocy `async_on_underlying_power`. Pytanie,
  które VT zadaje przed zapisem regulowanego zaworu (`async_before_valve_write`, VT 14), i jego
  późniejszy raport (`async_after_valve_command`) przekazuje do `valve_writer.py` (W9, część 3); bez
  odpowiedzi VT zapisuje jak zawsze. Nie publikuje niczego na termostatach VT: dane o wodzie, które pokazywał do I12.9, usunięto, bo nikt
  ich nie czytał (decyzja użytkownika z 2026-11-25). Jest rejestrowany dopiero po wczytaniu VT;
  termostat, który już działa, trafia do niego dopiero po następnym przeładowaniu VT, którego
  wtyczka nigdy sama nie wywołuje. Przy pierwszej instalacji, gdy VT działa, nie przychodzi żaden:
  zgłoszenie do naprawy „Przeładuj raz Versatile Thermostat” pojawia się, gdy VT jest wczytany,
  rejestr Home Assistanta zna encje klimatu VT, a w tym uruchomieniu żaden termostat nie został
  przekazany przez 60 sekund od rejestracji, gdy Home Assistant już działał (pierwsza instalacja),
  albo przez 15 minut od niej, gdy Home Assistant dopiero startował; znika, gdy tylko pierwszy
  zostanie przekazany, a jego przepływ naprawy (`repairs.ReloadVtFlow`) sprawdza ponownie. Ostatni
  krok konfiguracji mówi to samo tam, gdzie to potrzebne.
- **„Nie daje ciepła”** (`binary_sensor`, klucz `no_heat`; `core/boiler_call.py`): jeden sygnał
  dla całego domu, włączony, gdy pokój liczony przez VT woła o ciepło, a kocioł go nie daje
  (wyłączony, gdy żaden pokój nie woła, I13.1; pokój z zaworem regulowanym liczy się przez
  `core.demand.zone_calls`, jak przy wodzie, inne pokoje przez `zone_wants_heat`; oba wymagają
  udziału powyżej 0 od pokoju z zaworem regulowanym, który nie jest w trybie „auto”, czyli własnej
  reguły VT 14), z powodem — kocioł centralny VT nie wzywa ciepła, ciepła woda, usterka kotła,
  odcięcie zewnętrzne, limit otwartych zaworów (`valves_too_closed`, `small_rooms_wait`, `valves_not_known`),
  najkrótsza przerwa po grzaniu (`least_pause`) albo
  wtyczka nie może ręczyć za ciepło; wyłączony w czasie opóźnienia włączenia VT (I21.3), poza
  opóźnieniem, które następuje po własnym wstrzymaniu wtyczki: wtedy zostaje włączony
  (`NoHeat.gap`), także przez najwyżej 60 s „VT nie wzywa” między nimi. Wyliczany z decyzji sterowania w każdym
  kroku; niedostępny, gdy sterowanie jest wyłączone; trzyma ostatnią wartość, dopóki stoją tylko
  blokady startu, cokolwiek zdecyduje sterowanie, poza oddaniem kotła i usterką kotła (I12.16,
  F30). Użytkownik wybiera go w ustawieniu „heating unavailable” w SmartPI 1.0 albo używa w
  automatyzacji: wtyczka sama nie wstrzymuje nauki żadnej strefy (I12.9). Przy włączonym
  ustawieniu kotła `count_pauses` (W64; `Boiler.count_pauses`, wyłączone, gdy go brak) jest
  włączony z powodem `boiler_pause`, gdy kocioł sam robi przerwę, a jego pompa stoi
  (`core/boiler_pause.py`, niżej), w miejscu w `no_heat` po usterce kotła i ciepłej wodzie, a przed
  „wyłączony”; luka zostaje jedna: gdzie czujnik był włączony, zostaje włączony i zmienia się tylko
  powód. Nic w sterowaniu tego nie czyta i nic nie jest przez to zapisywane.

Szczegóły: [`docs/pl/specification/scope.md`, §2](../specification/scope.md#2-dlaczego-wtyczka) i
[§5](../specification/scope.md#5-sprzęt-obiegi-i-algorytmy-stref).

## 2. Struktura repozytorium

```text
custom_components/vtherm_smart_boiler/   integracja (strona HA)
├── core/                                 czysta logika, bez importów HA
├── transport/                            odczyt encji kotła i moduły zapisu
├── translations/                         en.json (źródło) i inne języki
└── frontend/                             zbudowane strona, karty, moduł panelu, licencje, teksty
frontend/                                 ich źródło (TypeScript, Lit, Vite)
tests/                                    testy: core/, integration/, sim/, tools/ i reszta
sim/                                      symulator fizyki i jego komponenty HA tylko do testów
tools/                                    import historii z recordera do analizy offline
devenv/                                   testowy HA (Docker compose) do scenariuszy odbiorczych
scripts/                                  skrypty pomocnicze
├── env.sh                                uruchamia polecenie z narzędziami i pamięcią podręczną w projekcie
├── deploy_test.sh                        wdraża najnowszy `qas` (albo gałąź wskazaną przez właściciela) z GitHuba, z dołączonymi VT i SmartPI, do testowego HA
├── bootstrap_node.sh                     wkłada Node.js do .tools/, by zbudować stronę
├── bootstrap_browser.sh                  wkłada bezgłowy Chromium do .tools/ dla zrzutów ekranu strony
├── bootstrap_dashboard.sh                wkłada wydany frontend VTherm Dashboard do .tools/
├── ci_select.py                          decyduje, co uruchamia przepływ testów
├── release.py                            sprawdza tag wydania i przygotowuje jego wydanie na GitHubie
└── vendor_pins.py                        ustawia na tej maszynie VT, SmartPI i vtherm_api na wydania przypięte w `qas`
.github/                                  ustawienia repozytorium na GitHubie
├── workflows/                            tests.yml, validate.yml, release.yml
├── actions/test-env/                     środowisko testowe, od którego startuje każde zadanie testów
├── rulesets/                             reguły gałęzi i tagów: qas, main, tagi wydań (JSON)
└── FUNDING.yml                           przycisk „Sponsor” na stronie repozytorium
docs/                                     dokumentacja, osobny katalog na każdy język
├── en/                                   angielski, wersja podstawowa
│   ├── specification/                    co wtyczka robi (zakres) i jej interfejsy
│   ├── user-guide/                       jak jej używać
│   ├── technical/                        jak jest zbudowana
│   ├── development/                      plan rozwoju; plany i przeglądy (historia)
│   └── testing/                          środowisko testowe i raporty z testów
├── pl/                                   polski: każdy aktualny dokument, ten sam układ
└── images/                               obrazy wspólne dla wszystkich języków
```

- `sim/custom_components/` zawiera `boiler_sim` (symulowany kocioł, pomieszczenia i pogodę),
  zastępczy `opentherm_gw` oraz `j4_faults` (wstrzykiwacz usterek: wywołuje awarie wtyczki,
  restarty i starsze magazyny w prawdziwym testowym Home Assistancie), wszystkie tylko do testów.
- `tools/import_history.py` zamienia kopię bazy recordera HA na historię rdzenia, żeby analizę
  monitora można było sprawdzić na zapisanych danych: sygnały kotła, pogodę i pomocnika
  przełączanego przez kocioł centralny VT — nigdy encje klimatu VT.
- Strona „Smart Boiler” i jej karty: `frontend/` to ich źródło, a zbudowane pliki leżą w
  `custom_components/vtherm_smart_boiler/frontend/`. To, jak są budowane i rejestrowane, jakimi
  zasadami strona rysuje i jakie polecenia czyta, jest w sekcji 3: [pliki i
  rejestracja](#strona-pliki-i-rejestracja), [zasady rysowania](#strona-zasady-rysowania) i
  [polecenia WebSocket](#strona-polecenia-websocket).
- **VTherm Dashboard**
  ([`plan-vd-vtherm-dashboard.md`](../../en/development/plans/plan-vd-vtherm-dashboard.md)): własny
  panel VT, w którym od VT 11.0.0 konfiguruje się VT, przyjmuje widżety, strony i ustawienia
  innych integracji. `dashboard.py` zgłasza wtyczkę na końcu konfiguracji wpisu przez
  `register_ui_plugin` z `vtherm_api` (od 0.11.0): pod jej domeną, z adresem modułu panelu na
  własnej ścieżce plików wtyczki i z wersjami panelu, dla których ją zbudowano, `>=0.3.0-0,<1.0`
  (linia 0.x od 0.3.0, razem z jej wersjami wstępnymi) — tylko gdy `vtherm_dashboard` jest wśród
  wczytanych komponentów Home Assistanta, API VT istnieje i ma tę metodę, a frontend Home
  Assistanta działa. Panel uruchomiony, gdy wpis działa, dostaje zgłoszenie, gdy się wczytuje
  (`EVENT_COMPONENT_LOADED`); wyładowanie wycofuje je z API, któremu je złożono
  (`unregister_ui_plugin`, jeśli API ją ma). Odmowa — ten sam identyfikator zgłoszony inaczej,
  `ValueError` — albo dowolny błąd API jest zapisywany w dzienniku raz na uruchomienie, nigdy nie
  jest zgłaszany dalej, a wpis działa dalej; bez panelu nic się nie dzieje i nic nie jest
  zapisywane. Panel jest tylko zależnością „po” (`after_dependencies`), nigdy wymaganą; wymaganiem
  zostaje `vtherm_api>=0.9.0`. Jego moduł (`frontend/src/dashboard.ts` →
  `vtherm-smart-boiler-dashboard.js`) zawiera SDK panelu (`@vtherm/dashboard-sdk`) i definicję
  wtyczki (`frontend/src/dashboard/`), ale nie Lit ani nic ze strony: importuje moduł strony pod
  adresem, z którego wczytują go karty, więc każdy element jest definiowany raz, potem wywołuje
  `registerUiPlugin` z SDK. Jego wkład: cztery widżety na Overview panelu (`global_widget`: alarmy
  i ostrzeżenia, Kocioł teraz z rysunkiem instalacji, krzywa grzewcza (karta krzywej ze strony,
  tylko do oglądania, pokazana tylko tam, gdzie jest czujnik wody z krzywej),
  ostatnie 24 h z modulacją palnika na dole,
  gdy wybrano sygnał modulacji, każdy pokazany, gdy któraś z encji
  wtyczki ma stan inny niż `unavailable`), zakładka „Smart Boiler” (`top_tab`) z widokami
  strony i ustawieniami jako jej stronami (`tab_page`; podzakładki Analiz są stronami pod
  tematycznymi nagłówkami menu), widżet na każdym termostacie VT
  (`thermostat_widget`) i ustawienia jako jedna pozycja w Configuration panelu (`general_config`).
  Każdy element jest własnym elementem strony (`dashboard-views.ts`, `dashboard-widgets.ts`,
  `dashboard-room.ts`, `settings-view.ts`), bez własnej karty; ich nazwy pochodzą z sekcji
  `dashboard` tekstów strony, po angielsku i po polsku. Dwa polecenia, tylko dla administratora,
  dają panelowi ustawienia wtyczki (`settings_ws.py`); okno opcji wtyczki zostaje jedynym źródłem
  ich pól, sprawdzeń i zapisu: `vtherm_smart_boiler/settings` czyta, dla każdej pozycji menu
  opcji, formularz, który ona otwiera — jego pola tak, jak Home Assistant zapisuje formularz okna,
  pokazane wartości, teksty opcji w żądanym języku — na żądanym poziomie szczegółowości, ze stanem
  każdej pozycji (`ok`; `missing`: brakujące od konfiguracji, zapisane w innej postaci albo tam,
  dokąd odsyła ostatnie sprawdzenie ustawień; `off`: tryb sterowania, gdy sterowanie jest
  wyłączone), każdy w oknie od razu zamykanym, więc nic nie jest zapisywane;
  `vtherm_smart_boiler/settings/save` prowadzi jedno okno opcji odpowiedziami panelu, pozycja po
  pozycji w kolejności menu, a potem własnym „Zapisz i zakończ” tego okna, z jego jednym
  przeładowaniem. Zatrzymuje się — nic nie zapisane, okno zamknięte — na pierwszym formularzu,
  który potrzebuje użytkownika: odmowie z jej błędami, formularzu albo polach jeszcze nie
  pokazanych, potwierdzeniu albo ostrzeżeniu, na które odpowiada tylko tak, jak użytkownik
  odpowiedział na ten właśnie formularz (jego token), nigdy za niego; zapis, który trafi na
  ustawienia zmienione w międzyczasie, kończy się tak jak każde okno opcji (I19.7). Bez wpisu
  wtyczki oba odpowiadają `not_configured`.
- **Asystenci AI (MCP)** ([`plan-m-mcp.md`](../../en/development/plans/plan-m-mcp.md)): `llm.py` to
  platforma narzędzi LLM Home Assistanta. Integracja `llm` Home Assistanta zbiera
  `async_get_tools(hass, llm_context, api_id)` ze wszystkich wczytanych integracji, leniwie, za
  każdym razem, gdy składa zestaw narzędzi AI — dla swojego serwera MCP (`mcp_server`) i dla
  agenta rozmowy z modelem językowym — więc manifest nie potrzebuje do tego zależności. Wtyczka
  odpowiada tylko dla zestawu Assist (`LLM_API_ASSIST`) i tylko wtedy, gdy jedna z jej własnych
  encji — włączona, z jej wpisu, znaleziona w rejestrze encji — jest udostępniona asystentowi
  wskazanemu w kontekście (`llm_context.assistant`), tak jak rozstrzyga to Home Assistant
  (`exposed_entities.async_should_expose`). Zwraca `LLMTools`: dziewięć narzędzi (`Tool`) o nazwach
  `vtherm_smart_boiler__…` (`boiler_status`, `alarms`, `journal`, `burner`, `analyses`, `heating_curve`,
  `rooms`, `hot_water`, `settings`), każde z ustawionym `integration` i oznaczone jako tylko do
  odczytu, idempotentne, nieniszczące i bez świata zewnętrznego, oraz krótki angielski tekst dla
  modelu: czym jest wtyczka i że jej narzędzia tylko czytają. Argumenty (`probatio`) przyjmuje
  dziennik: `hours`, od 1 do 168, domyślnie 24, i `limit`, od 1 do 200, domyślnie 50; ustawienia
  przyjmują `group`, jedną grupę odpowiedzi według jej kodu. `control` narzędzia stanu podaje, co
  wstrzymuje sterowanie, jak Stan sterowania (`blockers`, `latched_by`, każde z tekstami), a
  `cannot_be_judged` narzędzia alarmów — powód każdego alarmu, gdy jego encja go podaje (`reason`,
  `reason_text`). `control` narzędzia stanu podaje też, czy „Nie daje ciepła” jest włączony
  (`no_heat`, `no_heat_reason` z `no_heat_reason_text`) oraz `boiler_pauses` z
  `boiler_pauses_text`, każde puste, gdy nie da się tego ustalić. Narzędzie ustawień (I22.20) podaje
  obowiązujące ustawienia pogrupowane jak menu ustawień (`config_flow.SETTING_GROUPS`), każdą
  wartość z jednostką, wartością domyślną, tym, czy się od niej różni, i źródłem (`yours`,
  `default` albo `measured` dla wartości budynku), a w `worked_out` to, co wtyczka czyta albo
  wylicza, ze źródłem (progi i opóźnienie aktywacji VT, przytrzymanie „wyłącz” VT, stała czasowa
  temperatury zewnętrznej, wygięcie krzywej, nastawa bez odczytu temperatury zewnętrznej, pokoje
  pominięte przez kocioł centralny VT; źródłem stałej czasowej temperatury zewnętrznej jest od
  I28.2 `house_emitters`). Narzędzie dziennika podaje zmiany zapisu ustawień (I22.19). Od I28.5
  `control.mixing_circuits` narzędzia stanu podaje każdy obieg za zaworem mieszającym
  prowadzonym przez wtyczkę tak, jak Stan sterowania (`circuit`, `drive`, `target`,
  `mixed_water`, `command` z `command_unit` — jednostką temperatury Home Assistanta dla napędu A,
  `%` dla B —, `state`, `rule`, `safety_closed`, `valve_not_closing`), a `mixing_circuits` narzędzia
  krzywej — wodę każdego z nich (`follows`, `fixed_water`, `slope`, `shift`, `highest_water`,
  `water_now`, `excess`). Narzędzie analiz podaje liczby z zakładki Analizy: starty z ostatnich 28
  dni, ich średnie i średnie każdej godziny według reguł strony (`core/day_starts.py`, tak jak
  `frontend/src/analyses.ts`), i sygnaturę energetyczną z polecenia strony
  (`websocket_api.signature_in_use`), każdą linię przez jej dwa końce. Pod ostrzeżeniem o czujniku
  zewnętrznym VT narzędzie alarmów dodaje `outdoor`: `sensors`, `silent_since`, `rooms_cut` i, gdy
  takie są, `rooms_not_exposed`, liczbę. Odpowiedzi o obiegach mieszanych nazywają encję
  tylko wtedy, gdy jest udostępniona pytającemu asystentowi, inaczej „wskazana, nieudostępniona”;
  temat główny i węzeł MQTT nigdy wartością — dziennik mówi `redacted`, ustawienia tylko, czy są
  ustawione. Każde
  wywołanie znajduje działający wpis od nowa; odpowiada `ToolResult(data=…)` z tych samych funkcji,
  których używają polecenia strony — `alarms_view`, `journal_view`, `thermostat_view` i
  `hot_water_view` z `websocket_api.py`, `burner_metrics`, `verdict_attributes`,
  `curve_water_attributes` i `curve_water_now` z `sensor.py`, własnych funkcji czujników
  monitora (`BOILER_SENSORS`), sygnałów kotła tak, jak odczytał je koordynator, według ich
  limitów wieku — z tekstem każdego kodu w języku Home Assistanta (teksty encji i teksty strony
  czytane przez `panel.page_texts`) i temperaturami w jednostce Home Assistanta. Narzędzie pokoi
  czyta tylko te termostaty VT (`VThermLink.thermostats`), których klimat jest udostępniony
  asystentowi; dowody zdarzenia nazywają tylko te pokoje, a pozostałe liczą. Złe argumenty,
  wtyczka niedziałająca (`not_running`) albo błąd (zapisany w logu) dają `ToolResult(error=True)`,
  nigdy wyjątek. Wykrywanie możliwości: bez `homeassistant.components.llm`, `ToolAnnotations` lub
  `ToolResult`, bez sprawdzania udostępnienia albo bez skonfigurowanych encji udostępnionych Home
  Assistanta nie ma narzędzi i nie ma błędu.

## 3. Zadania komponentów

**Konfiguracja wpisu (`__init__.py`).** Czyta opcje wpisu do `EntryConfig`, buduje koordynator
i jednostkę sterowania, dołącza koordynator do modułu funkcji, a przy wyładowaniu najpierw
zatrzymuje jednostkę sterowania (oddaje ona kocioł), a koordynator na końcu. HA jest
importowany tylko wewnątrz funkcji.

Także w konfiguracji wpisu:

- `const.py` — stałe wspólne dla wszystkich modułów: domena, zdarzenia, które wtyczka wysyła
  (wezwanie kotła, koniec prośby o ciepłą wodę, blokada limitu otwartych zaworów,
  `vtherm_smart_boiler_valve_lock`) i klucze jej magazynów.
- `units.py` — zamienia odczyty na jednostki, których używa rdzeń (°C, bar, kW; W dla mocy
  elektrycznej kotła) i z powrotem na jednostkę temperatury Home Assistanta dla tego, co użytkownik
  widzi i wpisuje. Nie importuje niczego z Home Assistanta.
- `diagnostics.py` — pobieranie diagnostyki, z zaczernieniem: identyfikatory encji zamieniają się
  na stałe znaczniki, a identyfikatory bramki są ukryte; nazwy usług i wersje zostają czytelne.
  Wpis, którego konfiguracja się nie udała, nadal podaje swoje opcje, swój stan i stan sterowania
  odczytany z jego magazynu. Kończy się kluczem `read_failures` (`failed_reads.failures_told`), także
  gdy wpis nie działa.
- `failed_reads.py` i `core/failed_reads.py` (W68, `plan-w68-failed-reads.md`) — nieudane odczyty
  jednego przebiegu Home Assistanta: które miejsce zawiodło, z jakim rodzajem błędu, gdzie we
  wtyczce, ile razy oraz kiedy pierwszy i ostatni raz. `core/failed_reads.py` (`FailedReads`) liczy,
  bez importów z Home Assistanta: najwyżej 50 wierszy, miejsce poza nimi nadal liczy się jako
  zawodzące, a tekstu żadnego błędu nie zachowuje, bo może zawierać nazwę albo identyfikator encji.
  `failed_reads.py` trzyma jedną taką listę w `hass.data`, między przeładowaniami wtyczki, i daje
  `count_failed` (wołane tam, gdzie błąd jest łapany, dla miejsca z własną regułą logu),
  `read_failed` (liczy i zapisuje do logu z przebiegiem jako błąd za pierwszym razem od chwili, gdy
  odczyt tam się udał, potem do logu debugowania), `read_worked` i `failures_told`. Nic w nim nie
  rzuca wyjątku, a sterowanie niczego z niego nie czyta. **Reguła:** każdy błąd, który wtyczka łapie,
  nie spodziewając się go, i zapisuje do logu z przebiegiem, jest liczony tam, gdzie jest łapany;
  test czyta w tym celu kod. Nie liczy się zapis do urządzenia, który się nie udał (ma własny alarm),
  ani odpowiedź innego kształtu z innej wersji VT, czyli „nieznane”. Miejsca i ich kody to tabela
  planu ([miejsca](../../en/development/plans/plan-w68-failed-reads.md#the-places)). Lista trafia do
  użytkowników dwiema drogami: jako `read_failures` w pliku diagnostyki i jako klucz `incomplete` w
  każdej odpowiedzi narzędzi dla asystentów (`ReadTool`: kody miejsc, posortowane, które zawiodły,
  gdy powstawała odpowiedź; brak klucza, gdy nic nie zawiodło; narzędzie, które zawodzi całe, odpowiada
  błędem, jak dotąd). Narzędzie stanu podaje też `control_step` i `held_valves`, gdy ostatni krok
  sterowania albo jego śledzenie trzymanych zaworów zawiodło (`ReadTool.read_before`).
- `button.py` — przyciski: zerowanie korekty komfortu, zerowanie zmierzonej straty ciepła albo
  progu grzania z modelu budynku, cofnięcie każdego z tych dwóch wyzerowań
  (`restore_loss_coefficient`, `restore_heating_threshold`, niedostępne, gdy nie ma czego
  cofać) oraz „Ciepła woda teraz”, które składa prośbę o ciepłą wodę (działa na niej automatyka
  użytkownika; do kotła nic nie jest zapisywane). Dwa wyzerowania i dwa cofnięcia naciska tylko
  administrator albo automatyzacja, tak jak „Ciepła woda teraz” (`pressed_by`): każdy inny
  użytkownik zostaje odrzucony.

**Koordynator (`coordinator.py`, `SmartBoilerCoordinator`).** Śledzi wskazane encje, trzyma
historię kroczącą i wylicza to, co publikują encje. Szybka ścieżka działa przy zmianach stanu i
co 30 sekund (odczyty, sprawdzenie sygnałów, ciepła woda, bieżące alarmy); analiza
(`core/analysis.py`) działa co kilka minut na kopii historii, poza pętlą zdarzeń. Koordynator
zarządza też magazynami (zobacz [Stan trwały](#6-stan-trwały)).

Historia (`core/history.py`, `History`) ma trzy źródła. Sygnały kotła, pogoda, stan sterowania
wtyczki i pomocnik przełączany przez kocioł centralny VT przychodzą na żywo z ich stanów, a po
starcie z kopii historii i z rejestratora: ostatnie 8 dni (`HISTORY_DAYS`) — kopia, potem
rejestrator tylko od jej zapisu, albo cały rejestrator, gdy kopii nie da się użyć (zobacz
[Cykl życia](#5-cykl-życia)) — i starsze dni, do roku wstecz, tylko do budowy podsumowań dni.
Rejestrator jest czytany po jednej encji, bez atrybutów poza pogodą, a liczba sygnału jest
zapisywana dopiero powyżej progu (`core.signals.HISTORY_BAND`, I14.19). Zapisany stan jest
czytany w jednostce, którą jego encja podawała w tamtej chwili, tak jak wtyczka widziała to w
stanach na żywo (`core.history.UnitsSeen`, trzymane w głównym magazynie; I17.2, F29: Home
Assistant przełączony na jednostki amerykańskie i z powrotem): sprzed pierwszej zobaczonej —
pierwsza zobaczona; gdy jednostka zmieniła się, kiedy wtyczka nie działała — nieznany od ostatniej
chwili, gdy widziała starą, do swojego startu. Dzień jest czytany ponownie tylko bez podsumowania albo w
ciągu `RESUMMARISE_DAYS` po zmianie ustawień. Miejsce, gdzie kończą się dane rejestratora, jest
zapamiętane razem z kluczem ustawień, przy którym je znaleziono, więc o dni sprzed niego wtyczka
już nie pyta. Encje przepływu i potrzeby obiegów są śledzone, ale nie czytane z rejestratora:
sterowanie i alarmy czytają je na żywo, a historia nic z nich nie trzyma. Pokoje pochodzą z własnych odczytów wtyczki przez `vtherm_api`, przy każdym
odświeżeniu (30 s) i każdym kroku sterowania (10 s), tylko zmiany (`ZoneSeries.record`), a po
starcie z magazynu pokoi — nigdy z zapisów encji klimatu VT w rejestratorze (I12.7b). „Czy kocioł
był wezwany do grzania” (`History.zone_demand`, `zone_calling`) to stan pomocnika wszędzie, gdzie
jest znany — własna decyzja VT, z jego progami — a pokoje tylko tam, gdzie nie jest, albo gdy
pomocnik nie jest ustawiony (samo monitorowanie); obieg sterowany inną automatyką, który prosi
przez swoją encję żądania (`History.circuits_asking`, encja użytkownika, z rejestratora i na
bieżąco), liczy się jako wezwanie bez względu na VT (I12.18).
Odróżnia palenia na grzanie od ciepłej wody
(każde podsumowanie dnia, diagnoza, dopasowanie budynku), przerwy, które może ocenić dryf
histerezy — i to, czy palenia kończą się z wezwaniem, gdy dryf nie dotyczy (`burns_follow_call`,
I31.10) —, krótkie palenia liczone przez niestabilny zapłon i palenia brane przez dowody
najniższej temperatury wody. Własne szczegóły pokoi — średnia nastawa w raporcie, otwarcia
zaworów w tych dowodach — pochodzą tylko z magazynu pokoi, więc zaczynają się od instalacji.

Także w tym, co czyta koordynator:

- `core/series.py` — szeregi czasowe schodkowe, w które zamienia się każde źródło: próbki czasu i
  wartości, każda wartość trwa do następnej, `None` oznacza nieznaną.
- `core/signals.py` — sygnały kotła, które użytkownik przypisuje do encji, każdy ze swoim
  rodzajem, wiarygodnym zakresem i aktualnością.
- `core/readings.py` — bieżące wartości sygnałów kotła, stref VT i pogody, każda z chwilą, kiedy jej
  źródło ostatnio ją podało.
- `core/signal_check.py` — sprawdzenie sygnałów: które są przypisane, obecne i aktualne, co to
  umożliwia i czy zewnętrzny czujnik kotła zgadza się z encją pogody.
- `core/freshness.py` — automatyczne limity aktualności: źródło dostaje limit dopiero, gdy
  dostatecznie często powtórzyło niezmienioną wartość, a limit wynika z mediany odstępów między
  tymi powtórzeniami.
- `core/zones.py` — które strefy VT się liczą, gdy wtyczka jakąś wybiera: te, które biorą udział w
  ogrzewaniu i mają ważne odczyty; pokój, którego temperaturze się nie ufa, nie jest wybierany.
- `transport/mqtt_reports.py` — tylko do odczytu: nasłuchuje własnych tematów MQTT interfejsu kotła
  i bierze chwilę ostatniej wiadomości z wartością sygnału za jego czas raportu, dla sygnałów,
  których encja jest encją MQTT.
- `vtherm_attributes.py` — to, co termostaty VT mówią wtyczce: odczyty na żywo idą przez termostat,
  który VT podaje menedżerowi funkcji (`live_zone`); historia pokoi jest we własnym magazynie
  wtyczki, bez niczego z encji klimatu VT.

**Monitor i analiza (`core/monitor.py`, `core/analysis.py`, `core/diagnosis.py`).** Od historii
do cykli pracy palnika, metryk, ostrzeżeń o trendach, raportu i diagnozy kotła — w porządku,
warto się przyjrzeć albo za mało danych, zawsze z powodami i liczbami, których potrzebują ich
teksty; obok nich najniższa i najwyższa moc kotła wobec obciążenia projektowego domu
(`Sizing`, atrybut `sizing` czujnika diagnozy). Diagnoza zastąpiła werdykt sterowania w I15.3:
zachowuje czujnik werdyktu (klucz `verdict`, jego unikalny identyfikator i historię), nie mówi
nic o sterowaniu i nie czyta jej żaden kod sterowania; obejmuje każdy dzień, ze sterowaniem i
bez, i liczy dni pod sterowaniem (`days_under_control`); strona opisuje każdy powód słowami
(`frontend/src/status.ts`, `reasonSentence`). `core/alarms.py` zawiera alarmy monitora,
z histerezą, żeby nie migotały. `core/vt_safety.py` (W21) to czysta reguła alarmu `outdoor_silent`,
„VT nie dostaje nic nowego z czujnika zewnętrznego” (ostrzeżenie; atrybuty `sensors`,
`silent_since`, `rooms_held`): dla każdego pokoju, według zegara zewnętrznego VT, pokój jest
ograniczony albo zaraz będzie ograniczony z powodu ciszy czujnika zewnętrznego. Udziały są własne
wtyczki: połowa opóźnienia bezpieczeństwa dla wczesnego przypadku, 1,5 raza, gdy czujnik nadal się
odczytuje. Gdy zegara żadnego pokoju nie da się odczytać albo sprawdzenie się nie uda, alarm jest
zachowany, potem nieznany, nigdy wyłączony. `core/building.py` dopasowuje straty ciepła domu do
zapisanych dni: dniami grzania są dni poniżej punktu zmiany, który pokazują same dni, gdy po
obu stronach progu w użyciu leży co najmniej tydzień dni, a inaczej dni poniżej tego progu;
straty niosą swój zakres 95 % (`range_share`, zapisywany ze zmierzoną wartością w głównym
magazynie), z błędu nachylenia poszerzonego o autokorelację reszt z dnia na dzień
(`core/regression.py`: efektywna liczba dni, rozkład t Studenta), trzymany między ±15 % a
±100 %; powyżej ±50 % straty są pokazywane, ale nieużywane. Dopasowanie jest sprawdzane na
`sim/house_days.py`, domu liczonym dzień po dniu ze znanymi stratami i powiązanymi błędami
(`tests/sim/test_building_range.py`).

**Wstępne wartości budynku.** `early_building` (`core/building.py`), czysta funkcja, daje
stratom ciepła i progowi grzania pierwszą wartość od trzeciego dnia grzania, gdy dopasowanie się
jeszcze nie liczy. Próbuje każdego progu od 5 do 22 °C (co 0,25 K), każdego ze stratą, która
przez niego najlepiej pasuje do dni, i waży każdy tym, jak jest prawdopodobny z góry (krzywa
normalna wokół 15 °C z 2,5 K albo z 2 K wokół progu, który się liczy), i tym, jak dobrze pasują
do niego dni. Rozrzut ciepła dnia zaczyna jako 4 wyobrażone dni po 15 % i ustępuje prawdziwym;
dni następujące po sobie liczą się mniej (korelacja 0,5, dopóki 10 dni nie pozwoli jej ocenić,
potem zmierzona, od 0,3 do 0,8). Wartość to środek tego, co zostało, zakres to jego część
2,5–97,5 %, nigdy węższy niż ±15 %; przy mniej niż 3 dniach albo przy zakresie strat ±100 % lub
szerszym nie ma żadnej. Reguła dopasowania, że nigdy nie przechodzi ono przez próg tylko
przyjęty, zostaje dla wartości, która się liczy; tu ten błąd jest w zakresie. Wartości wstępne
wędrują osobno (`Analysis.early`, `MonitorData.early`), nigdy w `ParameterSet`, więc nic, co
prosi o parametr, nie może ich dostać: czytają je tylko koordynator, czujniki i narzędzie
asystentów. Sterowanie nie czyta żadnej wartości budynku, a wstępna niczego nie rozstrzyga też w
monitorze (diagnoza, stopniodni, szacunek z mocy i podpowiedź odcięcia zewnętrznego proszą o
wartość, która się liczy). Nie są zapisywane; pierwsza analiza po starcie liczy je z
przechowanych dni. `async_reset_measured` trzyma obok `fit_since` moment wcześniejszego
wyzerowania (`fit_undo` w magazynie, najwyżej rok); `async_restore_measured` go przywraca i
uruchamia analizę. Zapis, którego moment nie jest własnym momentem `fit_since`, jest ignorowany,
a wcześniejsza wersja porzuca go przy następnym zapisie. Dziennik ma rodzaje `building_reset` i
`building_restored`, z identyfikatorem użytkownika (brak dla automatyzacji); polecenie strony
podaje imię użytkownika tylko administratorowi, a narzędzia asystentów i plik diagnostyczny nie
dostają żadnego identyfikatora.

Oprócz wartości wstępnych każde podsumowanie dnia trzyma
też swoje palenia krótsze niż 3 minuty (`very_short_burns`), gaz paleń ciepłej wody (`dhw_gas`) i medianę swoich próbek
histerezy (`hysteresis_median`, od 5 przerw), czas paleń na c.o. przy pełnej mocy kotła
(`full_rate_s`, z modulacji i obu mocy) i całkę temperatury powrotu po czasie, na którym opiera
się udział kondensacji (`return_degree_s`); dni zapisane wcześniej ich nie mają i nadal się
wczytują. Diagnoza (`diagnosis_over_days`) ocenia z nich paliwo tracone na startach
(`CycleStats.start_loss`, model EST/GASTEC), pokazuje średni powrót obok udziału kondensacji,
bierze udział obciążenia z temperatur zewnętrznych wszystkich zachowanych dni i jest wstępna przy
mniej niż 21 dniach z ogrzewaniem w swoim oknie (`FIRM_HEATING_DAYS`). Każdy dzień trzyma też
swoje grzanie w pasmach temperatury zewnętrznej co 5 K (`bands`, `BandFigures` z
`core/season.py`); gdy mają je wszystkie dni okna, diagnoza waży każde pasmo do sezonu odniesienia
(`reference_weights`: przeciętny sezon Ecodesign albo własny rok domu, gdy zachowane dni sięgają
52 tygodni wstecz; `weigh`, `banded_load_share`) i jest wstępna poniżej 60 % widzianego sezonu
(`FIRM_SEASON_SEEN`). Wynik mówi, którą metodą oceniono starty (`starts_method`: `season`, gdy
każdy dzień okna zachował swoje pasma, inaczej `plain`) i dlaczego jest wstępny
(`provisional_cause`: `too_few_days`, `days_without_bands` albo `season_not_seen`, pierwsza, która
pasuje); średni powrót i starty według wyzwalacza podają dni, które obejmują (`mean_return_days`,
`triggers_days`); trzyma też koniec każdego zachowanego dnia, więc dni odczytane sprzed początku
monitorowania są rozpoznane (`days_read_back`) (I22.10, I22.12, I22.14). Udział obciążenia liczy
tylko część stopnia po każdej stronie progu grzania i punktu przejścia (I22.11); palenie
przechodzące przez północ liczy się w pasmach następnego dnia za swoją część w nim (I22.13);
mediana parzystej liczby paleń to średnia z dwóch środkowych. Restart interfejsu kotła
(`core/interface_restart.py`, I22.19) pokazuje wskaźnik restartu sterowania, według własnej
reguły sterowania (zmiany w ciągu 10 minut to jeden restart); trafia do dziennika z liczbą sekund
do chwili, gdy sterowanie znów wysłało polecenia, a płomień zgaszony od 5 minut przed do 1 minuty
po nim to w przerwach przerwa tego restartu (`core/breaks.py`), a start po niej to w startach
według wyzwalacza start po restarcie (`core/starts.py`), chyba że wezwanie VT przyszło po tej
przerwie. Jego chwile są trzymane razem z przestojami wtyczki, najwyżej 200. Sterowanie nie
wysyła z jego powodu niczego. Własne liczenie, dla użytkownika, stoi obok dziennikowego (W29,
`RestartCount` w tym samym module): każda zmiana, która pokazuje restart, jest brana pod uwagę, a
liczy się raz, gdy od ostatniego policzonego minęło 10 minut lub więcej, podczas gdy cisza
dziennika przesuwa się z każdą zmianą. Policzone chwile są trzymane 8 dni, najwyżej 200, razem z
ostatnią zmianą i z tym, od kiedy wskaźnik jest śledzony; inny wskaźnik zaczyna liczenie od nowa,
nowa nazwa tego samego je zachowuje. `gateway_health.py` składa grupę raz, w postaci własnych
danych kotła (stan, odczyty, fakty, listy, uwagi), dla karty strony, polecenia
`vtherm_smart_boiler/gateway`, narzędzia stanu dla asystentów i diagnostyki (klucz
`gateway_health`). Błąd w liczeniu przechodzi przez `failed_reads` (niżej): jest liczony, trafia z
zapisem przebiegu do logu raz na serię błędów i nie zmienia sterowania, dziennika ani przerw.
Tylko informacja: bez alarmu i bez limitu. Obok stoi grupa własnych liczników
zapłonu kotła (`ignition_view` w tym samym module, klucz `ignition_health`): stan i wartość każdego
wskazanego licznika oraz jego wzrosty z 24 godzin i 7 dni, liczone tak, jak liczy je alarm
„niestabilny zapłon” (`core/alarms.py`, `counter_rises`). Restart bramki nie jest tam wzrostem:
wartość sprzed okna jest w nim znana, więc licznik, który wraca po chwili 0, dodaje tylko to, co leży
powyżej niej. Nie jest nim też pierwsza wartość z dopiero dodanej bramki, gdy 0 przed nią to
wszystko, co wiadomo, i trwało krócej niż godzinę (`OPENING_ZERO_S`). Jednego przypadku nie da się
odróżnić: licznik wyzerowany w kotle, który potem jednym odczytem skacze do dawnej wartości, nic nie
dodaje. Dopóki po starcie nie wczytano historii z rejestratora, wzrosty są `null`. `core/dhw_check.py`
dopasowuje gaz ciepłej wody z zapisanych dni do ich średniej temperatury zewnętrznej i zgłasza
informacyjne `dhw_split_suspect`, gdy nachylenie jest wyraźne (28 dni, rozrzut 8 K, co najmniej
3 poszerzone błędy standardowe i 3 % średniej na K).
`core/plausibility.py` (I19.11) ocenia ostatnią dobę analizy pod kątem dwóch ostrzeżeń, bez
zmiany sterowania: `flow_return_swapped` — w paleniach grzewczych tej doby, po ich pierwszych
10 min i nie podczas ciepłej wody ani 2 min po niej, powrót o ponad 5 K wyższy od zasilania (dwa
czujniki kotła po ±2 °C) przez ponad 1 h, bez zasilania o ponad 5 K wyższego od powrotu w tym
czasie; zostaje, dopóki takie się nie pojawi — oraz `outdoor_sensor_indoor` (`_weather`) — czujnik
zewnętrzny w granicach 3 K od średniej pokoi i nie niżej niż 15,5 °C przez 95 % doby znanej
w 90 %, gdy dom prosił o ciepło 6 h, albo, przy encji pogody znanej równie długo, jej średnia
o ponad 6 K inna; zostaje, gdy doba nie pozwala ocenić (bez prośby o ciepło).
Ostrzeżenie o histerezie daje ta kontrola, która ostrzega (`either_drift`): ostatni dzień wobec
dni 4–8 wcześniej albo mediany dzienne z ostatniego tygodnia wobec tych z dni 21–42 wcześniej
(`slow_hysteresis_drift`); jego atrybut `basis` mówi, która.

Także w monitorze:

- `core/cycles.py` — cykle palnika: palenia i przerwy z sygnału płomienia oraz to, czy palenie
  grzało ciepłą wodę — z jej własnego sygnału, gdy jest przypisany, inaczej z sygnału c.o., a
  inaczej wnioskowane, z oceną pewności.
- `core/metrics.py` — metryki kotła: starty, czasy palenia, kondensacja, stopniodni i gaz, każda z
  danymi, na których się opiera, więc luka nigdy nie jest brana za spokojny kocioł.
- `core/report.py` — wyjaśnia zmianę: dlaczego jeden okres zużył więcej lub mniej niż poprzedni,
  z podziałem na pogodę, ciepłą wodę, ustawienia i resztę; części sumują się do zmiany.
- `core/long_run.py` — informacja i ostrzeżenie o długim paleniu, które nie dociera do pokoi; nigdy
  sterowanie.
- `core/lowest_water.py` — to, co monitor pokazuje o najniższej temperaturze wody i o termostacie
  ściennym na bramce: dowody i podpowiedź; niczego nie zmienia w ustawieniach ani nie zapisuje.
  Dowody liczy się według przedziałów wody (`core/water_bands.py`): każde pełne palenie na
  ogrzewanie trafia do przedziału 2 K (od 10 do 90 °C) swojej nastawy na początku, a każdy dzień
  trzyma na przedział liczbę paleń policzonych (długich, krótkich i nierozstrzygniętych razem),
  krótkich i nierozstrzygniętych (`DaySummary.water_bands`, z numerem reguły liczenia), w dwóch
  listach: palenia krzywej głównej i palenia godzin, gdy kocioł trzymało inne urządzenie.
  Palenie trwające 10 minut lub dłużej jest długie, krótsze jest krótkie tylko przy spełnieniu
  wszystkich warunków, a każde inne oceniane jest nierozstrzygnięte. Każdy przedział ma udział
  najmniejszy (krótkie / wszystkie) i największy ((krótkie + nierozstrzygnięte) / wszystkie).
  Ocena bierze ostatnie 28 dni, a do 180, gdy wodę ustawia wtyczka, a przedziałowi brakuje 20
  paleń: najzimniejszy przedział z 20 paleniami, z największym udziałem najwyżej połową, jest
  dość dobry. Po zmianie ustawienia najniższej wody liczą się tylko dni rozpoczęte od zmiany
  (`SuggestionContext.lowest_since`), w każdym przedziale. Najmniejszy udział ponad połową przy
  cieplejszym przedziale, który jest dość dobry, daje jeden krok 2 K (nigdy powyżej 50 °C, nigdy
  bliżej niż 2 K poniżej najniższego ograniczenia); każdy przedział w większości krótki daje
  `short_everywhere`; każdy inny przypadek daje `undecided`, bez wartości, i usuwa
  pokazane wcześniej zgłoszenie naprawy. Klucz ustawień się nie zmienia (nowy zabrałby przechowane dni stratom ciepła);
  przedziały, które nie mogą być prawdziwe, są czytane jako brak, a dzień zostaje; dni
  zapisane bez obecnej reguły liczy się na nowo z 8-dniowej historii, gdzie sięga.
  Szacunek z mocy to własna woda krzywej przy temperaturze zewnętrznej, przy
  której dom potrzebuje najniższej mocy kotła (`curve.flow(model.outdoor_at_load(najniższa
  moc))`, własny model diagnozy, więc obie wartości budynku muszą się liczyć); zakłada, że krzywa
  po prostu utrzymuje ciepło w pokojach przy otwartych zaworach, więc nigdy nie jest podpowiedzią.
- `core/heat.py` — czy ciepło kotła dociera teraz do grzejników strefy; pokazywane w diagnostyce.
- `core/heat_sign.py` — alarm informacyjny „brak oznak, że kocioł grzeje”: grzanie jest zlecone,
  gdy strefa woła, a płomień jest znany jako wyłączony (albo przepływ nie rośnie) przez ustalony
  czas; nigdy oddanie sterowania.
- `core/boiler_pause.py` — przerwa, którą kocioł robi sam (W64), czysta logika: krok bierze, czy
  sterowanie grzeje, płomień, pompę i ciepłą wodę (każde znane albo nie) i daje nowy stan — czy
  przerwa trwa, czy trwa już przez `PAUSE_WAIT_S` (60 s) i czy sygnałowi pompy się wierzy.
  Wiarę zyskuje pompa widziana włączona przez `OVERRUN_PROOF_S` (30 s) przy płomieniu znanym jako
  wyłączony po spalaniu na ogrzewanie; traci ją, gdy w takim spalaniu pokazuje „wyłączona” przez
  `BELIEF_LOST_S` (60 s); nie jest oceniana w czasie ciepłej wody, przez `DRAW_QUIET_S` po niej i
  dopóki sygnał nie był raz widziany jako wyłączony. Zegar cofnięty liczy od nowa. Tylko w pamięci.
  `boiler_call.no_heat` bierze wynik (`pause`, `pause_waited`); `ControlStatus.boiler_pauses`
  (`waiting_for_pump`, `counted`, `None` przy wyłączonym ustawieniu albo sterowaniu) jest atrybutem
  czujnika. Nic w sterowaniu tego nie czyta.

**Jednostka sterowania (`control.py`, `ControlUnit`).** Strona HA sterowania: krok sterowania co
kilka sekund, jego zapisy przez moduł zapisu, oddanie kotła przy każdym wyjściu (poza zapisem
ustawień, który trzyma kocioł, niżej) i stan pokazywany przez encje — w tym „Nie daje ciepła”.
Zamienia zdarzenia zabezpieczeń i awarie na alarmy. Moduł zapisu istnieje tylko wtedy, gdy sterowanie jest włączone. Błąd wewnętrzny
oddaje kocioł i blokuje sterowanie zatrzaskiem.

**Krok sterowania (`core/loop.py`, `loop_step`).** Jeden krok: od decyzji sterownika, przez
zabezpieczenia zapisu, do tego, co zostaje zapisane teraz. Ten sam krok napędza symulator i HA.
Przekaźnik ma własny krok (`core/relay.py`).

**Sterownik (`core/controller.py`, `decide`).** Maszyna stanów, która zamienia to, co wtyczka
wie, na polecenie dla kotła, w stałej kolejności pierwszeństwa: sterowanie wyłączone; zatrzask
albo alarm ustawiony na oddanie kotła; brakujący warunek wstępny (blokada); utracona albo
nieświeża łączność z kotłem; usterka samego kotła; obieg prowadzony przez inną automatykę, który przechodzi przez limit otwartych
zaworów; limit otwartych zaworów (niżej); odcięcie zewnętrzne (niżej); w pozostałych
przypadkach włączenie lub wyłączenie grzania z decyzji VT (pomocnik), a temperatura wody z krzywej
(`core/curve.py`), limitów i rampy. „Wyłącz” VT jest wykonywane, gdy trwa przez czas
przytrzymania, a grzanie trwa przez odliczanie opóźnienia włączenia VT (I23); oba przytrzymania
tylko wtedy, gdy płynie ciepło — płomień pali się bez ciepłej wody —, według czasu, gdy płomień
nie jest znany, więc na przekaźniku przytrzymanie może znów zapalić palnik (I26.1). Długość
przytrzymania pochodzi z danych instalacji (I26.2): czysta funkcja na historii, którą monitor
trzyma dla pomocnika VT, płomienia i ciepłej wody — domyślnie 120 s (opóźnienie VT nieznane albo
mniej niż 20 próbek), inaczej z tego, jak szybko pokoje znów wołały po „wyłącz” VT w ostatnich 7
dniach, 30–180 s; albo, gdy pokoje rzadko wołają znów w tym czasie, wcale bez przytrzymania, gdy VT
ma opóźnienie włączenia, i 30 s, gdy go nie ma —, wyliczana przy starcie i raz na dobę, zmienia
się najwyżej o 30 s na dobę; jednostka sterowania przekazuje obowiązującą długość sterownikowi.
Stan sterowania ją pokazuje (`vt_off_hold_s`, `vt_off_hold_source`), diagnostyka — jej próbki,
powroty i ich udział. Każde przytrzymanie daje grzaniu własny powód (`_want_heat`):
`activation_delay_held` przez opóźnienie włączenia VT, `vt_off_held`, gdy „wyłącz” VT jest
przytrzymywane; `demand` to zwykłe wezwanie VT — pomocnik VT włączony i żaden powód przed nim w
kolejności (usterka kotła, limit otwartych zaworów, odcięcie zewnętrzne i inne idą pierwsze). Oba przytrzymania nigdy nie
występują razem. Powód nazywa przytrzymanie; nie decyduje o poleceniu (grzanie włączone lub
wyłączone, wartość zadana), które jest takie samo, jaki by powód nie stał.
**Czyją wodę daje kocioł (`core/water.py`, W32).** W domu, w którym ktoś ma wodę inną niż
krzywa główna — obok zaworu mieszającego prowadzonego przez wtyczkę albo obieg, lub jego pokoje z
podłogówką, z własną wodą — reguły wyboru wody to czyste funkcje w `core/water.py`. Pokoje, które
dzielą jedną wodę, tworzą `WaterGroup`: jej wybór (`WaterChoice`: krzywa główna, własna krzywa,
stała temperatura), jej mieszacz (`Mixer`) i jej zapas. Każdy krok wykonuje po kolei:

- `water_callers` — które pokoje wzywają (pokój, o którym VT nic nie podaje, nigdy nie wzywa);
- `follow` — trzymanie każdej grupy (`WaterState`, `hold_s`: `HOLD_S` 15 min albo `HOLD_CYCLES`
  (1) cykl VT jej najwolniejszego pokoju, gdy to dłużej) — grupa liczy się jako grzejąca, gdy
  wzywa i przez trzymanie po tym;
- `group_water` i `excess_now` — woda grupy (krzywej głównej, jej własnej krzywej od efektywnej
  temperatury zewnętrznej domu albo jej stała wartość) plus jej zapas przed mieszaczem;
- `choose` (`WaterDecision`, `GroupNeed`) — najwyższa woda spośród grup, które grzeją, jest
  prośbą; gdy nie grzeje żadna, woda czeka na krzywej głównej albo na najwyższej własnej wodzie
  plus zapas, gdy żadna grupa nie bierze krzywej głównej (`ControlState.water_basis`: `calling`,
  `held`, `nobody`); prośba jest dolną granicą (`limit_flow`), a korekta ani nie rośnie, ani nie
  obcina, gdy roszczą tylko grupy z własną wodą (powód `mixing_only`);
- `direct_cap` — najniższa z najwyższych wód grup bez mieszacza ogranicza wodę kotła dla całego
  domu, obniżana od razu, bez rampy, jak każda granica instalacji, i znów do maksimum obiegu
  mieszanego, którego zawór się nie zamyka (`ControlInputs.mixing_capped`);
- `started` — nowy start grzania po przerwie wysyła własną wodę wzywającej grupy bez rampy.

`GroupNeed` mówi też, czy trzymanie grupy trwa, z zaworem zamkniętym dla bezpieczeństwa albo bez.
Potem `_heating_decision` w `core/controller.py` ustala nastawę, w tej kolejności:

- **Wzrost.** `ControlState` pamięta, tylko w pamięci, potrzebę każdej grupy, która woła albo jest
  trzymana, przy każdym kroku, który zleca nastawę. Grupa, która woła i nie jest zapamiętana, jest
  nowa: nastawa zaczyna krok od wyższej z ostatniej nastawy i wartości 2 K poniżej jej potrzeby
  (z zapasem; od celu, gdy ten jest niższy), a resztę robi rampa. Nigdy w dół; każdy limit jest
  najpierw w celu. Obieg innej automatyki z encją potrzeby jest zapamiętywany dopiero, gdy encja
  podała liczbę od chwili, gdy obieg zaczął prosić. Obok innego obiegu za zaworem mieszającym,
  który prowadzi wtyczka, czy woła, czy nie (po trzymaniu jego zawór może być jeszcze otwarty),
  dołączająca grupa idzie od razu w górę tylko wtedy, gdy każdy taki zawór może nadążyć, a
  zmierzona woda kotła zostawia mu coś do zrobienia (`_step_up`, W58, niżej); inaczej rośnie w
  tempie rampy. Tak samo
  zawór, który otwiera się znów po zamknięciu dla bezpieczeństwa, obok innego roszczenia. Usterka,
  oddanie, zapis ustawień i nowa sesja zapominają każdą grupę. `core/guards.py` pozwala, by
  ostatnia wartość kroku różniła się od dokładnej o 0,05 K (`EXACT_K`), więc własny limit kotła
  nie jest brany za innego sterownika.
- **Spadek.** Gdy ustawiono `fall_k_per_min` (`ControlConfig`, czytane tylko tam, gdzie
  `water_fall_applies` w `control_config.py` mówi, że grupa obok głównej krzywej ma własną wodę;
  inaczej `None`), spadek zaczyna się w kroku, w którym zapamiętana grupa już nie woła i nie jest
  trzymana, jej ostatnia potrzeba była powyżej celu, a nastawa jest powyżej celu. Idzie w tym
  tempie do celu chwili i kończy się, gdy cel jest osiągnięty albo nie jest już poniżej nastawy,
  na początku przerwy, przy limicie działającym od razu, przy usterce, oddaniu albo nowej sesji.
  Każdy inny spadek idzie w tempie rampy, tak jak ostatnie 2 K wzrostu.

„Zatrzymane”, usterka kotła, odcięcie zewnętrzne, limit otwartych zaworów, gdy trzyma pokoje
za bardzo zamknięte albo zablokowane, wyłączone sterowanie i oddanie wstawiają nowe
`WaterState()`: każde trzymanie się kończy. Decyzja niesie każdy obieg mieszany
(`ControlDecision.mixing`) do napędów. `core/water_source.py` mówi użytkownikowi, czyją wodę daje
kocioł (`WaterBasis`, `MAIN_GROUP`, `DEVICE_WATER`, `HouseWaters` dla historii); niczego nie
rozstrzyga.

Także w sterowaniu:

- `core/critical_zone.py` — strefa krytyczna obiegu: strefa, której własny regulator pracuje
  najmocniej. Ta, która jest w pełni otwarta i nadal za zimna, jest nasycona. Pokój z otwartym
  oknem albo nadal się nagrzewający po jego zamknięciu nie jest ani jedną, ani drugą.
- `core/comfort_rules.py` — reguły korekty komfortu: rośnie tylko, gdy starty kotła nie rosną, i
  nie przy skrajnej pogodzie.
- `core/off_hold.py` — jak długo sterowanie trzyma „off” VT: wyliczone z własnej historii
  instalacji, kiedy kocioł centralny VT spada i znowu woła, z wartością domyślną przy zbyt małej
  liczbie próbek.
- `core/reload_carry.py` — zapis ustawień bez oddania sterowania tam, gdzie urządzenie kotła samo
  puszcza zadaną wtyczki w znanym czasie: przeładowanie może wtedy przenieść sterowanie, a moduł
  nazywa powód odmowy ([Cykl życia](#5-cykl-życia)).

**Zapotrzebowanie (`core/demand.py`, `boiler_demand`).** Decyzja VT — pomocnik włączony,
wyłączony albo nieznany — i policzone pokoje: ile woła (do pokazania), które są nieznane i czy
cokolwiek w ogóle może prosić (decyzja 3). Pokój woła, gdy VT mówi, że jedno z jego urządzeń
działa; gdy VT nie podaje stanu urządzenia, według zasady VT — zawór choć trochę otwarty, inaczej
cykl pracy powyżej 0.

**Obiegi sterowane przez inną automatykę (`core/circuit_requests.py`, `circuits_asking`).**
Obieg, którego mieszaczem albo pompą steruje coś innego, prosi o ciepło przez własną encję albo
przez swoje strefy; encja, której nie da się odczytać, o nic nie prosi i jest wskazana. Gdy obieg
prosi, jego potrzeba — najpierw odczyt encji, inaczej wpisana wartość — jest dolną granicą wody,
bez żadnego dodatku (`core/limits.py`, `limit_flow`). Stały zawór żadnej granicy nie wyznacza:
kocioł idzie po krzywej, a zawór stoi otwarty, gdy woda jest na poziomie nastawy lub niżej.
Encja prośby włączona bez przerwy dłużej niż 24 h (`core/stuck_request.py`, `STUCK_REQUEST_S`;
czas nieznany nie jest przerwą, wyłączenie ją kończy, początek z historii) daje ostrzeżenie
z obiegiem i encją (`circuit_request_stuck`), aż encja raz pokaże wyłączenie; sterowanie się nie
zmienia.

**Zawory mieszające prowadzone przez wtyczkę (`core/mixing.py`, `mixing_drive.py`; I28).** Obieg
rodzaju `mixing_valve` (`CircuitControl.MIXING_VALVE`) ma własną wodę (`MixingCircuit.target`):
stałą temperaturę albo własną krzywą (`curve_of` z jej nachyleniem i przesunięciem) od jednej
efektywnej temperatury zewnętrznej domu (`ControlState.outdoor`), nigdy powyżej swojego maksimum;
bez temperatury zewnętrznej — swoją krzywą w punkcie obliczeniowym. Czyste prawa są w
`core/mixing.py`: zapas (`boiler_need`: woda + zapas obiegu, `MixingCircuit.excess`, pierwsza
wartość `EXCESS_FIRST_K` według rodzaju obiegu, granice `EXCESS_BOUNDS_K` od 0 do 20 K);
bezpieczeństwo (`follow_safety`, `Safety`: za gorąco, gdy powyżej maksimum + `OVERHEAT_K` przez
`OVERHEAT_S`, `stuck`, gdy wciąż tak gorąco `STUCK_S` po zamknięciu, `lost` od razu bez użytecznego
odczytu; oba kończą się przy maksimum lub niżej); trzymanie wody kotła, gdy zaworu nie da się
zamknąć (`WaterHold`; `follow_target_hold` dla A, `follow_valve_hold` dla B: A, gdy
`cannot_close` — najniższa wartość encji znana i powyżej maksimum — trzymane od razu przy za
gorącej wodzie albo przy utraconym czujniku, gdy pokazywany cel jest powyżej maksimum albo nigdy
go nie pokazano, oraz dalej przy utraconym czujniku po za gorącej wodzie — trzymanie, które zaczął
utracony czujnik, kończy się przy celu na maksimum lub niżej; B, przy utraconym
czujniku, gdy przez `STUCK_S` zamknięcie dla bezpieczeństwa nie poszło albo zawór liczy się jako
otwarty: jego ostatnie podane położenie jest powyżej `VALVE_OPEN_READ_PCT` (5 %), pamiętane w
`WaterHold.seen_open`, gdy nie podaje żadnego; nieudane ponowienie zamknięcia, które już poszło,
niczego nie zaczyna); napęd A (`target_wanted`, `drive_target`,
`hand_back_target` — wartość w granicach maksimum obiegu oraz granic i kroku encji, zmiana o
`TARGET_STEP_K` najwyżej co `TARGET_INTERVAL_S`, utrzymywana wartość ponownie co
`TARGET_REFRESH_S`, zapis pilny od razu, zastana temperatura zadana przywracana z ograniczeniem do
maksimum i przesunięta do zakresu encji; przy `cannot_close` najniższa wartość tylko dopóki
pokazywany cel jest powyżej niej, więc zamknięcie nigdy nie otwiera zaworu); napęd B (`drive_valve`,
`hand_back_valve` — przyrostowy PI co `VALVE_INTERVAL_S`, ruchy ograniczone przez
`VALVE_OPEN_STEP_PCT` i `VALVE_CLOSE_STEP_PCT`, położenie w 0–100 %, ruch poniżej
`VALVE_MIN_CHANGE_PCT` zachowany; zamknięty od razu przy bezpieczeństwie albo po wygaśnięciu
roszczenia, zatrzymany, gdy kocioł ma polecenie nie grzać, zostawiony zamknięty przy oddaniu;
zamknięcie dla bezpieczeństwa zapisuje 0 %, cokolwiek zapisano ostatnio, i ponawia je co
`CLOSE_REPEAT_S`, 60 s, dopóki trwa; zamknięcie po wygasłym roszczeniu jest zapisywane raz i
jeszcze raz, `owed`, gdy ostatni zapis się nie udał, a zawór znów jest dostępny, W60).
`MixingDrives` z `mixing_drive.py` to ich strona Home Assistanta, jedna na jednostkę sterowania:
czyta wodę zmieszaną każdego obiegu jak każdy czujnik wody (`read_temperature`, oceniana według
limitu wieku zasilania kotła), granice, krok i jednostkę jego encji (`target_limits`; dla `climate`
w jednostce samego Home Assistanta) i zapisuje przez `number.set_value` / `input_number.set_value`
(`value`) albo `climate.set_temperature` (`temperature`) dla A, `valve.set_valve_position`
(`position`, liczba całkowita) albo `number.set_value` (%) dla B — usługi, na które jednostka
sterowania pozwala z samych opcji (`drive_services`). Zapis ma limit czasu zapisu; nieudany jest raz
logowany, pokazywany (`drive_failed`) i ponawiany w następnym kroku i nigdy nie zatrzymuje
sterowania kotłem. Jej stan (`MixingDrives.status`) daje atrybut `mixing_circuits` Stanu sterowania
(niezapisywany w historii; nieobecny bez takiego obiegu: `circuit`, `drive`, `target`,
`mixed_water`, `command`, `read_back`, `state`, `rule` (W58: `ValveRule`; `None` dla napędu A), `safety`, `valve_not_closing`, `drive_failed`), a od
I29.1 zapisywany w historii czujnik `mixing_setpoint_<obieg>` dla każdego takiego obiegu
(`MixingSetpointSensor`: zadana w °C, nieznana, gdy jej nie ma; `drive_state` i `safety` jako
atrybuty), którego historię, razem z historią czujnika wody zmieszanej, rysuje strona — instalacja,
którą czyta strona, podaje oba dla każdego obiegu (`mixing_sensor`, `mixing_setpoint`, I29.2); jej
bezpieczeństwo — alarmy `mixed_water_too_hot`, `mixed_sensor_lost` i `mixing_valve_not_closing`,
które istnieją tylko wtedy, gdy opcje mają taki obieg (`control_alarms_for`), i włączają się tylko
wtedy, gdy sterowanie trzyma kocioł; jej obiegi zamknięte i ograniczone idą do sterownika
(`ControlInputs.mixing_closed`, `mixing_capped`; ograniczone idą za `Safety.stuck` albo trzymaniem).
`MixingDrives.cannot_close` daje obiegi, których regulator nie może zamknąć, z jego najniższą
wartością, dla zgłoszenia `mixing_controller_range_<wpis>_<obieg>` (ostrzeżenie, bez naprawy,
pojawia się, gdy zakres jest błędny od `MIXING_RANGE_S`, 60 s, przy włączonym sterowaniu; znika
razem z błędem albo przy wyłączeniu sterowania). `core/supply.py` czyta wodę obiegu mieszanego tylko
z jego własnego czujnika: zasilanie kotła nic o niej nie mówi. Diagnostyka trzyma w `control`
`mixing` — każdy taki obieg tak, jak czyta go sterowanie: `circuit`, `drive`, `sensor`, `entity`,
`complete`, `limiter_missing`, `maximum`, `target_mode`, `fixed`, `slope`, `shift`, `excess_k` —,
`mixing` stanu tak, jak pokazuje go Stan sterowania, i `mixing` magazynu ([Stan
trwały](#6-stan-trwały)).

**Zawór, gdy nastawa idzie od razu w górę (W58; tylko napęd B).** Skok wody kotła obok zaworów
mieszających jest dawany tylko wtedy, gdy każdy z nich może nadążyć w tym samym kroku.

- **Kiedy skok jest dawany.** `MixingDrives.ready` podaje obiegi, których zawór może nadążyć
  (`ControlInputs.mixing_ready`): prowadzony przez położenie, z dostępną encją, z udanym ostatnim
  zapisem, niezamknięty dla bezpieczeństwa, bez c.w.u. teraz ani w ciągu `HOT_WATER_TAIL_S` (120 s)
  wcześniej, bez względu na jej priorytet; nieznane liczy się jako brak. `can_take` dodaje:
  sterowanie trzyma zawór i nie stoi on już w X. Gdy obieg rości do wody, znane są woda zmieszana
  i świeży odczyt wody kotła, a woda kotła jest najwyżej o `X_FLOW_MARGIN_K` (1 K) chłodniejsza. Gdy nie
  rości, zawór jest zapisany jako zamknięty od `IDLE_CLOSED_S` (240 s) w tej sesji. `_step_up` w
  `core/controller.py` wymaga wtedy, by każdy taki obieg był gotowy, a odczyt
  (`ControlInputs.flow`) leżał o ponad `X_FLOW_MARGIN_K` poniżej nowej nastawy. Inaczej to
  roszczenie idzie w tempie rampy. `ControlDecision.step` (`WaterStep`: nastawa sprzed kroku i nowa)
  przekazuje skok zaworom.
- **Położenie X** (`position_for`): X = położenie × (zasilanie − g) / (nowa nastawa − g), gdzie g to
  woda obiegu − `X_RETURN_BELOW_K` (5 K), przyjęty powrót. Zasilanie liczy się najwyżej jako
  `X_FLOW_RISE_K` (3 K) powyżej poprzedniej nastawy, więc odczyt, który utknął wysoko, i tak
  przymyka zawór. Żadna z tych wód nie liczy się jako niższa niż woda obiegu + `X_WATER_ABOVE_K`
  (1 K). X nigdy nie jest szersze niż obecne położenie zaworu. Do X zawór idzie tylko przy wzroście
  o `X_MIN_RISE_K` (3 K) lub więcej i tylko wtedy, gdy już reguluje; inaczej pętla pracuje dalej.
- **Przez `X_HOLD_S`** (120 s) pętla niczego nie rusza. Czas liczy się tylko wtedy, gdy kocioł ma
  polecenie grzać, najwyżej 60 s na krok; cofnięty zegar go kończy. X jest zapisywane od razu, bez
  30 s pętli, także gdy kocioł ma polecenie nie grzać. Nieudany zapis jest ponawiany w każdym
  kroku, dopóki X trwa (`unwritten_valve`), potem porzucany. Bezpieczeństwo, koniec roszczenia i
  oddanie kończą X od razu.
- **Po X** pętla otwiera szybciej. Przez `REOPEN_S` (10 min) jej czas całkowania to
  `REOPEN_TI_S` (48 s zamiast 240 s), dopóki woda zmieszana jest o ponad `REOPEN_SHORT_K` (1 K)
  poniżej celu, a świeże zasilanie ma co najmniej nową nastawę − 1 K; nadal najwyżej 5 % na krok.
  Zamknięcie dla bezpieczeństwa, koniec roszczenia, oddanie, restart i zegar cofnięty przed jego
  początek kończą je; X, którego nigdy nie udało się zapisać, go nie zaczyna. Ciepła woda ma własne
  reguły, niżej.

**Zawór, gdy grzeje się ciepła woda, i woda o wiele za ciepła (W58; tylko napęd B).** `drive_valve`
dostaje `setpoint` (tę, którą wydaje ten krok) i `hot_water_believed`, a wywołanie bez nich
znaczy to samo co dawniej. Dopóki trwa X, żadna z tych reguł nie rusza zaworu; zaczynają się od
pierwszego kroku pętli po nim. W kroku pętli, przy poleceniu grzania, w tej kolejności: ruch pętli;
R1; R5; granice (−20 do +5 %, 0 do 100 %); na końcu granica R2.

- **Ciepła woda dla zaworów** (`Control._valves_draw`): „Ciepła woda ma priorytet”
  (`dhw_priority`) i ciepła woda teraz albo w ciągu `HOT_WATER_TAIL_S` (`_hot_water_lately`),
  najwyżej przez `HOT_WATER_MOST_S` (2 h) jednego ciągu. Początek ciągu to znacznik
  `_dhw_run_since`, jeden na dom, ustawiany tam, gdzie `_dhw_seen_at` (`_note_draw`): przerwa do
  120 s nie jest przerwaniem, cokolwiek podało ciepłą wodę. Wierzy się jej przez
  `HOT_WATER_BELIEVED_S` (20 min) i ogon, i jest wtedy **podana**. `core/stuck_draw.py` nie umie
  powiedzieć, jak długo ciepła woda trwa dla zaworu, więc nie jest używany. Restart albo
  przeładowanie zaczyna ciąg od nowa; zegar cofnięty o ponad 120 s też.
- **R1:** gdy podana, ruch to `min(0, ruch)`, jeśli woda zmieszana jest o ponad 0,5 K powyżej celu,
  inaczej 0. To samo, gdy ciepła woda trwa, a woda kotła jest nieznana.
- **R2, granica** (`wide_open`): `100 × (6 / (max(przepływ, T + 1) − T + 5)) ^ WATER_SHARE_POWER`
  (0,6) procent, gdzie 6 to `X_RETURN_BELOW_K` + `X_WATER_ABOVE_K`, a 5 to `X_RETURN_BELOW_K`.
  `położenie = min(położenie, granica)`, gdy podana, a przepływ jest o ponad `HOT_WATER_RISE_K`
  (5 K) powyżej nastawy; `min(położenie, HOT_WATER_WIDER × granica)` (1,5), gdy ciepłej wodzie
  już się nie wierzy. Zamyka od razu i w całości, także o ponad 20 %, i nigdy nie otwiera zaworu.
  Niczego nie pamięta: liczy się od nowa w każdym kroku z celu i przepływu tego kroku, więc zmiana
  celu, drugi pobór, restart czy nieudany zapis nie potrzebują własnej reguły.
- **R3, szybsze otwieranie:** w każdym kroku z ciepłą wodą, przy poleceniu grzania, bez X i z
  nastawą będącą liczbą skończoną, `x_over_at` dostaje „teraz”, więc 48 s otwierania działa od
  22. minuty długiej ciepłej wody i przez `REOPEN_S` (10 min) po ostatnim kroku z ciepłą wodą. Gdy
  podana, R1 niczego nie pozwala otworzyć.
- **R5, zamykanie współmiernie do nadmiaru** (`_in_proportion`): gdy `over` (woda zmieszana − T)
  jest większe niż `min(CLOSE_IN_PROPORTION_K (3), max(0, najwyższa − T) + VALVE_DEADBAND_K)`:
  miejsce to `położenie × (5 / (5 + over)) ^ WATER_SHARE_POWER`, a ruch to `min(ruch, max(miejsce −
  położenie, −CLOSE_IN_PROPORTION_STEP_PCT))` (10 punktów). Z ciepłą wodą lub bez niej nigdy nie
  zamyka mniej niż pętla.
- **`ValveRule`** (`StrEnum`) mówi, która reguła trzyma zawór; liczy się w każdym kroku, w którym
  napęd jest rozstrzygany, pierwsza prawdziwa: `step` (trwa X), `hot_water_limit` (działa granica
  R2, a położenie nie jest niższe niż ona − 1 %), `hot_water` (tylko zamykanie), `proportion`
  (działa R5), `reopening` (czas całkowania to 48 s), `loop`. To `ValveDrive.rule`, które nie liczy
  się przy porównaniu dwóch napędów, i jest `None`, gdy zawór jest zamknięty, wstrzymany, oddany
  albo na temperaturze zadanej regulatora.
- Bez zmierzonej wody kotła krok niczego nie poleca (`_boiler_link`): zawór stoi tam, gdzie jest
  (rusza nim tylko zabezpieczenie), a po pięciu takich minutach w ciągu dziesięciu sterowanie jest
  oddawane i zawór się zamyka. Przypadek nieznanej wody w R1 to zapora na wszelki wypadek.
  Zamknięcie dla bezpieczeństwa, oddanie i wyłączony „Ciepła woda ma priorytet” (wtedy R1 do R4 nic
  nie robią; R5 działa) zachowują swoje miejsce w kolejności pierwszeństwa.

**Obieg mieszany przez kocioł (`core/second_circuit.py`, `second_drive.py`; W32).** Obieg
rodzaju `through_boiler` (`CircuitControl.THROUGH_BOILER`, najwyżej jeden) ma własną wodę
zapisywaną obok wody pierwszego obiegu: przez ESPHome liczbę nastawy drugiego obiegu i jego
przełącznik włączenia (czujniki `ch2_present` i `ch2_active` odczytują zwrotnie), na EMS-ESP bez
jednostki sterującej zadaną temperaturę zasilania modułu mieszającego, odczytywaną tak, jak ją
zgłasza moduł, i jego pompę (`pumpstatus`), włączaną dopiero, gdy moduł pokaże wodę wtyczki
(`SecondDevice`). Czyste reguły (`core/second_circuit.py`) rozstrzygają, co jest zapisywane i
kiedy sam ten obieg jest oddawany (`SecondFault`; `CONFIRM_TIMEOUT_S`, `GIVE_BACK_WRITES`);
`SecondStep.cap` trzyma wodę kotła na najwyższej wodzie obiegu, póki moduł może jeszcze trzymać
cieplejszą wartość. `second_drive.py` czyta encje i zapisuje. Zapis, który się nie udał, jest
zgłaszany i ponawiany, usterka tego obiegu nigdy nie zatrzymuje pierwszego, a prośba do kotła
uwzględnia zapas, który kocioł dolicza sam (ESPHome) albo wtyczka (EMS-ESP). Inne połączenia
odrzucają blokady (`second_circuit_*`); `one_direct_circuit_only` mówi teraz tylko, że nie ustawiono
żadnego obiegu grzewczego.

**Próba (`core/probe.py`, strażnik nastawy w `core/guards.py`; W32, Q2).** Gdy odczyt zwrotny jest
własnym raportem kotła (EMS-ESP; wybrana encja), odczyt powyżej prośby zaczyna próbę (`Probe`,
`ProbePhase`: `raised`, `returning`; `ProbeVerdict`): prośba plus 2 °C raz, nigdy powyżej
najwyższej dozwolonej wody, oceniana od 2 do 5 minut po nastawie zgłaszanej przez kocioł
(`follow_raised`); potem znów własna prośba wtyczki (`follow_return`). Wcześniejsza wartość, która
się pokazuje, to własna najniższa woda kotła (`ControlState.boiler_lowest_water`; przyjęta
wartość może się przesunąć najwyżej o 2 °C na godzinę, `may_move_to`, `move_to`; najwyżej trzy
próby na dobę), prośba, która się pokazuje, to inny sterownik. Próba, której nie da się zapisać,
kończy się w następnym kroku bez wyniku. Odczyt 0 jest oceniany dopiero po 2 minutach, z nastawą
wysłaną jeszcze raz w drugim kroku, a czwarte osobne 0 w ciągu godziny liczy się jako druga zmiana
strażnika (R6.4). Przez ESPHome i na OTGW próby się nie robi: ich odczyt powtarza własną wartość
wtyczki.

Atrybuty Stanu sterowania z W32, żaden nie jest zapisywany w historii: `water_basis`,
`water_groups`, `water_rooms`, `water_unknown_rooms` (`core/water_source.py`,
`sensor.water_source_attributes`), `setpoint_probe` (`raised` albo `returning`) z
`setpoint_probe_value`, `boiler_lowest_water` i `second_circuit` (faza, cel, odczyt zwrotny,
usterka). Czujnik binarny `alarm_second_circuit_lost` włącza się, gdy obieg mieszany przez kocioł
jest oddany.

**Odcięcie zewnętrzne (`core/outdoor_cutoff.py`, `follow_cutoff`).** Centralne ogrzewanie
wstrzymane powyżej pewnej temperatury na zewnątrz. Czysta funkcja, wykonywana w każdym kroku
sterowania, przy włączonym i wyłączonym sterowaniu, na wartości zewnętrznej, której używa krzywa
(`core.curve.OutdoorState`: niższa z bieżącego odczytu i jego średniej, oraz jej źródło). Klucze
opcji są w części sterowania opcji wpisu: `outdoor_cutoff` (domyślnie włączone),
`outdoor_cutoff_temperature` (domyślnie 20 °C, w formularzu 10–30 °C co 0,5) i
`outdoor_cutoff_band` (domyślnie 1 K, 0,5–3 K); punkt powrotu grzania, czyli próg minus pasmo,
nigdy nie leży poniżej `RETURN_FLOOR_C` (9 °C). W `core` opcja jest wyłączona, dopóki nie zostanie
podana (`ControlConfig.outdoor_cutoff`); wartości domyślne są w `control_config.py`
(`CUTOFF_DEFAULTS`) i nie trafiają do zapisanych opcji, dopóki użytkownik ich nie zmieni.
Zapisana wartość, której nie da się użyć (`parse_outdoor_cutoff`, `CutoffProblem`), zostawia
odcięcie wyłączone ze statusem `invalid`, sterowanie działa, a zgłoszenie naprawy
`outdoor_cutoff_invalid` podaje zapisane wartości. Stan (`CutoffState`) ma statusy `off`,
`holding`, `below`, `no_live_reading` i `invalid`. Reguły: wstrzymanie zaczyna się ściśle powyżej
progu, a kończy przy progu pomniejszonym o pasmo albo niżej; utracony odczyt trzyma ostatnią
wartość krzywej przez jej godzinę (`DEFAULT_HOLD_S`), potem decyduje encja pogody, jeśli jest
(od razu, gdy sprawdzenie monitora odrzuciło czujnik); żywe źródło, które nie raportowało przez
`FROZEN_S` (6 h), jest puszczane; brak bieżącego odczytu to brak wstrzymania, a średnia dobowa
nigdy nie jest porównywana. Nic nie jest zapisywane: po restarcie odcięcie zaczyna jako
„nie wstrzymuje”. W sterowniku (`_want_heat`) stoi po usterce kotła i po limicie otwartych
zaworów, który wygrywa z nim, a przed wezwaniem VT: gdy wstrzymuje, grzanie jest wyłączone, a powód
`outdoor_cutoff` pokazuje się tam, gdzie VT by wezwał (inaczej własny powód VT „nikt nie woła”), tak
jak przy „wyłącz” VT (CH wyłączone w OpenTherm, `selflowtemp` 0 w EMS-ESP, wyłączony przełącznik
grzania albo przekaźnik); ciepła woda nie jest zapisywana, a obieg prowadzony przez inną
automatykę, który prosi, nadal grzeje. Przytrzymania VT kończą się od razu, zapotrzebowania
obiegów mieszanych są czyszczone jak przy „Stopped”, a korekta komfortu jest zamrożona. Widać je
w `ControlStatus.cutoff` oraz jako atrybuty Stanu sterowania: `outdoor_cutoff`,
`outdoor_cutoff_since`, `outdoor_cutoff_threshold` i `outdoor_cutoff_band` (`entity.py`); czujnik
binarny „Odcięcie zewnętrzne” (`binary_sensor.py`, unikalny identyfikator
`<wpis>_outdoor_cutoff`) istnieje tylko przy włączonym sterowaniu i opcji, i jest włączony, gdy
sterowanie wstrzymuje przez nie grzanie; historia trzyma je jako serię `outdoor_cutoff`
(`core/history.py`), w której wezwanie VT nie liczy się jako ciepło żądane od kotła, gdy odcięcie
wstrzymuje, więc analizy postojów, startów i przerw (`core/stops.py`, `core/starts.py`,
`core/breaks.py`) pomijają jego okresy; `core/daily.py` oznacza dobę, w której wstrzymywało, gdy
VT wołał, a `core/building.py` pomija takie całe doby. Dziennik ma rodzaje `cutoff_start` i
`cutoff_end` (`core/journal.py`), z wartością, progiem i źródłem, i nic nie zapisuje wewnątrz
pasma ani przy wyłączonym sterowaniu. Migracja wpisu do wersji pomocniczej 35 nic nie zapisuje w
opcjach; tam, gdzie sterowanie jest ustawione, zgłasza jednorazowe powiadomienie w Naprawach
`outdoor_cutoff_on` (przepływ potwierdzenia Home Assistanta), usuwane, gdy zapisane odcięcie
różni się od domyślnych albo wpis jest tylko do monitorowania.

**Limit otwartych zaworów (W61; `core/valve_guard.py`, `core/valve_watch.py`,
`boiler_decider.py`).** Grzanie rusza dopiero, gdy zawory pokoi są razem dość otwarte, i staje, gdy
zbyt długo są zbyt zamknięte; domyślnie wyłączony (odpowiedź „Nie, tylko alarm”). Reguły, liczby i to, co widzi użytkownik, są w
[zakresie](../specification/scope.md#7-funkcje-według-etapów) i w przewodniku użytkownika; ta część
mówi, jak to jest zbudowane.

- **Moduły.** `core/valve_guard.py` jest czysty: `follow_guard` bierze pokoje jako `GuardRoom` —
  każdy ze swoimi `Opening`, tak jak czyta je `VThermLink.openings` (część 1), z informacją, czy
  pokój prosi o ciepło (`room_asks`), jak wygląda jego droga za zaworem mieszającym, który prowadzi
  wtyczka (`way`), i czy VT go wystartował — dodaje otwarcia w punktach procentowych i daje
  `GuardState`: `off`, `invalid` (zapisanej wartości nie da się użyć: nic nie wstrzymuje), `free`,
  `opening` (czeka się tylko na czas otwierania przekaźnika), `held` (zawory zbyt zamknięte), `small_rooms` (niżej) albo
  `locked` (pokój, który prosi o ciepło, ma otwarcie, którego nie da się odczytać, albo nigdy go nie
  podaje). W paleniu idą dwa zegary: `below_since` względem ustawionego czekania i `shut_since`
  względem `SHUT_HOLD_S` (3 minuty), który idzie tylko wtedy, gdy każde urządzenie jest odczytane,
  każdy pokój jakieś wskazuje i podaje jego otwarcie, wszystkie są zamknięte, a obejście nie jest
  zaznaczone; wstrzymuje ten, który skończy się pierwszy. Oba są zachowane przez krok, który kończy
  palenie. Obok: `guard_problem` (granice, jedno sprawdzenie dla formularza i dla czytającego
  zapisane wartości), `opening_time_s` (czas otwierania przekaźnika: dłuższy z dwóch, własne pole
  wtyczki i opóźnienie włączenia VT, do 5 minut z niego) i `shown_sum` (suma zaokrąglona w dół, jedna liczba,
  której używa każde miejsce, które ją pokazuje). `core/valve_watch.py` też jest czysty: alarm
  blokady (`follow_lock`), zawór lub przekaźnik zgubiony na 10 minut (`follow_lost`) i pokoje
  wstrzymane przez godzinę (`follow_long_hold`, `long_held`), do których `control.py` nie podaje
  oznaczonych pokoi (W66), chyba że są blisko zamarzania. `boiler_decider.py` to decydent, niżej. Otwarcia
  nie mają osobnego modułu: są czytane w `vtherm_link.py`.
- **Pokoje za małe na samodzielne grzanie** (W66; `core/small_rooms.py`, czysty). `follow_small_rooms`
  ocenia w każdym kroku, które oznaczenia z `GuardConfig.small_rooms` się liczą, i ustawia
  `GuardRoom.small`. Nie liczy się żadne, gdy żaden nieoznaczony pokój nie wskazuje urządzenia i nie
  podaje otwarcia (pokój, którego VT nie wystartował, także wyłączony w VT jako encja, liczy się jako
  obecny tylko przez `READ_ALL_S`, 10 minut, od pierwszego kroku limitu) albo gdy przyczyna blokady jest w reszcie domu: nieoznaczony pokój, który blokuje
  (`locks_heating`), albo droga obiegu, której nie da się odczytać. Blisko zamarzania niczego nie
  ocenia: gdy pokój zdejmuje limity (niżej), limit nie liczy żadnego oznaczenia. `_judge_marks` w
  `core/controller.py` woła to po każdym odczycie pokoi, przed limitem. `follow_guard` ogranicza potem
  sumę (`_capped`): do sumy urządzeń nieoznaczonych dodaje mniejszą z dwóch, ich sumę albo sumę
  oznaczonych; 0, gdy otwarte jest urządzenie oznaczone, a żadne nieoznaczone; urządzenie wskazane przez
  oba jest nieoznaczone; pokoje poza kotłem celowo (`GuardRoom.outside`) dodają swoje i nie podnoszą
  ograniczenia. Status `small_rooms` stoi między `opening` a `locked`: gdy każdy włączony
  przekaźnik policzyć w pełni, suma bez oznaczeń osiągnęłaby start, a ograniczona nie. Tylko do tego pytania przekaźnik oznaczonego pokoju, który
  prosi, liczy się w pełni także wtedy, gdy jest wyłączony (`_as_called`), bo VT może wołać dalej przez
  jego wyłączoną część. `sum_pct` to suma ograniczona, `all_pct` suma bez oznaczeń (`None`, gdy żadne się
  nie liczy), a `small_rooms` wymienia pokoje, których oznaczenie się liczy. Sterowanie działa według
  `sum_pct`; użytkownik widzi `told_pct`: `all_pct` przy statusie `held` albo `locked`, inaczej `sum_pct`. 3 minuty `shut_since`, czasy
  przekaźników i `open_sum` z W9 nie znają oznaczeń.
- **Blisko zamarzania** (W67; `core/near_freezing.py`, czysty). `follow_near_freezing` prowadzi
  `FrostWatch` (`near`, `read_at`) dla każdego pokoju, także tych, które zachowują limity, z kroku
  poprzedniego i pokoi tak, jak się teraz odczytują. Pokój jest blisko od odczytu poniżej `FROST_BELOW`
  (7 °C) do odczytu `FROST_RELEASE` (9 °C) lub więcej; równo znaczy równo. Każde z tych dwóch mówi tylko
  prawdziwy odczyt: świeży, od −30 do 45 °C i zaufany, albo zmierzony przez VT mniej niż godzinę temu
  (`ZoneState.temperature_at`). Bez niego to, co było znane, zostaje na `UNKNOWN_HOLD_S` (godzinę) od
  ostatniego; potem pokój nie jest blisko. Termometr zawieszony na starej wartości jest brany za dobry,
  dopóki VT go za taki uważa. Pomiar, który VT datuje później niż teraz (zegar cofnięty), nic nie mówi,
  a narzędzia podają „nie wiadomo” (`None`), gdy żaden prawdziwy odczyt nie ma mniej niż godziny. Zapisy są w `ControlState.near_freezing`, tylko w pamięci, a nowa sesja je
  zachowuje (`core/loop.py`). `lifting_rooms` wymienia pokoje blisko zamarzania, które proszą, nie są
  celowo poza kotłem i nie są w `GuardConfig.frost_kept`; `follow_guard(..., may_lift=…)` ustawia potem
  `GuardState.lifted_by` na te, których własna droga nie jest na pewno zamknięta (reguła 13: woda
  przechodzi, a otwarcie liczy się ponad `SHUT_PCT`, albo nie da się go odczytać, albo przekaźnik jest
  włączony i się otwiera). Gdy nie jest puste, żadne oznaczenie się nie liczy (`small_rooms` puste,
  `all_pct` `None`), nic się nie blokuje, a w paleniu droga kończy oba czasy oczekiwania; droga, która dopiero się otwiera,
  nie kończy, więc przekaźnik włączony przy każdym cyklu krócej niż czas otwierania nie utrzyma
  palenia w nieskończoność: droga, która dopiero się otwiera, odkłada zatrzymanie najwyżej o jeden
  czas otwierania, także gdy przekaźniki kilku pokoi włączają się na zmianę, i to się kończy, gdy
  tylko któryś z nich się otworzy. Przed startem stan
  to `free` (pokój z drogą albo suma na poziomie startu) albo `opening`. Krok prowadzi kolejno zawory
  pokoi, obserwacje, oznaczenia i limit. `ControlUnit.limits_lifted_by` i `near_freezing` oddają je
  czujnikowi, stronie, diagnostyce i narzędziom (`limits_lifted_by` jest puste, gdy sterowanie nie
  ustawia grzania kotła, a `None`, czyli nieznane, przed pierwszym krokiem, po nieudanym kroku i gdy
  sterowanie czeka na dane); wiersz na poziomie debug mówi, kiedy limity są zdjęte,
  a kiedy liczą się znowu.
- **Gdzie stoi w kroku.** `ControlUnit._inputs` czyta otwarcia tylko przy włączonym limicie albo
  opcji, która trzyma zawory otwarte (W9) (inaczej nie czyta się nic więcej niż bez niego) oraz, dla każdego obiegu prowadzonego przez inną
  automatykę, który ma własną drogę dla wody, encję mówiącą, czy ta droga jest otwarta
  (`read_way_open`). W `decide` (`core/controller.py`) limit jest śledzony w każdym kroku, przy
  sterowaniu włączonym i wyłączonym, po odcięciu zewnętrznym i przed `stopped`. „Grzanie” dla niego
  to `ControlState.heats_rooms` — ciepło zlecone z jakiejkolwiek przyczyny poza obiegiem, który
  przechodzi przez limit — dopóki wtyczka steruje, inaczej zachowane „grzej” przywrócone po
  restarcie. Każde z czterech wstrzymań (`held`, `small_rooms`, `locked`, `opening`) kończy przytrzymania
  przez opóźnienie VT (I23) i przez „wyłączone” VT (I26). Wszystkie oprócz `opening` kończą też żądania pokoi do
  wody, tak jak odcięcie zewnętrzne; `opening`, zwykły start, kończy je tylko obok obiegu, który
  przechodzi przez limit.
- **Kto wygrywa** (`_want_heat`, jedna funkcja dla obu dróg). Rozstrzyga pierwszy pasujący wiersz:
  sterowanie wyłączone, oddane, zatrzaśnięte albo zablokowane (nic nie jest zapisywane); utracone
  połączenie z kotłem; własna usterka kotła (wyłączone); najkrótsza przerwa (wyłączone, każdy
  proszący; niżej); obieg prowadzony przez inną automatykę,
  który prosi przez swoją encję i przechodzi przez limit (włączone); limit wstrzymuje (wyłączone,
  każdy obieg, także drugi obieg mieszany przez kocioł, także w okresie rozpoznania); odcięcie
  zewnętrzne (wyłączone; obieg, który prosi, nadal grzeje); wezwanie VT, w jego opóźnieniu albo w
  przytrzymaniu jego „wyłączone” (włączone); obieg, który prosi przez swoje pokoje (włączone); inaczej
  wyłączone, z powodem `only_held_valves`, gdy VT wezwałby już tylko dla trzymanych zaworów (W9,
  niżej). Gdy limit wstrzymuje, proszą tylko obiegi, które przez niego przechodzą: o ciepło, o
  wodę i po nazwie. Ciepła woda zostaje własną sprawą kotła: limit wyłącza grzanie i jej nie
  rusza. Powód pokazany przy wstrzymaniu jest powodem limitu tylko wtedy, gdy VT by wezwał albo
  obieg prosi, a blokada jest nazwana zawsze; inaczej jest to powód VT („nikt nie woła”). To, czy VT
  by wezwał, bierze się z ostatniego pytania decydenta, gdy jest, inaczej z pomocnika VT; pokoje
  zastępują wezwanie VT tam, gdzie VT pyta decydenta, a wtyczka nie zna jego odpowiedzi: jeszcze
  jej nie pytano albo miejsce zajmuje Zone Boiler Demand lub inna wtyczka, także na stałe
  (`ControlInputs.rooms_decide`).
- **Co pokazuje na zewnątrz.** `ControlDecision.held` (`HeldReason`: `valves_too_closed`,
  `small_rooms_wait`, `valves_not_known`, `least_pause`, `outdoor_cutoff`, `only_held_valves`), `may_start` i `heat_wanted`; w `ControlStatus` także `guard`, `held_known`
  (fałsz przed pierwszym krokiem i po nieudanym) i `lock`. Czujnik binarny `heating_held`
  („Grzanie wstrzymane”; `binary_sensor.py`) jest włączony, gdy `held` jest ustawione, wyłączony, gdy
  nic nie jest wstrzymane, i niedostępny, gdy `held_known` jest fałszem; obok zapisywany jest tylko
  `reason`, atrybuty `may_start`, `start_above`, `stop_below`, `openings_sum`, `openings_not_known` i
  `limits_lifted_by` (W67: termostaty, które zdejmują limity, lista, `None`, gdy limit nie jest znany)
  nie są zapisywane. Istnieje wszędzie tam, gdzie sterowanie jest ustawione, a wyłączony jest, gdy żadne
  wstrzymanie nie jest włączone. Kody `HeldReason`, `CallReason` i `NoHeatReason` oraz unikalne
  identyfikatory `<entry>_heating_held`, `<entry>_boiler_called` i `<entry>_no_heat` to interfejs, który
  czytają inne wtyczki: żaden nie zmienia nazwy, a nowy kod trafia do tabeli w przewodniku (4.16),
  którą `tests/test_docs.py` porównuje z kodem. Alarm sterowania `VALVES_NOT_KNOWN` (`alarm_valves_not_known`, atrybuty `rooms`, `valves`,
  `circuits`; bez reakcji, bez zatrzasku) to alarm blokady; idzie z nim jedno zgłoszenie do
  naprawy, `valves_not_known_<entry>` (do naprawienia: jego przycisk zapisuje `valve_guard: False`,
  „Nie, tylko alarm”, w opcjach, co przeładowuje wpis), którego tekst jest jednym z czterech: `valves_not_known`,
  `valves_never_told` (wymienione są tylko pokoje, które nigdy nie podają otwarcia), każdy też z
  `_frost`, gdy pokój jest blisko zamarznięcia i nie zdejmuje limitów; blokada i jej alarm kończą się,
  gdy pokój je zdejmuje; oraz zdarzenie `vtherm_smart_boiler_valve_lock`. Przycisk zgłoszenia nic nie
  zmienia i mówi `not_running`, gdy sterowanie nie ustawia grzania kotła (`ControlUnit.sets_heating`), a
  `lock_over`, gdy blokada już minęła.
  Ostrzeżenia `valve_opening_lost` i `rooms_held_long` to zgłoszenia, których nie da się naprawić;
  drugie nigdy nie wymienia pokoju oznaczonego jako za mały na samodzielne grzanie.
  Powody wezwania ciepła i stanu sterowania dostają `valves_too_closed`, `small_rooms_wait`, `valves_not_known` i
  `valves_opening`. Ostrzeżenie o małym przepływie (`core/alarms.low_flow`) ma własne
  zegary, osobne od zegarów limitu: 3 minuty palenia bez przerwy (`LOW_FLOW_BURNING_S`), 5 od
  zgaśnięcia płomienia albo gdy nigdy nie był znany (`LOW_FLOW_HOLD_S`), 8 całego odcinka, cokolwiek
  robi płomień (`LOW_FLOW_LONGEST_S`). Fazę i jej początek trzyma alarm (`burning`, `phase_since`);
  nieznany płomień zostawia fazę taką, jaka była. Nie jest oceniane, z powodem `circuit_own_way`, gdy
  prosi obieg innej automatyki zaznaczony jako mający własną drogę, a jego droga nie jest odczytana
  jako zamknięta. Nic w sterowaniu go nie czyta.
- **Decydent** (`boiler_decider.py`, `BoilerDecider`; `DeciderState`: `off`, `smart_boiler`,
  `zone_boiler_demand`, `other`, `not_supported`, `waiting`). VT 14 pyta go przed poleceniem dla
  swojego kotła (`decide_central_boiler`), a on odpowiada z pamięci, niczego nie czytając ani
  nie pytając: `False` („bez ciepła”), gdy `heating_held` jest włączony, inaczej `None`, a wtedy
  rozstrzygają własne progi VT. Nigdy `True`: VT posłuchałby go nawet w „Stopped”, a wtyczce to
  do niczego niepotrzebne. `None` także przed pierwszym krokiem, przy sterowaniu wyłączonym,
  zablokowanym lub oddanym i przy nieudanym kroku. Zachowuje `threshold_decision` każdego pytania,
  czyli to, co mówią progi VT, na potrzeby „czy VT by wezwał”. Rejestruje się na końcu
  konfiguracji, po wszystkim, co może się nie udać, gdy sterowanie jest ustawione, a limit,
  odcięcie lub najkrótsza przerwa włączone albo zawór może być trzymany otwarty (`may_hold_valves`: nie
  obok obejścia), i odchodzi wraz z wyładowaniem wpisu. Przy rejestracji VT sam decyduje od nowa; potem wtyczka prosi go (`request_central_boiler_decision`) za każdym razem, gdy zmieni się
  jej odpowiedź, nigdy wewnątrz odpowiedzi; „not configured” i „not supported” są łapane. Gdy Zone Boiler
  Demand jest ustawiony, nigdy się nie rejestruje: tamta wtyczka czyta czujnik i mówi VT. Oddaje
  miejsce na ogłoszenie Home Assistanta o dodaniu lub włączeniu wpisu Zone Boiler Demand, przed
  konfiguracją tamtej wtyczki, a rejestruje się przy jego usunięciu; przy jego wyłączeniu albo gdy
  miejsce zajmuje inna wtyczka, próbuje w każdym kroku, aż miejsce będzie wolne. Po przeładowaniu VT
  w każdym kroku sprawdza, czy nadal jest zarejestrowana, i rejestruje się znowu tylko tam, gdzie VT
  zrobił nowy obiekt API. VT, który nie pyta decydenta (przed VT 14), zostawia go
  w `not_supported`, a wtyczka i tak trzyma kocioł: nic, co chroni kocioł, nie opiera się na tej
  odpowiedzi. Diagnostyka pokazuje jego stan.
- **Trzy magazyny, do których dopisuje.** Ostatnie polecenie w magazynie sterowania zachowuje
  `rooms`, czyli czy pokoje były grzane (`core/loop.LastCommand`; magazyn bez tego pola albo z
  czymkolwiek poza flagą czyta się jako nieznane): po restarcie ogrzewanie zachowane dla pokoi
  ocenia limit, a zachowane dla obiegu z własną drogą — nie; obok niego `stopped_at`, ostatnie
  zatrzymanie (niżej). Historia trzyma serię `held`
  (`core/history.py`, `HoldKind`: `none`, `idle`, `held`, `small`, `opening`, `pause`, `shown`, `shown_pause`, `shown_small`) obok serii odcięcia,
  która zostaje taka, jaka była; jednostka sterowania zapisuje ją w każdym kroku, a odczytana z
  rejestratora jest `shown` (`shown_pause`, gdy `reason` czujnika mówił o najkrótszej przerwie, `shown_small`, gdy był to `small_rooms_wait`) albo
  `none`. Kopia historii (`core/history_store.py`) trzyma ją jako
  serię tekstową, nazwaną tylko tam, gdzie coś zawiera; starsza kopia bez niej czyta się jak dawniej.
  Dziennik ma rodzaje `valves_held` i `valves_held_end`.
- **Kto czyta wstrzymania.** Pomocnik VT wyłączony własnym „nie” wtyczki nie znaczy „VT nie
  wzywa”, więc historia sama mówi, które to było: `heat_asked` jest fałszem tam, gdzie stało
  wstrzymanie, a analizy pomijają czas wstrzymania albo go oznaczają — `core/stops.py`
  (wstrzymanie nie jest ani odpoczynkiem, ani wezwaniem z ciepłem), `core/starts.py` (start po
  wstrzymaniu ma wyzwalacz `hold`, a przyczyna to `holds`; start, który czekał tylko w
  najkrótszej przerwie, ma `pause` i `pauses`; start po czekaniu pokoi za małych na samodzielne grzanie, `small`
  bez żadnego `held`, jest opisany tak, jakby wstrzymania nie było), `core/breaks.py`, `core/daily.py`,
  `core/water_bands.py` i `core/alarms.py` (spalanie, które przerwało wstrzymanie, nie jest próbką
  i nie liczy się do niestabilnego zapłonu), `core/zone_call.py`, `core/off_hold.py` (bez próbki
  do długości I26), `core/long_run.py` i `core/building.py` (doba wstrzymana ponad 6 godzin jest
  pomijana). Gdy limit, odcięcie i przerwa są wyłączone i nie zostało żadne wstrzymanie z dawnych
  czasów, seria jest pusta i każdy wynik jest taki jak bez niego.
- **Strona i narzędzia.** Strona czyta atrybuty czujnika i powody wezwania ciepła
  (`frontend/src/valves.ts`); dla chwili z przeszłości mówi słowami zapisany powód i nie podaje
  żadnej liczby (czujnika nie ma na osi czasu, więc dzisiejsze liczby byłyby fałszywe). Dodaje kartę
  „Otwarte zawory” do kontroli, alarm do alarmów, dwa rodzaje wpisów dziennika i `hold` w podziale
  startów. Narzędzie stanu asystentów podaje `control.valve_guard` (`on`, `held`, `heat_wanted`,
  `reason`, `may_start`, `openings_sum`, `start_above`, `stop_below`, `not_known`, `locked_rooms`,
  `locked_circuits`, `small_rooms` i `small_rooms_count`, oba `null`, gdy limit jest wyłączony,
  `status`, `problem`, `limits_lifted_by` i `limits_lifted_by_count`, `alarm_cannot_come_because`); przy
  `small_rooms_wait` strona i dziennik nie podają liczb; płaskie odczyty i rodzaje dziennika mają nowe
  nazwy. Diagnostyka ma sekcję `valve_guard`, a w niej `sum` (`sum_pct`), `all_pct`, `small_rooms` (pokoje, których
  oznaczenie się liczy), `limits_lifted_by` (pokoje, które teraz zdejmują limity) i `near_freezing`
  (wszystkie pokoje blisko zamarzania, niezależnie od tego, czy mogą zdejmować limity).

**Najkrótsza przerwa po grzaniu (W4; `core/least_times.py`).** Gdy wtyczka wyłączyła grzanie,
nic nie rusza, zanim przerwa minie; domyślnie wyłączona. Reguły i to, co widzi użytkownik, są w
[zakresie](../specification/scope.md#7-funkcje-według-etapów); ta część mówi, jak to jest zbudowane.

- **Moduł.** `core/least_times.py` jest czysty. `PauseConfig` (`on`, `minutes`: 3 do 10, 5 po
  włączeniu), `pause_problem` (tylko granice, jedno sprawdzenie dla formularza i dla czytającego
  zapisane wartości) i `follow_pause`, które nigdy nie zgłasza wyjątku, bierze ostatnie
  zatrzymanie, to, czy wtyczka teraz grzeje, i zegar, a daje `PauseState`: `status` (`off`,
  `invalid`, `free`, `pausing`), `stopped_at` i `until` (jej koniec, tylko gdy trwa). Jest
  śledzona w każdym kroku, przy sterowaniu włączonym i wyłączonym. Nigdy nie wstrzymuje palenia
  (`free`, gdy grzanie trwa), bierze minuty takie, jakie są teraz (zmiana w przerwie działa od
  razu), a zatrzymanie późniejsze niż teraz — zegar cofnięty, zapisana chwila z przyszłości —
  liczy się od kroku, który je znalazł.
- **Gdzie stoi.** `decide` bierze „grzanie” z kroku, który wyłączył całe grzanie, także drugiego
  obiegu, z jakiejkolwiek przyczyny poza oddaniem sterowania (`_heat_asked`); zatrzymaniem jest
  `LastCommand.stopped_at` (`core/loop.py`), zapisane z poleceniem od razu, a `ControlInputs.restored_stop`
  oddaje je w pierwszym kroku po restarcie, także gdy samo polecenie nie jest przyjęte; brak albo
  nie-liczba czyta się jako brak. W `_want_heat` to wiersz po usterce kotła i przed obiegiem,
  który przechodzi przez limit: wyłączone dla każdego proszącego, także wezwań przeciwmrozowych i
  zaznaczonych obiegów. W okresie rozpoznania zachowane „grzej” trwa. „Włącz” VT w przerwie liczy
  się, jakby nie było zastosowane: nie wynika z niego przytrzymanie „wyłącz” VT (I26) ani
  przytrzymanie przez jego opóźnienie (I23). Roszczenia do wody zostają. Niosą to
  `ControlConfig.least_pause`, `ControlState.pause`, `ControlDecision.pause` i
  `ControlStatus.pause_until`.
- **Co pokazuje na zewnątrz.** `HeldReason.LEAST_PAUSE`, `Reason.LEAST_PAUSE`,
  `CallReason.LEAST_PAUSE` i `NoHeatReason.LEAST_PAUSE`, wszystkie `least_pause`, nad powodami
  limitu i odcięcia; pokazywane jako powód tylko tam, gdzie wstrzymanie trzyma wezwanie.
  `held` kończy się o jedno opóźnienie włączenia VT (`vt_delay_s`, gdy znane i większe od 0) przed
  końcem przerwy; od tej chwili `held` to to, co mówi limit albo odcięcie, a `may_start` zostaje
  fałszem do końca przerwy. Nieznane albo 0: wstrzymane do końca; opóźnienie dłuższe niż przerwa:
  nigdy wstrzymane. „Nie daje ciepła” jest włączone przez przerwę, gdy pokój woła albo prosi, i
  przez opóźnienie VT zaraz po niej. `core/valve_watch.py` liczy czas bez ciepła w przerwie jak w
  opóźnieniu VT po wstrzymaniu; jego ostrzeżenie zostaje limitu.
- **Historia i analizy.** `HoldKind.PAUSE` to chciane ciepło wstrzymane przez przerwę, wśród
  rodzajów, które coś wstrzymują, zachowane także w jej ostatnich chwilach, gdy `held` już minęło,
  a ciepło jeszcze czeka; odczytane z rejestratora jest `shown_pause`, według `reason` czujnika albo,
  gdy powodu nie zachowano, według ustawień. Krok, który zakończył palenie, jest zapisany jak bez
  przerwy (`ControlDecision.without_pause`), więc w analizach przerwa nigdy nie kończy palenia, a
  limit, który to zrobił, zostaje nazwany, w tym jednym kroku także w `reason` czujnika. Czas, w
  którym limit też wstrzymuje chciane ciepło, to `held`; odczytany z rejestratora zostaje
  `shown_pause`. Przerwa palnika jest oceniana jak bez niej, ciepło
  chciane w jej czasie jest wezwaniem (`core/stops.py`), a wezwanie, które wraca po kroku, w którym
  nikt nie wzywał, jest powrotem od razu (`History.wanted_held_again`), ale nigdy prośba obiegu
  innej automatyki (`_called_in_pause`). `Trigger.PAUSE` i
  `Cause.PAUSES` w `core/starts.py`, z liczbą `pause` w podziale i podpowiedzią; `Trigger.HOLD`, gdy
  poprzednie palenie zakończył limit albo trwał on dalej. Dziennik nie opisuje przerw: może ich być kilkadziesiąt na dobę; wstrzymanie
  limitu, które trwa po niej, jest opisane od tej chwili.
- **Ustawienia i narzędzia.** Klucze `least_pause` i `least_pause_min` w sekcji sterowania
  (`control_config.parse_least_pause`, na wzór `parse_valve_guard`: wyłączone albo brak daje
  brak; wartość, którą `pause_problem` odrzuca, zostawia ją włączoną i nieważną, więc nic nie
  wstrzymuje; zgłoszenie `least_pause_invalid_<entry>`, ostrzeżenie, którego nie można naprawić
  przyciskiem, jest zgłaszane lub usuwane przy każdej konfiguracji). Formularz pokazuje je na
  poziomie zaawansowanym po polach limitu, gdy VT pyta decydenta albo jedna jest zapisana, i
  odmawia długości poza 3 do 10 na jej polu (`least_pause_out_of_range`). Czujnik i decydent
  istnieją i rejestrują się też tam, gdzie włączona jest tylko przerwa. Narzędzie stanu asystentów
  podaje `control.least_pause` (`on`, `problem`, `minutes`, `waits`, `ends_at`) i płaski odczyt
  `least_pause_ends_at`; diagnostyka sekcję `least_pause` (`settings`, `problem`, `waits`,
  `ends_at`). `waits` jest brakiem, gdy nie wiadomo.

**Ostatnie zawory trzymane otwarte do zatrzymania pompy (W9; `core/valve_hold.py`,
`valve_writer.py`).** Zamknięcie ostatnich otwartych zaworów jest odłożone do chwili, gdy pompa kotła
stanie, a zapisuje je potem wtyczka; domyślnie wyłączone. Reguły, ryzyko i to, co widzi użytkownik, są
w [zakresie](../specification/scope.md#7-funkcje-według-etapów); ta część mówi, jak to jest zbudowane.

- **Moduły.** `core/valve_hold.py` jest czysty: `follow_run` śledzi palenie i pompę po nim
  (`WaterRun`), `never` podaje, co zabrania trzymania, `may_begin` ocenia zamknięcie, o które prosi VT,
  `ended` mówi, dlaczego trzymanie się kończy (`Cause`), `announced_s` — ile VT ma czekać, a `judge`,
  `write_due`, `written`, `read_back_due` i `stuck` śledzą zamknięcie. `valve_writer.py`
  (`ValveWriter`, jeden na wpis) to **jedyny moduł, który zapisuje zawór pokoju**. Zapisuje wartość
  zamknięcia, o którą prosił VT, do encji otwarcia, a 100 minus tę wartość do encji zamykania, gdy
  zawór ją ma: nigdy otwarcia i nigdy szerzej, niż zawór stoi. Zapisuje tylko zawór, który VT reguluje
  (`regulates_valve`). Gdy w tym czasie zmieniono termostat, notatka znika, a mówi o tym zgłoszenie
  `held_valve_left`, chyba że zawór wskazuje już inny termostat.
- **Pytanie VT.** VT 14 pyta moduł funkcji przed zapisem regulowanego zaworu i czeka 10 sekund.
  `VThermLink.hold_room` daje pokój tak, jak widzi go reguła (`HoldTold`), `valve_entity` — położenie,
  zakres i krok encji, a `thermostats_naming` — które termostaty ją wskazują. Gdy `may_begin` na to
  pozwala, najpierw zapisywana jest notatka (`HoldNote`), a VT dostaje odpowiedź dopiero, gdy jest ona
  na dysku, w 2 s (`STORE_S`): ten zawór zapisze wtyczka, z wartością zamknięcia i czasem
  (`settle_sec`). Od tej chwili VT uznaje zawór za zamknięty. Każdy błąd albo wątpliwość daje brak
  odpowiedzi, a VT zapisuje jak zawsze.
- **Wyścigi.** Ostatnie słowo o zaworze ma VT. Pytanie albo raport, które zawór otwierają, od razu
  zabierają jego notatkę; każdy zapis najpierw szuka notatki, a pytanie czeka na trwający zapis (jedna
  blokada na zawór, najwyżej 8 s, `WRITE_S`). Z dwóch pytań o jeden zawór liczy się nowsze. Zapis, który
  trwał dłużej, może jeszcze dotrzeć: dopóki zawór nie zostanie odczytany albo nie przyjmie na czas
  późniejszego zapisu, otwarcie przez VT jest obserwowane, a gdy zawór czyta się potem jako zamknięty,
  wymienia go `shut_by_us`.
- **Zegar.** Moduł ma własny krok co 10 s (`TICK`), osobny od kroku sterowania. Sterowanie mówi mu po
  każdym kroku, co widziało (`HouseSeen`), a po kroku nieudanym `None`. Sterowanie milczące przez 60 s
  (`SILENT_S`) liczy się jako takie, które nic nie wie, i każde trzymanie się kończy. Sumę pozostałych
  zaworów daje `open_sum` z `core/valve_guard.py`, ta sama co w limicie.
- **W sterowaniu.** `core/controller.py` bierze wezwanie VT i jego opóźnienie włączenia za „wyłącz” VT,
  gdy zawór jest trzymany, każdy pokój jest znany i nie woła żaden poza trzymanymi (`_only_held`,
  `_without_held`), poza okresem rozpoznania. `held` to wtedy `only_held_valves`, w kolejności pod
  odcięciem, a decydent odpowiada VT „nie”. Przytrzymanie „wyłącz” VT (I26) biegnie od tej chwili.
  `core/demand.py` nie liczy pokoju z `valve_held` ani do wezwań, ani do roszczeń do wody. To pokój
  z zaworem trzymanym albo zamykanym krócej niż 10 minut (`held_rooms`); zaworem, który się nie zamknął,
  zajmuje się alarm, a jego pokój liczy się jak każdy inny. Suma limitu liczy zawór z notatką jako
  0 punktów (`Opening.held`), ale reguła 3 minut nie liczy go jako zamkniętego. Bez limitu trzymanie nie
  zaczyna się obok pokoju, którego stan nie jest znany; z limitem może. Historia
  zapisuje ten czas jako `idle`, bo nie jest wstrzymane żadne chciane ciepło.
- **Start, zatrzymanie i awaria.** Notatki są we własnym magazynie ([6](#6-stan-trwały)). Przy starcie
  są wczytywane; zgłoszenie o zaworze, który mógł zostać otwarty, zostaje, aż zniknie jego notatka, bo
  zawór czyta się jako zamknięty albo został ruszony. Każda jest załatwiana, także
  przy wyłączonej opcji: zawór jest zamykany, chyba że VT chce go otwartego, według udziału, który VT
  zastosował, albo tego, o co ostatnio prosił (`last_asked`); gdy nie wiadomo ani jednego, ani
  drugiego, zamykany jest po dłuższym z dwóch: `SHARE_WAIT_S` i cyklu pokoju z minutą. Przy wyładowaniu
  i przy zatrzymaniu Home Assistanta zamknięcie każdego trzymanego zaworu jest zapisywane jeszcze raz,
  w 5 s (`STOP_S`), a notatki zostają, więc następny start odczytuje każdy zawór.
- **Co pokazuje na zewnątrz.** Czujnik binarny `valve_held` („Zawór trzymany otwarty”; atrybuty `rooms`,
  `valves`, `zones`, `since`, z których `zones` nie jest zapisywany), obecny, gdy opcja jest włączona,
  a VT pozwala trzymać zawór, albo gdy została notatka. Jest włączony dla zaworu trzymanego albo
  zamykanego na czas (`HeldShown.for_pump`), nie dla takiego, który się nie zamknął. Dalej alarm
  sterowania `VALVE_NOT_CLOSED` (`alarm_valve_not_closed`, atrybuty `rooms`, `valves`; bez reakcji, bez
  zatrzasku), oceniany także przy wyłączonym sterowaniu; zgłoszenia `valve_not_closed`,
  `valve_shut_late` i `held_valve_left` (część 6); rodzaje dziennika `valve_hold` i `valve_hold_end`,
  drugi z przyczyną, jedna para na pokój, od pierwszego trzymanego zaworu do ostatniego puszczonego.
  Strona opisuje pokój słowami „otwarty dla pompy”. Narzędzie stanu asystentów podaje
  `control.hold_last_valves` (`on`, `can_act`, `cannot_act_because`,
  `held_count`, `held` oraz `not_held` i `not_held_count`),
  narzędzie pokoi `held_open` przy każdym pokoju (puste, gdy nie wiadomo), a diagnostyka sekcję
  `valve_hold` (`on`, `vt_lets`, `valves`, `shut_by_us`, `not_held`). **Dlaczego zawór nie był
  trzymany (W68):** dla każdego zaworu, który VT zamknął sam przy włączonej opcji, `ValveWriter`
  zachowuje ostatnią przyczynę (`NotHeld`: pokój, zawór, `Cause`, którą dało `may_begin` albo
  `never`, i kiedy); znika, gdy zawór jest trzymany, jego pokój odchodzi albo opcja jest wyłączona
  (`not_held`). Słowa dają teksty strony `journal.valve_not_held_<kod>` i
  `journal.valve_hold_end_<kod>`. Termometr pokoju, który od startu wtyczki się nie zgłosił, nie ma
  zaufania (`room_trusted`), więc przyczyną jest `not_trusted`, dopóki się nie zgłosi. Nic z tego nie
  zmienia tego, co jest zapisywane do zaworu.
- **Ustawienie.** `hold_last_valves` w sekcji sterowania, flaga; wszystko poza `true` czyta się jako
  wyłączone. Formularz pokazuje je tylko tam, gdzie VT pozwala trzymać zawór (`vt_holds_valves`, od
  VT 14; `hold_shown`). Zapisane jako włączone jest wtedy widoczne na obu poziomach, cokolwiek innego
  zachodzi, żeby dało się je wyłączyć. Inaczej jest widoczne na poziomie zaawansowanym, gdy nie
  zaznaczono obejścia, a jakiś pokój ma odpowiedni zawór (według obiegów `holding_rooms` w `control.py`)
  albo VT nie przekazał żadnego pokoju. `hold_notes` mówi, dlaczego nic nie robi (`hold_note_bypass`,
  `hold_note_no_flame`, `hold_note_no_room`) albo działa rzadko i które pokoje pomija. To, co zapisano,
  zostaje, gdy jest ukryte. Włączenie, gdy VT nie przekazał żadnego pokoju, przy pierwszej konfiguracji
  albo podczas przeładowania VT, jest odrzucane (`hold_last_valves_no_rooms_yet`).

**Pilnowanie stref (`core/zone_watch.py`, `follow_zones`).** Okres rozpoznania po starcie
(najwyżej 10 minut), okres przejściowy każdej strefy i przypadek, gdy wszystkie strefy są
nieznane. Od W32 zapisuje też, od kiedy każdy pokój, o którym VT nic nie podaje, taki jest, gdy
znany jest inny pokój (Q1): zgłoszenie `rooms_silent` nazywa je po 10 minutach, tylko
informacyjnie.

**Zabezpieczenia (`core/guards.py`, `plan_write`, `classify`).** Co naprawdę może zostać
zapisane, o cokolwiek prosi sterownik: nic do trwałej pamięci kotła, ogranicznik częstości
zapisów, powtórzenia tam, gdzie wartość wygasa. Oceniają odczyt zwrotny i przypisują zmianę,
której wtyczka nie zrobiła, do utraconego polecenia, wartości ignorowanej od początku, wartości
przyciętej albo innego sterownika.

**Ciepła woda dla sterowania (`core/stuck_draw.py`, `judge_draw`).** Gdy ciepła woda leci,
zabezpieczenia, obserwacja oddania i „brak oznak, że kocioł grzeje” niczego nie oceniają.
Sterowanie czyta ciepłą wodę przez `draw_now`: jak `dhw_now` monitora —
„c.w.u. aktywna”, a bez niej płomień przy wyłączonym „c.o. aktywne” —, ale ciąg odczytany jako
włączony bez przerwy przez ponad 2 h (`STUCK_DRAW_S`; odcinek nieznany nie przerywa, odczyt
„wyłączone” kończy), z początkiem z historii, nie jest poborem. Ostrzeżenie wskazuje sygnał
(`hot_water_signal_stuck`, `heating_signal_stuck_off`), dopóki raz nie zrobi odwrotnie. Zawór
mieszający prowadzony przez wtyczkę ocenia ciepłą wodę własnym znacznikiem (`_dhw_run_since`,
20 minut wiary, najwyżej 2 godziny; zob. wyżej „Zawór, gdy grzeje się ciepła woda”),
a nie tym modułem.

**Przekaźnik (`core/relay.py`).** Kocioł wł./wył. przełączany przekaźnikiem: co jest do niego
zapisywane, co znaczy zgłaszany przez niego stan i czy kocioł pokazuje, że grzeje.

**Oddanie sterowania (`core/hand_back.py`).** Dowody oddania sterowania: co świadczy o
zwolnieniu, kiedy stała trzecia wartość oznacza, że cel trzyma inny sterownik, i kiedy zmiana
celu dwuwartościowego jest utraconym poleceniem. Jednostka sterowania zapisuje trzy części i
ponawia, aż zostaną potwierdzone.

**Moduły zapisu (`transport/writers.py`).** Jedyny kod, który zapisuje własne polecenia kotła: encja
do zapisu, OTGW przez `opentherm_gw` z HA, firmware OTGW przez MQTT albo przekaźnik. Dwa inne moduły
zapisują własne encje: `mixing_drive.py` (zawory mieszające) i `heat_now_return.py` (wartość, którą
usunięte „grzej teraz” jeszcze zwraca). Każdy moduł zapisu zna usługi, które może wywołać (test
sprawdza listę); nieudany zapis zgłasza `WriteError` i nigdy nie jest uznawany za wykonany. Odczyt
kotła jest w `transport/entities.py`, który niczego nie zapisuje.

**Konfiguracja (`config_flow.py`, `config.py`, `control_config.py`).** Formularze konfiguracji
i opcji oraz opcje sterowania jako obiekty rdzenia, z blokadami, które nie pozwalają ruszyć
sterowaniu. Oba przepływy to jedno menu sekcji; sterowanie to cztery jego pozycje, każda jako
jeden formularz — urządzenie sterujące, temperatura wody z kotła (mieści też tempo spadku, `fall_k_per_min`, gdy `config_flow.fall_applies` tak mówi), połączenie z
Versatile Thermostat, ustawienia na kocioł, który nie słucha (`CONTROL_ITEMS`) —, każda pokazana tam, gdzie ma zastosowanie, i otwierana
po sprawdzeniu ścieżki zapisu (`_control_path`). Formularz pokazuje się ponownie z polami, które
odsłoniła odpowiedź (`entity_form_fields`, `relay_form_fields`); wartość ukrytego pola zostaje. Sterowanie czyta swoją sekcję z dołożonymi tematami MQTT połączenia i odczytami
zwrotnymi z sygnałów (`with_boiler_inputs`): każda wartość jest zapisana raz. Pokoje są z VT
(I12.11): opcje trzymają tylko to, jak należą do obiegów. Przy jednym obiegu wszystkie pokoje są
jego, a zapisuje on tylko, które pokoje mają podłogówkę i konwektory. Przy kilku każdy obieg
wymienia zasilane pokoje, a z nich te z podłogówką i z konwektorami, a z pokoju zasilanego tylko
w części — jego urządzenia (`devices`, według pokoju; formularz przypisuje każde urządzenie do
pokoju przez `vtherm_link.room_devices`); tylko tak pokój może być w dwóch obiegach.
`config._zones` czyta to przypisanie, a `Installation.with_rooms` łączy je z pokojami, które VT
przekazuje, przy każdym odświeżeniu i kroku sterowania. Stała czasowa średniej temperatury
zewnętrznej jest odczytywana ze wszystkich pokoi domu (`control_config.house_emitters`, I28.2),
jedna wartość dla każdej krzywej. Obieg za zaworem mieszającym prowadzonym przez wtyczkę (I28.1)
zapisuje `mixing_target` (`fixed` albo `curve`, domyślnie `curve`), `mixing_temperature`
(20–70 °C), `mixing_slope` (0,2–4,0; zapisywane przy zapisie obiegu z jego pokoi:
0,5, gdy wszystkie mają podłogówkę, w przeciwnym razie 1,2) i `mixing_shift` (od −15 do 15 K, 0,
gdy nic nie zapisano) — oba zmieniane na stronie, nie w formularzu obiegu (I28.9) —,
`mixing_drive` (`target` albo `position`, domyślnie `target`), `mixing_target_entity` albo
`mixing_valve_entity` oraz `floor_limiter`; jego `max_flow` i `flow_entity` — czujnik wody
zmieszanej — są wymagane. Bez migracji: wpisy zapisane wcześniej zachowują obiegi takie, jakie
były. Formularz odrzuca braki i pomyłki (`config_flow.circuit_mixing_error`: czujnik będący
zasilaniem samego kotła, encja w innej roli, encja temperatury zadanej, która nie przyjmuje
temperatury albo niczego nie wyższego niż maksimum, zawór, który nie przyjmuje położenia od 0 do
100 %); `control_config.mixing_blockers` blokuje sterowanie na tym samym dla opcji, które
docierają do wtyczki z pominięciem formularza (`mixing_incomplete`,
`mixing_entity_in_two_roles`, `mixing_floor_limiter_not_confirmed`), a `mixing_on_relay` na
ścieżce przekaźnika. `control_config.mixing_margin_short` znajduje obieg mieszany, którego
maksimum plus jego zapas jest wyższe niż granica wody kotła; jednostka sterowania podnosi ostrzeżenie
`mixing_margin_short_<entry>_<circuit>` przy swoim starcie i usuwa je przy zatrzymaniu. `repairs.py` zawiera przepływy napraw (na przykład potwierdzenie oddania kotła
zrobionego ręcznie) oraz zgłoszenie `room_cannot_call` (I22.17,
`core/zone_call.rooms_cannot_call`; I24.3: jedno na pokój): pokój, dla którego kocioł centralny VT
nigdy sam nie wzywa kotła przy żadnym z jego progów, gdy czekał 3 godziny przy pełnym
zapotrzebowaniu w ostatnim tygodniu, bez opóźnienia aktywacji VT (`CANNOT_CALL_WAIT_S`,
tymczasowo), z czasem czekania, progami VT oraz mocą i urządzeniami pokoju; zostaje bez zmian, gdy
któryś próg jest nieznany albo VT nie przekazał jeszcze pokoju, i znika, gdy pokój może wezwać
kocioł, zostanie odznaczony albo usunięty. Wtyczka niczego nie zmienia w VT. Gdy Zone Boiler Demand
ma wpis konfiguracji, który nie jest wyłączony (`vtherm_link.zone_boiler_demand_set_up`, także pod
pierwszą nazwą `vtherm_fine_grained_demand`), żaden pokój nie jest oceniany, zgłoszenia znikają, a
przyczyna częstych startów `vt_setup` staje się `vt_calls` (`core/starts.without_thresholds`). Pokój
oznaczony jako za mały na samodzielne grzanie nie jest oceniany, a jego zgłoszenie znika, gdy limit
otwartych zaworów ma wybraną blokadę (`ControlUnit.small_rooms`); dane o częstych startach podają przy nim
odpowiedź `marked`.

Także w konfiguracji:

- `core/installation.py` — instalacja: jeden kocioł, jego obiegi i pokoje na każdym obiegu. Opcje
  trzymają tylko przypisanie pokoi do obiegów, a `Installation.with_rooms` łączy je z pokojami,
  które VT podaje teraz.
- `core/parameters.py` — parametry fizyczne, każdy ze źródłem i pewnością: wpis użytkownika zawsze
  wygrywa, inaczej najlepiej dopracowana, dość pewna ocena (nauczona, potem zmierzona, potem
  domyślna dla klasy). Wartość odczytana z integracji kotła jest tylko podpowiedzią, dopóki
  użytkownik jej nie potwierdzi.
- `device_template_loader.py` — raz na uruchomienie czyta pliki urządzeń, które dostarcza wtyczka,
  i je sprawdza; plik, który tego nie przejdzie, nie jest używany, a zgłoszenie naprawy go nazywa.
- `core/device_template.py` — reguły, które musi spełniać plik urządzenia, i sprawdzony plik jako
  obiekt tylko do odczytu: jego protokół, zachowanie i drogi do niego.
- `settings_state.py` — wiersz otwierający ekran ustawień: co wtyczka widzi teraz, zbudowany z tego,
  co działająca wtyczka już ma; nie ma go tam, gdzie wtyczka nie działa.
- `changed_defaults.py` — wartości domyślne, które zmieniły dowody: przy migracji wpisu zapisana
  wartość równa dawnej domyślnej jest usuwana, więc działa nowa domyślna; każda inna wartość
  zostaje, a zgłoszenie naprawy prosi użytkownika o jej przejrzenie.
- Limit otwartych zaworów (W61): klucze `valve_guard`, `valve_guard_start`, `valve_guard_stop`,
  `valve_guard_opening_min` i `valve_guard_wait_min` w sekcji sterowania oraz `own_way` i
  `own_way_entity` w obiegu prowadzonym przez inną automatykę (pole „Ma własną drogę dla wody” i
  encja mówiąca, czy ta droga jest otwarta; encja liczy się tylko z zaznaczonym polem, jest
  śledzona przy zmianie nazwy i wymieniana przy usunięciu). `control_config.parse_valve_guard`
  czyta je bez wyjątku: wyłączone lub brak daje brak limitu; brakująca liczba dostaje wartość
  domyślną; wartość, którą `guard_problem` odrzuca, zostawia limit włączony i nieważny, więc nic nie
  wstrzymuje, a zgłoszenie do naprawy `valve_guard_invalid` (ostrzeżenie) ją wskazuje, dopóki nie da
  się jej użyć. Wszystko domyślnie wyłączone lub puste, więc bez migracji i bez powiadomienia.
  W formularzu `valve_guard` to lista dwóch odpowiedzi, `alarm_only` i `hold_and_alarm`
  (`GUARD_CHOICES`), zapisywanych jako wyłączone i włączone. Jest pokazany tam, gdzie jest odcięcie zewnętrzne, a działający VT pyta decydenta
  (`boiler_decider.vt_asks_decider`, przez publiczny interfejs `vtherm_api`), albo gdy zapisano
  limit jako włączony; to, co zapisano, zostaje, gdy jest ukryte. Formularz odrzuca, przy każdym
  polu, to, co nazywa `guard_problem`, oraz samą odpowiedź `hold_and_alarm` tam, gdzie żaden pokój nie potrafi
  podać otwarcia (własnym tekstem, zanim VT przekazał jakikolwiek pokój); nazywa, bez odrzucania,
  pokoje, które nie sięgną sumy startu, pokoje, które nigdy nie podają otwarcia, cykl VT nie dłuższy
  niż czas otwierania, który czas otwierania obowiązuje, obiegi, które proszą przez encję i nie mają
  zaznaczonego pola, oraz czekanie za krótkie dla czasu otwierania
  (`advised_wait_min`: ten czas i 7 minut, od 10 do 15). Mówi też, gdzie alarm o małym przepływie nie
  może przyjść: brak sygnału pompy albo aktywnego grzania, pokoje, które nigdy nie podają otwarcia,
  ciepła woda bez sygnału; oraz gdzie nie potrzeba żadnego z nich: obejście.
- Pokoje za małe na samodzielne grzanie (W66): `valve_guard_small_rooms`, lista encji klimatu, oraz
  pokoje, które zachowują limity blisko zamarzania (W67): `valve_guard_frost_kept`, też lista, na
  początku pusta, w sekcji sterowania. Nigdy nie czynią limitu nieważnym: wpis, którego Home Assistant
  nie przyjąłby jako identyfikatora encji, jest pomijany i tylko trafia do logu (`unusable_small_rooms`,
  dla obu list). Ustawia się je w pozycji menu `room_limits` („Pokoje i limity”), zaraz po „Trybie
  sterowania”, w obu przepływach, pokazanej tylko tam, gdzie sterowanie jest dostępne, a blokada
  zapisana (`control_item_shown`); ukryte zostają zapisane. Jej dwa pola to listy pól wyboru
  (`SelectSelector`, `multiple`, tryb listy, posortowane według nazw pokoi): `valve_guard_small_rooms`
  oraz `valve_guard_frost_rooms`, w której zaznaczone są wszystkie pokoje, które formularz
  zaproponował, oprócz zapisanych wyjątków; zapisywane jest przeciwieństwo drugiej listy, więc pokój,
  który VT przekaże później, zdejmuje limity. Przepływ pamięta, co zaproponował: pokój, który VT
  przekaże między formularzem a odpowiedzią, nigdy nie staje się wyjątkiem, a zapisany wyjątek, którego
  nie zaproponowano, zostaje. Zapis ze strony wysyła wybory, które pokazała (`offered`). Formularz
  odrzuca listę małych pokoi, która nie zostawia innego pokoju kotła, który podaje otwarcie
  (`valve_guard_small_rooms_never`), chyba że nic nie zmieniono. Gdy nie ma pokoi do zaproponowania,
  formularz mówi to i niczego nie zmienia. Przy włączonej blokadzie pokój z listy jest śledzony przy
  zmianie nazwy; usunięty jest wymieniany w zgłoszeniu tylko dla listy małych pokoi. Bez migracji.

**Korekta komfortu jest niedostępna** (decyzja właściciela z 2026-12-08): ograniczona nauka ponad
krzywą z zasady 13, z obniżeniem pod krzywą. Jej kod jest nieaktywny za przełącznikiem
`COMFORT_CORRECTION_OFFERED` w `control_config.py`, czytanym przez `comfort_correction_offered()`;
jej testy włączają ją przez fiksturę `comfort_correction_offered` (`tests/conftest.py`), a
migracja wpisu do wersji podrzędnej 34 zapisuje „włączona” jako wyłączoną. Nie spełnia swoich
celów i może zostać usunięta albo zastąpiona; zdecyduje osobna analiza.

### Strona: pliki i rejestracja

Strona „Smart Boiler”
([`plan-i10-boiler-page.md`](../../en/development/plans/plan-i10-boiler-page.md)): `frontend/` to
jej źródło; `npm run build` w tym katalogu zapisuje moduł, który wtyczka udostępnia, do
`custom_components/vtherm_smart_boiler/frontend/` — a obok niego moduł VTherm Dashboard (sekcja 2)
—, razem z licencjami pakietów zawartych w każdym z nich. Te pliki są w repozytorium, więc HACS je
instaluje; CI buduje je ponownie i zgłasza błąd, gdy się różnią. Są tam też teksty strony
(`frontend/translations/`, angielski to źródło): czyta je strona, a `panel.py` nazywa stronę w menu
bocznym **Smart Boiler** (`SIDEBAR_TITLE`), tak samo w każdym języku — frontend Home Assistanta
pokazuje nazwę własnej strony integracji tak, jak ją dostał, więc przetłumaczona nie mogłaby iść za
profilem każdego użytkownika (właściciel, 2026-12-08). To, co mówią już encje wtyczki — nazwy
alarmów i sygnałów, powody diagnozy, skąd pochodzi wartość budynku — strona bierze z własnych
tłumaczeń wtyczki (`translations/`), które Home Assistant podaje jej w języku użytkownika
(`hass.loadBackendTranslation("entity", …)`), więc każde jest zapisane raz. `panel.py` udostępnia
pliki i dodaje stronę do menu bocznego przez `panel_custom` Home Assistanta; ustawienie „Strona
Smart Boiler w menu bocznym” (`sidebar_page` w Ogólne opcji, domyślnie włączone; do 2026-12-05
przełącznik na urządzeniu wtyczki, którego wybór przenosi migracja do wersji pomocniczej 32) ją
zabiera i przywraca — zapisane samo, od razu, bez przeładowania (`NOT_RELOADED`).

Strona zostaje na czas przeładowania — zabrana, wyrzuciłaby oglądającego ją użytkownika z błędem;
start rejestruje ją ponownie w jednym kroku — i znika z wyłączonym albo usuniętym wpisem (F17 z J4).
Jej nazwa i ikona są stałe (I15.4): bez ustawienia, kolejność i ukrywanie należą do Home Assistanta.
Nadpisania zapisane przez `frontend/update_panel` Home Assistanta wygrywają z nimi, klucz po kluczu.

Póki wpis działa, `panel.py` każe też Home Assistantowi wczytywać ten sam moduł na każdej stronie
(`frontend.add_extra_js_url`, zabierane przy wyładowaniu, starszy adres zastępowany po
aktualizacji), więc części przeglądu są w wyborze kart jako pięć kart — stan i kafelki, schemat,
krzywa, ostatnie 24 h, modulacja palnika — każda to własna część strony (`frontend/src/cards.ts`),
bez ustawień: każda sama znajduje działający wpis przez `vtherm_smart_boiler/installation`. Gdy
frontend Home Assistanta nie działa, nic nie jest rejestrowane.

### Strona: zasady rysowania

Strona nie czyta niczego z VT i nie pokazuje pokoi
([`plan-i12-vtherm-api.md`](../../en/development/plans/plan-i12-vtherm-api.md), decyzja 6): kafelek
pokoi pokazuje własną liczbę wtyczki, **Wołające o ciepło** (`demand_count`, przez `core.demand.zone_calls`), z odnośnikiem do
strony VT w ustawieniach dla administratora; schemat, stan z płomieniem i słowa o obiegach biorą
wszystko z jednej czystej funkcji, `boiler-now.ts`, która czyta stany raz.

Każdy sygnał wskazany przez użytkownika (płomień, ciepła woda, c.o., pompa) czyta jako włączony,
wyłączony, nieznany albo niewskazany; sygnał, którego brak, który nie ma stanu on ani off, który
dzielą dwa sygnały albo który — tylko teraz — **Problemy z sygnałami** nazywają nieaktualnym lub
niedostępnym, jest nieznany, nigdy włączony ani wyłączony. Dla chwili z przeszłości **Problemy z
sygnałami** nie są czytane, bo zawsze dotyczą dzisiaj.

Palnik grzeje tylko tam, gdzie mówią o tym płomień i własne tryby kotła: samo **Wezwanie do
grzania** (`boiler_called`) nigdy nie robi z niego grzejącego, a przy zgaszonym płomieniu rysuje się
wezwany i czekający. Woda jest rysowana jako podgrzana tylko, gdy palnik grzeje, a w ruchu, gdy
palnik pali (do strony ogrzewania, gdy grzeje, do zasobnika, gdy grzeje ciepłą wodę); przy wybranym
sygnale pompy tak, jak mówi sygnał (wyłączony albo nieznany: nic się nie rusza).

Do obiegu woda wchodzi według atrybutu tego czujnika `calling_circuits` — obiegi wołających pokoi,
zapisywane w recorderze, w przeciwieństwie do samych pokoi (`calling_zones`), więc ostatnie 24 h je
odtwarzają — a to, który rodzaj grzejnika w nim wziął wodę, według jego atrybutu `calling_emitters`,
też zapisywanego: mapy obiegu na rodzaje `floor`, `radiator` albo `unknown` (pokój w więcej niż
jednym obiegu albo zasilany tylko częścią swoich urządzeń). Gdy `calling_emitters` brak (historia
sprzed jego zapisu) albo jest błędny, strona czyta `calling_zones`, jeśli je ma, inaczej zostawia
gałąź nieznaną; nazwa, której nie ma w `calling_circuits`, nigdy nie otwiera obiegu.

Ostatnie 24 h czytają z recordera historię tylko sygnałów kotła, własnych encji wtyczki i pogody.

Node.js instaluje `scripts/bootstrap_node.sh` do `.tools/node/`.

### Strona: polecenia WebSocket

`websocket_api.py` to to, co czytają strona, karty i VTherm Dashboard: dziesięć poleceń WebSocket
tylko do odczytu, dla każdego zalogowanego użytkownika, każde odpowiada z działającego wpisu
(inaczej błąd `not_running`):

- `vtherm_smart_boiler/installation` — kocioł, obiegi z ich pokojami i grzejnikami (strona rysuje
  grzejniki; identyfikatory pokoi służą sprawdzeniu J4), temperatura powrotu, poniżej której kocioł
  kondensuje, dla jego źródła ciepła (`boiler.condensing_return`, I22.9: rysują ją kafelek i
  Przegląd), encja wybrana dla każdego sygnału, własne elementy sterujące ciepłą wodą użytkownika
  (I14.20), encje wtyczki według klucza wraz z funkcją, do której należy każda z nich
  (`features_of`, F39: zakładka Stan pomija alarm, którego funkcję czujnik Funkcje pokazuje teraz
  jako `inactive`, tak jak polecenie alarmów), i ustawienia krzywej;
- `vtherm_smart_boiler/curve` — punkty krzywej dla ustawień w użyciu albo dla wartości roboczych,
  bez zapisu, z `core/curve_view.py` (krzywa przy temperaturze pokojowej w użyciu, potem limity, tak
  jak decyduje sterowanie przed potrzebą obiegu i rampą), ze sprawdzeniami z ustawień według ich
  kluczy tłumaczeń;
- `vtherm_smart_boiler/days` — podsumowania dni w zapisanej postaci, razem z gazem na stopniodzień z
  ostatnich 12 tygodni liczonym przez `core/weekly.py` (tydzień bez gazu w którymś dniu nie ma
  wyniku, zasada monitora; brak też poniżej 14 stopniodni; każdy z pasmem 95 %, `low` i `high`, z
  rozrzutu linii dni obserwowanych sygnatury, a bez niej dni pod sterowaniem, z rozrzutem tygodnia
  liczonym z powiązania dni), sygnaturą energetyczną dopasowaną przez `core/signature.py` — gaz na
  grzanie każdego dnia na 24 h wobec jego średniej temperatury zewnętrznej, osobno dni tylko
  obserwowane i dni pod sterowaniem, linia każdej grupy przez jej dni grzania (zimniejsze niż próg
  grzania w użyciu, z gazem na grzanie) według zasad dopasowania budynku (`core/building.py`: liczba
  dni, rozrzut temperatur, więcej gazu w zimniejsze dni, R²) albo powód jej braku, i obie porównane
  w środku temperatur, które obie obejmują, każda z zakresem 95 % poszerzonym na dni ze sobą
  powiązane (`core/regression.py`), zmiana z jej zakresem i to, czy zakresy się rozchodzą (`shown`;
  gdy zachodzą na siebie, strona mówi, że różnicy nie widać) — oraz z jednostką licznika gazu (bez
  licznika żadną: gaz jest wtedy szacowany w jednostce danych gazu kotła); każdy dzień zapisany od
  I10.7 trzyma swoje starty grzania godzina po godzinie od swojego początku (`hourly_starts`, 23
  albo 25 godzin przy zmianie czasu), które strona umieszcza na ich godzinach zegarowych; dni
  zapisane wcześniej ich nie mają i nadal są czytane.
  Sygnatura jest dopasowana tylko na dniach źródła gazu w użyciu; pasmo tygodni trzyma każdy dzień,
  jak zawsze, z własnej sygnatury. Odpowiedź ma też: `gas_source`, skąd jest gaz dni — `meter`
  (licznik), `modulation` (szacunek z modulacji i obu stawek gazu), `none` (zużycie gazu włączone,
  a nic go nie zasila), `off` (zużycie gazu wyłączone) albo `not_offered` (kocioł olejowy:
  ustawienia nie mają pól gazu); tekst jednostki na stronie idzie za nim, więc licznik, którego
  jednostki teraz nie znamy, nie jest nazywany szacunkiem; `gas_rates_offered`, czy ustawienia w
  ogóle mogą zaproponować stawki gazu (nie dla kotła elektrycznego ani olejowego, ani dla
  przekaźnika, który nic innego nie czyta; paliwo, którego nie podano, zostawia je); w `signature`
  `left_out`, dni, które byłyby pokazane, gdyby nie ich źródło gazu, a dla każdej grupy
  (`observing`, `control`) `days` i `spread_k`, jej dni grzania i o ile kelwinów różnią się ich
  temperatury zewnętrzne (`null` bez żadnego dnia), z czego strona mówi, czemu grupa nie ma linii;
  oraz dla każdego dnia `unseen_hours` (godziny dnia, w których płomień był znany krócej niż w
  90 %, więc strona odróżnia godzinę bez startów od godziny bez danych; `null` w dniu zapisanym
  wcześniej) i `gas_key`;
- `vtherm_smart_boiler/burns` — palenia z ostatniej analizy monitora tak, jak je sklasyfikował
  (ogrzewanie, ciepła woda, nieznane), więc strona rysuje palenia samego monitora; ze `start` i
  `end` (I18.1) zamiast nich palenia z zakresu czasu strony, w obrębie 8 dni historii wtyczki i
  nigdy dalej niż teraz, wyliczone poza pętlą zdarzeń według tych samych reguł (`core/daily.py`
  `summarize_window`), z użytym oknem, jego paleniami ogrzewania policzonymi tak, jak liczy je
  podsumowanie dnia, i kafelkami karty Palnik, każdy funkcją własnego czujnika; okno odwrócone,
  dłuższe niż historia albo poza nią jest odrzucane z własnym kodem, który strona podaje własnymi
  słowami. Przy kilku dniach karta Palnik czyta podsumowania dni (`vtherm_smart_boiler/days` z
  `since`) i dzisiejsze palenia do tej chwili (I18.4);
- `vtherm_smart_boiler/journal` — dziennik (zob. [Stan trwały](#6-stan-trwały)), od podanej chwili,
  jeśli ją podano;
- `vtherm_smart_boiler/hot_water` (I14.20) — ładowania ciepłej wody kotła tak, jak
  `core/hot_water.py` czyta je z historii „ciepła woda aktywna” i temperatury ciepłej wody: ostatnie
  zakończone, trwające teraz, te od północy strony z ich czasem, a przy zasobniku różnica startu z
  ostatnich 10 ładowań z widzianym początkiem (ich mediana, od 3);
- `vtherm_smart_boiler/hot_water_request` (I22) — prośba o ciepłą wodę tak, jak podaje ją
  `hot_water_request.py`: czy typ kotła ją ma (`available`), czy jest włączona, kiedy ją złożono i
  do kiedy trwa (`asked_at`, `until`, `limit_s`), dlaczego naciśnięcie byłoby teraz odrzucone
  (`refusal`: `no_hot_water`, `already_on`, `charging`) i jak skończyła się ostatnia (`last`:
  `asked_at`, `ended_at`, `outcome` — `charge_started`, `no_charge`, `unknown`, `cut_by_stop` — oraz
  `charge_at`);
- `vtherm_smart_boiler/alarms` (Overview VTherm Dashboard, sekcja 2) — alarmy włączone teraz tak,
  jak widzi je dziennik (`journal.observed`), alarmy nad ostrzeżeniami, każdy ze swoją encją,
  powodem, dla którego jest utrzymany, albo tym, co znalazł, swoim progiem w jednostce Home
  Assistanta, chwilą, w której się włączył, i dowodami; alarmy, których nie da się teraz ocenić —
  bez tych, których funkcja jest nieaktywna z powodu ustawień albo tego, co pokoje podają teraz
  (F37) —, a dla trendu wśród nich, któremu brakuje próbek, czego mu brakuje (`shortfalls`, według
  klucza: `window` — `recent` albo `baseline` —, `samples`, `needed` i `hours` okna ostatniego;
  I31.10; encja alarmu pokazuje to samo jako `samples`, `samples_needed`, `samples_window` i
  `samples_hours`); oraz sześć punktów kontrolnych — łączność z kotłem, sygnały, własna usterka
  kotła, ciśnienie wody, stan sterowania, diagnoza kotła —, każdy `ok`, `problem`, `off`,
  `not_set_up` albo `unknown`, nigdy `ok`, gdy jakieś wejście jest nieznane; kody diagnozy to jej
  werdykt, a przy „warto się przyjrzeć” po nim kody znalezionych problemów (I31.2); kody
  sterowania to jego tryb, a po nim blokady, gdy jest `not_allowed`, albo alarmy, które je
  zatrzasnęły, gdy jest `handed_back` — jedno i drugie to `problem`, tak jak każdy własny alarm
  sterowania, poza samym startem Home Assistanta, który jest `unknown`; `off`, gdy jest wyłączone i
  nie ma własnego alarmu: nic nie jest tam oceniane, czego wtyczka już nie ocenia;
- `vtherm_smart_boiler/zone` (widżet termostatu w panelu) — jeden z termostatów VT według jego wpisu
  konfiguracji (`vt_entry_id`, `thermostatId` podawany przez panel), jego encja klimatu znaleziona w
  rejestrze encji Home Assistanta (`vtherm_link.thermostat_of_entry`): jego rola dla wtyczki
  (`room`, `outside`, `parent`, `unknown`); dla pokoju, z ostatniego spojrzenia wtyczki, czy woła o
  ciepło, jego obiegi z tym, czy jest w nich strefą krytyczną, jego niedobór w kelwinach (brak, gdy
  jego temperaturze się nie ufa) i jego okno (`open`, `closed` albo `warming_back`, póki zasada okna
  go jeszcze trzyma); w domu, w którym ktoś ma własną wodę, także `room_waters` (jedna pozycja na
  grupę, do której pokój należy: `group`, `choice`, `own_setpoint`) i `water_source` (`water_basis`,
  `water_groups`, `water_rooms` i `water_unknown_rooms` ze Stanu sterowania, `None`, gdy sterowanie
  nie mówi), żadne z nich dla pokoju celowo zostawionego poza kotłem (W32,
  `websocket_api.room_water_view`); dla takiego, którego kocioł centralny VT nie liczy, czy
  użytkownik celowo zostawił go poza kotłem (I14.8); dla nadrzędnego — termostaty, którymi steruje;
- `vtherm_smart_boiler/gateway` (W29) — jak często restartował się interfejs kotła: `at` i
  `gateway`, grupa „Interfejs kotła” w postaci własnych danych kotła (`state`, `readings`,
  `facts`, `lists`, `notes`; `gateway_health.py`), albo `null`, gdy jednostka prowadząca
  sterowanie nie śledzi wskaźnika restartu. Fakty: `restarts_24h`, `restarts_7d` (`null`, gdy
  wskaźnika nie da się odczytać), `more`, `last_restart` i `since`. Obok `ignition`, własne
  liczniki kotła w tej samej postaci, albo `null`, gdy nie wskazano ani nieudanych startów palnika,
  ani za słabego sygnału płomienia: odczyt każdego wskazanego licznika (`signal`, `state`, `value`,
  `reported_at`), fakty `failed_ignitions_24h`, `failed_ignitions_7d`, `flame_losses_24h` i
  `flame_losses_7d` (`null`, gdy nieznane, nigdy 0 w zamian) i uwagi `counted_since` oraz `zero`,
  każda ze swoim `signal`. Karta „Kocioł i jego interfejs” w części „Diagnostyka” zakładki Analizy
  pyta o to co 60 sekund, dopóki jest otwarta;

oraz dwa zapisy, tylko dla administratora:

- `vtherm_smart_boiler/hot_water_request/start` składa prośbę o ciepłą wodę ([Cykl
  życia](#5-cykl-życia)) — odpowiada `refused` (kod albo `null`, gdy prośba jest włączona) z
  widokiem i niczego nie zapisuje do kotła —,
- a `vtherm_smart_boiler/curve/save` zapisuje nachylenie i przesunięcie krzywej, te każdego obiegu
  mieszającego z własną krzywą (`circuits`: według ID obiegu, `mixing_slope` i `mixing_shift`; pola
  formularza `mixing_slope.<id>`, I28.9) oraz, na poziomie zaawansowanym, rampę i odstęp decyzji
  (I14.12) **przez własne ustawienia wtyczki** — uruchomione z danymi strony otwierają własny
  formularz strony, którego nie pokazuje żadne menu, wypełniony zapisanymi wartościami i zmianami,
  potem „Zapisz i zakończ” — więc każde sprawdzenie i sam zapis z przeładowaniem są tych ustawień;
  wartość, której formularz teraz nie przyjmuje, daje `not_available`, odmowa wraca z polem i
  kluczem tłumaczenia, a zapisu, przy którym ustawienia by się zatrzymały (potwierdzenie, inna
  sekcja), się nie robi.

„Zapisz i zakończ” każdego okna opcji niczego nie zapisuje, gdy zapisane opcje różnią się od tych, z
którymi okno się otworzyło — zmiana nazwy, za którą wtyczka poszła, naprawa, zapis strony albo
innego okna, zapisane w międzyczasie, nigdy nie są cofane (I19.7): okno kończy się z
`changed_meanwhile`, a zapis strony odpowiada tym kluczem.

Sterowanie wyłączone w tym oknie i tak zostaje wyłączone (wyłączenie nigdy nie jest odrzucane ani
gubione, I11.1), podobnie przełączenie, które zapis zrobił, zanim zmiana nadeszła: okno kończy się
wtedy z `changed_meanwhile_switched`; okno, które niczego nie zapisuje, nie włącza sterowania.

Widok instalacji podaje, co strona może zmienić, z granicami formularza, oraz dwie encje progów VT
dla kafelka strony.

Krzywa zawsze ma nachylenie: zapis, który zostawia sekcję sterowania ustawiającą wodę bez niego —
„Utwórz” w konfiguracji, „Zapisz i zakończ” w opcjach — zapisuje wartość domyślną
(`config.with_default_curve`: 0,5, gdy każdy pokój krzywej ma podłogówkę, według pokoi przekazanych
wtedy przez VT, w innych przypadkach 1,2), tak samo migracja wpisu do wersji pomocniczej 29; nie
jest liczona ponownie, więc zmiana pokoi nie przesuwa wody (I14.12, decyzja właściciela z
2026-11-30).

Ich schematy używają `probatio`, jak własne polecenia Home Assistanta od 2026.10.

Zakładka „Stan i alarmy” zapomina zmierzoną wartość budynku własnymi przyciskami wtyczki
(`button.press`), dostępnymi tylko dla administratora, po potwierdzeniu.

Kafelek ciepłej wody (I14.20) wywołuje akcje samego Home Assistanta na własnych encjach użytkownika,
tylko dla administratora: `number.set_value`, `input_number.set_value`,
`water_heater.set_temperature` albo `climate.set_temperature` w granicach encji (nigdy encji VT:
ustawienia odrzucają ją według rejestru); `switch`/`input_boolean.turn_on`/`turn_off` albo
`select.select_option`.

Gdy formularza zadanej nie widać, kafelek mówi dlaczego: nie wskazano encji, encja jest niedostępna
albo nie podaje zakresu.

Backend wtyczki niczego nie zapisuje do ciepłej wody; jedyny zapis, jaki został, to przywrócenie
przy pierwszym starcie zadanej, którą zostawiło podniesioną usunięte wbudowane „grzej teraz” (I22.4,
[Cykl życia](#5-cykl-życia)).

## 4. Jeden krok sterowania

Timer uruchamia krok jednostki sterowania (`ControlUnit._async_step` w `control.py`). Czystą
częścią jest `loop_step` w `core/loop.py`, który wywołuje `decide` w `core/controller.py`, a
potem zabezpieczenia w `core/guards.py`.

```mermaid
flowchart TD
    A["Timer: krok sterowania"] --> B{"Magazyny odczytane i strefy śledzone?"}
    B -->|"nie"| Z["Brak decyzji w tym kroku"]
    B -->|"tak"| C["Odczyt: migawka i świeżość kotła, strefy przez vtherm_link, ciepła woda"]
    C --> D["Blokady i zatrzaski"]
    D --> E["Decyzja VT, prośby obiegów i strefy: boiler_demand, circuits_asking, follow_zones"]
    E --> F{"Sterownik decyduje: decide"}
    F -->|"oddanie kotła"| H["Oddanie: najniższa woda, grzanie, gdzie ktoś przejmuje, zwolnienie"]
    F -->|"grzanie, spoczynek"| G["Zabezpieczenia oceniają odczyt: plan_write, classify"]
    G -->|"inny sterownik"| S["Ustąpienie: oddanie kotła i zatrzask"]
    S --> H
    G -->|"dozwolone"| W["Moduł zapisu zapisuje nastawę i włączenie lub wyłączenie grzania"]
    G -->|"nic do zrobienia"| K["Wstrzymanie: nic nie jest zapisywane"]
    W --> F2["Dalej: zaległe oddanie, przekaźnik, magazyn, stan i „nie daje ciepła”"]
    K --> F2
    H --> F2
```

- **Świeżość:** nic nie jest zapisywane bez świeżych danych kotła — przy przekaźniku bez świeżego
  stanu samego przekaźnika; limity wieku ustawione przez użytkownika należą do wskazanych sygnałów i
  odchodzą razem z nimi. Łączność jest oceniana w oknie (utracona, gdy nieświeże kroki pokryją 5
  minut w ciągu 10; wraca po 60 sekundach świeżych danych, a po 10 minutach, gdy utrata zaczęła się
  w ciągu godziny od poprzedniej).
- **Blokady i zatrzaski** idą przed zapotrzebowaniem: zatrzask albo alarm ustawiony na oddanie
  kotła oddaje kocioł, o cokolwiek proszą strefy.
- **Decyzja:** włączenie lub wyłączenie grzania jest ustalane w każdym kroku — decyzja VT
  (pomocnik) albo prośba obiegu sterowanego przez inną automatykę; temperatura wody co odstęp decyzji
  (domyślnie 5 minut) i od razu po końcu blokady albo usterki lub gdy zmienia się potrzeba
  obiegu albo roszczenie. Po kolei: śledzenie trzymania (`core.water.follow`); krzywa od
  efektywnej temperatury zewnętrznej domu; najwyższa woda spośród grup, które grzeją — krzywa
  główna, własna krzywa grupy, stała temperatura, potrzeba proszącego obiegu, woda obiegu
  mieszanego + jego zapas — jako woda, nigdy poniżej potrzeby; najniższa temperatura wody; granice
  obiegów zasilanych prosto z kotła i bez mieszacza, kotła oraz obiegu mieszanego, którego zawór
  się nie zamyka; potem rampa, którą nowy start po przerwie pomija dla własnej wody wzywającej
  grupy. Krzywa główna czyta pokoje spoza obiegów z własną wodą.
- **Najkrótsza przerwa** (W4) jest śledzona w każdym kroku, po usterce kotła i przed wszystkim
  innym, co wstrzymuje lub uruchamia; jej zatrzymanie zapisuje się z ostatnim poleceniem (część 3).
- **Limit otwartych zaworów** (W61) jest śledzony zaraz po odcięciu zewnętrznym i wygrywa z nim
  oraz z przytrzymaniami VT: śledzi otwarcia w każdym kroku, a gdy wstrzymuje, grzanie jest wyłączone
  bez względu na to, co mówi VT, przytrzymanie wtyczki czy pokój, poza obiegiem, który przez niego
  przechodzi. Kolejność i powody są w części 3, „Limit otwartych zaworów”. Po kroku jednostka
  mówi decydentowi, czy grzanie jest wstrzymane (`decider.follow`), a krok, który się nie udał,
  mówi mu „nie wiadomo”.
- **Ostatnie zawory trzymane otwarte** (W9): zanim odczytane jest wezwanie VT, wezwanie już tylko dla
  trzymanych zaworów liczy się jako „wyłącz” VT; po kroku jednostka mówi modułowi zapisu zaworów, co
  widziała (`_tell_valve_writer`). Moduł trzyma i zamyka według własnego zegara (część 3).
- **Zawory mieszające** (I28.4) idą za poleceniem dla kotła w tym samym kroku
  (`ControlUnit._async_follow_mixing`, po zapisach do kotła): odczyt każdej wody zmieszanej i
  śledzenie jej bezpieczeństwa; dopóki sterowanie trzyma kocioł, każdy napęd zapisuje to, co
  postanowi jego prawo — nic nowego w okresie rozpoznania ani w kroku bez polecenia, zamknięcie
  dla bezpieczeństwa od razu, gdy tylko napęd trzyma swoją encję —; gdy sterowanie oddaje, każdy
  napęd jest oddawany raz. Napęd, który bierze swoją encję, od razu zapisuje stan sterowania.
- **Zabezpieczenia** widzą odczyt zwrotny każdego zapisu; oddania kotła żadne zabezpieczenie
  nigdy nie wstrzymuje.
- **Dalsze kroki:** zaległe oddanie kotła jest ponawiane co minutę, aż zostanie potwierdzone;
  stan sterowania jest zapisywany od razu, gdy się zmieni (zobacz
  [Stan trwały](#6-stan-trwały)).

Szczegóły: [`docs/pl/specification/scope.md`, §7](../specification/scope.md#7-funkcje-według-etapów).

## 5. Cykl życia

**Konfiguracja wpisu.** `async_setup_entry` czyta opcje; część sterowania, której nie da się
użyć, wyłącza tylko sterowanie, a nie cały wpis, więc monitor dalej działa, a zaległe oddanie
kotła i tak zostaje wysłane. Koordynator czyta swoje magazyny; jednostka sterowania ostrożnie
czyta stan sterowania (zobacz niżej) i, zanim cokolwiek innego może zawieść, raz próbuje oddać
kocioł, jeśli poprzednie uruchomienie zostawiło to jako zaległe (niepowodzenie zostaje zaległe i
jest ponawiane przez zegar). Potem startują koordynator i jednostka sterowania, jednostka
sterowania rejestruje swoje zadanie zamknięcia, a koordynator zostaje dołączony do modułu
funkcji.

**Droga zaległego oddania kotła.** Oddanie kotła, które poprzednie uruchomienie zostawiło jako
zaległe — po awarii, niepotwierdzone, przeniesione przez przeładowanie — idzie przez opcje, z
którymi kocioł przejęto (`taken_with`, zapisane ze stanem sterowania): ich drogę zapisu i cele, z
zabezpieczeniami i sposobem zapisu z pliku urządzenia połączenia tam, gdzie droga tego pliku
prowadzi przez tę drogę zapisu, a inaczej z samej drogi (`PATH_SAFETY`, `PATH_WRITING`;
`options_taken_with`). Gdy ta droga nie jest tą, którą dają opcje teraz — od przejęcia zmieniło
się połączenie, droga zapisu albo jej cele — jednostka sterowania buduje jednostkę, która tylko
oddaje kocioł tą drogą (jak ta budowana, gdy sterowanie zniknęło z opcji), prowadzi ją swoim
zegarem i zatrzymuje swoim zatrzymaniem. W tym czasie sterowanie nic nie zapisuje nową drogą:
trzyma blokada `hand_back_on_earlier_route`, a włączenie sterowania na nią czeka. Gdy to oddanie
zostanie potwierdzone albo użytkownik potwierdzi w jego zgłoszeniu naprawy, że kocioł pracuje
sam, sterowanie może przejąć kocioł przez obecne opcje: nowa sesja. Gdy zapisanych opcji nie da
się odczytać, oddanie idzie jak dotąd przez obecne opcje, a zgłoszenie naprawy zaległego oddania
pojawia się od razu i zostaje — także po oddaniu i po restarcie — aż użytkownik je potwierdzi.

**Historia przy starcie.** Gdy HA już wystartował (przy przeładowaniu od razu), koordynator
czyta kopię historii, a potem rejestrator tylko od końca kopii (`_async_restore_history`). Gdy
kopii nie da się użyć, czyta cały rejestrator, łagodnie (`_async_backfill`): najpierw najnowszą
dobę, każdą encję, i od razu ją wstawia; potem znowu całe 8 dni, po jednej encji i jednej dobie,
z przerwą 0,25 s po każdym odczycie (`const.HISTORY_READ_PAUSE_S`). Każdy odczyt działa w
wykonawcy rejestratora; sterowanie i próbki na żywo nigdy na niego nie czekają. W obu przypadkach
wynik jest łączony z tym, co zapisano na żywo od konfiguracji, dokładnie tak, jak daje go jeden
odczyt (`_merge_older`: stany na żywo są odtwarzane po odczycie). Dopóki pełny odczyt trwa,
starsze dni są nieznane, jak bez danych: trendy potrzebują dni od 4 do 8 wstecz, żaden dzień nie
jest zapisywany jako podsumowanie i nie ma podpowiedzi najniższej temperatury wody. Jeden wiersz
informacyjny w logu i `history_start` w diagnostyce mówią, co start przeczytał: czy użyto kopii,
a jeśli nie, to dlaczego, wiersze rejestratora na encję, próbki na serię i ile to trwało.

**Okres rozpoznania.** Po starcie HA albo przeładowaniu VT strefy zgłaszają się jedna po
drugiej. Sterownik nie podejmuje nowych decyzji, dopóki każda strefa się nie zgłosi, najwyżej
przez 10 minut. Polecenie trzymane przed ponownym uruchomieniem jest zachowywane albo od razu
przywracane, jeśli nic tego nie zabrania; w przeciwnym razie najpierw kocioł jest oddawany.
Zabrania tego zmieniona sekcja sterowania: porównywane są ta, z którą przejęto kocioł
(`taken_with`), i ta z opcji, obie odczytane tak, jak zostawiają sekcję migracje tej wersji
(`section_as_migrated`), więc odpowiedź, której żaden formularz już nie zapisuje, nie jest zmianą. VT
może pokazywać termostat, którego nie uruchomił, jako „wyłączony”; nigdy nie jest to czytane
jako „brak zapotrzebowania”.

**Przeładowanie.** Zapisanie opcji przeładowuje integrację: jeśli sterowanie trzyma kocioł, jest on
oddawany i przejmowany ponownie (przekaźnik przechodzi w stan spoczynkowy i z powrotem) — poza
jednym przypadkiem, przeniesieniem (`core/reload_carry.py`, `carry_refusal`). Przeładowanie po
zapisie nie jest wtedy oddaniem: wyładowywana jednostka sterowania zapisuje ostatnie podtrzymanie i
puszcza kocioł bez oddania, a następne uruchomienie przejmuje sterowanie w czasie wygasania ścieżki
pomniejszonym o jeden krok sterowania (50 s przy wygasaniu 60 s). Okno liczy się od ostatniego
zapisu nastawy przed zapisem ustawień. Potrzebne jest spełnienie wszystkiego naraz: sterowanie jest
włączone i grzeje, życzenie na następne uruchomienie nie jest „wyłączone”, nic nie jest zaległe,
zatrzaśnięte ani nieudane, ostatni zapis nastawy się udał i jest młodszy niż okno, jego odczyt
zwrotny go pokazuje, magazyn sterowania zapisuje, żaden napęd mieszający nie trzyma swojej encji,
zapisane opcje czytają się bez blokady, a ścieżka zapisu i połączenie są te same (`carry_route`).
Nastawa musi wygasać sama (`lapses_by_itself`): bramka OpenTherm, której nastawa jest zapisywana
jako wygasająca, a zwolnienie jest oddaniem — samodzielna, bez niczego na zaciskach termostatu, albo
z termostatem OpenTherm; albo encja do zapisu (EMS-ESP albo wybrana), której nastawa jest
zadeklarowana jako wygasająca, limit czasu jako oddanie, limit czasu urządzenia zapisany jako 1
minuta (albo nic niezapisane, gdy plik połączenia deklaruje limit 60 s), a przełącznik grzania nie
jest wskazany albo jest zadeklarowany jako wygasający. Nigdy trzymana albo nieznana nastawa, oddanie
wartością lub przełącznikiem ani przekaźnik. Wiek ostatniego zapisu liczy się według starszego z
dwóch zegarów, monotonicznego i ściennego, więc cofnięty zegar ścienny nie odmłodzi zapisu, a
cofnięty poza zapis odrzuca przeniesienie. Przy wybranej encji z wygasającym przełącznikiem grzania
ostatnie podtrzymanie zapisuje też przełącznik „włączony”; gdy się nie uda, zapis oddaje sterowanie.
Jego wartość trafia na krok encji w zapisanych limitach; gdy żadna się nie mieści, zapis oddaje
sterowanie. Jeśli żadne nowe uruchomienie nie przejmie sterowania w oknie (np. wpis wyłączony zaraz
po wyładowaniu), przeniesienie jest porzucane, zgłaszany jest trwały problem „zaległe oddanie” i nic
nie jest zapisywane do kotła. `CH=` bramki nigdy nie wygasa. Gdy czegokolwiek brakuje, zatrzymanie
oddaje sterowanie jak wyżej — tak samo przy przeładowaniu ze strony integracji w Home Assistancie,
wyłączeniu, usunięciu i zatrzymaniu samego Home Assistanta. Rodzaj dziennika `kept_at_save`
zapisuje, że kocioł został trzymany, a potem nowe uruchomienie dopisuje `took_over`. Wyładowanie
zapisuje kopię historii, więc następna konfiguracja czyta z rejestratora tylko sekundy pomiędzy.
Zapis samego poziomu albo samego ustawienia strony w panelu bocznym niczego nie przeładowuje
(`NOT_RELOADED`) i historia nie jest wtedy czytana wcale.

**Prośba o ciepłą wodę** (I22, `hot_water_request.py`, jej zasady w
`core/hot_water_request.py`). Tam, gdzie typ kotła grzeje ciepłą wodę, naciśnięcie —
`hot_water_request/start` strony, przycisk `heat_hot_water_now` albo akcja administratora
`vtherm_smart_boiler.heat_hot_water_now`, która nie przyjmuje żadnego pola (domyślny schemat Home
Assistanta dla akcji administratora odrzuca każde) i przy odmowie zgłasza przetłumaczony
`ServiceValidationError` (`hot_water_request_<kod>`) — włącza prośbę; osoba potrzebuje
administratora. Naciśnięcie jest odrzucane, gdy typ kotła nie grzeje ciepłej wody, prośba jest
włączona albo „ciepła woda aktywna” jest włączona w granicach swojej reguły 2 godzin
(`signal_now`). Czujnik binarny `hot_water_request` zapisuje swój stan przy każdej zmianie, więc
automatyzacja użytkownika rusza już przy samym naciśnięciu. Prośba gaśnie, gdy „ciepła woda
aktywna” się włączy (nasłuch zmian stanu i odświeżenie monitora dla odczytu, który stał się
świeży), albo po `LIMIT_S` (300 s, `async_call_later` na zegarze monotonicznym Home Assistanta):
`no_charge`, gdy sygnał pokazuje wyłączenie, `unknown`, gdy nie jest wskazany albo jest nieznany.
Prośba i wynik ostatniej są w osobnym magazynie; zatrzymanie — zadanie zamknięcia, wyładowanie —
kończy włączoną prośbę jako `cut_by_stop` i zapisuje to w dzienniku przed jego własnym
zatrzymaniem, a start, który znajdzie prośbę zostawioną włączoną (Home Assistant przerwany),
kończy ją tak samo, najpóźniej w chwili limitu, i zapisuje to w dzienniku po wpisie samego startu.
Każdy koniec wysyła raz zdarzenie `vtherm_smart_boiler_hot_water_request_ended` (I25.1, `ended`:
końcem jest tylko zmiana z włączonej na wyłączoną), gdy czujnik zapisał już swój stan: `outcome`
oraz `asked_at`, `ended_at`, `charge_at` w ISO 8601, UTC, tak jak zdarzenie wezwania kotła podaje
swój czas (`charge_at` null bez ładowania). Koniec przy zatrzymaniu idzie w zadaniu zamknięcia,
gdy automatyzacje jeszcze działają. Koniec znaleziony przy starcie jest wysyłany, gdy Home
Assistant już wystartował (`async_at_started`), bo automatyzacje uzbrajają wyzwalacze dopiero
wtedy, albo przy zatrzymaniu wpisu wyładowanego wcześniej; konfiguracja, która zawiedzie przed
startem prośby, niczego nie zapisuje, więc następny start znajduje koniec i go wysyła. Nic nie
jest zapisywane do kotła.

**Co wciąż jest winne usunięte „grzej teraz”** (I22.4, `heat_now_return.py`, jego zasady w
`core/heat_now_return.py`). Wbudowanego uruchomienia z I14.21 już nie ma. Przy pierwszym starcie
tej wersji jego magazyn jest czytany raz: gdy encja użytkownika wciąż pokazuje podniesioną
wartość — albo pokazuje pierwotną, a potwierdzona zadana kotła wciąż trzyma podniesienie —
zapisana wartość jest zapisywana z powrotem raz, akcją samego Home Assistanta dla domeny encji, i
sprawdzana z potwierdzoną zadaną w ciągu 2 minut; wartość ustawiona w międzyczasie zostaje. Licznik
jest zapisywany przed zapisem, więc nic nie jest zapisywane dwa razy, a stary zapis, który
wykorzystał swoje 3 próby, nie dostaje zapisu. Gdy zapis się nie uda albo nie zostanie
potwierdzony, albo encja jest niedostępna 5 minut, zgłoszenie `heat_now_return_owed` podaje encję
i wartość w jej jednostce; znika, gdy wartość wróci. Magazyn znika, gdy wartość wróci, albo od
razu, gdy niczego nie jest winien albo nie da się go odczytać. Usunięcie próbuje raz, gdy zostaje
zapis, a inaczej zgłasza `heat_now_return_owed_after_removal`, które przeżywa wpis; zgłoszenia
`heat_now_not_returned` wcześniejszej wersji są zastępowane tymi. Migracja opcji do wersji
podrzędnej 33 usuwa pole `dhw_heat_now`. Migracja do wersji podrzędnej 35 włącza domyślnie
odcięcie przy temperaturze zewnętrznej po aktualizacji: nic nie zapisuje w opcjach i mówi o tym raz
w zgłoszeniu do naprawy tam, gdzie sterowanie jest ustawione (`outdoor_cutoff_on`).

**Zatrzymanie HA.** Oddanie kotła działa w zadaniu zamknięcia (`hass.async_add_shutdown_job`),
które HA uruchamia przed swoim zdarzeniem zatrzymania. Wszystkie zadania zamknięcia mają wspólny
limit 20 sekund, po którym HA anuluje te, które wciąż trwają; oddanie kotła jest zbudowane tak,
żeby się w nim zmieścić: jego zapisy, potem do 10 s (`STOP_REPORT_WAIT_S`) na urządzenie, które
raportuje z opóźnieniem, wszystko w 15 s. Oddanie niepotwierdzone do tego czasu zostaje zaległe w
magazynie sterowania i jest ponawiane przy następnym starcie; zatrzymanie zapisuje je raz w logu
jako ostrzeżenie, z encjami, które go nie pokazały, a dziennik notuje je jako jeszcze
niepotwierdzone (`hand_back_unconfirmed`), nigdy jako wykonane. Własne zadanie zamknięcia koordynatora
zapisuje obok niego i obok końca prośby o ciepłą wodę zapis ostatniego działania, historię pokoi i
kopię historii; tekst i JSON kopii powstają poza pętlą zdarzeń, a jej zapis jest przerywany po
5 s (`STOP_COPY_TIMEOUT_S`), więc nigdy nie sięga limitu — po przerwaniu zostaje poprzednia kopia,
nadal ważna, a następny start czyta rejestrator od jej końca. Zawory pokoi trzymane otwarte (W9) są
zamykane we własnym zadaniu zamknięcia, w 5 s, więc nie czekają na oddanie kotła ani ono na nie.

**Wyładowanie.** `async_unload_entry` najpierw zatrzymuje jednostkę sterowania (oddaje ona
kocioł), potem zamyka zawory pokoi trzymane otwarte (W9), dopóki słychać jeszcze pytania VT, odłącza moduł funkcji, wyładowuje platformy, a na końcu zatrzymuje koordynator.
Zatrzymanie koordynatora usuwa zgłoszenia stanu bieżącego, które zgłosił, a zostawia zgłoszenia
z radą i zapisuje ich magazyn (I24.1; [6](#6-stan-trwały)). Gdy wpis jest wyłączony albo jego
konfiguracja nie udała się na dobre, każdy trzymany zawór, który nie czyta się jako zamknięty, wymienia
zgłoszenie `held_valve_left` (`valve_writer.async_tell_left`), bo nikt go już nie zamknie.
Zawór jest odczytywany jeszcze raz 2 minuty później (`LOOK_AGAIN_S`), a zgłoszenie znika, gdy czyta
się wtedy jako zamknięty.

**Usunięcie.** Jeśli przy usuwaniu wpisu oddanie kotła wciąż jest zaległe, nie da się go już
ponowić: zgłoszenie w Naprawach, które przetrwa wpis, mówi użytkownikowi, żeby oddał kocioł
ręcznie. Każde zgłoszenie z radą tego wpisu znika, bez względu na to, co mówi jego magazyn, razem
z magazynem (`advice.delete_entry_advice`). Zawór trzymany otwarty (W9) wymienia to samo zgłoszenie
`held_valve_left`, zanim zniknie jego magazyn.

## 6. Stan trwały

Sterowanie ma własny magazyn (`ControlStore` w `coordinator.py`), oddzielny od głównego magazynu
wpisu, który trzyma drobne dane monitora i podsumowania dni.

- **Co trzyma:** czy sterowanie jest włączone, ostatnie polecenie (z informacją, czy pokoje były
  grzane, `rooms`, dla limitu otwartych zaworów; W61) i to, czy wtyczka steruje,
  zatrzaski i ich przyczyny, zaległe oddanie kotła i dowody zwolnienia, wartości bazowe, z którymi porównują zabezpieczenia, obserwacje przekaźnika i aktywne alarmy
  sterowania. Od I28.4 także `mixing`, tylko dopóki napęd zaworu mieszającego trzyma swoją encję:
  dla każdego obiegu `entity` i `drive`, które trzyma, zastana przez A temperatura zadana
  (`found`) sprzed przejęcia i to, co ostatnio zapisał (`written`: °C dla A, % dla B); `found`
  jest zapisywane z ograniczeniem do maksimum obiegu. Przy następnym starcie napęd trzymany przez
  ten sam obieg, tę samą encję i ten sam napęd jest trzymany znowu — prowadzony dalej albo
  oddawany w pierwszym kroku, w którym sterowanie nie trzyma kotła. Każdy inny zapis
  (`split_stored`) jest zgłaszany raz: obieg, encja albo napęd zmieniły się w ustawieniach,
  sterowania albo obiegu nie ma, wybrano przekaźnik — poza encją, którą teraz steruje inny obieg
  przy włączonym sterowaniu: ta jest tylko wpisana do dziennika, a jej zgłoszenie znika. Z dwóch
  pól napędu obiegu encję wskazuje tylko to, którego używa jego napęd (`_mixing_drive` w
  `config.py`). Zgłoszenie `mixing_left_<encja>`
  (ostrzeżenie, z naprawą, trwałe; teksty `mixing_left_target` z zastaną temperaturą,
  `mixing_left_target_unknown` i `mixing_left_valve` dla zaworu położeniowego) mówi, co ustawić
  ręcznie. Zapis niesie `maximum`, maksimum obiegu, do którego obcięto `found`; podawana
  temperatura to `found` obcięte do niego (`core.mixing.told_temperature`, obie liczby skończone,
  maksimum w granicach 20 do 90 °C), inaczej nieznana. Zapis zostaje w obu magazynach, dopóki
  jest jego zgłoszenie: nasłuch `repairs_issue_registry_updated` (akcja `remove`, domena
  wtyczki, `mixing_left_<encja>`) usuwa każdy zapis potwierdzonej encji i zapisuje oba
  magazyny. Każde uruchomienie zgłasza pozostawione zapisy znowu (`_tell_left_valves`), więc
  zgłoszenie utracone przed opóźnionym zapisem Home Assistanta wraca, a zignorowane zostaje
  zignorowane. Zapis, który jego obieg przejmuje z powrotem, zostaje w stanie dla jednostki, a
  jego zgłoszenie jest zdejmowane (`_forget_left_valve`). Zapis, którego encję sterowanie
  prowadzi teraz inaczej (inny obieg albo inny rodzaj napędu), opuszcza stan, jest tylko
  wpisany do dziennika (`_log_taken_valve`), a jego zgłoszenie jest zdejmowane. Tak samo zapis,
  którego encję wskazuje też zapis trzymany przez jego własny obieg (uszkodzony magazyn z dwoma
  zapisami jednego zaworu): tylko wpis do dziennika, bez zgłoszenia. Wszystkie są zapisywane
  od razu (`_async_save_told_valves`). Nasłuch jest rejestrowany później, więc
  działa tylko na potwierdzenie przez użytkownika. Własną kopię działającej jednostki zmienia
  `ControlUnit.forget_left_valve` → `MixingDrives.forget_left`; zapis, który napęd trzyma teraz,
  zachowuje swój wpis. Tak samo, gdy ustawień nie da się odczytać: zapis zostaje,
  więc zawór jest zgłaszany znowu przy każdym starcie, aż ustawienia da się odczytać. Tak samo
  przy usunięciu albo wyłączeniu wpisu, albo gdy jego uruchomienie nie udaje się na stałe (nie takie,
  które Home Assistant ponawia sam), gdy zawór jest trzymany (`_tell_held_valves`; zgłoszenie
  przeżywa wpis, zapis zostaje, a późniejsze uruchomienie go przejmuje i zgłoszenie znika). Encja o zmienionej
  nazwie jest śledzona (`MixingDrives.rename_entity`), więc jej oddanie idzie pod nową nazwę;
  encja regulatora albo zaworu obiegu jest śledzona także w ustawieniach, jak każda inna, którą
  one wskazują (`_circuit_entities` w `config.py`). Zgłoszenie wskazuje encję usuniętą z Home
  Assistanta tak samo jak pozostałe. Zapis bez nazwy encji jest porzucany z wpisem w dzienniku.
- **Dane W32.** `second_circuit` — tylko gdy trzymany jest obieg mieszany przez kocioł: jego
  encje, polecenie pompy, wartość, z którą jest oddawany, i to, co jest winien (`second_drive.py`);
  przy następnym starcie trzymanie, którego jego ustawienia już nie nazywają, jest oddawane przez
  te encje, a to, którego encji już nie ma, jest porzucane. W stanie strażnika nastawy: `probes` i
  `probes_ended` (czasy dobowych prób cieplejszej wartości i tych, które się skończyły, dla
  limitu trzech na 24 godziny) oraz `probe_held` (wartość próby, która może jeszcze być w
  kotle, żeby przeładowanie nie niosło nieaktualnej prośby; `core/reload_carry.py`,
  `PROBE_HELD`).
- **Zapisywane od razu:** każda zmiana, której awaria nie może zgubić — znacznik sterowania,
  zatrzask, zaległe oddanie kotła — jest zapisywana natychmiast i atomowo. Wynik każdego zapisu
  jest odnotowywany; nieudany zapis tworzy zgłoszenie w Naprawach (pełny dysk albo pamięć tylko
  do odczytu).
- **Czytane ostrożnie** (`async_read_control_state`): gdy magazynu nie da się odczytać (brak go,
  jest uszkodzony albo ma inny kształt), a opcje zawierają część sterowania, oddanie kotła liczy
  się jako zaległe, a kocioł jako trzymany, więc wtyczka dla bezpieczeństwa oddaje kocioł.

**Podsumowania dni** w głównym magazynie są czytane po jednym: dzień, którego nie da się
odczytać, jest pomijany, a dzień, który nie może być prawdziwy, jest odrzucany (I19.9,
`core.daily.impossible`) — jego początek albo koniec nie jest liczbą, kończy się przed
początkiem, nie trwa od 22 do 26 godzin, kończy się ponad dzień po teraz (do dnia naprzód to
cofnięty zegar i taki dzień zostaje) albo ma ujemną lub nieskończoną liczbę, czas albo ilość.
Jedno ostrzeżenie podaje odrzucone dni i powód; pozostałe zostają.

**Dwa zapisane pola dnia (W63).** `unseen_hours` to lista różnych liczb całkowitych od 0 do 25,
czytana tylko w tej postaci; wszystko inne czyta się jako brak i nigdy nie odrzuca dnia. Dzień
zapisany wcześniej go nie ma i nie jest potem uzupełniany. `gas_key` to tekst, klucz źródła gazu,
którym zmierzono dzień: dla licznika jego źródło w rejestrze i to, czy kocioł grzeje ciepłą wodę;
dla modulacji obie stawki gazu, jej źródło w rejestrze i skala oraz ciepła woda. Zapisana wartość,
która nie jest tekstem, czyta się jako pustą i nigdy nie odrzuca dnia. Każdy dzień, który wtyczka
dodaje, dostaje klucz w użyciu. Przy wczytaniu każdy dzień bez klucza dostaje klucz w użyciu,
jakiekolwiek ma ustawienia, jeśli jakiś jest, i planowany jest zapis. Z tego dwa ograniczenia:

- Źródło gazu zmienione, gdy dni nie miały klucza, zostaje niewidoczne: przed tym pierwszym
  wczytaniem, gdy żadne źródło nie było w użyciu, albo pod starszą wersją wtyczki, która gubi to
  pole. Między dniami z kluczem każda zmiana jest rozróżniana.
- Licznik, którego nie ma w rejestrze encji Home Assistanta, jest znany po identyfikatorze encji,
  więc jego zmiana nazwy liczy się jako inny licznik, tak samo licznik, który dostaje wpis w rejestrze dopiero później.
  Licznik, który zachowuje encję i zmienia
  jednostkę, nie jest zauważany.

**Dziennik** (`journal.py`, jego zasady w `core/journal.py`) też ma własny magazyn,
`<domain>.<entry_id>.journal`, więc główny magazyn wpisu i jego wersja zostają bez zmian. Trzyma
to, co wtyczka zdecydowała i dlaczego, dla strony „Smart Boiler”: starty i zatrzymania wtyczki,
przejęcie kotła przez sterowanie i jego oddanie (albo, przy zapisie ustawień, trzymanie go:
`kept_at_save`), włączenie i wyłączenie wezwania ciepła, zapisaną nastawę wody — jej pierwszą wartość, potem każdą zmianę o co najmniej 1 K od wartości
ostatnio zapisanej w dzienniku — potrzebę obiegu, która trzyma wodę, przytrzymanie „wyłącz” VT,
gdy zmienia się jego długość (`vt_off_hold`, I26.2), limit otwartych zaworów trzymający z dala
wzywane ciepło (`valves_held`, z przyczyną, sumą i sumą potrzebną, zapisywane, gdy wstrzymanie
trwa 2 minuty, a przy przyczynie `small_rooms` 30, `SMALL_ROOMS_TOLD_S`, i wtedy bez sum; zmiana przyczyny to jeszcze jedno `valves_held`; `valves_held_end`, raz, z czasem
trwania), zawory pokoju trzymane otwarte dla pompy (W9: `valve_hold` i `valve_hold_end` z przyczyną;
najwyżej `VALVES_PAIRS_PER_DAY`, 24, takie pary na dobę, liczone osobno od par limitu), obieg za
zaworem mieszającym prowadzonym
przez wtyczkę (I28.5: `mixing_target`, jego woda, dopóki prowadzi go sterowanie — obieg jako
`subject`, `value` i `previous` w °C — od pierwszej wartości, potem przy każdej zmianie o co
najmniej 1 K, `MIXING_STEP_K`; `mixing_closed`, zażądano zamknięcia jego zaworu dla bezpieczeństwa,
`cause` `too_hot` albo `sensor_lost`), alarm podniesiony (albo z
podniesionym poziomem) i ustąpiony, każdy zapis ustawień, ze strony albo z ustawień, z każdym
polem, które zmienił (I22.19: `changes`, każde z `field` jako `<sekcja>.<klucz>`, `before`,
`after`, `unit` i `redacted` — temat główny i węzeł MQTT tylko jako zmienione, ich wartości
`null`; encje jako ich identyfikatory), prośbę o ciepłą wodę (`hot_water_request`) i jej koniec
(`hot_water_request_end`, wynik jako `cause`, naciśnięcie jako `since`, sekundy do startu
ładowania jako `duration`) oraz restart interfejsu kotła (`interface_restart`, I22.19: kiedy
pokazał go wskaźnik restartu sterowania i ile sekund minęło, zanim sterowanie znów wysłało
polecenia, bez wartości, gdy nie trzymało kotła); każde z powodami, które podało sterowanie. Wpis o długim
paleniu, o „pokojach, które ciągle wołają” albo o częstych startach trzyma też dowody swojej
chwili (`core/why.py`: fakty, które zobaczyła reguła, i jeden wiersz na pokój albo start,
wszystko z ograniczeniem — 20 faktów, 24 wiersze, 24 starty, 8 faktów w wierszu, teksty do 64
znaków), na 100 najnowszych wpisach; biorą się tylko w chwili zdarzenia, nigdy przy zwykłym
spojrzeniu. Tylko
obserwuje — słucha stanu sterowania i odświeżeń monitora i niczego nie zmienia; jego błąd jest
logowany raz. Pierwsze spojrzenie po starcie zapisuje ponowne przejęcie kotła przez sterowanie
— po restarcie albo przeładowaniu, z wezwaniem ciepła, wodą i potrzebą obiegu — a zatrzymanie
zapisuje oddanie kotła, które sterowanie zrobiło tuż przed nim, chyba że oddanie jest jeszcze
należne (F18 z J4); alarmy już podniesione są punktem wyjścia startu; alarm, którego nie da się
teraz ocenić, zostaje taki, jaki był. Trzyma 14
dni i najwyżej 2000 wpisów, najstarsze wypadają pierwsze (tymczasowo, K4); zapisywany minutę po
zmianie, od razu przy wyładowaniu wpisu i przez Home Assistanta przy jego zatrzymaniu; magazyn,
którego nie da się odczytać, zaczyna pusty dziennik. Znika razem z innymi magazynami wpisu, gdy
wpis jest usuwany.

**Magazyn prośby o ciepłą wodę** (`request_store` w `hot_water_request.py`),
`<domain>.<entry_id>.hot_water_request`, wersja 1, trzyma włączoną prośbę (`asked_at`, brak, gdy
wyłączona) i koniec ostatniej (`last`: `asked_at`, `ended_at`, `outcome`, `charge_at`). To, czego
nie da się odczytać, jest niczym: nigdy prośba włączona z uszkodzonego magazynu, nigdy wynik,
którego żadna wersja nie zna; czas ładowania obok innego wyniku jest odrzucany. Znika razem z
pozostałymi magazynami wpisu przy jego usunięciu.

**Zawory trzymane otwarte** (`HeldValvesStore` w `valve_writer.py`, W9),
`<domain>.<entry_id>.held_valves`, wersja 1, ma po jednej notatce na każdy zawór trzymany albo jeszcze
zamykany: pokój, zawór i jego encję zamykania, wartość zamknięcia, o którą prosił VT, i położenie,
w którym zawór stał. Jest zapisywany od razu i atomowo, zanim VT dostanie odpowiedź, a to, co naprawdę
trafiło na dysk, jest sprawdzane (`on_disk`). Notatka znika, gdy zawór czyta się jako zamknięty, gdy
otworzy go VT albo ktoś inny, gdy VT już go nie reguluje albo gdy od 10 minut nie ma go w Home
Assistancie; w dwóch ostatnich przypadkach, gdy zawór nie czyta się jako zamknięty, mówi o tym
zgłoszenie `held_valve_left`. Notatka, której nie
da się odczytać, jest pomijana; gdy nie da się odczytać magazynu, mówi o tym log, a te zawory ruszy VT
przy następnej potrzebie. Znika razem z innymi magazynami wpisu przy jego usunięciu.

**Stary magazyn „grzej teraz”**, `<domain>.<entry_id>.heat_now`, jest tylko czytany: raz, przy
pierwszym starcie wersji bez wbudowanego uruchomienia, dla zadanej, którą wciąż jest winien (jego
zapis `pending`: encja, wartość pierwotna i podniesienie w jej jednostce i w °C, `tries` starego
uruchomienia oraz `written` tej wersji, zapisane przed jej jedynym zapisem). Znika, gdy nic nie
jest winne.

**Historia pokoi** (`rooms_store` w `coordinator.py`, jej format w `core/history.py`) też ma
własny magazyn, `<domain>.<entry_id>.rooms`: temperatura, nastawa, tryb, wezwanie, wypełnienie i
otwarcie zaworu każdego pokoju, tak jak wtyczka odczytała je przez `vtherm_api` w ostatnich 8
dniach. Każda seria to jeden wiersz tekstu — chwile w pełnych sekundach, każda po pierwszej jako
sekundy od poprzedniej; wartości do trzech miejsc po przecinku — bo Home Assistant zapisuje swoje
magazyny z wcięciami. Trzyma najwyżej 10 000 najnowszych próbek serii, więc migocząca wartość nie
powiększa pliku bez końca. Zapisywany pół godziny po zmianie (najwyżej około 48 zapisów na dobę)
i przy czystym zatrzymaniu; odczytywany przy starcie, każdy zapisany pokój, nieznany od
ostatniego zapisu do następnego odczytu pokoi — awaria gubi to, co przyszło od zapisu. Zapisane
pokoje to pokoje, których wtyczka oczekuje, aż VT przekaże ich termostaty (I12.11, decyzja 3). Serii,
której nie da się odczytać, nie bierze; magazyn bez chwili zapisu pomija. Nic do niego nie jest
zapisywane, zanim go odczytano. Znika razem z innymi magazynami wpisu, gdy wpis jest usuwany.

**Kopia historii** (`history_store` w `coordinator.py`, jej format i sprawdzenia w
`core/history_store.py`) to pamięć podręczna tego, co trzyma rejestrator: zapisane serie historii
kroczącej — sygnały, pogoda, pomocnik VT, żądania obiegów, odczyt zwrotny nastawy, stan
sterowania i, nazwane tylko tam, gdzie któreś jest trzymane, wstrzymanie odcięcia zewnętrznego i
wstrzymanie limitu (`held`) — tak, jak trzymała je wtyczka, w `<domain>.<entry_id>.history` (wersja 1, format 2).
Każda seria to jeden wiersz tekstu: chwile w pełnych milisekundach, liczby dokładnie tak, jak
zapisane, tekst przez swój kod. Chwila jest obcinana do milisekundy, nigdy zaokrąglana w górę,
więc spalanie trwające ułamek sekundy zostaje, a żadna próbka nie sięga cięcia kopii (odczyt
rejestratora pomija wiersz na początku luki). Kopia w formacie 1 (pełne sekundy) nie jest używana. Odcisk mówi, z czego czytana jest każda seria (jej wpis w rejestrze, jednostka, rodzaj,
próg i odczyt bramki), z wersją wtyczki i jednostką przyjmowaną dla temperatury bez jednostki.
Kopia nie jest używana, a rejestrator jest czytany w całości, przy każdej wątpliwości: inny
format, wersja magazynu albo wtyczki, inne encje, inna jednostka albo reguła odczytu, cięcie przed
oknem albo po teraz, seria, której nie da się odczytać, luka, którą minęło czyszczenie
rejestratora (jego najstarszy stan jest po początku luki), albo luka, której nie da się
przeczytać. Przestój przez cięcie przesuwa początek luki na początek przestoju; wiersze luki
przejmują od kopii próg każdej serii i regułę zera bramki. Zapisywana tylko wtedy, gdy historia
jest pełna: po pełnym odczycie, co godzinę (około 1,3 MB na 90 000 próbek), przy wyładowaniu i przy
zatrzymaniu HA; nigdy ponad 400 000 próbek (raz w logu). Znika razem z innymi magazynami wpisu, gdy
wpis jest usuwany.

**Zapis ostatniego uruchomienia** (magazyn `alive`, `<domain>.<entry_id>.alive`, wersja 1) trzyma,
kiedy wtyczka ostatnio na pewno działała (`alive_at`), jej przestoje w obrębie kroczącej historii
(`down`), restarty interfejsu kotła (`interface_restarts`), ich liczbę dla użytkownika
(`interface_watch`: identyfikator encji wskaźnika, od kiedy jest śledzony, policzone chwile i
ostatni restart; z kopią w magazynie wpisu, czytaną z drugiego miejsca, gdy brak jednego albo jest
uszkodzony) i znacznik uruchomienia Home Assistanta (`run`). Ma własny magazyn, żeby magazyn wpisu nie był zapisywany często. Zapisywany co 10 minut
(tymczasowo, K4) i przy czystym zatrzymaniu, nigdy przed odczytem magazynów; po awarii przestój
zaczyna się od jego ostatniego zapisu. Nieudany zapis trafia do dziennika. Znika razem z innymi
magazynami wpisu, gdy wpis jest usuwany.

**Pliki prognoz** (`forecasts.py`, jego zasady w `core/forecast.py`) trzymają zapisy prognoz
encji pogody (`weather.get_forecasts`), jeden plik magazynu na tydzień,
`<domain>.<entry_id>.forecast_<tydzień>`. Zapis obejmuje tylko własny tydzień, minutę po zmianie;
zmienione tygodnie są zapisywane przy wyładowaniu. Tygodnie starsze niż 90 dni są usuwane, także te,
których restart już nie wczytuje; tydzień, którego nie da się odczytać, kosztuje tylko ten tydzień.
Znikają razem z innymi magazynami wpisu, gdy wpis jest usuwany.

**Zgłoszenia z radą** (I24, decyzje właściciela z 2026-12-08; `advice.py`, sprawdzenia magazynu w
`core/advice.py`). Każde zgłoszenie w Naprawach jest jednego z dwóch rodzajów, zapisanego obok
jego nazwy w kodzie (tabela niżej). **Rada** — z analizy albo ze sprawdzenia ustawień — zostaje:
jest tworzona jako trwała, więc Home Assistant pokazuje ją od swojego startu, i powiązana z
wpisem, gdzie Home Assistant to potrafi (`config_entry_id`: ukryta, gdy wpis jest wyłączony).
Jest wpisana do `<domain>.<entry_id>.advice` (wersja 1) z kluczem tłumaczenia, wartościami do
tekstu i tym, czego potrzebuje jej reguła, by działać dalej (`state`: liczby pokoju, wymieniony
termostat albo czujnik); koordynator czyta tę listę w `async_load`, zanim ruszy jakakolwiek
analiza, i tworzy każde zgłoszenie od nowa — oprócz takiego, którego dane wejściowe nie są już
wskazane (`_advice_applies`: oba progi VT dla zgłoszenia pokoju, sterowanie dla krótkich cykli,
sygnały, które czyta każda analiza, encja pogody, czujnik ESPHome wciąż przypisany; wymieniony
pokój, termostat albo czujnik wciąż w rejestrze Home Assistant i włączony), które znika, i
zgłoszenia z naprawą, którego Home Assistant już nie ma (zakończył je jego przepływ naprawy). Trwałe zgłoszenie z radą tego wpisu, którego
lista nie ma — magazyn zgubiony — znika; zgłoszenie wcześniejszej wersji, które nie jest trwałe,
zostaje nieaktywne i zachowuje swoje „Ignoruj”, gdy jego reguła zgłosi je znowu pod tym samym
ID — i jest usuwane, jak zgłoszone w tym uruchomieniu, gdy jego reguła uzna, że przyczyny nie
ma. Nic nie jest usuwane przy wyładowaniu, przeładowaniu, zapisie ustawień ani zatrzymaniu Home
Assistant; zgłoszenie znika, gdy jego reguła uzna, że przyczyny nie ma, gdy jego dane wejściowe
nie są już wskazane, albo razem z wpisem. Home Assistant zachowuje „Ignoruj” użytkownika
(`dismissed_version`) dla zgłoszenia tworzonego znowu pod tym samym ID — także z nowym
brzmieniem, zmienionym na miejscu — i gubi je przy usunięciu, więc zgłoszenie, którego przyczyna
wróciła, jest znowu widoczne. Dane niedostępne przez jakiś czas niczego nie zmieniają: każda
reguła trzyma zgłoszenie, dopóki nie umie ocenić, i usuwa je tylko wtedy, gdy uzna, że przyczyny
nie ma. Magazyn,
którego brak, którego nie da się odczytać, z nowszej wersji, albo z wpisami nieznanego rodzaju,
z tekstem nie tego rodzaju albo z wartością, która nie jest tekstem, nie daje żadnego z nich:
analizy decydują od nowa. Lista jest zapisywana od razu, gdy zmienia się to, co zgłoszenie
pokazuje, w ciągu 10 minut przy samym stanie reguły, i przy zatrzymaniu. Gdzie zgłoszenie
wymieniałoby kilka pokoi, termostatów, czujników albo obiegów, jest jedno na każdy
(`room_cannot_call`, `zone_cycle_short`, `vt_thermostats_not_counted`, `esphome_no_repeats`,
`installation_empty_circuit`), a jego ID kończy się kluczem — wpisem encji w rejestrze, który
zostaje po zmianie nazwy encji (`advice.room_key`), albo wewnętrznym ID obiegu — więc „Ignoruj”
działa dla każdego osobno, a dodany później dostaje własne, widoczne zgłoszenie; jedno zgłoszenie
dla wszystkich z wcześniejszej wersji (`rooms_cannot_call_<entry>` i `<rodzaj>_<entry>` każdego z
tych rodzajów) jest usuwane przy starcie. Pokój albo termostat, którego wtyczka teraz nie zna —
VT go jeszcze znowu nie przekazał — zachowuje zgłoszenie bez zmian; ten, który VT trzyma, ale
nie liczy, albo którego rejestr już nie ma lub ma jako wyłączony, traci je. Przepływ naprawy
nieliczonego termostatu czyta wpis i klucz termostatu z danych zgłoszenia i proponuje tylko ten
termostat. **Stan bieżący** sterowania albo sygnału ma, jak dotąd, własną regułę.

| Zgłoszenie (początek jego ID) | Rodzaj | Dlaczego |
|---|---|---|
| `room_cannot_call` (jedno na pokój) | rada | spojrzenie na czekanie każdego pokoju wobec progów VT (I22.17) |
| `zone_cycle_short` (jedno na pokój) | rada | sprawdzenie ustawień VT dla każdego pokoju (K4) |
| `vt_thermostats_not_counted` (jedno na termostat) | rada | sprawdzenie ustawień VT; z naprawą: jej przepływ oznacza ten termostat jako celowo poza kotłem |
| `lowest_water_suggestion` (jedno zgłoszenie; teksty `lowest_water_suggestion`, `…_boiler`) | rada | analiza tygodnia (X6): jego brzmienie idzie za tym, kto ustawia wodę — sterowanie ustawione i włączone, a nie to, czy trzyma kocioł w tej chwili — i zmienia się na miejscu; zostaje bez zmian, gdy nie da się nic ocenić (samodzielna bramka z wyłączonym sterowaniem, własny odczyt zwrotny sterowania niedostępny przy wyłączonym sterowaniu); znika, gdy dość spaleń nie jest w większości krótkich, gdy zostało ich za mało, gdy każdy przedział jest w większości krótki (`short_everywhere`), gdy żadne podniesienie nie mieści się pod limitami albo gdy sygnał, który czyta, nie jest przypisany; jego odniesienie czyta się jako oceniany przedział |
| `boiler_power_limit` | rada | analiza długiego spalania; znika, gdy płomień jest znany jako zgaszony, jak znalezione w trakcie spalania; nieznany płomień niczego nie zmienia (G11 E) |
| `dhw_split_suspect` | rada | analiza zachowanych dni (I13.5) |
| `flow_return_swapped`, `outdoor_sensor_indoor`, `…_weather` | rada | analiza wiarygodności ostatniej doby (I19.11) |
| `esphome_no_repeats` (jedno na czujnik) | rada | sprawdzenie ustawień ESP w pierwszych godzinach pracy (I6) |
| `installation_empty_circuit` (jedno na obieg) | rada | sprawdzenie ustawień, zgłaszane z opcji przy każdym uruchomieniu |
| `setup_unfinished`, `changed_default_…` | rada | sprawdzenie ustawień, zgłaszane z opcji przy każdym uruchomieniu |
| `installation_underfloor_…` (dwa) | stan bieżący | blokady sterowania, dopóki ustawienia je mają |
| `thermostat_kind_missing`, `boiler_technology_missing`, `control_options_invalid` | stan bieżący | blokady sterowania |
| `no_zone_known_…`, `vt_decision_unknown_…` | stan bieżący | co robi sterowanie, gdy teraz nie jest znany żaden pokój albo decyzja VT |
| `wall_thermostat_fallback`, `…_unknown` | stan bieżący | sygnał nastawy termostatu ściennego teraz |
| `hot_water_signal_stuck`, `heating_signal_stuck_off` | stan bieżący | sygnał, który teraz utknął; sterowanie nie bierze go wtedy za pobór |
| `circuit_request_stuck` | stan bieżący | sygnał, który teraz utknął; znika, gdy tylko odczyta wyłączenie, po restarcie oceniany znów z zachowanej historii |
| `add_water`, `pressure_high`, `flue_gas_high`, `pressure_falling`, `boiler_fault` | stan bieżący | sygnały kotła teraz; przetrwają przeładowanie, jak dotąd (Y1) |
| `control_state_unreadable`, `hand_back_owed`, `hand_back_owed_after_removal`, `hand_back_taken_by_other`, `hand_back_…`, `control_latched…` | stan bieżący | zaległe oddanie sterowania albo zatrzask (naprawialny: jego przycisk przywraca sterowanie) |
| `control_stopped_heating`, `control_state_not_saved`, `monitor_failed`, `read_back_waiting`, `outdoor_lost_…`, `write_ignored_no_heat`, `setpoint_not_shown`, `no_sign_boiler_heats`, `relay_…`, `vt_command_not_helper` | stan bieżący | co sterowanie robi albo widzi w tej sesji; następne uruchomienie powie znowu |
| `curve_too_low`, `room_short_at_limit` | stan bieżący | korekta sterowania trzymana teraz na granicy; znika z wyłączeniem sterowania |
| `mixing_margin_short_…` (jedno na obieg mieszany) | stan bieżący | sprawdzenie ustawień przy starcie jednostki sterowania (I28): maksimum obiegu mieszanego plus jego zapas wyższe niż granica wody kotła; usuwane przy zatrzymaniu |
| `circuit_water_needed` | trwałe, do naprawy | obiegi, które nie powiedziały, jaką wodę dostają (W32): dwa lub więcej zasilanych prosto z kotła albo jeden sterowany przez inną automatykę; znika, gdy każdy ma odpowiedź albo zostanie usunięty |
| `floor_water_choice` | trwałe, do naprawy | podłogówka, która dzieli z grzejnikami obieg prosto z kotła, a jej wody nikt nie wybrał; oceniane przy każdym odświeżeniu, bez zmian, dopóki pokoje VT nie są znane, znika z każdą odpowiedzią |
| `floor_limit_high` | trwałe, do naprawy | najwyższa woda podłogi powyżej 55 °C, której nikt nie potwierdził, gdy nie jest otwarte żadne z dwóch pytań wyżej, które też by o nią zapytały; oceniane i trzymane jak `floor_water_choice`, znika po potwierdzeniu albo obniżeniu |
| `vt_outdoor_silent_<entry_id>` | stan bieżący | VT nie dostaje nic nowego z czujnika zewnętrznego albo zaraz z jego powodu ograniczy pokoje (W21): własne zgłoszenie alarmu, usuwane przy zatrzymaniu i gdy żaden pokój się nie liczy |
| `rooms_silent` | stan bieżący | pokoje, o których VT nic nie podaje, gdy znany jest inny pokój, 10 minut (W32, Q1, `core/zone_watch.py`); informacyjnie |
| `boiler_lowest_water`, `lowest_water_suggestion_main_curve` | stan bieżący; porada | własna najniższa woda kotła znaleziona próbą (W32, Q2); sugestia najniższej wody oceniona z godzin krzywej głównej |
| `control_latched_probe` | stan bieżący | sterowanie zakończone, bo kocioł nie poszedł za próbą i trzyma własną krzywą przy „wyłącz” (W32) |
| `second_circuit_lost`, `second_circuit_lost_module`, `second_circuit_lost_module_zero`, `hand_back_owed_second` | stan bieżący | obieg mieszany przez kocioł oddany sam i jego oddanie wciąż zaległe (W32, `core/second_circuit.py`) |
| `vt_feature_manager_unsupported`, `vt_reload_once` | stan bieżący | VT tak, jak działa teraz |
| `entity_removed_…` | stan bieżący | dane wejściowe, których teraz nie ma; już trwałe, znika, gdy wrócą albo nie są już wskazane |
| `device_template_invalid_…`, `device_templates_missing` | stan bieżący | pliki urządzeń tak, jak odczytane w tym uruchomieniu |
| `heat_now_return_owed`, `…_after_removal`, `setup_failed_not_heated` | stan bieżący | nastawa wciąż do oddania; nieudane uruchomienie |
| `outdoor_cutoff_on` | informacja o aktualizacji | mówiona raz przy aktualizacji tam, gdzie sterowanie było ustawione (wersja podrzędna 35); naprawialna (przepływ potwierdzenia Home Assistanta); znika po potwierdzeniu, gdy zapisane odcięcie różni się od domyślnych albo gdy wpis tylko monitoruje |
| `outdoor_cutoff_invalid` | stan bieżący | zapisanego odcięcia przy temperaturze zewnętrznej nie da się użyć, więc jest wyłączone, a sterowanie działa; zgłaszane lub usuwane przy każdej konfiguracji z zapisanej wartości |
| `least_pause_invalid_<entry>` | stan bieżący | zapisanej najkrótszej przerwy po grzaniu nie da się użyć, więc nic nie wstrzymuje, a sterowanie działa; zgłaszane lub usuwane przy każdej konfiguracji z zapisanych wartości (ostrzeżenie, nie do naprawy przyciskiem) |
| `valve_guard_invalid` | stan bieżący | zapisanego limitu otwartych zaworów nie da się użyć, więc nic nie wstrzymuje, a sterowanie działa; zgłaszane lub usuwane przy każdej konfiguracji z zapisanych wartości |
| `valves_not_known_<entry>` | stan bieżący | blokada grzania, bo nie da się odczytać otwarcia (W61); jedno zgłoszenie, jego tekst jeden z czterech (`valves_not_known`, `valves_never_told`, każdy też `_frost` blisko zamarznięcia); do naprawienia: jego przycisk ustawia wybór z powrotem na sam alarm; znika wraz z alarmem blokady |
| `valve_not_closed_<entry>` | stan bieżący | zawór trzymany otwarty dla pompy (W9) nie czyta się jako zamknięty 10 minut po pierwszym zapisie zamknięcia; ostrzeżenie, nie do naprawienia; znika, gdy zawór się zamknie albo VT go ruszy |
| `valve_shut_late_<entry>` | stan bieżący | spóźniony zapis wtyczki mógł zamknąć zawór, który VT już otworzył (W9); ostrzeżenie, nie do naprawienia; znika, gdy zawór się ruszy |
| `held_valve_left_<valve>` | trwałe | wtyczka trzymała ten zawór otwarty i nie ma już jak go dopilnować, a zawór nie czytał się jako zamknięty (W9): wpis wyłączono, usunięto albo nie dał się uruchomić na dobre; zaworu od 10 minut nie ma w Home Assistancie; VT już go nie reguluje; albo sterowanie milczy, więc nie ma kto podnieść alarmu. Po jednym na zawór, ostrzeżenie; do naprawienia, ale potwierdzenie tylko je zamyka (`ConfirmRepairFlow`). Przetrwa wpis; znika, gdy 2 minuty później zawór czyta się jako zamknięty albo gdy znika jego notatka |
| `valve_opening_lost`, `rooms_held_long` | stan bieżący | zawór lub przekaźnik nieodczytywalny przez 10 minut; pokoje wstrzymane przez godzinę przez limit, nigdy pokój za mały na samodzielne grzanie, gdy prosiły o ciepło i były o 1 K lub więcej poniżej nastawy; nie do naprawienia, znikają, gdy minie przyczyna, i przy wyładowaniu |
| `reactions_removed`, `vt_settings_moved`, `frost_moved_to_vt` | informacja o aktualizacji | mówiona raz przy aktualizacji, już trwała, zostaje do usunięcia wpisu; żadna z reguł jej nie zmienia |

## 7. Testowanie

Trzy warstwy ([`docs/pl/development/plan.md`, „Test environment”](../development/plan.md#środowisko-testowe)):

1. **Testy rdzenia** (`tests/core/`) — zwykły pytest, bez HA, bez sieci.
2. **Testy integracyjne** — `pytest-homeassistant` 2026.11.3 (Home Assistant 2026.11.3), a na
   najstarszej obsługiwanej wersji `pytest-homeassistant` 2026.11.0 (Home Assistant 2026.11.0; do
   2026-12-15 jego poprzednik `pytest-homeassistant-custom-component` 0.13.375, Home Assistant
   2026.10.4). HA działa wewnątrz procesu testów; bez instancji, bez sieci. Ciągła integracja (CI)
   pobiera też najnowsze VT, 13.0.2, po commicie jego wydania, więc testy z prawdziwym VT działają
   przy każdej zmianie. Pobiera też najnowsze SmartPI, 1.2.1, tylko do wdrożenia na testowy HA:
   wtyczka nie czyta niczego ze SmartPI. Zegar testów jest zatrzymany i przy tak dużej liczbie
   timer przypadający dokładnie na zatrzymany czas nigdy by się nie uruchomił. Dlatego pętla
   zdarzeń testów integracyjnych patrzy 0,00001 s do przodu (`tests/integration/conftest.py`,
   `LOOP_CLOCK_RESOLUTION_S`, automatyczny fixture). Autor testu integracyjnego nie musi nic
   robić, ale powinien wiedzieć, że timer przypadający dokładnie na zatrzymany czas uruchomi
   się od razu, bez przesuwania zegara.
3. **Testowy HA** — osobny kontener (`devenv/`) z wtyczką, VT, SmartPI i symulatorem, w którym
   scenariusze odbiorcze są uruchamiane, zanim cokolwiek trafi do prawdziwego kotła.

**Symulator** (`sim/simulator.py`, z `sim/custom_components/boiler_sim`) modeluje kocioł,
pomieszczenia i pogodę. Scenariusz ustala instalację, pogodę, pobory ciepłej wody i zawory
stref, a w każdym okresie sterowania może wywołać sterownik; polecenia docierają do
symulowanego kotła tak jak przez bramkę. Sterowanie jest testowane tylko na symulatorze.

**Uruchamianie sprawdzeń**: lokalnie uruchamia się tylko to, czego dotyka zmiana. Pull request
uruchamia każdy test raz, na obu wersjach Home Assistanta. Przy zmianie w Pythonie, każde przez
`scripts/env.sh`:

```sh
scripts/env.sh ruff check .
scripts/env.sh ruff format --check .
scripts/env.sh mypy
scripts/env.sh python -m pytest -q -n auto -p no:homeassistant --disable-socket \
    --allow-unix-socket tests/core
scripts/env.sh python -m pytest -q -n auto <those files>
```

[`CONTRIBUTING.md`](../../../CONTRIBUTING.md), „Before a pull request”, mówi, które pliki testów
wybrać i jak sprawdzić próg pokrycia modułu oraz co uruchomić przy zmianie strony, tłumaczenia
albo workflow.

W CI (`.github/workflows/tests.yml`) testy są dzielone na części: dla każdej wersji Home Assistanta
lint, typy i testy rdzenia, a każdy inny test trafia do jednej z równych części działających
równolegle (każda część bierze co N-ty test, `--part K/N`, `tests/parts.py`; dziś sześć). Każda
część zapisuje, ile testów zebrała i ile zachowała, a przebieg przechodzi tylko wtedy, gdy zapisy
dają razem każdy test, raz. Pokrycie liczy gałęzie, a każdy moduł ma własny próg: 95 %, a dla
`config_flow.py` 100 % (`pyproject.toml` ustawia 95 % dla całości). Części i testy dokumentów idą na
darmowych maszynach ARM GitHuba (`ubuntu-24.04-arm`): cztery testy równocześnie, a na x64 dwa, więc
najwolniejsza część trwa około połowy czasu (zmierzone na pięciu przebiegach). Strona i testy w
przeglądarce nic na ARM nie zyskują i zostają na x64 (`ubuntu-latest`), razem z wczesnymi
ostrzeżeniami i małymi zadaniami. Wczesne ostrzeżenia uruchamiają testy z najnowszym `vtherm_api`,
najnowszym Versatile Thermostat i SmartPI oraz najnowszym SDK VTherm Dashboard. Każde działa tam,
gdzie jego wydanie różni się od przypiętego: przy pull requeście do `main`, w przebiegu, który
znalazł znacznik (`scripts/ci_select.py`), ręcznie i co tydzień według harmonogramu, który GitHub
uruchamia z `main`. Zostają na x64, więc raz w tygodniu każdy test idzie też na x64, ale tylko na
obsługiwanej wersji Home Assistanta; najstarsza wersja nie jest tam uruchamiana. Te dwa, które
uruchamiają każdy test, robią to w tych samych częściach, a ponieważ żadne zadanie ich nie zbiera,
każda część sprawdza własny zapis zaraz po swoich testach (`scripts/ci_select.py check-record`): że
to część z podziału i że zachowała choć jeden test.

Pull request do `qas`, który zmienia same dokumenty (Markdown w `docs/<język>/`, pliki README,
`CONTRIBUTING.md`, `CLAUDE.md`, `devenv/README.md`, `CHANGELOG.md`), nie uruchamia pełnego
zestawu. Zadanie „Documents' tests – not the full set” uruchamia tylko testy, które czytają
dokumenty (`DOCUMENT_TESTS` w `scripts/ci_select.py`; lista, którą drukuje
`python scripts/ci_select.py document-tests`), na jednej wersji Home Assistanta i na maszynie
ARM, w około dwie minuty. To samo dotyczy pusha po scaleniu. Przebieg nie zostawia znacznika i nie
uruchamia wczesnych ostrzeżeń, więc pull request z `qas` do `main` zaraz po takim scaleniu
uruchamia pełny zestaw sam. Każdy inny plik w zmianie, inna gałąź docelowa albo usunięty,
przemianowany lub zamieniony w dowiązanie dokument uruchamia pełny zestaw.

Strona „Smart Boiler”, w `frontend/`: `../scripts/env.sh npm test` i `../scripts/env.sh npm run build`
(najpierw sprawdzenie typów); zbudowane pliki trafiają do repozytorium.
`../scripts/env.sh npm run screenshots` rysuje zbudowaną stronę na przykładowych danych
(`frontend/preview/index.html`) w Chromium bez okna — jasny i ciemny motyw, komputer i telefon,
administrator i zwykły użytkownik — do `.tmp/screenshots/` i zgłasza błąd przy każdym błędzie na
stronie; `scripts/bootstrap_browser.sh` umieszcza to Chromium i potrzebne mu biblioteki systemowe
w `.tools/`.

Testy w przeglądarce, w `frontend/` po zbudowaniu, sprawdzają układ w tym Chromium przy 1280
i 390 px: nic nie wychodzi poza swoją kartę, żaden tekst nie jest ucięty bez wielokropka, żadne
słowo nie jest rozdzielone na dwie linie, karty obok siebie mają równą wysokość, schemat mieści się
w swojej wysokości. Najpierw sprawdzają same siebie, na stronie z celowo zrobionymi błędami.
`../scripts/env.sh npm run e2e:page` (T3) uruchamia je na widokach strony „Smart Boiler”, na tych samych
przykładowych danych. `../scripts/env.sh npm run e2e:dashboard` (T2) uruchamia je w prawdziwym
VTherm Dashboard: jego wydany frontend (0.5.2) na tych samych danych, z zastępstwem Home Assistant
(`frontend/e2e/harness/`); zgłasza też błąd, gdy panel nie mógł pokazać jakiejś części, i przy
każdym błędzie na stronie. `scripts/env.sh scripts/bootstrap_dashboard.sh` umieszcza to wydanie
w `.tools/vtherm_dashboard/0.5.2/`, sprawdzone z opublikowanym SHA-256. `npm run e2e` uruchamia oba,
a `npm run e2e -- <zestaw>` (`dashboard` albo `page`) jeden z nich: CI uruchamia te dwa zestawy w
dwóch zadaniach obok siebie, każde jako `npm run e2e -- <zestaw>`.
Zrzuty ekranu trafiają do `.tmp/screenshots/page/` i `.tmp/screenshots/dashboard/`. Bez Chromium
albo bez panelu test mówi o tym i jest pomijany; z `E2E_REQUIRED=1`, jak w CI, kończy się błędem.
Zastępstwo nie umie narysować własnych elementów Home Assistant (`ha-card`, `ha-selector`): tam
panel i wtyczka pokazują swój prostszy wygląd i to właśnie sprawdzają te testy.

