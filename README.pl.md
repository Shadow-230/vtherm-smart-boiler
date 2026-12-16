[English version](README.md)

[![Status][status-shield]](#stan)
[![Release][release-shield]][releases]
[![Commit activity on dev][commits-shield]][commits]
[![License][license-shield]][license]
[![HACS][hacs-shield]](#instalacja)
[![Buy me a coffee][bmc-shield]][bmc]

# Smart Boiler for Versatile Thermostat

<p align="center">
  <img src="docs/images/logo.png" alt="Smart Boiler for Versatile Thermostat logo" width="280" />
</p>

<p align="center"><b>
Prowadzi kocioł centralnego ogrzewania według potrzeb pomieszczeń z Versatile Thermostat i zawsze
bezpiecznie go oddaje.
</b></p>

> **Sterowanie jest wyłączone, dopóki go nie włączysz.**
> Sterowanie Smart Boiler jest testowane z symulowanym kotłem na testowych instancjach Home
> Assistant i od 2026-12-08 prowadzi kocioł autora. Monitor tylko
> czyta; sterowanie pozostaje wyłączone, dopóki nie włączysz go
> w ustawieniach wtyczki. Na początku włączaj je tam, gdzie możesz obserwować ogrzewanie. Zgłaszaj,
> co widzisz: [zgłoszenia][issues].
> Gdzie jesteśmy: [Stan](#stan) · co dalej: [Plan rozwoju](#plan-rozwoju).

**Smart Boiler for Versatile Thermostat** to wtyczka do [Versatile Thermostat][vt] (VT) — nie jest
częścią VT ani dziełem jego autorów — która prowadzi kocioł centralnego ogrzewania — gazowy,
olejowy, elektryczny lub na inne paliwo, każdy, z którym Home Assistant się komunikuje, ale nie
pompę ciepła — według tego, czego pomieszczenia naprawdę potrzebują: mniej i dłuższych cykli pracy
palnika, więcej kondensacji tam, gdzie kocioł kondensuje, mniej paliwa na stopniodzień — przy tym
samym komforcie w pomieszczeniach i bez zaburzania własnych modeli pomieszczeń w algorytmach stref.
O tym, kiedy kocioł grzeje, nadal decyduje kocioł centralny VT; wtyczka dokłada sterowanie
temperaturą wody w kotle i zawsze wie, jak oddać kocioł jego własnemu sterowaniu.

To **nie** jest regulator pomieszczeń (pomieszczenia zostają przy VT i jego algorytmach), nie
steruje zaworami pomieszczeń ani pompami ciepła i sama nie wysyła żadnych danych poza twój Home Assistant;
tylko asystent AI, którego tam ustawisz, może czytać dane kotła i wysyła to, co przeczyta, do
wybranego przez ciebie dostawcy AI.

# Co robi

- **Monitorowanie, a sterowanie, kiedy zechcesz.** Obserwuje kocioł — cykle pracy palnika i ich
  długość, kondensację, pobory ciepłej wody, gaz na stopniodzień, problemy z sygnałami — a po
  7 dniach danych stawia mu diagnozę: w porządku albo warto się przyjrzeć i dlaczego. Mówi, czemu
  palnik się zatrzymał i czemu palił długo, wskazuje czujnik, który nie może być tym, do czego go
  wybrano (powrót cieplejszy od zasilania, czujnik zewnętrzny w domu), i proponuje najniższą
  temperaturę zasilania na łagodne dni. Dopóki nie włączysz sterowania, kocioł pracuje jak dotąd;
  włączyć je możesz od pierwszego dnia.
- **Temperatura wody zależna od pogody** według krzywej, którą wpisujesz, ograniczona najniższą
  i najwyższą temperaturą wody oraz maksimum każdego obiegu.
- **Każdy obieg taki, jaki masz:** prosto z kotła, za buforem albo sprzęgłem hydraulicznym z
  własnym zasilaniem i powrotem, za mieszaczem samego kotła, osobny, za zaworem stałym — albo
  **za zaworem mieszającym prowadzonym przez wtyczkę**, np. podłogówka obok grzejników: własna
  woda, stała albo według własnej krzywej; wtyczka prowadzi zawór — przez regulator, który
  przyjmuje temperaturę zadaną, albo położeniem zaworu — zamyka go, gdy woda zmieszana jest za
  gorąca albo zginie jej czujnik, i daje kotłowi wodę, jakiej potrzebuje najcieplejszy proszący
  obieg.
- **Ciepła woda:** kocioł dwufunkcyjny albo zasobnik, jego temperatura i zadana, gdzie kocioł je
  podaje, oraz „Grzej wodę teraz” jako prośba, na którą odpowiada Twoja automatyzacja.
- **Grzanie włącza się i wyłącza tak, jak decyduje VT:** kocioł centralny VT, z własnymi progami
  i opóźnieniem włączenia, przełącza pomocnika wł./wył., a wtyczka idzie za nim. Pomieszczenia to
  termostaty VT z zaznaczonym „Używane przez kocioł centralny”; ochrona przed mrozem też należy
  do VT.
- **Zapisuje przez to, co masz:** OpenTherm Gateway (`opentherm_gw` z Home Assistant albo jego
  firmware przez MQTT), ESPHome OpenTherm, EMS-ESP, przekaźnik dla kotła wł./wył. albo inną
  wybraną encję do zapisu — każde połączenie opisane własnym plikiem urządzenia.
- **Najpierw bezpieczeństwo:** ochrona przed częstym taktowaniem, odczyt zwrotny każdego
  zapisu, nigdy walka z innym sterownikiem, nic zapisywanego do trwałej pamięci kotła
  i bezpieczne oddanie kotła jego własnemu sterowaniu przy każdym wyjściu — ponawiane aż do
  potwierdzenia; tylko zapis ustawień, gdy nastawa sama wygasa, a sterowanie zostaje włączone,
  niczego nie oddaje. Encja wybrana do dwóch ról albo taka, której Home Assistant nie ma, blokuje
  sterowanie z podaniem powodu; sygnał ciepłej wody, który utknął na „włączony”, jest wskazany.
- **Strona „Smart Boiler” w menu bocznym i karty.** Kocioł w jednym miejscu — jego stan, instalacja
  narysowana z twoich ustawień z obiegami, które biorą wodę, krzywa grzewcza z tym, gdzie jest
  teraz, ostatnie 24 h do odtworzenia — oraz palnik, zużycie gazu, analizy, dziennik tego, co
  wtyczka zdecydowała i dlaczego, i alarmy. Nic więcej do instalowania; administrator może tam zmienić krzywą, po
  potwierdzeniu. Sterowanie przełącza administrator w ustawieniach wtyczki, a także automatyzacje.
  Tam, gdzie jest zainstalowany własny panel VT, VTherm Dashboard, wtyczka pokazuje się też w nim
  — jej alarmy, kocioł teraz, zakładka Kocioł, widżet na każdym termostacie i jej ustawienia — i
  niczego nie trzeba ustawiać.
- **Zapytaj asystenta AI o kocioł.** Osiem narzędzi tylko do odczytu w zestawie **Assist** Home
  Assistanta — stan, alarmy, dziennik, palnik i diagnoza, krzywa, pomieszczenia, ciepła woda,
  ustawienia —
  dostępnych, gdy któraś encja wtyczki jest udostępniona asystentom głosowym. Żadne niczego nie
  zmienia; to, co narzędzie odpowie, trafia do wybranego przez ciebie dostawcy AI.
- Każda opcja ma ostrożną wartość domyślną i opis, który mówi, co robi i czym ryzykuje.

# Jak to wygląda

Zrzuty z testowego Home Assistanta z wtyczką, Versatile Thermostat i VTherm Dashboard, z
symulowanym kotłem: zasobnik ciepłej wody, grzejniki prosto z kotła i podłoga za zaworem
mieszającym prowadzonym przez wtyczkę.

**Strona Smart Boiler.** Stan i to, czy sterowanie jest włączone, kafelki oraz instalacja
narysowana z Twoich ustawień: kocioł, zasobnik i każdy obieg, woda podgrzana tam, gdzie bierze ciepło
pokój, który widzi wtyczka, i płynąca, gdy palnik pali na ogrzewanie lub ciepłą wodę, albo tam, gdzie mówi o tym sygnał pompy.

![Strona Smart Boiler: stan, kafelki i instalacja narysowana z ustawień](docs/images/overview-pl.png)

**Ostatnie 24 h.** Woda kotła, własna woda każdego obiegu — woda zmieszana podłogi z jej zadaną i
chwilami, gdy zawór zamknął się dla bezpieczeństwa —, ciepła woda i praca kotła na jednej osi
czasu; po odtworzeniu strona pokazuje tamtą chwilę.

![Ostatnie 24 h: woda kotła, woda każdego obiegu, ciepła woda i praca kotła](docs/images/chart-pl.png)

**Krzywa grzewcza**, narysowana jak zwykły wykres (temperatura na zewnątrz rośnie w prawo, a woda w górę, więc krzywa opada
w prawo), z tym, gdzie jest teraz, ostatnimi 7 dniami i własną krzywą podłogi; administrator zmienia ją tutaj, z rysunkiem przed i po.

![Krzywa grzewcza z tym, gdzie jest teraz, i własną krzywą podłogi](docs/images/curve-pl.png)

**Zakładka Palnik.** Starty na godzinę, typowe palenie, krótkie palenia, godziny palnika i
kondensacja — za ostatnie 24 h, jeden dzień albo kilka; palenia na osi czasu i to, jak długo
trwały.

![Zakładka Palnik: kafelki palnika, palenia na osi czasu i ich długość](docs/images/burner-pl.png)

**W VTherm Dashboard**, jeśli jest zainstalowany: alarmy i ostrzeżenia kotła z punktami
kontrolnymi oraz kocioł teraz — jego rysunek, woda, pokoje, które wołają, i każdy obieg.

![VTherm Dashboard: alarmy i ostrzeżenia kotła z punktami kontrolnymi](docs/images/dashboard-alarms-pl.png)

![VTherm Dashboard: kocioł teraz, z rysunkiem i każdym obiegiem](docs/images/dashboard-boiler-now-pl.png)

# Do czego się przydaje

- **Czy mój kocioł taktuje?** Wskaż sygnały kotła i zostaw sterowanie wyłączone: monitor liczy
  starty na godzinę, długość cykli pracy palnika, udział kondensacji i gaz na stopniodzień, a jego
  diagnoza mówi prostymi słowami, co znaczy każda liczba. Nic nie trafia do kotła.
- **Kocioł OpenTherm i VT w każdym pomieszczeniu.** Wtyczka ustawia temperaturę wody według
  temperatury na zewnątrz i włącza oraz wyłącza grzanie tak, jak decyduje kocioł centralny VT —
  przez OpenTherm Gateway, ESPHome OpenTherm albo EMS-ESP. Z termostatem ściennym na bramce kocioł
  wraca do niego przy każdym oddaniu sterowania.
- **Kocioł wł./wył.** Przekaźnik na zaciskach termostatu pokojowego przełącza się tak, jak
  decyduje kocioł centralny VT; wtyczka sprawdza przekaźnik albo powtarza polecenie i oddaje
  sterowanie do stanu przekaźnika po oddaniu.
- **Podłogówka bez mieszacza.** Najwyższa temperatura wody obiegu ogranicza każdą nastawę, a alarm
  mówi, gdy zmierzone zasilanie długo jest wyższe.
- **Grzejniki prosto z kotła i podłoga za zaworem mieszającym.** Grzejniki idą za krzywą kotła,
  podłoga za własną wodą; wtyczka prowadzi zawór podłogi i prosi kocioł tylko o to, czego
  potrzebuje najcieplejszy proszący obieg. Własny ogranicznik bezpieczeństwa podłogi nadal jest
  wymagany.

# Wymagania

| Wymaganie | Wersja |
|---|---|
| Home Assistant | 2026.11.0 lub nowszy — wymaga go najnowszy VT (12.1.1); 0.2.4 działa jeszcze na 2026.10.4 |
| Versatile Thermostat | 10.6.5 lub nowszy (w Home Assistancie przedstawia się jako 10.6.4); ze starszym VT wtyczka nie steruje kotłem. Wtyczka jest testowana na najnowszym VT, teraz 12.1.1, który wymaga Home Assistanta 2026.11.0 i `vtherm_api` 0.14.1 |
| `vtherm_api` | 0.9.0 lub nowsza, instalowana z VT i wtyczką |
| SmartPI, Auto-TPI | opcjonalne; działa każdy algorytm stref VT; testy działają na SmartPI 1.1.3 |
| VTherm Dashboard | opcjonalny; 0.3.0 lub nowszy, przed 1.0 (sprawdzony z 0.4.0) |

Monitorować można każdy kocioł, którego sygnały Home Assistant pokazuje jako encje. Do
sterowania wtyczka zapisuje przez OpenTherm Gateway (integrację `opentherm_gw` z Home Assistant
albo jej firmware przez MQTT), ESPHome OpenTherm, EMS-ESP, przekaźnik dla kotła wł./wył. albo inną
wybraną encję do zapisu. Nie jest zapisywane nic, co kocioł zachowałby w trwałej pamięci. Każde
połączenie jest testowane z symulowanym kotłem. Co zapisuje każde połączenie i co robi po oddaniu
sterowania: [przewodnik, część 5][guide-connect].

# Instalacja

Zainstaluj najnowsze wydanie, 0.2.6. W skrócie:

1. Dodaj `Shadow-230/vtherm-smart-boiler` z linku: w Marketplace (Home Assistant 2026.11 i nowszy)
   albo jako niestandardowe repozytorium w HACS (2026.10 i starszy; proponuje tylko 0.2.4). Ten
   przycisk otwiera je w Twoim Home Assistancie:

   [![Otwórz to repozytorium w Marketplace Twojego Home Assistanta][marketplace-badge]][marketplace-link]
2. Zainstaluj: Home Assistant proponuje `v0.2.6`.
3. Uruchom ponownie Home Assistant.

Krok po kroku, także ręcznie: [przewodnik, część 2][guide-install]. Potem
[szybki start][guide-start] prowadzi przez ustawienia.

# Dokumentacja

Wszystko, czego potrzebuje użytkownik, jest w **przewodniku** — 🇵🇱 [Przewodnik
użytkownika][guide] · 🇬🇧 [User guide][guide-en]:

| Co chcesz wiedzieć | Gdzie w przewodniku |
|---|---|
| Co jest potrzebne, jak zainstalować, pierwsze ustawienia | [1–3][guide] |
| Jak to działa: diagnoza kotła, włączanie i wyłączanie grzania, temperatura wody, mróz (po stronie VT), obiegi, algorytmy stref | [4][guide-how] |
| Jak podłączyć kocioł i co robi oddanie sterowania przy każdym połączeniu | [5][guide-connect] |
| Bezpieczeństwo: oddanie sterowania, inne sterowniki, utrata łączności, świeżość danych | [6][guide-safety] |
| Co znaczy każdy alarm i zgłoszenie w Naprawach | [7][guide-alarms] |
| Encje | [9][guide-entities] |
| Jak często odświeżają się dane i co zostaje lokalnie | [10, 11][guide-updates] |
| Opcje i czym każda ryzykuje | [12][guide-options] |
| Przykłady automatyzacji | [13][guide-automations] |
| Rozwiązywanie problemów | [14][guide-troubleshooting] |
| Znane ograniczenia | [15][guide-limitations] |
| Usuwanie | [16][guide-removal] |

Specyfikacja, dokumentacja techniczna, plany i raporty z testów są wymienione na
[mapie dokumentacji][docs-map].

Gałąź `main` zawiera wydany kod i te dokumenty; rozwijany kod jest na gałęzi [`dev`][dev].

# Stan

| Etap | Stan |
|---|---|
| 0.1 Monitor (tylko odczyt) | zbudowany, wydany razem z 0.2 |
| 0.2 Podstawa sterowania | zbudowana; poprawiona po trzech pełnych przeglądach (0.2.1, 0.2.2, 0.2.3) |
| Testy na testowym Home Assistant | zrobione dla wydania; nic otwartego we wtyczce |
| Pierwsze wydanie wstępne: 0.2.3-beta.1, beta | wydane na GitHubie jako pre-release |
| 0.2.3-beta.2: poprawki po pierwszej konfiguracji u właściciela | wydanie wstępne na GitHubie |
| 0.2.3-beta.3: krzywa, ciepła woda, jednostki, lżejszy start, wartości oparte na publikacjach | wydanie wstępne na GitHubie |
| 0.2.3-beta.4: prostsze ustawienia, diagnoza kotła, dlaczego kocioł tak zrobił, „wyłącz” z VT po 2 minutach | wydanie wstępne na GitHubie |
| 0.2.3-beta.5: pliki urządzeń dla każdego połączenia, zakresy czasu na stronie Smart Boiler, strona w menu bocznym jako ustawienie | wydanie wstępne na GitHubie |
| 0.2.3-beta.6: wtyczka w VTherm Dashboard, dane kotła dla asystentów AI, wychwytywanie błędnych danych, jaśniejsze teksty monitora, wejścia SmartPI 1.0 | wydanie wstępne na GitHubie |
| 0.2.3-beta.7: „grzej wodę teraz” jako prośba, na którą odpowiada Twoja automatyzacja, trwałe zgłoszenia w Naprawach osobno dla każdego pokoju, grzanie przez opóźnienie włączenia VT, wycofana korekta komfortu | wydanie wstępne na GitHubie |
| 0.2.3-beta.8: obieg za zaworem mieszającym prowadzonym przez wtyczkę i widoczny na każdym ekranie, zasilanie i powrót każdego obiegu, woda z kotła według najcieplejszego proszącego obiegu, „wyłącz” z VT wstrzymywane tylko, gdy palnik się pali, wykres w Przeglądzie czytelny na telefonie | wydanie wstępne na GitHubie |
| 0.2.3-rc.1: pierwszy kandydat do wydania — podsumowanie alarmów z nazwą punktu kontrolnego, „za mało pełnych paleń” na karcie Palnik, każdy obieg pod własną nazwą | wydanie wstępne na GitHubie |
| 0.2.3: pierwsze wydanie — rysunek w pełnym rozmiarze, wczesne ostrzeżenia oceniane także, gdy kocioł pali prawie całą dobę, i mówiące, czego im brakuje, „Nie daje ciepła” stały przez start | wydanie na GitHubie, zastąpione przez 0.2.4 |
| 0.2.4: kod 0.2.3 na licencji AGPL-3.0; ostatnie wydanie dla Home Assistanta 2026.10 | wydanie na GitHubie |
| 0.2.5: Home Assistant 2026.11.0 lub nowszy, testy na VT 12.1.1 i SmartPI 1.1.3, zapis ustawień bez oddania kotła tam, gdzie zapis sam wygasa, usunięte zwalnianie ograniczenia modulacji, poprawiony rysunek i krzywa grzewcza, „eksperymentalne” usunięte z nazwy sterowania | wydanie na GitHubie |
| 0.2.6: „Kocioł teraz” rysuje płynącą wodę, gdy pali się palnik, tam gdzie nie wybrano sygnału pompy | wydanie na GitHubie |
| Z prawdziwym kotłem | instalacja autora od 2026-12-08, przez OTGW po MQTT; potem testujący |

# Plan rozwoju

| Wydanie | Zawartość |
|---|---|
| 0.2 Podstawa sterowania | monitor plus sterowanie temperaturą wody, grzanie włączane i wyłączane tak, jak decyduje kocioł centralny VT, bezpieczne oddanie kotła, obieg za zaworem mieszającym, strona „Smart Boiler” i jej miejsce w panelu VT |
| 0.2.5 Poprawki (wydane) | dokumenty uzgodnione z kodem, poprawiony rysunek „Kocioł teraz” i osie krzywej grzewczej, usunięte „eksperymentalne”, zapis ustawień bez oddania kotła tam, gdzie zapis sam wygasa, przykładowe automatyzacje „grzej wodę użytkową teraz” dla każdego interfejsu kotła |
| 0.2.6 Rysunek (wydane) | „Kocioł teraz” rysuje płynącą wodę, gdy pali się palnik, tam gdzie nie wybrano sygnału pompy |
| 0.3 Własne dane kotła | każdy sygnał, który podaje kocioł, pokazany i oceniony; tylko odczyt i pokazywanie |
| 0.4 Skąd biorą się starty | każdy start i minuta palnika w dobie z przyczyną oraz policzone, ile zaoszczędziłaby ochrona przed częstymi startami; tylko obserwuje |
| Później, w kolejności ustalanej przy planowaniu | dowolny układ obiegów (drugi obieg przez kocioł, więcej zaworów mieszających i pomp), temperatura wody, tryb jak termostat, lepsza znajomość kotła, podpowiedzi i uczenie po stronie wody, potem wyprzedzanie dla wolnych grzejników z zapisanych prognoz; domyślna lista Marketplace, więcej urządzeń |

Cele są zamierzeniami, nie zobowiązaniami; każde wydanie zbiera dane dla następnego. Szczegóły:
[plan rozwoju][plan].

# Współtworzenie

Wkład jest mile widziany — otwieraj pull requesty do `dev`. Najpierw przeczytaj
[`CONTRIBUTING.md`][contributing]: ta integracja steruje ogrzewaniem domu, więc każda zmiana jest
mała, przetestowana i przejrzana. Jakie automatyczne sprawdzenia działają i kiedy, opisuje jego
część [Checks](CONTRIBUTING.md#checks).

# ☕ Wsparcie

Jeśli Smart Boiler for Versatile Thermostat Ci się przydaje, możesz wesprzeć jego rozwój tutaj:

<a href="https://buymeacoffee.com/shadow23"><img src="https://cdn.buymeacoffee.com/buttons/v2/default-yellow.png" alt="Buy me a coffee" height="50"></a>

# Autorzy

[@Shadow-230](https://github.com/Shadow-230)

# Licencja

[GNU Affero General Public License v3.0][license] (AGPL-3.0-only), od wersji po 0.2.3: każdy może
ją używać, zmieniać i udostępniać za darmo, a kto wbuduje ją we własne oprogramowanie albo
udostępni przez sieć, udostępnia swój kod na tej samej licencji. Wersje do 0.2.3 włącznie
zostały wydane na Apache License 2.0 i na niej zostają.

[vt]: https://github.com/jmcollin78/versatile_thermostat
[dev]: https://github.com/Shadow-230/vtherm-smart-boiler/tree/dev
[plan]: docs/pl/development/plan.md
[contributing]: CONTRIBUTING.md
[license]: LICENSE
[releases]: https://github.com/Shadow-230/vtherm-smart-boiler/releases
[marketplace-link]: https://my.home-assistant.io/redirect/marketplace_repository/?owner=Shadow-230&repository=vtherm-smart-boiler&category=integration
[issues]: https://github.com/Shadow-230/vtherm-smart-boiler/issues
[commits]: https://github.com/Shadow-230/vtherm-smart-boiler/commits/dev
[bmc]: https://buymeacoffee.com/shadow23
[guide]: docs/pl/user-guide/user-guide.md
[guide-install]: docs/pl/user-guide/user-guide.md#2-instalacja
[guide-start]: docs/pl/user-guide/user-guide.md#3-szybki-start
[guide-how]: docs/pl/user-guide/user-guide.md#4-jak-to-działa
[guide-connect]: docs/pl/user-guide/user-guide.md#5-podłączenie-kotła
[guide-safety]: docs/pl/user-guide/user-guide.md#6-bezpieczeństwo-i-oddanie-sterowania
[guide-alarms]: docs/pl/user-guide/user-guide.md#7-alarmy-i-zgłoszenia-w-naprawach
[guide-entities]: docs/pl/user-guide/user-guide.md#9-encje
[guide-updates]: docs/pl/user-guide/user-guide.md#10-jak-często-odświeżają-się-dane
[guide-options]: docs/pl/user-guide/user-guide.md#12-opcje-i-ryzyko
[guide-automations]: docs/pl/user-guide/user-guide.md#13-przykłady-automatyzacji
[guide-troubleshooting]: docs/pl/user-guide/user-guide.md#14-rozwiązywanie-problemów
[guide-limitations]: docs/pl/user-guide/user-guide.md#15-znane-ograniczenia
[guide-removal]: docs/pl/user-guide/user-guide.md#16-usuwanie
[guide-en]: docs/en/user-guide/user-guide.md
[docs-map]: docs/pl/README.md
[status-shield]: https://img.shields.io/badge/status-pierwsze%20wydanie-green.svg?style=for-the-badge
[release-shield]: https://img.shields.io/github/v/release/Shadow-230/vtherm-smart-boiler?style=for-the-badge
[commits-shield]: https://img.shields.io/github/commit-activity/m/Shadow-230/vtherm-smart-boiler/dev.svg?style=for-the-badge
[license-shield]: https://img.shields.io/badge/license-AGPL--3.0-blue.svg?style=for-the-badge
[hacs-shield]: https://img.shields.io/badge/HACS-custom%20repository-orange.svg?style=for-the-badge
[marketplace-badge]: https://my.home-assistant.io/badges/marketplace_repository.svg
[bmc-shield]: https://img.shields.io/badge/buy%20me%20a%20coffee-shadow23-ffdd00.svg?style=for-the-badge&logo=buymeacoffee&logoColor=black
