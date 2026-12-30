[English version](README.md)

[![Release][release-shield]][releases]
[![Commit activity on qas][commits-shield]][commits]
[![License][license-shield]][license]
[![HACS][hacs-shield]](#instalacja)
[![Buy me a coffee][bmc-shield]][bmc]

# Smart Boiler for Versatile Thermostat

<p align="center">
  <img src="https://raw.githubusercontent.com/Shadow-230/vtherm-smart-boiler/main/docs/images/logo.png" alt="Smart Boiler for Versatile Thermostat logo" width="280" />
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

**Strona Smart Boiler.** Stan i to, czy sterowanie jest włączone, kafelki oraz instalacja narysowana
z Twoich ustawień: kocioł, zasobnik i każdy obieg, woda podgrzana tam, gdzie bierze ciepło pokój,
który widzi wtyczka, i płynąca, gdy palnik pali na ogrzewanie lub ciepłą wodę, albo tam, gdzie mówi
o tym sygnał pompy.

![Strona Smart Boiler: stan, kafelki i instalacja narysowana z ustawień](docs/images/overview-pl.png)

# Wymagania

| Wymaganie | Wersja |
|---|---|
| Home Assistant | 2026.11.0 lub nowszy — wymaga go najnowszy VT (13.0.2) |
| Versatile Thermostat | 10.6.5 lub nowszy (w Home Assistancie przedstawia się jako 10.6.4); ze starszym VT wtyczka nie steruje kotłem. Wtyczka jest testowana na najnowszym VT, teraz 13.0.2, który wymaga Home Assistanta 2026.11.0 i `vtherm_api` 0.14.1 |
| `vtherm_api` | 0.9.0 lub nowsza, instalowana z VT i wtyczką |
| SmartPI, Auto-TPI | opcjonalne; działa każdy algorytm stref VT; testy działają na SmartPI 1.2.1 |
| VTherm Dashboard | opcjonalny; 0.3.0 lub nowszy, przed 1.0 (testy automatyczne uruchamiają wtyczkę w 0.5.2); panel 0.5 jest dla VT 13, więc z VT 12 lub starszym zostań przy panelu 0.4 |

Monitorować można każdy kocioł, którego sygnały Home Assistant pokazuje jako encje. Do
sterowania wtyczka zapisuje przez OpenTherm Gateway (integrację `opentherm_gw` z Home Assistant
albo jej firmware przez MQTT), ESPHome OpenTherm, EMS-ESP, przekaźnik dla kotła wł./wył. albo inną
wybraną encję do zapisu. Nie jest zapisywane nic, co kocioł zachowałby w trwałej pamięci. Każde
połączenie jest testowane z symulowanym kotłem. Co zapisuje każde połączenie i co robi po oddaniu
sterowania: [przewodnik, część 5][guide-connect].

# Instalacja

Zainstaluj najnowsze wydanie. W skrócie:

1. W Marketplace (Home Assistant 2026.11 i nowszy) wyszukaj **Smart Boiler** i otwórz **Smart Boiler
   for Versatile Thermostat** albo dodaj `Shadow-230/vtherm-smart-boiler` z linku. Ten przycisk
   otwiera je w Twoim Home Assistancie:

   [![Otwórz to repozytorium w Marketplace Twojego Home Assistanta][marketplace-badge]][marketplace-link]
2. Zainstaluj: Home Assistant proponuje najnowsze wydanie.
3. Uruchom ponownie Home Assistant.

Krok po kroku, także ręcznie: [przewodnik, część 2][guide-install]. Potem
[szybki start][guide-start] prowadzi przez ustawienia.

# Co robi

- **Monitorowanie, a sterowanie, kiedy zechcesz.** Obserwuje kocioł — cykle pracy palnika i ich
  długość, kondensację, pobory ciepłej wody, gaz na stopniodzień, problemy z sygnałami — a po około
  tygodniu danych i 20 pełnych paleniach na ogrzewanie stawia mu diagnozę: w porządku albo warto się
  przyjrzeć i dlaczego. Mówi, czemu palnik się zatrzymał i czemu palił długo, wskazuje czujnik,
  który nie może być tym, do czego go wybrano (powrót cieplejszy od zasilania, czujnik zewnętrzny w
  domu), i proponuje najniższą temperaturę zasilania na łagodne dni. Dopóki nie włączysz sterowania,
  kocioł pracuje jak dotąd; włączyć je możesz od pierwszego dnia.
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
- **Odcięcie zewnętrzne:** powyżej pewnej temperatury na zewnątrz (domyślnie 20 °C, z pasmem
  1 K) wtyczka wstrzymuje centralne ogrzewanie, cokolwiek woła VT, by oszczędzać paliwo w łagodne
  dni. Ciepła woda nadal grzeje. Jest domyślnie włączone; ustawiasz je lub wyłączasz w **Trybie
  sterowania**. Bez bieżącego odczytu temperatury zewnętrznej nigdy nie wstrzymuje.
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
- **Zapytaj asystenta AI o kocioł.** Dziewięć narzędzi tylko do odczytu w zestawie **Assist** Home
  Assistanta — stan, alarmy, dziennik, palnik i diagnoza, analizy, krzywa, pomieszczenia, ciepła
  woda, ustawienia — dostępnych, gdy któraś encja wtyczki jest udostępniona asystentom głosowym.
  Żadne niczego nie zmienia; to, co narzędzie odpowie, trafia do wybranego przez ciebie dostawcy
  AI.
- Każda opcja ma ostrożną wartość domyślną i opis, który mówi, co robi i czym ryzykuje.

# Jak to wygląda

Zrzuty z testowego Home Assistanta z wtyczką, Versatile Thermostat i VTherm Dashboard, z
symulowanym kotłem: zasobnik ciepłej wody, grzejniki prosto z kotła i podłoga za zaworem
mieszającym prowadzonym przez wtyczkę.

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

# Dokumentacja

Wszystko, czego potrzebuje użytkownik, jest w **przewodniku** — 🇵🇱 [Przewodnik
użytkownika][guide] · 🇬🇧 [User guide][guide-en]:

| Co chcesz wiedzieć | Gdzie w przewodniku |
|---|---|
| [Co jest potrzebne][guide-prerequisites], [jak zainstalować][guide-install], [pierwsze ustawienia][guide-start] | 1–3 |
| [Jak to działa: diagnoza kotła, włączanie i wyłączanie grzania, temperatura wody, mróz (po stronie VT), obiegi, algorytmy stref][guide-how] | 4 |
| [Jak podłączyć kocioł i co robi oddanie sterowania przy każdym połączeniu][guide-connect] | 5 |
| [Bezpieczeństwo: oddanie sterowania, inne sterowniki, utrata łączności, świeżość danych][guide-safety] | 6 |
| [Co znaczy każdy alarm i zgłoszenie w Naprawach][guide-alarms] | 7 |
| [Encje][guide-entities] | 9 |
| [Jak często odświeżają się dane][guide-updates] i [co zostaje lokalnie][guide-local] | 10, 11 |
| [Opcje i czym każda ryzykuje][guide-options] | 12 |
| [Przykłady automatyzacji][guide-automations] | 13 |
| [Rozwiązywanie problemów][guide-troubleshooting] | 14 |
| [Znane ograniczenia][guide-limitations] | 15 |
| [Usuwanie][guide-removal] | 16 |

Specyfikacja, dokumentacja techniczna, plany i raporty z testów są wymienione na
[mapie dokumentacji][docs-map].

Gałąź `main` zawiera kod gotowy do wydania i te dokumenty; rozwijany kod jest na gałęzi [`qas`][qas].

# Stan

| Etap | Stan |
|---|---|
| 0.1 Monitor (tylko odczyt) | zbudowany, wydany razem z 0.2 |
| 0.2 Podstawa sterowania | zbudowana; poprawiona po trzech pełnych przeglądach (0.2.1, 0.2.2, 0.2.3) |
| Testy na testowym Home Assistant | zrobione dla wydania; nic otwartego we wtyczce |

Każde wydanie, z tym, co zmienia: [strona wydań][releases] i
[CHANGELOG.md](CHANGELOG.md).

Z prawdziwym kotłem: instalacja autora od 2026-12-08, przez OTGW po MQTT; potem testujący.

# Plan rozwoju

| Wydanie | Zawartość |
|---|---|
| 0.2 Podstawa sterowania | monitor plus sterowanie temperaturą wody, grzanie włączane i wyłączane tak, jak decyduje kocioł centralny VT, bezpieczne oddanie kotła, obieg za zaworem mieszającym, strona „Smart Boiler” i jej miejsce w panelu VT |
| 0.2.5 Poprawki (wydane) | dokumenty uzgodnione z kodem, poprawiony rysunek „Kocioł teraz” i osie krzywej grzewczej, usunięte „eksperymentalne”, zapis ustawień bez oddania kotła tam, gdzie zapis sam wygasa, przykładowe automatyzacje „grzej wodę użytkową teraz” dla każdego interfejsu kotła |
| 0.2.6 Rysunek (wydane) | „Kocioł teraz” rysuje płynącą wodę, gdy pali się palnik, tam gdzie nie wybrano sygnału pompy |
| 0.2.7 Wyłączenie przy cieple na zewnątrz (wydane) | centralne ogrzewanie wyłączone powyżej temperatury zewnętrznej, domyślnie włączone przy 20 °C; ciepła woda jak dotąd; Home Assistant instaluje zip każdego wydania |
| 0.2.8 Poprawione usterki (wydane) | czujnik zewnętrzny uznany za zacięty albo za ciepły zostaje poza krzywą grzewczą, woda z kotła trzymana na maksimum obiegu z zaworem mieszającym, zgłoszenie, gdy zaworu nie udało się oddać, „Kocioł teraz”, gdy pokoje przestają wołać, modulacja palnika w VTherm Dashboard; testy na Versatile Thermostat 13 i SmartPI 1.2 |
| 0.3.0 Woda dla obiegów, które wołają (wydane) | kocioł daje wodę tego wołającego obiegu, który potrzebuje najcieplejszej, a każdy obieg ma własną wodę; drugi obieg, który miesza kocioł; straty ciepła i próg grzania pokazywane wcześnie; krzywa grzewcza w VTherm Dashboard; zawór mieszający zawsze dostaje polecenie zamknięcia, gdy jego woda jest za gorąca |
| 0.3.1 Ostrzeżenie o małym przepływie (wydane) | ostrzeżenie, że wszystkie zawory są zamknięte, a pompa pracuje, czyta własne otwarcie każdego zaworu i stan każdego przekaźnika i pojawia się po 5 minutach; tylko informuje |
| 0.3.2 Diagnostyka kotła (wydane) | ostrzeżenie o milczącym czujniku zewnętrznym, zanim Versatile Thermostat ograniczy ogrzewanie pokoi; policzone restarty interfejsu kotła, nieudane zapłony i zaniki płomienia; Analizy w trzech podzakładkach; spokojniejszy zawór mieszający podczas grzania ciepłej wody użytkowej, tam gdzie wtyczka ustawia jego pozycję |
| 0.4 Dość przepływu wody, mniej startów | kocioł rusza tylko przy dość otwartych zaworach, zawór trzymany otwarty, aż pompa stanie, najkrótszy czas pracy i najkrótszy postój kotła; każde domyślnie wyłączone; wstrzymywanie kotła według otwarć wymaga Versatile Thermostat 13.1; nigdy zamiast bypassu, którego wymaga producent kotła |
| 0.5 Własne dane kotła | każdy sygnał, który podaje kocioł, pokazany i oceniony; tylko odczyt i pokazywanie |
| 0.6 Skąd biorą się starty | każdy start i minuta palnika w dobie z przyczyną oraz policzone, ile zaoszczędziłaby ochrona przed częstymi startami; tylko obserwuje |
| Później, w kolejności ustalanej przy planowaniu | reszta układów obiegów (drugi obieg przez kocioł przy innych połączeniach, siłownik trójpunktowy mieszacza i pompa obiegu), temperatura wody, tryb jak termostat, lepsza znajomość kotła, podpowiedzi i uczenie po stronie wody, potem wyprzedzanie dla wolnych grzejników z zapisanych prognoz; więcej urządzeń |

Cele są zamierzeniami, nie zobowiązaniami; każde wydanie zbiera dane dla następnego. Co jest
zrobione, w toku i do zrobienia, pozycja po pozycji: [plan rozwoju][plan].

# Współtworzenie

Wkład jest mile widziany — otwieraj pull requesty do `qas`. Najpierw przeczytaj
[`CONTRIBUTING.md`][contributing]: ta integracja steruje ogrzewaniem domu, więc każda zmiana jest
mała, przetestowana i przejrzana. Jakie automatyczne sprawdzenia działają i kiedy, opisuje jego
część [Checks](CONTRIBUTING.md#checks).

# ☕ Wsparcie

Jeśli Smart Boiler for Versatile Thermostat Ci się przydaje, możesz wesprzeć jego rozwój tutaj:

<a href="https://buymeacoffee.com/shadow23"><img src="https://cdn.buymeacoffee.com/buttons/v2/default-yellow.png" alt="Buy me a coffee" height="50"></a>

# Autorzy

[@Shadow-230](https://github.com/Shadow-230)

# Licencja

[GNU Affero General Public License v3.0][license] (AGPL-3.0-only): każdy może używać wtyczki,
zmieniać ją i udostępniać za darmo, a kto wbuduje ją we własne oprogramowanie albo udostępni
przez sieć, udostępnia swój kod na tej samej licencji.

[vt]: https://github.com/jmcollin78/versatile_thermostat
[qas]: https://github.com/Shadow-230/vtherm-smart-boiler/tree/qas
[plan]: https://github.com/Shadow-230/vtherm-smart-boiler/blob/main/docs/pl/development/plan.md
[contributing]: https://github.com/Shadow-230/vtherm-smart-boiler/blob/main/CONTRIBUTING.md
[license]: https://github.com/Shadow-230/vtherm-smart-boiler/blob/main/LICENSE
[releases]: https://github.com/Shadow-230/vtherm-smart-boiler/releases
[marketplace-link]: https://my.home-assistant.io/redirect/marketplace_repository/?owner=Shadow-230&repository=vtherm-smart-boiler&category=integration
[issues]: https://github.com/Shadow-230/vtherm-smart-boiler/issues
[commits]: https://github.com/Shadow-230/vtherm-smart-boiler/commits/qas
[bmc]: https://buymeacoffee.com/shadow23
[guide]: https://github.com/Shadow-230/vtherm-smart-boiler/blob/main/docs/pl/user-guide/user-guide.md
[guide-prerequisites]: https://github.com/Shadow-230/vtherm-smart-boiler/blob/main/docs/pl/user-guide/user-guide.md#prerequisites
[guide-install]: https://github.com/Shadow-230/vtherm-smart-boiler/blob/main/docs/pl/user-guide/user-guide.md#installation
[guide-start]: https://github.com/Shadow-230/vtherm-smart-boiler/blob/main/docs/pl/user-guide/user-guide.md#quick-start
[guide-how]: https://github.com/Shadow-230/vtherm-smart-boiler/blob/main/docs/pl/user-guide/user-guide.md#how-it-works
[guide-connect]: https://github.com/Shadow-230/vtherm-smart-boiler/blob/main/docs/pl/user-guide/user-guide.md#connecting-the-boiler
[guide-safety]: https://github.com/Shadow-230/vtherm-smart-boiler/blob/main/docs/pl/user-guide/user-guide.md#safety-and-hand-back
[guide-alarms]: https://github.com/Shadow-230/vtherm-smart-boiler/blob/main/docs/pl/user-guide/user-guide.md#alarms-and-repair-issues
[guide-entities]: https://github.com/Shadow-230/vtherm-smart-boiler/blob/main/docs/pl/user-guide/user-guide.md#entities
[guide-updates]: https://github.com/Shadow-230/vtherm-smart-boiler/blob/main/docs/pl/user-guide/user-guide.md#how-often-data-updates
[guide-local]: https://github.com/Shadow-230/vtherm-smart-boiler/blob/main/docs/pl/user-guide/user-guide.md#what-stays-local
[guide-options]: https://github.com/Shadow-230/vtherm-smart-boiler/blob/main/docs/pl/user-guide/user-guide.md#options-and-risks
[guide-automations]: https://github.com/Shadow-230/vtherm-smart-boiler/blob/main/docs/pl/user-guide/user-guide.md#automation-examples
[guide-troubleshooting]: https://github.com/Shadow-230/vtherm-smart-boiler/blob/main/docs/pl/user-guide/user-guide.md#troubleshooting
[guide-limitations]: https://github.com/Shadow-230/vtherm-smart-boiler/blob/main/docs/pl/user-guide/user-guide.md#known-limitations
[guide-removal]: https://github.com/Shadow-230/vtherm-smart-boiler/blob/main/docs/pl/user-guide/user-guide.md#removal
[guide-en]: https://github.com/Shadow-230/vtherm-smart-boiler/blob/main/docs/en/user-guide/user-guide.md
[docs-map]: https://github.com/Shadow-230/vtherm-smart-boiler/blob/main/docs/pl/README.md
[release-shield]: https://img.shields.io/github/v/release/Shadow-230/vtherm-smart-boiler?style=for-the-badge
[commits-shield]: https://img.shields.io/github/commit-activity/m/Shadow-230/vtherm-smart-boiler/qas.svg?style=for-the-badge
[license-shield]: https://img.shields.io/badge/license-AGPL--3.0-blue.svg?style=for-the-badge
[hacs-shield]: https://img.shields.io/badge/HACS-default-orange.svg?style=for-the-badge
[marketplace-badge]: https://my.home-assistant.io/badges/marketplace_repository.svg
[bmc-shield]: https://img.shields.io/badge/buy%20me%20a%20coffee-shadow23-ffdd00.svg?style=for-the-badge&logo=buymeacoffee&logoColor=black
