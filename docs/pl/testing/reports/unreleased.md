[English version](../../../en/testing/reports/unreleased.md)

# Raport z testów — wersja niewydana (po 0.2.4)

Status: aktualny.

Przebiegi od wydania 0.2.4. 0.2.4 zawiera kod 0.2.3, którego raport, ze wszystkimi przebiegami
przed nim — J4 na testowym Home Assistant od 2026-10-08 do kodów aj, ak i al z 2026-12-13, testy
automatyczne i znaleziska —, to [`0.2.3.md`](0.2.3.md); raport samego 0.2.4 to
[`0.2.4.md`](0.2.4.md). Raporty prostym językiem z tych przebiegów (tylko po angielsku) to
[`2026-12-16-test-report.md`](../../../en/testing/reports/2026-12-16-test-report.md) (kod am) i
[`2026-12-16-an-test-report.md`](../../../en/testing/reports/2026-12-16-an-test-report.md) (kod an).

## 1. Wersja i kod

| Kod | Commit | Co to jest | Testowano |
|---|---|---|---|
| am | `qas` 67dc3dee | 0.2.4 (46c428c) + #501 (nazwy w skrypcie wydania, plan 0.3, przycisk Marketplace w README: bez zmiany pakietu) + #517, scalony 2026-12-16 13:28:43 UTC, 28 sprawdzeń przeszło: #503 testy na VT 12.1.1 i SmartPI 1.1.3 oraz V10 w J4, #510 dokumentacja i przykładowe automatyzacje ciepłej wody, #511 krzywa grzewcza na zwykłych osiach i „eksperymentalne” zniknęło ze sterowania, #512 „Kocioł teraz” rysowany tak, jak kocioł działa, i `calling_emitters` w Diagnostyce, #513 zapis ustawień, który zatrzymuje sterowanie na drodze, gdzie nastawa wygasa sama, #514 usunięte zwalnianie ograniczenia modulacji i jego jednorazowe ostrzeżenie, #515 poprawki z przeglądu; #504 do #509 i #516 tylko plany, zasady i CI | 2026-12-16, 13:53–17:42 UTC |
| an | `qas` 46eb16c2 | wtyczka z 67dc3dee, bez zmian (`custom_components/` i `frontend/` te same) + #520, scalony 2026-12-16 20:07:53 UTC, 28 sprawdzeń przeszło: #518 plan 0.2.6 (tylko dokumentacja), #519 poprawki runnera J4 po kodzie am — S3 bez obiegu podłogi, nowy S4 (trzymany zawór nadal oddaje kocioł przy zapisie), R18 na 120-s opóźnieniu VT na przekaźniku, dzielący kroki z V3 (`delay_start`), V6 i R19 mówiące, gdzie opóźnienie VT było trzymane, sprawdzenie bazy odrzucające instancję samodzielną albo z encjami bez obiegu podłogi —, raport z kodu am i obrazy README | 2026-12-16, 20:09–20:26 UTC |

Manifest nadal mówi 0.2.4; przetestowany jest commit. Kod an nie zmienia nic we wtyczce —
tylko runner J4 i jego testy, dokumentację i obrazy README —, więc instancje zachowały pliki
wtyczki z 67dc3dee (bez wdrożenia), a runner działał z kopii 46eb16c2.

## 2. Środowisko

| Część | Wersja |
|---|---|
| Home Assistant | 2026.12.1 (najstarsza obsługiwana przez wtyczkę: 2026.11.0, `hacs.json`) |
| Versatile Thermostat | 12.1.1 (tag `12.1.1`, b81c03f), wcześniej 12.0.0 |
| SmartPI | 1.1.3 (tag `1.1.3`, 18ae93e), wcześniej 1.0.2 |
| VTherm Dashboard | 0.4.0 (ZIP z wydania, skrót sprawdzony), wcześniej 0.3.1 |
| `vtherm_api` | 0.14.1 (VT 12.1.1 i SmartPI 1.1.3 wymagają 0.14.1 lub nowszej) |
| Python | 3.14.10 (z obrazu Home Assistanta) |

Najpierw podniesiono VT i SmartPI na wszystkich ośmiu instancjach, na miejscu, przy wtyczce
nadal 0.2.4, z kopią pamięci i rejestratora każdej instancji przed zmianą (13:35–13:46 UTC):
wszystkie osiem wstało z czystym dziennikiem wtyczki, bez blokady, ze sterowaniem jak przedtem. Własne
ostrzeżenia VT przy starcie (menedżer mocy „not fully configured” dla każdej strefy, przestarzały
alias Home Assistanta `UNDEFINED` używany przez VT) należą do VT i nie są tu śledzone. Potem
67dc3dee z VTherm Dashboard 0.4.0 na wszystkich ośmiu (13:53–14:05 UTC): instancje 1, 4, 5, 6, 7
i 8 zaktualizowane na miejscu, z kopią pamięci i rejestratora przed zmianą; instancja 2
skonfigurowana od nowa jako bramka, a 3 jako przekaźnik (były parą do startów, nieużywaną od
2026-12-12); każdy kontener utworzony od nowa (na pięciu instancjach jego własny dziennik nie
odpowiadał na `docker logs --since` od zatrzymania hosta 2026-12-10). Baza runnera nie zmieniła
się od 0.2.4 (`devenv/j4/options.py`, `base.py`, `setup_instance.py` i pliki ról są te same),
więc żadnej bazy nie przechodzono na miejscu od nowa. Żadnej linii ERROR ani CRITICAL w dzienniku
żadnej instancji od wdrożenia 67dc3dee (odczyt o 15:25 UTC).

Kod an: bez wdrożenia, więc wersje z kodu am; przed jego przebiegami, o 20:09 UTC, skopiowano
`.storage` instancji 1, 3, 7 i 8 wewnątrz każdej z nich (po 28 albo 29 plików).

## 3. Testy automatyczne

Na samym #517: 28 sprawdzeń przeszło — testy na najstarszym obsługiwanym i na obsługiwanym Home
Assistancie (rdzeń i cztery części każdy), wczesne ostrzeżenia z najnowszymi Versatile Thermostat
i SmartPI, najnowszym `vtherm_api` i najnowszym SDK VTherm Dashboard, strona Kocioł i jej testy w
przeglądarce, hassfest i sprawdzenie HACS. Opis #517 podaje liczby z lokalnych przebiegów przed
każdym z #511 do #515 — testy rdzenia 3825, pozostałe 7114, vitest 1433, `ruff`, `mypy`,
`npm run check` strony —; tutaj nie powtarzane.

Na #520: 28 sprawdzeń przeszło, ten sam zestaw. Opis #520 podaje lokalne liczby z #519 przed jego
scaleniem — testy rdzenia 3825, pozostałe 7302, `ruff`, `mypy` —; tutaj nie powtarzane.

## 4. J4 w testowym Home Assistancie

### 4.1 `qas` 67dc3dee: VT 12.1.1 i SmartPI 1.1.3, zapis zatrzymujący sterowanie, usunięte zwalnianie ograniczenia, krzywa i „Kocioł teraz” (kod am, 2026-12-16)

Zawężone do zmian: scenariusze, które wymienia „J4 impact” w #517, do tego DB1 na każdej
instancji, na której działał scenariusz, oraz zmienione strony obejrzane ręcznie w prawdziwej
przeglądarce. Wszystko inne nie zmieniło się od ostatniego zaliczenia (kody od aj do al i 0.2.4).

| ID | Instancja | Czas (UTC) | Wynik | Co pokazał |
|---|---|---|---|---|
| B7 | 1 (bramka z termostatem OpenTherm, na miejscu) | 13:55–13:59 | pass | krzywa zapisana o 0,02 bardziej stroma przy włączonym sterowaniu: nastawa utrzymana, bez oddania; dziennik wtyczki „Control carried through the settings save” i „… is taken up” przy obu zapisach, 13:56:59 i 13:58:30 (#513) |
| B1 | 1 | 13:59–14:01 | pass | ręczne przeładowanie nadal oddaje kocioł; sterowanie wraca tak, jak było |
| B5 | 1 | 14:01–14:28 | pass | trzy przeładowania zostawiają jedną pętlę (20 poleceń w 5 min przed i po); historia odczytana z kopii; dni i palenia zachowane |
| B2 | 1 | 14:28–14:33 | pass | wyłączenie oddaje kocioł (`setpoint 20`, `CH on`, `setpoint 0`), bez pozostawionej pętli; dziennik zdarzeń `handed_back`, `stopped`, `started`, `took_over` |
| B3 | 1 | 14:33–14:36 | pass | czysty restart; żadne nazwane sprawdzenie nie zawiodło, bez ostrzeżenia |
| B6 | 1 | 14:36–14:39 | pass | Home Assistant zabity: znów działa po 7 s, sterowanie włączone i nastawa utrzymana; dziennik zdarzeń `started`, `took_over` (bez oddania po zabiciu); historia odczytana z kopii, dni i palenia zachowane |
| Y1 | 1 | 14:39–14:43 | pass | z pamięci beta.1 z działającym ograniczeniem (#514, #515): przed startem nie zostało żadne ostrzeżenie o ograniczeniu; migracja do minor 34; najpierw należne oddanie; żadnego polecenia modulacji; jednorazowe ostrzeżenie `modulation_cap_not_released` z tekstem dla bramki; sterowanie zablokowane pytaniem o podłogówkę, dopóki nie ma odpowiedzi, potem przejmuje kocioł |
| Y2 | 1 | 14:43–14:46 | pass | z pamięci beta.2: brak ostrzeżenia o ograniczeniu, ani pokazanego, ani zignorowanego; pozostałości ciepłej wody nietknięte; sterowanie przejmuje kocioł |
| V10 | 1 | 14:46–14:53 | pass | VT 12.1.1 kasuje swoje opóźnienie aktywacji, gdy jego próg podniesiono w jego trakcie: do 30 s po końcu pierwszego opóźnienia (150 s od jego początku) pomocnik VT nadal wyłączony, a wtyczka nie grzeje; próg przywrócony, nowe opóźnienie 120 s, potem kocioł od razu grzeje |
| V3 | 1 | 14:53–14:58 | pass | 120-s opóźnienie VT: pokazane jako `activation_delay`, bez „nie daje ciepła”, grzanie 120 s później |
| V6 | 1 | 14:58–15:04 | pass | „wyłącz” z VT i jego opóźnienie, gdy palnik się pali: grzanie przy 30 z 30 odczytów, „Wezwanie ciepła” włączone, żadnego CH off do kotła, dziennik zdarzeń `delay_hold` |
| V2 | 1 | 15:04–15:05 | pass | „nie daje ciepła” z `vt_not_calling` poniżej progu VT, pomocnik VT wyłączony; znów wyłączone, gdy VT woła |
| E5 | 1 | 15:05–15:08 | pass | „Stopped” z VT, gdy palnik się pali: CH enable bramki wyłączone 0,0 s po, sterowanie bezczynne 2,0 s po, wyłączone przez kolejne 30 s; bez oddania, bez problemu z mrozem |
| DB1 | 1 | 15:08–15:10 | pass | wtyczka w VTherm Dashboard 0.4.0 |
| L1 | 2 (bramka, skonfigurowana od nowa) | 13:59–17:30 | pass | 3,5 h przy −2 °C z pulsującymi strefami VT, sypialnia na SmartPI 1.1.3, łazienka i salon na TPI: nastawa 44,4 °C przez cały czas i podtrzymywana (najdłuższa przerwa 32 s); grzanie zgodne z zapotrzebowaniem VT przy każdym zapisie, zapotrzebowanie VT zmieniło się 24 razy, a grzanie 4 razy, nigdy nie później niż 90 s po nim, poza przytrzymaniem 120 s; żadnego startu palnika, gdy „wyłącz” z VT było przytrzymane; żadnego alarmu zabezpieczenia, nic zatrzaśniętego, ciepła woda nietknięta; żaden pokój za ciepły; salon i łazienka o 1,1 i 1,3 K za zimne (domyślna krzywa, korekta komfortu wyłączona), zgłoszone jako `room_not_warming` po 3,2 h, każda przyczyna zgodna z pokojami podanymi przy niej; oddanie `setpoint 20`, `CH on`, `setpoint 0` |
| DB1 | 2 | 17:40–17:42 | pass | |
| R19 | 3 (przekaźnik, skonfigurowany od nowa) | 14:01–14:12 | pass | „wyłącz” z VT i jego 120-s opóźnienie, gdy przekaźnik grzeje: włączony przy każdym odczycie, „Wezwanie ciepła” włączone, żadnego „off” do przekaźnika, dziennik zdarzeń `call_on`, `delay_hold` |
| R18 | 3 | 14:12–14:13 | nie uruchomiony | runner zatrzymuje go od razu: „the plugin has no activation delay of its own since I12.8” (L58) |
| DB1 | 3 | 14:13–14:15 | pass | |
| N12 | 7 (encje, na miejscu) | 13:58–14:01 | pass | krzywa zapisana przy trzymanej encji nadal oddaje kocioł: wysłane `setpoint 0`; dziennik zdarzeń `settings`, `handed_back`, `stopped`, `started`, `took_over` — bez `kept_at_save` (druga strona #513) |
| DB1 | 7 | 14:01–14:03 | pass | |
| S3 | 8 (samodzielna, na miejscu) | 13:57–14:02 | **fail** | zapis oddał kocioł: dziennik wtyczki „The settings save hands the boiler back (mixing_holding)” przy obu zapisach, 14:00:23 i 14:01:53; dziennik zdarzeń `settings`, `handed_back`, `stopped`, `started`, `took_over`. Obieg „Floor” samodzielnej instancji za zaworem mieszającym trzymał swój napęd, a trzymanego zaworu mieszającego się nie przenosi, celowo (`plan-0.2.5-i23-5.md`). Warunek wstępny runnera, nie wtyczka: L57, i przebieg ręczny niżej. `alarm_off` i `alarm_on` w dzienniku zdarzeń to stały alarm „niestabilny zapłon” instancji 8 (włączony od przed 2026-12-15 12:00 UTC), ustawiany na nowo przy każdym przeładowaniu |
| S1 | 8 | 14:02–14:03 | pass | oddanie samodzielnej bramki kończy grzanie |
| DB1 | 8 | 14:04–14:06 | pass | |

**S3 ręcznie na instancji 8 bez obiegu podłogi** (14:07–14:16 UTC): kopia pamięci instancji;
obieg „Floor” usunięty w opcjach (sprawdzenie bazy runnera wtedy przeszło); uruchomiona sama
treść S3; potem pamięć przywrócona (znów obiegi main i „Floor”, sterowanie wyłączone, dziennik
czysty). Pass: kocioł grzał pod sterowaniem po 196 s; nastawa utrzymana przy 90 z 90 odczytów
przez 90 s po zapisie; żadnego `setpoint 0` (ostatnie podtrzymanie 39,9, potem znów 40,3 z nowego
przebiegu); dziennik zdarzeń `settings`, `kept_at_save`, `stopped`, `started`, `took_over`;
sterowanie nadal grzeje. Przeniesienie w samodzielnej bramce działa tam, gdzie nic innego go nie
odmawia.

**Ręcznie w prawdziwej przeglądarce** (Chromium bez okna, po polsku, 1280 px; żadnego błędu
konsoli, strony ani rysowania w żadnym widoku):

- #511: na instancji 4 Przegląd, Palnik, Analizy oraz Stan i alarmy naszej strony, a także
  przegląd VTherm Dashboard 0.4.0, nasza karta i nasze ustawienia: krzywa z zimniej po lewej i
  wodą rosnącą w górę; nigdzie tekstu „eksperymentalne”. Encja sterowania nazywa się „Sterowanie”
  na wszystkich ośmiu; jej id zostaje stare tam, gdzie instancję zaktualizowano na miejscu (1 i od
  4 do 8: `…_sterowanie_eksperymentalne`), i jest nowe tam, gdzie skonfigurowano ją od nowa (2 i 3:
  `…_sterowanie`), jak mówi #511; jej atrybutu `experimental` nie ma na żadnej z ośmiu (odczyt
  przez API o 15:26 UTC).
- #512: „Kocioł teraz” na 4 przy zgaszonym płomieniu i pracującej pompie symulatora: rury szare
  (woda niepodgrzewana), pompa zielona, kreski wody w ruchu. `calling_emitters` czujnika „pokoje
  wołające o ciepło” o 15:26 UTC: `{"main": ["radiator"]}` na 1 przy jednym wołającym pokoju,
  `{"main": ["radiator"], "circuit_2": ["floor"]}` na 5 przy trzech, `{}` tam, gdzie nikt nie woła.
- #514: `modulation_cap_state` nie ma na żadnej z ośmiu; o 15:26 UTC jedynymi zgłoszeniami naprawy
  wtyczki na wszystkich ośmiu są jej `zone_cycle_short` — żadnego ostrzeżenia o ograniczeniu, to
  wywołane przez Y1 zostało usunięte.
- #515: na Przeglądzie instancji 4 chwila wybrana na suwaku „ostatnie 24 h” (jego początek,
  16:11 poprzedniego dnia, potem 18:35, czas strony, UTC+1): nagłówek mówi „odtwarzanie · 16:11”, a wiersz sterowania
  „Chwila z przeszłości: nic nie da się zmienić”; rysunek pokazuje tę chwilę (pompa stoi); „Teraz”
  wraca. Przypadku, który naprawia #515 — chwili, której historia jeszcze się nie wczytała, ze
  starym sygnałem płomienia albo pompy — nie da się wywołać na stanowisku; pokrywają go testy
  strony.

**Obrazy README** (#511; X.5 i W30.5 planów): zrobione na instancji 6 (samodzielna, zasobnik,
grzejniki i podłoga na napędzie A, sterowanie włączone), tylko do odczytu, po angielsku i po
polsku: `overview` 1280×1000 i `curve` 1192×539, własne rozmiary README; wiersz sterowania mówi
„Sterowanie”, a karta krzywej ma własną krzywą podłogi. Zrobione o 15:27–15:28 UTC, angielski i polski jeden po
drugim, gdy kocioł grzał pod sterowaniem, a trzy pokoje wołały. Pierwszą parę, z 14:09–14:10,
zrobiono w odstępie 28 s, angielski obraz przy grzaniu, a polski w postoju, więc zrobiono ją
jeszcze raz. Bez błędu konsoli ani strony; przegląd tekstu na przeglądzie znajduje tylko „Control:
internal error”, własną nazwę tego alarmu (wyłączonego). Pozostałe obrazy w `docs/images/` (Palnik, wykres, alarmy panelu i „Kocioł
teraz”) nie zawierają słowa „eksperymentalne”. Trafiły do `dev` z #519 i do `qas` z #520 (kod an).

### 4.2 `qas` 46eb16c2: poprawki runnera po kodzie am (kod an, 2026-12-16)

Zawężone do zmienionych scenariuszy runnera („J4 impact” w #520), do tego V3, którego kroki #519
przeniósł do `delay_start` (L60), i N12 dla nowego sprawdzenia bazy na instancji z encjami. Wtyczka
i jej strony się nie zmieniły, więc bez DB1 i bez oglądania stron; ręcznie tylko odczyty po
przebiegach. Wszystkie siedem przeszło, cztery serie równolegle, 20:09:53–20:26:06 UTC; dziennik
wtyczki czysty po nich na 1, 3, 7 i 8.

| ID | Instancja | Czas (UTC) | Wynik | Co pokazał |
|---|---|---|---|---|
| S3 | 8 (samodzielna) | 20:09–20:12 | pass | najpierw usunięty obieg podłogi; krzywa zapisana o 0,02 bardziej stroma pod sterowaniem: nastawa utrzymana przy 90 z 90 odczytów przez 90 s, żadnego `setpoint 0` (39,9, potem 40,3 z nowego przebiegu), dziennik zdarzeń `settings`, `kept_at_save`, `stopped`, `started`, `took_over`; sterowanie nadal grzeje; obieg przywrócony po wszystkim — sprawdzenie bazy w S4 znalazło go znowu (L57; L61) |
| S4 | 8 | 20:12–20:15 | pass | sprawdzenie bazy przeszło, obieg podłogi z powrotem; napęd podłogi najpierw reguluje (zadana 29,6, polecenie 29,5 odczytane z powrotem, bez nieudanego zapisu); zapis oddał kocioł: wysłane `setpoint 0`, dziennik zdarzeń `handed_back` i bez `kept_at_save`, dziennik wtyczki „The settings save hands the boiler back (mixing_holding)” o 20:13:43; sterowanie wyłączone przez runner na końcu (20:14:44), a obieg na miejscu, jak o 15:26 UTC przed przebiegiem |
| V3 | 1 (bramka) | 20:09–20:15 | pass | jak na kodzie am, przez `delay_start`: opóźnienie VT pokazane jako `activation_delay`, nic przez nie nie trzymane, pomocnik VT wyłączony, potem grzanie po 120 s |
| V6 | 1 | 20:15–20:20 | pass | grzanie przy 30 z 30 odczytów, żadnego CH off do kotła, dziennik zdarzeń `delay_hold`; powód `activation_delay_held` podany teraz tam, gdzie był: „at 24 of 30 looks, 20 to 135 s after VT's 'off'” (L59) |
| R18 | 3 (przekaźnik) | 20:09–20:15 | pass | 120-s opóźnienie VT na przekaźniku, wtyczka najpierw bezczynna: pomocnik VT wyłączony przy 24 odczytach, do 115 s od pierwszego pokazania opóźnienia, bez żadnego „on” do przekaźnika; jedno „on” po 120 s (L58) |
| R19 | 3 | 20:15–20:26 | pass | grzanie przy 30 z 30 odczytów, „Wezwanie ciepła” włączone, żadnego „off” do przekaźnika, dziennik zdarzeń `call_on`, `delay_hold`; powód trzymany „at 24 of 30 looks, 20 to 135 s after VT's 'off'” (L59) |
| N12 | 7 (encje) | 20:09–20:12 | pass | nowe sprawdzenie bazy przeszło z podłogą instancji z encjami; zapis krzywej przy trzymanej encji nadal oddaje kocioł: wysłane `setpoint 0`, dziennik zdarzeń `settings`, `handed_back`, `stopped`, `started`, `took_over` |

## 5. Kryterium startów

Nie uruchomione: nic w 67dc3dee nie zmienia tego, kiedy grzanie się zaczyna i kończy w zwykłej
pracy (#513 zmienia tylko to, co robi zapis ustawień); ostatni
24-godzinny przebieg przeszedł ([`0.2.3.md`](0.2.3.md), sekcja 5).

## 6. Nieuruchomione i dlaczego

- R18: zatrzymany od razu przez runner na kodzie am (L58); uruchomiony na kodzie an (4.2).
- R6, własne opóźnienie wtyczki na drodze przez przekaźnik, nieistniejące od I12.8: na kodzie an
  zmienił się tylko jego tekst o nieuruchomieniu.
- EMS-ESP pod sterowaniem i termostat VT o zmienionej nazwie na miejscu: żadna instancja ich nie
  uruchamia (#517); pokrywają je testy w procesie.
- Przypadek oczekującej historii z #515: sekcja 4.1.
- Wszystko, czego nie ma w 4.1 ani 4.2: bez zmian od zaliczenia na kodach od aj do al.

## 7. Ustalenia i znane ograniczenia

Brak ustalenia we wtyczce, ani na kodzie am, ani an.

| # | Ustalenie | Waga | Co dalej |
|---|---|---|---|
| L57 | S3 działa na samodzielnej instancji, której konfiguracja zawsze dodaje obieg „Floor” za zaworem mieszającym na napędzie A (`setup_instance.py`, `MIXING_ROLES`); napęd A trzyma zawsze, gdy sterowanie trzyma kocioł (`mixing_drive.py`), a wtyczka celowo odmawia przeniesienia z `mixing_holding`, więc S3 zawodzi tam za każdym razem. Ręcznie, bez obiegu, przechodzi | runner | naprawione w #519 (S3 bez obiegu podłogi, odmowa w nowym S4); przeszło na kodzie an (4.2) |
| L58 | R18 kończy się jako nieuruchomiony na samym starcie (`_NO_PLUGIN_DELAY`), a „J4 impact” w #517 wymienia go dla 120-s opóźnienia VT trzymającego start na drodze przez przekaźnik: ten przypadek nie ma scenariusza na VT 12.1 (V3 i V10 są dla bramki) | runner | naprawione w #519 (R18 na opóźnieniu VT przez `delay_start`); przeszło na kodzie an (4.2) |
| L59 | V6 i R19 zaliczają „powód `activation_delay_held`, gdy VT czeka” przy dowolnym odczycie, który go ma, ale wypisują tylko pierwsze trzy odczyty (`devenv/j4/vt_boiler.py`, `judge_held`); tutaj one mówią `['outdoor_sensor', 'demand']` (V6) i `['demand']` (R19), więc wynik nie pokazuje odczytów, na których przeszedł | niska, runner | naprawione w #519 (`held_where`); widoczne na kodzie an (4.2) |
| L60 | „J4 impact” w #520 prosi o S3, S4, R18, V6 i R19, ale nie o V3, którego kroki #519 przeniósł do `delay_start` (`devenv/j4/vt_boiler.py`); jego lista pull requestów mówi tylko, że R18 dzieli kroki z V3: zmieniony scenariusz pominięty w tym, co uruchomić | niska, lista zmian | V3 uruchomiony na kodzie an i przeszedł (4.2); dla sesji kodującej: wymieniać każdy scenariusz, którego kod zmiana dotyka |
| L61 | S3 przywraca obieg podłogi przez `setup_instance.ensure_mixing_circuit`, który zapisuje go bez `mixing.mixing_shift`; wpis z konfiguracji miał go zapisanego jako 0,0 (linia bazy S3 wobec linii S4). Strona pokazuje brakujące przesunięcie jako 0,0 (`websocket_api.py`), a S4 przeszedł po tym; sprawdzenie bazy porównuje tylko zapisane klucze, więc tej różnicy nie widzi | niska, runner | dla sesji kodującej: obieg przywracany tak, jak zapisała go konfiguracja, albo sprawdzenie bazy czytające brakujący klucz jako jego domyślną wartość |
