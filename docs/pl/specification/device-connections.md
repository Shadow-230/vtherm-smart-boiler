[English version](../../en/specification/device-connections.md)

# Połączenia kotła i szablon urządzenia

Status: aktualny. **Wtyczka używa tych plików w części.** Czyta je i sprawdza przy starcie. Bierze z
nich to, jakie są połączenia, i to, co potrafi każde z nich: jego tryby sterowania, klasę kotła,
topologie i ścieżkę zapisu. Formularze biorą z nich to, o co pytają, i to, co podpowiadają: pola
interfejsu, typy zapisu i oddanie kotła dla zapisywalnej encji, pola do zaznaczenia, podpowiedź w
kroku sygnałów, znane ograniczenia urządzenia wypisane pod nią i encje podpowiadane w panelach
sygnałów. Sterowanie bierze z nich też ustawienia
bezpieczeństwa: jak wyłączane jest grzanie, najniższą nastawę, która wygasa, jak kocioł jest
oddawany i co to potwierdza. Sterowanie także zapisuje tak, jak mówią pliki: polecenia, temat i
treść poleceń bramki oraz to, jak często każda wartość jest wysyłana ponownie. Odczyty też idą za
plikami: tematy, których wtyczka słucha, by wiedzieć, kiedy urządzenie ostatnio raportowało; to, jak
rozpoznać encje samej bramki; ich 0 jako „jeszcze nieznane”; ich flagi usterek czekające na wskaźnik
usterki; i ostrzeżenie o czujnikach, które nigdy nie powtarzają wartości. Ten dokument pokazuje
pliki urządzenie po urządzeniu ([plan](../../en/development/plans/plan-t-device-templates-2.md)).
Nazwy i wartości są po angielsku w każdym języku.

## 1. Trzy warstwy

Do jednego urządzenia można dotrzeć kilkoma drogami i każda może działać inaczej. Dlatego szablon
ma trzy warstwy:

1. **`protocol`**: czym urządzenie rozmawia z kotłem (`opentherm`, `ems`, `ebus`, `bsb`, `on_off`,
   `proprietary`, `unknown`).
2. **`behaviour`**: co urządzenie robi, niezależnie od drogi dostępu: jak trzyma nastawę, jak
   wyłącza grzanie, jak oddaje kocioł i co robi z ciepłą wodą. Od tej warstwy zależy
   bezpieczeństwo.
3. **`access`**: lista dróg z Home Assistanta do urządzenia. Każda ma własne `id`, integrację,
   polecenia, odczyty i poziom sprawdzenia.

`id` drogi to nazwa połączenia, którą instalacja zapisuje już dziś (`opentherm_gw`, `otgw_mqtt` …),
więc przejście na szablony nie wymaga migracji.

Pliki są w YAML, po jednym na urządzenie, i po przeglądzie trafiają do wydania. W pierwszej wersji
użytkownicy nie mogą dodawać własnych, bo szablon decyduje o tym, co trafia do kotła. Jak dodać
urządzenie: [§8](#8-dodanie-urządzenia).

## 2. Czego szablon nie może

Szablon **wybiera** spośród mechanizmów w kodzie. Nie opisuje ich kroków.

- **Zapis:** usługa, polecenie MQTT, encja, przekaźnik.
- **Wyłączenie grzania:** przełącznik, flaga bramki, wartość nastawy, przekaźnik.
- **Oddanie kotła:** wartość, limit czasu, przełącznik, zwolnienie bramki, stan spoczynkowy
  przekaźnika.

Urządzenie, które z nich korzysta, potrzebuje tylko pliku. Nowy mechanizm wymaga kodu i testów.

Te zasady zostają w kodzie i obowiązują bez względu na treść pliku:

- nic nie trafia do stałej pamięci kotła, a nieznany typ zapisu nie jest zapisywany;
- oddanie przez limit czasu wymaga nastawy, która wygasa;
- „wyłączenie” niską nastawą tylko tam, gdzie urządzenie samo wraca do swojego sterowania
  (`falls_back_s`), a jego nastawa wygasa. Wraca nie później, niż nastawa wygaśnie
  (`expires_after_s`), a to „wyłącz” jest poniżej 10 °C, poniżej każdej wody, o którą sterowanie
  prosi przy grzaniu;
- każdy mechanizm tylko z tym zapisem, który go ma: bramka wyłącza grzanie swoją flagą, oddaje
  kocioł swoim zwolnieniem, a potwierdza to jej własny odczyt zwrotny; przekaźnik wyłącza grzanie
  przekaźnikiem, oddaje kocioł stanem spoczynkowym, a potwierdza to stan przekaźnika; encja nie
  używa mechanizmów żadnego z nich. Dotyczy to każdej drogi, która zapisuje, także takiej, która
  tylko monitoruje, bo przez nią wychodzi należne oddanie kotła;
- flaga bramki jako „wyłącz” wymaga zwolnienia bramki i pytania o zaciski termostatu: styk
  włącz/wyłącz na nich albo „nie wiem” blokuje sterowanie;
- zwolnienie bramki zawsze wysyła `CH=1` przed `CS=0`. Kolejność jest w kodzie: plik nie może
  wymienić kroków, a urządzenie z takim zwolnieniem musi traktować 0 jako zwolnienie
  (`zero_releases`);
- oddanie kotła potwierdza tylko odczyt zwrotny, nigdy odpowiedź na polecenie: droga, która
  steruje, musi go wskazać;
- bramka nigdy nie dostaje nadpisania między 0 a 8 °C, bo takie nigdy by nie wygasło. Plik może
  podnieść tę najniższą wartość (`min_c`) do 10 °C, najniższej temperatury wody, jaką sterowanie
  może utrzymać, ale nigdy jej nie obniży;
- wartość, która wygasa, jest wysyłana ponownie co najmniej co połowę czasu do wygaśnięcia:
  `CS` bramki, które wygasa po minucie, co najmniej co 30 s. Wartość trzymana jest wysyłana
  ponownie co najmniej co 5 minut;
- bramka zapisuje swoimi typami: jej `CS` wygasa, jej `CH=` jest trzymane i wysyłane ponownie co
  najmniej tak często jak `CS`. Reset bramki gubi wtedy „wyłącz” najwyżej na jedno powtórzenie;
- zapis do bramki liczy się tylko wtedy, gdy jest jej odczyt zwrotny (`reachable_by: read_back`),
  bo jej polecenia wracają, niczego nie dowodząc;
- plik podaje polecenia bramki, nigdy danych, które niesie wywołanie, ani kroków. Droga przez
  usługę pyta o identyfikator bramki; droga przez MQTT pyta o temat główny i węzeł, a jej temat
  poleceń zawiera tylko te dwa pola i `{command}`. `0` przy zwolnieniu jest w kodzie;
- treść polecenia MQTT zapisuje nastawę co najmniej z dokładnością do dziesiątej części stopnia
  (`setpoint_decimals` 1 albo 2), a „włącz” i „wyłącz” grzania się różnią;
- encje samej bramki są rozpoznawane tylko na drodze bramki, tak jak czyta je jej zapis: po ich
  integracji na drodze przez usługę (`platform`), po urządzeniu Home Assistanta, do którego należy
  odczyt zwrotny nastawy, na drodze przez MQTT (`same_device`). Tylko ich 0 znaczy „jeszcze
  nieznane” (`zero_rule: gateway`) i tylko ich flagi usterek czekają na wskaźnik usterki
  (`needs_indication: true`). Encja integracji OpenTherm Gateway liczy się jako encja bramki przy
  każdym połączeniu, cokolwiek mówi plik;
- wtyczka słucha czasów raportów tylko przez MQTT Home Assistanta (`integration: mqtt`), po
  jednym temacie, bez symboli wieloznacznych (`+`, `#`), i każdego sygnału, który droga
  podpowiada. Przedrostek zawiera tylko tematy, które zapisuje instalacja. Pusta wiadomość nie
  jest raportem. W temacie JSON (`"*"`) każdy sygnał liczy się tylko przez własne pole
  (`fields`), jedno pole na sygnał; droga z tematami JSON nie ma innych tematów, a droga bez nich
  nie podaje żadnego pola;
- rytm raportów jest taki, jaki potrafi ocenić sprawdzanie świeżości: `report_every_s` tylko przy
  `periodic`, `heartbeat_s` tylko przy `on_change`, każdy najwyżej 15 minut, połowa limitu 30
  minut;
- ostrzeżenie o czujnikach, które nigdy nie powtarzają wartości, wskazuje tylko własną platformę
  drogi, taką, dla której wtyczka ma tekst (ESPHome), i nigdy wcześniej, niż mówi ten tekst
  (sześć godzin);
- limity temperatury wody i strażnicy zapisu nie są parametrami;
- **nic nie jest zapisywane przez usługę w chmurze** ([rozdział 6](#6-wi-fi-i-chmura));
- wtyczka nigdy nie zapisuje ciepłej wody przez połączenie (`dhw.write` to zawsze `none`):
  „grzej wodę teraz” to prośba, na którą reaguje własna automatyzacja użytkownika (I22).

Plik, który nie przejdzie sprawdzenia, zostawia to połączenie w samym monitoringu, a zgłoszenie
naprawy w Home Assistancie wskazuje ten plik. Tak samo jest z połączeniem, którego nie daje żaden
plik albo dają je dwa pliki, i ze startem, przy którym nie dało się przeczytać plików. Nieudany
odczyt zostaje do restartu Home Assistanta: formularz otwarty później ani ponowne wczytanie wpisu
nie czytają plików od nowa, więc instalacja uruchomiona bez nich nie spotyka ich w trakcie
działania. Plik, który podaje ten sam klucz dwa razy, nie przechodzi sprawdzenia. Gdy w folderze nie
ma żadnego pliku albo jest ich mniej, niż dostarcza wtyczka — na przykład aktualizacja przerwała się
w połowie — jedno zgłoszenie naprawy podaje folder i połączenia, których żaden plik tam nie daje.
Sterowanie nie jest wtedy dostępne dla tego połączenia, a włączenie go jest odrzucane z podaniem
powodu. Tam, gdzie sterowanie działało, oddaje kocioł tą drogą, którą go przejęło, i z jej własnymi
ustawieniami bezpieczeństwa. Formularz interfejsu nie pyta wtedy o żadne własne pole tego
połączenia, a zapisane wcześniej tematy zostają. Odczyty zostają takie, jak wtyczka brała je przed
plikami: te same tematy, encje bramki rozpoznawane tak samo, to samo ostrzeżenie. Dzięki temu
sprawdzanie świeżości i alarmy działają dalej. Trwa to, dopóki aktualizacja wtyczki nie przyniesie
pliku, który przejdzie sprawdzenie. Instalacja zapisana przed pytaniem o połączenie nie ma
połączenia i działa jak dotąd.


## 3. Pola

**Źródłem są pliki.** Trafiają do wydania w
`custom_components/vtherm_smart_boiler/device_templates/`, po jednym na urządzenie. Każda karta w
rozdziale 5 pokazuje pola i wartości swojego pliku takie, jakie są, bez komentarzy pliku. Test
(`tests/test_device_templates.py`) czyta karty w obu językach i nie przechodzi, gdy karta różni się
od swojego pliku.

Przykład do skopiowania: [szablon urządzenia z objaśnieniami](device-template.yaml), pełny plik dla
wymyślonego urządzenia, z uwagą nad każdym polem o tym, co znaczy i jakie wartości przyjmuje. Test
(`tests/test_device_template_example.py`) pilnuje, by był poprawny i miał każde pole.

Najwyższy poziom: `schema_version` (`1`), `id` (nazwa pliku bez `.yaml`), `name_key`, `protocol`,
`behaviour`, `access`. Jednostka jest na końcu nazwy: `_s` to sekundy (od 1 do 86400), `_c` to °C
(od 0 do 100). Teksty to klucze tłumaczeń, nigdy sam tekst, więc pokazują się w języku Home
Assistanta. Pole, którego format nie ma, jest odrzucane: plik nie może ustawić limitów temperatury
wody ani strażników zapisu. Wartość po „pominięte:” w tabeli to ta, którą pole przyjmuje, gdy plik
go nie podaje.

**`behaviour`**

| Pole | Wartości | Znaczenie |
|---|---|---|
| `topologies` | `gateway_standalone`, `gateway_with_thermostat`, `virtual`; pominięte: brak | jak urządzenie może stać między Home Assistantem a kotłem |
| `setpoint.write_type`, `ch.write_type` | `expiring`, `held`, `unknown` | jak urządzenie trzyma zapisaną wartość; `unknown`: deklaruje to użytkownik, a do tego czasu nic nie jest zapisywane. Sprawdzenie odrzuca `persistent` (trzymane w pamięci kotła). Od tej wartości zaczyna formularz zapisywalnej encji |
| `setpoint.fixed`, `ch.fixed` | `true`, `false`; pominięte: `false` | `true`: typ zapisu ustala urządzenie, więc formularz o niego nie pyta. Tylko przy `expiring` albo `held` |
| `setpoint.expires_after_s`, `repeat_every_s` (także w `ch`) | liczby | kiedy wartość wygasa i jak często jest powtarzana. Wygasająca wartość jest powtarzana co najmniej dwa razy, zanim wygaśnie; trzymana co najmniej co 5 minut. Sterowanie powtarza wartość tak często tam, gdzie zapisuje ją jako typ podany w pliku; w innym razie co 30 s, gdy wygasa, i co 5 minut, gdy jest trzymana |
| `setpoint.min_c` | liczba | najniższa wartość, którą urządzenie traktuje jako wygasającą; najwyżej 10 °C. Bramka nigdy nie dostaje mniej niż 8 °C, cokolwiek mówi plik |
| `setpoint.zero_releases` | `true`, `false`; pominięte: `false` | `true`: 0 zwalnia nadpisanie w urządzeniu. Tylko przy wygasającej nastawie i z `min_c` |
| `ch.off_method` | `switch`, `gateway_flag`, `setpoint`, `relay` | jak wyłączane jest grzanie |
| `ch.off_setpoint_c` | liczba | wartość oznaczająca „wyłącz” przy `off_method: setpoint`; poniżej 10 °C |
| `ch.falls_back_s` | liczba | urządzenie samo wraca do swojego sterowania w tym czasie, najwyżej w `expires_after_s` nastawy. Tylko z tym polem i przy wygasającej nastawie „wyłącz” może być nastawą |
| `hand_back.method` | `value`, `timeout`, `switch`, `gateway_release`, `relay_rest` | jak kocioł jest oddawany. Od tej metody zaczyna formularz zapisywalnej encji. `gateway_release` tylko z `zero_releases` |
| `hand_back.timeout_s` | liczba | jak długo czeka metoda `timeout`, w granicach z kodu. Formularz zapisywalnej encji podsuwa go w pełnych minutach, zaokrąglony w dół. Pole wyczyszczone przez użytkownika liczy się jako najkrótszy czas z kodu, 1 minuta, cokolwiek mówi plik: nieudane oddanie kotła jest wtedy zgłaszane raczej za wcześnie niż za późno |
| `hand_back.confirmed_by` | `separate_read_back`, `entity_read_back`, `relay_state`, `none` | co pokazuje, że kocioł został oddany: własny odczyt zwrotny bramki, przy którym liczy się też żądanie termostatu; odczyt zwrotny encji wskazanej przez użytkownika; własny stan przekaźnika; nic, tylko na drodze, która nie steruje |
| `on_ha_stop.effect` | `setpoint_lapses`, `held_until_restart`, `stays`, `unknown` | co się dzieje, gdy Home Assistant stanie |
| `on_ha_stop.within_s` | liczba | jak szybko, domyślnie |
| `dhw.write` | `none` | wtyczka nigdy nie zapisuje ciepłej wody przez połączenie |
| `dhw.active_source` | `status_bit`, `entity`, `inferred`, `none` | skąd wiadomo o grzaniu ciepłej wody |
| `dhw.enable_kept_by` | `thermostat`, `device`, `not_kept`, `unknown` albo osobno dla topologii | kto pilnuje zezwolenia na ciepłą wodę |
| `dhw.flow_during_draw` | `dhw_water`, `ch_water`, `unknown` | co pokazuje temperatura zasilania podczas poboru; zależy to od kotła, więc szablon zostawia `unknown` |
| `dhw.signals` | `active`, `enable`, `setpoint`, `setpoint_bounds`, `temperature`, `flow_rate`, `burner_starts`, `burner_hours`, `pump_starts`, `pump_hours`; pominięte: brak | co urządzenie może zgłaszać |
| `dhw.setpoint_control_stored` | `gateway_eeprom`, `device`, `unknown`; pominięte: `unknown` | gdzie urządzenie trzyma zapisaną do niego zadaną ciepłej wody, tak jak może ją zapisać przez własną encję użytkownika jego automatyzacja na prośbę „grzej wodę teraz”. EEPROM bramki zużywa się od zapisów |
| `fault_details.needs_indication` | `true`, `false` | szczegóły usterki liczą się tylko przy włączonym ogólnym wskaźniku usterki kotła. `true` dokładnie tam, gdzie droga rozpoznaje encje samej bramki; dotyczy ich encji |
| `safety.must_confirm` | `esphome_safe_start`; pominięte: brak | co użytkownik musi potwierdzić przed sterowaniem. Formularz zapisywalnej encji pyta o każde jako pole do zaznaczenia, nigdy nie zaznaczone za użytkownika, a sterowanie zostaje wyłączone, dopóki nie zostanie zaznaczone. Tylko na drodze, która zapisuje przez encję |
| `safety.known_limits` | nazwy; pominięte: brak | co użytkownik powinien wiedzieć o urządzeniu. Każda nazwa to tekst pod `selector.known_limit.options.<nazwa>` w tłumaczeniach; panel Ogrzewanie wypisuje te dla wybranego połączenia pod swoją podpowiedzią. Plik, który podaje ograniczenie bez tekstu po angielsku, jest odrzucany |

Typu kotła (dwufunkcyjny, z zasobnikiem) i priorytetu ciepłej wody tu nie ma: należą do instalacji,
a nie do sposobu podłączenia.

**Dostarczone znane ograniczenia.** Każde opiera się na własnej dokumentacji albo kodzie urządzenia:

| Nazwa | Urządzenie | Tekst mówi | Źródło |
|---|---|---|---|
| `read_back_is_gateway_echo` | OpenTherm Gateway | bramka pokazuje nastawę, którą wysyła do kotła, a nie to, czy kocioł ją przyjął | dokumentacja MQTT firmware OTGW: `TSet` niesie wartość wysłaną do kotła; firmware PIC bramki |
| `low_setpoint_leaves_ch_enabled` | ESPHome OpenTherm | niska nastawa zostawia grzanie włączone; grzanie wyłącza jego przełącznik grzania | dokumentacja OpenTherm w ESPHome |
| `setpoint_only_below_panel_setting` | EMS-ESP | kocioł przyjmuje nastawę z EMS-ESP tylko poniżej temperatury zasilania ustawionej na jego własnym panelu, więc panel ustawia się co najmniej tak wysoko, jak najcieplejsza woda, o którą może prosić sterowanie | dokumentacja EMS-ESP („tips and tricks”) |

**Każda droga w `access`**

| Pole | Wartości | Znaczenie |
|---|---|---|
| `id` | nazwa połączenia | taka, jak zapisana w instalacji; każda nazwa to jedna droga w jednym pliku |
| `integration` | domena Home Assistanta | brak, gdy pasuje każda integracja |
| `link` | `local`, `cloud` | tylko tam, gdzie Home Assistant tego nie wie, na przykład za mostem MQTT |
| `verified` | zobacz rozdział 4 | na ile ta droga została sprawdzona |
| `boiler_class` | `flow_setpoint`, `on_off`, `read_only`, `by_mode` | co wtyczka może zrobić z kotłem; `by_mode`: tylko odczyt, chyba że użytkownik celowo wybierze pełne sterowanie |
| `control_modes` | `full`, `on_off`, `monitor` | co użytkownik może wybrać; `monitor` zawsze |
| `setup_fields` | `gateway_id`, `mqtt_top`, `mqtt_node`, `ems_esp_base`; pominięte: brak | pola formularza interfejsu, których ta droga potrzebuje: droga przez usługę `gateway_id`, droga przez MQTT `mqtt_top` i `mqtt_node`. Encji wskazywanych przez użytkownika tu nie ma |
| `transport.type` | `service`, `mqtt`, `entity`, `relay`, `none` | którędy idą polecenia |
| `transport.domain`, `setpoint_command`, `ch_command` | tekst | domena usługi i dwa polecenia, które wywołuje zapis. Dane w każdym wywołaniu są w kodzie |
| `transport.command_topic` | tekst z `{pole}` | temat poleceń MQTT: `{mqtt_top}`, `{mqtt_node}` i `{command}` w miejscu polecenia |
| `transport.payloads` | `setpoint_decimals` (1 albo 2; 0 jest odrzucane), `ch_on`, `ch_off` | jak zapisana jest treść polecenia MQTT; „włącz” i „wyłącz” się różnią. Zwolnienie to zawsze `0` |
| `transport.reachable_by` | `read_back`, `none`; pominięte: `none` | `read_back`: zapis uznaje się za nieudany, gdy odczyt zwrotny bramki jest niedostępny. Ma to każda droga przez bramkę i żadna inna |
| `gateway_source` | `platform`, `same_device`, `none`; pominięte: `none` | jak rozpoznać encje samej bramki: po ich integracji (droga przez usługę) albo po urządzeniu Home Assistanta, do którego należy odczyt zwrotny jej nastawy (droga przez MQTT); `none` na każdej innej drodze |
| `readings.report_mode` | `periodic`, `on_change`, `unknown` | jak urządzenie raportuje |
| `readings.report_every_s`, `heartbeat_s` | liczby | jego rytm: `report_every_s` przy `periodic`, `heartbeat_s` przy `on_change`, każdy najwyżej 900 s. Wtyczka go nie używa: sprawdzanie świeżości uczy się rytmu każdego źródła z tego, co widzi |
| `readings.zero_rule` | `gateway`, `none`; pominięte: `none` | `gateway`: z bramki 0 w ciśnieniu albo w zmierzonej temperaturze znaczy „jeszcze nieznane”, jak po resecie; 0 na zewnątrz liczy się tylko zaraz po odczycie bliskim 0. Dokładnie tam, gdzie droga rozpoznaje encje bramki |
| `readings.listen_prefix` | tekst z `{pole}` | temat MQTT, pod którym urządzenie raportuje; zawiera tylko `mqtt_top`, `mqtt_node` albo `ems_esp_base` |
| `readings.listen` | sygnał: temat; albo `"*"`: lista tematów | tematy pod tym przedrostkiem, których wtyczka słucha, by wiedzieć, kiedy urządzenie ostatnio raportowało. Własny temat sygnału niesie jedną wartość: wiadomość liczy się, gdy nie jest pusta ani nie ma samych spacji. `"*"`: tematy JSON, każda wiadomość niesie wiele wartości; droga z nimi nie ma tematu z jedną wartością. Tylko przy `integration: mqtt`, bez symboli wieloznacznych i z każdym sygnałem, który droga podpowiada |
| `readings.fields` | sygnał: pole | tylko przy tematach `"*"` i tam wymagane: pole, które trzyma wartość każdego sygnału na wierzchu wiadomości JSON. Wiadomość liczy się dla sygnału tylko wtedy, gdy jest obiektem JSON z tym polem i z wartością: prawda albo fałsz, skończona liczba albo niepusty tekst. Sygnał bez pola nie jest tam słyszany; jego wiek pochodzi tylko z Home Assistanta. Każde pole należy do jednego sygnału. Droga bez tematów `"*"` nie ma żadnego |
| `readings.repeat_warning` | `platform`, `after_s` | czujnik tej platformy, który nie powtarza niezmienionej wartości w ciągu `after_s`, jest wskazywany użytkownikowi. Tylko własna integracja drogi, `esphome`, i co najmniej 21600 (sześć godzin, jak mówi jego tekst) |
| `suggest.by` | `registry_unique_id`, `mqtt_topic`, `none`; pominięte: `none` | jak formularz podpowiada encje: po unikalnych ID, które integracja OpenTherm Gateway nadaje encjom swojej jednej ustawionej bramki (`<gateway>-boiler-<key>`), albo po temacie MQTT. Pole, którego formularz sygnałów nie ma, nie jest podpowiadane |
| `suggest.keys` | pole: `{domain, key}`; albo pole: sygnał | przy `registry_unique_id`: domena encji i końcówka unikalnego ID dla każdego pola; przy `mqtt_topic`: jeszcze jedno pole, czytane z tematu tego sygnału. Każdy sygnał z `listen` jest podpowiadany po własnym temacie |
| `suggest.last_domains` | pole: domeny | encje tych domen są podpowiadane tylko tam, gdzie żadna inna encja nie czyta tego tematu |
| `texts.hint` | klucz tłumaczenia wyboru, `selector.<nazwa>.options.<wybór>` | podpowiedź w kroku sygnałów |

**Co się zmieniło od wcześniejszych kart.** Karty idą teraz za plikami:

- `name` stało się `name_key`, kluczem tłumaczenia.
- `hand_back.confirmed_by: read_back` stało się `separate_read_back` (bramka) albo
  `entity_read_back` (encja); przekaźnik ma `relay_state`.
- `readings.unknown_values` stało się `readings.zero_rule`. Kod nie wymienia wartości: ma regułę
  dla każdego sygnału z bramki i osobną regułę dla temperatury zewnętrznej.
- `readings.signal_topics` stało się `readings.listen`, pod `readings.listen_prefix`.
- `setup_fields` wymienia tylko pola formularza interfejsu. Encji wskazywanych przez użytkownika
  (`setpoint_entity`, `ch_entity`, `relay_entity`) tu nie ma.
- Poza formatem: `hand_back.value`, bo to własna opcja użytkownika, a nie cecha urządzenia; oraz
  `texts.freshness`, notka, której kod już nie ma.

## 4. Na ile droga została sprawdzona

| `verified` | Znaczenie |
|---|---|
| `real_device` | działała na prawdziwym kotle |
| `simulator` | przeszła J4 na testowym Home Assistancie z symulatorem |
| `documents` | odczytana ze źródeł lub dokumentów urządzenia i przetestowana w kodzie |
| `none` | niesprawdzona |

**Jedna droga działała na prawdziwym kotle:** droga MQTT bramki OTGW (`otgw_mqtt`), pod
sterowaniem wtyczki od 2026-12-08, z restartem bramki (I22.16, na słowo właściciela z
2026-12-11). Żadna inna jeszcze nie.

## 5. Karty

Każda karta to plik jej urządzenia bez komentarzy pliku; notka pod kartą mówi to, co one.

### OpenTherm Gateway

```yaml
schema_version: 1
id: otgw
name_key: selector.device_template.options.otgw
protocol: opentherm
behaviour:
  topologies: [gateway_standalone, gateway_with_thermostat]
  setpoint:
    write_type: expiring
    fixed: true
    expires_after_s: 60
    repeat_every_s: 30
    min_c: 8
    zero_releases: true
  ch:
    write_type: held
    fixed: true
    repeat_every_s: 30
    off_method: gateway_flag
  hand_back:
    method: gateway_release
    confirmed_by: separate_read_back
  on_ha_stop: {effect: setpoint_lapses, within_s: 60}
  safety:
    must_confirm: []
    known_limits: [read_back_is_gateway_echo]
  dhw:
    write: none
    active_source: status_bit
    enable_kept_by: {gateway_with_thermostat: thermostat, gateway_standalone: device}
    flow_during_draw: unknown
    signals: [active, enable, setpoint, setpoint_bounds, temperature]
    setpoint_control_stored: gateway_eeprom
  fault_details: {needs_indication: true}
access:
  - id: opentherm_gw
    integration: opentherm_gw
    verified: simulator
    boiler_class: flow_setpoint
    control_modes: [full, monitor]
    setup_fields: [gateway_id]
    transport:
      type: service
      domain: opentherm_gw
      setpoint_command: set_control_setpoint
      ch_command: set_central_heating_ovrd
      reachable_by: read_back
    gateway_source: platform
    readings:
      report_mode: periodic
      zero_rule: gateway
    suggest:
      by: registry_unique_id
      keys:
        flame: {domain: binary_sensor, key: slave_flame_on}
        flow: {domain: sensor, key: ch_water_temp}
        return: {domain: sensor, key: return_water_temp}
        modulation: {domain: sensor, key: relative_mod_level}
        dhw_active: {domain: binary_sensor, key: slave_dhw_active}
        pressure: {domain: sensor, key: ch_water_pressure}
        low_pressure_fault: {domain: binary_sensor, key: slave_low_water_pressure}
        fault_indication: {domain: binary_sensor, key: slave_fault_indication}
        ch_active: {domain: binary_sensor, key: slave_ch_active}
        dhw_temperature: {domain: sensor, key: dhw_temp}
        dhw_setpoint: {domain: sensor, key: dhw_setpoint}
        dhw_enabled: {domain: binary_sensor, key: master_dhw_enabled}
        ch_setpoint: {domain: sensor, key: control_setpoint}
        ch_enabled: {domain: binary_sensor, key: master_ch_enabled}
    texts: {hint: selector.signal_hint.options.opentherm_gw}
  - id: otgw_mqtt
    integration: mqtt
    verified: real_device
    boiler_class: flow_setpoint
    control_modes: [full, monitor]
    setup_fields: [mqtt_top, mqtt_node]
    transport:
      type: mqtt
      command_topic: "{mqtt_top}/set/{mqtt_node}/{command}"
      setpoint_command: ctrlsetpt
      ch_command: chenable
      payloads: {setpoint_decimals: 1, ch_on: "1", ch_off: "0"}
      reachable_by: read_back
    gateway_source: same_device
    readings:
      report_mode: on_change
      heartbeat_s: 60
      zero_rule: gateway
      listen_prefix: "{mqtt_top}/value/{mqtt_node}"
      listen:
        flame: flame
        flow: Tboiler
        return: Tret
        modulation: RelModLevel
        pressure: CHPressure
        dhw_active: domestichotwater
        ch_active: centralheating
        fault_indication: fault
        outdoor: Toutside
        flue_gas: Texhaust
        ch_setpoint: TSet
        failed_ignitions: BurnerUnsuccessfulStarts
        flame_losses: FlameSignalTooLow
        dhw_temperature: Tdhw
        dhw_setpoint: TdhwSet
        dhw_enabled: dhw_enable
    suggest:
      by: mqtt_topic
      keys: {dhw_setpoint_control: dhw_setpoint}
      last_domains: {dhw_setpoint_control: [climate]}
    texts: {hint: selector.signal_hint.options.otgw_mqtt}
```

`CS` wygasa, jeśli nie jest powtarzane, a 0 je zwalnia; wartość między 0 a 8 °C nigdy by nie
wygasła. `CH=0` trwa mimo `CS=0` i wygaśnięcia, do `CH=1` albo resetu bramki. Bez termostatu bramka
sama utrzymuje zezwolenie na ciepłą wodę (`HW=1`), także przez swój restart i reset swojego PIC
(widziane na prawdziwym kotle 2026-12-08). Bramka zapisuje każde `SW=` w swoim EEPROM.

Na drodze przez usługę formularz podpowiada własne encje integracji, po ich unikalnych ID
(`<gateway>-boiler-<key>`). Na drodze MQTT wtyczka słucha jednej listy tematów: z niej wie, kiedy
bramka ostatnio raportowała, a formularz podpowiada każdą encję po jej temacie. Zapisywalna zadana
ciepłej wody jest podpowiadana po temacie zadanej, którą czyta; własny termostat (climate) firmware
tylko tam, gdzie żadna inna encja nie czyta tego tematu. Na drodze MQTT encje napisane ręcznie
w YAML nie mają urządzenia w Home Assistancie: liczą się jako encje bramki, gdy jej nastawa też go
nie ma.

To, co bramka pokazuje jako nastawę, jest tym, co wysyła, a nie tym, co kocioł przyjął. Dlatego
wtyczka nie robi tu próby cieplejszej wartości. Nastawa odczytana jako 0 jest oceniana tak jak na
każdej drodze, która ją odczytuje.

**Drugi obieg** nie jest ustawiany przez bramkę, ani usługą, ani przez MQTT. Wydany dotąd firmware
wstawia numer wiadomości, 8, w miejsce pełnych stopni wartości obiegu 2, więc 35 °C wychodzi jako
8 °C. Autor poprawił to w wersji testowej. Także z poprawionym firmware bramka bez termostatu albo z
takim, który nie wysyła temperatury obiegu 2, wysyła tę wartość dopiero wtedy, gdy jej właściciel
wpisze w nią `AA=8`, a tam, gdzie nic nie pyta kotła, czy ma drugi obieg, także `AA=3`. Wtyczka nie
zapisuje żadnej z tych komend. Obieg zostaje odrzucony, z podaniem powodu, dopóki nie wyjdzie
poprawiony firmware i wtyczka go nie obsłuży.

### ESPHome OpenTherm

```yaml
schema_version: 1
id: esphome_opentherm
name_key: selector.connection.options.esphome
protocol: opentherm
behaviour:
  topologies: [virtual]
  setpoint: {write_type: held, fixed: true}
  ch: {write_type: held, fixed: true, off_method: switch}
  hand_back: {method: value, confirmed_by: entity_read_back}
  on_ha_stop: {effect: held_until_restart, within_s: 900}
  safety:
    must_confirm: [esphome_safe_start]
    known_limits: [low_setpoint_leaves_ch_enabled]
  dhw:
    write: none
    active_source: status_bit
    enable_kept_by: device
    flow_during_draw: unknown
    signals: [active, enable, setpoint, temperature]
    setpoint_control_stored: device
  fault_details: {needs_indication: false}
access:
  - id: esphome
    integration: esphome
    verified: documents
    boiler_class: flow_setpoint
    control_modes: [full, monitor]
    transport: {type: entity}
    readings:
      report_mode: on_change
      repeat_warning: {platform: esphome, after_s: 21600}
    texts: {hint: selector.signal_hint.options.esphome}
```

ESP trzyma ostatnie wartości do restartu, domyślnie 15 minut po utracie API Home Assistanta, a potem
przyjmuje własne wartości startowe. Niska nastawa zostawia grzanie włączone, dlatego grzanie
wyłącza jego przełącznik. Przed sterowaniem użytkownik potwierdza, że wartości startowe ESP są
bezpieczne. Czujnik, który w pierwszych sześciu godzinach nie powtarza niezmienionej wartości,
jest wskazywany.

Odczyt powtarza własną wartość wtyczki, kto by jeszcze nie pisał, więc nie robi się tu próby
cieplejszej wartości.

**Drugi obieg** działa tam, gdzie kocioł mówi, że go ma. Wtyczka zapisuje jego liczbę
(`t_set_ch2`) i jego przełącznik (`ch2_active`), a odczytuje czujniki `ch2_present` i
`ch2_active`. ESPHome wysyła wartość tylko wtedy, gdy własna opcja huba `ch2_active` jest włączona,
a nastawa jest powyżej 0. Wartość jest trzymana do restartu ESP, tak jak wartość obiegu 1. Gdy
kocioł nie pokaże obiegu jako czynnego w porę, wtyczka oddaje sam obieg 2; obieg 1 działa dalej.

### EMS-ESP

```yaml
schema_version: 1
id: ems_esp
name_key: selector.connection.options.ems_esp
protocol: ems
behaviour:
  topologies: [virtual]
  setpoint: {write_type: expiring, fixed: true, expires_after_s: 60, repeat_every_s: 30}
  ch: {write_type: unknown, off_method: setpoint, off_setpoint_c: 0, falls_back_s: 60}
  hand_back: {method: timeout, timeout_s: 60, confirmed_by: entity_read_back}
  on_ha_stop: {effect: setpoint_lapses, within_s: 60}
  safety:
    must_confirm: []
    known_limits: [setpoint_only_below_panel_setting, may_keep_setpoint_or_ignore_off]
  dhw:
    write: none
    active_source: entity
    enable_kept_by: device
    flow_during_draw: unknown
    signals: [active, setpoint, temperature]
  fault_details: {needs_indication: false}
access:
  - id: ems_esp
    integration: mqtt
    verified: documents
    boiler_class: flow_setpoint
    control_modes: [full, monitor]
    setup_fields: [ems_esp_base]
    transport: {type: entity}
    readings:
      report_mode: periodic
      report_every_s: 10
      listen_prefix: "{ems_esp_base}"
      listen: {"*": [boiler_data, boiler_data_dhw]}
      fields:
        flame: burngas
        flow: curflowtemp
        return: rettemp
        modulation: curburnpow
        pressure: syspress
        outdoor: outdoortemp
        flue_gas: exhausttemp
        ch_active: heatingactive
        dhw_active: tapwateractive
        pump_running: heatingpump
    texts: {hint: selector.signal_hint.options.ems_esp}
```

`selflowtemp` wygasa w ciągu około minuty, a powtarzane 0 trzyma grzanie wyłączone: to własne
„Force Heating Off” EMS-ESP. To jedyne miejsce, gdzie „wyłącz” może być nastawą, bo kocioł sam wraca
do swojego sterowania. Kocioł przyjmuje nastawę z magistrali tylko poniżej ustawienia na własnym
panelu. Dane kotła są w JSON, w formacie zagnieżdżonym i w formacie jednego tematu. Wiadomość liczy
się dla sygnału tylko wtedy, gdy ma pole tego sygnału. Każde pole to krótka nazwa, którą EMS-ESP
nadaje własnej wartości kotła i publikuje na wierzchu danych kotła (jego źródła, `boiler.cpp` i
`locale_translations.h`; jego „tips and tricks” czytają tam `curflowtemp`). Własne wartości ciepłej
wody są zagnieżdżone pod `dhw`, a dokumenty nie mówią, gdzie leżą w formacie jednego tematu. Dlatego
nie mają pola, tak jak nastawa wysyłana do kotła (`selflowtemp` albo `setflowtemp`, dokumenty nie
mówią która). Ich wiek pochodzi tylko z Home Assistanta.

Znane ograniczenie `may_keep_setpoint_or_ignore_off` każe użytkownikowi sprawdzić na własnym
kotle dwie rzeczy, zanim włączy sterowanie. Dokumenty EMS-ESP wymieniają Buderus GB172i z własną
krzywą grzewczą, który nie pozwala wygasnąć ostatniej nastawie, a pewien użytkownik opisuje kocioł,
który ignoruje „wyłącz”. Nastawa 0 musi więc zatrzymać grzanie, a wartość musi zniknąć w ciągu
kilku minut, gdy nic jej już nie powtarza. Odczyt tej drogi to własny raport kotła, więc wtyczka
może tu zrobić próbę cieplejszej wartości.

**Drugi obieg** działa tylko tam, gdzie żadna jednostka sterująca kotła go nie prowadzi, przez moduł
mieszający, do którego wtyczka może pisać (MM10, IPM i podobne). Wtyczka zapisuje zadaną
temperaturę zasilania modułu, którą odczytuje z jego własnego raportu, a pompę (`pumpstatus`)
dopiero wtedy, gdy moduł pokaże wartość wtyczki. Nikt nie potwierdził tego jeszcze na prawdziwym
module. Gdy obiegiem steruje jednostka sterująca, zostaje on jej własny, jako „Sterowany przez inną
automatykę”.

### Przekaźnik przy kotle włącz/wyłącz

```yaml
schema_version: 1
id: relay
name_key: selector.connection.options.relay
protocol: on_off
behaviour:
  ch: {off_method: relay}
  hand_back: {method: relay_rest, confirmed_by: relay_state}
  on_ha_stop: {effect: stays}
  dhw: {write: none, active_source: none, enable_kept_by: unknown, flow_during_draw: unknown}
  fault_details: {needs_indication: false}
access:
  - id: relay
    verified: simulator
    boiler_class: on_off
    control_modes: [on_off, monitor]
    transport: {type: relay}
    readings: {report_mode: unknown}
    texts: {hint: selector.signal_hint.options.relay}
```

Timery i powtórzenia przekaźnika to jego własny mechanizm, ustawiany w formularzu przekaźnika. To,
że kocioł został oddany, pokazuje własny stan przekaźnika.

### Moduł Wi-Fi kotła lub integracja producenta

```yaml
schema_version: 1
id: boiler_module
name_key: selector.connection.options.boiler_module
protocol: proprietary
behaviour:
  topologies: [gateway_standalone, gateway_with_thermostat, virtual]
  setpoint: {write_type: unknown}
  ch: {write_type: unknown, off_method: switch}
  hand_back: {confirmed_by: entity_read_back}
  on_ha_stop: {effect: unknown}
  dhw: {write: none, active_source: entity, enable_kept_by: unknown, flow_during_draw: unknown}
  fault_details: {needs_indication: false}
access:
  - id: boiler_module
    verified: none
    boiler_class: by_mode
    control_modes: [full, monitor]
    transport: {type: entity}
    readings: {report_mode: unknown}
    texts: {hint: selector.signal_hint.options.boiler_module}
```

Z góry nic nie wiadomo, więc nic nie jest zapisywane, dopóki użytkownik nie zadeklaruje, jak encja
trzyma wartość. Moduł monitoruje, a temperaturę wody ustawia tylko tam, gdzie użytkownik celowo
wybierze pełne sterowanie (`by_mode`). Przez chmurę zostaje sam monitoring.

**Formularz już jej nie proponuje** (T11, decyzja właściciela z 2026-12-05). Od „Innej zapisywalnej
encji” różniła się tylko domyślną klasą, więc tamta karta jest teraz jedyną drogą dla encji, którą
wybiera użytkownik. Plik zostaje dla instalacji, które wybrały tę drogę wcześniej. Taka instalacja
zachowuje swoją drogę i działa z tego pliku jak dotąd, razem z klasą zależną od trybu. Pierwszy
panel pokazuje ją jako „Inną zapisywalną encję”; wybrana ponownie, instalacja zachowuje tę drogę.
Kod nazywa ją inną nazwą tamtej drogi (`ROUTE_ALIASES` w `control_config.py`).

### Inna zapisywalna encja

```yaml
schema_version: 1
id: other_entity
name_key: selector.connection.options.other_entity
protocol: unknown
behaviour:
  topologies: [gateway_standalone, gateway_with_thermostat, virtual]
  setpoint: {write_type: unknown}
  ch: {write_type: unknown, off_method: switch}
  hand_back: {confirmed_by: entity_read_back}
  on_ha_stop: {effect: unknown}
  dhw: {write: none, active_source: entity, enable_kept_by: unknown, flow_during_draw: unknown}
  fault_details: {needs_indication: false}
access:
  - id: other_entity
    verified: simulator
    boiler_class: flow_setpoint
    control_modes: [full, monitor]
    transport: {type: entity}
    readings: {report_mode: unknown}
    texts: {hint: selector.signal_hint.options.other_entity}
```

Użytkownik uzupełnia to, co ta karta zostawia jako `unknown`; do tego czasu nic nie jest
zapisywane. Przez chmurę zostaje sam monitoring. Od T11 to także droga dla modułu Wi-Fi kotła i
integracji producenta, i jej nazwa w formularzu to mówi. Jej klasa zostaje `flow_setpoint` w obu
trybach. Przy samym monitorowaniu klasa na nic nie wpływa: sterowanie jest wyłączone przez tryb.
Temperaturę wody wtyczka ustawia tylko tam, gdzie użytkownik celowo wybierze pełne sterowanie, jak
na każdej drodze. Własny odczyt umożliwia tu próbę cieplejszej wartości, jak przy EMS-ESP. Drugi
obieg nie jest przez nią ustawiany, podobnie jak przez własny moduł kotła, DIYLess czy przekaźnik.

### Inna integracja, tylko odczyt

```yaml
schema_version: 1
id: read_only
name_key: selector.connection.options.read_only
protocol: unknown
behaviour:
  dhw: {write: none, active_source: entity, enable_kept_by: unknown, flow_during_draw: unknown}
access:
  - id: read_only
    verified: none
    boiler_class: read_only
    control_modes: [monitor]
    transport: {type: none}
    readings: {report_mode: unknown}
    texts: {hint: selector.signal_hint.options.read_only}
```

Tylko monitoruje: nic nie jest zapisywane.

## 6. Wi-Fi i chmura

Wi-Fi to sposób, w jaki urządzenie się łączy. Nie mówi, dokąd idą polecenia. Home Assistant to wie:
manifest każdej integracji ma pole `iot_class`.

| `iot_class` | Przykłady | Sterowanie |
|---|---|---|
| `local_push` | `opentherm_gw`, `mqtt`, `esphome` | dozwolone |
| `local_polling` | `incomfort`, `bsblan` | dozwolone |
| `cloud_polling`, `cloud_push` | `vicare`, `evohome` | **tylko monitoring** |

Chmura nie nadaje się do tego sterowania. Bez internetu wtyczka nie mogłaby oddać kotła, a usługi w
chmurze ograniczają liczbę wywołań. Na przykład w darmowym planie Viessmanna limit to 1450 wywołań na
dobę, a po jego przekroczeniu konto jest blokowane na 24 godziny; samo odpytywanie przez Home
Assistant zajmuje 1440.

Wtyczka nie widzi pomocnika ani mostu MQTT postawionego przed chmurą, a integrację, która nie podaje
`iot_class`, uznaje za lokalną. Szablon może podać `link: cloud` dla drogi, którą zna.

## 7. Drogi jeszcze nieopisane

Te drogi istnieją, ale nie mają własnej karty. Dziś działają tylko jako „inna zapisywalna encja”,
tam gdzie oferują zapisywalne encje:

- ESPHome przez MQTT zamiast natywnego API, z własnym `reboot_timeout`;
- interfejsy REST firmware OTGW, EMS-ESP i DIYLess;
- DIYLess na własnym firmware (na ESPHome to droga ESPHome OpenTherm, gdy liczba `t_set` jest
  udostępniona);
- inne magistrale i mosty kotłów, na przykład eBUS albo BSB-LAN.

## 8. Dodanie urządzenia

Nowe urządzenie to plik i jego nazwa. Kod się nie zmienia.

1. Napisz jego plik w `device_templates/`, tak jak karty powyżej. `id` pliku to jego nazwa. `id`
   drogi jest nowe: małe litery, cyfry i `_`, na początku litera. Zacznij od
   [szablonu urządzenia z objaśnieniami](device-template.yaml): pokazuje każde pole z uwagą, a jego
   nagłówek wymienia te kroki razem z kartą i testami.
2. Dodaj nazwę drogi do każdego pliku tłumaczeń, pod `selector.connection.options.<id>`. Nowa
   podpowiedź trafia pod `selector.signal_hint.options`, nowe znane ograniczenie pod
   `selector.known_limit.options`: plik, który podaje ograniczenie bez tekstu, jest odrzucany.
3. Plik trafia do wydania po przeglądzie. Przy starcie wtyczka sprawdza go tymi samymi regułami co
   inne.

Pierwszy panel proponuje wtedy tę drogę, przed „Inną zapisywalną encją” i „Inną integracją, tylko
odczyt”. Wszystko, co robi, pochodzi z jej pliku: tryby, klasa, formularze, bezpieczeństwo, zapis
i odczyty. Kod sam nazywa kilka dróg: dla instalacji sprzed pytania o połączenie i dla własnych
odczytów; nowe urządzenie niczego z tego nie potrzebuje.

Droga może zniknąć z formularza bez porzucania instalacji, które ją wybrały. Jej plik zostaje, a
kod nazywa ją inną nazwą drogi, którą formularz proponuje (`ROUTE_ALIASES` w `control_config.py`).
Formularz już nigdy jej nie proponuje. Instalacja, która ją zapisała, zachowuje ją i działa z jej
pliku; pierwszy panel pokazuje ją jako drogę, którą nazywa. Od T11 jedyną taką drogą jest moduł
Wi-Fi kotła: jego miejsce zajęła „Inna zapisywalna encja”.

Jeśli jego plik później nie przejdzie sprawdzenia albo późniejsza wersja go usunie, instalacja,
która zapisała jego drogę, nadal startuje. Tylko monitoruje, z powodem „Brak sprawdzonego pliku
urządzenia dla połączenia kotła”, a oddanie kotła, które wciąż jest winne, idzie ścieżką zapisu,
którą kocioł został przejęty. Jej zapisany tryb sterowania czeka na plik: panel trybu pokazuje go
obok samego monitorowania, z uwagą, więc zapis go zachowuje, a sterowanie wraca z nim, gdy plik
znów przejdzie sprawdzenie. Inne połączenie wybrane w jej miejsce pyta o tryb od nowa. Zapisane
połączenie, którego nie może mieć żadna droga, pierwszy panel pokazuje do ponownego wyboru.

Dowodem jest test, a nie dołączone urządzenie: `tests/integration/test_device_file_alone.py`
dodaje plik urządzenia i jego nazwę, a wtyczka proponuje je, zapisuje i uruchamia.
