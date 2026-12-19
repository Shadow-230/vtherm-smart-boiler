[English version](../../../en/testing/reports/unreleased.md)

# Raport z testów — wersja niewydana (po 0.2.6)

Status: aktualny.

Przebiegi po wydaniu 0.2.6. Jego raport to [`0.2.6.md`](0.2.6.md); raport 0.2.5, z przebiegami
między 0.2.4 a nim, to [`0.2.5.md`](0.2.5.md); 0.2.4 zawiera kod 0.2.3, którego raport, ze
wszystkimi przebiegami przed nim — J4 na testowym Home Assistant od 2026-10-08 do kodów aj, ak i al
z 2026-12-13, testy automatyczne i znaleziska —, to [`0.2.3.md`](0.2.3.md), a raport samego 0.2.4
to [`0.2.4.md`](0.2.4.md). Raporty prostym językiem z tych przebiegów to
[`2026-12-18-ao-test-report.md`](../../../en/testing/reports/2026-12-18-ao-test-report.md) (kod ao,
18 i 19 grudnia) i
[`2026-12-19-ap-test-report.md`](../../../en/testing/reports/2026-12-19-ap-test-report.md) (kod ap,
19 grudnia), tylko po angielsku.

| | |
|---|---|
| Wersja | manifest mówi 0.0.0 od #534 (wydanie wpisuje wersję z tagu do swojego zipa); przetestowane commity to `qas` 634eb54a (kod ao) i bcea18fc (kod ap) |
| Testy automatyczne | sprawdzenia pull requestów (część 3) |
| J4 | kod ao, część 4.1: 21 przebiegów, wszystkie przeszły; ręcznie odcięcie zewnętrzne na ścieżkach przekaźnika i samodzielnej, strony w czasie odcięcia, jego pola przez zapisy, a 2026-12-19 przy własnej wartości, poza zakresem i z Home Assistantem w °F; bez błędu w odcięciu; F40 we wtyczce sprzed tego kodu (dwa czujniki temperatury błędne w °F); L62 do L65 dla runnera, O7 i O9 na stronie, O8 w formularzu. Kod ap, część 4.2: poprawki F40, O7, O8, O9, L62 i L64 z #541 działają — 8 przebiegów przeszło, pozycje w °F i teksty ręcznie; nowe: O10 (notka o braku pompy na przekaźniku, który nic więcej nie czyta) i L66 (żaden krok J4 nie czyta czujników wtyczki w °F) |

## 1. Wersja i kod

| Kod | Commit | Co to jest | Testowano |
|---|---|---|---|
| ao | `qas` 634eb54a | 46eb16c2 (kod an) + #523 (#521 S3 znów zapisuje krzywą podłogi, L60 i L61; #522 przygotowanie 0.2.5), #526 (#525 opis zmian 0.2.5), #529 (#527 plany; #528 „Kocioł teraz” rysuje płynącą wodę bez wybranego sygnału pompy, W35), #532 (#531 przygotowanie 0.2.6), #535 (#534 wydanie z `main` bez zmiany żadnego pliku, W36: manifest 0.0.0, `hacs.json` instaluje zip z wydania), #539, scalony 2026-12-18 22:24:28 UTC, 28 sprawdzeń przeszło i 3 pominięte (#537 plany; #538 odcięcie zewnętrzne, W33: centralne ogrzewanie wstrzymane powyżej temperatury zewnętrznej, opcje w wersji minor 35 i jednorazowe powiadomienie, czujnik binarny, dziennik zdarzeń, strona, widżety, diagnostyka i narzędzia MCP; `sim/custom_components/j4_faults` usuwa nowe powiadomienie przy swoich przywróceniach, 7 linii; nowe scenariusze J4 od OC1 do OC5) | 2026-12-18, 22:34–23:23 UTC |
| ap | `qas` bcea18fc | 634eb54a (kod ao) + #542, scalony 2026-12-19 09:52:01 UTC, 28 sprawdzeń przeszło: #540 (raport z kodu ao, same dokumenty) i #541, scalony do `dev` o 09:43:46 UTC, 17 sprawdzeń przeszło i 3 pominięte — poprawki po kodzie ao: F40 (`sensor.py`: jednostka własna czujnika temperatury zostaje °C, Home Assistant ją przelicza), O8 (`config_flow.cutoff_placeholders`: w °F teksty progu i pasma takie, jak pokazują je ich pola), O9 (`frontend/src/journal.ts`: zmiana ustawienia w jednostce Home Assistanta, różnica jako °C albo °F, nigdy K; strona przebudowana), O7 (notka o braku pompy i pomoc „Pompa pracuje” podają swój warunek), L62 (G2 i X1 sprawdzają pola odcięcia), L64 (`cutoff.room_calls` czeka na własne wezwanie salonu, pełne wypełnienie i włączony zawór, 70 s z rzędu) oraz ich testy | 2026-12-19, 09:59–10:54 UTC |

0.2.6 (`main` ee92986d) zawiera wtyczkę z `qas` a9a94962, więc jego zmianę #528 obejrzano na
stanowisku po raz pierwszy tutaj (4.1). Sposób wydawania z #534 sprawdzono 2026-12-17 na
v0.2.7-rc.1 przez własny Marketplace Home Assistanta (W36-Q1, na instancji 2): nie powtarzano.

## 2. Środowisko

| Część | Wersja |
|---|---|
| Home Assistant | 2026.12.1 (najstarsza obsługiwana przez wtyczkę: 2026.11.0, `hacs.json`) |
| Versatile Thermostat | 12.1.1 (tag `12.1.1`, b81c03f) |
| SmartPI | 1.1.3 (tag `1.1.3`, 18ae93e) |
| VTherm Dashboard | 0.4.0 (ZIP z wydania, skrót sprawdzony 2026-12-16) |
| `vtherm_api` | 0.14.1 |
| Python | 3.14.10 (z obrazu Home Assistanta) |

Takie samo jak dla kodu an. 634eb54a z komponentami symulatora trafił na pięć instancji, ich
`.storage` i recorder skopiowane wcześniej (`config/.pre-634eb54-2026-12-18`), każdy kontener
utworzony od nowa: 1 (bramka z termostatem OpenTherm), 3 (przekaźnik), 7 (encja) i 8 (samodzielna)
zaktualizowane na miejscu, 22:34–22:40 UTC; 2 postawiona od nowa jako bramka własnym skryptem
runnera (`setup_instance.py`, który odpowiada na drugie pokazanie formularza „Tryb sterowania”),
22:42–22:44 UTC. Pierwsza próba na 2 zatrzymała się przy usuwaniu starych plików wtyczki: Home
Assistant zapisał w nich własne pliki w czasie W36-Q1, gdy `custom_components` instancji 2 był
zamontowany z prawem zapisu; usunięto je jako root i postawiono instancję jeszcze raz (sprawa
stanowiska, nie wtyczki). 4, 5 i 6 nie ruszano (działa na nich wtyczka z 67dc3dee). Baza runnera
nie zmieniła się od kodu am (`devenv/j4/options.py`, `base.py` i pliki ról są te same), więc na
miejscu nie przechodzono bazy od nowa. Manifest na wszystkich pięciu mówił 0.0.0 (#534). Po
przebiegach dziennik wtyczki był czysty na 2, 3 i 8; na 1 tylko własne ostrzeżenie Y1 o
ograniczeniu modulacji, na 7 tylko własne ostrzeżenia N1 „write failed”, gdy jego urządzenie było
poza zasięgiem.

Kod ap, ten sam zestaw: bcea18fc z komponentami symulatora zaktualizowany na miejscu na 1 (bramka),
2 (bramka) i 3 (przekaźnik), ich magazyn i recorder skopiowane wcześniej
(`config/.pre-bcea18f-2026-12-19`), każdy kontener utworzony od nowa, 09:59–10:05 UTC. Żaden plik
bazy się nie zmienił (`base.py`, `devenv/config/`, symulator), więc nie przechodzono bazy od nowa.
4, 5 i 6 zostają przy wtyczce z 67dc3dee, 7 i 8 przy 634eb54a: żaden przebieg ich nie dotknął. Po
przebiegach dziennik wtyczki czysty na wszystkich trzech; sterowanie wyłączone; własne zgłoszenia
stanowiska `zone_cycle_short` jak wcześniej, a na 3 powiadomienie o aktualizacji z kodu ao, nigdy
tam nie zamknięte.

## 3. Testy automatyczne

Na #539 (`dev` → `qas`): 28 sprawdzeń przeszło i 3 pominięte — testy na najstarszej obsługiwanej i
na obsługiwanej wersji Home Assistant (rdzeń i cztery części każda), wczesne ostrzeżenia na
najnowszym Versatile Thermostat i SmartPI, najnowszym `vtherm_api` i najnowszym SDK VTherm
Dashboard, strona Kotła i jej testy w przeglądarce, hassfest i sprawdzenie HACS. Opis #538 podaje
lokalne liczby przed scaleniem — testy rdzenia 4113, pozostałe 7901 i 1 pominięty, vitest 1588 w
60 plikach, testy w przeglądarce z nowym przypadkiem `now-outdoor-cutoff`, `ruff` i `mypy` czyste
—; tutaj nie powtarzane. Od #523 do #535: sprawdzenia pull requestów, które niosą, przeszły (17
przeszło i 3 pominięte na każdym z #521, #522, #528, #531 i #534).

Kod ap: na #542 (`dev` → `qas`) 28 sprawdzeń przeszło, w tym wczesne ostrzeżenia; na #541 (do
`dev`) 17 przeszło, a 3 wczesne ostrzeżenia pominięte. Opis #541 podaje lokalne liczby — testy
rdzenia 4113, pozostałe 7980 i 1 pominięty, vitest 1601 w 60 plikach, `ruff` i `mypy` czyste —; jego
testy poprawek: `test_cutoff_placeholders_units.py` i `test_temperature_sensors_units.py` (nowe),
`test_journal_units.py` (nowy) i `journal-entries.test.ts` oraz własne testy runnera w
`test_j4_cutoff.py`, `test_j4_device_files.py` i `test_j4_scenarios.py`. Tutaj nie powtarzane.

## 4. J4 w testowym Home Assistancie

### 4.1 `qas` 634eb54a: odcięcie zewnętrzne, „Kocioł teraz” bez sygnału pompy, podłoga w S3 (kod ao, 2026-12-18)

Zawężone do zmian: scenariusze, które wymienia „J4 impact” w #523 i #539 (od OC1 do OC5, Y1, Y2,
Z5, C2, E5, G2, X1, S3, S4), po jednym przebiegu grzania na każdej pozostałej ścieżce zapisu (R1
przekaźnik, N1 encja), DB1 na każdej instancji, na której działał scenariusz (#528 i odcięcie
zmieniają „Kocioł teraz” i widżety), oraz ręcznie to, czego żaden scenariusz nie dosięga. Odcięcie
działa tylko powyżej 20 °C na zewnątrz; każdy inny scenariusz działa przy 3 °C, gdzie nigdy nie
wstrzymuje. Pięć instancji równolegle, 22:37–23:23 UTC.

| ID | Instancja | Czas (UTC) | Wynik | Co pokazał |
|---|---|---|---|---|
| OC1 | 1 (bramka) | 22:37–22:43 | pass | przy 25 °C, salon woła: brak ciepła przez 60 s — pomocnik VT włączony, CH enable bramki wyłączone i brak płomienia przy 13 z 13 odczytów —, sterowanie bezczynne z powodem `outdoor_cutoff`, „Wezwanie do grzania” `outdoor_cutoff`, „kocioł nie daje ciepła” włączone z `outdoor_cutoff`, czujnik binarny „Odcięcie zewnętrzne” włączony, w dzienniku zdarzeń `cutoff_start`; przy 19,5 °C, w paśmie, nadal brak i bez końca; przy 18,5 °C ciepło po 10 s, czujnik binarny wyłączony, `cutoff_end` |
| OC2 | 1 | 22:43–22:53 | pass | odcięcie przy 25 °C: oba sygnały zewnętrzne utracone na 180 s — nadal brak ciepła przy 37 z 37 odczytów, wartość zatrzymana, jej źródło `held`; z powrotem — nadal brak, bez początku ani końca w dzienniku zdarzeń; „Ochrona przed mrozem” VT, salon 4 °C — wezwanie przeciwmrozowe VT wstrzymane, brak ciepła; wpis przeładowany przy 25 °C — odcięcie znów działa po okresie rozpoznawania, brak ciepła przez 60 s, sterowanie włączone. Przy przeładowaniu wtyczka oddała kocioł termostatowi przewodowemu na czas swojej przerwy (`setpoint 20`, `CH on`, potem `setpoint 0`), jak przy każdym przeładowaniu; płomień wyłączony od 22:43 do 22:54 |
| OC3 | 1 | 22:53–22:54 | pass | próg 10 °C z pasmem 1,5 K (ciepło wraca przy 8,5 °C) odrzucony na polu pasma, `outdoor_cutoff_below_floor`; nic nie zapisane, „Tryb sterowania” i Stan sterowania nadal 20 °C z 1 K |
| Y1 | 1 | 22:55–22:59 | pass | ze stanu beta.1: migracja do minor 35, najpierw należne oddanie kotła, żadnego polecenia modulacji, ostrzeżenie o ograniczeniu; jednorazowe powiadomienie `outdoor_cutoff_on_<entry>` z progiem 20 °C; sterowanie zablokowane pytaniem o ogrzewanie podłogowe, aż odpowiedziano „nie”, potem przejmuje kocioł |
| Y2 | 1 | 22:59–23:01 | pass | ze stanu beta.2: minor 35, krzywa w granicach 1 K, powiadomienie o odcięciu, pozostałości ciepłej wody nieruszone, nic nie zapisane dla ciepłej wody, sterowanie przejmuje kocioł |
| DB1 | 1 | 23:03–23:05 | pass | wtyczka w VTherm Dashboard 0.4.0 |
| G2 | 2 (bramka, postawiona od nowa) | 22:44–22:47 | pass | „Tylko monitorowanie” zapisane, przełączenie odrzucone, nic nie zapisane do kotła; pełne sterowanie zapisane znowu. Jego sprawdzenia nie sięgają pól odcięcia (L62; ręcznie niżej) |
| C2 | 2 | 22:47–22:54 | pass | czujnik zewnętrzny uszkodzony: zamiast niego encja pogody (`outdoor_weather`), nastawa utrzymana |
| E5 | 2 | 22:54–23:04 | pass | „Zatrzymany” w VT przy palącym się palniku: CH enable bramki wyłączone 0,0 s po nim, sterowanie bezczynne 2,0 s po nim, wyłączone przez następne 30 s, bez oddania kotła, bez zgłoszenia mrozu |
| X1 | 2 | 23:05–23:12 | pass | plik urządzenia bramki uszkodzony: sterowanie tylko monitoruje, kocioł oddany; „Tryb sterowania” zachowuje pełne sterowanie, a zapis przyjmuje „Sterowanie włączone”; plik z powrotem, sterowanie znów przejmuje kocioł. Jego sprawdzenia nie czytają pól odcięcia (L62) |
| OC4 | 2 | 23:13–23:17 | pass | oba sygnały utracone, zapisany odczyt sprzed dwóch godzin: ciepło tam, gdzie VT woła, po starcie, status `no_live_reading` na `cold_day`, czujnik binarny wyłączony; sygnały z powrotem przy 25 °C: znów wstrzymane po 10 s, brak ciepła przez 60 s, `cutoff_start` |
| OC5 | 2 | 23:17–23:20 | pass | odcięcie przy 25 °C, czujnik utracony: 17,5 °C z encji pogody pokazane ze źródłem `weather`, nadal brak ciepła przez 60 s, bez końca, wszystko w ciągu godziny; czujnik z powrotem przy 17 °C: ciepło po 10 s, `cutoff_end` |
| DB1 | 2 | 23:21–23:23 | pass | |
| R1 | 3 (przekaźnik) | 22:42–22:46 | pass | przekaźnik włączony przy otwartym zaworze, wyłączony 130 s po zamknięciu zaworów (120-s przytrzymanie), znów włączony |
| DB1 | 3 | 22:53–22:55 | pass | |
| N1 | 7 (encja) | 22:39–22:43 | pass | trzymane urządzenie poza zasięgiem przez 20 s: nastawa i przełącznik grzania wysłane znowu, bez alarmu, grzeje |
| DB1 | 7 | 22:44–22:46 | pass | |
| S3 | 8 (samodzielna) | 22:39–22:44 | pass | obieg podłogi usunięty, krzywa zapisana pod sterowaniem: nastawa utrzymana przy 90 z 90 odczytów, bez oddania kotła, dziennik zdarzeń `settings`, `kept_at_save`; obieg przywrócony z krzywą — linia bazy S4 znów zawiera `mixing.mixing_shift` 0,0 (L61 naprawione) |
| S4 | 8 | 22:44–22:45 | pass | napęd podłogi reguluje (polecenie 29,5 odczytane z powrotem), zapis oddał kocioł z `mixing_holding` (dziennik wtyczki o 22:44:23) |
| Z5 | 8 | 22:46–22:49 | pass | podniesienie ze starego przebiegu (56,0 °C) przywrócone raz do 50,0 °C; migracja do minor 35 bez pola skryptu; bez zgłoszenia naprawy z wartością ciepłej wody, bez prośby. Jego sprawdzenia nie patrzą na powiadomienie o odcięciu, które według #539 jego przywrócenie teraz usuwa: na 8 było o 22:44, a o 23:38 go nie było |
| DB1 | 8 | 22:59–23:01 | pass | |

**Powiadomienie po aktualizacji** (odczytane zaraz po wdrożeniu, 22:37–22:44 UTC): na czterech
instancjach zaktualizowanych na miejscu wpis w minor 35, żaden klucz odcięcia nie zapisany i jedno
ostrzeżenie o odcięciu w Naprawach, `outdoor_cutoff_on_<entry>` (obok własnych `zone_cycle_short`
stanowiska, na wszystkich pięciu), do zatwierdzenia, z wartościami próg „20 °C”
i pasmo „1 °C”; na 2, postawionej od nowa, minor 35 i bez powiadomienia. Czujnik binarny
„Odcięcie zewnętrzne” wyłączony przy 3 °C na wszystkich pięciu, 20 °C z 1 K.

**Ręcznie: odcięcie na ścieżkach, których nie biorą OC1 do OC5** (własne kroki OC1 z
`devenv/j4/cutoff.py`, uruchomione na innej instancji z próbkowaniem co 10 s):

- Przekaźnik, 3, 22:48–22:52: decyzja włącz/wyłącz (`_on_off_decision`; przekaźnik nie ustawia
  temperatury wody). Z przekaźnikiem symulatora czytanym zamiast CH enable bramki: przy 25 °C i przy
  19,5 °C przekaźnik wyłączony przy 13 z 13 odczytów w każdym kroku, gdy VT wołał, powód
  `outdoor_cutoff`, czujnik binarny włączony, `cutoff_start`, bez końca w paśmie; przy 18,5 °C
  przekaźnik włączony po 10 s, `cutoff_end`. Pass.
- Samodzielna z podłogą za zaworem mieszającym, 8, 22:51–22:58: brak ciepła przy każdym odczycie w
  czasie odcięcia (CH enable wyłączone, brak płomienia); zadana podłogi 20,0 °C, najniższa jej
  krzywej przy 25 °C, a jej zawór z 81,8 % do 0 % w około 3,5 minuty, obieg nadal `regulating`;
  przy 18,5 °C ciepło po 10 s (`demand`, `mixing_only`), `cutoff_end`. Zawór na 8 ma napęd A
  (regulator przyjmujący zadaną, `setup_instance.py` `MIXING_ROLES`): przy odcięciu wtyczka pisze do
  niego zadaną krzywej jak wcześniej, a zawór zamknął się, bo woda zmieszana była powyżej niej;
  wyczyszczone roszczenia, które zamykają zawór „jak przy »Zatrzymany«” (#538,
  `core/controller.py`), działają na napęd B, zawór przyjmujący położenie, który ma tylko 7 (L63).
  Trzy sprawdzenia OC1 nie przeszły w tym przebiegu: przy 25 °C VT wołał tylko przy 4 z 13 odczytów
  — pomocnik VT wyłączony od 22:52:29 do 22:56:32, salon na 100 % od 22:52:11, ale włączony dopiero
  w następnym cyklu VT (historia Home Assistanta na 8) —: czas VT, nie wtyczka (L64). W paśmie VT
  wołał przy 13 z 13 odczytów, bez ciepła.

**Ręcznie: strony w czasie odcięcia** (1, 23:07–23:12 UTC, własne kroki pakietu: `hold_at_warm`,
potem `back_to_base`; headless Chromium, po polsku, 1280 px; bez błędu konsoli, strony ani
rysunku): gdy VT woła, nagłówek Przeglądu mówi „Postój · VT woła — ogrzewanie wstrzymane powyżej
20,0 °C (na zewnątrz 25,0 °C)”, „Kocioł teraz” mówi to samo w kotle, Stan i alarmy ma kartę
„Odcięcie zewnętrzne” (próg, pasmo, temperatura na zewnątrz, źródło, od kiedy), dziennik zdarzeń
jego początek i koniec; przegląd VTherm Dashboard i nasza zakładka pokazują ten sam tekst. Gdy VT
nie woła (między jego cyklami), powód nie jest pokazany, z założenia; czujnik binarny zostaje
włączony. Diagnostyka zawiera `control.outdoor_cutoff` (holding, próg, pasmo, źródło, od kiedy).

**Ręcznie: pola odcięcia przez zapisy** (1, 23:20–23:21 UTC): 22 °C z 2 K zapisane w „Trybie
sterowania”; zapisane znowu z podanym tylko trybem sterowania — nadal 22 z 2; „Tylko
monitorowanie” (jego formularz ukrywa te trzy pola), potem znów pełne sterowanie — nadal 22 z 2 w
formularzu i w Stanie sterowania; wartości domyślne przywrócone. Pass. Tego nie sprawdzają G2 i X1
(L62).

**Ręcznie: „Kocioł teraz” bez wybranego sygnału pompy** (3, 22:56–22:58 UTC, przekaźnik grzeje,
płomień włączony): kocioł mówi „pali · nie wiadomo, czy na ogrzewanie, czy na ciepłą wodę”, rury
szare i woda nie jest rysowana jako płynąca — reguła #528 (`movesOn`) potrzebuje strony palnika, a
kocioł dwufunkcyjny instancji z przekaźnikiem nie ma sygnału ciepłej wody. Notka pod rysunkiem mówi,
że woda jest rysowana jako płynąca, „gdy palnik pali” (O7). Żadna instancja na stanowisku nie ma
niewybranego sygnału pompy przy znanej stronie (L65).

**Ręcznie, 2026-12-19: odcięcie przy własnej wartości, poza zakresem i w °F** (2, bramka postawiona
od nowa; jej storage skopiowany wcześniej; kroki z `devenv/j4/cutoff.py`; przed każdym oknem
oczekiwanie na włączony zawór salonu, a od 08:07 na jego pełne wezwanie we własnym cyklu —
`on_percent` 1 i zawór włączony w tym cyklu —, po tym jak pierwsze okno w °F nie przeszło przy samym
zaworze (L64); na pytanie właściciela):

- Własna wartość, 07:56–08:02 UTC: 22 °C z 2 K zapisane i przechowane. Przy 21,5 °C, po starcie
  sterowania: ciepło, status `below` — przy domyślnych 20 °C byłoby wstrzymane. Przy 23 °C:
  wstrzymane, brak ciepła przy 13 z 13 odczytów, gdy VT woła, `outdoor_cutoff`, czujnik binarny
  włączony, `cutoff_start`. Przy 21 °C, w paśmie: nadal wstrzymane przy 13 z 13, bez końca. Przy
  19,5 °C: ciepło po 10 s, `cutoff_end`. Wartości domyślne przywrócone. Pass.
- Poza zakresem, 08:02–08:03 UTC, „Tryb sterowania” przez przepływ opcji Home Assistanta, nic nie
  zapisane: 9,5 i 30,5 °C, pasmo 0,4 i 3,5 K odrzucone przez granice samych pól (HTTP 400, „Value
  9.5 is too small”); 11,5 °C z 3 K i 10 °C z 1,5 K odrzucone na polu pasma,
  `outdoor_cutoff_below_floor`; 10 z 1, 12 z 3, 30 z 3 i 10 z 0,5 przyjęte (granice). Potem 10 °C
  z 1 K — powrót przy 9 °C, na samej granicy — zapisane: przechowane, Stan sterowania 10 z 1, bez
  zgłoszenia naprawy; wartości domyślne przywrócone. Ustawienia na stronie Kotła odrzucają pasmo
  3,5 K i 35 °C (`invalid_value`) oraz 11,5 z 3 (`outdoor_cutoff_below_floor`), nic nie zapisując.
  Pass.
- Home Assistant w jednostkach amerykańskich, 08:03–08:15 UTC (granice VT i strefy ustawione w °F,
  jak robi T1): „Tryb sterowania” pokazuje 68 °F i pasmo 2 °F, granice 50–86 °F i 1–5 °F z krokiem
  1 °F, te same granice i krok w ustawieniach na stronie Kotła; 49 i 87 °F oraz pasmo 6 °F
  odrzucone przez granice, 51 °F z 3 °F przez dolną granicę powrotu (48,2 °F); 52 z 3 przyjęte.
  Ustawienia na stronie odrzucają pasmo 6 °F (`invalid_value`) i 51 z 3 (dolna granica).
  Zapisane bez zmian: przechowane wartości zostają. 75 °F z 3 °F zapisane: przechowane jako
  23,89 °C i 1,67 K, pokazane znów jako 75 i 3, w formularzu i na stronie. Przy 25 °C na zewnątrz (77 °F): wstrzymane; Stan
  sterowania i czujnik binarny mówią 75,0 °F, 3,0 °F i 77,0 °F; brak ciepła przy 13 z 13 odczytów,
  gdy salon wołał we własnym cyklu (08:07–08:10; pierwsze okno, 08:05–08:06, nie przeszło dwóch
  sprawdzeń jak w L64: pomocnik VT wyłączył się z wcześniejszym wypełnieniem salonu 0,32 o
  08:05:23–08:05:29). Przy 73,4 °F, w paśmie: nadal wstrzymane, bez końca; przy 71,6 °F, poniżej
  75 − 3: ciepło po 10 s, `cutoff_end`. Pass.
- Strony w °F, 08:10 UTC, w czasie odcięcia (headless Chromium, po polsku, 1280 px; bez błędu
  konsoli, strony ani rysunku): nagłówek „VT woła — ogrzewanie wstrzymane powyżej 75,0 °F (na
  zewnątrz 77,0 °F)”, „Kocioł teraz”, karta Stanu „próg 75,0 °F · pasmo 3,0 °F · na zewnątrz
  77,0 °F”, początek i koniec w dzienniku zdarzeń („na zewnątrz 77,0 °F, próg 75,0 °F”), przegląd
  VTherm Dashboard i nasza zakładka, wszystko w °F. Dwie rzeczy nie: wpisy ustawień w dzienniku
  zdarzeń, „Próg odcięcia: 20 °C → 23,89 °C · Pasmo odcięcia: 1 K → 1,67 K” (O9); oraz karta Budynek
  w zakładce Stan, „Próg grzania budynku — Domyślna (reguła kciuka) -9,4 °C”, 15,0 °C na instancji 1
  w °C (F40). W formularzu pomoc pasma podaje 1.8 °F (O8). Własny wykres temperatury zewnętrznej VTherm
  Dashboard mówił „from 3 °F to 77 °F”: jego historia sprzed przełączenia, zapisana w °C — sprawa
  dashboardu, nie wtyczki.
- Z powrotem w jednostkach metrycznych, 08:15–08:17 UTC: jednostki, granice VT (7–35 °C) i nastawy
  stref jak wcześniej, próg grzania budynku znów 15,0 °C, wartości domyślne przechowane, sterowanie
  wyłączone; w dzienniku nic od wtyczki, tylko własne ostrzeżenia menedżera mocy VT i recordera o
  zmianie jednostki czujników nachylenia VT.

### 4.2 `qas` bcea18fc: poprawki po kodzie ao (kod ap, 2026-12-19)

Zawężone do zmian z #541: scenariusze, których kod się zmienił (OC1 do OC5 dla L64, G2 i X1 dla
L62), DB1 dla przebudowanej strony, a ręcznie to, czego żaden scenariusz nie sięga — F40, O8 i O9 z
Home Assistantem w °F na 2, O7 na 3 i 2. Trzy instancje równolegle, 10:02–10:37 UTC.

| ID | Instancja | Czas (UTC) | Wynik | Co pokazał |
|---|---|---|---|---|
| OC1 | 1 (bramka) | 10:02–10:10 | przeszedł | jak w kodzie ao. Każdy krok czekał teraz na własne wezwanie salonu — wypełnienie 1, włączony zawór i włączony pomocnik VT, 70 s z rzędu (L64) —, widziane 175 s i 70 s po ustawieniu pokoju |
| OC2 | 1 | 10:10–10:30 | przeszedł | jak w kodzie ao; własne wezwanie widziane po 280 s, 75 s (wezwanie przeciwmrozowe przy 4 °C) i 70 s; trwał 20 min (10 w kodzie ao), głównie przez te oczekiwania (razem 425 s). Przy przeładowaniu to samo oddanie na czas przestoju wtyczki (`setpoint 20`, `CH on`, `setpoint 0`), potem własne sterowania (`setpoint 21.3`, `CH off`); po nim brak ciepła przy 13 z 13 odczytów |
| OC3 | 1 | 10:30–10:31 | przeszedł | jak w kodzie ao |
| G2 | 2 (bramka) | 10:03–10:06 | przeszedł | „tylko monitorowanie” odmówiło przełączenia, nic nie zapisano. Jego nowe sprawdzenia (L62): przy pełnym sterowaniu „Tryb sterowania” pokazuje trzy pola odcięcia (włączone, 20.0, 1.0); w samym monitorowaniu żadnego z nich; znów pełne sterowanie pokazuje je z tymi samymi wartościami |
| X1 | 2 | 10:06–10:12 | przeszedł | jak w kodzie ao; jego nowe sprawdzenie (L62): gdy plik urządzenia blokuje, „Tryb sterowania” pokazuje trzy pola, a zapis je zachowuje (włączone, 20.0, 1.0 przed i po) |
| OC4 | 2 | 10:12–10:19 | przeszedł | jak w kodzie ao, ale zwolnione na średniej z doby — `no_live_reading` na `average_24h` (kod ao: `cold_day`; scenariusz przyjmuje oba); własne wezwanie widziane po 220 s |
| OC5 | 2 | 10:19–10:23 | przeszedł | jak w kodzie ao; własne wezwanie widziane po 70 s |
| DB1 | 2 | 10:27–10:29 | przeszedł | wtyczka w VTherm Dashboard 0.4.0, przebudowana strona |

**Ręcznie: Home Assistant w °F** (2, 10:29–10:36 UTC; `units_f.py` z krokami pakietu — czysty
start runnera, granice VT i strefy ustawione w °F, jak robi T1 —, potem z powrotem):

- O8, teksty „Trybu sterowania” (zmienne w tekstach formularza opcji): w jednostkach metrycznych „20 °C”,
  „10 °C”, „30 °C”, pasmo „1 °C”, „0.5 °C”, „3 °C” i podłoga „9 °C”, jak wcześniej; w °F „68 °F”,
  „50 °F”, „86 °F”, pasmo „2 °F”, „1 °F”, „5 °F” — to, co pokazują pola —, i podłoga „48.2 °F”, jej
  dokładne przeliczenie. Przeszło.
- F40, czujniki temperatury wtyczki. Po przełączeniu na °F tak, jak przełącza T1
  (`config/core/update` z samym systemem jednostek), próg grzania budynku (jeden z dwóch z F40)
  pokazał „15.0 °C” — wartość i jednostka się zgadzają, ale nie w °F —: Home Assistant przypiął te
  czujniki do °C (`sensor.private.suggested_unit_of_measurement` „°C” w rejestrze encji, odczytane o
  10:32 i zapisane w dzienniku decyzji stanowiska). Przypina dawną jednostkę czujnika, gdy czujnik
  jest dodawany ponownie — jego integracja przeładowana, jak przy każdym zapisie opcji wtyczki — z
  jednostką inną niż ta, w której go zarejestrowano; tutaj najpewniej po zapisach w °F z kodu ao
  (08:03–08:15 UTC), a rejestr przetrwał aktualizację na miejscu. Przełączone z `update_units` (o co
  pytają użytkownika ustawienia Home Assistanta; jednostki początkowe wyliczone od nowa): próg „59.0
  °F”, woda z krzywej teraz (czujnik sterowania, którego #541 nie ruszał) „103.82 °F”, trzy czujniki
  bez wartości — wśród nich drugi z F40, minimalne zasilanie na łagodne dni — w °F. Przeszło. Karta
  Budynek w zakładce Stan: „Próg grzania budynku — Domyślna (reguła kciuka) 59,0 °F” (Chromium bez
  okna, po polsku, 1280 px; bez błędu w konsoli, na stronie ani w rysunku). Sprawdzone jeszcze raz
  na prośbę przeglądu raportu, 10:49–10:54 UTC, gdy `update_units` w jednostkach metrycznych zdjęło
  przypięcia: przełączenie bez `update_units` dało od razu „59.0 °F” i „103.82 °F”, nic przypiętego;
  przeładowanie wpisu wtyczki w °F przypięło wszystkie pięć do °C, z odczytem „15.0 °C” i „39.9 °C”
  — poprawne liczby, tam gdzie przypięty próg w kodzie ao pokazywał −9,44 °C. Czujnik salonu z VT
  był przypięty do °C już po przełączeniu, najpewniej przez zapis granic VT w °F, który przeładowuje
  VT. 2 z powrotem w jednostkach metrycznych z `update_units`, bez przypięć. `units_f.py` zapisał w
  `f_on` 8 linii FAIL: 2 z własnej winy (jego oczekiwane teksty nie miały pustego klucza
  `cutoff_hint`, który też odczytał, wartości wszystkie jak trzeba), 6 z oczekiwania °F tam, gdzie
  Home Assistant trzymał przypięte °C. Żaden krok J4 nie czyta tych czujników w °F (L66).
- O9, wpisy ustawień w dzienniku zdarzeń (odcięcia; każde inne ustawienie testami z #541): 75 °F z 3
  °F zapisane o 10:31:03 (przechowane jako 23,89 °C i 1,67 K); dziennik mówi „Sterowanie · Pasmo
  odcięcia: 1,8 °F → 3 °F · Sterowanie · Próg odcięcia: 68 °F → 75 °F”, a starsze wpisy też w °F —
  22 °C z 2 K jako „71,6 °F” i „3,6 °F”. Z powrotem w jednostkach metrycznych: „Pasmo odcięcia: 1,67
  °C → 1 °C · Próg odcięcia: 23,89 °C → 20 °C”, pasmo w °C, już nie w K. Przeszło.
- Z powrotem w jednostkach metrycznych (z `update_units`), 10:34–10:36 UTC: czujniki w °C jak
  wcześniej (15.0, 39.9), teksty jak wcześniej, przechowane wartości domyślne 20 z 1, sterowanie
  wyłączone.

**Ręcznie: teksty o braku pompy (O7).** Pomoc „Pompa pracuje” tak, jak dostaje ją widok ustawień
strony Kotła (2, 10:29 UTC, na poziomie zaawansowanym): tekst z #541, po angielsku i po polsku.
„Kocioł teraz” na 3, przekaźnik grzeje bez wybranego sygnału pompy (10:10–10:11 UTC, płomień
włączony; Chromium bez okna, 1280 px): nowa notka po polsku („Brak sygnału pompy: woda płynie na
rysunku, gdy palnik pali, jeśli strona wie, co grzeje; …”) i po angielsku; strona palnika nieznana,
woda nie jest rysowana jako płynąca — jak teraz mówi notka. Przy tej szerokości notka zajmuje dwie
linie w obu językach, w całości. Jej ostatnie zdanie mówi „Wybierz go w Ustawieniach → Ogrzewanie i
obiegi → Pompa pracuje (Ustawienia zaawansowane)”: widok ustawień na 3 nie ma pola „Pompa pracuje”, odczytany
na zapisanym poziomie i na zaawansowanym (O10).

## 5. Kryterium startów

Nie uruchamiane: nic w 634eb54a ani w bcea18fc nie zmienia tego, kiedy grzanie startuje i się
kończy poniżej progu odcięcia; ostatni 24-godzinny przebieg przeszedł ([`0.2.3.md`](0.2.3.md), część 5).

## 6. Nie uruchomione i dlaczego

- L1, starty, B, V, MV, T, Q, U i pozostałe scenariusze R, N, S i Z: zmiana w sterowaniu działa
  tylko w czasie odcięcia, które przy 3 °C na stanowisku nigdy nie następuje; każda ścieżka zapisu
  grzała jak wcześniej (C2 i E5 bramka, R1 przekaźnik, N1 encja, S3 i Z5 samodzielna).
- Odcięcie na ścieżce encji oraz ciepła woda albo obieg prowadzony przez inną automatyzację,
  grzejące mimo odcięcia: brak scenariusza (L63).
- Encja pogody decydująca po upływie godziny i zamrożony odczyt (6 h): pokryte testami, jak mówi
  `devenv/j4/cutoff.py`.
- Narzędzia MCP (#538 dodaje do nich odcięcie): brak scenariusza; pokrywają je testy.
- Minimalna temperatura zasilania na łagodne dni w °F (F40): na 2 nie miała wartości, więc pokazuje
  to tylko kod.
- Sposób wydawania (#534): W36-Q1 z 2026-12-17.
- 4, 5 i 6: nic na nich nie działa; zostają przy wtyczce z 67dc3dee.
- Kod ap: T1 (Home Assistant w °F, 43 min): sprawdza sterowanie w °F, a nie czujniki wtyczki,
  teksty formularza ani dziennik zdarzeń, które odczytano ręcznie (4.2). Minimalne zasilanie na
  łagodne dni znów nie miało wartości na 2: jego jednostkę widać w °F, liczby nie. Żaden inny
  scenariusz nie sprawdza zmienionego zachowania — tekstów i jednostek w °F, jednostek w dzienniku
  zdarzeń, oczekiwań runnera —, a w °C zmieniony kod daje to samo co wcześniej (teksty i czujniki na 2). 7 i 8 zostają przy wtyczce z 634eb54a.

## 7. Ustalenia i znane ograniczenia

Brak ustalenia w odcięciu. Jedno we wtyczce sprzed tego kodu, F40, znalezione z Home Assistantem
w °F. Kod ap: #541 poprawia F40, L62, L64, O7, O8 i O9 (4.2); dwa nowe, O10 i L66.

| # | Ustalenie | Waga | Co dalej |
|---|---|---|---|
| F40 | Dwa czujniki temperatury wtyczki są błędne w °F: „Próg grzania budynku” i „Minimalna temperatura zasilania na łagodne dni” (`sensor.py`, `BoilerSensor`, jednostka własna °C). Z Home Assistantem w °F ich jednostka własna staje się °F (`native_unit_of_measurement` → `units.shown_unit`, °C → jednostka systemu), a wartość zostaje w °C (`native_value` oddaje wartość w °C bez zmian, „temperatura, którą Home Assistant przelicza sam”), więc 15 °C podane jest jako 15 °F: instalacja postawiona w °F pokazuje „15 °F”. Na 2, przełączonej na °F w trakcie pracy (jak robi T1, jej encje zachowały °C), stan progu wynosił −9,44 °C (stany Home Assistanta, 2026-12-19 około 08:12 UTC) — 15 °F w °C —, a karta Budynek w zakładce Stan „-9,4 °C” (08:10); na 1 w °C 15,0 °C. Podpowiedź nie miała tam wartości, więc pokazuje to tylko kod: jej karta czyta stan przez `entityCelsius` do jednostki strony (`status-view.ts`), więc podpowiadane 40 °C byłoby pokazane jako 40 °F. Oba od I14.13 (ad11d349, 2026-11-30), nie od #538; sterowanie ich nie czyta. Żaden test nie sprawdza tych dwóch w °F | średnia, wtyczka: błędna liczba pokazana i zapisana w każdej instalacji w °F, wśród nich podpowiadana temperatura wody | poprawione w #541 (bcea18fc): 59 °F w °F, 15.0 °C tam, gdzie Home Assistant przypiął °C (4.2) |
| L62 | „J4 impact” w #539 mówi, że G2 pokazuje formularz trybu drugi raz z polami odcięcia, a X1, że pola są pokazane i zapis je zachowuje; kod żadnego z tych scenariuszy się nie zmienił ani ich nie czyta (`devenv/j4/run.py` G2, `device_files.py` X1). Oba przeszły z polami poza swoimi sprawdzeniami | niska, runner | poprawione w #541: G2 i X1 sprawdzają pola (4.2) |
| L63 | OC1 do OC5 działają tylko na bramce: decyzja włącz/wyłącz przekaźnika przy odcięciu, zamykanie zaworu jak przy „Zatrzymany” (napęd B, zawór przyjmujący położenie, który ma tylko instancja encji 7; napęd A na 8 zachowuje zadaną krzywej), ścieżka encji oraz ciepła woda albo obieg prowadzony przez inną automatyzację, grzejące mimo odcięcia, nie mają scenariusza | niska, runner | przekaźnik i „brak ciepła” na samodzielnej pokazane ręcznie (4.1); reszta otwarta |
| L64 | `cutoff.room_calls` bierze włączony pomocnik VT za wezwanie salonu. Na 1 o 23:07:34 pomocnik włączył się od impulsu SmartPI sypialni (`on_percent` 0,009), gdy salon, przy 100 %, czekał na następny cykl VT (jak L52: VT stosuje nowe wypełnienie dopiero wtedy; jego zawór włączył się o 23:09:59); pomocnik wyłączył się 26 s później. Na 8 to samo (4.1): pomocnik włączony przed krokiem OC1 od wcześniejszego wypełnienia salonu (`on_percent` 0,18), potem wyłączony do następnego cyklu VT. „VT woła przy każdym odczycie” w kroku OC zależy wtedy od czasu VT; OC1 do OC5 przeszły tutaj, kroki OC1 ręcznie na 8 nie przeszły trzech sprawdzeń z tego powodu (historia Home Assistanta na 1 i 8), a na 2 w dniu 2026-12-19 dwóch (wcześniejsze wypełnienie salonu 0,32 skończone o 08:05:23); oczekiwanie na pełne wezwanie salonu we własnym cyklu sprawiło, że okno przeszło | niska, runner | poprawione w #541: `room_calls` czeka na pełne wypełnienie i zawór salonu, 70 s z rzędu (4.2) |
| L65 | „J4 impact” w #529 mówi, że instancja z przekaźnikiem nie wybiera sygnału pompy, „więc jej rysunek idzie za nową regułą”; tam strona palnika nie jest znana (kocioł dwufunkcyjny bez sygnału ciepłej wody), więc `movesOn` nigdy nie rysuje płynącej wody: stanowisko nigdzie nie pokazuje nowej gałęzi #528 (każda instancja poza przekaźnikiem wybiera sygnał pompy) | niska, runner | dla sesji kodującej: instancja albo krok bez sygnału pompy i ze znaną stroną; pokrywają to testy strony |
| O7 | Notka „Kocioł teraz” bez wybranego sygnału pompy mówi, że woda jest rysowana jako płynąca, „gdy palnik pali”, i to samo mówi pomoc sygnału pompy w ustawieniach; gdy strona palnika nie jest znana, nie jest (3, 22:56 UTC) | niska, tekst strony | poprawione w #541: notka i pomoc podają warunek (4.2); zob. O10 |
| O8 | W °F pomoc pasma odcięcia w „Trybie sterowania” mówi „domyślnie 1.8 °F” (z kropką, jak podaje wtyczka; `config_flow.cutoff_placeholders`, dokładne przeliczenie), a pole pokazuje 2 °F z krokiem 1 °F (`units.shown_value`). Błąd zakresu też ma „od 0.9 °F do 5.4 °F”, ale nie może się pokazać z formularza: granice samego pola, 1–5 °F, odrzucają wcześniej, a 1–5 °F mieści się w 0,5–3 K. Teksty progu (68, 50, 86 °F) zgadzają się z jego polem | niska, tekst formularza | poprawione w #541 (4.2) |
| O9 | W °F wpisy ustawień w dzienniku zdarzeń zachowują jednostki zapisu: „Próg odcięcia: 20 °C → 23,89 °C · Pasmo odcięcia: 1 K → 1,67 K” (2, 08:10 UTC), a każdy inny wpis na stronie jest w °F. `journal.ts` `changeValue` podaje każdą zmianę z jednostką, którą wtyczka przechowuje (I22.19), dla każdego ustawienia temperatury, nie tylko odcięcia | niska, tekst strony, sprzed tego kodu | poprawione w #541: wpisy odcięcia obejrzane (4.2), reszta w jego testach |
| O10 | Notka o braku pompy pod „Kocioł teraz” kończy się „Wybierz go w Ustawieniach → Ogrzewanie i obiegi → Pompa pracuje (Ustawienia zaawansowane)” i pokazuje się na instancji z przekaźnikiem, która nie wybiera sygnału pompy. Przekaźnik, który nie czyta kotła przez nic innego, nie dostaje tego pola: `config_flow.signal_shown` ukrywa każdy sygnał poza własnymi sygnałami przekaźnika, dopóki na pytanie „Czy odczytujesz kocioł także przez inną integrację?” nie padnie odpowiedź tak. Widok ustawień na 3 nie miał pola „Pompa pracuje” ani na zapisanym poziomie, ani na zaawansowanym (2026-12-19, 10:05 i 10:10 UTC), więc notka odsyła tego użytkownika do pola, którego nie znajdzie | niska, tekst strony | dla sesji kodującej |
| L66 | Żaden krok J4 nie czyta czujników temperatury wtyczki w °F, a tam był F40: T1 przełącza na °F i sprawdza sterowanie. Home Assistant pokazuje je w °F po przełączeniu, a zostawia °C, gdy wpis wtyczki zostanie przeładowany w °F (każdy zapis jej opcji), chyba że przełączenie miało `update_units` — oba widziane na 2 (4.2) —, więc krok musi je odczytać przed jakimkolwiek przeładowaniem albo po przełączeniu z `update_units`. Testy z #541 pokrywają jednostkę własną | niska, runner | dla sesji kodującej: krok T1, który czyta czujniki temperatury wtyczki w °F |
