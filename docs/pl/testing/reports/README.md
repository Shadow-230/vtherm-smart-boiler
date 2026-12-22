[English version](../../../en/testing/reports/README.md)

# Raporty z testów

Status: aktualny.

Każde wydanie ma raport z testów, które przeszła jego wersja: `docs/en/testing/reports/<version>.md`
(decyzja użytkownika z 2026-10-08). Dopóki wersja nie ma nazwy (`docs/en/development/plans/plan-0.2.md`, K4 i K5),
raport w trakcie pisania to `unreleased.md`. Nazwę wersji dostaje po wydaniu, przy porządkowaniu
dokumentów w `qas` (same dokumenty), a nie przed nim. Beta albo kandydat do wydania (`-beta.N`,
`-rc.N`) zostawia `unreleased.md`; tak porządkuje się tylko zwykłe wydanie.

Każda wersja dostaje też obok jeden raport prostym językiem, `<date>-test-report.md`, nazwany od
daty pierwszego przebiegu testów: co przetestowano, wyniki według obszarów, znalezione problemy
i decyzje, których wymagają, prostymi słowami dla czytelnika, który nie zna kodu (prośba
użytkownika z 2026-10-11). Każdy następny przebieg tej samej wersji jest dopisywany do tego
raportu, a nie opisywany w nowym (właściciel, 2026-12-22; wcześniej każdy przebieg miał swój).

Każdy raport z testów jest tylko po angielsku, także ten w trakcie pisania (właściciel,
2026-12-20). Raport wydanej wersji to historia: zostaje taki, jak go napisano, i nie jest już
zmieniany. Raport w trakcie pisania:
[`unreleased.md`](../../../en/testing/reports/unreleased.md). Z raportów po polsku raport 0.2.3 to
krótka strona, która mówi, co zawiera raport, a raporty 0.2.4 do 0.2.7 zachowały polski tekst,
który miały; nowych nie przybywa.

## Co zawiera raport

1. **Wersja i kod** — wersja, przetestowany commit, daty.
2. **Środowisko** — Home Assistant (wersja, na której zbudowano wtyczkę, i najstarsza obsługiwana),
   Versatile Thermostat, SmartPI, `vtherm_api`, które zainstalował Home Assistant, Python.
3. **Testy automatyczne** — liczby testów rdzenia (bez Home Assistant) i pozostałych, oczekiwane
   niepowodzenia i dlaczego, lint i typy, przebiegi CI, w tym przebieg, w którym ten kod
   przeszedł pełny zestaw.
4. **J4 w testowym Home Assistant** — każdy scenariusz z identyfikatorem, co sprawdza, wynik, data
   i dowody (co zapisano do kotła, jakie stany i alarmy widziano); przebiegi przejrzane ręcznie,
   z uzasadnieniem.
5. **Kryterium startów** — starty na godzinę i temperatury w pokojach z jego czterech przebiegów,
   stosunek do kryterium i wyniki z testu w procesie.
6. **Czego nie uruchomiono i dlaczego** — scenariusze, do których prawdziwy Home Assistant nie
   sięga, albo odłożone na później.
7. **Ustalenia i znane ograniczenia** — co znalazły przebiegi, wraz z tym, co dalej.

## Jak powstaje część J4

Testowy Home Assistant to dedykowany testowy LXC (`docs/pl/testing/test-environment.md`). Jego
instancje są wdrażane poleceniem `scripts/deploy_test.sh --instance N [--config NAME]` i
konfigurowane tak, jak mówi sekcja 4 pliku `docs/pl/testing/test-environment.md`. Raport podaje
przetestowany commit oraz wersje VT i SmartPI z zapisu wdrożenia (`COMMIT`, `VT`, `SMARTPI` i
najnowsze widziane wydania, `VT_NEWEST` i `SMARTPI_NEWEST`). Program sprawdza tylko commit:
odmawia pracy tam, gdzie zapis nie podaje commita z GitHuba. Z `--own-vt` zapis ma `own` przy VT
i SmartPI, a raport mówi, skąd odczytano wersje instancji. Scenariusze uruchamia program w
`devenv/j4/`.

Przebieg startuje się tak: `HA_INSTANCE=N scripts/env.sh python devenv/j4/<skrypt>.py ID...`, z
identyfikatorami scenariuszy po nazwie skryptu (`run.py B1 C2`); `HA_INSTANCE` wybiera instancję (1, gdy go nie ustawiono).
Długi przebieg (`run.py L1`, liczbę godzin ustawia `J4_HOURS`) trwa dłużej niż dwie godziny
polecenia w tle i działa odłączony.

Każdy scenariusz zaczyna się i kończy w czystym stanie — sterowanie wyłączone i oddane, usterki
symulatora wyczyszczone, strefy grzeją do swoich wartości zadanych — i sprawdza to, co sprawdza
test akceptacyjny w procesie dla tego samego scenariusza (`tests/integration/test_acceptance.py`):
stany wtyczki, alarmy i zgłoszenia naprawy oraz każde polecenie wysłane do bramki, przechwycone na
żywo przez WebSocket w Home Assistant. Jego wyniki wraz z dowodami są dopisywane do
`research/<date>-j4-results.md` (poza gitem; `RESULTS` w `devenv/j4/run.py`) albo do pliku, który
wskazuje zmienna środowiskowa `J4_RESULTS`; raport bierze je stamtąd. Program uruchamiający
czyta, gdzie się połączyć, tylko z `devenv/local.env`.

## Skrypty programu uruchamiającego

Są w `devenv/j4/`. Skrypty, które uruchamiają scenariusze, opierają się na `run.py` i piszą do tego
samego pliku z wynikami.

- `run.py` — program uruchamiający i większość scenariuszy; większość pozostałych skryptów ze
  scenariuszami go importuje.
- `paths.py` — scenariusze ścieżki przez przekaźnik (instancja 6), przez encję (7) i bramki
  samodzielnej (8).
- `restart.py` — B3, czysty restart Home Assistant, i B6, zabity kontener.
- `corrections.py` — scenariusze poprawek z 2026-10-10 (G11): limit i ostrzeżenie korekty
  komfortu, reguła długiego palenia.
- `cutoff.py` — OC1 do OC6, odcięcie przy temperaturze zewnętrznej i czujnik zewnętrzny pominięty
  także po restarcie.
- `rooms.py` — własne urządzenia pokoju: czujnik temperatury, który zawodzi, okno, które się
  otwiera.
- `vt_boiler.py` — centralny kocioł VT decydujący, czy kocioł grzeje.
- `mixing.py` — MV1 do MV8, obieg za zaworem mieszającym.
- `tank.py` — prośba o ciepłą wodę i liczniki zapłonów kotła, na instancji samodzielnej.
- `upgrade.py` — Y1 i Y2, aktualizacja z zapisanych danych dwóch wcześniejszych bet.
- `upgrade_stores.py` — zapisane dane, od których zaczynają te scenariusze, i ich sprawdzenia.
- `device_files.py` — X1, zepsuty plik urządzenia i odmowa wtyczki.
- `ems_esp_mqtt.py` — N11, dane kotła z EMS-ESP słyszane na własnym brokerze MQTT stanowiska.
- `sidebar.py` — P3, samo ustawienie „Strona Smart Boiler w menu” zapisane osobno.
- `vt_dashboard.py` — DB1, wtyczka w prawdziwym VTherm Dashboard.
- `vt_dashboard.mjs` — krok DB1 w przeglądarce: tylko patrzy, a ocenia scenariusz.
- `page_checks.py` — co strona Kotła czyta z wtyczki (scenariusz P2), jako czyste sprawdzenia.
- `history_copy.py` — sprawdzenia, że historia skopiowana przy starcie zgadza się z zapisaną.
- `fahrenheit.py` — T1, co wtyczka pokazuje, gdy Home Assistant działa w °F, jako czyste
  sprawdzenia.
- `base.py` — cofa opcje instancji do bazy (`gateway`, `starts` albo `mixing`).
- `options.py` — opcje, z którymi instancja jest konfigurowana, jako dane.
- `walk.py` — zapisuje opcje przez REST API Home Assistant pozycja po pozycji, tak jak robi to
  użytkownik.
- `setup_instance.py` — konfiguruje wyczyszczoną instancję dla roli (gateway, starts, relay,
  entity, standalone) albo jej wpis MQTT.
- `vt_cycle.py` — przełącza każdy termostat VT instancji na cykl N minut.
- `lib.py` — mały klient jednej instancji; łączy się tylko z adresem, który podaje
  `devenv/local.env`.

Skrypty z samymi czystymi sprawdzeniami (`page_checks.py`, `history_copy.py`, `fahrenheit.py`,
`upgrade_stores.py`) uruchamiają też testy w procesie w `tests/`.
