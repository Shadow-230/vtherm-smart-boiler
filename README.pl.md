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

To **nie** jest regulator pomieszczeń (pomieszczenia zostają przy VT i jego algorytmach) i nie steruje
pompami ciepła. Zawory pomieszczeń też należą do VT; tylko po włączeniu osobnej opcji wtyczka trzyma
ostatnie z nich otwarte do zatrzymania pompy kotła. Sama nie wysyła żadnych danych poza twój Home Assistant;
tylko asystent AI, którego tam ustawisz, może czytać dane kotła i wysyła to, co przeczyta, do
wybranego przez ciebie dostawcy AI.

**Strona Smart Boiler.** Stan i to, czy sterowanie jest włączone, kafelki oraz instalacja narysowana
z Twoich ustawień: kocioł, zasobnik i każdy obieg, woda podgrzana tam, gdzie bierze ciepło pokój,
który widzi wtyczka, i płynąca, gdy palnik pali na ogrzewanie lub ciepłą wodę, albo tam, gdzie mówi
o tym sygnał pompy.

![Strona Smart Boiler: stan, kafelki i instalacja narysowana z ustawień](docs/images/overview-pl.png)

# Funkcje

**Sterowanie kotłem** (domyślnie wyłączone)

- **Woda według pogody:** temperatura wody idzie za krzywą grzewczą, w granicach, które ustawisz.
- **Grzanie, gdy wołają pokoje:** decyduje kocioł centralny VT, a krótka przerwa w wołaniu nie musi
  gasić palnika. Ochrona przed mrozem zostaje przy VT.
- **Odcięcie zewnętrzne** (domyślnie włączone, gdy włączysz sterowanie): powyżej 20 °C na zewnątrz
  centralne ogrzewanie stoi, cokolwiek woła VT, a ciepła woda grzeje się dalej. Bez odczytu
  temperatury zewnętrznej nigdy nie wstrzymuje.
- **Start dopiero przy otwartych zaworach** (wymaga Versatile Thermostat 14): do wyboru sam alarm
  (domyślnie) albo także blokada, przy której kocioł rusza dopiero, gdy zawory pokoi są razem dość
  otwarte; zawór, którego nie da się odczytać, liczy się wtedy jako zamknięty. Małe pokoje możesz
  oznaczyć, żeby kocioł nie grzał dla nich samych. Pokój blisko zamarzania może zdjąć te limity;
  wybierasz, które pokoje.
- **Najkrótsza przerwa po grzaniu** (domyślnie wyłączona, wymaga Versatile Thermostat 14): po
  zatrzymaniu grzania nic nie rusza przez ustawiony czas.
- **Trzymaj ostatnie zawory otwarte do zatrzymania pompy** (domyślnie wyłączone, wymaga Versatile
  Thermostat 14): po grzaniu pompa nie tłoczy na zamknięte zawory, a potem wtyczka je zamyka. Tylko dla
  zaworów, które VT reguluje w procentach, i nigdy zamiast obejścia, którego wymaga producent kotła.
- **Czujnik „Nie daje ciepła”:** mówi algorytmom pokoi, na przykład SmartPI, że kocioł nie daje
  ciepła. Liczenie także własnych postojów kotła jest domyślnie wyłączone.
- **Dlaczego nie ma ciepła:** czujniki mówią, czy kocioł jest wzywany do grzania, czy ciepło jest
  wstrzymane i czy go brakuje, a każdy podaje powód stałym kodem, który odczyta dowolna automatyzacja
  i wtyczka.

**Obiegi, do czterech**

- **Grzejniki i podłogówka razem:** każdy obieg może mieć własną wodę, a kocioł daje taką, jakiej
  potrzebuje najcieplejszy z wołających obiegów.
- **Zawór mieszający:** wtyczka go prowadzi i zamyka, gdy woda za nim jest za gorąca albo zniknie
  jej czujnik. Podłoga nadal wymaga własnego ogranicznika bezpieczeństwa.
- **Drugi obieg, który miesza sam kocioł:** przez ESPHome albo EMS-ESP (przez EMS-ESP jeszcze
  niepotwierdzone na prawdziwym module).

**Bezpieczeństwo**

- **Bezpieczne oddanie kotła:** po każdym końcu sterowania, także po błędzie albo utracie łączności
  z kotłem, wtyczka oddaje kocioł i ponawia to aż do potwierdzenia. Co kocioł robi potem, zależy od
  [jego połączenia][guide-connect].
- **Sprawdzanie poleceń:** wtyczka porównuje je z tym, co pokazuje kocioł albo jego bramka.
- **Bez walki o kocioł:** gdy steruje nim coś innego, wtyczka ustępuje i mówi ci o tym.
- **Ochrona pamięci kotła:** wtyczka nie zapisuje niczego, co kocioł zachowałby w niej na stałe.
- **Utrata czujnika zewnętrznego:** kocioł grzeje dalej według wartości zastępczej, a ty dostajesz
  ostrzeżenie.

**Obserwacja i diagnoza** (działa bez sterowania)

- **Diagnoza kotła:** po tygodniu danych i 20 pełnych paleniach na ogrzewanie mówi, czy warto się
  kotłowi przyjrzeć i dlaczego.
- **Palnik:** starty i ich przyczyny, długość palenia, kondensacja.
- **Alarmy, które mówią, co zrobić:** ciśnienie wody, spaliny, zapłon, częste starty, mały przepływ
  — na ile kocioł podaje te sygnały.
- **Twój dom:** straty ciepła i próg grzania, zmierzone najwcześniej po 3 tygodniach grzania.
- **Zużycie gazu** (domyślnie wyłączone): względem pogody, ze sterowaniem i bez niego.

**Ciepła woda**

- **Podgląd:** temperatura, zadana i ostatnie grzania.
- **Grzej wodę teraz:** przycisk wysyła prośbę, a wykonuje ją twoja automatyzacja.

**Ekrany i asystent**

- **Strona Smart Boiler:** instalacja narysowana z twoich ustawień, krzywa grzewcza, wykresy od
  ostatniej doby do kilku tygodni wstecz i dziennik tego, co wtyczka zdecydowała i dlaczego. Do tego
  pięć kart na własny panel.
- **VTherm Dashboard:** jeśli go masz, wtyczka pokazuje się w nim sama.
- **Asystent AI (MCP):** dziewięć narzędzi tylko do odczytu, dostępnych, gdy któraś encja wtyczki
  jest udostępniona asystentom głosowym. To, co odpowiedzą, trafia do wybranego przez ciebie
  dostawcy AI.

**Połączenia:** OpenTherm Gateway, ESPHome OpenTherm, EMS-ESP, przekaźnik (tylko włącz i wyłącz)
albo inna encja do zapisu.

Każda opcja ma ostrożną wartość domyślną i opis, który mówi, co robi i czym ryzykuje. Każda funkcja
w całości: [przewodnik użytkownika][guide].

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

| Część | Stan |
|---|---|
| Monitor (tylko odczyt) | wydany |
| Sterowanie kotłem | wydane; wyłączone, dopóki go nie włączysz |
| Testy | każda zmiana kodu przechodzi automatyczne testy z symulowanym kotłem; wydania są też sprawdzane na testowych instancjach Home Assistant |
| Z prawdziwym kotłem | instalacja autora od 2026-12-08, przez OTGW po MQTT |

Każde wydanie, z tym, co zmienia: [strona wydań][releases] i
[CHANGELOG.md](CHANGELOG.md).

# Plan rozwoju

| Wydanie | Zawartość |
|---|---|
| 0.4 Dość przepływu wody | zawór trzymany otwarty, aż pompa stanie; domyślnie wyłączone; wymaga Versatile Thermostat 14; nigdy zamiast bypassu, którego wymaga producent kotła |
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
