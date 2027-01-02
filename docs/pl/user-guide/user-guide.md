[English version](../../en/user-guide/user-guide.md)

# Smart Boiler for Versatile Thermostat — przewodnik użytkownika

Status: aktualny.

> **Sterowanie jest wyłączone, dopóki go nie włączysz.** Sterowanie wtyczki jest testowane z symulowanym kotłem
> i prowadzi kocioł autora. Sterowanie pozostaje
> wyłączone, dopóki go nie włączysz. Na początku włączaj je tam, gdzie możesz obserwować
> ogrzewanie, i zgłaszaj, co widzisz.

Smart Boiler for Versatile Thermostat to wtyczka (nie jest częścią VT ani dziełem jego autorów) do
Versatile Thermostat (VT), integracji Home Assistant, która steruje pomieszczeniami w domu. VT
decyduje, ile ciepła potrzebuje każde pomieszczenie. Ta wtyczka obserwuje kocioł centralnego
ogrzewania (gazowy, olejowy, elektryczny lub na inne paliwo; nie pompę ciepła), a gdy włączysz
sterowanie, decyduje, kiedy kocioł grzeje i jak ciepła jest jego woda. Nie steruje pomieszczeniami
ani ich zaworami, z jednym wyjątkiem, który włącza się osobno: może trzymać ostatnie zawory otwarte
do zatrzymania pompy kotła, a potem je zamyka
([4.3](#trzymaj-ostatnie-zawory-otwarte-do-zatrzymania-pompy)). Może też prowadzić zawór
mieszający obiegu grzewczego, np. podłogówki ([4.10](#410-obiegi-i-strefy)).

Ten przewodnik to pełna instrukcja użytkowania wtyczki. Specyfikacja, ze wszystkimi zasadami
i decyzjami, to [`docs/pl/specification/scope.md`](../specification/scope.md): jest źródłem
odniesienia dla twórców. Gdy oba teksty się różnią, rozstrzygają teksty w formularzach samej
integracji. Budowę wtyczki opisuje [dokumentacja techniczna](../technical/technical.md).

## Spis treści

1. [Wymagania](#1-wymagania)
2. [Instalacja](#2-instalacja)
3. [Szybki start](#3-szybki-start)
4. [Jak to działa](#4-jak-to-działa)
5. [Podłączenie kotła](#5-podłączenie-kotła)
6. [Bezpieczeństwo i oddanie sterowania](#6-bezpieczeństwo-i-oddanie-sterowania)
7. [Alarmy i zgłoszenia w Naprawach](#7-alarmy-i-zgłoszenia-w-naprawach)
8. [Diagram stanów sterowania](#8-diagram-stanów-sterowania)
9. [Encje](#9-encje)
10. [Jak często odświeżają się dane](#10-jak-często-odświeżają-się-dane)
11. [Co zostaje lokalnie](#11-co-zostaje-lokalnie)
12. [Opcje i ryzyko](#12-opcje-i-ryzyko)
13. [Przykłady automatyzacji](#13-przykłady-automatyzacji)
14. [Rozwiązywanie problemów](#14-rozwiązywanie-problemów)
15. [Znane ograniczenia](#15-znane-ograniczenia)
16. [Usuwanie](#16-usuwanie)

<a id="prerequisites"></a>

## 1. Wymagania

- **Home Assistant 2026.11.0 lub nowszy** — wymaga go najnowszy Versatile Thermostat (13.0.2), a
  wtyczka jest na nim testowana.
- **Versatile Thermostat 10.6.5 lub nowszy**, z termostatami (wtyczka nazywa je strefami albo
  pokojami) ustawionymi dla pomieszczeń ogrzewanych przez ten kocioł i z zaznaczonym w każdym
  **Używane przez kocioł centralny**: pokoje wtyczki to termostaty, które liczy kocioł centralny
  VT. Ze starszym VT wtyczka nie steruje
  kotłem i prosi o aktualizację VT. VT 10.6.5 przedstawia się w Home Assistancie jako 10.6.4, co
  wtyczka przyjmuje. Sam VT 10.6.5 wymaga `vtherm_api` 0.9.0.
- Biblioteka `vtherm_api` w wersji 0.9.0 lub nowszej. Home Assistant instaluje ją razem z VT i
  wtyczką.
- **Versatile Thermostat 14 lub nowszy** dla trzech opcji: **Start dopiero przy otwartych
  zaworach**, **Najkrótsza przerwa po grzaniu** i **Trzymaj ostatnie zawory otwarte do zatrzymania
  pompy** ([4.3](#start-dopiero-przy-otwartych-zaworach)). Przy starszym VT nie są oferowane.
  Powstały, gdy VT 14 był jeszcze wersją wstępną (14.0.0-beta1), i nie są sprawdzone w prawdziwym
  domu. Reszta wtyczki nie potrzebuje więcej niż wersji podanej wyżej.
- **Kocioł, który Home Assistant potrafi odczytać**, przez dowolną integrację pokazującą jego
  sygnały jako encje: na przykład OpenTherm Gateway (OTGW), EMS-ESP albo sterownik OpenTherm na
  ESPHome. Kocioł, który ma tylko zaciski termostatu pokojowego wł./wył., można monitorować i
  przełączać przekaźnikiem.
- **Wskazane sygnały.** Dla każdego sygnału wybierasz encję, która go dostarcza; do
  monitorowania żaden nie jest wymagany. Płomień i temperatura zasilania włączają metryki
  palnika i łączność z kotłem, a sterowanie temperaturą wody wymaga obu. Każdy inny sygnał
  (temperatura powrotu, ciśnienie wody, modulacja, temperatura zewnętrzna, gazomierz i inne)
  włącza kolejne funkcje monitora.
- **Do sterowania:** sposób zapisu do kotła i sposób jego oddania (zobacz
  [Podłączenie kotła](#5-podłączenie-kotła)) oraz kocioł centralny VT ustawiony tak, by
  przełączał pomocnika, za którym idzie wtyczka (zobacz
  [Kiedy grzanie się włącza i wyłącza](#43-kiedy-grzanie-się-włącza-i-wyłącza)).

SmartPI i Auto-TPI z VT (samouczący się algorytm VT, sterujący proporcjonalnie do czasu) są
opcjonalne; wtyczka działa z każdym algorytmem stref VT. Własny panel VT, VTherm Dashboard, też
jest opcjonalny: tam, gdzie jest zainstalowany, wtyczka pokazuje się także w nim
([4.12](#412-strona-smart-boiler-i-karty)).

**Co pokazują termostaty VT.** Nic od wtyczki; tylko w VTherm Dashboard przegląd każdego
termostatu dostaje widżet wtyczki **Ten pokój i kocioł**, który tylko pokazuje
([4.12](#412-strona-smart-boiler-i-karty)). Żeby algorytm strefy nie uczył się, gdy kocioł
nie daje ciepła, wtyczka ma jeden czujnik, **Nie daje ciepła** (zobacz
[Obok algorytmów stref VT](#411-obok-algorytmów-stref-vt)).

<a id="installation"></a>

## 2. Instalacja

Zainstaluj najnowsze wydanie. Wymaga Home Assistanta 2026.11.0 lub nowszego (zob.
[Wymagania](#1-wymagania)). Co zmienia każde wydanie i co zrobić po aktualizacji, jest w jego opisie
na [stronie wydań](https://github.com/Shadow-230/vtherm-smart-boiler/releases).
Home Assistant proponuje wydanie tak, jak jest; bety i kandydatów do wydania następnej
wersji, jeśli będą, dopiero gdy włączysz wydania wstępne dla tego repozytorium. Wybierz wydanie, nie gałąź `main`:
gałąź zgłasza wersję 0.0.0 (HACS instaluje wtedy jej własne pliki; Marketplace odrzuca taki
wybór).

Nazwy menu i przycisków podano po angielsku, jak w dokumentacji Home Assistanta; w polskim
interfejsie mogą brzmieć inaczej.

**Home Assistant 2026.11 i nowszy (Marketplace)**

1. Settings → **Marketplace**, potem znajdź wtyczkę na jeden z dwóch sposobów:
   - **Wyszukanie**: wpisz w wyszukiwarkę `Smart Boiler`. Konto GitHub nie jest potrzebne.
   - **Z linku**: wybierz **Add from link** (w prawym górnym rogu), wpisz
     `Shadow-230/vtherm-smart-boiler` i wybierz **Add**. Repozytorium dodane z linku wymaga
     połączenia z GitHubem; Home Assistant poprosi o nie za pierwszym razem.
2. Otwórz **Smart Boiler for Versatile Thermostat** i zainstaluj: proponuje najnowsze wydanie.
3. Uruchom ponownie Home Assistant.

Na Home Assistancie starszym niż 2026.11 najpierw zaktualizuj Home Assistant: obecne wydanie się
tam nie zainstaluje.

Home Assistant proponuje potem każde nowe wydanie jako aktualizację. Z włączonym przełącznikiem
wydań wstępnych tego repozytorium (Settings → Devices & services → **Marketplace** albo **HACS** →
urządzenie tego repozytorium; encja jest na początku wyłączona) proponuje też bety i kandydatów do
wydania następnej wersji — do testów.

**Aktualizacja:** co zrobić po aktualizacji, jeśli coś trzeba, jest w opisie każdego wydania.

**Po instalacji uruchom Home Assistant ponownie**, nawet gdy o to nie prosi: VT znajduje wtyczkę
dopiero, gdy uruchamia swoje termostaty.

**Instalacja ręczna:** pobierz `vtherm_smart_boiler.zip` z najnowszego wydania na
[stronie wydań](https://github.com/Shadow-230/vtherm-smart-boiler/releases) i rozpakuj go do nowego
folderu `custom_components/vtherm_smart_boiler/` w konfiguracji Home Assistant, a potem uruchom
ponownie Home Assistant. Aktualizacje są wtedy po twojej stronie.

Może istnieć tylko jeden wpis integracji: obsługuje jeden kocioł.

<a id="quick-start"></a>

## 3. Szybki start

1. **Przygotuj VT.** Ustaw termostaty VT dla pomieszczeń i zaznacz **Używane przez kocioł
   centralny** w każdym termostacie, którego pokój grzeje ten kocioł: to są pokoje wtyczki, i
   tylko je liczy kocioł centralny VT. We wtyczce nie ma listy pokoi do prowadzenia. Do
   sterowania utwórz pomocnika wł./wył. (Ustawienia → Urządzenia i usługi → Pomocnicy →
   Przełącznik) i ustaw kocioł centralny VT w konfiguracji centralnej VT: jego progi i
   opóźnienie włączenia oraz oba polecenia na pomocniku
   (`input_boolean.twoj_pomocnik/input_boolean.turn_on` i `…/input_boolean.turn_off`). Ustaw co
   najmniej jeden próg powyżej 0 (który pasuje do twoich zaworów:
   [4.3](#43-kiedy-grzanie-się-włącza-i-wyłącza)): oba mają domyślnie 0, a próg 0 jest wyłączony,
   więc VT nigdy nie przełączyłby pomocnika. Nigdy nie kieruj poleceń VT na sam
   kocioł: dwa sterowniki nigdy nie mogą sterować tym samym kotłem. Monitorowanie działa i bez
   tego; sterowanie na to czeka.
2. **Utwórz wpis.** Ustawienia → Urządzenia i usługi → Dodaj integrację → **Smart Boiler for
   Versatile Thermostat**. Pierwsze ekrany pytają, jak kocioł jest podłączony i jaki to kocioł
   (źródło ciepła, rodzaj, a dla kotła spalającego paliwo także technologia), potem o tryb
   sterowania — pełne sterowanie, wł./wył. albo samo monitorowanie — a na koniec o nazwę,
   poziom szczegółowości i to, czy strona Smart Boiler jest w menu bocznym (domyślnie tak). Nic
   innego nie jest wybierane za ciebie i nic się nie włącza.
3. **Przejdź przez menu.** Każda pozycja to jeden ekran; po zatwierdzeniu wracasz do menu.
   Pozycje, które nie mają zastosowania, nie są pokazane.
   - **Połączenie i typ kotła** — jak Home Assistant łączy się z kotłem, źródło ciepła, typ
     kotła i jego technologia ([12.2](#122-połączenie-i-typ-kotła)).
   - **Interfejs kotła** — tylko tam, gdzie twoje połączenie go potrzebuje: tematy MQTT, bramka,
     sposób jej podłączenia, wskaźnik restartu.
   - **Ogrzewanie**, **Ciepła woda**, **Usterki i bezpieczeństwo**, **Gaz i moc**, **Termostat
     przewodowy** — sygnały i dane kotła, jeden zestaw funkcji na ekran. Wybierz encję dla
     każdego sygnału, który masz, a resztę zostaw pustą. Sterowanie temperaturą wody potrzebuje
     co najmniej płomienia i zasilania, a także nastawy c.o. odebranej przez kocioł; sterowanie
     przekaźnikiem nie potrzebuje żadnego z tych sygnałów.
   - **Obieg: <nazwa>** — jedna pozycja na obieg grzewczy (do czterech na poziomie
     zaawansowanym): jego typ, jego pokoje, które z nich mają podłogówkę albo konwektory, jego
     najwyższa temperatura wody. **Dodaj obieg**, pod nimi na poziomie zaawansowanym, dodaje
     kolejny.
   - **Pozycje sterowania** — przy pełnym sterowaniu albo wł./wył.: urządzenie sterujące, tryb
     sterowania, pokoje i limity (dopiero gdy limit otwartych zaworów wstrzymuje grzanie),
     temperatura wody z kotła, połączenie z VT
     oraz to, co się dzieje, gdy kocioł nie słucha ([4.2](#42-sterowanie-włączasz-sam)). Samą krzywą grzewczą ustawiasz na
     stronie Smart Boiler ([4.4](#44-temperatura-wody)).

   **Utwórz** pojawia się, gdy interfejs kotła i ekrany kotła są zatwierdzone. Obiegi i pozycje
   sterowania mogą poczekać na opcje integracji: przypomina o nich naprawa „Konfiguracja Smart
   Boiler nie jest dokończona”. **Konfiguracja niekompletna** otwiera następny ekran do
   zatwierdzenia albo ten z problemem. Zamknięcie okna porzuca konfigurację. Co dokładnie robi i
   czym ryzykuje każde pole: [Opcje i ryzyko](#12-opcje-i-ryzyko).
4. **Przeładuj raz VT.** VT przekazuje wtyczce swoje termostaty tylko wtedy, gdy je uruchamia.
   Jeśli VT już działa, po **Utwórz** uruchom raz ponownie Home Assistant albo przeładuj wpisy
   Versatile Thermostat w Ustawienia → Urządzenia oraz usługi. Okno po **Utwórz** mówi o tym, a
   zgłoszenie „Przeładuj raz Versatile Thermostat” przypomina; znika samo, gdy VT przekaże
   pierwszy termostat. Do tego czasu wtyczka nie zna żadnego pokoju.
5. **Przeczytaj diagnozę kotła.** Gdy zbierze 7 dni danych i 20 pełnych cykli palnika na ogrzewanie,
   czujnik **Diagnoza** mówi, jak pracuje kocioł: w porządku, warto się przyjrzeć albo jeszcze za
   mało danych ([4.1](#41-monitorowanie-i-diagnoza-kotła)). Nie mówi nic o sterowaniu: możesz je
   włączyć, kiedy chcesz.
6. **Włącz sterowanie** w opcjach integracji: **Tryb sterowania**, zaznacz **Sterowanie
   włączone**, potem **Zapisz i zakończ** — od pierwszego dnia albo później. Opcje otwiera tylko
   administrator. Jeśli czegoś brakuje, okno mówi czego, nic się nie zmienia, a monitor dalej
   działa. Odznacz, żeby wyłączyć sterowanie: kocioł zostaje od razu oddany. Dopóki go nie
   włączysz, wtyczka nic nie zapisuje do kotła. Automatyzacja przełącza sterowanie akcją
   `vtherm_smart_boiler.set_control` (`enabled`: włączone albo wyłączone), z tymi samymi
   sprawdzeniami; wywołana przez osobę — z pulpitu, uruchomionego przez nią skryptu, narzędzi
   deweloperskich — jest odrzucana. Automatyzacja uruchomiona ręcznie („Uruchom”) też nie niesie
   osoby, więc każdy, kto może ją uruchomić, przełącza nią sterowanie: dawaj taką automatyzację
   tylko tym, którzy mogą przełączać sterowanie. Encja **Sterowanie** na
   urządzeniu integracji pokazuje, czy sterowanie jest włączone; niczego nie przełącza. W instalacji
   zrobionej przed tą wersją zachowuje stare id (`binary_sensor.<urządzenie>_control_experimental`)
   pod nową nazwą. Nowa instalacja dostaje `binary_sensor.<urządzenie>_control`.

**Późniejsze zmiany ustawień.** Opcje integracji otwierają to samo menu, z **Ogólne** (poziom
szczegółowości i strona Smart Boiler w menu bocznym) na początku i **Zapisz i zakończ** na końcu. Nic
nie jest zapisywane, dopóki tego nie wybierzesz: sprawdza wszystko, zapisuje i raz przeładowuje
integrację — gdy sterowanie trzyma kocioł, oddaje go i przejmuje ponownie. Wyjątek: gdy sterowanie grzeje przez nastawę, która sama wygasa
w ciągu minuty (bramka OpenTherm, EMS-ESP albo encja zadeklarowana jako wygasająca po minucie),
a zapisane ustawienia zostawiają sterowanie włączone, na tej samej ścieżce zapisu i tym samym
połączeniu, nic nie jest oddawane, a nowe uruchomienie przejmuje sterowanie w czasie wygasania
([5.2](#52-co-oznacza-oddanie-sterowania)). Sama zmiana poziomu
albo strony w menu bocznym niczego nie przeładowuje. Każdy ekran zaczyna się od tego, co wtyczka
widzi teraz. Menu wymienia zmienione ekrany; zamknięcie okna je porzuca. Problem znaleziony przy
zapisie otwiera swój ekran z powodem. Zmiana, która zatrzymałaby sterowanie, najpierw pyta. Jeśli
ustawienia zmieniły się, gdy okno było otwarte — zapis na stronie Smart Boiler, naprawa, inne okno
ustawień albo nowy identyfikator encji, za którym wtyczka poszła — zapis się zatrzymuje i niczego
nie zapisuje, więc nigdy nie cofa tej zmiany: zamknij okno i otwórz ustawienia ponownie. Tylko
odznaczone tam **Sterowanie włączone** i tak wyłącza sterowanie, bo wyłączenie nigdy nie jest
odrzucane; zaznaczone niczego nie przełącza. Zapis na stronie Smart Boiler, który trafi na taką zmianę,
mówi o tym i niczego nie zapisuje: zapisz jeszcze raz.

<a id="how-it-works"></a>

## 4. Jak to działa

Szczegóły każdej zasady są w specyfikacji:
[`docs/pl/specification/scope.md`, §7](../specification/scope.md#7-funkcje-według-etapów) i
[§10](../specification/scope.md#10-ocena-obok-sterowania).

### 4.1 Monitorowanie i diagnoza kotła

Po dodaniu integracji wtyczka tylko obserwuje kocioł. Niczego nie zapisuje, a kocioł pracuje jak
dotąd — pod kotłem centralnym Versatile Thermostat, termostatem ściennym albo własną automatyką —
dopóki nie włączysz sterowania, co możesz zrobić od pierwszego dnia. Rejestruje na przykład:

- cykle pracy palnika i ich długość oraz to, jak często kocioł startuje;
- przez jaką część czasu kocioł kondensuje (jeśli wskażesz potrzebne do tego sygnały);
- pobory ciepłej wody oraz, przy włączonym **Szacowaniu zużycia gazu**, zużycie gazu na
  stopniodzień (mierzone gazomierzem, który wskażesz, w przeciwnym razie szacowane);
- problemy z sygnałami, które czyta.

Diagnoza potrzebuje **7 dni danych** (co najmniej 90 % z nich ze znanymi danymi) i **20 pełnych
cykli palnika na ogrzewanie**, a potem obejmuje ostatnie 28 dni z danymi. Liczą się dni
kalendarzowe od dnia utworzenia wpisu. Te wartości, jak pozostałe oceny monitora, są we wtyczce,
bez pól. Pozostałe oceny to krótkie palenie, powrót dla kondensacji (z paliwa: 55 °C dla gazu
ziemnego, 51 °C dla LPG, 47 °C dla oleju; 55 °C, gdy paliwo nie jest podane), częste starty i
niestabilny zapłon. Twoje są tylko granice spalin, bo zależą od kotła. Źródło każdej wartości jest
w tabeli wartości stałych w specyfikacji.

Dwa fakty o Twoim kotle, oba opcjonalne, na poziomie zaawansowanym w kroku **Usterki i bezpieczeństwo**, sprawiają,
że dwie z tych ocen idą za nim. Jego **czas blokady taktowania** — ile czeka po paleniu na
ogrzewanie, zanim może znów wystartować, ustawiany w menu instalatora: z nim alarm częstych
startów pojawia się powyżej 60 ÷ (ten czas + 2 min) startów na godzinę, nigdy powyżej 12. Z nim
też zatrzymanie wymaga postoju dłuższego niż ten czas
([Od ostatniego zatrzymania kotła](#9-encje)). Jego **próby zapłonu przed blokadą**, z
instrukcji, o które pytamy, gdy wskażesz jeden z jego liczników zapłonu: z nimi liczniki dają
alarm przy tylu wzrostach w ciągu doby. Jeśli kocioł
skraca czas blokady taktowania przy cieplejszej wodzie, wpisz najkrótszy.

**Skąd bierze się przeszłość.** Sygnały kotła są odczytywane z rejestratora Home Assistant:
ostatnie 8 dni i starsze dni tak daleko, jak sięga rejestrator, do roku wstecz. Liczba jest
zapisywana dopiero, gdy zmieni się o więcej niż mały próg (0,1 °C, 0,02 bar, 1 punkt), więc drobne
drgania bramki nie zapełniają pamięci. Dzień już podsumowany nie jest czytany ponownie, poza
ostatnimi czterema tygodniami po zmianie ustawień.

Wtyczka trzyma też własną kopię tych 8 dni. Po ponownym uruchomieniu albo zapisie ustawień, który
ją przeładowuje, czyta kopię, a potem tylko to, co rejestrator dostał od tego czasu — sekundy albo
minuty, a nie 8 dni. Kopia jest zapisywana co godzinę i przy zatrzymaniu Home Assistant.

Gdy coś w niej budzi wątpliwość — pierwszy start, inne encje, inna jednostka, nowa wersja wtyczki,
przestój dłuższy niż 8 dni — wtyczka czyta 8 dni z rejestratora jak dawniej. Robi to dopiero, gdy
Home Assistant już wystartował: najpierw ostatnią dobę, potem resztę małymi krokami. Do tego czasu
wartości, które potrzebują starszych dni, są nieznane.

To, czy kocioł był wezwany do grzania — co odróżnia palenie na grzanie od poboru ciepłej wody —
pochodzi z pomocnika przełączanego przez kocioł centralny VT: włączony oznacza, że VT wezwał
ciepło. Liczy się też jego historia w rejestratorze, więc działa to także dla dni sprzed instalacji
wtyczki.

Szczegóły pokoi — temperatury, nastawy, które pokoje wzywają ciepła, otwarcia
zaworów — są własne wtyczki: zapisuje je przy każdym odczycie pokoi i trzyma ostatnie 8 dni we
własnym magazynie. Nie odczytuje ich z termostatów VT w rejestratorze, więc analizy, które
potrzebują szczegółów pokoi, zaczynają się od instalacji. Bez pomocnika (samo monitorowanie) także
to, czy kocioł był wezwany, pochodzi z pokoi zapisanych przez wtyczkę. Obieg sterowany inną
automatyką, który prosi o ciepło przez wybraną dla niego encję, też liczy się jako wezwanie,
cokolwiek pokazuje pomocnik.

Potem czujnik **Diagnoza** mówi, jak pracuje kocioł, z jego własnych liczb:

| Diagnoza | Znaczenie |
|---|---|
| W porządku | zmierzono dość i nie znaleziono problemu |
| Warto się przyjrzeć | znaleziono problem: częste starty, dużo paliwa traconego na starty, mało kondensacji albo łagodne dni, w które kocioł grzeje krótkimi paleniami lub okazuje się za duży |
| Jeszcze za mało danych | zmierzono za mało albo udało się zrobić za mało sprawdzeń |

To ekran diagnostyczny: nie mówi nic o włączaniu sterowania, a sterowanie go nie czyta. Obejmuje
każdy dzień z danymi, ze sterowaniem i bez, więc pokazuje kocioł taki, jaki pracuje teraz, i mówi,
ile z tych dni było pod sterowaniem. Liczą się tylko palenia na ogrzewanie; palenia na ciepłą
wodę są pomijane. Bez sygnału ciepłej wody albo ogrzewania to, które palenia grzały ciepłą wodę,
jest zgadywane, i ekran o tym mówi. Karta **Stan i alarmy** na stronie Smart Boiler opisuje każdy powód
prostymi słowami, z jego liczbami.

Diagnoza z mniej niż **21 dni z ogrzewaniem** jest pokazywana jako **wstępna**: w rządowej
próbie mierników strat ciepła tydzień danych rozrzucał się o około ±33 %, trzy tygodnie o około
15 % (TEST, 2022).

Miesiąc zimą i miesiąc wiosną dają kotłowi różne starty i kondensację. Dlatego diagnoza dzieli
temperaturę zewnętrzną na pasma co 5 °C i waży każde godzinami, jakie ma w nim cały sezon
grzewczy, tak jak robią to badania terenowe (Landry i inni 2016). Bierze przeciętny sezon
europejski (Ecodesign, 4 910 godzin od −10 do +15 °C), dopóki wtyczka nie zachowa pełnego roku
dni, potem własny rok tego domu. Dni zimniejsze lub cieplejsze liczą się jak najzimniejsze lub
najcieplejsze pasmo sezonu. Pasma, w których jeszcze nie było grzania, są pomijane, a diagnoza
mówi, jakiej części sezonu **jeszcze nie widziała**. Pozostaje wstępna, dopóki nie zobaczy 60 % —
to wybór wtyczki, bo żadna publikacja tego nie podaje.

**Która metoda i z jakich dni.** Ważenie potrzebuje godzin grzania każdego dnia w pasmach
temperatury zewnętrznej. Dni odczytane z historii Home Assistanta, sprzed czasu, gdy wtyczka je
zachowywała, ich nie mają. Dopóki taki dzień jest w oknie diagnozy, starty, paliwo tracone na
startach i kondensacja to zwykłe liczby z okna, bez ważenia. Diagnoza mówi, która metoda działa,
więc widać, czemu liczba się zmienia w dniu, gdy ostatni taki dzień wypada z okna.

Obok startów diagnoza pokazuje też ostatnie 24 godziny. **Wstępna** mówi dlaczego: mniej niż 21
dni z grzaniem, dni bez godzin w pasmach albo mniej niż 60 % sezonu widziane.

Każda liczba podaje dni, które obejmuje. Starty, krótkie palenia, paliwo tracone na startach i
kondensacja obejmują okno diagnozy. Średni powrót obejmuje dni, które go zachowały. Starty według
wyzwalacza obejmują dni, które zachowały ten podział. Przerwy obejmują ostatnie 8 dni. Nagłówek
pokazuje dzień, od którego trwa monitorowanie, a gdy starsze dni odczytano z historii, także ich
liczbę.

Co znaczy każde sprawdzenie i wartości budynku (źródła są tutaj; ekran ich nie pokazuje):

- **Starty.** „Mało” to do 1,5 startu na godzinę z grzaniem, „częste” to ponad 3; pomiędzy to
  informacja. Amerykańska norma badań kotłów liczy około 1,3–1,4 startu na godzinę w sezonie i
  najwyżej 2 (ASHRAE 103); w brytyjskich domach mediana to około 4 (Bennett i inni 2019).
- **Paliwo tracone na startach.** Każdy start traci paliwo na przedmuch i rozpalenie palnika:
  około 3,2 sekundy pełnej mocy wejściowej kotła, według modelu z badania terenowego
  (EST/GASTEC 2009). Diagnoza sumuje to po startach i spalonym paliwie i od **1 %** nazywa to
  problemem — mniej więcej tyle oszczędza lepsza regulacja. Tak ocenia się krótkie palenia: dużo
  krótkich paleń, które tracą mało paliwa, jest w porządku.
  - Przy pełnej mocy 1 % to średnie palenie około 5 minut.
  - Gdy wtyczka zna modulację oraz najniższą i najwyższą moc kotła, liczy, jak mocno palił
    palnik: przy jednej trzeciej mocy 15-minutowe palenie kosztuje tyle co 5-minutowe przy
    pełnej. Bez nich liczy jak przy pełnej mocy, co daje niższą liczbę.
  - Obok paliwa traconego na startach udziały paleń krótszych niż 10 minut i niż 3 minuty; te
    poniżej 3 minut tracą najwięcej (1,5 % każde i więcej).
- **Obciążenie poniżej najniższej mocy kotła.** Gdy dom potrzebuje mniej niż najniższa moc
  kotła, kocioł musi się włączać i wyłączać: grzeje z przerwami.
  - **Co to mierzy.**
    - Dzieje się tak powyżej temperatury zewnętrznej, przy której straty ciepła domu równają
      się najniższej mocy kotła; ekran podaje tę temperaturę, część czasu grzania powyżej
      niej i to, ile średnio trwa palenie.
    - Diagnoza ocenia to ze wszystkich dni, które wtyczka zachowała, z całego dotychczasowego
      sezonu, nie tylko z ostatnich czterech tygodni: jeden miesiąc może różnić się od sezonu
      dwukrotnie; i waży ten czas w pasmach, jak resztę.
    - Ekran podaje, z ilu dni jest ta część, i z ilu dni jest średnie palenie.
    - Czas grzania jest zapisany co cały stopień.
    - Gdy ta temperatura albo próg grzania wypada w środku stopnia, po każdej stronie liczy się
      tylko ta część stopnia, która po niej leży. Palenie, które trwa przez północ, liczy
      się w następnym dniu za swoją część w nim (w dniach podsumowanych po aktualizacji).
  - **Kiedy to problem.**
    - Od 30 % czasu grzania to **informacja**: w porządku, dopóki palenia są długie.
    - **Problemem** staje się tylko w dwóch przypadkach:
      - gdy najniższa moc kotła to połowa obciążenia projektowego domu lub więcej (kocioł za duży
        na łagodne dni: Bennett i Elwell 2020);
      - albo gdy kocioł też często startuje lub traci 1 % na startach (HEM-VAL-05).
  - **Powody.**
    - Ekran mówi **łagodne dni** tylko wtedy, gdy pokazują to przerwy z ostatnich dni (niżej):
      większość z nich to kocioł gasnący przy wezwaniu powyżej tej temperatury, gdy
      pomieszczenia mają swoją nastawę.
    - W przeciwnym razie ekran podaje, co przeważa:
      - **sterowanie w pomieszczeniach** — odpoczynki i krótkie przerwy wezwania, więc nie łagodne
        dni;
      - **wodę za ciepłą dla pomieszczeń** — kocioł gasnący przy wezwaniu w tej temperaturze lub
        niżej, gdzie mógłby dopasować się do domu, gdy pomieszczenia mają swoją nastawę;
      - albo **wodę za zimną** — kocioł gasnący przy wezwaniu, gdy któreś pomieszczenie jest
        niedogrzane, przy każdej pogodzie. Przy tej temperaturze wody grzejniki nie odbiorą
        najmniejszego płomienia kotła, więc nie może on pracować bez przerw; zobacz **Minimalna
        temperatura zasilania na łagodne dni**.
    - Każdy z powodów dotyczących wody to też problem, gdy kocioł często startuje lub
      traci 1 % na startach.
    - Gdy nic nie przeważa, ekran mówi to.
  - **Niższe udziały i dalsze liczby.**
    - Od 10 % do 30 % to też informacja, a poniżej 10 % jest w porządku.
    - Obok powodów diagnoza pokazuje, każdą z tych wartości, jeśli jest znana:
      - najniższą i najwyższą moc kotła;
      - to, czego dom potrzebuje w najzimniejszy dzień, na który go zaprojektowano (straty ciepła
        przy projektowej temperaturze zewnętrznej);
      - najniższą moc jako część tego obciążenia — dobrze dobraną poniżej połowy, za dużą od
        połowy.
- **Przerwy według temperatury na zewnątrz.** Każde zgaśnięcie płomienia w ostatnich 8 dniach
  jest przypisane do tego, co zakończyło palenie. Jest liczone w paśmie 5 °C ówczesnej temperatury
  na zewnątrz, obok godzin z płomieniem w tym paśmie — tak, jak pokazują to badania terenowe
  (Landry i in. 2016):
  - **odpoczynek**: nic nie prosiło o ciepło dłużej niż jeden okres sterowania w pomieszczeniach
    — kocioł odpoczywa, tak jak liczy to „Od ostatniego zatrzymania kotła”;
  - **zgasł przy wezwaniu**: ciepło wciąż było potrzebne, więc palenie zakończyło własne
    sterowanie kotła. To taktowanie, które przychodzi, gdy dom potrzebuje mniej niż najmniejszy
    płomień kotła (DESNZ 2023), albo gdy woda dochodzi do swojej granicy, zanim pomieszczenia się
    nagrzeją (Bennett, Elwell, Oreszczyn 2019). Dwie kolumny, według pomieszczeń w chwili
    zgaśnięcia płomienia:
    - **pomieszczenia niedogrzane** — grzejące pomieszczenie 0,5 °C lub więcej poniżej nastawy albo
      przy pełnym zapotrzebowaniu VT: woda za zimna, bo grzejnik oddaje tym mniej, im chłodniejsza
      jest jego woda (EN 442);
    - **pomieszczenia w nastawie** — każde pomieszczenie znane i żadne niedogrzane: woda
      cieplejsza, niż pomieszczenia potrzebują.

    Gdy żadne nie jest niedogrzane, ale któreś jest nieznane (jego tryb, temperatura lub nastawa),
    albo nie zachowano żadnego pomieszczenia, przerwa liczy się jako nieustalona;
  - **krótka przerwa wezwania**: wezwanie skończyło się z płomieniem i wróciło w ciągu jednego
    okresu sterowania — sterowanie w pomieszczeniach działa cyklami (BRE 2017);
  - **ciepła woda**: palenie przed przerwą grzało ciepłą wodę; odpoczynek po nim liczy się jako
    odpoczynek;
  - po **restarcie** Home Assistanta;
  - przez **restart interfejsu kotła**: płomień zgasł od 5 minut przed do 1 minuty po restarcie
    interfejsu, tak jak pokazuje go jego wskaźnik restartu
    ([5.3](#53-sposób-podłączenia-bramki)); wzrosty wskaźnika w ciągu 10 minut to jeden restart;
  - **nieustalone**: wezwanie lub płomień nieznane.

  Pasmo z temperaturą, powyżej której dom potrzebuje mniej niż najmniejszy płomień kotła, jest
  zaznaczone: to punkt równowagi z amerykańskiej normy badania kotłów (ASHRAE 103). Karta diagnozy
  pokazuje pasma w krótkiej tabeli; plik diagnostyczny też je zawiera.
- **Kondensacja** liczy czas palenia na c.o. z powrotem poniżej progu dla paliwa, który ekran
  podaje. Poniżej połowy czasu jest jej mało (BEIS 2022). Dobra jest od 90 % dla gazu ziemnego, 85 % dla LPG i 75 % dla
  oleju — trochę poniżej tego, co w badaniu osiągnęła kompensacja pogodowa (Butcher 2004);
  pomiędzy to informacja. Obok średni powrót w czasie paleń na c.o.: im niższy, tym więcej kocioł
  zyskuje (według niego SAP 10.2 ocenia kocioł).
- **Straty ciepła budynku**, mierzone ze zużycia kotła i pogody, liczą się dopiero po około
  **3 tygodniach grzania** (21 dni grzewczych). Wcześniej są pokazywane, ale nieużywane.
  - **Pierwsza wartość po 3 dniach grzania.** Od trzeciego dnia grzania czujnik pokazuje
    wartość wstępną ze źródłem `early`, z tym, jak bardzo może się mylić (na przykład ±60 %),
    jej prawdopodobnym zakresem i liczbą dni z 21. Przy 1–2 dniach zostaje `unknown`. Zostaje
    `unknown` także wtedy, gdy dni mówią za mało: zakres ±100 % lub szerszy, jak w łagodnym albo bardzo
    wyrównanym tygodniu. Mówi, na co czeka: na więcej dni, na dni chłodniejsze lub cieplejsze
    albo na pewniejszy pomiar, który dadzą kolejne dni, chłodniejsze i cieplejsze.
  - **Tylko do wglądu.** Wartość wstępna o niczym nie decyduje: diagnoza, stopniodni, szacunek
    z mocy kotła i podpowiedź odcięcia zewnętrznego czekają na wartość, która się liczy.
    Sterowanie jej nigdy nie czyta. Z początku opiera się częściowo na tym, co zwykłe w domach,
    a zakres jest szeroki; zwęża się, gdy przybywa dni.
  - **Wartość, która się liczy**, ma zakres co najwyżej ±50 %. Jest pokazywana z prawdopodobnym
    zakresem, wziętym z tego, jak blisko linii leżą dni. Dni po sobie są do siebie podobne (fala
    mrozu, masa budynku), więc liczą się mniej, a zakres jest szerszy. Nigdy nie jest węższy niż
    ±15 % — tyle osiągają najlepsze opublikowane metody.
  - **Próg grzania.** Jego czujnik nadal pokazuje 15 °C, z wartości domyślnej, dopóki próg
    nie zostanie zmierzony: stopniodni liczą od niego, więc musi być prawdziwy. Od trzeciego
    dnia jego atrybuty mówią, dokąd wskazują dni, na przykład „około 16 °C, ±4 °C”; gdy ten
    zakres ma 8 K lub więcej, opiera się głównie na tym, co zwykłe w domach. Gdy po obu stronach
    progu leży co najmniej tydzień dni, próg wyznaczają same dni.
  - **W automatyzacji.** Automatyzacja czytająca czujnik strat ciepła musi sprawdzić jego
    atrybut `source`: `early` oznacza pierwszą, przybliżoną wartość, a nie pomiar, który się
    liczy. Przykład jest w [13](#13-przykłady-automatyzacji).

  O budynku niczego się nie wpisuje: straty ciepła i próg grzania są mierzone. Sprawdzenie
  łagodnych dni wymaga obu. Dopóki się nie liczą, diagnoza mówi, czego brakuje i jak daleko jest
  pomiar, na przykład „13 z 21 dni grzania”. Po resecie podaje też, od którego dnia liczą się dni.
  Gdy najpierw brakuje czegoś innego, wymienia właśnie to: najmniejszą moc kotła, dobę temperatur
  zewnętrznych w dni grzania albo to, czego wymaga sam pomiar, czyli modulację palnika i
  największą moc kotła.
- **Wyzerowanie wartości budynku i jego cofnięcie.** Przyciski zerowania zapominają zmierzone
  straty ciepła albo próg grzania: dni sprzed nie liczą się już, a pierwsza wartość wraca po 3
  dniach grzania, ta, która się liczy — najwcześniej po 3 tygodniach grzania, często później. Do
  tego czasu diagnoza nie sprawdzi łagodnych dni, a próg zostaje na 15 °C, także w stopniodniach.
  Sterowanie i ustawienia się nie zmieniają.
  - **Cofnięcie.** Wyzerowanie można cofnąć przez rok, dopóki wtyczka trzyma dzień grzania sprzed
    niego. Przyciski **Cofnij wyzerowanie zmierzonej straty ciepła** i **Cofnij wyzerowanie
    zmierzonego progu grzania** sprawiają, że dni sprzed będą znów brane pod uwagę, razem z dniami od
    wyzerowania; atrybuty czujnika mówią, ile ich jest. Zapomniana wartość nie jest
    przechowywana: liczy się ją znów z dni, w kilka sekund. Nie cofaj wyzerowania, gdy dom się
    zmienił (ocieplenie, okna, rozbudowa): stare i nowe dni zostałyby pomieszane.
  - **Drugie wyzerowanie** przed tym, nim wartość się policzyła, przesuwa moment i zachowuje
    zapis pierwszego, więc podwójne naciśnięcie niczego nie traci.
  - **Kto może nacisnąć.** Te cztery przyciski naciska tylko administrator albo automatyzacja;
    każdy inny użytkownik zostanie odrzucony.
  - **Dziennik** zapisuje każde wyzerowanie i każde cofnięcie, z wartością, którą miało (straty
    ciepła z trzema miejscami po przecinku), i z tym, czy nacisnęła osoba, czy automatyzacja.
  - **Liczby dni.** `reset_days_before` i `reset_days_since` liczą tylko dni grzania, nie
    wszystkie dni.
- **Gaz na stopniodzień z tygodnia** jest pokazywany dopiero od 14 stopniodni w tygodniu
  (średnio dni 2 °C poniżej progu grzania). W łagodniejszym tygodniu sama niepewność progu
  grzania, około 2 °C, mogłaby zmienić stopniodni o tyle, ile ich jest, więc wynik mówiłby mało
  o domu. Gdy sygnatura energetyczna ma linię, każdy tydzień dostaje pasmo: gdzie
  prawdopodobnie leży jego wartość, z tego, jak bardzo dni tego domu rozrzucone są wokół linii.
- **Ciepła woda a pogoda.** Ciepłej wody używa się mniej więcej tyle samo przez cały rok. Jeśli
  gaz, który wtyczka liczy jako ciepłą wodę, przez co najmniej 4 tygodnie wyraźnie idzie za
  temperaturą zewnętrzną, zgłoszenie mówi, że ciepła woda i ogrzewanie mogą być źle rozdzielone.
  Iść za nią znaczy spadać albo rosnąć o 3 % swojej średniej lub więcej na każdy stopień. Sprawdź
  sygnały ciepłej wody i ogrzewania. Straty ciepła i gaz na stopniodzień miałyby ten sam błąd. To
  tylko informacja.
- **Zużycie wobec wczoraj** porównuje dwa dni; zużycie z dnia na dzień zmienia się samo sporo
  (budynek jeszcze ciepły albo zimny po wczoraj, słońce, ludzie). Gdy część, której żadna
  przyczyna nie wyjaśnia, mieści się w 15 % zużycia z dnia poprzedniego, jest oznaczona jako
  normalna zmienność.

### 4.2 Sterowanie włączasz sam

Sterowanie jest **domyślnie wyłączone**. Włączasz je w opcjach integracji (**Tryb sterowania**,
**Sterowanie włączone**, potem **Zapisz i zakończ**); encja **Sterowanie**
pokazuje, czy jest włączone. Możesz je włączyć od pierwszego dnia, gdy wypełnione są wszystkie
wymagane ustawienia, na przykład:

- tryb sterowania „pełne sterowanie” albo „wł./wył.” (tylko monitorowanie i tylko temperatura
  pokoju zostawiają sterowanie wyłączone, a **Sterowanie** mówi dlaczego);
- sposób zapisu do kotła i sposób jego oddania (zobacz
  [Podłączenie kotła](#5-podłączenie-kotła)), pasujące do połączenia kotła;
- jeden lub więcej obiegów grzewczych zasilanych wprost z kotła. Przy kilku podajesz, jaką wodę
  dostaje każdy ([4.10](#410-obiegi-i-strefy)). Obok nich mogą być obiegi za stałym
  termostatycznym zaworem mieszającym, za zaworem mieszającym, który wtyczka sama prowadzi
  ([4.10](#obieg-za-zaworem-mieszającym)), albo sterowane przez inną automatykę. Może być też
  jeden obieg mieszany przez sam kocioł (drugi obieg grzewczy kotła). Ustawia się go tylko przez
  ESPHome albo przez EMS-ESP, gdy nie prowadzi go jednostka sterująca kotła
  ([4.10](#obieg-mieszany-przez-kocioł));
- kocioł centralny VT ustawiony z oboma poleceniami na pomocniku wł./wył., a ten pomocnik wybrany
  w **Połączeniu z Versatile Thermostat** (zobacz
  [Kiedy grzanie się włącza i wyłącza](#43-kiedy-grzanie-się-włącza-i-wyłącza)).

Gdy czegoś brakuje, **Sterowanie** mówi czego. Monitor dalej działa, a kocioł zostaje
przy własnym sterowaniu albo przy swoim termostacie.

### 4.3 Kiedy grzanie się włącza i wyłącza

**Ustawienie VT.**

- O tym, czy kocioł grzeje, decyduje kocioł centralny Versatile Thermostat.
- Ustaw go w konfiguracji centralnej VT, tak jak opisuje dokumentacja VT: jego progi (ile urządzeń
  woła albo ile mocy) i opóźnienie włączenia. Tam ustaw jego dwa polecenia na pomocniku
  wł./wył. (`input_boolean`), którego tworzysz — nigdy na samym kotle.
- Co najmniej jeden próg musi być powyżej 0: oba mają domyślnie 0, a próg 0 jest wyłączony,
  więc VT nigdy nie przełącza pomocnika i nic nie grzeje.
- **Który próg ustawić, zależy od zaworów w pokojach.** Od tego zależy, jak często pompa kotła
  tłoczy na zamknięte zawory:
  - **Wszystkie pokoje na przekaźnikach:** niech VT woła według liczby urządzeń. Ustaw próg
    urządzeń, a próg mocy zostaw na 0. Moc pokoju VT liczy jako średnią z cyklu. Według mocy woła
    więc dalej także wtedy, gdy przekaźnik jest wyłączony, a zawór zamknięty.
  - **Pokoje z zaworami w procentach, także gdy część jest na przekaźnikach:** niech VT woła według
    mocy, a próg urządzeń zostaw na 0. Według liczby zawór woła, gdy tylko jest choć trochę otwarty,
    także przy 5 % lub mniej, a taki zawór ta wtyczka liczy jako zamknięty. Próg mocy ustaw powyżej
    mocy małych pokoi, ale poniżej mocy pokoju, który ma umieć ogrzać się sam. Liczby i to, co
    traci pokój słabszy niż próg, są [niżej](#start-dopiero-przy-otwartych-zaworach), w kroku 7.
- Potem wybierz tego pomocnika w **Połączeniu z Versatile Thermostat** wtyczki.
- W tej samej pozycji możesz wybrać dwa progi VT: wtyczka podpowiada encje VT, a ty je zostawiasz
  albo wybierasz inne.
- Strona Smart Boiler pokazuje te progi wtedy na kafelku **Progi VT**, gdzie administrator może je
  zmienić.
- Wtyczka nigdy nie czyta tych progów do swoich decyzji: czyta je tylko do porad i analiz (niżej).
- Próg mocy czyta tak, jak czyta go VT, którego używasz. Z VT 13 lub nowszym wartość dziesiętna w
  kW zachowuje ułamek: 1,5 kW to 1500 W, a 0,8 kW to 800 W. Z VT 12 lub starszym VT odcina ułamek:
  1,5 kW to 1 kW, a 0,8 kW to 0, co wyłącza kryterium mocy w VT.
  Gdy wtyczka nie potrafi poznać wersji VT, czyta próg tak, jak VT 13, z zachowaniem ułamka.

**Jak wtyczka idzie za pomocnikiem.**

- Wtyczka idzie za pomocnikiem: włączony — kocioł grzeje; wyłączony — nie.
- Wtyczka dokłada temperaturę wody i swoje zasady bezpieczeństwa.
- Opóźnienie włączenia w VT działa jak zwłoka przy wezwaniu ciepła: pokój, który woła
  tylko przez chwilę, nie uruchamia kotła.
- Wtyczka nie dodaje własnej przerwy, chyba że włączysz **Najkrótszą przerwę po grzaniu**
  ([niżej](#najkrótsza-przerwa-po-grzaniu)).

**Przytrzymanie.**

- Gdy palnik się pali — albo wtyczka nie umie tego ocenić —, za „wyłącz” VT idzie dopiero, gdy
  trwa ono przez czas przytrzymania (niżej). Między swoimi cyklami VT wyłącza pomocnika na
  chwilę, gdy zawór jednego pokoju zamyka się tuż przed otwarciem zaworu drugiego — na kilka
  sekund przy 5-minutowym cyklu VT, często na minutę lub dwie przy 15 minutach. Pójście za tym
  gasiło palnik bez potrzeby.
- Koszt: grzanie najwyżej przez czas przytrzymania po tym, jak pokoje przestaną wołać, a
  termoelektryczne siłowniki zaworów w pokojach i tak zamykają się 2–4 minuty (wartość
  tymczasowa).
- Gdy przytrzymanie trwa, stan sterowania pokazuje powód `vt_off_held`: „Kocioł centralny VT
  przestał prosić o ciepło: grzanie trwa jeszcze przez przytrzymanie „wyłącz” z VT”.
  **Wezwanie do grzania** zostaje włączone. Wiersz stanu na Przeglądzie mówi to samo, obok
  rysunku z napisem **pali · żaden pokój nie woła**
  ([4.12](#412-strona-smart-boiler-i-karty)). Jak długo trwa przytrzymanie, widać w
  `vt_off_hold_s` obok. Tam, gdzie żadne przytrzymanie nie trwa (przytrzymanie w mocy to 0 s),
  `vt_off_held` nigdy się nie pojawia.
- Jeśli w czasie przytrzymania pokoje znów zawołają, VT najpierw odlicza opóźnienie
  włączenia, zanim włączy pomocnika.
- Wtyczka grzeje też przez to odliczanie, więc palnik nie gaśnie i nie startuje znowu (zobacz
  [Opóźnienie włączenia z VT](#46-opóźnienie-włączenia-z-vt)).
- Gdy wtyczka zna płomień, przytrzymanie nigdy nie zapala palnika: gdy płomień się nie pali albo
  kocioł grzeje ciepłą wodę, „wyłącz” z VT działa od razu, a zgaśnięcie płomienia albo start
  ciepłej wody kończy przytrzymanie.
- Bez sygnału płomienia, albo gdy jest niedostępny lub nieświeży, przytrzymanie liczy tylko
  czas. Na kotle z przekaźnikiem przytrzymanie może wtedy znów zapalić palnik.

**Kiedy wtyczka działa.**

- Wtyczka sprawdza co 10 sekund i od razu, gdy pomocnik się zmieni. „Włącz” grzeje od razu.
  „Wyłącz” kończy grzanie, gdy trwa przez czas przytrzymania, a jeśli VT w tym czasie zacznie
  odliczać opóźnienie włączenia — gdy to opóźnienie minie; od razu, gdy płomień się nie pali albo
  kocioł grzeje ciepłą wodę. Usterka kotła, utrata łączności, wyłączenie sterowania i nieznana
  decyzja VT nigdy nie są przytrzymywane. Tryb centralny VT „Stopped” też nie: gdy wyłączył każdy
  pokój, „wyłącz” z VT kończy grzanie od razu.
- **Jak długo trwa przytrzymanie.** Wtyczka wylicza je z danych twojej instalacji, przy starcie i
  raz na dobę. Patrzy na każde „wyłącz” VT z ostatnich 7 dni, przy którym palnik palił się do
  grzania, i na to, kiedy pokoje znów zawołały: pomocnik VT znów włączony, minus opóźnienie
  włączenia VT. Wszystkie te wartości są tymczasowe.
  - Dopóki takich „wyłącz” jest mniej niż 20 albo opóźnienie włączenia VT nie jest znane,
    przytrzymanie trwa 2 minuty.
  - Gdy co najmniej 1 na 3 z nich kończyło się ponownym wezwaniem pokoi w ciągu 3 minut, trwa tyle,
    by objąć 8 na 10 takich szybkich powrotów, zaokrąglone w górę do 10 sekund, od 30 sekund do 3
    minut.
  - Gdy rzadziej, przytrzymanie rzadko się opłaca: nie ma go wcale, gdy VT ma opóźnienie włączenia
    (VT i tak nie wróci szybciej), a trwa 30 sekund, gdy VT go nie ma.
  - Zmienia się najwyżej o 30 sekund na dobę, więc jeden nietypowy dzień nie może go przestawić.
  - **Stan sterowania** pokazuje je w `vt_off_hold_s` (sekundy), a to, skąd pochodzi, w
    `vt_off_hold_source`: `default`, `learned`, `minimum` albo `none`.
  - Dziennik notuje każdą zmianę; pobrana diagnostyka zawiera policzone „wyłącz”, powroty i ich
    udział.
- Sterowanie jest zablokowane bez pomocnika, dopóki kocioł centralny VT nie jest ustawiony
  (zaznaczony, z oboma poleceniami), i dopóki jego polecenia przełączają coś innego niż pomocnika;
  zgłoszenie w Naprawach podaje wtedy, co przełączają. Jeśli dziś VT przełącza przekaźnik twojego
  kotła, wybierz ten przekaźnik we wtyczce (ścieżka przez przekaźnik) i skieruj polecenia VT na
  pomocnika.
- VT liczy tylko pokoje oznaczone w VT jako „używany przez kocioł centralny”: oznacz każdy pokój,
  który ma wołać kocioł.
- Jeśli pomocnik nie jest ani włączony, ani wyłączony, nic nie może poprosić o ciepło (zobacz
  [Po ponownym uruchomieniu](#47-po-ponownym-uruchomieniu)).
- Wtyczka liczy pokoje, które wołają, do pokazania. Gdy VT nie podaje stanu urządzenia, pokój
  woła, gdy jego zawór jest choć trochę otwarty, a bez zaworu — gdy jego cykl pracy jest powyżej 0
  — tak jak w VT.
- Strefa się liczy dopiero wtedy, gdy VT przekazał jej termostat wtyczce i go uruchomił. Wtyczka
  czyta pokój tylko z termostatu VT, nigdy z tego, co pokazuje encja klimatu VT. Pokój, którego
  termostat już działał, gdy instalowano wtyczkę, trafia do niej dopiero po przeładowaniu VT; do
  tego czasu ma stan „nieznany”, tak jak pokój, którego VT jeszcze nie uruchomił — nigdy „brak
  zapotrzebowania”.
- Tryb centralny VT (Auto, Zatrzymany, Tylko grzanie, Tylko chłodzenie, Ochrona przed mrozem)
  działa przez strefy. Gdy wszystkie strefy są zatrzymane, nic nie potrzebuje ciepła, więc
  kocioł zostaje wyłączony. „Zatrzymany” w VT nie oddaje kotła i znaczy, że nikt nie grzeje:
  ochrona przed mrozem należy do VT (zobacz [Ochrona przed mrozem](#45-ochrona-przed-mrozem)).
- Lato i zima pochodzą z VT: jeśli strefy VT są wyłączone, kocioł nie grzeje. Dodatkowo odcięcie
  zewnętrzne wtyczki wstrzymuje centralne ogrzewanie powyżej pewnej temperatury na zewnątrz,
  domyślnie 20 °C ([Odcięcie zewnętrzne](#odcięcie-zewnętrzne)).
- **Cykl w VT dla pokoi, które wołają kocioł: co najmniej 10 minut dla gazu, 20 dla oleju.** VT
  włącza i wyłącza grzanie pokoju w cyklach (domyślnie co 5 minut). Wtyczka idzie za pokojami od
  razu, więc każda przerwa między ich impulsami zatrzymuje palnik.
  - Producenci termostatów pokojowych dają kotłowi gazowemu najwyżej 6 cykli na godzinę, z co
    najmniej 1 minutą pracy i postoju. Olejowemu dają najwyżej 3 cykle na godzinę, z co najmniej 4
    minutami (Honeywell DT90; BRE przyjmuje 6 na godzinę dla gazu).
  - Kotły same też czekają przed ponownym startem: domyślnie 7 minut (Wolf), 10 (Bosch, Buderus)
    albo 20 (Vaillant).
  - Ustaw więc cykl w VT na co najmniej 10 minut dla kotła gazowego i 20 dla olejowego, a
    **minimalny czas włączenia** w VT na co najmniej 60 sekund dla gazu, 240 sekund dla oleju.
  - W symulacji cykl 10–15 minut zmniejszył liczbę startów kotła gazowego o jedną trzecią do
    połowy w łagodną pogodę, przy równie ciepłych pokojach.
  - Gdy sterowanie jest ustawione, wtyczka zgłasza w Naprawach każdy pokój, który VT przełącza w
    krótszych cyklach („Krótkie cykle w Versatile Thermostat”). To, które cykle są krótkie, zależy
    od wybranego źródła ciepła: poniżej 10 minut dla gazu i każdego innego źródła, poniżej 20 dla
    oleju.
  - Każdy pokój ma własne zgłoszenie, więc zignorowanie jednego nie ukrywa innego. Sama niczego w
    VT nie zmienia.
- Obieg sterowany przez inną automatykę prosi o ciepło, gdy jego encja **Obieg prosi o ciepło**
  jest włączona albo gdy potrzebuje ciepła któraś z jego stref. Grzanie włącza się wtedy dla
  niego, bez względu na kocioł centralny VT — jego mieszacz potrzebuje wody. Jeden wyjątek: przy
  wyborze **Tak, blokada i alarm** w **Start dopiero przy otwartych zaworach** obieg przechodzi tylko
  z zaznaczonym **Ma własną drogę dla wody**
  ([Obieg z własną drogą dla wody](#obieg-z-własną-drogą-dla-wody)). Gdy tej encji nie da
  się odczytać (niedostępna, nieznana), obieg o nic nie prosi (jego strefy dalej mogą), a stan
  sterowania pokazuje powód `circuit_request_unknown`. Gdy pokazuje włączenie bez przerwy od ponad
  24 godzin, zgłoszenie naprawy wymienia obieg i encję ([7.3](#73-strefy)): jakaś automatyzacja
  może nigdy jej nie wyłączać. Wtyczka dalej grzeje dla tego obiegu.
- **Co pokazuje wtyczka** (gdy sterowanie jest ustawione):
  - **Wezwanie do grzania** — włączone, gdy wtyczka wzywa kocioł do grzania (także dla ochrony przed
    mrozem VT, gdy VT o nią woła).
    - Wyłączone, gdy steruje kotłem i go nie wzywa, z powodem:
      - nic nie woła;
      - pokoje wołają, a kocioł centralny VT nie (gdy decyduje Zone Boiler Demand i nie każe
        grzać, strona mówi „Pokoje wołają, Zone Boiler Demand jeszcze nie każe grzać”);
      - kocioł centralny VT czeka na opóźnienie włączenia;
      - kocioł zgłasza usterkę;
      - VT woła, ale odcięcie zewnętrzne wstrzymuje ogrzewanie
        ([Odcięcie zewnętrzne](#odcięcie-zewnętrzne));
      - najkrótsza przerwa po grzaniu jeszcze trwa (`least_pause`)
        ([Najkrótsza przerwa po grzaniu](#najkrótsza-przerwa-po-grzaniu));
      - za mało otwartych zaworów (`valves_too_closed`), nie da się odczytać zaworu i grzanie jest
        zablokowane (`valves_not_known`) albo zawór jeszcze się otwiera (`valves_opening`)
        ([Start dopiero przy otwartych zaworach](#start-dopiero-przy-otwartych-zaworach));
      - pokój za mały na samodzielne grzanie czeka na inne (`small_rooms_wait`)
        ([Pokoje za małe na samodzielne grzanie](#pokoje-za-małe-na-samodzielne-grzanie));
      - wołałyby już tylko zawory trzymane otwarte dla pompy (`only_held_valves`)
        ([Trzymaj ostatnie zawory otwarte do zatrzymania pompy](#trzymaj-ostatnie-zawory-otwarte-do-zatrzymania-pompy)).
    - Nieznane, gdy nie steruje kotłem (sterowanie wyłączone, zablokowane, kocioł oddany) albo
      jeszcze nie wie.
    - Zostaje włączone, gdy grzanie trwa przez opóźnienie włączenia VT.
    - Jego atrybuty pokazują wołające pokoje i to, kiedy kończy się opóźnienie włączenia VT.
  - **Wołające o ciepło** — pokoje wołające teraz, które to są i na jakich obiegach. Pokój z
    zaworem regulowanym przez VT liczy się, gdy zawór jest otwarty, także gdy jego głowica mówi
    „bezczynna”, ale nie, gdy udział, który VT mu daje, wynosi 0 (reguła VT 14, za którą wtyczka
    idzie także przy VT 13). Pokój, którego zawór wtyczka tylko trzyma otwarty dla pompy kotła, się nie
    liczy.
  - Zdarzenie `vtherm_smart_boiler_boiler_call`, wysyłane przy zmianie wezwania i gdy kocioł
    centralny VT zaczyna czekać na opóźnienie włączenia, do twoich automatyzacji (`entry_id`,
    `boiler_called`, `call_reason`, `activation_at`).

#### Pokoje, które same nie wezwą kotła

VT wzywa kocioł, gdy liczba grzejących urządzeń osiąga jego **próg urządzeń** albo ich moc osiąga
jego **próg mocy** (próg 0 to wyłączony). Pokój z jednym zaworem przy progu urządzeń równym 2 nigdy
nie wezwie kotła sam: grzeje tylko wtedy, gdy wołają też inne pokoje. Taki pokój może czekać
w chłodzie przy pełnym zapotrzebowaniu, a kocioł stoi.

Gdy oba progi są wskazane (**Powiązanie z Versatile Thermostat**), kafelek **Progi VT** na karcie
Przegląd strony Smart Boiler wymienia takie pokoje, z informacją:

- **nigdy samodzielnie** — nie osiąga żadnego progu;
- **samodzielnie dopiero od X % grzania** albo **samodzielnie dopiero powyżej X % grzania** — może,
  przy takim udziale zapotrzebowania, od niego albo dopiero powyżej. VT rozkłada kilka przełączników
  pokoju w cyklu, więc poniżej pewnego udziału nigdy nie są włączone naraz;
- jak długo czekał przy pełnym zapotrzebowaniu, gdy kocioł nie był wzywany, w ciągu 24 h i 7 dni.
  Opóźnienie aktywacji VT na początku każdego czekania jest pominięte, bo tyle VT zawsze odczekuje
  przed włączeniem kotła. Kafelek podaje to opóźnienie, gdy jest większe od 0.

Widać pokoje, które czekały w ostatnich 7 dniach albo 24 h, najdłużej czekające na górze. Pozostałe
— bez czekania albo z czasem jeszcze nieznanym — są zwinięte w jedną linię: **Pokaż wszystkie**
wymienia też je. Próg 0 kafelek pokazuje jako **wyłączony (0)**, tak jak czyta go VT, a uwagę o
progu urządzeń równym 1 tylko wtedy, gdy wynosi 1.

Pokój, którego nie ma na liście nawet po **Pokaż wszystkie**, wzywa kocioł sam. Kafelek ocenia
według jednego progu, gdy drugi nie jest wskazany albo nie da się go odczytać, i mówi o tym. To
tylko informacja: wtyczka niczego nie zmienia. Co zmienić, jest w VT: obniżyć próg (albo ustawić 1
urządzenie) albo pozwolić takim pokojom grzać razem z innymi. Wtyczka czyta moc, jednostkę mocy i
urządzenia każdego pokoju z ustawień VT; limit wypełnienia VT ustawiony w jego YAML nie jest
widoczny.

**Pokój z Twoim oznaczeniem.** Gdy wybrane jest **Tak, blokada i alarm**, kafelek przy pokoju
oznaczonym jako [za mały na samodzielne grzanie](#pokoje-za-małe-na-samodzielne-grzanie) mówi **tylko z
innymi (Twoje oznaczenie)**. Taki pokój nie dostaje zgłoszenia, o którym mowa niżej. Tam, gdzie strona
mówi, skąd częste starty, **Samo uruchamia kocioł** podaje przy nim to samo.

**Zgłoszenie dla każdego pokoju.** Gdy taki pokój czekał przy pełnym zapotrzebowaniu 3 godziny w
ostatnich 7 dniach, bez opóźnienia aktywacji VT, dostaje własne zgłoszenie w Naprawach, **Pokój …
nigdy sam nie wezwie kotła** ([7.3](#73-strefy)). Zgłoszenie podaje pokój, czas jego czekania, oba
progi VT oraz moc i urządzenia pokoju w VT. Potrzebuje obu wskazanych progów: przy jednym
„nigdy” nie da się rozpoznać. Znika, gdy pokój może sam wezwać kocioł, gdy odznaczysz albo
usuniesz pokój w VT, albo gdy przestaniesz wskazywać jeden z progów. Przetrwa przeładowanie i
restart Home Assistant.

Jeśli wybierzesz w zgłoszeniu **Ignoruj**, zostaje zignorowane tylko dla tego pokoju: inny pokój,
który zacznie czekać, dostanie własne zgłoszenie. Zmiana nazwy pokoju zachowuje jego zgłoszenie. 3
godziny to wybór wtyczki, wstępny: niższy próg w VT to więcej startów, więc zgłoszenie czeka na
więcej niż jeden zimny poranek.

**Z Zone Boiler Demand.** Gdy wtyczka Zone Boiler Demand for Versatile Thermostat jest
zainstalowana i włączona, to ona, a nie progi VT, decyduje, który pokój wzywa kocioł. Smart Boiler
niczego z tego wtedy nie sprawdza: nie ma listy ani zgłoszeń, a te, które były, znikają w ciągu
5 minut. Przy częstych startach jego rada wymienia też ustawienia Zone Boiler Demand.

Gdy Zone Boiler Demand decyduje, kafelek **Progi VT** zmienia się w **Zone Boiler Demand**:

- jej odpowiedź (**Grzać** albo **Nie grzać**) i powód, jej własnymi słowami;
- moc, o którą proszą razem strefy wołające według mocy, na tle mocy, od której uruchamiają kocioł
  (albo poniżej której ich wezwanie się kończy);
- strefy, które się teraz liczą;
- próg mocy VT, z polem dla administratora, bo nadal uruchamia on te strefy;
- próg liczby urządzeń VT w jednej linijce: rezerwa, gdy Zone Boiler Demand nie odpowiada.

Gdy nie decyduje albo jej odpowiedzi nie da się odczytać, kafelek pokazuje dwa progi VT jak dawniej,
z uwagą. Nie decyduje, gdy czeka na VT, gdy VT nie umie jej zapytać, gdy w VT decyduje inna wtyczka
albo gdy nie ma odpowiedzi. Dla minionej chwili wybranej na wykresie jej odpowiedzi nie widać.
Kafelek tylko pokazuje: wtyczka nigdy według niego nie steruje i niczego
nie zapisuje w Zone Boiler Demand.

#### Częste starty i co je wywołało

Gdy starty są zbyt częste, wtyczka mówi, co wywołało każdy z nich, w ostatnich 3 godzinach
(alarm: w ostatniej godzinie):

- **VT wezwał** — wezwanie VT przyszło najwyżej 5 minut przed płomieniem. Ten czas jest dłuższy,
  gdy znany jest własny czas oczekiwania kotła: ten czas i 2 minuty. Do tego dochodzi opóźnienie
  aktywacji VT, gdy wezwanie pokoi zastępuje pomocnika;
- **zapalił się znów** — VT wciąż wzywał, a kocioł zgasł i zapalił się sam (gdy sterowanie grzeje,
  przerwa VT krótsza niż 2 minuty, domyślne przytrzymanie, liczy się jako wezwanie);
- **po zwolnieniu przez limit otwartych zaworów** (`hold`) — start przyszedł tuż po końcu
  wstrzymania przez **Start dopiero przy otwartych zaworach**
  ([Start dopiero przy otwartych zaworach](#start-dopiero-przy-otwartych-zaworach)). Czekanie pokoju
  [za małego na samodzielne grzanie](#pokoje-za-małe-na-samodzielne-grzanie) się tu nie liczy: kocioł
  uruchomiło wezwanie innego pokoju;
- **po najkrótszej przerwie** (`pause`) — start przyszedł tuż po tym, jak ciepło czekało na
  koniec opcji **Najkrótsza przerwa po grzaniu**, a poprzedniego grzania nie zakończył limit
  otwartych zaworów ([Najkrótsza przerwa po grzaniu](#najkrótsza-przerwa-po-grzaniu));
- **po ciepłej wodzie** — tuż przed tym pracowała ciepła woda;
- **po restarcie interfejsu kotła** — start po przerwie, którą zrobił restart bramki albo innego
  interfejsu, tak jak pokazuje go jego wskaźnik restartu ([5.3](#53-sposób-podłączenia-bramki)),
  chyba że wezwanie VT przyszło po tej przerwie;
- **nieznany** — nie dało się zobaczyć żadnej z tych przyczyn.

Wyzwalacz z ponad połową startów nazywa prawdopodobną przyczynę i mówi, na co spojrzeć:

| Przyczyna | Na co spojrzeć |
|---|---|
| Ustawienia VT: krótkie wezwania z jednego lub dwóch pokoi (wezwanie poniżej 10 minut) | podnieś próg urządzeń albo mocy w VT, ustaw jego opóźnienie aktywacji albo wydłuż cykl pokoi; zobacz kafelek **Progi VT** |
| Częste wezwania VT (więcej pokoi albo dłuższe; z Zone Boiler Demand każde) | opóźnienie aktywacji VT i cykl pokoi; z Zone Boiler Demand także wyższy próg mocy w VT albo większa histereza w jej ustawieniach |
| Najmniejszy płomień kotła jest ponad potrzebą domu | nic do zmiany w VT: przy takiej pogodzie kocioł może tylko się włączać i wyłączać |
| Woda cieplejsza, niż biorą pokoje | krzywa grzewcza może być ustawiona za wysoko |
| Własne restarty kotła, obciążenie nieznane | jedno z dwóch powyższych; rozstrzygnie to strata ciepła domu, gdy będzie znana |
| Tuż po ciepłej wodzie | nic do zmiany dla ogrzewania |
| Limit otwartych zaworów wstrzymuje grzanie i znów je zwalnia | wydłuż **Czekanie przed zatrzymaniem** albo obniż **Start od sumy** w **Trybie sterowania**; przy przekaźnikach czekaj co najmniej jeden cykl i sprawdź, jak ma wołać VT ([krok 7](#start-dopiero-przy-otwartych-zaworach)). Gdy wszystko zamknięte, grzanie staje najpóźniej po 3 minutach, także przy dłuższym czekaniu |
| Kocioł rusza znów, gdy tylko skończy się najkrótsza przerwa | VT wzywa prawie bez przerwy: wydłuż **Długość przerwy** i spójrz na progi oraz opóźnienie włączenia kotła centralnego VT albo, jeśli używasz Zone Boiler Demand, na jej ustawienia |
| Interfejs kotła się restartuje | w VT ani w kotle nie ma czego zmieniać: sprawdź zasilanie i połączenie interfejsu |

Wpis dziennika o ostrzeżeniu albo alarmie pokazuje to pod **Dlaczego** ([4.12](#412-strona-smart-boiler-i-karty)),
z każdym startem i tym, jak go rozpoznano. Wiersze startów w czujniku **Diagnoza** mówią to samo.

#### Start dopiero przy otwartych zaworach

Kocioł, który grzeje przy prawie zamkniętych zaworach, przepycha wodę przez kilka małych
otworów. Robi się gorący, zaraz staje i startuje znowu. Tutaj wybiera się, co wtyczka ma z tym
zrobić:

| Wybór | Co robi | Co kosztuje |
|---|---|---|
| **Nie, tylko alarm** (domyślnie) | alarm mówi, że pompa tłoczy na zamknięte zawory. Nic nie jest wstrzymywane: kocioł grzeje, gdy VT woła | nic, ale też nic nie zatrzymuje palnika: przyczynę trzeba znaleźć samemu |
| **Tak, blokada i alarm** | ten sam alarm, a kocioł grzeje tylko, gdy zawory wszystkich pokoi razem są dość otwarte. Ten przewodnik nazywa to **limitem otwartych zaworów**, krótko limitem | pokoje mogą dłużej czekać na ciepło. Pokój, który woła sam i otwiera się za mało albo którego zaworu nie da się odczytać, nie dostanie ciepła. Blisko zamarzania pokój może zdjąć limity ([Blisko zamarzania](#blisko-zamarzania-kiedy-limity-nie-obowiązują)) |

**Jak wybrać.** Zacznij od samego alarmu. Gdy wraca raz po raz, usuń najpierw przyczynę: zawór,
obejście albo to, jak woła VT: według liczby urządzeń czy mocy
([Kiedy grzanie się włącza i wyłącza](#43-kiedy-grzanie-się-włącza-i-wyłącza)).
Blokadę wybierz tam, gdzie kocioł nadal pali przy zamkniętych zaworach, obejścia nie da się założyć,
a czekający pokój nie jest kłopotem. Przy VT starszym niż 14 nie ma wyboru, a alarm działa sam.

**Alarm** to **Brak przepływu: zawory zamknięte, pompa pracuje** ([7.1](#71-kocioł-i-woda)).
Przychodzi, gdy zawory i przekaźniki wszystkich pokoi są zamknięte, a pompa pracuje:

- po około **3 minutach** z palącym się palnikiem;
- po około **5 minutach** liczonych od zgaśnięcia płomienia. Płomień nieznany liczy się jak
  zgaszony;
- po około 8 minutach łącznie, gdy płomień wciąż gaśnie i się zapala.

Sterowanie zagląda co 10 sekund, więc każde z tych zdarzeń może przyjść do 10 sekund później.

Sam niczego nie zatrzymuje i niczego nie otwiera. Dopiero wybór **Tak, blokada i alarm** zatrzymuje
też palnik. Żaden nie zatrzymuje pompy: kocioł sam prowadzi jej wybieg. Na to jest obejście albo
[Trzymaj ostatnie zawory otwarte do zatrzymania pompy](#trzymaj-ostatnie-zawory-otwarte-do-zatrzymania-pompy).

**Co nie pozwala alarmowi przyjść.** Cztery pierwsze formularz wymienia tam, gdzie zachodzą:

- w **Ogrzewaniu** nie ma ani **Pompa pracuje**, ani **C.o. aktywne**. Wystarczy jeden. Lepszy jest
  **Pompa pracuje**: **C.o. aktywne** może zgasnąć, gdy pompa jeszcze pracuje;
- pokój, który nigdy nie podaje, jak otwarte są jego zawory, także ten poza kotłem celowo: dopóki jest na
  liście, alarm nie może tego ocenić;
- kocioł grzeje też ciepłą wodę, a w **Ciepłej wodzie** nie ma sygnału **Ciepła woda użytkowa
  (c.w.u.) aktywna**;
- zaznaczono **Bypass lub sprzęgło hydrauliczne**: woda zawsze ma drogę;
- obieg z własną drogą dla wody prosi o ciepło, a ta droga nie jest zamknięta. Alarm czeka, aż
  przestanie prosić.

**Limit, w całości:**

- **Do czego służy.** Mniej startów przy zamkniętych zaworach i mniej ciepła traconego w kotle,
  który pracuje gorąco, a woda nie ma dokąd iść. Chroni kocioł i pompę, a nie komfort jednego
  pokoju.
- **Co robi.** Dodaje otwarcia zaworów wszystkich pokoi, w punktach procentowych: dwa zawory
  otwarte po 20 % dają 40. Przekaźnik, na którym pracuje zawór pokoju, liczy się jako 100, gdy
  jest włączony przez czas otwierania (niżej), a gdy jest wyłączony, jako 0. Potem:
  - **Aby ruszyć**, suma musi osiągnąć **Start od sumy**. Do tego czasu grzanie jest wstrzymane,
    cokolwiek woła VT. Po każdym zatrzymaniu znów wymagana jest ta sama suma.
  - **Gdy grzeje**, kocioł pracuje dalej, dopóki suma jest równa **Stop poniżej sumy** albo
    większa. Jego własne ponowne zapłony nie wymagają znowu sumy startu.
  - **Aby stanąć**, suma musi pozostać poniżej **Stop poniżej sumy** przez czas ustawiony w
    **Czekanie przed zatrzymaniem**. Grzanie się wtedy wyłącza. Spadek krótszy niż ten czas
    niczego nie zmienia.
  - **Gdy wszystko jest zamknięte**, staje najpóźniej po około 3 minutach, także przy dłuższym
    czekaniu,
    więc blokada nigdy nie przychodzi później niż alarm. Każdy zawór i przekaźnik musi być przez
    cały ten czas odczytany i zamknięty. Gdy któregoś nie da się odczytać, pokój nigdy nie podaje
    otwarcia albo zaznaczono **Bypass lub sprzęgło hydrauliczne**, liczy się samo czekanie.
  - Zawór prawie zamknięty liczy się jako 0: zawór na poziomie zamknięcia własnego VT albo niżej,
    albo na 5 % lub niżej. Inaczej sześć pokoi przy „zamkniętym” 10 % dałoby 60.
  - Zawór, którego nie da się odczytać, liczy się od razu jako zamknięty
    ([Blokada: nie da się odczytać zaworu](#blokada-nie-da-się-odczytać-zaworu)).
  - Urządzenie, które wymieniają dwa pokoje, liczy się raz.
  - Ciepła woda, którą kocioł grzeje sam, nigdy nie jest wstrzymywana. Zasobnik wpisany jako obieg
    jest wstrzymywany, chyba że ma własną drogę dla wody
    ([Obieg z własną drogą dla wody](#obieg-z-własną-drogą-dla-wody)).
- **Czym to nie jest.**
  - Nie mierzy przepływu. Suma mówi, jak bardzo zawory są otwarte, a nie ile wody płynie.
  - Nie przejmuje własnej ochrony kotła: jego minimalny przepływ, wybieg pompy i jego limity
    zostają sprawą kotła.
  - Nie zastępuje obejścia. Tam, gdzie kocioł ma zawór przelewowy albo obejście, albo dom ma
    separator hydrauliczny z własnymi pompami, woda zawsze ma drogę i zapewne tej opcji nie
    potrzebujesz. Formularz mówi to, gdy w **Ogrzewaniu** zaznaczono **Bypass lub sprzęgło
    hydrauliczne**.
  - Przy przekaźnikach nie może iść dokładnie za zaworem: przekaźnik jest włączony albo wyłączony, a
    siłownik termiczny idzie za nim z opóźnieniem kilku minut. Między impulsami dwóch pokoi kocioł
    może nadal tłoczyć na zamknięte zawory do około 3 minut.
  - Nie otwiera żadnego zaworu. Zawory zostają sprawą VT. Jedyne, co wtyczka kiedykolwiek zapisuje do
    zaworu pokoju, to zamknięcie, które odłożyła, a i to dopiero po włączeniu osobnej opcji
    ([Trzymaj ostatnie zawory otwarte do zatrzymania pompy](#trzymaj-ostatnie-zawory-otwarte-do-zatrzymania-pompy)).
- **Czego wymaga.** Versatile Thermostat 14 lub nowszego. Przy starszym VT wybór nie jest
  oferowany: formularz go nie pokazuje. Blokada wybrana, zanim przywrócono starszy VT, nadal
  działa, a formularz nadal ją pokazuje, żeby dało się wrócić do **Nie, tylko alarm**. Formularz
  odmawia blokady, gdy żaden pokój nie mówi, jak bardzo otwarte są jego zawory (przekaźnik albo zawór
  regulowany przez VT w procentach), bo limit nigdy nie mógłby zostać spełniony. Przy pierwszej
  konfiguracji VT może jeszcze nie mieć pokoi. Formularz prosi wtedy o zapis z **Nie, tylko alarm** i
  o wybranie blokady później w ustawieniach.
- **Co działa bez blokady i bez VT 14.** Wołanie pokoju według reguły VT 14, w części **Wołanie o
  ciepło** ([4.3](#43-kiedy-grzanie-się-włącza-i-wyłącza)), i alarm opisany wyżej.
- **Które pokoje się liczą.** Pokój, którego zawór VT reguluje w procentach, liczy się według
  otwarcia, które zgłasza. Pokój na przekaźniku liczy się według stanu przekaźnika; przekaźnik
  odwrócony jest czytany jako odwrócony. Obieg prowadzony przez inną automatykę, który prosi
  przez swoje pokoje, liczy się według ich zaworów. Pokój poza kotłem celowo też się liczy: woda
  tam płynie. Pokój, którego głowica nigdy nie podaje otwarcia, nie liczy się wcale
  ([Pokoje, które nie podają otwarcia](#pokoje-które-nie-podają-otwarcia)).
- **Ogrzewanie podłogowe i zawory mieszające.** Za zaworem mieszającym, który prowadzi wtyczka,
  pokoje liczą się według swoich zaworów. Gdy zawór jest zamknięty dla bezpieczeństwa, liczą się
  0. Gdy jest zamknięty, bo żaden z nich nie potrzebuje wody, liczą się 0, dopóki któryś nie
  zawoła. Podłogi często wołają same: trzymaj sumę startu w granicach tego, co mogą otworzyć
  pokoje podłogowe.

**Ustawienia.** W ustawieniach, **Tryb sterowania**, w **Start dopiero przy otwartych zaworach**
wybierz **Tak, blokada i alarm**. Pokażą się wtedy pola limitu:

| Ustawienie | Domyślnie | Zakres | Ryzyko |
|---|---|---|---|
| **Start od sumy** | 50 % | 20 do 100 %, co 5 | Za mało: kocioł startuje przy zamkniętych zaworach i limit chroni niewiele. Za dużo: pokój, który woła sam i tylko trochę otwiera zawór, nigdy nie dostanie ciepła. |
| **Stop poniżej sumy** | 25 % | od 5 % do 10 poniżej sumy startu, co 5 | Za dużo: kocioł staje, gdy pokój jeszcze potrzebuje ciepła, i startuje znowu. Za mało: pracuje dalej przy prawie zamkniętych zaworach. |
| **Czas otwierania siłownika przekaźnika** (tylko gdy pokój ma przekaźnik) | 3 min | 0 do 10 min, co 1 | Za krótki: przekaźnik liczy się jako otwarty, zanim zawór jest. Za długi: pokoje dłużej czekają na kocioł. |
| **Czekanie przed zatrzymaniem** | 10 min, gdy pokój ma przekaźnik, inaczej 2 min | 1 do 15 min, co 1 | Za krótkie przy przekaźnikach: dużo więcej startów. Za długie: kocioł pracuje jeszcze chwilę przy prawie zamkniętych zaworach. Gdy wszystko jest zamknięte, są to najwyżej około 3 minuty. |

Dwa kolejne ustawienia należą do limitu: **Pokoje za małe na samodzielne grzanie** i **Nie respektuj
limitów poniżej 7 °C**. Są w osobnej zakładce, **Pokoje i limity**, zaraz po **Trybie sterowania**: pokazuje
się, gdy blokada jest zapisana ([Pokoje za małe na samodzielne grzanie](#pokoje-za-małe-na-samodzielne-grzanie),
[Blisko zamarzania](#blisko-zamarzania-kiedy-limity-nie-obowiązują)).

Formularz odmawia liczby spoza zakresu i sumy stopu mniej niż 10 poniżej sumy startu. Tylko ostrzega,
gdy czekanie jest za krótkie dla przekaźników: poniżej 10 minut albo poniżej czasu otwierania i 7 minut
więcej, do 15. Ostrzega też, gdy czas otwierania liczy się jako krótszy niż 2 minuty. Wymienia też, bez
odmowy:

- pokoje, których zawory razem nie osiągną sumy startu, i pokoje, których największego otwarcia
  nie udało się odczytać: liczą się jako w pełni otwarte;
- pokoje, które nigdy nie podają otwarcia;
- pokoje, których cykl VT nie jest dłuższy niż czas otwierania: ich przekaźnik liczy się tylko,
  gdy jest włączony przez cały cykl;
- obiegi, które proszą przez encję i nie mają zaznaczonego **Ma własną drogę dla wody**;
- to, który czas otwierania się liczy.

Pierwsza wartość czekania jest ustawiana przy wyborze blokady. Nie idzie za pokojem z przekaźnikiem
dodanym później.

**Czas otwierania przekaźnika.** Zawór na przekaźniku otwiera się powoli: siłownik termiczny
potrzebuje 3 do 5 minut. Wtyczka czeka dłuższy z dwóch czasów: z pola **Czas otwierania siłownika
przekaźnika** i z opóźnienia włączenia kotła w samym VT, liczonego najwyżej do 5 minut. Gdy pole
ma 3 minuty, a opóźnienie VT 1, są to 3 minuty; gdy opóźnienie VT ma 4, są to 4. Oba biegną razem i
się nie sumują. Formularz pokazuje pole wszędzie, gdzie pokój ma przekaźnik, i mówi, który z dwóch
czasów się liczy. Gdy pole ma 0, liczy się samo opóźnienie VT.

Przekaźnik włączony krócej niż ten
czas nigdy sam nie uruchomi kotła. Przy 3 minutach pokój, który woła sam z udziałem poniżej 30 % w
cyklu 10-minutowym, czeka, aż wystygnie na tyle, by poprosić o więcej. W cyklu 5-minutowym
potrzebuje 60 %.

**Jak dobrać liczby.** Małymi krokami:

1. Zanim wybierzesz blokadę, włącz dostępność dla swoich zaworów i przeczytaj
   [Blokadę](#blokada-nie-da-się-odczytać-zaworu). Zawór, którego nie da się odczytać, może
   zatrzymać grzanie bez limitu czasu. Zdjąć ją może tylko pokój blisko zamarzania
   ([Blisko zamarzania](#blisko-zamarzania-kiedy-limity-nie-obowiązują)). Wyjściem jest przycisk w
   zgłoszeniu naprawy albo wybór **Nie, tylko alarm**.
2. Wypisz pokoje, które muszą móc wołać kocioł same, i sprawdź w VT, jak daleko może otworzyć się
   ich zawór. Suma startu nie może być wyższa niż najmniejsze z tych otwarć, bo taki pokój
   nigdy nie dostanie ciepła.
3. Przy zaworach w procentach wybierz **sumę startu 30 do 50 %**. Nie przekraczaj 50 %, dopóki
   pokoje się nie nauczą: SmartPI otwiera zawór szerzej, gdy pokój zostaje zimny, ale nie wtedy,
   gdy wie, że ciepła nie ma. Więc gdy grzanie jest wstrzymane, zawory otwierają się tylko w miarę
   stygnięcia pokoi. Gdy pokój, który musi wołać sam, otwiera się mniej niż 30 %, weź niższą
   liczbę. Poniżej 20 %, czyli najmniejszej sumy startu, daj pokojowi większe otwarcie w VT albo
   zostań przy **Nie, tylko alarm**.
4. **Sumę stopu** ustaw na mniej więcej połowę sumy startu, zaokrągloną do 5 i co najmniej 10
   poniżej niej.
5. Wybierz **czekanie**: 2 minuty przy zaworach w procentach, 10 minut przy przekaźnikach. Gdy czas
   otwierania przekaźnika jest dłuższy niż 3 minuty, dodaj tyle samo do czekania. Przekaźnik włączony
   ponownie liczy się przez ten czas jako zamknięty, a za krótkie czekanie zatrzymuje kocioł, choć
   pokoje jeszcze wołają.
6. Przy samych przekaźnikach suma startu nie ma znaczenia: jeden otwarty przekaźnik to 100, więc
   jeden przekaźnik spełnia każdą sumę startu od 20 do 100 %. Przekaźnik pokoju
   [oznaczonego jako za mały](#pokoje-za-małe-na-samodzielne-grzanie) sam tego nie zrobi. Liczy się czas. Ustaw **czas
   otwierania** na tyle, ile potrzebuje najwolniejszy siłownik w domu: termiczne 3 do 5 minut. 0
   albo 1 wystarcza tylko tam, gdzie każdy przekaźnik steruje napędem, który otwiera w kilka sekund.
   Opóźnienia włączenia w VT nie trzeba do tego ustawiać, ale dłuższe się liczy. Cykle VT powinny
   mieć 10 minut lub więcej.
7. Ustaw, **jak VT woła kocioł**. Ma to znaczenie także przy samym alarmie.
   - **Wszystkie pokoje na przekaźnikach: według liczby urządzeń.** Według mocy VT woła dalej, gdy
     przekaźnik jest wyłączony, a wszystkie zawory zamknięte. Alarm przychodzi wtedy często i limit
     często wstrzymuje. W naszych symulacjach alarm przychodził przy progu mocy od 350 do 1000 W
     średnio 6 do 20 razy dziennie, a według liczby rzadziej niż raz dziennie.
   - **W domu są zawory w procentach, same albo obok przekaźników: według mocy.** Według liczby alarm
     przychodził średnio 1 do 6 razy dziennie, a w najgorszej próbie 20 razy. Według mocy zależy to od
     progu. Przy bardzo niskim, 350 W, przychodził mniej więcej raz dziennie lub rzadziej w domach
     z pięcioma i więcej pokojami, a 5 do 18 razy w domach z trzema. Przy 2000 W, czyli około 15 %
     mocy wszystkich pokoi w tych domach, nie było go prawie wcale.
   - **Jak wysoki próg mocy:** powyżej mocy małych pokoi, ale poniżej mocy pokoju, który ma umieć
     ogrzać się sam. Gdy pokoje wołały razem, przy 2000 W były tak samo ciepłe. Mały pokój, który ma
     być cieplejszy od reszty, już nie. Łazience ustawionej na 24 °C brakowało średnio około 0,6 °C
     zamiast 0,2 °C. W łagodne dni czekała na inne pokoje nawet 8 godzin. Sam taki pokój nie dostanie
     ciepła wcale. Gdy limit jest włączony, możesz zamiast tego oznaczyć taki pokój, a
     próg zostawić poniżej jego mocy
     ([Pokoje za małe na samodzielne grzanie](#pokoje-za-małe-na-samodzielne-grzanie)).
   - **Gdy decyduje Zone Boiler Demand** (wymaga VT 13.1 lub nowszego), progi VT znaczą mniej:
     w symulacjach alarmu wtedy prawie nie było.
8. Zapisz i przez kilka dni patrz na wynik: czujnik **Grzanie wstrzymane**
   ([niżej](#czujnik-grzanie-wstrzymane)), dziennik i to, czy jakiś pokój czeka na ciepło.

Przykład z wymyślonymi liczbami: mieszkanie ma pięć pokoi z zaworami w procentach i SmartPI w
każdym. Łazienka musi móc wołać sama, a jej zawór otwiera się do 100 %. Pozostałe zawory otwierają
się najwyżej do 60 %. Suma startu to więc 40 %: mieści się w 30 do 50 % z kroku 3 i jest poniżej
tego, ile może otworzyć każdy pokój. Suma stopu to 20 %, połowa z 40, i co najmniej 10 poniżej.
Czekanie to 2 minuty. Dwa wołające pokoje, każdy po 20 %, dają 40 i kocioł rusza. Jeśli otwarcia
spadną razem do 15 % i zostaną tak przez 2 minuty, grzanie się wyłącza. Gdyby zawór łazienki mógł
otworzyć się tylko do 30 %, suma startu 40 zostawiłaby ją w chłodzie, gdy woła sama: formularz
wymienia taki pokój.

Wołania przeciwmrozowe też są wstrzymywane, ale nie dla pokoju, który może zdjąć limity blisko
zamarzania ([Blisko zamarzania](#blisko-zamarzania-kiedy-limity-nie-obowiązują)). Pokój, któremu na to
nie pozwolono, a który nigdy nie osiągnie sumy startu, nie dostanie ciepła od tego kotła. Trzymaj więc
sumę w granicach tego, co taki pokój może otworzyć. Niska suma chroni mniej, a wysoka może zostawić
mały pokój bez ciepła.

#### Pokoje za małe na samodzielne grzanie

Otwarty przekaźnik liczy się jako 100, więc sam osiąga każdą sumę startu. Jeden grzejnik w łazience na
przekaźniku może wtedy sam uruchomić kocioł, choć odbiera dużo mniej ciepła, niż kocioł daje. Taki pokój
możesz oznaczyć, na przekaźniku albo z zaworem w procentach. Kocioł nie grzeje wtedy dla niego samego:
czeka, aż otwarte będą też inne pokoje.

**Gdzie to się ustawia.** W zakładce **Pokoje i limity**, zaraz po **Trybie sterowania**. Zakładka
pokazuje się, gdy w **Trybie sterowania** zapisano **Tak, blokada i alarm**. Potrzebny jest więc
Versatile Thermostat 14. Są w niej dwie listy, z polem wyboru przy każdym pokoju, według jego nazwy:

- **Pokoje za małe na samodzielne grzanie** — na początku pusta. Gdy żaden pokój nie jest zaznaczony,
  nic się nie zmienia. Do wyboru są pokoje, które podają otwarcie zaworów, oprócz tych poza kotłem
  celowo. Formularz odrzuca listę, która nie zostawia żadnego innego takiego pokoju: grzanie nigdy by
  nie ruszyło.
- **Nie respektuj limitów poniżej 7 °C** — druga lista, dla
  [zamarzania](#blisko-zamarzania-kiedy-limity-nie-obowiązują). Nie oferuje też pokoju ustawionego jako
  celowo poza kotłem: taki pokój nigdy nie zdejmuje limitów.

Gdy Versatile Thermostat startuje albo się przeładowuje, nie przekazał jeszcze swoich pokoi. Zakładka
mówi to wtedy: otwórz ustawienia ponownie za chwilę. Przy pierwszej konfiguracji wyboru „Tak,
blokada i alarm” nie da się zapisać, więc zakładki nie ma w menu wcale. Zakładka jest taka sama na
poziomie prostym i zaawansowanym.

Przy **Nie, tylko alarm** obie listy nie idą za zmianą identyfikatora encji pokoju. Gdy wrócisz do
wstrzymywania grzania, sprawdź obie listy.

**Co robi oznaczenie.** Oznaczone pokoje razem liczą się najwyżej tyle, ile wszystkie pozostałe pokoje
razem. Gdy żaden inny pokój nie jest otwarty, liczą się 0.

- **Aby ruszyć**, inne pokoje muszą być otwarte co najmniej na połowę **Start od sumy**. Resztę mogą
  dodać pokoje oznaczone, o ile są dość otwarte.
- **Gdy kocioł grzeje**, oznaczony pokój dostaje ciepło razem z innymi. Gdy otwarcie innych pokoi spadnie
  poniżej połowy **Stop poniżej sumy**, oznaczony pokój sam nie utrzyma grzania. Grzanie staje po czasie z
  **Czekanie przed zatrzymaniem**. Nie staje wtedy po około 3 minutach: otwarty zawór oznaczonego pokoju
  to droga dla wody.

Przykład z wymyślonymi liczbami: suma startu to 50, suma stopu 25, a czekanie 10 minut. Łazienka jest na
przekaźniku i jest oznaczona, a czas otwierania przekaźnika już minął. Salon ma zawór w procentach.

| Łazienka | Salon | Suma | Kocioł |
|---|---|---|---|
| woła, jej przekaźnik jest włączony | zamknięty | 0 | czeka |
| jej przekaźnik jest włączony | otwarty na 10 % | 10 + 10 = 20 | czeka |
| jej przekaźnik jest włączony | otwarty na 25 % | 25 + 25 = 50 | rusza i oba pokoje dostają ciepło |
| jej przekaźnik jest nadal włączony | przymyka się do 12 % | 12 + 12 = 24 | staje po 10 minutach |

Przekaźnik łazienki to 100, ale liczy się tylko tyle, na ile otwarty jest salon: przy 25 % jest to 25, a
25 + 25 = 50. Łazienka czeka więc na salon. Bez oznaczenia liczyłaby się jako 100 i sama uruchomiłaby kocioł.

**Komu to pomaga i co kosztuje.** To opcja dla małego pokoju, który rzadko woła sam, bo zwykle wołają też
inne. Liczby pochodzą z naszych symulacji wymyślonych domów, a nie z prawdziwych:

- W domach z zaworami w procentach i jedną lub dwiema łazienkami na przekaźnikach kocioł nie palił już
  dla samej łazienki. Bez oznaczenia robił to średnio przez 6 do 11 minut dziennie. Liczba startów prawie
  się nie zmieniła.
- Łazience brakowało średnio 0,5 °C zamiast 0,2 °C, a w najgorszym domu 1,3 °C. W łagodne dni czekała
  nawet 8 godzin.
- W domu z trzema pokojami z ogrzewaniem podłogowym i dwiema łazienkami, które wołały przez dużą część
  dnia, obu oznaczonym łazienkom brakowało około 4 °C. **Nie oznaczaj pokoju, który często woła sam.**
- **Gdy inne pokoje są wyłączone, na przykład latem, oznaczona łazienka nie dostaje ciepła wcale.** Nie ma
  na to limitu czasu.

**Blisko zamarzania:** gdy pokój zdejmuje limity, żadne oznaczenie się nie liczy. Przełącznik dla
każdego pokoju jest w następnej części ([Blisko zamarzania](#blisko-zamarzania-kiedy-limity-nie-obowiązują)).

**Kiedy oznaczenie się nie liczy.** Limit działa wtedy tak, jakby żaden pokój nie był oznaczony:

- nie został żaden inny pokój, który podaje otwarcie, na przykład dlatego, że takie pokoje usunięto.
  Nie czeka się też na pokój, którego VT nie uruchomił albo który jest w VT wyłączony jako encja. Tylko
  przez pierwsze 10 minut po starcie wtyczki jeszcze się na niego czeka;
- inny pokój prosi o ciepło, a jego zaworu nie da się odczytać albo nigdy nie podaje on otwarcia, albo nie
  da się odczytać drogi obiegu. Inaczej zablokowany byłby cały dom, choć oznaczony pokój jest otwarty.

**Co widać, gdy pokój czeka.**

- **Stan sterowania**, **Wezwanie do grzania**, **Nie daje ciepła** i **Grzanie wstrzymane** podają powód
  **Pokój za mały na samodzielne grzanie czeka na inne** (`small_rooms_wait`), gdy grzanie
  wstrzymuje samo oznaczenie. Gdy i bez oznaczenia otwarte jest za mało albo wszystko jest zamknięte,
  powodem jest **Za mało otwartych zaworów**.
- W **Grzanie wstrzymane** `openings_sum` wynosi 0, gdy otwarte są tylko oznaczone pokoje, także obok
  włączonego przekaźnika. To nie usterka. Przy powodzie **Za mało otwartych zaworów**, a także gdy nie da się odczytać zaworu, oznaczone pokoje
  liczą się w niej w pełni.
- Na stronie Smart Boiler mówią to słowami, bez liczb, wiersz stanu, rysunek i karta **Otwarte zawory**.
- Dziennik mówi o tym dopiero po 30 minutach. Taki pokój woła i przestaje w każdym cyklu VT i zapełniłby
  dziennik. Krótsze czekanie widać w historii **Grzanie wstrzymane**.
- Zgłoszenie naprawy nie przychodzi, choćby pokój czekał bardzo długo: po to jest oznaczenie.
  Zgłoszenie **Pokoje od godziny czekają na ciepło** nigdy nie wymienia oznaczonego pokoju.

**Co wtedy zrobić.** Nic, jeśli pokój może poczekać: ciepło przyjdzie, gdy otworzą się inne pokoje. Jeśli
czeka za często albo za długo, usuń go z listy. Będzie wtedy znowu mógł sam uruchomić kocioł.

**Oznaczenie czy próg mocy VT?** Próg VT potrafi prawie to samo
([krok 7](#start-dopiero-przy-otwartych-zaworach)):

- **Próg wystarcza**, gdy VT woła według mocy, a próg jest powyżej mocy małego pokoju. VT nie woła wtedy
  dla samego tego pokoju. W symulacjach wynik był prawie taki sam. Nie trzeba do tego ani VT 14, ani
  blokady. Co to kosztuje, mówi krok 7. Blisko zamarzania VT nie woła dla tego pokoju samego, więc nie
  ma wezwania, które mogłoby zdjąć limity.
- **Oznaczenie jest właściwe**, gdy wszystkie pokoje są na przekaźnikach, bo VT woła wtedy według liczby.
  Z oznaczeniem próg VT może też zostać poniżej mocy małego pokoju: VT wtedy woła dla niego, a blisko
  zamarzania przełącznik tego pokoju przepuszcza to wezwanie. To nie jest ochrona przed mrozem, ta
  zostaje przy VT.

**Czego oznaczenie nie zmienia.** Alarm braku przepływu przychodzi tak jak przedtem, blokada przy
nieczytelnym zaworze też, z wyjątkiem zamarzania. Wtyczka nie zapisuje z tego powodu niczego innego do
kotła ani do zaworu.

#### Blisko zamarzania: kiedy limity nie obowiązują

Pokój, któremu bliskie jest zamarznięcie, może zdjąć limity: **ani limit otwartych zaworów, ani
oznaczenie „za mały na samodzielne grzanie” nie wstrzymuje wtedy grzania**. To wybór dla każdego pokoju,
w zakładce **Pokoje i limity**, na liście **Nie respektuj limitów poniżej 7 °C** (liczby są w jednostce Home
Assistanta).

**Co robi ten przełącznik.** Limity nie obowiązują, gdy choć jeden zaznaczony pokój spełnia wszystkie trzy warunki:

- jest blisko zamarzania: odczyt poniżej 7 °C, i tak zostaje, aż odczyt wyniesie 9 °C lub więcej. Równo
  7,0 °C nie jest poniżej. Dwa stopnie różnicy sprawiają, że limity nie włączają się i nie wyłączają
  z ostatnią cyfrą termometru;
- **prosi o ciepło**: pokój wyłączony w VT, z otwartym oknem albo na swojej wartości zadanej nie dostaje
  wody, cokolwiek zrobi kocioł, więc zdjęcie limitów nikomu by nie pomogło;
- **jego własny zawór nie jest na pewno zamknięty**. Zawór na 5 % lub mniej albo w położeniu zamkniętym według VT
  liczy się jako zamknięty. Zawór otwarty, zawór, którego nie da się odczytać, i przekaźnik włączony, który
  jeszcze się otwiera, liczą się jako droga dla wody. Za zaworem mieszającym zamkniętym dla bezpieczeństwa
  takiej drogi nie ma. Dla pokoju bez drogi limity zostają, i blokada też. Przekaźnik włączony, który
jeszcze się otwiera, też zdejmuje limity: start czeka wtedy, aż się otworzy, i samo to nie utrzymuje
palenia.

Wystarczy jeden taki pokój. Na początku wszystkie pokoje są zaznaczone, więc działa to od razu po
zapisaniu blokady. Pokój, który dodasz później, jest zaznaczony.

Zimny pokój na przekaźniku, który jest włączany za każdym razem na krócej, niż zawór potrzebuje na
otwarcie, nie dostaje wody, więc nie utrzymuje palenia. Przekaźnik, który dopiero się otwiera,
odkłada zatrzymanie najwyżej o jeden czas otwierania (3 minuty, o ile nie ustawisz innego). Jeśli do
końca czekania nie otworzył się zawór żadnego zimnego pokoju, grzanie staje najpóźniej o jeden czas
otwierania później, także gdy przekaźniki kilku pokoi włączają się na zmianę. Rusza znów, gdy tylko
któryś z nich się otworzy.

**Po restarcie.** Wtyczka nie pamięta przez start, że pokój był blisko zamarzania. Po restarcie albo
zapisie ustawień pokój o temperaturze od 7 do 9 °C nie jest blisko zamarzania, dopóki znów nie
pokaże poniżej 7 °C. Poniżej 7 °C nic nie przepada.

**Czego to nie robi.** **Smart Boiler nie chroni przed zamarznięciem; o to dba Versatile Thermostat albo
Zone Boiler Demand.** Przełącznik tylko przepuszcza wezwanie, które już jest. Nigdy sam nie uruchamia
grzania. Gdy nikt nie woła, nic nie robi. Zostają bez zmian: najkrótsza przerwa po grzaniu, odcięcie
zewnętrzne, tryb VT „Zatrzymany”, własna usterka kotła, zawór mieszający zamknięty dla bezpieczeństwa
i alarm braku przepływu. Gdy każdy zawór jest na pewno zamknięty, kocioł nadal nie rusza.

**Co kosztuje.** Blisko zamarzania kocioł może dostać polecenie grzania przy zaworze otwartym tylko na
kilka procent. Dostaje wtedy za mało wody, robi się gorący i często startuje. To Twój wybór, gdy
zostawiasz pokój zaznaczony. Pamiętaj też:

- **Alarm braku przepływu milczy pośrodku.** Przychodzi tylko, gdy wszystkie zawory są na 5 % lub mniej.
  Niektóre zawory nie przepuszczają wody do około 22 %. Między około 5 a 22 % nic więc nie ostrzega.
- **Kiedy limity wracają.** Gdy żaden zaznaczony pokój nie jest już blisko zamarzania i nie prosi o
  ciepło, limity liczą się znowu od razu. Palenie w toku nie jest wtedy ucinane: trzyma je, jak zawsze,
  suma poniżej sumy stopu po czasie oczekiwania.

**Które pokoje odznaczyć.**

- Pokoje stale zimne, na przykład garaż albo piwnicę. Zdejmowałyby limity przez całą zimę.
- Pokoje na presecie mrozu VT. To domyślnie 7 °C, więc taki pokój nigdy nie dojdzie do 9 °C i zdejmowałby
  limity przy każdym swoim wezwaniu, całą zimę.

**Termometr, który zawodzi.** Liczy się tylko prawdziwy odczyt. Restart albo krótki czas w trybie
bezpieczeństwa VT nie ukrywa zimnego pokoju: pomiar VT sprzed mniej niż godziny nadal się liczy. Gdy
termometru nie ma, wtyczka trzyma to, co wiedziała, przez godzinę. Potem pokój nie jest już blisko
zamarzania i limity wracają. Termometr, który zawiesił się na starej wartości, jest brany za dobry, dopóki
VT go za taki uważa, jak w całej wtyczce.

**Blokada.** Blisko zamarzania kończy się dla pokoju, który może zdjąć limity, a z nią jej alarm, także
gdy VT nie woła: limit niczego wtedy nie wstrzymuje, a to, że VT nie woła, jest sprawą VT. Dla pokoju,
który limitów nie zdejmuje, zgłoszenie nadal mówi **Grzanie zablokowane, a w pokoju jest blisko zera**
([Blokada](#blokada-nie-da-się-odczytać-zaworu)).

**Co widać.**

- **Grzanie wstrzymane**, atrybut `limits_lifted_by`: termostaty pokoi, które teraz zdejmują limity.
  Lista jest pusta, gdy żaden nie zdejmuje ([Czujnik Grzanie wstrzymane](#czujnik-grzanie-wstrzymane)).
- Strona Smart Boiler: karta **Otwarte zawory** mówi „Limity teraz nie obowiązują: blisko zamarzania”, z
  pokojami i sumą. Obok nie ma sumy startu ani stopu.
- Diagnostyka: `limits_lifted_by` i `near_freezing`, pokoje blisko zamarzania, niezależnie od tego, czy
  mogą zdejmować limity.
- Narzędzia asystentów: narzędzie stanu podaje `limits_lifted_by`, a narzędzie pokoi podaje przełącznik
  każdego pokoju ([4.15](#415-asystenci-ai-mcp)).

Przykład z wymyślonymi liczbami. W domu są łazienka, salon i garaż. Suma startu to 50 %. Garaż jest
odznaczony, pozostałe zaznaczone. W nocy salon spada do 6,5 °C i prosi o ciepło. Jego zawór jest otwarty
na 10 %, więc nie jest zamknięty. VT woła. Suma wszystkich otwarć to 10 %, daleko poniżej 50, a kocioł
grzeje. Grzeje, aż salon pokaże 9 °C. Gdy garaż spadnie do 3 °C i zawoła sam, limity dla niego obowiązują:
czeka na sumę i nie dostaje ciepła od razu.

#### Blokada: nie da się odczytać zaworu

Zawór, którego otwarcie nie jest znane, liczy się jako zamknięty. To ostrożna zasada dla kotła.
Ale gdy pokój, który prosi o ciepło, ma taki zawór, a suma nie wystarcza, grzanie jest wstrzymane
i zostaje wstrzymane: **bez limitu czasu**. Wstrzymanie kończy się samo, gdy
otwarcie da się odczytać, a suma wystarcza, albo gdy inne zawory razem osiągną sumę startu, albo
gdy żaden taki pokój już nie prosi. Blisko zamarzania kończy się też dla pokoju, który może zdjąć limity
([Blisko zamarzania](#blisko-zamarzania-kiedy-limity-nie-obowiązują)). To osobne wstrzymanie, zwane
blokadą, pokazywane z własnym powodem.

Gdy suma osiągnęłaby sumę startu, jeśli każdy włączony przekaźnik policzyć w pełni, blokady nie ma:
przekaźnik jeszcze się otwiera, a start tylko czeka.

- **Alarm i zgłoszenie naprawy.** Gdy blokada trwa 2 minuty, włącza się czujnik binarny
  **Grzanie zablokowane: nie da się odczytać zaworu**. Po starcie nie przychodzi wcześniej niż po
  10 minutach. Pojawia się zgłoszenie naprawy i zdarzenie `vtherm_smart_boiler_valve_lock` (`type`
  to `start` albo `end`). Pola zdarzenia to `entry_id`, `type`, `rooms`, `valves`, `circuits`,
  `sum` i `limit` (suma startu). Zgłoszenie wymienia
  pokoje bez ciepła, zawory i przekaźniki, których nie da się odczytać, obiegi, których drogi nie
  da się odczytać, sumę teraz i sumę potrzebną. Ma własne słowa, gdy w pokoju jest blisko zera, a pokój
  nie zdejmuje limitów (**Grzanie zablokowane, a w pokoju jest blisko zera**).
- **Kiedy alarm gaśnie.** Gdy wszystko, co wymienia, da się odczytać przez 2 minuty bez przerwy, albo
  gdy blokada minęła na 10 minut.
  Gaśnie też, a z nim zgłoszenie, gdy tylko wtyczka puszcza kocioł: po wyłączeniu sterowania albo
  oddaniu kotła, na przykład działającemu termostatowi, gdy żaden pokój nie odpowiada od 10 minut.
- **Gdy pokój zdejmuje blokadę.** Gaśnie też, gdy pokój blisko zamarzania zdejmie blokadę, także gdy VT nie woła. Gdy zimny pokój na
  przekaźniku zdejmuje limity na zmianę z cyklem VT, alarm może zostać włączony, choć kocioł w
  przerwach grzeje; gaśnie dziesięć minut po blokadzie.
- **Najpierw sprawdź urządzenie.** Sprawdź baterię, łącze radiowe i samo urządzenie. Gdzie się
  da, otwórz zawór ręcznie. Gdy da się go odczytać, a zawory są dość otwarte, grzanie wraca samo.
- **Wyjście.** Zgłoszenie ma przycisk potwierdzenia: **Wyłączyć limit otwartych zaworów?** Jego
  strona mówi, z czego rezygnujesz: grzanie ruszy, gdy tylko VT zawoła, także przy zbyt mało
  otwartych zaworach, a kocioł może dostać za mało wody, pracować gorąco i często startować. Działa
  w ciągu sekund, a limit zostaje wyłączony, dopóki w ustawieniach, w **Start dopiero przy otwartych
  zaworach**, nie wybierzesz znowu **Tak, blokada i alarm**. Alarm braku przepływu zostaje. Przycisk
  nie pomaga przy zaworach, które VT reguluje sam: nie woła ich, gdy nie może ich odczytać.
  Zamknięcie okna zostawia limit.
- **Ostrzeżenie przed blokadą.** Zawór albo przekaźnik, którego nie da się odczytać przez 10
  minut, dostaje własne zgłoszenie naprawy, **Nie da się odczytać zaworu**, niezależnie od tego,
  czy jego pokój teraz prosi o ciepło. Zawór, który już wymienia alarm **Grzanie zablokowane: nie da
  się odczytać zaworu**, nie dostaje własnego zgłoszenia. Żadne nie przychodzi, gdy sterowanie nie
  ustawia grzania kotła.
- **Długie czekanie.** Wtyczka może wstrzymywać grzanie przez godzinę, gdy ten sam pokój prosi o
  ciepło i jest o 1 K lub więcej poniżej wartości zadanej. Zgłoszenie naprawy **Pokoje od godziny
  czekają na ciepło: za mało otwartych zaworów** wymienia wtedy te pokoje. Mówi, co pomaga: najpierw
  zająć się zaworem, którego nie da się odczytać, albo obniżyć sumę startu, albo dać pokojowi większe
  otwarcie w VT, albo wybrać **Nie, tylko alarm**. Pokój oznaczony jako za mały na samodzielne
  grzanie nigdy nie jest wymieniany
  ([Pokoje za małe na samodzielne grzanie](#pokoje-za-małe-na-samodzielne-grzanie)).
  Wtyczka wykrywająca awarię grzania pokoju czyta udział i temperaturę pokoju,
  nie to wstrzymanie: może uznać długo wstrzymywany pokój za zepsuty, a VT zatrzyma wtedy tam Auto-TPI.
- **Gdy wtyczka zostanie wyładowana albo usunięta,** jej wstrzymanie kończy się, a kocioł jest
  oddawany. Termostat albo własne sterowanie kotła może wtedy grzać przy zamkniętych zaworach.
- **Włącz „dostępność”.** Zawór radiowy, który zamilkł, często zachowuje w Home Assistancie ostatnią
  wartość, więc nikt nie zauważa, że zniknął. W integracji, która dostarcza Twoje zawory (w sieci
  Zigbee jest to jej ustawienie dostępności), włącz dostępność, aby utracony zawór pokazywał się
  jako niedostępny. Inaczej limit uzna starą wartość za prawdę.

#### Pokoje, które nie podają otwarcia

Pokój, którego głowica jest zwykłą encją klimatu, a nie zaworem regulowanym przez VT w procentach
ani przekaźnikiem, nie podaje otwarcia. Wtyczka nie może stwierdzić, czy woda może przez niego
płynąć, więc nie liczy się wcale. Wołając sam, taki pokój nie dostaje ciepła, dopóki limit jest
włączony. Inne pokoje, których zawory są dość otwarte, uruchamiają kocioł i wtedy grzeje też on.
Zgłoszenie naprawy **Grzanie zablokowane: pokój nigdy nie podaje, jak otwarte są jego zawory** mówi
to, z tym samym wyjściem, i kieruje do ustawień, a nie do integracji. Alarm zachowuje swoją nazwę.
Co zrobić: wybrać **Nie, tylko alarm** albo zmienić taki pokój na głowicę, której otwarcie VT
reguluje w procentach, albo na przekaźnik.

Taki pokój nie pozwala też przyjść alarmowi braku przepływu, i to w całym domu: może być otwarty, a
wtyczka tego nie wie.

#### Obieg z własną drogą dla wody

Obieg prowadzony przez inną automatykę i proszący przez encję (na przykład zasobnik ciepłej wody
albo nagrzewnica) ma drogę dla wody, której wtyczka nie widzi: jego zawór nie jest wśród zaworów
pokoi. Domyślnie jest więc wstrzymywany tak jak pokoje i czeka na otwarcie zaworów: zasobnik
zostaje zimny, gdy zawory pokoi są zamknięte. Najkrótsza przerwa wstrzymuje taki obieg też. W
**Obiegach**, w formularzu obiegu:

- Zaznacz **Ma własną drogę dla wody**, gdy jego zawór na pewno jest otwarty, kiedy prosi. Jego
  prośba omija wtedy limit i kocioł grzeje dla niego od razu. Pokoje nadal potrzebują sumy startu
  do własnego startu.
- Możesz też wskazać **Jego droga jest otwarta**: `binary_sensor`, `switch`, `input_boolean` albo
  `valve`. Prośba przechodzi wtedy tylko, gdy jest włączony albo otwarty. Cokolwiek innego, także
  „otwiera się”, nie jest otwarte. Gdy nie da się go odczytać, prośba czeka, a alarm blokady
  wymienia obieg.

Obieg, który prosi tylko przez swoje pokoje, nie ma tego zaznaczenia i nie omija limitu.

Gdy zaznaczony obieg prosi, a jego droga nie jest zamknięta, alarm braku przepływu też nie jest
oceniany: woda ma drogę.

#### Czujnik Grzanie wstrzymane

Gdy sterowanie jest ustawione, czujnik binarny **Grzanie wstrzymane**
(`binary_sensor.boiler_heating_held` dla wpisu o nazwie „Boiler”) pokazuje, czy sama wtyczka
wstrzymuje ciepło. Jest wszędzie tam, gdzie sterowanie jest ustawione, także gdy nie jest włączona
żadna opcja, która wstrzymuje ciepło: wtedy jest wyłączony. Może go czytać każda automatyzacja
i wtyczka ([4.16](#416-dlaczego-nie-ma-ciepła-dla-automatyzacji-i-innych-wtyczek)).

- **Włączony:** gdyby VT teraz zawołał, ciepło by nie przyszło, bo wtyczka je wstrzymuje: najkrótsza
  przerwa, za mało otwartych zaworów, pokój za mały na samodzielne grzanie, który czeka na inne, zawór,
  którego nie da się odczytać, albo odcięcie zewnętrzne. Także wtedy, gdy wołałyby już tylko zawory
  trzymane otwarte dla pompy. Nie patrzy, czy VT woła, ani na płomień.
- **Wyłączony:** nic nie jest wstrzymywane. Także gdy tylko przekaźnik jeszcze się otwiera, gdy
  kocioł grzeje z sumą między sumą stopu a sumą startu, przy sterowaniu wyłączonym albo oddanym
  kotle i przy usterce kotła.
- **Niedostępny:** wtyczka nie wie: przed pierwszym krokiem po starcie, po kroku, który się nie
  udał, i gdy sterowanie czeka na dane.

Atrybuty:

- `reason`: `least_pause`, `valves_too_closed`, `small_rooms_wait`, `valves_not_known` dla blokady,
  `outdoor_cutoff` albo `only_held_valves`; brak przy wyłączonym;
- `may_start`: czy grzanie ruszyłoby teraz, gdyby VT zawołał; `false` także przy usterce kotła, gdy
  przekaźnik jeszcze się otwiera i do końca najkrótszej przerwy; brak przy sterowaniu wyłączonym albo oddanym kotle;
- `start_above` i `stop_below`: obie sumy; brak, gdy limit jest wyłączony;
- `openings_sum`: suma teraz, zaokrąglona w dół, więc nigdy nie wygląda jak suma startu, gdy
  wtyczka jeszcze czeka. Przy `small_rooms_wait` oznaczone pokoje liczą się w niej tylko tyle, ile
  pozostałe, więc może wynosić 0 obok włączonego przekaźnika. Przy `valves_too_closed` i
  `valves_not_known` liczą się w pełni;
- `openings_not_known`: ile zaworów liczy się jako 0, bo nie da się ich odczytać;
- `limits_lifted_by`: encje klimatu pokoi, które teraz zdejmują limity, bo są
  [blisko zamarzania](#blisko-zamarzania-kiedy-limity-nie-obowiązują); pusta lista, gdy żaden nie
  zdejmuje; brak, gdy czujnik niczego nie wie.

Czujnik to nie „kocioł może ruszyć”: gdy kocioł grzeje z sumą między obiema, pracuje dalej.

**Nie daje ciepła** jest włączony podczas wstrzymania, gdy pokój woła albo prosi. Jego powody to
**Najkrótsza przerwa po grzaniu: kocioł czeka** (`least_pause`), **Za
mało otwartych zaworów** (`valves_too_closed`), **Pokój za mały na samodzielne grzanie czeka na inne**
(`small_rooms_wait`) albo **Nie da się odczytać zaworu: grzanie
zablokowane** (`valves_not_known`). Ciepło wtedy nie przychodzi. Wyłączony sprawiłby, że SmartPI
uczyłby się z ciepła, które nie przyszło ([Nie daje ciepła](#nie-daje-ciepła)). Cena: SmartPI
poprawia się trochę wolniej, a sam pokój osiąga sumę startu później. Nie włącza się, gdy tylko
przekaźnik jeszcze się otwiera: czas otwierania jest częścią każdego startu. Zaraz po
wstrzymaniu zostaje włączony przez opóźnienie włączenia w VT, aż ciepło przyjdzie. Przy
`only_held_valves` zostaje wyłączony: żaden pokój nie czeka wtedy na ciepło.

**Wezwanie do grzania** podaje jako powód wyłączenia **Najkrótsza przerwa po grzaniu: kocioł
czeka**, **Za mało otwartych zaworów**, **Nie da się
odczytać zaworu: grzanie zablokowane**, **Zawór jeszcze się otwiera** albo **Wołają już tylko zawory
trzymane otwarte dla pompy**. Przy oznaczonych pokojach podaje **Pokój za mały na samodzielne grzanie
czeka na inne**. Wstrzymanie wtyczki jest nazwane, gdy VT by wołał albo prosi wstrzymany obieg. Blokada jest
nazwana zawsze.

#### Co jest mówione VT

Versatile Thermostat 14 pyta jedną wtyczkę, czy jego kocioł centralny może grzać. Gdy wtyczka
wstrzymuje ciepło (**Grzanie wstrzymane** włączone), odpowiada „nie”, a pomocnik VT zostaje
wyłączony. Nigdy nie mówi „tak”, a poza tym zostawia decyzję progom VT. VT czeka wtedy po
wstrzymaniu od nowa swoje opóźnienie włączenia, a Auto-TPI z VT nie uczy się z cykli, które nie
dały ciepła. W najkrótszej przerwie mówi „nie”, aż do chwili o jedno opóźnienie włączenia VT przed jej końcem.

- **Jedno miejsce.** VT ma jedno takie miejsce. Wtyczka je zajmuje, gdy sterowanie jest ustawione,
  włączony jest limit, odcięcie zewnętrzne, najkrótsza przerwa albo **Trzymaj ostatnie zawory
  otwarte do zatrzymania pompy**, a Zone Boiler Demand nie jest ustawiony i włączony. Ostatnia opcja
  nie liczy się obok obejścia, bo nic tam nie robi. Trzecia wtyczka, która chce to miejsce, jest przez
  VT odrzucana. Odcięcie zewnętrzne jest domyślnie włączone, więc w większości domów z VT 14 to Smart
  Boiler ma to miejsce.
- **Z Zone Boiler Demand** to ta wtyczka mówi VT, a Smart Boiler zwalnia miejsce, gdy Zone Boiler
  Demand się pojawia albo jest włączany. Wskaż czujnik **Grzanie wstrzymane** w jego ustawieniach,
  jeśli to oferuje. Bez tego kocioł jest mimo wszystko wstrzymywany, ale pomocnik VT może zostać
  włączony, a Auto-TPI może uczyć się z cykli bez ciepła.
- **Miejsce zajmuje inna wtyczka:** tak samo; wtyczka wstrzymuje kocioł i nie mówi tego VT. Plik
  diagnostyczny mówi, kto mówi VT.
- **VT starszy niż 14** nie pyta żadnej wtyczki, więc nic nie jest mu mówione, a limit nie jest tam
  oferowany. Czujnik **Grzanie wstrzymane** jest także przy takim VT.

#### Najkrótsza przerwa po grzaniu

Kocioł z przekaźnikami albo z ogrzewaniem podłogowym może ruszyć znów krótko po zatrzymaniu. Każdy
start kosztuje gaz i zużywa kocioł. **Najkrótsza przerwa po grzaniu** sprawia, że kocioł czeka
ustawiony czas po zatrzymaniu grzania. Jest domyślnie wyłączona.

- **Co robi.** Przerwa liczy się od kroku, w którym wtyczka wyłącza grzanie, z dowolnego powodu:
  „wyłączone” z VT, limit otwartych zaworów, odcięcie zewnętrzne, tryb VT „Zatrzymany”, usterka
  kotła albo obieg, który przestaje prosić. Nie liczy się od zgaśnięcia płomienia. Dopóki trwa,
  nic nie rusza: żaden pokój, żadne wezwanie w mróz, żaden obieg, także zaznaczony i zasobnik.
- **Czego nie rusza.** Nigdy nie zatrzymuje grzania, które trwa. Ciepła woda, którą kocioł grzeje
  sam, idzie dalej, a przerwa liczy się pod nią. Zawory mieszające nie zamykają się dla niej.
  Oddanie kotła nie jest zatrzymaniem. Restart zachowuje resztę przerwy, ale nie wtedy, gdy w jej
  trakcie kocioł został oddany: gdy wyłączysz sterowanie albo gdy wtyczka sama odda kocioł po błędzie
  lub utracie łączności z kotłem. Kocioł może wtedy wystartować jeszcze raz, najwyżej 10 minut
  wcześniej.
- **Co kosztuje.** Pokoje dłużej czekają na ciepło, także w mróz. Zasobnik czeka do 10 minut.
  Klimakonwektory już w trakcie przerwy dmuchają chłodnym powietrzem: zostaw przy nich 3 minuty
  albo nie włączaj tej opcji. Wiele kotłów i tak czeka po paleniu: producenci podają od 2,5 do 5
  minut fabrycznie. Sprawdź więc najpierw, ile czeka sam kocioł. Przerwa nie zastępuje limitu otwartych zaworów,
  ani odwrotnie.
- **Gdzie i jak długo.** W ustawieniach, **Tryb sterowania**, na poziomie zaawansowanym: zaznacz
  **Najkrótsza przerwa po grzaniu** i ustaw **Długość przerwy**, od 3 do 10 minut, 5 po
  włączeniu. Jest dostępna z VT 14 albo tam, gdzie jest już włączona. Pierwsza konfiguracja o nią nie
  pyta: znajdziesz ją potem w ustawieniach.
  Zacznij od 5 minut. Wydłuż o minutę, gdy starty zostają częste, a pokoje trzymają temperaturę.
  Wartość, której nie da się użyć, wyłącza przerwę i daje zgłoszenie naprawy **Ustawień najkrótszej
  przerwy nie da się użyć**; zapis je czyści.
- **Co widać.** **Grzanie wstrzymane** pokazuje powód `least_pause`. VT słyszy „nie” do chwili o
  jedno opóźnienie włączenia VT przed końcem przerwy, więc oba czekania kończą się razem. Czujnik
  gaśnie wtedy, `may_start` zostaje `false`, a ciepło czeka do końca przerwy. **Nie daje ciepła**
  jest włączone przez całą przerwę, gdy pokój woła, i przez opóźnienie VT zaraz po niej.
  **Wezwanie do grzania** i **Stan sterowania** mówią **Najkrótsza przerwa po grzaniu: kocioł
  czeka**. Gdy ktoś woła, a wstrzymuje kilka rzeczy, pokazany jest pierwszy powód z: usterka kotła, przerwa,
  limit otwartych zaworów, odcięcie zewnętrzne, własny powód VT. Strona mówi to w wierszu stanu,
  w **Kocioł teraz**, na rysunku i na karcie **Otwarte zawory**. Dziennik nie opisuje przerw: może
  ich być kilkadziesiąt dziennie, a analizy nie uczą się z ich luk.

#### Trzymaj ostatnie zawory otwarte do zatrzymania pompy

Po grzaniu pompa wielu kotłów pracuje jeszcze kilka minut, żeby odebrać ostatnie ciepło. Często
właśnie wtedy zamykają się ostatnie zawory w pokojach. Pompa tłoczy wtedy na zamknięte zawory. Z tą
opcją ostatnie zawory zostają otwarte, aż pompa stanie, a potem zamyka je Smart Boiler. Jest
domyślnie wyłączona. Tylko w tym przypadku Smart Boiler zapisuje coś do zaworu pokoju.

**Czy jest potrzebna?** Tylko gdy kocioł nie ma obejścia, a jego pompa pracuje jeszcze przy wszystkich
zaworach zamkniętych. Może być wtedy słychać pompę albo rury. Albo po zgaśnięciu płomienia przychodzi
alarm **Brak przepływu: zawory zamknięte, pompa pracuje**. Jeśli nic z tego się nie dzieje, zostaw ją
wyłączoną.

**Co się dzieje, krok po kroku:**

1. VT chce zamknąć jeden z ostatnich otwartych zaworów, gdy palnik pali dla pokoi albo trwa wybieg
   pompy po tym paleniu.
2. Smart Boiler zostawia zawór tak, jak stoi. Nigdy nie otwiera zaworu ani nie otwiera go szerzej.
   Zawór otwarty tylko na kilka procent jest więc wąską drogą dla wody.
3. Czekanie kończy się z pierwszą z tych rzeczy: pompa stoi od minuty, inne zawory są wystarczająco
   otwarte albo minęło **20 minut** od końca grzania.
4. Smart Boiler sam zamyka zawór i po minucie sprawdza, czy odczyt mówi, że jest zamknięty. Jeśli
   nie, zamyka go jeszcze raz: po 1, 2, 5 i 10 minutach, a potem co pół godziny.

Gdy VT chce znów otworzyć zawór, otwiera się on od razu. Zawór jest zamykany od razu, gdy:

- pokój zostaje wyłączony albo zmienia się jego tryb, otwiera się w nim okno albo VT wyłącza go, żeby
  oszczędzić moc;
- w pokoju robi się o ponad 1 °C cieplej niż najwyższa wartość zadana z ostatnich 30 minut albo jego
  temperatura nie jest znana;
- kocioł grzeje ciepłą wodę albo zgłasza usterkę, trwa odcięcie zewnętrzne albo tryb centralny VT to
  „Zatrzymany”;
- kocioł grzeje inne pokoje albo obiegi: przy **Nie, tylko alarm** woła inny pokój albo prosi o to
  obieg prowadzony przez inną automatykę;
- nie da się odczytać ani palnika, ani pompy, ani przekaźnika;
- sterowanie jest wyłączone albo oddało kocioł.

**Których pokoi to dotyczy.** Tylko pokoi, których zawór VT reguluje w procentach: „over climate” w VT
z bezpośrednim sterowaniem zaworem. Ich obieg musi być zasilany prosto z kotła albo stać za
zaworem mieszającym o stałym ustawieniu. Nigdy nie trzymają otwartego zaworu:

- pokoje na przekaźniku, pokoje prowadzone przez VT jako „over valve” i pokoje „over climate”, w
  których głowica reguluje się sama;
- pokoje za zaworem mieszającym, który prowadzi wtyczka, na obiegu, który miesza sam kocioł, albo na
  obiegu prowadzonym przez inną automatykę;
- pokoje poza kotłem celowo;
- zawór wspólny dla dwóch termostatów.

Formularz wymienia pokoje, które pomija.

**Czego wymaga:**

- **Versatile Thermostat 14 lub nowszy.** Przy starszym VT opcja nie jest pokazywana i nic nie robi.
- **Sygnał Płomień**, chyba że kocioł przełącza przekaźnik. Bez niego Smart Boiler nie wie, że kocioł
  grzał, więc nie trzyma żadnego zaworu. Formularz to mówi.
- **Pompa pracuje pomaga.** Z tym sygnałem Smart Boiler widzi, kiedy pompa staje. Ufa mu dopiero, gdy
  choć raz zobaczy wybieg pompy po paleniu
  ([Przerwy, które kocioł robi sam](#przerwy-które-kocioł-robi-sam)). Do tego czasu, albo bez tego
  sygnału, zamyka zawory 5 minut po tym, jak palnik zgasł i grzanie się skończyło. To za wcześnie
  tam, gdzie wybieg pompy jest dłuższy.

**Razem ze Start dopiero przy otwartych zaworach.** Te dwie opcje pasują do siebie:

- Przy **Tak, blokada i alarm** trzyma otwarte tyle zaworów, ile trzeba, żeby otwarcia razem nie spadły
  poniżej **Stop poniżej sumy**.
- Przy **Nie, tylko alarm** działa rzadko: trzyma zawór tylko wtedy, gdy wszystkie inne zawory są
  zamknięte i żaden inny pokój nie woła. Obok pokoju, którego stan nie jest znany, nie trzyma żadnego.

**Co to daje w symulacji.** Tam, gdzie VT reguluje wszystkie zawory w procentach, praca pompy przy
zamkniętych zaworach spadła z najwyżej 17 minut dziennie do zera. Kocioł startował najwyżej raz
dziennie więcej i zużywał tyle samo ciepła. W domach, które mają też przekaźniki, pomogło to tylko
częściowo.

**Dla trzymanego zaworu kocioł nie pali.** Pokój, którego zawór jest tylko trzymany, nie woła. Gdy
nie woła żaden inny, grzanie staje jak przy „wyłączone” z VT. **Grzanie wstrzymane** pokazuje wtedy
powód `only_held_valves`, a VT słyszy „nie”. Zawór, który nie zamknie się w 10 minut, przestaje się
liczyć jako trzymany: od tej chwili zajmuje się nim alarm, a grzanie nie jest przez niego wstrzymywane.

**Czym to grozi.** Dopóki zawór jest trzymany, jego zamknięcie należy do Smart Boilera: VT uważa go
już za zamknięty.

- **Gdy Home Assistant w tym czasie nagle padnie, zawór zostaje otwarty** do następnego startu. Wtedy
  Smart Boiler go zamyka, chyba że VT go w międzyczasie otworzył. Jeśli do tego startu znikną pliki
  wtyczki, nikt nie zamknie zaworu i nic o tym nie powie: po awarii obejrzyj grzejniki.
- **Gdy wtyczka zostanie w tym czasie wyłączona albo usunięta,** najpierw zamyka zawór. Gdy zawór nie
  odpowiada, zostaje otwarty, aż poruszy go VT albo ktoś go zamknie, a zgłoszenie naprawy podaje jego
  nazwę.
- Do tego czasu grzejnik jest ciepły, gdy tylko kocioł grzeje, a w pokoju robi się trochę cieplej.
  Przy zwykłym trzymaniu pokój też dostaje trochę ostatniego ciepła.
- **Wtyczka przestaje pilnować zaworu**, którego od 10 minut nie ma w Home Assistancie, bo zmieniono mu
  nazwę albo usunięto jego urządzenie. Tak samo, gdy w tym czasie zmienisz termostat tak, że VT już tego
  zaworu nie reguluje: na przekaźnik, na własną regulację głowicy albo na inny zawór. Gdy odczyt nie mówi
  wtedy, że zawór jest zamknięty, wymienia go zgłoszenie naprawy **Zawór mógł pozostać otwarty**.

**To nie jest obejście.** Obejście albo sprzęgło hydrauliczne to nadal pewny sposób. Gdy zaznaczono
**Bypass lub sprzęgło hydrauliczne**, opcja nic nie robi, bo woda zawsze ma drogę.

**Jak to włączyć.** W ustawieniach, **Tryb sterowania**, na poziomie zaawansowanym, zaznacz **Trzymaj
ostatnie zawory otwarte do zatrzymania pompy**. Opcja pokazuje się tylko, gdy może działać w co
najmniej jednym pokoju. Przy pierwszej konfiguracji i podczas przeładowania VT pokoje nie są jeszcze
przekazane: formularz odmawia wtedy zaznaczenia, więc włącz opcję później. Gdy jest
włączona, a VT ma wersję 14 lub nowszą, widać ją zawsze, żeby dało się ją wyłączyć. Gdy nie może nic zrobić, bo jest obejście albo żaden pokój nie ma
pasującego zaworu, uwaga mówi dlaczego. Potem przez kilka dni patrz na czujnik i dziennik.

**Co widać:**

- Czujnik binarny **Zawór trzymany otwarty** (`binary_sensor.boiler_valve_held_open` dla wpisu o
  nazwie „Boiler”): włączony, gdy zawór jest trzymany, i do chwili, gdy odczyt mówi, że jest zamknięty,
  najwyżej 10 minut od pierwszego polecenia zamknięcia. Potem zajmuje się nim alarm niżej. Jego
  atrybuty: `rooms`, `valves`, `zones` (termostaty) i `since`.
- Alarm **Trzymany zawór się nie zamknął**: włączony, gdy 10 minut po pierwszym poleceniu zamknięcia
  odczyt nadal nie mówi, że zawór jest zamknięty. Gdy trzymanie kończy się zatrzymaniem pompy,
  zamykanie zaczyna się mniej więcej minutę później, więc alarm przychodzi około 11 minut po pompie.
  Przychodzi też, gdy spóźnione polecenie mogło zamknąć zawór, który VT otworzył. Niczego w
  sterowaniu nie zmienia.
- Trzy zgłoszenia naprawy ([7.2](#72-sterowanie)): **Zawór trzymany otwarty dla pompy kotła się nie
  zamknął**, **Spóźnione polecenie mogło zamknąć zawór** i **Zawór mógł pozostać otwarty**.
- Dziennik: **Zawór trzymany otwarty dla pompy kotła** z nazwą pokoju i **Zawór nie jest już trzymany
  otwarty dla pompy kotła** z powodem. To na przykład „Pompa się zatrzymała.”, „Inne zawory są
  wystarczająco otwarte.” albo „Minęło 20 minut od końca grzania.” Pokój z kilkoma trzymanymi zaworami
  ma jedną taką parę wpisów, od pierwszego trzymanego zaworu do ostatniego puszczonego. Dziennik
  zachowuje najwyżej 24 pary na dobę.
- Na stronie Smart Boiler obieg mówi **otwarty dla pompy** zamiast tego, że bierze ciepło, a w VTherm
  Dashboard mówi to też pokój.

**Nie każde zamknięcie jest odkładane.** Pierwsze zamknięcie zaworu po starcie Home Assistanta, VT
albo wtyczki przechodzi, jeśli od startu VT nie otworzył tego zaworu, bo tak zamyka się to, co po
awarii mogło zostać otwarte. Tak samo, gdy zawór jest już prawie zamknięty. Zawór, którego zamknięcia
nie odłożono, VT musi najpierw znów otworzyć, zanim będzie mógł być trzymany.

**Po starcie albo zapisie ustawień.** Zawór pokoju nie jest trzymany otwarty, dopóki termometr pokoju
nie zgłosi się na nowo. Dotyczy to startu Home Assistanta, restartu VT albo wtyczki i zapisu
ustawień. VT zamyka wtedy zawór sam, jak zawsze. Przy termometrze, który zgłasza się rzadko, może to
potrwać godzinę albo dłużej. Nie trzeba nic robić.

**Dlaczego zawór nie został trzymany otwarty.** Za każdym razem, gdy VT zamyka zawór przy włączonej
opcji, Smart Boiler zapisuje, dlaczego go nie trzymał otwartego albo dlaczego trzymanie się skończyło.
Większość powodów jest normalna. Gdzie je zobaczysz:

- dziennik mówi słowami, dlaczego trzymanie **się skończyło**;
- narzędzie Boiler status dla asystentów mówi, dlaczego zawór **nie był trzymany** (`not_held` i
  `not_held_count`): przy każdym zaworze, który VT zamknął, ostatni powód jako kod i słowami oraz
  kiedy. Pokój i jego zawór nazywa tylko tam, gdzie są udostępnione asystentowi;
- plik diagnostyki ma jedno i drugie: `valve_hold`, a w nim `not_held`.

Nic z tego nie zmienia tego, co jest zapisywane do zaworu. Wpis znika, gdy zawór jest trzymany, pokój
odchodzi albo opcja zostaje wyłączona.

| Kod | Co mówi | Normalne? |
|---|---|---|
| `not_offered` | Ustawienie jest wyłączone albo zaworu w tym pokoju nie da się już trzymać. | Normalne. Jeśli spodziewasz się trzymania, sprawdź listę pokoi wyżej. |
| `no_control` | Smart Boiler nie steruje już kotłem. | Normalne, gdy sterowanie jest wyłączone albo oddało kocioł. Gdy sterowanie stanęło z powodu usterki, mówi o tym jego własny alarm. |
| `fault` | Kocioł zgłasza usterkę. | Sprawdź kocioł. |
| `stopped` | Tryb centralny VT to „Stopped”. | Normalne. |
| `hot_water` | Kocioł grzeje ciepłą wodę. | Normalne. |
| `cutoff` | Odcięcie zewnętrzne wstrzymuje ogrzewanie. | Normalne. |
| `boiler_unknown` | Nie da się odczytać ani pompy, ani palnika, ani przekaźnika. | Jeśli trwa, sprawdź te sygnały. |
| `room_off` | Pokój już nie grzeje: wyłączono go albo zmieniono jego tryb. | Normalne. |
| `window` | Okno jest otwarte. | Normalne. |
| `shed` | VT wyłącza pokój, by ograniczyć pobór mocy. | Normalne. |
| `not_trusted` | Nie jest znana temperatura pokoju albo jego nastawa. | Normalne po starcie albo zapisie ustawień: kończy się przy następnym zgłoszeniu termometru pokoju. Jeśli trwa, sprawdź termometr. |
| `too_warm` | W pokoju zrobiło się za ciepło. | Normalne. |
| `others_heated` | Kocioł grzeje inne pokoje albo obiegi. | Normalne. |
| `others_open` | Inne zawory są wystarczająco otwarte. | Normalne. |
| `not_regulation` | VT zamyka zawór z innego powodu niż temperatura pokoju. | Normalne. |
| `not_closing` | VT nie zamyka zaworu do końca. | Normalne. |
| `still_closing` | Smart Boiler jeszcze domyka ten zawór po poprzednim razie. | Normalne. |
| `first_writing` | Od ostatniego startu VT jeszcze nie otworzył tego zaworu. | Normalne po starcie. |
| `no_reading` | Nie da się odczytać otwarcia zaworu. | Jeśli trwa, sprawdź encję zaworu. |
| `out_of_range` | Zawór nie przyjmuje wartości, którą VT go zamyka. | Jeśli trwa, sprawdź zakres zaworu. |
| `nearly_shut` | Zawór jest już prawie zamknięty. | Normalne. |
| `no_run` | Kocioł przed chwilą nie grzał pokoi albo woda już nie płynie. | Normalne. |
| `not_stored` | Smart Boiler nie zdołał zapisać, że trzyma ten zawór. | Sprawdź dysk: bez tego zapisu następny start nie umiałby zamknąć zaworu. |
| `pump_stopped` | Pompa się zatrzymała. | Normalne: trzymanie kończy się tak, jak ma. |
| `time_up` | Minęło 20 minut od końca grzania. | Normalne: to najdłuższe trzymanie po grzaniu. |
| `announced_over` | Minął najdłuższy czas trzymania zaworu. | Normalne. |
| `vt_opened` | VT otworzył zawór. | Normalne. |
| `vt_closed` | VT sam zamyka zawór. | Normalne. |
| `room_gone` | VT nie ma już tego pokoju albo właśnie go przeładowuje. | Normalne. |
| `unloaded` | Smart Boiler albo Home Assistant kończy pracę. | Normalne. |

Kody do `others_open` włącznie mogą mówić jedno i drugie: dlaczego zawór nie był trzymany i dlaczego
trzymanie się skończyło. Następne dziewięć (od `not_regulation` do `not_stored`) mówi tylko, dlaczego zawór
nie był trzymany. Reszta mówi tylko, dlaczego trzymanie się skończyło (dziennik).

**SmartPI.** SmartPI uczy się z temperatury pokoju, a trzymany zawór grzeje pokój, któremu SmartPI
właśnie kazał przestać. Wskaż więc **Zawór trzymany otwarty** jako **Disturbance entity (optional)** w
SmartPI, dla pokoi, których zawory mogą być trzymane ([Nie daje ciepła](#nie-daje-ciepła)). SmartPI nie
uczy się wtedy, gdy zawór jest trzymany, a reguluje dalej.

### 4.4 Temperatura wody

Gdy grzanie jest włączone, wtyczka ustawia temperaturę wody w kotle (temperaturę zasilania):

1. **Krzywa grzewcza** — zmienia ją administrator na stronie Smart Boiler, tak jak ustawiają ją
   producenci kotłów: jej **nachylenie** i **przesunięcie** (domyślnie 0). Nie pyta o nie żaden
   formularz ustawień. Nachylenie ma wartość domyślną: 0,5, gdy każdy pokój, któremu służy
   krzywa, ma ogrzewanie podłogowe, a 1,2 w innych przypadkach — grzejniki, konwektory, mieszanka
   albo pokoje jeszcze nieznane. To zwykłe wartości startowe producentów kotłów: około 0,3–0,5 dla
   podłogówki, 1,0–1,5 dla grzejników. Wartość domyślna jest zapisywana raz, przy pierwszym
   zapisie ustawień sterowania, według pokoi znanych w tej chwili, więc później sama się nie
   zmienia. Sterowanie może na niej ruszyć.

   Przy 20 °C na zewnątrz woda ma 20 °C plus przesunięcie, a im zimniej, tym jest cieplejsza.
   Przesunięcie przesuwa całą krzywą w górę albo w dół o tyle samo przy każdej temperaturze na
   zewnątrz. Nachylenie obraca ją wokół jej punktu przy 20 °C na zewnątrz, więc najbardziej
   zmienia wodę w mrozy. Podnieś przesunięcie, gdy pokojom brakuje ciepła w łagodne dni; obniż je,
   gdy się przegrzewają. Strona rysuje krzywą przed zmianą i po niej oraz mówi, co robi każda
   wartość, zanim zapiszesz.

   Nachylenie to średni przyrost na stopień aż do −15 °C, więc przy −15 °C woda ma
   20 °C + przesunięcie + 35 × nachylenie. Krzywa lekko się wygina, o stałą wartość pomiędzy tym,
   czego potrzebuje podłogówka, a tym, czego potrzebują grzejniki: przy łagodnej pogodzie jest
   nieco bardziej stroma, w mrozy bardziej płaska. Powyżej 20 °C na zewnątrz woda zostaje na
   20 °C + przesunięcie.

   Nachylenie 1,0 bez przesunięcia daje około 37 °C przy 5 °C na zewnątrz i 55 °C przy −15 °C.
   Grzejniki zwykle potrzebują nachylenia około 1,0–1,5, ogrzewanie podłogowe około 0,3–0,6.
   Jeśli kocioł ma własną krzywą, jej nachylenie i przesunięcie są dobrym początkiem. Nachylenie
   wynosi od 0,2 do 4,0, przesunięcie od −15 do +15 °C. Za strome albo za wysoko przesunięte
   marnuje gaz i każe palnikowi często startować; za niskie zostawia pokoje zimne. Wygięcie jest
   stałe, bez ustawienia, a krzywa nie zależy już od temperatury pokojowej ani od pokoi.

   Pozycja ustawień **Temperatura wody z kotła** pokazuje najwyższą temperaturę wody obiegów
   zasilanych prosto z kotła i
   maksymalną nastawę c.o. kotła — obowiązuje niższa: krzywa powyżej niej jest na niej ucinana.
   Przy kilku obiegach krzywa służy każdemu obiegowi i każdemu pokojowi, któremu zostawiono wodę
   **Krzywa główna**. Obieg może mieć własną wodę: stałą temperaturę albo własną krzywą
   ([4.10](#410-obiegi-i-strefy)), której nachylenie i przesunięcie zmieniasz na stronie Smart
   Boiler, jak tej krzywej.

   **Po aktualizacji** wtyczka zamienia dotychczasową krzywą na nachylenie i przesunięcie, które
   dają prawie tę samą wodę: z dokładnością do około 1 °C, w temperaturach zewnętrznych sezonu
   grzewczego. W zimniejsze dni woda nie jest nigdy niższa niż przedtem; powyżej +15 °C, gdy
   trzeba mało ciepła, różnica może być większa. Sprawdź raz nowe wartości na stronie Smart Boiler.
2. **Najniższa temperatura wody** — krzywa nigdy nie schodzi poniżej niej. Jej wartość
   domyślna zależy od technologii kotła:
   - **kondensacyjny:** 20 °C. Taki kocioł ma pracować na chłodnej wodzie; regulator VRC 470
     Vaillanta zaczyna nawet od 15 °C.
   - **niskotemperaturowy:** 40 °C. Dyrektywa UE 92/42 określa taki kocioł jako pracujący stale
     przy zasilaniu 35 do 40 °C, więc wtyczka bierze górną granicę.
   - **standardowy:** bez wartości domyślnej. Wpisz najniższą temperaturę zasilania z jego
     instrukcji; często jest dużo wyższa (ASHRAE Guideline 36 przyjmuje 68 °C dla kotłów, które
     nie kondensują). Dopóki jej nie wpiszesz, sterowanie jest wyłączone.

   Zakres to 10 do 75 °C. Zapisana wcześniej wartość nigdy nie jest obniżana: po aktualizacji
   zostaje taka, jaka była. Jeśli potem podasz, że kocioł jest niskotemperaturowy albo
   standardowy, wtyczka pyta o wartość od nowa (**Najniższa temperatura wody**, w pozycji **Temperatura wody z kotła**), a
   sterowanie czeka, aż ją zapiszesz.

   **Po aktualizacji** wpis, który mówił, że kocioł nie kondensuje, zanim to pytanie istniało,
   dostaje naprawę „Sterowanie czeka: czy kocioł jest niskotemperaturowy, czy standardowy?”. Jej
   formularz pyta o rodzaj i o najniższą temperaturę wody z instrukcji kotła, bez wartości
   domyślnej. Sterowanie czeka, aż odpowiesz; monitorowanie działa dalej. Wpis kotła
   kondensacyjnego nie jest pytany.

   Przy zbyt niskiej najniższej wodzie kocioł może w łagodną pogodę raz po raz sam się wyłączać,
   a w kotle, który nie kondensuje, może dojść do kondensacji i korozji w przewodzie spalinowym.
   Za wysoka: woda cieplejsza, niż potrzebują pokoje. Monitor może zaproponować wyższą wartość,
   jeśli widzi wiele krótkich cykli pracy palnika; nic nie zmienia się samo.
3. **Czego potrzebują inne obiegi** — gdy prosi, woda nigdy nie spada poniżej potrzeby obiegu
   sterowanego przez inną automatykę, odczytanej z encji: jest dokładna, nic nie jest do niej
   doliczane. Gdy wybrano wodę tego obiegu, liczy się wyższa z niej i z tej potrzeby. Obieg z
   własną wodą, który wzywa, ustawia wodę kotła na swoją wodę, a tam, gdzie przed nim stoi
   mieszacz, plus jego zapas (niżej). Stały zawór bez własnej wody żadnej dolnej
   granicy nie wyznacza: kocioł idzie po krzywej, a zawór stoi otwarty, gdy woda jest na poziomie
   nastawy lub niżej. Gdy potrzeba trzyma wodę, stan sterowania pokazuje powód
   `limit_circuit_need`, a gdy wodę ustalają tylko obiegi z własną wodą — `mixing_only`.
4. **Najwyższa temperatura wody** — ta z obiegu, w jego formularzu (**Obieg: <nazwa>**):
   nigdy powyżej niej, cokolwiek wyliczy krzywa albo inny obieg; 70 °C, gdy
   pole jest puste. Każdy obieg, który dostaje wodę kotła bez mieszacza, ogranicza wodę dla
   całego domu, bez względu na to, kto wzywa. Obowiązuje najniższa z ich wartości. Obieg za mieszaczem
   albo stałym zaworem chronią one, a jego własny alarm za gorącej wody o tym informuje.

   Obieg za zaworem mieszającym prowadzonym przez wtyczkę potrzebuje własnej najwyższej
   temperatury wody: jego woda i jego zawór nigdy jej nie przekraczają.

   Pole jest wymagane, gdy obieg zasila pętle podłogówki bez własnego mieszacza (sekcja 4.10).

   Ponad krzywą wodę podnosi tylko potrzeba innego obiegu. Sam kocioł
   może ją nieco przekroczyć; alarm informuje, gdy zmierzone zasilanie długo jest za wysokie —
   w obiegu zasilanym prosto z kotła nie wtedy, gdy grzeje się ciepła woda: ta woda do obiegu
   nie płynie.
   (Wcześniej krzywa miała własną najwyższą temperaturę wody; aktualizacja zachowuje niższą z
   niej i z tej obiegu.)

**Czyją wodę daje kocioł.** Kocioł przyjmuje jedną temperaturę wody, a podłoga potrzebuje
chłodniejszej wody niż grzejniki. Dlatego wtyczka daje wodę tych pokoi, które teraz grzeją.
**Grupa** to obieg albo pokoje z podłogówką na obiegu, który dzielą z innymi. Każda grupa ma
swoją wodę: **krzywą główną** (pierwsza odpowiedź), **własną krzywą** albo **stałą temperaturę**
([4.10](#410-obiegi-i-strefy)). Spośród grup, które grzeją, wodę kotła ustala ta z najcieplejszą
wodą. Krzywa albo temperatura, która tylko stoi w ustawieniach, niczego nie włącza: grupa zmienia
wodę dopiero wtedy, gdy ją wybierzesz. Strona Smart Boiler, **Stan sterowania** i odpowiedź
asystenta mówią, czyją wodę kocioł daje teraz i które pokoje ją trzymają
([4.12](#412-strona-smart-boiler-i-karty)).

Zawór mieszający może wodę kotła tylko schłodzić, nigdy ogrzać. Dlatego za mieszaczem kocioł
daje wodę obiegu plus **zapas**, a zawór miesza w dół do własnej wody obiegu. Tak samo robią
regulatory kotłów (Siemens, Buderus, Wolf, Viessmann, Kromschröder). Na przykład przy 0 °C na
zewnątrz, z zapasem 5 °C:

| Co wzywa | Krzywa grzejników | Woda podłogi | Woda kotła |
|---|---|---|---|
| Grzejniki i podłoga | 45 °C | 30 °C | 45 °C; zawór miesza podłodze wodę w dół do 30 °C |
| Tylko podłoga | — | 30 °C | 35 °C (30 °C + 5 °C), gdy trzymanie wody dla grzejników już wygasło (niżej) |
| Tylko grzejniki | 45 °C | — | 45 °C |

**Kto wzywa.** Pokój wzywa, gdy VT mówi, że któreś z jego urządzeń jest czynne, jak przy starcie
kotła. Niektóre przypadki różnią się dla wody, nigdy dla tego, czy kocioł grzeje, o czym nadal decyduje
VT. Przypadek otwartego zaworu niżej liczy się też w tym, co wtyczka pokazuje (**Wołające o
ciepło**, **Nie daje ciepła** i strona):

- Pokój pod bezpośrednim sterowaniem zaworem przez VT wzywa także wtedy, gdy jego zawór stoi
  otwarty, a głowica mówi „bezczynna”: własne działanie VT mówi wtedy „grzeje”. Bez tego jego
  grzejnik dostawałby wodę podłogi. Liczy się stan zaworu, a nie ostatnio zastosowany udział VT.
- Chłodzenie nigdy nie wzywa.
- Pokój, o którym VT nic nie podaje, nie wzywa, od razu, i nic o nim nie jest pamiętane. Po 10
  minutach zgłoszenie w Naprawach go wymienia (**Versatile Thermostat nic nie podaje o niektórych
  pokojach**, [7.3](#73-strefy)). Gdy więc wszystkie pokoje z grzejnikami milczą, a grzeje tylko
  podłoga, woda spada do wody podłogi, dopóki usterka nie zostanie naprawiona.
- Pokój z niedostępną głowicą, zaworem albo przekaźnikiem nie wzywa, tak jak mówi o nim sam VT.
- Pokój oznaczony **Celowo poza kotłem** nigdy nie wzywa i nie wywołuje zgłoszenia.
- Obieg sterowany przez inną automatykę wzywa także wtedy, gdy jego **Obieg prosi o ciepło**
  jest włączone.
- Pokój na dwóch obiegach wzywa dla obu.

**Trzymanie wody.** Pokój prowadzony przez TPI w VT wzywa tylko przez część każdego cyklu, więc
jego wezwanie pojawia się i znika. Woda nie może skakać w górę i w dół z każdym cyklem. Grupa
zachowuje więc roszczenie do wody kotła przez 15 minut po ostatnim wezwaniu. Gdy jeden cykl VT jej
najwolniejszego pokoju jest dłuższy, roszczenie trwa tyle. Dotyczy to każdego rodzaju pokoju,
także w domu z zaworem mieszającym prowadzonym przez wtyczkę. Pokój, który pomija cały cykl, może
mimo to pozwolić wodzie opaść i znów wzrosnąć.

Gdy zaczyna wołać cieplejsza grupa, nastawa idzie od razu prawie do jej wody: do 2 °C poniżej
niej, a resztę robi rampa. Przy samej rampie grzejniki czekałyby kwadrans na swoją wodę, a kocioł
mógłby się zapalić i znów zgasnąć. „Od razu” dotyczy tylko grupy, która zaczyna wołać: wzrost
krzywej, temperatury zewnętrznej albo potrzeby obiegu oraz obieg innej automatyki, na którego
wodę jeszcze nie odpowiedziałeś, idą nadal w tempie rampy. Grupa, która potrzebuje chłodniejszej
wody, niczego nie zmienia. Woda nigdy nie jest wyższa niż najwyższa obiegów i kotła. Jeśli
grzejniki zawołają znów w czasie swojego trzymania, nic się nie zmienia; po nim liczą się
znów jako te, które zaczynają wołać.

Do wody niższej grupy opada dopiero wtedy, gdy trzymanie wody cieplejszej grupy się skończy.
Opada w tempie rampy albo w tempie **Rampy krzywej podłogówki**, jeśli ją ustawisz
([12.12](#1212-temperatura-wody-z-kotła)).

**Obok zaworu mieszającego, który prowadzi wtyczka.** Tu skok wody kotła jest bezpieczny tylko
wtedy, gdy zawór zdąży się przymknąć. Inaczej woda zmieszana mogłaby przez minutę lub dwie być
powyżej najwyższej wody obiegu, a zawór zamknąłby się dla bezpieczeństwa.

- **Zawór, który przyjmuje położenie**, nadąża. Woda kotła rośnie od razu, a w tym samym kroku
  wtyczka przymyka zawór do położenia wyliczonego dla cieplejszej wody. Wzrost poniżej 3 °C nie
  wymaga takiego ruchu. Zawór stoi tak około dwóch minut, liczonych wtedy, gdy kocioł ma polecenie
  grzać. Potem wtyczka znów prowadzi go według wody zmieszanej. W symulacji, nie w domu z
  pomiarami, grzejniki miały swoją wodę po 2–3 minutach zamiast po około 13.
- **Zaworu prowadzonego przez temperaturę zadaną regulatora** nie da się tak przymknąć, więc woda
  nadal rośnie w tempie rampy.

Obok zaworu, który przyjmuje położenie, woda też rośnie w tempie rampy, gdy:

- kocioł grzeje ciepłą wodę albo grzał ją w ostatnich dwóch minutach;
- wtyczka nie ma świeżego odczytu wody kotła;
- ten odczyt jest już najwyżej 1 °C poniżej nowej nastawy albo wyżej, albo jest o ponad 1 °C
  chłodniejszy niż woda zmieszana;
- zawór jest niedostępny, nie przyjął ostatniego polecenia albo jest zamknięty dla bezpieczeństwa;
- trwają jeszcze dwie minuty zaworu po wcześniejszym wzroście;
- trzymanie wody jego obiegu właśnie się skończyło albo sterowanie dopiero ruszyło, a zawór jest
  zamknięty krócej niż 4 minuty.

Przy kilku zaworach mieszających wystarczy jeden, który nie może nadążyć, by została rampa.

Co możesz zauważyć: woda podłogi może być przez kilka minut trochę za chłodna, bo zawór często
przymyka się odrobinę za mocno. Wtyczka otwiera go potem szybciej niż zwykle, gdy woda zmieszana
jest o ponad 1 °C za chłodna, a woda kotła już doszła.

**Zawór, gdy grzeje się ciepła woda.** Tam, gdzie **Ciepła woda ma priorytet** jest włączone
([4.8](#48-ciepła-woda)), zawór, który wtyczka prowadzi przez położenie, jest wstrzymywany za
każdym razem, gdy grzeje się ciepła woda, po wzroście lub bez niego. Ciepło nie dopływa wtedy do
pokoi, ale woda kotła jest gorąca i zostaje gorąca w rurach, gdy zasobnik jest już pełny.
Szeroko otwarty zawór wpuściłby ją do podłogi.

- **Pierwsze 22 minuty ciepłej wody:** zawór może się tylko przymykać. Gdy woda kotła jest o ponad 5
  °C powyżej swojej nastawy, zawór stoi też nie szerzej niż granica liczona od nowa w każdym kroku z
  tej wody: im gorętsza woda, tym węższa granica.
- **Od 22. minuty**, dopóki sygnał trwa, zawór może się znów otwierać, ale nie szerzej niż 1,5
  raza ta granica. Długie ładowanie dużego zasobnika zostawiłoby inaczej podłogę bez ciepła na
  długo.
- **Po 2 godzinach** ciepłej wody bez przerwy 2 minut wtyczka przestaje wierzyć sygnałowi. Zawór
  jest znów wolny. Włączony na stałe sygnał nie utrzyma podłogi w chłodzie dłużej.
- **Gdy zawór może się już otwierać,** otwiera się szybciej niż zwykle: czas całkowania 48 s
  zamiast 240 s, najwyżej 5 % na krok, gdy woda zmieszana jest o ponad 1 °C za chłodna, a woda
  kotła już doszła. Szybsze otwieranie działa od 22. minuty długiej ciepłej wody i przez 10 minut
  po każdej ciepłej wodzie.
- **Woda o wiele za ciepła, z ciepłą wodą lub bez niej:** gdy woda zmieszana jest o ponad 3 °C
  powyżej celu, zawór zamyka się o część swojego położenia, najwyżej o 10 % na krok. Gdy najwyższa
  woda obiegu jest blisko celu, zaczyna się to wcześniej. Im szerzej zawór stoi i im cieplejsza
  woda, tym większy krok. Zawór nigdy nie zamyka się mniej, niż zamknęłaby go zwykła pętla.

Podłoga może więc być przez jakiś czas trochę chłodniejsza: w czasie ciepłej wody i po niej, gdy
zawór znów się otwiera. W symulacji domów, którą wtyczka sama przeprowadziła (żadnego prawdziwego
domu nie mierzono), zabezpieczenie zamykało zawór po ciepłej wodzie mniej więcej w co czwartym domu.
Z tymi zasadami w większości przypadków nie zamknęło go w żadnym, a w najgorszym przypadku w około
co siódmym. Granica, mnożnik 1,5 i krok 10 % pochodzą tylko z tej symulacji: żaden producent nie
ustawia zaworu w ten sposób.

**Ciepła woda ma priorytet** wyłącz tylko wtedy, gdy pokoje dalej dostają ciepło, gdy grzeje się
ciepła woda: zasobnik z własną pompą obok ogrzewania, bufor, kocioł dwufunkcyjny, który dzieli się
ciepłem. Wtedy żadna zasada ciepłej wody nie wstrzymuje zaworu; działa dalej zamykanie współmiernie
do nadmiaru i zasady po wzroście. Zostawione tam włączone, wstrzymuje podłogę bez powodu. Wyłączone
tam, gdzie pokoje ciepła nie dostają, pozwala zaworowi szeroko się otworzyć, a podłoga może się
przegrzać.

Gdy podłoga zostaje chłodna, sprawdź dwie rzeczy. Po pierwsze, czy sygnał ciepłej wody nie jest
włączony na stałe (nazywa to zgłoszenie „C.w.u. aktywna jest włączona od godzin”,
[7.2](#72-sterowanie)); po 2 godzinach zawór i tak jest wolny. Po drugie, `rule` w **Stanie
sterowania** ([4.10](#obieg-za-zaworem-mieszającym)): `hot_water` albo `hot_water_limit` znaczy,
że zawór wstrzymuje ciepła woda. Nic z tego nie zastępuje własnego ogranicznika bezpieczeństwa
podłogi ([4.10](#obieg-za-zaworem-mieszającym)).

Krótkie wezwanie daje podłodze więcej ciepła niż dawniej, ale cel jej wody nigdy nie jest
powyżej jej najwyższej. Tam, gdzie woda rośnie teraz od razu, **Rampę nastawy** podniesioną z powodu
wolnego wzrostu możesz cofnąć; obok zaworu prowadzonego przez temperaturę zadaną regulatora o
wzroście nadal decyduje rampa. Jeśli obniżyłeś ją, by uciszyć rury, nie spowalnia już grupy, której
woda rośnie od razu; pomaga woda dla dwóch
obiegów leżąca bliżej siebie.

Gdy grzanie rusza po przerwie, woda zaczyna od własnej temperatury wzywającej grupy, bez rampy.
Podłoga, która wzywa sama, nie dostaje więc najpierw wody grzejników. Przerwa zaczyna się dopiero,
gdy skończy się trzymanie wody wszystkich grup. Gdy kocioł jest wyłączony, a woda stygnie, może
przez kilka minut nie zapalać się ponownie. To nie usterka.

Roszczenie trzymane, gdy żaden pokój nie wzywa, nigdy nie zapala palnika: o tym, czy kocioł
grzeje, nadal decyduje VT. „Zatrzymane” w VT, własna usterka kotła, odcięcie zewnętrzne, wyłączone
sterowanie i oddanie kończą każde roszczenie. Gdy nikt nie wzywa, woda czeka na krzywej głównej;
gdy żadna grupa nie ma krzywej głównej — każdy obieg ma własną wodę — czeka na najwyższej z ich
wód, każdej z jej zapasem.

**Zapas.** Pole **Zapas temperatury wody z kotła** (w formularzu obiegu za mieszaczem) mówi, o ile
cieplejsza jest woda kotła niż woda za mieszaczem. Wynosi od 0 do 20 K, co 0,5 K. Zaczyna od 5 K
za mieszaczem z siłownikiem i od 10 K za stałym zaworem termostatycznym; pole podaje zwykle 5 do
10 K dla pierwszego i 10 do 15 K dla drugiego. Dolicza się go raz, do wody obiegu. Fabryczne
wartości producentów dla mieszacza z siłownikiem to od 0 do 10 K, a przed stałym zaworem 10 do
15 K.

- Za mały: mieszacz nie osiąga swojej wody, a podłoga zostaje chłodna. W zgłoszeniu jednego
  użytkownika 5 K stało przeciw 10 K i podłoga miała 22 zamiast 26 °C przez cztery godziny. Zapas
  musi być większy niż spadek, przy którym kocioł znów zapala.
- Za duży: woda cieplejsza, niż trzeba, a kocioł kondensacyjny mniej kondensuje.
- Stały zawór, który wpuszcza mało gorącej wody, może w największe mrozy zostawić podłogę za
  chłodną nawet przy 10 K; w symulacji wtyczki pomogło 15 K. Producenci nastawiają taki zawór przy
  jednej temperaturze kotła, na przykład 70 °C, więc po zmianie wody kotła może wymagać
  ponownego ustawienia.
- Za mieszaczem, który prowadzi inna automatyka, pole jest dostępne, gdy powiesz, że obieg ma
  mieszacz. Gdy go nie ma, nic nie jest doliczane. Gdy obieg miesza sam kocioł (ESPHome), kocioł
  dolicza własny zapas; na EMS-ESP robi to wtyczka ([4.10](#obieg-mieszany-przez-kocioł)).
- Gdy wartość pola zapisano dla innego rodzaju obiegu, obowiązuje pierwsza wartość nowego rodzaju:
  5 K zaworu mieszającego nigdy nie stoi przed stałym zaworem bez pytania.

Maksimum kotła i obiegu prosto z kotła nadal ograniczają wodę. Gdy ta granica jest niższa niż
najwyższa woda obiegu mieszanego plus jego zapas, zgłoszenie naprawy ostrzega, że w
najzimniejsze dni temu obiegowi może zabraknąć ([7.2](#72-sterowanie)).

**Czego to nie obiecuje i czego wymaga od pokoi.**

- Wtyczka nie obiecuje mniejszej liczby startów palnika ani oszczędności gazu. Nikt nie porównał
  takiego wyboru wody ze zwykłą krzywą pogodową w domu z podłogówką i grzejnikami.
- Przy TPI albo SmartPI pokój z grzejnikiem, który jest dość ciepły, często dalej trochę wzywa.
  „Grzeje tylko podłoga” zdarza się więc głównie w łagodną albo słoneczną pogodę i przy
  obniżeniach temperatury.
- Własny regulator pokoju nie zna wody. TPI i Auto-TPI dostrojone na chłodnej wodzie lekko
  przegrzewają, gdy przychodzi woda grzejników. Pokoje dostrojone na cieplejszej wodzie mogą na
  chłodniejszej grzać słabiej. Ustawienie krzywej podłogi jest Twoje.
- SmartPI z „Ogrzewaniem ciepłą wodą” potrzebuje swojego czujnika wody, gdy woda zmienia się z
  wzywającymi.
- Wrażliwa okładzina podłogi ogranicza, jak bardzo woda może się zmienić w ciągu doby. Podawane
  wartości to 5 K (duński handel podłogami), około 2,8 K (amerykański handel drewnem) i około
  1,1 K (jeden producent podłóg drewnianych), każda bez pomiaru. Pod taką okładziną nie dawaj
  podłodze własnej wody albo daj krzywą bliską krzywej grzejników.
- Wtyczka nie steruje pompą ani zaworem obiegu zasilanego prosto. Po ładowaniu ciepłej wody kocioł
  może wepchnąć w obiegi jej resztki. Chroni podłogę jej własny ogranicznik.

Temperatura wody zmienia się powoli, w górę i w dół (rampa, domyślnie 1 °C na minutę), z
wyjątkiem chwili, gdy zaczyna wołać cieplejsza grupa, i spadku ustawionego **Rampą krzywej
podłogówki** (wyżej). Regulatory kotłów Siemensa, Danfossa i Weil-McLain ograniczają tylko wzrost.
Ich instrukcje podają powody: mniej trzasków w rurach, brak szczytów obciążenia po obniżeniu
nocnym i brak nadmiernej reakcji mocy palnika. Żaden producent nie podaje, dlaczego spadek miałby
być natychmiastowy. Jedyna znaleziona wartość domyślna producenta, regulator pokojowy Siemens QAA73.110, to
5 °C na minutę dla wzrostu. Spowolnienie także spadku to wybór samej wtyczki: w jej symulacji, przy
dobowym wahaniu temperatury zewnętrznej przy −5 °C, palnik startował rzadziej z rampą w obie
strony niż z rampą tylko przy wzroście. Domyślnie woda jest ustalana na nowo co 5 minut (odstęp
decyzji). Na poziomie zaawansowanym administrator zmienia oba na
stronie Smart Boiler; na poziomie prostym zostają domyślne.

Temperatura zewnętrzna, którą czyta krzywa, to niższa z bieżącej i jej średniej z ostatnich
godzin: zimny poranek od razu podnosi wodę, łagodne popołudnie obniża ją tylko powoli. To jedna
wartość dla całego domu: czyta ją każda krzywa, krzywa główna i krzywa każdego obiegu za zaworem
mieszającym. Tak samo robią producenci kotłów: to, jak wolno liczy się temperatura zewnętrzna,
ustawiają raz, według tego, jak ciężki jest budynek, nigdy dla każdego obiegu czy rodzaju
grzejnika (Siemens, Viessmann, Buderus).

Średnia obejmuje około 3 godzin. Gdy którykolwiek pokój domu, w dowolnym obiegu, ma ogrzewanie
podłogowe, obejmuje około 12 godzin (wartość tymczasowa). Betonowe podłogi sprawiają, że dom
wolno się nagrzewa i wolno stygnie, więc jego woda nie powinna iść za krótkim ociepleniem. Przy
ociepleniu woda zostaje wtedy dłużej nieco cieplejsza.

Wcześniej 12 godzin średniej obowiązywało tylko wtedy, gdy pokój z podłogówką był w obiegu samej
krzywej; dom z podłogą w innym obiegu używa teraz 12 godzin dla każdej krzywej. Wtyczka nie wie,
jak ciężki jest Twój dom: ciężki dom z grzejnikami zostaje przy średniej z 3 godzin, a jedna
podłoga w łazience sprawia, że cały dom używa 12 godzin.

Średnia przetrwa restart i zmianę ustawień: liczy się dalej od miejsca, w którym była, nadrabiając
czas, który minął, zamiast zaczynać od bieżącej temperatury. **Temperatura zewnętrzna dla
krzywej** pokazuje wartość, której używa krzywa, ze średnią, ostatnim odczytem, jego źródłem i
liczbą godzin średniej; pokazuje ją też stan sterowania (`curve_outdoor`).

Gdy brakuje czujnika zewnętrznego, wtyczka używa encji pogody. Czujnik, który wtyczka uzna za
zawieszony albo pokazujący zbyt ciepło, jest pomijany tak samo i zostaje pominięty, dopóki nie
ma dowodu, że znów jest dobry (zob. pole „Czujnik temperatury zewnętrznej”). Gdy brakuje obu, krzywa
przez 1 godzinę trzyma ostatnią temperaturę zewnętrzną. Regulatory kotłów nie trzymają odczytu
dłużej: uszkodzony czujnik przewodowy zastępują od razu, a urządzenie, które dostaje wartość po
magistrali, uznaje ją za utraconą po 5 do 60 minutach (regulator KNX firmy Theben).

Po tej godzinie krzywa używa **średniej temperatury zewnętrznej z ostatnich 24 godzin**
zapisanych przez wtyczkę, aż do ostatniego dobrego odczytu, i trzyma ją, dopóki odczyt nie wróci;
tak samo robi EAC 5 firmy Stiebel Eltron. Gdy czujnik jest pominięty, średnia używa tylko
odczytów encji pogody. Jeśli z tej doby zapisano mniej niż 6 godzin (świeża
instalacja albo utracona historia), używa wody z krzywej przy −15 °C na zewnątrz (z
przesunięciem), tak jak regulatory Buderusa i Remehy biorą swój najzimniejszy punkt projektowy.
Wielu producentów kotłów przyjmuje zamiast tego 0 °C na zewnątrz; w dzień z −15 °C zostawia to
pokoje w okolicy 10 °C, więc wtyczka wybiera stronę zimniejszą, a zawory pokojowe nie dopuszczają
do przegrzania. Woda zawsze zostaje w granicach najniższej i najwyższej temperatury wody.

Czujnik pominięty jako pokazujący zbyt ciepło liczy się nadal, gdy encja pogody nic nie daje, ale
tylko dopóki pokazuje zimniej niż trzymana wartość albo ta średnia: krzywa bierze niższą z nich.
Zawieszony czujnik nie jest używany nigdy.

Gdy obu brakuje od 15 minut (w ramach 5 do 60 minut wyżej), zgłoszenie naprawy mówi, za czym
idzie woda. Podaje ostatni odczyt i do kiedy, średnią albo wartość na mroźny dzień. Gdy czujnik
zewnętrzny jest pominięty, mówi o tym i podaje powód: jego odczyt stał w miejscu, choć pogoda się
zmieniała, albo pokazywał dużo wyższą temperaturę niż encja pogody. Znika, gdy temperatura
zewnętrzna wróci albo czujnikowi znów można ufać. Atrybut `outdoor_source` stanu sterowania
pokazuje, skąd jest temperatura zewnętrzna: `sensor`, `weather`, `held`, `average_24h` albo
`cold_day`. Awaria czujnika zewnętrznego nigdy nie oznacza zerowego grzania.

**Które pokoje oceniają krzywą.** Temperatura pokoju liczy się dla „za chłodnej wody” przy
długim spalaniu i strefy krytycznej tylko wtedy, gdy wtyczka może jej ufać. Jest pomijana, gdy VT prowadzi ten termostat w trybie
bezpieczeństwa, gdy termometr pokoju (czujnik ustawiony w VT) jest niedostępny albo nieznany,
oraz po starcie wtyczki, dopóki VT znowu nie zmierzy pokoju. Pokój dalej się liczy, gdy woła o
ciepło. **Stan sterowania** podaje takie pokoje w atrybucie `room_sensor_lost_zones`; nie ma dla
nich alarmu.

**Termometr, który zamilkł.** Termometr może się zawiesić i nadal wyglądać na dostępny. Tryb
bezpieczeństwa VT łapie to tylko w strefie, która włącza i wyłącza grzanie i chce co najmniej
swojego minimum bezpieczeństwa. Dlatego gdy ostatni pomiar pokoju w VT jest starszy niż
opóźnienie bezpieczeństwa tego termostatu w VT — twoje ustawienie, 60 minut, jeśli nie jest
ustawione — wtyczka wskazuje ten pokój tam, gdzie go ocenia. Robi to w **Dlaczego** długiego
palenia, z tym, jak dawno VT go zmierzyło ([7.1](#71-kocioł-i-woda)).

Żadne zgłoszenie naprawy nie ostrzega o zamilkłym termometrze: ma on znaczenie tylko tam, gdzie
wtyczka ocenia jego pokój. Żadna publikacja nie mówi, jak długo sprawny czujnik w pokoju o stałej
temperaturze może milczeć, więc wtyczka bierze twoje własne ustawienie w VT.

Pokój z zamilkłym termometrem nie jest pomijany: wiele czujników wysyła wartość tylko wtedy, gdy
się zmienia, a pokój, który stoi poniżej nastawy przy w pełni otwartym zaworze — woda jest dla
niego za chłodna — wygląda tak samo jak zawieszony. To właśnie ten pokój musi podnieść temperaturę
wody.

### 4.5 Ochrona przed mrozem

Ochroną przed mrozem zajmuje się VT; wtyczka nie ma własnej. Użyj presetu przeciwmrozowego VT na
termostacie albo trybu centralnego VT „Ochrona przed mrozem”: VT każe wtedy zimnemu pokojowi
wołać o ciepło, jego kocioł centralny włącza pomocnika, a wtyczka grzeje jak przy każdym innym
wezwaniu. Dlatego kocioł centralny VT ma przełączać pomocnika. „Zatrzymany” w VT znaczy, że nikt
nie grzeje, także zimnego pokoju. Gdy sterowanie nie trzyma kotła i nic innego nie grzeje, alarm
„oddane, a w pomieszczeniu grozi mróz” mówi o pokoju poniżej 5 °C
([Bezpieczeństwo i oddanie sterowania](#6-bezpieczeństwo-i-oddanie-sterowania)). Powyżej progu
odcięcia zewnętrznego wezwania przeciwmrozowe VT są wstrzymane tak samo
([Odcięcie zewnętrzne](#odcięcie-zewnętrzne)).

Limit otwartych zaworów, gdy wybrana jest blokada, jest inny. Pokój blisko zamarzania, który prosi o
ciepło, zdejmuje go, dopóki jego własny zawór nie jest na pewno zamknięty, a pokój jest zaznaczony w
zakładce **Pokoje i limity**: wezwanie VT przechodzi wtedy przy zbyt mało otwartych zaworach. Ten przełącznik sam
o ciepło nie woła. Pokój niezaznaczony albo z zaworem na pewno zamkniętym nie dostaje ciepła, dopóki suma
jest za mała, a zawór, którego nie da się odczytać, blokuje dla niego grzanie
([Blisko zamarzania](#blisko-zamarzania-kiedy-limity-nie-obowiązują)).

#### Odcięcie zewnętrzne

Powyżej pewnej temperatury na zewnątrz wtyczka wstrzymuje centralne ogrzewanie, cokolwiek woła
VT. To „wyłączenie przy ciepłej pogodzie” znane ze sterowników kotłów. Oszczędza paliwo w łagodne
dni, gdy pokój woła tylko na chwilę.

- **Opcja** jest w ustawieniach, w **Trybie sterowania**, na obu poziomach szczegółowości (przy
  samym monitorowaniu jest ukryta): **Odcięcie zewnętrzne**, **Próg odcięcia** i **Pasmo
  odcięcia**. Próg i pasmo są widoczne tylko przy zaznaczonym **Odcięciu zewnętrznym**; jego
  wyłączenie zachowuje ich zapisane wartości.

  Jest **domyślnie włączona**, przy **20 °C** i paśmie **1 K**: grzanie wraca, gdy temperatura
  na zewnątrz spadnie do progu pomniejszonego o pasmo (domyślnie 19 °C). Próg mieści się w
  zakresie od 10 do 30 °C, co 0,5; pasmo od 0,5 do 3 K. Formularz odrzuca punkt powrotu poniżej
  9 °C. W °F pasmo jest pokazane w pełnych stopniach, więc 1 K to 2 °F.

  Jeśli tryb sterowania wybierasz przy zakładaniu wpisu, formularz pokazuje się drugi raz, już z
  odcięciem. Wartości domyślne są zapisywane dopiero po zmianie.
- **Co porównuje.** Temperaturę zewnętrzną, której używa krzywa grzewcza: niższą z bieżącego
  odczytu i jego wolnej średniej ([4.4](#44-temperatura-wody)). Gdy zaczyna się ciepły okres,
  może więc minąć trochę czasu, zanim odcięcie zacznie wstrzymywać. Działa na dzisiejszej
  temperaturze zewnętrznej, w ciągu doby. Sezonowy przełącznik producentów kotłów działa na
  mocno wygładzonej wartości. Ten nie.
- **Jak wybrać próg.** Wybierz wartość równą temperaturze, w której utrzymujesz pokoje, albo
  wyższą. Niższa zostawia chłodne dni bez ciepła z kotła. Gdy monitor zmierzył, poniżej jakiej
  temperatury zewnętrznej dom potrzebuje grzania, mówi o tym tekst formularza. Wtyczka nigdy nie
  ustawia progu za Ciebie.
- **Gdy wstrzymuje.** Wezwanie VT nie daje ciepła, także wezwanie ochrony przeciwmrozowej:
  zimny pokój zostaje zimny. W OpenTherm wtyczka zapisuje to, co zapisuje „wyłączone” VT:
  centralne ogrzewanie wyłączone. Kocioł, któremu każe się tylko przestać grzać, nadal robi
  ciepłą wodę. Obieg prowadzony przez inną automatykę (na przykład zasobnik ciepłej wody) nadal
  grzeje, ale przy włączonym limicie otwartych zaworów tylko ten z zaznaczonym **Ma własną drogę
  dla wody**. Przy przekaźniku na zaciskach termostatu pokojowego przekaźnik się wyłącza; to, że nie
  rusza ciepłej wody, jest założeniem, bo taki przekaźnik przełącza samo ogrzewanie pomieszczeń.
  Sprawdź to na swoim kotle. Wstrzymania VT i jego opóźnienie włączenia kończą się od razu i
  żadne nie zaczyna się, gdy odcięcie wstrzymuje.
- **Mróz.** Wezwania przeciwmrozowe VT są wtedy też wstrzymane. Na zewnątrz jest ciepło, więc
  pokój raczej nie zamarznie. Mimo to trzymaj próg na poziomie temperatury pokoi albo wyżej, jeśli
  polegasz na ochronie przeciwmrozowej VT.
- **Utracony czujnik.** Przez godzinę liczy się ostatnia wartość. Potem odcięcie puszcza, a
  grzanie idzie za VT. Gdy wybrano encję pogody, ona decyduje po tej godzinie. Jeśli
  wtyczka pomija czujnik jako zawieszony albo zbyt ciepły, encja pogody decyduje od razu, także
  po restarcie. Bez żadnej wartości zewnętrznej odcięcie nigdy nie wstrzymuje: zepsuty czujnik nigdy
  nie znaczy zimnego domu.
- **Źródło, które przestało raportować, ale trzyma wartość.** Po 6 godzinach bez raportu
  odcięcie puszcza, a grzanie idzie za VT. Czujnik, który wysyła tylko przy zmianie wartości,
  może zostać puszczony po 6 cichych godzinach, choć jest sprawny. Wraca przy następnym raporcie.
- **Gdzie zamontować czujnik zewnętrzny.** Z dala od bezpośredniego słońca o każdej porze dnia,
  od wylotów powietrza (kuchnia, łazienka, suszarka, komin kotła) i nie w ogrzewanym ani ciepłym
  miejscu. Czujnik w słońcu pokazuje o kilka stopni za dużo i trzyma grzanie wyłączone w chłodny
  dzień ([literatura](../specification/literature.md)).
- **Samouczenie VT (Auto-TPI).** Przy VT starszym niż 14 kocioł centralny VT przy odcięciu nadal
  jest włączony, więc Auto-TPI liczy te cykle jako ogrzane i może uczyć się z cykli, które nie
  dały ciepła. W ciepłą pogodę najlepiej wyłączyć jego uczenie. Od VT 14 wtyczka mówi VT, że jego
  kocioł nie daje ciepła, i Auto-TPI pomija te cykle. Nie jest tak, gdy jedyne miejsce w VT ma inna
  wtyczka albo Zone Boiler Demand nie dostał czujnika ([Co jest mówione VT](#co-jest-mówione-vt)).
- **Co pokazuje.** Atrybut `outdoor_cutoff` w **Stanie sterowania** ma jedną z wartości: `off`,
  `holding`, `below`, `no_live_reading` albo `invalid`. `holding` zostaje, gdy sterowanie nie
  prowadzi kotła; dopiero jego tekst w Home Assistancie mówi wtedy, że wstrzymałoby.
  `no_live_reading` znaczy, że grzanie idzie za VT. `invalid` znaczy, że zapisanej wartości nie
  da się użyć: odcięcie jest wyłączone, sterowanie działa, a zgłoszenie naprawy je nazywa. Do
  tego `outdoor_cutoff_since`, `outdoor_cutoff_threshold` i `outdoor_cutoff_band`.

  Czujnik binarny **Odcięcie zewnętrzne** istnieje tylko przy włączonym sterowaniu i opcji; jest
  włączony, gdy sterowanie wstrzymuje przez nie grzanie. Przegląd na stronie Smart Boiler,
  **Kocioł teraz** i widżet w VTherm Dashboard mówią „VT woła — ogrzewanie wstrzymane powyżej
  20 °C (na zewnątrz 24 °C)”, z Twoimi wartościami; zakładka **Stan i alarmy** ma kartę
  **Odcięcie zewnętrzne**.

  Dziennik ma jeden wpis, gdy wstrzymanie się zaczyna, i jeden, gdy się kończy, z wartością,
  progiem i źródłem. Nie zapisuje nic wewnątrz pasma ani przy wyłączonym sterowaniu.
- **Monitor.** Jego analizy postojów, startów i przerw pomijają okresy, gdy odcięcie
  wstrzymywało. Pomiar strat ciepła budynku pomija całe doby, w których wstrzymywało, gdy VT
  wołał.
- **Limit otwartych zaworów** pomija tak samo przerwy i starty, które sam wywołał, a pomiar strat
  ciepła pomija dobę, w której wstrzymywał chciane ciepło łącznie przez ponad 6 godzin.
- **Po aktualizacji** wpis ze sterowaniem dostaje jednorazowe powiadomienie w Naprawach:
  „Odcięcie zewnętrzne działa od 20 °C”, które zatwierdzasz. Mówi, jak zmienić próg albo
  wyłączyć opcję. Nowy wpis ma odcięcie włączone, bez powiadomienia.

### 4.6 Opóźnienie włączenia z VT

Opóźnienie włączenia ustawia się w kotle centralnym VT (od 0 do 600 sekund). Jest dla wolnych
zaworów (na przykład głowic termoelektrycznych w ogrzewaniu podłogowym), żeby otworzyły się
przed startem kotła i jego pompy. Wtyczka nie ma własnego opóźnienia, poza limitem otwartych
zaworów, który czeka [czas otwierania](#start-dopiero-przy-otwartych-zaworach) przekaźnika.

- Gdy VT odlicza opóźnienie, a kocioł nie grzeje, wtyczka pokazuje „wyłączone” z powodem
  `activation_delay` i to, kiedy opóźnienie się kończy. Kocioł startuje, gdy VT włączy pomocnika. Przy
  włączonym limicie otwartych zaworów może ruszyć później: pomocnik jest włączony, a wtyczka pokazuje
  „wyłączone” z powodem `valves_opening`, aż minie czas otwierania przekaźnika.
- **Nie daje ciepła** zostaje wtedy wyłączony: opóźnienie jest częścią każdego startu. Zaraz po
  tym, gdy odcięcie zewnętrzne, limit otwartych zaworów albo najkrótsza przerwa wstrzymały ciepło,
  zostaje włączony przez opóźnienie VT, aż ciepło przyjdzie ([Nie daje ciepła](#nie-daje-ciepła)).
- **Jeśli palnik już się pali**, gdy VT zaczyna odliczać, wtyczka grzeje dalej, aż VT włączy
  pomocnika. Zawory są już otwarte, więc czekanie nic nie daje, a zatrzymanie kosztowałoby
  dodatkowy start palnika. Zdarza się to na końcu cykli VT: VT na chwilę wyłącza pomocnika, a gdy
  pokoje znów zawołają, odlicza opóźnienie. Wtyczka trzyma grzanie przez obie części, bez przerwy
  między nimi. Zdarza się to też po ponownym uruchomieniu
  ([Po ponownym uruchomieniu](#47-po-ponownym-uruchomieniu)).
  - Stan sterowania pokazuje powód `activation_delay_held`. **Wezwanie do grzania** zostaje
    włączone. Dziennik mówi „Grzanie podtrzymane przez opóźnienie włączenia VT”. Ten powód i
    przytrzymanie „wyłącz” z VT (`vt_off_held`,
    [4.3](#43-kiedy-grzanie-się-włącza-i-wyłącza)) nigdy nie występują razem: krok jest w jednym
    przytrzymaniu albo w drugim.
  - Podtrzymanie trwa najwyżej tyle, co opóźnienie VT i 30 sekund, licząc od ostatniego ogłoszenia
    odliczania przez VT (wartość tymczasowa). Każde nowe ogłoszenie zaczyna odliczanie od nowa, więc
    w sumie podtrzymanie może trwać dłużej niż jedno opóźnienie. Jeśli VT do tego czasu nie włączy
    pomocnika, wtyczka idzie za „wyłącz” z VT. Wtyczka podtrzymuje nawet wtedy, gdy pokoje w tym
    czasie przestają wzywać, bo VT nie daje o tym znaku. Dlatego ustaw opóźnienie włączenia w VT
    tylko tak długie, jak potrzebują zawory, by się otworzyć.
  - Nigdy nie trzyma grzania wbrew trybowi centralnemu VT „Stopped”, usterce kotła, wyłączeniu
    sterowania, oddaniu kotła ani pomocnikowi, który nie jest ani włączony, ani wyłączony. Gdy
    opóźnienie VT wynosi 0 albo nie jest jeszcze znane, nic nie jest podtrzymywane.
  - Gdy wtyczka zna płomień, nigdy nie zapala palnika, tak jak przytrzymanie „wyłącz” z VT
    ([4.3](#43-kiedy-grzanie-się-włącza-i-wyłącza)). Gdy płomień się nie pali albo kocioł grzeje
    ciepłą wodę, nic nie jest podtrzymywane, a zgaśnięcie płomienia albo start ciepłej wody kończy
    podtrzymanie. Bez sygnału płomienia, albo gdy jest niedostępny lub nieświeży, podtrzymanie
    liczy tylko czas, a na kotle z przekaźnikiem może wtedy znów zapalić palnik.

### 4.7 Po ponownym uruchomieniu

**Historia po starcie.** Gdy Home Assistant już wystartował, wtyczka czyta własną kopię
ostatnich 8 dni, a potem tylko czas od zapisu kopii (zobacz
„Skąd bierze się przeszłość” w [4.1](#41-monitorowanie-i-diagnoza-kotła)). W logu jest jeden wiersz na
start, który mówi, co przeczytała i ile to trwało.

**Okres rozpoznania.** Po starcie Home Assistant albo przeładowaniu VT wtyczka czeka, aż każda
strefa poda swój stan, najwyżej 10 minut. Strefy to pokoje, które wtyczka znała wcześniej — VT
przekazuje swoje termostaty dopiero wtedy, gdy je uruchamia. W tym czasie nie podejmuje nowych decyzji. Jeśli przed
ponownym uruchomieniem sterowała kotłem i nic się nie zmieniło, co by tego zabraniało,
zachowuje albo od razu przywraca swoje ostatnie polecenie. Jeśli coś
się zmieniło, najpierw oddaje kocioł.

**Opóźnienie VT po ponownym uruchomieniu.** VT przy starcie może trzymać pomocnika wyłączonego i
odliczać opóźnienie włączenia, zanim go włączy. Jeśli ostatnie polecenie wtyczki brzmiało
„grzej”, grzeje ona dalej przez okres rozpoznania, a potem, gdy palnik się pali — albo wtyczka
nie umie tego ocenić —, przez resztę opóźnienia VT. Opóźnienie VT nie dodaje więc po ponownym
uruchomieniu dodatkowego startu palnika. Jeśli VT nie włączy pomocnika w ciągu swojego opóźnienia
i 30 sekund, grzanie się kończy
([Opóźnienie włączenia z VT](#46-opóźnienie-włączenia-z-vt)).

W tym samym przypadku, jeśli VT nie ogłosił jeszcze odliczania, gdy okres rozpoznania się
kończy, jego „wyłącz” jest przytrzymywane od tej chwili, tak jak na końcu cykli VT
([4.3](#43-kiedy-grzanie-się-włącza-i-wyłącza)). Jeśli VT ogłosi odliczanie w czasie
przytrzymania, grzanie trwa przez nie, bez przerwy. Jeśli nie, grzanie kończy się wraz z końcem
przytrzymania. Gdy płomień się nie pali albo kocioł grzeje ciepłą wodę, tu też nic nie jest
przytrzymywane.

**Okres przejściowy.** Jeśli strefa staje się nieznana, gdy VT działa, jej ostatnia odpowiedź
jest zachowywana przez 10 minut. Potem strefa wypada, a decydują pozostałe. **Stan sterowania**
podaje strefy, których nie widzi, w atrybucie `unknown_zones`.

**Żadna strefa nie odpowiada.** Jeśli po tych okresach wszystkie strefy są nieznane albo pomocnik
VT nie jest ani włączony, ani wyłączony, nic nie może poprosić o ciepło:

| Twoja instalacja | Co się dzieje |
|---|---|
| Działający termostat albo regulator pokojowy (zobacz niżej) | kocioł jest mu oddawany |
| Brak działającego termostatu | wtyczka trzyma grzanie wyłączone; **nie** oddaje kotła |

W obu przypadkach pojawiają się alarm („Sterowanie: żadna strefa nie odpowiada” albo
„Sterowanie: decyzja VT nieznana”) i zgłoszenie w Naprawach. Sterowanie wraca samo, gdy strefa
albo pomocnik znów odpowie.

**Działający termostat** to jedno z:

- termostat OpenTherm podłączony do zacisków termostatu bramki;
- na ścieżce przez encję z topologią wirtualną zaznaczona opcja „Kocioł ma własny regulator
  pokojowy”;
- na przekaźniku ta opcja razem ze stanem przekaźnika po oddaniu sterowania ustawionym na
  „włączony”.

**Termostat, którego VT nie uruchomił**, liczy się jako nieznany, nawet po okresie rozpoznania.
VT może pokazywać taki termostat jako „wyłączony”, dopóki go nie uruchomi. Wtyczka nie czyta tego
„wyłączony” jako „brak zapotrzebowania”.

### 4.8 Ciepła woda

Rodzaj kotła mówi, czy kocioł grzeje ciepłą wodę: jednofunkcyjny bez ciepłej wody,
jednofunkcyjny z zasobnikiem, dwufunkcyjny (ciepła woda przepływowa) albo dwufunkcyjny
z wbudowanym zasobnikiem. Dla każdego kotła, który grzeje ciepłą wodę, ekrany pytają, czy
**ciepła woda ma priorytet**:

- **Z priorytetem** (domyślnie) — gdy kocioł grzeje ciepłą wodę, pomieszczenia nie dostają
  ciepła. Tak jest zwykle w kotle dwufunkcyjnym i przy zasobniku ładowanym przez zawór
  trójdrogowy. **Nie daje ciepła** jest wtedy włączony na czas poboru, z powodem „ciepła woda”.
- **Bez priorytetu** — ciepła woda i ogrzewanie działają razem (zasobnik ładowany równolegle,
  bufor, kocioł dwufunkcyjny, który dzieli ciepło). Ciepła woda nie liczy się wtedy jako ciepło,
  którego brakuje pomieszczeniom.

Przy złej odpowiedzi **Nie daje ciepła** myli się podczas ciepłej wody: algorytm strefy, który go
czyta, wstrzymuje naukę bez potrzeby albo uczy się z poborów, które zabrały pomieszczeniom ciepło.
Rozróżnianie, czy kocioł grzał dom, czy wodę, od niej nie zależy.

Odpowiedź dotyczy też zaworu mieszającego, który wtyczka prowadzi przez położenie. Z priorytetem
zawór jest wstrzymywany, gdy grzeje się ciepła woda ([4.4](#44-temperatura-wody)): tylko się
przymyka, stoi nie szerzej, niż pozwala woda kotła, i dopiero po 22 minutach może się trochę
otworzyć. Błędnie ustawiony priorytet zostawia podłogę chłodniejszą, niż trzeba, w czasie ciepłej
wody. Przy błędnym braku priorytetu zawór może się szeroko otworzyć, gdy ciepło nie dopływa, i
zamknąć się dla bezpieczeństwa, gdy dojdzie do niego gorąca woda, która została w rurach.
Priorytet wyłącz tylko wtedy, gdy pokoje dalej dostają ciepło, gdy grzeje się ciepła woda
(zasobnik z własną pompą obok ogrzewania, bufor, kocioł dwufunkcyjny, który dzieli się ciepłem).
Woda kotła jest wtedy bardzo gorąca. Podłoga zależy od swojego zaworu i własnego ogranicznika
bezpieczeństwa.

**Kocioł sam prowadzi ciepłą wodę.** Grzeje ją według własnej zadanej i własnej histerezy
załączania: zasobnik jest ładowany, gdy spadnie tyle poniżej zadanej, aż do niej dojdzie. Wtyczka
pokazuje, jak zachowuje się kocioł. Sama nigdy nie zapisuje niczego do ciepłej wody: ani zadanej,
ani włączenia, i nie ma harmonogramu. **Grzej wodę teraz** ([niżej](#grzej-wodę-teraz)) tylko
prosi, a działa Twoja własna automatyzacja. W sekcji **Ciepła woda** możesz wskazać, każde
opcjonalnie i tylko tam, gdzie kocioł grzeje ciepłą wodę:

- **Temperaturę ciepłej wody** — w zasobniku albo na wyjściu kotła dwufunkcyjnego (OpenTherm ID
  26; w firmware OTGW `Tdhw`).
- **Zadaną ciepłej wody, potwierdzoną przez kocioł** (ID 56; `TdhwSet`).
- **Twoją encję, która zmienia zadaną ciepłej wody** — liczbę, pole liczbowe, podgrzewacz wody
  albo termostat (climate), np. wybraną temperaturę c.w.u. w EMS-ESP, własną liczbę z szablonu
  albo „DHW Control” z firmware OTGW. Nigdy encję Versatile Thermostat, bo ciepła woda nie ma
  termostatu VT. Wybrana sama, jej wartość jest pokazywana jako zadana.
- **Ciepłą wodę włączoną** — włączone, gdy termostat lub bramka pozwala kotłowi grzać ciepłą wodę
  (bit mastera; `dhw_enable` w firmware OTGW).
- Na poziomie zaawansowanym: **Twoje włączanie ciepłej wody** (przełącznik, lista wyboru albo
  pomocnik włącz/wyłącz) oraz **histerezę załączania ciepłej wody w kotle**. Histereza załączania to
  ustawienie kotła, którego OpenTherm nie przenosi (w EMS-ESP „histereza załączania”). Z nią
  kafelek pokazuje zakres kotła.

Żadna z Twoich encji ciepłej wody nie może być encją, którą sterowanie zapisuje lub czyta — jego
encją nastawy, przełącznikiem grzania, przełącznikiem sterowania zewnętrznego, odczytem zwrotnym
ani nastawą termostatu ściennego. Sterowanie zapisałoby wodę grzewczą w zadanej ciepłej wody albo
wyłączyło ciepłą wodę. Ustawienia odrzucają taki wybór, niezależnie od tego, co wypełnisz
najpierw. Opcje, które mimo to go mają — edytowane ręcznie albo zapisane przed tym sprawdzeniem —
blokują sterowanie ([7.2](#72-sterowanie)). Przy typie kotła bez ciepłej wody encje ciepłej wody
zapisane wcześniej zostają ukryte i nieużywane, i nic nie jest z nimi porównywane.

**Ciepła woda użytkowa (c.w.u.) aktywna**, też w sekcji **Ciepła woda**, jest włączona tylko
wtedy, gdy kocioł grzeje ciepłą wodę — to nie **Ciepła woda włączona**, która jest włączona cały
dzień. Gdy ciepła woda leci, sterowanie nie ocenia niczego, co pobór może wyjaśnić
([6.2](#62-zmiany-z-zewnątrz)).

Prawdziwy pobór albo ładowanie trwa dużo krócej niż 2 godziny: pełny zasobnik 200 litrów nagrzewa
się w około pół godziny przy 20 kW. Dlatego gdy **Ciepła woda użytkowa (c.w.u.) aktywna** pokazuje
włączenie bez przerwy przez ponad 2 godziny, sterowanie przestaje brać to za ciepłą wodę, dopóki
raz nie pokaże wyłączenia. Zgłoszenie w Naprawach ją wskazuje ([7.4](#74-łączność)).

Bez sygnału ciepłej wody ciepła woda jest rozpoznawana po płomieniu, który pali się, gdy **C.o.
aktywne** jest wyłączone. Takie palenie trwające ponad 2 godziny bez przerwy też nie jest dla
sterowania ciepłą wodą, a zgłoszenie wskazuje **C.o. aktywne**. Sygnał niedostępny przez chwilę nie
przerywa. Prawdziwego poboru krótszego niż 2 godziny to nie zmienia.

Z bramką OpenTherm w Home Assistancie temperatura, zadana i „włączona” są podpowiadane przy nowym
wskazywaniu sygnałów. Przez MQTT firmware OTGW są podpowiadane podobnie, a jako encja zadanej —
Twoja encja do zapisu, która czyta `TdhwSet`, a bez niej termostat „DHW Control” z samego firmware.
Integracja bramki nie ma encji, która zmienia zadaną: wtedy kafelek ją pokazuje i mówi, że zmienia
się ją w kotle albo w jego własnej integracji.

Kafelek **Ciepła woda** na stronie Smart Boiler ([4.12](#412-strona-smart-boiler-i-karty)) pokazuje:

- temperaturę;
- potwierdzoną zadaną;
- zakres kotła, gdy wskażesz jego histerezę;
- to, czy kocioł grzeje teraz wodę;
- ostatnie ładowanie: kiedy, jak długo, temperaturę zasobnika na jego początku i końcu;
- dzisiejsze ładowania.

Przy zasobniku z priorytetem czas ładowań to czas, w którym pokoje nie dostawały ciepła. Bez
histerezy kotła kafelek zasobnika pokazuje różnicę widzianą przy ostatnich ładowaniach: jak daleko
poniżej zadanej był zasobnik, gdy każde się zaczynało — ich medianę, od 3 ładowań, w przybliżeniu,
bo odczyt może mieć minutę. Gdy ciepła woda jest wyłączona w kotle lub w bramce, kafelek mówi to
wprost; nie ma zgłoszenia do naprawy, bo ludzie wyłączają ją celowo.

Administrator może z kafelka używać Twoich własnych encji, akcjami samego Home Assistanta, tak jak
zrobiłaby to karta pulpitu: ustawić zadaną w granicach minimum i maksimum samej encji oraz włączyć
lub wyłączyć ciepłą wodę. Gdy brakuje formularza zadanej, kafelek mówi dlaczego: nie wskazano
encji do zmiany zadanej, Twoja encja jest niedostępna albo nie podaje zakresu.

Po zmianie zadanej kafelek mówi „czekam na kocioł”, dopóki potwierdzona zadana się nie zgodzi, i
„kocioł nie potwierdził”, jeśli nie zgodzi się w ciągu 2 minut. Gdy Twoje włączanie i „włączona”
z kotła różnią się dłużej niż minutę, mówi, że polecenie nie zostało przyjęte.

Za wysoka zadana parzy w kranie; kocioł może trzymać wartość w pamięci, która zużywa się przy wielu
zapisach, a zostawione wyłączenie oznacza brak ciepłej wody, aż ktoś to zauważy. **Grzej wodę
teraz** na kafelku składa prośbę ([niżej](#grzej-wodę-teraz)).

#### Grzej wodę teraz

OpenTherm nie ma polecenia „naładuj zasobnik teraz”, a każdy interfejs kotła robi to po swojemu.
Dlatego **Grzej wodę teraz** tylko prosi: włącza czujnik binarny **Ciepła woda: prośba o grzanie
teraz**. Reaguje na niego Twoja własna automatyzacja, tak jak potrzebuje Twój kocioł — podnosi na
chwilę zadaną albo uruchamia Twój skrypt
([13](#13-przykłady-automatyzacji)). Wtyczka nie zapisuje przy tym niczego do kotła.

Prośbę składasz:

- przyciskiem **Grzej wodę teraz** na kafelku **Ciepła woda**;
- przyciskiem wtyczki **Grzej wodę teraz**;
- akcją `vtherm_smart_boiler.heat_hot_water_now`, która nie przyjmuje żadnego pola.

Osoba musi być administratorem do każdego z nich; automatyzacja może prosić zawsze. Wszystkie trzy
istnieją tylko tam, gdzie typ kotła grzeje ciepłą wodę.

Naciśnięcie jest odrzucane, z powodem, gdy:

- typ kotła nie grzeje ciepłej wody;
- prośba jest już włączona;
- kocioł już grzeje ciepłą wodę: **Ciepła woda użytkowa (c.w.u.) aktywna** jest włączona. Odczyt
  włączony ponad 2 godziny jest zablokowany ([wyżej](#48-ciepła-woda)) i niczego nie odrzuca.

Wtyczka sama wyłącza prośbę, więc nigdy nie zostaje włączona, a Twoja automatyzacja nie musi jej
wyłączać:

- gdy **Ciepła woda użytkowa (c.w.u.) aktywna** się włączy: kocioł zaczął grzać ciepłą wodę;
- w przeciwnym razie po 5 minutach: „bez grzania w wyznaczonym czasie”, gdy **Ciepła woda użytkowa
  (c.w.u.) aktywna** pokazuje wyłączenie, „nie wiadomo”, gdy nie jest wskazana, jest niedostępna,
  nieaktualna albo zablokowana;
- gdy Home Assistant albo wtyczka się zatrzyma, a prośba jest włączona: „przerwana przez
  zatrzymanie”. Po restarcie wraca wyłączona, nigdy znów włączona.

Przy każdym końcu wtyczka wysyła zdarzenie `vtherm_smart_boiler_hot_water_request_ended`, raz, gdy
czujnik pokazuje już prośbę wyłączoną. Jego dane: `outcome` (`charge_started`, `no_charge`,
`unknown` albo `cut_by_stop`) oraz kiedy złożono prośbę, kiedy się skończyła i kiedy ruszyło
grzanie (`asked_at`, `ended_at`, `charge_at`, to ostatnie puste bez grzania). Prośba przerwana
awarią Home Assistanta jest zgłaszana raz, gdy Home Assistant znów wystartuje. Automatyzacji,
która przywraca Twoją zadaną, wystarcza więc ten jeden wyzwalacz, cokolwiek zakończyło prośbę
([13](#13-przykłady-automatyzacji)).

5 minut liczy własny zegar Home Assistanta, więc cofnięty zegar ich nie skraca ani nie wydłuża.
Atrybuty czujnika mówią, kiedy złożono prośbę i kiedy najpóźniej się skończy, oraz jak skończyła
się ostatnia: kiedy ją złożono, kiedy się skończyła i kiedy ruszyło grzanie. Kafelek pokazuje to
samo — „prośba o 14:35”, „kocioł grzeje ciepłą wodę od 14:36”, „kocioł nie zaczął grzać ciepłej
wody w ciągu 5 min” — albo powód odrzucenia naciśnięcia. Przycisk kafelka jest wyszarzony, gdy
prośba jest włączona. Dziennik zapisuje każdą prośbę i to, jak się skończyła.

Bez **Ciepła woda użytkowa (c.w.u.) aktywna** wtyczka nie widzi, że kocioł grzeje ciepłą wodę:
prośba trwa wtedy zawsze swoje 5 minut i kończy się „nie wiadomo”. Wskaż ten sygnał, żeby prośba
kończyła się, gdy grzanie rusza.

Dawne wbudowane „grzej wodę teraz” wtyczki, które podnosiło zadaną przez Twoją encję i ją
przywracało, zniknęło. Zadaną, którą zostawiło podniesioną, wtyczka przywraca raz przy pierwszym
starcie po aktualizacji: tylko gdy Twoja encja albo kocioł wciąż pokazuje podniesioną wartość, i
sprawdza ją z zadaną potwierdzoną przez kocioł. Jeśli to się nie uda, zgłoszenie w Naprawach
podaje wartość do ustawienia ręcznie ([7.5](#75-monitor-i-sama-wtyczka)).

### 4.9 Otwarte okna

Otwartymi oknami zajmuje się VT. Jego własne wykrywanie okna — czujnik okna albo automatyczne
wykrywanie po szybkości zmian temperatury — wyłącza strefę albo obniża jej nastawę; taka strefa
przestaje wołać o ciepło. Wtyczka nie ma własnej obsługi okien, która dotykałaby ogrzewania. Tylko
nie uznaje pokoju z otwartym oknem za strefę krytyczną ([Encje](#9-encje)), pomija go w ocenie
długiego palenia i wstrzymuje tę ocenę, gdy okno stoi otwarte długo ([7.1](#71-kocioł-i-woda)).

**Gdzie wtyczka widzi otwarte okno.** W trzech miejscach, dla każdego pokoju:

- VT trzyma strefę wyłączoną z powodu okna;
- automatyczne wykrywanie okna w VT mówi, że okno jest otwarte;
- czujnik okna, który VT nazywa w ustawieniach termostatu, pokazuje „włączony” (twoje własne
  urządzenie; wtyczka czyta jego stan w Home Assistancie).

Pokoju **bez czujnika okna i bez automatycznego wykrywania w VT** wtyczka nie widzi: jego otwarte
okno wygląda jak pokój, który się nie nagrzewa. Gdy taki pokój ma okno, które otwierasz,
**włącz w VT automatyczne wykrywanie okna**. Wtyczka niczego w VT nie włącza.

### 4.10 Obiegi i strefy

Każdy obieg ma w menu ustawień własną pozycję, **Obieg: <nazwa>**. Aby dodać kolejny, w **Ogólne**
przełącz **Poziom szczegółowości** na zaawansowany, a potem wybierz **Dodaj obieg**; w sumie mogą
być cztery. Na poziomie prostym menu nie ma ani **Dodaj obieg**, ani obiegów poza pierwszym; te,
które dodałeś, działają dalej.

Obieg to część instalacji zasilana w jeden sposób, wybrany jako jego **Typ obiegu**:

- **Prosto z kotła** — obieg, który dostaje wodę kotła taką, jaka jest, bez mieszacza. Może ich
  być kilka: dwa obiegi, każdy z własną pompą albo zaworem strefowym, zawór przełączający, który
  zasila jeden obieg naraz, albo podłoga za wymiennikiem ciepła. Pętla za zaworem RTL (ogranicznik
  powrotu) też nie jest zaworem mieszającym: wpisz ją tutaj. Jego formularz pyta zaraz po typie:
  **Pętle podłogówki bez własnego mieszacza** — Tak, Nie albo Nie wiem. Odpowiedź nie czeka na
  pokoje z VT, więc da się ją dać już przy pierwszej konfiguracji.
  - „Tak” wymaga najwyższej temperatury wody obiegu — granicy podłogi od instalatora albo z
    instrukcji: za gorąca woda może uszkodzić podłogę. Norma europejska EN 1264 ogranicza
    powierzchnię podłogi do 29 °C, 35 °C przy krawędziach i 33 °C w łazienkach. Uponor pokazuje,
    że typowa podłoga przekracza 29 °C powyżej zasilania około 54 °C, więc granica to często
    tyle albo mniej.
  - **Limit wtyczki niczego nie odcina.** Ogranicza tylko nastawę, którą wysyła wtyczka, a jej
    alarm może oddać kocioł. Gdy wtyczka nie steruje kotłem — po oddaniu, przy wyłączonym Home
    Assistancie — obowiązują własne ustawienia kotła. Zamontuj więc na zasilaniu podłogi osobny
    ogranicznik temperatury, który wyłącza pompę podłogi, jak wymagają producenci ogrzewania
    podłogowego, i ustaw też własne maksimum kotła.
  - Dopóki odpowiedź nie brzmi „Tak” albo „Nie”, sterowanie jest wyłączone, a naprawa wskazuje
    obieg. Pokój tego obiegu oznaczony jako podłogówka liczy się jak „Tak”.
  - Przy pętlach podłogówki na tym obiegu (odpowiedź „Tak” albo pokój oznaczony jako podłogówka)
    pole najwyższej temperatury wody mówi, co wpisać. Wartość powyżej 55 °C raz prosi o
    potwierdzenie, które nazywa ryzyko: ta sama wartość wysłana ponownie zostaje, bo podłogę
    oceniasz Ty. Potwierdzenie zostaje zapisane przy obiegu, więc kolejny zapis już nie pyta;
    nowa wartość powyżej 55 °C pyta znowu. Podłoga bez mieszacza na obiegu, który dzielą
    grzejniki, albo zasilanym prosto, dostaje wodę kotła taką, jaka jest: tym bardziej potrzebny
    jest ogranicznik, a formularz raz ostrzega powyżej 55 °C.
  - **Woda tego obiegu** — **Krzywa główna** (pierwsza odpowiedź), **Własna krzywa** albo
    **Stała temperatura**. Przy jednym obiegu prosto z kotła możesz ją zostawić. Przy dwóch albo
    więcej sterowanie jest wyłączone, dopóki każdy nie ma odpowiedzi, a po aktualizacji pyta o
    nią zgłoszenie w Naprawach (niżej). Nachylenie i przesunięcie krzywej ustawiasz na stronie
    Smart Boiler; formularz wypełnia zwykłe nachylenie wtyczki dla podłóg. Obieg z pokojami z
    podłogówką wymaga własnej krzywej albo stałej temperatury: krzywa główna jest dla grzejników i
    może być za gorąca dla podłogi. Najwyższa temperatura wody każdego obiegu jest sprawdzana, a
    komunikat wymienia obieg.
  - **Najwyższa temperatura wody obiegu bez mieszacza ogranicza wodę kotła dla całego domu**, kto
    by nie wzywał. Grzejniki na innym obiegu nigdy więc nie dostaną więcej, niż może mieć
    podłoga. Dom, w którym grzejniki potrzebują więcej, potrzebuje mieszacza na obiegu podłogi.
  - **Temperatura wody dla podłogówki**, zaraz pod listą pokoi z podłogą — gdy dzielą one obieg z
    grzejnikami i nic ich nie rozdziela, mogą dostać własną wodę: **Krzywa główna** (pierwsza),
    **Własna krzywa** albo **Stała temperatura**. Przy pustym polu podłoga idzie za krzywą grzejników. Liczy się tylko wtedy, gdy grzeją same pokoje z podłogą; gdy wzywają
    też grzejniki, podłoga dostaje ich wodę. Wybierz krzywą główną, gdy pętle mają ogranicznik
    powrotu, mieszacz ustawiony ręcznie albo są na powrocie grzejników: podłoga na powrocie
    grzejników ma wodę tylko wtedy, gdy mają ją grzejniki, a za mieszaczem ustawionym ręcznie
    chłodniejsza woda kotła ochładza też podłogę. Za wrażliwą okładziną nie dawaj podłodze
    własnej wody albo daj krzywą bliską głównej.
  - Podłoga za **wymiennikiem ciepła**: wpisz jej najwyższą wodę dla strony kotła — granica
    podłogi plus różnica na wymienniku, 2 do 6 K. Ta różnica maleje wraz z obciążeniem, więc w
    łagodną pogodę podłoga mogłaby dostać więcej, niż wynosi jej granica: zamontuj jej własny
    ogranicznik za wymiennikiem.
  - Za **sprzęgłem hydraulicznym** albo buforem woda może być chłodniejsza niż kotła, gdy obiegi
    pobierają więcej, niż daje pompa kotła (około 13 K przy 2,5-krotnym przepływie). Wtyczka
    trzyma własną wodę kotła, a nie wodę przy sprzęgle.
  - Za **zaworem przełączającym**, który zasila jeden obieg naraz, wtyczka nie widzi zaworu;
    podłoga jest bezpieczna, bo jej najwyższa woda ogranicza wodę.
- **Termostatyczny zawór mieszający (stały)** — formularz pyta o jego nastawę (**Nastawa
  zaworu**): mówi strefom, jaką wodę dostają. Bez własnej wody kocioł idzie po krzywej, a zawór stoi otwarty, gdy woda jest na
  poziomie nastawy lub niżej. Z **własną krzywą** albo **stałą temperaturą** pokoje za nim
  ustalają wodę obiegu zaworu plus jego zapas (na początku 10 K), do nastawy zaworu plus zapas
  ([4.4](#44-temperatura-wody)).
- **Sterowany przez inną automatykę** — mieszacz albo pompa, którymi steruje coś innego; wtyczka
  nigdy nimi nie steruje. Może wskazać encję włączoną, gdy chce ciepła (**Obieg prosi o
  ciepło**), i potrzebną wodę (wartość albo encja, której odczyt ma pierwszeństwo). Potrzeba jest
  dla odbiornika, który chce wody cieplejszej, niż daje krzywa, niezależnie od pogody —
  nagrzewnicy, wentylacji, zasobnika — i nic nie jest do niej doliczane. Gdy prosi, woda trzyma co
  najmniej tę potrzebę. Formularz pyta **Obieg ma własny mieszacz**: Tak albo Nie. Bez odpowiedzi
  wszystko działa jak dotąd, z wpisaną potrzebą. Po odpowiedzi wybierasz **Woda tego obiegu**
  (krzywa główna, własna krzywa albo stała temperatura), a wtyczka sama wylicza wodę; wpisana
  dotąd „Potrzebna temperatura wody” jest pokazana i po Twoim „tak” staje się stałą temperaturą.
  Potrzeba odczytana z encji działa dalej, dokładna, a liczy się wyższa z niej i z wybranej wody.
  - Z mieszaczem: obieg ma pole zapasu, jak mieszacz prowadzony przez wtyczkę.
  - Bez mieszacza — sama pompa nie schładza wody —: podłoga potrzebuje swojej najwyższej wody
    oraz własnej krzywej albo stałej temperatury, a ta najwyższa woda ogranicza wodę kotła dla
    całego domu. Błędne „Tak” może wpuścić w podłogę za gorącą wodę.
  - Gdy limit otwartych zaworów jest włączony, a obieg prosi przez encję, jego
    prośba czeka na otwarte zawory jak prośba pokoju. Przechodzi tylko z zaznaczonym **Ma własną
    drogę dla wody** i z **Jego droga jest otwarta**, jeśli ją wskażesz ([Obieg z własną drogą
    dla wody](#obieg-z-własną-drogą-dla-wody)).
- **Zawór mieszający prowadzony przez wtyczkę** — obieg za zaworem mieszającym z siłownikiem,
  najczęściej podłogówka. Wtyczka wylicza własną wodę obiegu i prowadzi zawór
  ([niżej](#obieg-za-zaworem-mieszającym)).
- **Mieszany przez kocioł** (drugi obieg grzewczy kotła) — ustawiany tylko przez ESPHome i przez
  EMS-ESP bez jednostki sterującej kotła ([niżej](#obieg-mieszany-przez-kocioł)).

**Po aktualizacji** zgłoszenie w Naprawach z formularzem, **Podaj, jaką wodę dostają obiegi
grzewcze**, pyta domy, które potrzebują odpowiedzi. Są to dwa lub więcej obiegów zasilanych prosto
z kotła (sterowanie jest wyłączone, dopóki nie odpowiesz) i obieg sterowany przez inną automatykę
(do czasu odpowiedzi działa jak dotąd). Dla każdego obiegu pyta o jego wodę, a tam, gdzie
podłodze jej brakuje, o najwyższą wodę. Odpowiedź częściowa zostawia
zgłoszenie z resztą.

Drugie, **Wybierz wodę dla podłogówki**, pyta tam, gdzie podłogówka dzieli z grzejnikami obieg
prosto z kotła, a jej wody nikt jeszcze nie wybrał. Do czasu odpowiedzi sterowanie działa jak
dotąd. Pierwsza odpowiedź, **Zostaw jak jest (krzywa główna)**, jest już zaznaczona: wyślij ją, a
nic się nie zmieni. Każda odpowiedź kończy pytanie na stałe. Gdy obieg ma własną wodę, podłoga
dostaje dziś właśnie ją, więc krzywa główna byłaby tam zmianą i żadna odpowiedź nie jest
zaznaczona. Co znaczy każda odpowiedź, jest wyżej, przy **Temperatura wody dla podłogówki**.

Trzecie, **Wysoki limit wody dla podłogówki**, pyta tam, gdzie najwyższa woda podłogi jest powyżej
55 °C i nikt jej nie potwierdził, także gdy podłoga jest sama w obiegu. **Zostaw** potwierdza
wartość, a **Zmień limit** pyta o inną. Do czasu odpowiedzi sterowanie działa z wpisanym limitem.
Każdy inny dom nie jest o nic pytany.

**Zanim woda zostanie zapisana**, te zgłoszenia proszą o potwierdzenie dwóch rzeczy w osobnym
kroku, z przyciskami **Zapisz** i **Wróć**. Przed **Zapisz** nic nie jest zapisywane.

- **Czy podłoga ma zabezpieczenie przed przegrzaniem?** — gdy podłoga dostaje własną wodę. Wtyczka
  nie wie, czy podłogę chroni ogranicznik temperatury. Musi on działać bez prądu i bez wtyczki.
  Ogranicznik powrotu (RTL) na pętli ogranicza wodę, która wraca, a nie tę, która wpływa. Krok
  podaje najniższą i najwyższą wodę, jaką podłoga dostaje, gdy kotłem steruje wtyczka: nie
  chłodniejszą niż **Najniższa temperatura wody** i nie cieplejszą niż **Najwyższa temperatura
  wody** obiegu. Za mieszaczem, który prowadzi inna automatyka, wodę ustala mieszacz, więc krok nie
  podaje stopni.
- **Wysokie maksimum** — do codziennej pracy woda podłogówki nie powinna przekraczać 45 °C. Powyżej
  krok prosi, by sprawdzić, czy podłoga tego potrzebuje. 55 °C to granica bezpieczeństwa dla
  wylewki i rur, a nie temperatura do codziennej pracy. Asfalt lany znosi najwyżej 45 °C. Woda
  powyżej 55 °C może spowodować pęknięcie wylewki, wypaczyć podłogę i uszkodzić rury. Zostaw taką
  wartość tylko za zgodą instalatora. To ostrzeżenie pokazuje się zawsze, gdy podłoga dostaje
  własną wodę. Przy krzywej głównej pokazuje się, dopóki raz nie potwierdzisz tej wartości.

Pod wrażliwą okładziną, np. drewnem, trzymaj własną krzywą podłogi blisko głównej, żeby woda się
nie wahała.

**Ostrzeżenia formularza obiegu** stoją przy polach, których dotyczą, wszystkie naraz. Wystarczy
jedno potwierdzenie: na stronie ustawień przycisk **Zostaw moją odpowiedź i zapisz**, a w
formularzu ustawień Home Assistanta te same odpowiedzi wysłane ponownie. Zatwierdzona odpowiedź nie
ostrzega znowu, dopóki jej nie zmienisz.

**Własna krzywa obiegu zachowuje swoje nachylenie.** Wtyczka zapisuje je raz, gdy obieg po raz
pierwszy jest zapisywany z własną krzywą. Późniejsze oznaczenie pokoi jako podłogówka go nie
zmienia. Przy nachyleniu 1,2, czyli startowym dla grzejników, woda ma około 46 °C przy 0 °C na
zewnątrz, a przy 0,5 ma 31 °C: podłoga przez dużą część zimy dostawałaby wodę o swojej najwyższej
temperaturze. Dlatego formularz przy zapisie ostrzega, gdy podłogówka jest na krzywej bardziej
stromej niż 0,6, i podaje jej nachylenie. Zapisz, a potem zmniejsz nachylenie na stronie Smart Boiler
([4.4](#44-temperatura-wody)). O nachyleniu, które zostawisz, formularz nie ostrzega znowu, dopóki
się nie zmieni.

Przy pierwszej konfiguracji wtyczka nie zna jeszcze pokoi z VT. Jedyny obieg w domu, gdy jego zawór
prowadzi wtyczka, działa wtedy z nachyleniem 1,2, za ciepłym dla podłogi. Po konfiguracji otwórz ten
formularz ponownie, oznacz pokoje z podłogówką i zapisz: wtyczka zapisze pasujące nachylenie, 0,5,
gdy podłogówka jest we wszystkich.

To ostrzeżenie pojawia się tam, gdzie obieg grzeje samą podłogówkę, albo gdy podasz, że obieg bez
zaworu zasila pętle podłogowe, i nie oznaczysz żadnego jego pokoju. Obieg sterowany przez inną
automatykę albo mieszany przez kocioł dostaje je przy każdej podłodze. Gdy w innym obiegu grzejniki
dzielą krzywą z podłogą, ostrzeżenia nie ma: nachylenie musi pasować do nich, a wodę podłogi
ogranicza tylko najwyższa temperatura wody obiegu. Nie ma go też, gdy do obiegu z krzywą od 0,5
dojdzie pokój z grzejnikami: zwiększ wtedy nachylenie, bo inaczej ten pokój będzie niedogrzany.

Pokoje są z VT: to termostaty, które VT przekazuje wtyczce i liczy dla kotła centralnego (w VT
zaznaczone **Używane przez kocioł centralny**). Wtyczka nie prowadzi listy pokoi. Przy jednym
obiegu wszystkie pokoje są w nim, a jego formularz pyta tylko, które pokoje mają podłogówkę albo
konwektory; pozostałe to grzejniki. Przy kilku obiegach każdy wymienia zasilane pokoje (obszar
dopisuje swoje pokoje przy zapisie), a z nich te z podłogówką albo konwektorami. Gdy dodasz
drugi obieg, pierwszy zatrzymuje wszystkie pokoje, których nie bierze nowy; gdy zostanie jeden
obieg, znów obejmuje wszystkie pokoje.

Pokój zasilany przez dwa obiegi — grzejnik z jednego, pętla podłogówki z drugiego — trafia do
każdego przez swoje urządzenia (**Pojedyncze urządzenia pokoju**, poziom zaawansowany);
pozostaje jednym pokojem, liczonym raz. Pokój poza obiegami liczy się do tego, ile pokoi woła o
ciepło, ale nie do wody żadnego obiegu.

Termostaty VT, których jego kocioł centralny nie liczy, wymieniają naprawy, osobna dla każdego
termostatu: zaznacz je w VT, gdy kocioł grzeje ich pokój i mają prosić o ciepło. Dwa rodzaje są
pominięte celowo i wtyczka je rozróżnia:

- **Termostat nadrzędny nad innymi termostatami VT.** Pokój z dwoma rodzajami urządzeń — pętlą
  podłogówki na przekaźniku i głowicą grzejnika — ma po jednym termostacie VT na rodzaj. Nad
  nimi jest „termostat na klimacie”, którego urządzeniami są te termostaty: jedna nastawa, presety
  i harmonogram dla pokoju. Kocioł centralny VT liczy dwa termostaty pod nim, nie nadrzędny,
  inaczej pokój liczyłby się dwa razy. Wtyczka rozpoznaje taki termostat z ustawień VT (wśród
  jego urządzeń jest termostat VT) i nigdy go nie wymienia. Pokój nosi nazwę nadrzędnego,
  a wołanie o ciepło, obieg i odbiorniki pochodzą z termostatów pod nim.
- **Strefa celowo poza kotłem** — na przykład grzejnik zostawiony otwarty, bez harmonogramu,
  jako obejście obiegu. Z ustawień VT nie da się jej odróżnić od pominiętego zaznaczenia, więc
  naprawa pyta: **Napraw** oznacza wybrane jako celowo poza kotłem, w ich obiegu. Taka strefa
  dostaje wodę obiegu i nigdy nie prosi o ciepło. Nie jest pokojem, więc nie bierze udziału
  w „Nie daje ciepła” ani sprawdzeniach pokoi. Jej zawór lub przekaźnik, gdy wtyczka potrafi go
  odczytać, liczy się jako droga dla wody w alarmie braku przepływu. Zaznacz więc tylko
  termostat, przez którego grzejnik naprawdę płynie woda obiegu: zaznaczony tu grzejnik elektryczny
  mógłby ukryć prawdziwe ostrzeżenie. Termostatu niezaznaczonego wtyczka nie sprawdza: gdy jego
  grzejnik jest otwarty, a wszystkie pokoje zamknięte, ostrzeżenie byłoby fałszywe. Formularz
  obiegu (**Celowo poza kotłem**) pokazuje ten wybór i pozwala go cofnąć.

#### Obieg za zaworem mieszającym

Wybierz **Zawór mieszający prowadzony przez wtyczkę** jako typ obiegu, gdy obieg zasila zawór
mieszający z siłownikiem — najczęściej podłogówka obok grzejników zasilanych prosto z kotła.
Wtyczka wylicza wtedy własną wodę obiegu, prowadzi zawór i prosi kocioł o wodę na tyle ciepłą,
by zawór miał z czego mieszać ([4.4](#44-temperatura-wody)). Pompa obiegu zostaje po stronie
twojej instalacji: wtyczka jej nie przełącza. Jedna instalacja może mieć kilka takich obiegów, w
sumie do czterech obiegów; **Dodaj obieg** jest w menu na poziomie zaawansowanym
([wyżej](#410-obiegi-i-strefy)). Na przekaźniku (kocioł włącz/wyłącz) wtyczka nie ustala temperatury
wody, więc nie może prowadzić zaworu mieszającego: sterowanie zostaje wyłączone z tym powodem.

Formularz pyta, oprócz pokoi i tego, które z nich mają podłogówkę:

- **Najwyższa temperatura wody** — wymagana. Woda obiegu i zawór nigdy jej nie przekraczają. Dla
  podłogi formularz proponuje 45 °C, granicę jastrychu z asfaltu lanego; jastrychy cementowe i
  anhydrytowe pozwalają na 55 °C (DIN 18560-2 z EN 1264-4). Zapytaj instalatora, jaki masz
  jastrych. Za wysoka: gorący jastrych może pęknąć, a podłoga się wypaczyć. Za niska: pokoje
  marzną w mrozy. Powyżej 55 °C formularz raz prosi o potwierdzenie, jak dla podłogi bez
  mieszacza.
- **Jego woda podąża za** — **Własną krzywą** (domyślnie) albo **Stałą temperaturą**.
  - **Stała temperatura** (20–70 °C): ta sama woda bez względu na pogodę. Za wysoka: za ciepło w
    pokojach, a przy podłodze gorący jastrych; za niska: pokoje marzną.
  - **Własna krzywa**: jej nachylenie (0,2–4,0) i przesunięcie (od −15 do +15 °C) ustawia się na
    stronie Smart Boiler, jak krzywej głównej — ten formularz o nie nie pyta. Startuje od jego
    pokoi: nachylenie 0,5, gdy wszystkie mają podłogówkę, w przeciwnym razie 1,2, i bez
    przesunięcia. Zachowuje to nachylenie także wtedy, gdy później oznaczysz pokoje jako
    podłogówkę ([wyżej](#410-obiegi-i-strefy)). Działają jak w krzywej głównej ([4.4](#44-temperatura-wody)), przy tej samej
    temperaturze zewnętrznej. Podnoś powoli nachylenie, gdy pokoje marzną w mrozy, a
    przesunięcie, gdy marzną także w łagodną pogodę. Przy 0,5 i bez przesunięcia woda ma około
    31 °C przy 0 °C na zewnątrz i 37,5 °C przy −15 °C.
- **Zapas temperatury wody z kotła** — o ile cieplejsza jest woda kotła niż woda za zaworem: od 0
  do 20 K, na początku 5 K ([4.4](#44-temperatura-wody)). Woda kotła to woda obiegu plus ten
  zapas.
- **Czujnik zasilania obiegu** — wymagany: temperatura wody zmieszanej, za zaworem. Nigdy własny
  czujnik zasilania kotła: wtyczka czytałaby wodę kotła jako wodę zmieszaną, więc formularz go
  odrzuca. Na tym czujniku opiera się bezpieczeństwo zaworu (niżej).
- **Czujnik powrotu obiegu** — nieobowiązkowy: powrót podłogi, pokazywany obok wody zmieszanej
  (niżej); sterowanie go nie używa.
- **Jak sterowany jest zawór** — jeden z dwóch sposobów:
  - **Regulator, który przyjmuje temperaturę zadaną** (domyślnie): moduł albo regulator
    mieszacza z własną pętlą, widoczny w Home Assistancie jako encja `number`, `input_number` albo
    `climate`. Wybierz go w **Temperatura zadana regulatora**. Wtyczka zapisuje tam wodę obiegu, w
    jednostce encji, w jej granicach i z jej krokiem. Zapisuje zmianę o 0,5 °C lub więcej,
    najwyżej raz na minutę, a tę samą wartość ponownie co 5 minut. Zaworem kieruje regulator i
    pilnuje własnego bezpieczeństwa. Encja musi przyjmować wartości do najwyższej temperatury wody
    obiegu.
  - **Zawór, który przyjmuje położenie** (0–100 %): encja `valve` z położeniem albo `number` w %.
    Wybierz ją w **Położenie zaworu**. Wtyczka sama prowadzi zawór według wody zmieszanej: co 30
    sekund trochę go otwiera (najwyżej o 5 %) albo zamyka (najwyżej o 20 %), aż woda zmieszana
    będzie w granicach 0,5 °C od wody obiegu. Zawór pracuje, dopóki obieg rości do wody kotła, i
    zamyka się, gdy to roszczenie wygaśnie. Gdy kocioł ma polecenie nie grzać, zawór stoi w
    miejscu. Gdy zaczyna wołać cieplejsza grupa i woda kotła rośnie od razu, wtyczka przymyka
    zawór w tym samym kroku ([4.4](#44-temperatura-wody)).
  - Siłownik trójpunktowy na dwóch przełącznikach (otwórz, zamknij) nie jest obsługiwany.
- **Ogranicznik bezpieczeństwa podłogi jest zamontowany** — pytanie, gdy któryś pokój obiegu ma
  podłogówkę. Norma europejska EN 1264-4 wymaga przy każdej podłodze grzanej wodą ogranicznika
  bezpieczeństwa, niezależnego od sterowania i działającego także bez prądu. Ogranicznik musi
  odciąć podłodze ciepło — najczęściej to termostat na zasilaniu podłogi, który wyłącza jej
  pompę. Wymagają go też producenci kotłów i podłogówki (Buderus, Viessmann, Wolf, ESBE).
  **Sterowanie zostaje wyłączone, dopóki nie potwierdzisz, że jest zamontowany.** Bezpieczeństwo
  wtyczki go nie zastępuje: gdy Home Assistant stanie albo zawór zatnie się otwarty, podłogę
  chroni tylko ogranicznik.

**Bezpieczeństwo zaworu.** Dla obu rodzajów napędu:

- Woda zmieszana o 2 °C powyżej najwyższej temperatury wody obiegu przez minutę: wtyczka zamyka
  zawór — położenie 0 % albo najniższa temperatura zadana regulatora (10 °C, gdy encja jej nie
  podaje) — i włącza się alarm **Sterowanie: woda zmieszana za gorąca**. Zawór otwiera się
  znowu, gdy woda wróci do najwyższej temperatury wody lub niżej.
- Wciąż tak gorąca 3 minuty po zamknięciu: zawór się nie zamyka. Wtyczka ogranicza wodę kotła
  do najwyższej temperatury wody obiegu, więc grzejniki mogą dostać mniej, i włącza się alarm
  **Sterowanie: zawór mieszający się nie zamyka, woda kotła ograniczona**. Sprawdź zawór i jego
  siłownik.
- Utracony czujnik wody zmieszanej — niedostępny, nieznany, nie liczba, poza zakresem albo zbyt
  długo bez odczytu (limit wieku zasilania kotła): wtyczka od razu zamyka zawór i włącza się
  alarm **Sterowanie: utracony czujnik wody zmieszanej**.
- Obieg zamknięty dla bezpieczeństwa o nic kotła nie prosi. Sterowanie kotłem dla innych obiegów
  trwa dalej.
- Regulator, którego **najniższa temperatura jest powyżej najwyższej temperatury wody obiegu**,
  nie może dostać polecenia zamknięcia: nie przyjmuje wartości równej tej najwyższej ani niższej.
  Wtyczka trzyma wtedy wodę kotła na tej najwyższej wartości od razu, bez czekania 3 minut. Robi
  to, gdy woda zmieszana jest za gorąca. Robi to też, gdy zniknie czujnik wody zmieszanej, a
  regulator pokazuje cel powyżej tej wartości albo nigdy żadnego nie pokazał. Włącza się alarm
  **Sterowanie: zawór mieszający się nie zamyka, woda kotła ograniczona**.
  - Po za gorącej wodzie trzymanie kończy się, gdy woda jest na tej najwyższej wartości lub
    niżej, a regulator pokazuje cel na niej lub niżej. Utracony czujnik go nie kończy, cokolwiek
    pokazuje regulator.
  - Po utraconym czujniku kończy się, gdy regulator pokaże cel na tej wartości lub niżej albo gdy
    czujnik wróci, a woda jest na niej lub niżej.
  - Wtyczka nadal zapisuje najniższą wartość regulatora, gdy ten pokazuje wyższy cel, nigdy gdy
    pokazuje niższy. Zamknięcie nigdy więc nie otwiera zaworu.
  - Po minucie błędnego zakresu, przy włączonym sterowaniu, zgłoszenie w Naprawach wskazuje
    regulator. Popraw jego zakres, by przyjmował wartości poniżej najwyższej temperatury wody.
- **Zawór, który przyjmuje położenie**, dostaje 0 % przy każdym zamknięciu dla bezpieczeństwa,
  niezależnie od tego, co wtyczka zapisała ostatnio: ktoś mógł go od tamtej pory otworzyć. Wtyczka
  wysyła 0 % ponownie co minutę, dopóki zamknięcie trwa. Zawór na baterie dostaje w czasie takiej
  usterki więcej poleceń, więc baterie zużywają się szybciej.
  - Przy utraconym czujniku wody zmieszanej także woda kotła może być trzymana na najwyższej
    temperaturze wody obiegu, z tym samym alarmem. Dzieje się tak, gdy ostatnie
    polecenie zostawiło zawór otwarty, a zamknięcia nie udało się wysłać przez 3 minuty. Dzieje się tak też, gdy ostatnie położenie podane przez zawór po
    3 minutach wciąż jest powyżej 5 %. Trzymanie kończy się, gdy zamknięcie zostało wysłane, a zawór podaje 5 % lub mniej, albo gdy
    czujnik wróci.
  - Nieudane zamknięcie jest wysyłane, gdy zawór znów jest dostępny, także wtedy, gdy jego obieg o
    nic już nie prosi.
  - Zawór, który ktoś otworzy, gdy jego obieg o nic nie prosi, zostaje tak, dopóki woda zmieszana
    nie będzie za gorąca albo nie zniknie jej czujnik.

**Gdy sterowanie oddaje** — wyłączone, oddanie z dowolnego powodu albo zatrzymanie Home
Assistanta: regulator dostaje z powrotem temperaturę zadaną, którą miał, zanim przejęło go
sterowanie, ale nigdy powyżej najwyższej temperatury wody obiegu i w zakresie regulatora.
Regulator, którego najniższa temperatura jest powyżej tej najwyższej wartości, dostaje swoją
najniższą, gdy pokazuje wyższy cel, a inaczej nic. Zawór prowadzony położeniem zostaje
zamknięty — podłoga bez ciepła zamiast za gorącej. Włącz wtedy grzanie podłogi sam albo włącz
sterowanie z powrotem. Po restarcie wtyczka wie, co wzięła, i to oddaje. W pierwszych minutach
po starcie (okres rozpoznania) nic nowego nie jest zapisywane. Nieudany zapis jest ponawiany w
następnym kroku i pokazywany w **Stanie sterowania** (`drive_failed`); nigdy nie zatrzymuje
sterowania kotłem.

Encja regulatora albo zaworu, której nazwę zmieniono w Home Assistancie, jest śledzona także w
ustawieniach, jak każda inna encja, którą wskazują ustawienia.

Jeden przypadek nie jest ponawiany: zawór, którym wtyczka już nie steruje, a jego oddanie się
nie udało albo nie zostało zrobione. Odeszły z ustawień jego obieg, jego encja albo
sterowanie, albo wtyczkę usunięto, wyłączono lub nie udało się jej uruchomić na stałe. Wtyczka
nie ma już do niego dostępu, więc mówi o tym jednym zgłoszeniem w Naprawach dla tej encji
(niżej), i nic tam już nie zapisuje. Zgłoszenie zostaje, aż je potwierdzisz. Po restarcie
wtyczka zgłasza je ponownie tylko tam, gdzie je utracono, na przykład przez zanik prądu, zanim
Home Assistant je zapisał.

Regulator zostaje wtedy na
ostatniej temperaturze, jaką mu dała wtyczka, a zawór prowadzony położeniem może zostać
częściowo otwarty, bez niczego, co go reguluje. Ustaw go ręcznie, jak mówi zgłoszenie.
Zgłoszenie znika, gdy je potwierdzisz albo gdy późniejsze uruchomienie przejmie zawór z
powrotem. Nie ma go, gdy tę encję
steruje teraz inny obieg przy włączonym sterowaniu. Z dwóch encji napędu obiegu liczy się tylko ta,
której używa jego napęd.

Potwierdź zgłoszenie, gdy już ustawisz zawór. Przy zaworze z własnym regulatorem do tego czasu
wtyczka pamięta temperaturę, jaką regulator miał przed sterowaniem. Jeśli obieg później
przejmie ten zawór, tę temperaturę odda, gdy sterowanie się skończy, nigdy wyższą niż
najwyższa temperatura wody obiegu. Zawór prowadzony położeniem nie ma takiej temperatury.

**Co widzisz.** **Stan sterowania** wymienia każdy taki obieg w atrybucie `mixing_circuits`:

- jego wodę teraz;
- wodę zmieszaną;
- co wtyczka ostatnio zapisała (°C dla regulatora, % dla zaworu);
- co pokazuje encja;
- stan napędu (`regulating`, `idle`, `held`, `full_open`, `safety`, `recognition`, `no_value`
  albo `off`);
- przyczynę zamknięcia dla bezpieczeństwa (`too_hot`, `sensor_lost`);
- dla zaworu prowadzonego przez położenie `rule`: co teraz trzyma zawór, pierwsza reguła, która
  działa:
  - `step`: nastawa wody kotła poszła od razu w górę, a zawór stoi w nowym miejscu przez 2 minuty;
  - `hot_water_limit`: trzyma go granica liczona z wody kotła;
  - `hot_water`: grzeje się ciepła woda, a zawór tylko się przymyka;
  - `proportion`: woda zmieszana jest o wiele za ciepła, a zawór zamyka się o część swojego
    położenia;
  - `reopening`: zawór otwiera się szybciej niż zwykle po wzroście lub ciepłej wodzie;
  - `loop`: zwykła pętla.

  `rule` pokazuje się tylko, gdy zawór reguluje; inaczej jest puste. `hot_water` i
  `hot_water_limit` pokazują się też do 2 minut po końcu ciepłej wody.

Wodę teraz każdego obiegu pokazuje też osobny czujnik, **Zadana wody zmieszanej, obieg N**,
zapisywany w historii Home Assistanta razem ze stanem napędu i przyczyną zamknięcia dla
bezpieczeństwa. Dziennik zapisuje zadaną obiegu (zmiany o 1 °C lub więcej) i każde zażądane
zamknięcie dla bezpieczeństwa ([4.12](#412-strona-smart-boiler-i-karty)).

Na stronie Smart Boiler i w VTherm Dashboard każdy taki obieg ma:

- kafelek w Przeglądzie, **<obieg> — woda zmieszana**, a pod nim zadaną i stan zaworu;
- swój opis pod rysunkiem instalacji — zadaną i stan zaworu krótkimi słowami, np. **nie
  prowadzi**. Pełne słowa widać po wskazaniu opisu i na liście pod wąskim rysunkiem. Wodę
  zmieszaną widać przy zaworze;
- własny wykres w **Ostatnich 24 h**, pod wodą kotła. Wykres wypełnia się od aktualizacji:
  godzin sprzed niej na nim nie ma. Pokazuje:
  - wodę zmieszaną i zadaną (przerywaną), w kolorze obiegu z krzywej grzewczej, z czasem
    zamknięcia zaworu dla bezpieczeństwa zaznaczonym na czerwono;
  - tor **<obieg>: zawór** obok pracy kotła — zielony, gdy wtyczka prowadzi zawór, czerwony, gdy
    jest zamknięty dla bezpieczeństwa.
- w **Kocioł teraz** wodę zmieszaną i zadaną jako liczby oraz własną krzywą słowami (nachylenie,
  przesunięcie i najwyższa woda albo stała woda); obieg prosto z kotła podaje nachylenie i
  przesunięcie krzywej głównej;
- wiersz **<obieg>: woda zmieszana** w **Status i alarmy → Sygnały**: **Działa**, gdy wtyczka go
  czyta, **Utracony**, gdy jest niedostępny albo zawór zamknięto z jego powodu, **Nieznany**,
  zanim sterowanie go odczyta.

**Zasilanie i powrót każdego obiegu** (I30). Kto ma czujniki, może je dodać przy każdym obiegu.
Obieg, który bierze wodę prosto z kotła, ma zasilanie i powrót kotła, chyba że wybierzesz jego
własne — przy kilku obiegach za buforem albo sprzęgłem jego woda nie jest wodą kotła. Każdy inny
obieg ma własne: swój **Czujnik zasilania obiegu** i, jeśli go wybierzesz, **Czujnik powrotu
obiegu**.

Każdy obieg z własnymi czujnikami ma wykres w **Ostatnich 24 h**: zasilanie (przy zaworze
prowadzonym przez wtyczkę: wodę zmieszaną) w kolorze obiegu, powrót w niebieskim kolorze powrotu
i przerywaną zadaną tego zaworu. **Kocioł teraz** pokazuje jego zasilanie i powrót jako liczby pod
obiegiem. Obieg prosto z kotła bez własnych czujników nie pokazuje żadnych: jego woda to woda
kotła z grupy **Woda**.

Dla obiegu z własnymi czujnikami rysunek pokazuje zasilanie przy zaworze i powrót obok rury
powrotnej, a na wąskiej karcie wymienia oba pod rysunkiem.

Powrót służy tylko do wyświetlania: sterowanie nigdy go nie czyta.

Zawór zostawiony zamknięty przez całe lato może się zaciąć: producenci kotłów codziennie krótko
nim ruszają, a wtyczka jeszcze tego nie robi. Poruszaj nim czasem ręcznie albo zostaw to jego
regulatorowi.

#### Obieg mieszany przez kocioł

Wybierz **Mieszany przez kocioł**, gdy kocioł sam prowadzi drugi obieg grzewczy, z własnym
mieszaczem, a wodę tego obiegu da się ustawić z zewnątrz. Wtyczka wysyła wtedy dwie nastawy: obiegu
1, jak zawsze, i wodę tego obiegu, osobno od niej. Dozwolony jest jeden obieg tego typu. Jego
formularz pyta o wodę obiegu (**Woda tego obiegu**), o jego najwyższą wodę, gdy zasila podłogę, i
o to, czy zasila podłogę (**Pętle podłogówki bez własnego mieszacza**) — także w pokojach, których
VT nie zna. Podłoga potrzebuje tam własnej krzywej albo stałej temperatury oraz najwyższej wody,
która ogranicza nastawę tego obiegu. Podłoga nadal potrzebuje własnego ogranicznika
bezpieczeństwa.

To, czy kocioł grzeje, nadal rozstrzyga VT, jak dla obiegu 1: bez tego oba obiegi są wyłączone,
niezależnie od tego, kto wzywa. Pokoje wybierają tylko to, który obieg jest włączony. Gdy kocioł ma grzać, a
żaden znany pokój nie wzywa, obiegi włączone ostatnio zostają, więc palnik nie jest wyłączany i
włączany z cyklami pokoi. Włączanie: najpierw nastawa, potem przełącznik.

O działaniu decyduje połączenie:

- **ESPHome** — działa tam, gdzie kocioł mówi, że ma drugi obieg. Formularz pyta o liczbę drugiego
  obiegu (`t_set_ch2`), jego przełącznik (`ch2_active`) i dwa czujniki: **Kocioł ma drugi obieg**
  (`ch2_present`) i **Drugi obieg jest włączony** (`ch2_active`); także o odczyt nastawy, gdy sama
  liczba go nie pokazuje. ESPHome wysyła wartość tylko wtedy, gdy własna opcja huba `ch2_active`
  jest włączona, a nastawa jest powyżej 0. Brakujący albo milczący drugi obieg nigdy nie zatrzymuje
  obiegu 1.
  - Kocioł mówi „nie” przez 2 minuty: sam obieg 2 jest oddawany albo nigdy nie zostaje przejęty.
  - Kocioł nic nie mówi albo jego encje są niedostępne: obieg 2 czeka. Zapisywane jest tylko jego
    „wyłącz”. Rusza sam, gdy kocioł powie, że ma ten obieg, a wtyczka zgłasza to po 3 minutach.

  Kocioł dolicza własny zapas do wody tego obiegu. Gdy obieg nie
  jest pokazany jako czynny na czas albo trzyma inną wartość niż wtyczka, wtyczka oddaje sam obieg
  2; obieg 1 działa dalej.
- **EMS-ESP, gdy żadna jednostka sterująca kotła nie prowadzi obiegu** — przez moduł mieszający,
  do którego wtyczka może pisać (MM10, IPM i podobne). Trzeba odpowiedzieć na **Ten obieg
  prowadzi regulator kotła**: „Tak” zostawia sterowanie wyłączone, a obieg wpisujesz jako
  **Sterowany przez inną automatykę**, bo jednostka sterująca nadpisuje wartość wtyczki. **Nikt
  jeszcze nie potwierdził tego na prawdziwym module.**
  - Zadana temperatura zasilania modułu jest zapisywana i odczytywana. Odczyt to własny raport
    modułu (pełne stopnie, mniej więcej raz na minutę). Mówi, że moduł ma wartość, a nie że woda
    jest tak ciepła.
  - Pompa (`pumpstatus`) jest włączana dopiero, gdy moduł pokaże wartość wtyczki. W MM10 polecenie
    pompy niesie ostatnio zgłoszoną nastawę. Pytanie **Polecenie pompy niesie zadaną
    temperaturę** ma ostrożną odpowiedź: „Tak albo nie wiem”. „Nie” próbuje pompy od razu po tym,
    jak moduł pokaże wodę wtyczki, gdy nie pokazuje wody przy wyłączonej pompie. 0 nigdy nie
    liczy się jako za ciepłe.
  - Nikt nie mówi kotłu, czego potrzebuje moduł. Wtyczka prosi więc kocioł o wyższą z wody obiegu
    1 i wody tego obiegu plus jego zapas (pole, na początku 5 K).
  - Odczyt, który nie jest wartością wtyczki 2 minuty po zapisie, dostaje jeszcze jeden zapis.
    Drugi raz to samo i obieg 2 zostaje oddany. Nie robi się tu próby.
  - Zanim włączysz sterowanie, sprawdź, że na Twoim kotle nastawa 0 zatrzymuje grzanie
    ([5.8](#58-ems-esp)).
- **Odrzucone, z powodem w Stanie sterowania:**
  - Bramka OpenTherm, usługą i przez MQTT. Dotąd wydany firmware wstawia numer wiadomości, 8, w
    miejsce pełnych stopni obiegu 2, więc 35 °C wychodzi jako 8 °C.
  - Także z poprawionym firmware bramka bez termostatu wysyła tę wartość dopiero po wpisaniu w
    nią `AA=8` (i `AA=3`). Wtyczka nigdy tego nie zapisuje.
  - DIYLess: nie znaleziono sposobu ustawienia obiegu 2.
  - Własny moduł kotła i encja, którą wybierasz: nie zbudowane.
  - Obieg, który prowadzi jednostka sterująca kotła, albo taki, którego temperatury nie da się
    ustawić z zewnątrz: wpisz go jako **Sterowany przez inną automatykę**.

**Gdy zostaje oddany.** Awaria obiegu 2 oddaje sam obieg 2; obieg 1 działa dalej. Błąd trwa, dopóki
nie wyłączysz i nie włączysz sterowania albo nie zapiszesz ustawień. Pobór ciepłej wody niczego nie
rozstrzyga.

- Na ESPHome zapisuje się najniższą wodę, przełącznik zostaje włączony, a potem następuje
  zwolnienie, jak dla obiegu 1.
- Na EMS-ESP nic nie przejmuje obiegu. Wtyczka zapisuje najniższą wodę, zostawia pompę włączoną i
  pokazuje błąd: podłoga nie jest ogrzewana. Dopóki raport modułu nie potwierdzi tej wartości,
  woda kotła nie przekracza najwyższej wody tego obiegu, więc grzejniki mogą w tym czasie dostać
  chłodniejszą wodę. Najniższa woda jest zapisywana najwyżej trzy razy.
  - Oddanie jest wykonane, gdy własny raport pompy mówi „włączona”. Jeśli tak nie jest, pompie
    pompa dostaje polecenie jeszcze raz, a potem wtyczka cię o tym informuje.
  - Gdy znikła tylko encja nastawy, a przełącznik jest, pompa, która wymaga odpowiedzi „Nie”, jest
    włączana, zanim trzymanie zostanie porzucone. Przy „Tak” mówi o tym zgłoszenie.
  - Jeśli oddanie się nie udało, zgłoszenie **Nie udało się jeszcze oddać obiegu mieszanego przez
    kocioł** zostaje, dopóki nie zostanie wykonane albo go nie potwierdzisz. Jest zgłaszane także
    przy wyłączonym sterowaniu, aż oddanie się uda.
- Gdy Home Assistant się zatrzyma, obieg 2 podlega tym samym zasadom co obieg 1 na tym samym
  urządzeniu: wartość, która wygasa, wygasa; trzymana zostaje do restartu urządzenia. Chroni wtedy
  własny ogranicznik podłogi.

Co widzisz: alarm **Sterowanie: oddany obieg mieszany przez kocioł** i zgłoszenie w Naprawach,
które wymienia obieg i powód. **Stan sterowania** podaje w `second_circuit` fazę obiegu, jego
wodę i to, co zgłasza jego urządzenie. Strona rysuje go na rysunku i w **Kocioł teraz**
([4.12](#412-strona-smart-boiler-i-karty)).

### 4.11 Obok algorytmów stref VT

Wtyczka czyta strefy VT i nigdy nie zmienia ich ustawień ani algorytmów, ani nie wstrzymuje ich
nauki.

Krzywa grzewcza już podnosi temperaturę wody, gdy na zewnątrz robi się zimniej. Niektóre algorytmy
stref też liczą temperaturę zewnętrzną, więc pogoda działa wtedy dwa razy:

- **TPI** (algorytm VT oparty na proporcji czasu grzania) dodaje `tpi_coef_ext` × (nastawa −
  temperatura zewnętrzna) do czasu grzania każdej strefy. Z krzywą wtyczki chłodniejsza pogoda
  daje i cieplejszą wodę, i dłuższe grzanie. To ustawienie VT, osobne w każdej strefie; wtyczka go
  nie zmienia.
- **SmartPI** (sprawdzone w 0.6.7, 1.0.2, 1.1.3 i 1.2.1) uczy się własnego członu zewnętrznego
  (`u_ff1` w 0.6.x; od 1.0 wyuczona moc podtrzymania), przy wodzie, którą ustawia wtyczka. Od
  SmartPI 1.0 zmienia to opcja **Hot-water heating** (niżej).

Jak strefa zachowuje się przy obu, zależy od pomieszczenia i algorytmu; wtyczka to opisuje i nie
doradza ustawień TPI.

#### SmartPI 1.0 i temperatura wody

SmartPI 1.0 i nowsze (sprawdzone w 1.0.2, 1.1.3 i 1.2.1) ma w każdym termostacie opcję
**Hot-water heating** („ogrzewanie wodne”) dla grzejników albo podłogówki zasilanych gorącą wodą. Zalecamy ją, z czujnikiem wody, w
każdym pomieszczeniu ze SmartPI, które zasila krzywa wtyczki i którego wodę pokazuje jakiś czujnik.
W ustawieniach SmartPI dla termostatu zaznacz **Hot-water heating**; na jej drugim ekranie, **Boiler
/ supply water**, zaznacz **Use a water-temperature sensor**. SmartPI chce wody przed zaworem samego
pomieszczenia, tej samej dla całego obiegu. Według obiegu pomieszczenia:

| Obieg pomieszczenia | **Water-temperature sensor** | **Emitter type** |
|---|---|---|
| Grzejniki, bez zaworu mieszającego | **Temperatura zasilania** kotła | grzejniki |
| Podłogówka bez własnego zaworu mieszającego | **Temperatura zasilania** kotła | podłogówka |
| Zawór mieszający z własnym czujnikiem zasilania | **Czujnik zasilania obiegu** tego obiegu | jak grzejniki obiegu |
| Prosto z kotła, za buforem albo sprzęgłem, z własnym czujnikiem zasilania (I30) | **Czujnik zasilania obiegu** tego obiegu | jak grzejniki obiegu |
| Zawór mieszający bez własnego czujnika zasilania | żaden: zostaw **Hot-water heating** wyłączone | — |

Obieg za zaworem mieszającym dostaje chłodniejszą wodę niż zasilanie kotła, więc odczyt z kotła
sprawiłby, że SmartPI dawałby jego pomieszczeniom za mało. Bez własnego czujnika żaden odczyt nie
pokazuje tej wody: zostaw opcję wyłączoną w jego pomieszczeniach, a SmartPI działa jak dotąd. Żeby
użyć tam opcji, załóż czujnik na zasilaniu obiegu za zaworem mieszającym (na przykład czujnik
przylgowy przez ESPHome albo Zigbee). Wybierz go zarówno w SmartPI, jak i we wtyczce jako
**Czujnik zasilania obiegu**. Wtyczka zobaczy wtedy też ciepło docierające do tego obiegu.

Dlaczego: wtyczka zmienia wodę — wzdłuż krzywej, gdy zmienia się temperatura zewnętrzna, i przy
każdej nowej krzywej. Z czujnikiem SmartPI dzieli swoje polecenie przez to, ile grzejnik daje przy
zmierzonej wodzie. Z czujnikiem uczy się też pomieszczenia przy stałej, wzorcowej temperaturze
wody. Zmiana wody nie wygląda więc dla niego jak zmiana w pomieszczeniu. Termostat, który już się
nauczył, zachowuje to, czego się nauczył: SmartPI raz to przelicza.

Ograniczenia: SmartPI używa ogólnego modelu grzejnika (jako wzorca 75 °C dla grzejników i 45 °C dla
podłogówki), nie modelu twoich grzejników. Resztę zostawia członowi całkującemu. Przy bardzo
zimnej wodzie pomija część nauki, a gdy czujnik nie daje wartości, wstrzymuje całą. Bez czujnika
opcja wyłącza człon zewnętrzny SmartPI, jak przy samej krzywej grzewczej: zmiany wody, które robi
wtyczka, są wtedy niewidoczne, więc wybierz czujnik. Według dziennika zmian SmartPI opcja wymaga
Home Assistanta 2026.11 lub nowszego.

#### Nie daje ciepła

Przy ustawionym sterowaniu czujnik binarny **Nie daje ciepła** (`binary_sensor.boiler_gives_no_heat`
dla wpisu o nazwie „Boiler”) jest włączony, gdy pokój liczony przez VT woła o ciepło, a kocioł go
nie daje. Pokój z zaworem regulowanym przez VT liczy się, gdy zawór jest otwarty, także gdy jego
głowica mówi „bezczynna”, ale nie, gdy udział, który VT mu daje, wynosi 0; więc czujnik może być włączony z `vt_not_calling`. Jest wyłączony, gdy kocioł daje ciepło — na tyle, na ile wtyczka nim steruje. Gdy żaden
pokój nie woła, jest wyłączony: żadnemu pokojowi nie brakuje ciepła, a algorytm strefy może uczyć
się z postoju. Jego atrybut `reason` mówi, dlaczego jest włączony:

- **Kocioł centralny VT nie wzywa ciepła** (`vt_not_calling`) — pokój woła, ale pomocnik VT jest
  wyłączony: progi VT nie są osiągnięte albo oba wynoszą 0;
- **Kocioł grzeje ciepłą wodę** (`hot_water`) — tylko przy priorytecie ciepłej wody;
- **Kocioł zgłasza usterkę** (`boiler_fault`);
- **Odcięcie zewnętrzne wstrzymuje centralne ogrzewanie** (`outdoor_cutoff`) — VT woła, ale na
  zewnątrz jest cieplej niż próg ([Odcięcie zewnętrzne](#odcięcie-zewnętrzne));
- **Najkrótsza przerwa po grzaniu: kocioł czeka** (`least_pause`) — pokój woła albo prosi, a
  **Najkrótsza przerwa po grzaniu** wstrzymuje grzanie
  ([Najkrótsza przerwa po grzaniu](#najkrótsza-przerwa-po-grzaniu));
- **Za mało otwartych zaworów** (`valves_too_closed`) i **Nie da się odczytać zaworu: grzanie
  zablokowane** (`valves_not_known`) — pokój woła albo prosi, a wtyczka wstrzymuje grzanie przez
  **Start dopiero przy otwartych zaworach**
  ([Start dopiero przy otwartych zaworach](#start-dopiero-przy-otwartych-zaworach));
- **Pokój za mały na samodzielne grzanie czeka na inne** (`small_rooms_wait`) — pokój woła albo prosi, a
  otwarte są tylko oznaczone pokoje albo inne otwarte są za mało
  ([Pokoje za małe na samodzielne grzanie](#pokoje-za-małe-na-samodzielne-grzanie));
- **Wtyczka nie może ręczyć za ciepło** (`handed_back`) — oddała kocioł (alarm, utracone
  połączenie z kotłem), sterowanie jest zablokowane, kocioł ma inny sterownik albo decyzja VT nie
  jest znana;
- **Kocioł sam robi przerwę, jego pompa stoi** (`boiler_pause`) — tylko z włączonym ustawieniem
  **Licz przerwy, które kocioł robi sam**: kocioł czeka przed ponownym zapłonem, a jego pompa jest
  wyłączona ([Przerwy, które kocioł robi sam](#przerwy-które-kocioł-robi-sam)). Przy wyłączonym
  ustawieniu, czyli domyślnie, ten powód nigdy się nie pojawia.

Opóźnienie włączenia VT go nie włącza: opóźnienie jest częścią każdego startu, jak czas, w którym
otwiera się głowica zaworu, a algorytm strefy uczy się go razem z resztą. **Wezwanie do grzania** nadal je
podaje (`activation_delay`). Jeden wyjątek: zaraz po tym, gdy odcięcie zewnętrzne, limit
otwartych zaworów albo najkrótsza przerwa wstrzymały ciepło, czujnik zostaje włączony przez opóźnienie VT, aż ciepło
przyjdzie.

Gdy sterowanie jest wyłączone, czujnik jest niedostępny: wtyczka wtedy nie steruje kotłem i nie
może tego ocenić. Zostawia ostatnią wartość, gdy wtyczka czeka na dane (połączenie z kotłem na
chwilę nieświeże) i gdy Home Assistant się uruchamia (pomocnik VT może wtedy na chwilę pokazać
„wyłączony”). Po restarcie ta wartość jest nieznana, dopóki start się nie skończy. Wtyczka sama nie
wstrzymuje nauki żadnej strefy; użyj czujnika tak:

- **SmartPI 1.0 i nowsze:** wybierz czujnik w ustawieniu SmartPI dla termostatu **Heating
  unavailable entity (optional)** („encja braku grzania”), w każdym termostacie ze SmartPI
  (sprawdzone w SmartPI 1.0.2, 1.1.3 i 1.2.1). Gdy jest włączony, SmartPI trzyma człon
  całkujący; po wyłączeniu trzyma go jeszcze chwilę, przez czas martwy grzejnika. Krótkie przerwy
  SmartPI 1.2.1 traktuje inaczej (niżej). SmartPI 1.1 i nowsze uczą się w tym czasie dalej i liczą,
  że do pomieszczenia nie doszło ciepło; SmartPI 1.0 przestawał się uczyć i odkładał impulsy
  kalibracji, aż czujnik się wyłączy. Liczy się tylko „włączony”, więc przy „niedostępny” uczy się
  jak zwykle. Po oddaniu kotła (`handed_back`) człon
  całkujący jest trzymany tak długo, jak trwa oddanie; pomieszczenie trzymają w tym czasie
  pozostałe człony SmartPI.
- **Krótkie przerwy (SmartPI 1.2.1 i nowsze):** w pomieszczeniu z włączonym **Hot-water heating** i
  z czujnikiem wody SmartPI nadrabia przerwy krótsze niż 30 minut, na przykład grzanie ciepłej
  wody. Mierzy, przez jaką część czasu jest ciepło, i według tego prosi o więcej, najwyżej
  cztery razy tyle, a członu całkującego nie trzyma. Pomieszczenie może więc potem trochę
  przekroczyć nastawę. Gdy ciepło płynie dalej bez przerw, dodatek się kończy. Przerwę 30 minut
  lub dłuższą traktuje jak dotąd, tak samo jak każdą przerwę w pomieszczeniu bez tej opcji albo
  bez jej czujnika. Krótkie oddanie kotła też liczy się jako przerwa, także gdy kocioł w tym czasie
  grzeje sam. SmartPI pokazuje tę miarę jako `water.heat_time_share` (1: nic nie dodaje).
- **Kalibracje SmartPI (1.0 i nowsze):** SmartPI zapamiętuje, kiedy brakowało ciepła, i nie
  startuje impulsu kalibracji o godzinach, o których brakowało go w jednym z dwóch poprzednich
  dni. Od SmartPI 1.2 liczy się tylko długa przerwa: ponad 30 minut naraz albo ponad ćwierć tych
  godzin; krótkie przerwy, takie jak grzanie ciepłej wody, już nie wstrzymują kalibracji. SmartPI
  1.2 chce, by czujnik był włączony tylko wtedy, gdy do grzejników nie dochodzi żadne ciepło.
  Przy wyłączonym ustawieniu **Licz przerwy, które kocioł robi sam**, czyli domyślnie, czujnik
  wtyczki jest wyłączony, gdy wtyczka trzyma kocioł w grzaniu, także gdy palnik sam gaśnie na
  chwilę między cyklami pracy. Przy włączonym czujnik jest włączony także w przerwie, w której
  stoi pompa. Kocioł, który robi przerwy często, może wtedy wstrzymywać kalibracje
  ([Przerwy, które kocioł robi sam](#przerwy-które-kocioł-robi-sam)).
- **Zawór trzymany otwarty dla pompy (SmartPI 1.0 i nowsze):** dotyczy opcji **Trzymaj ostatnie
  zawory otwarte do zatrzymania pompy**. Wybierz czujnik **Zawór trzymany otwarty** w ustawieniu SmartPI
  dla termostatu **Disturbance entity (optional)** („encja zakłócenia”), dla pokoi, których zawory mogą
  być trzymane. Trzymany zawór trochę grzeje pokój po tym, jak SmartPI kazał przestać. Gdy czujnik
  jest włączony, SmartPI niczego się z tego nie uczy, a reguluje dalej. Liczy się tylko „włączony”
  ([Trzymaj ostatnie zawory otwarte do zatrzymania pompy](#trzymaj-ostatnie-zawory-otwarte-do-zatrzymania-pompy)).
- **SmartPI 0.6.x** nie ma takiego ustawienia. Automatyzacja może wyłączać jego naukę, gdy czujnik
  jest włączony, i włączać ją w pozostałych przypadkach, własną akcją SmartPI
  `vtherm_smartpi.set_smartpi_learning` (pole `learning_enabled`; sprawdzone w SmartPI 0.6.7).
  Wpisz swoje termostaty ze SmartPI w `entity_id`. `to: null` reaguje na włączenie i wyłączenie,
  nie na zmianę powodu. Włącza też naukę wyłączoną ręcznie. **Usuń tę automatyzację, gdy
  przejdziesz na SmartPI 1.0 lub nowsze:** tam pauza tą akcją kasuje trwającą kalibrację i odrzuca
  nowe, a od 1.1 ta akcja jest wycofywana; zamiast tego wybierz czujnik w ustawieniu SmartPI.

  ```yaml
  automation:
    - alias: "SmartPI learns only while the boiler gives heat"
      triggers:
        - trigger: state
          entity_id: binary_sensor.boiler_gives_no_heat
          to: null
        - trigger: homeassistant
          event: start
      actions:
        - action: vtherm_smartpi.set_smartpi_learning
          target:
            entity_id:
              - climate.your_smartpi_thermostat
          data:
            learning_enabled: "{{ not is_state('binary_sensor.boiler_gives_no_heat', 'on') }}"
  ```

- **Auto-TPI** (VT 10.6.5): VT sam pomija naukę Auto-TPI, gdy jego kocioł centralny jest
  wyłączony, w termostatach oznaczonych „używany przez kocioł centralny” — więc „VT nie wzywa” i
  jego opóźnienie włączenia nie wymagają niczego. Od VT 14 własne wstrzymania wtyczki (odcięcie
  zewnętrzne, limit otwartych zaworów) docierają do Auto-TPI też, bo wtyczka mówi je VT
  ([Co jest mówione VT](#co-jest-mówione-vt)). Dla ciepłej wody, usterki kotła i oddania kotła
  VT nie ma czystej pauzy: jego akcja `set_auto_tpi_mode` domyślnie kasuje to, czego Auto-TPI się
  nauczył, i przepisuje ustawienia termostatu, więc to nie jest pauza do automatyzacji.

**Bez sterowania.** W trybie tylko monitorowania czujnika nie ma, a przy wyłączonym sterowaniu jest
niedostępny: wtyczka nie steruje wtedy kotłem i nie wie, czy kocioł centralny VT wzywa ciepła.
Może go zastąpić twój własny czujnik binarny z szablonu, zrobiony z czujnika binarnego VT **Central
boiler** („kocioł centralny”) oraz z ciepłej wody i usterki twojego kotła. W Home Assistancie:
Ustawienia → Urządzenia i usługi → Pomocnicy → Utwórz pomocnika → Szablon → Szablon czujnika
binarnego, z takim stanem, z twoimi encjami w miejscu trzech przykładowych:

```jinja
{% set vt = state_attr('binary_sensor.your_vt_central_boiler', 'central_boiler_manager') or {} %}
{% set calling = vt.get('nb_active_device_for_boiler', 0) | int(0) > 0 %}
{{ calling and (
     (is_state('binary_sensor.your_vt_central_boiler', 'off')
      and not vt.get('activation_scheduled', false))
     or is_state('binary_sensor.your_boiler_hot_water', 'on')
     or is_state('binary_sensor.your_boiler_fault', 'on')
     or (is_state('binary_sensor.your_boiler_flame', 'off')
         and is_state('binary_sensor.your_boiler_pump', 'off'))
   ) }}
```

Jest włączony, gdy urządzenie liczone przez VT woła o ciepło, a kocioł centralny VT nie wzywa (bez
jego opóźnienia włączenia), kocioł grzeje ciepłą wodę albo zgłasza usterkę. Pomiń wiersz ciepłej
wody, jeśli twój kocioł grzeje pomieszczenia i ciepłą wodę jednocześnie.

Wybierz go w SmartPI 1.0 lub nowszym jak wyżej. Atrybut `central_boiler_manager` należy do VT
(sprawdzone w VT 10.6.5, 12.0.0 i 12.1.1); wtyczka go nie czyta.

Dwa ostatnie wiersze szablonu są opcjonalne. Dodają przerwę, którą kocioł robi sam: palnik i
własna pompa kotła są wyłączone, tak jak robi to ustawienie **Licz przerwy, które kocioł robi
sam** przy sterowaniu. Użyj ich dopiero po przeczytaniu
[Przerwy, które kocioł robi sam](#przerwy-które-kocioł-robi-sam). Szablon nie ma żadnych
sprawdzeń wtyczki, ani czekania przez minutę, ani sprawdzenia, czy sygnałowi pompy można ufać.
Jeśli sygnał pompy idzie za płomieniem, pomiń je. W dodatkowych opcjach pomocnika Szablon ustaw
jego **Opóźnienie włączenia** (Delay on) na jedną minutę, aby start, gdy oba są przez chwilę
wyłączone, się nie pokazał. Opóźnienie pomocnika opóźnia też pozostałe wiersze i nie jest
opóźnieniem włączenia VT.

**Gdy czujnik milczy.** VT przełącza strefę w tryb bezpieczny, gdy przez czas opóźnienia
bezpieczeństwa, domyślnie 60 minut, nie dostaje nowej wartości z czujnika pokojowego albo
zewnętrznego, a strefa chce grzać przez co najmniej połowę czasu. Strefa grzeje wtedy tylko przez
10% czasu, aż przyjdzie nowa wartość (to domyślne ustawienia VT). Sprawny czujnik, który wysyła
tylko zmiany, może milczeć tak długo, gdy temperatura się nie zmienia.

Jeśli strefa z tego powodu często wchodzi w tryb bezpieczny, ustaw dłuższe opóźnienie
bezpieczeństwa w ustawieniach zaawansowanych tej strefy w VT albo wskaż VT atrybut `last_seen`
czujnika, jeśli go ma. Przy dłuższym opóźnieniu czujnik, który naprawdę się zepsuł, zostanie
zauważony później. `last_seen` pomaga tylko przy termometrze pokojowym: VT nie ma takiego pola
dla czujnika zewnętrznego.

Wtyczka nie zmienia tego ustawienia. Nadal liczy wezwanie strefy na ciepło, nie opiera się na jej
temperaturze i podaje ją w atrybucie `room_sensor_lost_zones` encji **Stan sterowania**.

Wtyczka używa tego samego opóźnienia dla każdej strefy, w trybie bezpiecznym czy nie. Używa go
tylko do wskazania termometru, który zamilkł: gdy ostatni pomiar w VT jest starszy, **Dlaczego**
długiego palenia wskazuje pokój z wiekiem pomiaru ([4.4](#44-temperatura-wody)), a pokój dalej się
liczy. Czujnik, który wysyła tylko zmiany, przy stałej temperaturze też jest wskazywany; dłuższe
opóźnienie albo `last_seen` tego unika.

**Ostrzeżenie o czujniku zewnętrznym.** Czujnik zewnętrzny jest zwykle jeden dla wszystkich
pokoi. Gdy zamilknie, każdy pokój, który potrzebuje dużo ciepła, spada naraz do niskiego udziału,
a dom stygnie bez żadnego innego znaku. Dlatego wtyczka pilnuje zegara zewnętrznego VT (czasu od
ostatniej nowej wartości z czujnika zewnętrznego) dla każdego pokoju na przełącznikach lub
zaworach. Zgłasza alarm **VT nie dostaje nic nowego z czujnika
zewnętrznego** (ostrzeżenie) i zgłoszenie w Naprawach ([7.3](#73-strefy)). To
tylko informacja: sterowanie, woda i kocioł się nie zmieniają.

Alarm przychodzi w dwóch przypadkach:

- **Zanim VT ograniczy ogrzewanie.** Czujnika nie ma (niedostępny, nieznany lub brak) przez
  połowę opóźnienia bezpieczeństwa VT, czyli domyślnie 30 minut, a któryś pokój nadal prosi o co
  najmniej minimum bezpieczeństwa VT. VT ograniczy ten pokój przy najbliższym sprawdzeniu.
- **Po tym, jak VT ograniczył pokój.** VT ograniczył pokój, a zegar zewnętrzny jest starszy niż
  jego opóźnienie. Pokój, który VT już ograniczył, gdy czujnika nie ma od połowy opóźnienia, liczy
  się od razu i jest wymieniony wśród pokoi ograniczonych przez VT, także zanim zegar przekroczy
  opóźnienie. Gdy czujnik nadal się odczytuje, wtyczka czeka 1,5 raza dłużej, żeby sprawny
  czujnik za godzinną usługą pogody nie ostrzegał noc po nocy.

W zakładce **Stan i alarmy** i w widżecie **Boiler alarms** w VTherm Dashboard milczący czujnik
i pokoje dotąd ograniczone przez VT stoją zaraz pod ostrzeżeniem.

Alarm znika najpóźniej wraz z następną nową wartością czujnika. Jego atrybuty podają czujniki,
od kiedy milczą, i pokoje, które VT dotąd ograniczył. Pokoje na klimatach (termostaty typu
over_climate) nigdy nie są oceniane, bo VT nigdy nie przełącza ich w tryb bezpieczny. Nie liczy się
pokój wyłączony ani taki, który VT wyłączył z powodu otwartego okna.

Czego to ostrzeżenie nie wykryje: czujnik, który trzyma ostatnią wartość, na przykład z wyczerpaną baterią,
jest zgłaszany dopiero po tym, jak VT ograniczył ogrzewanie, czyli po 1,5 raza opóźnienia. Sprawny
czujnik, który stoi w miejscu dłużej niż to, też ostrzega, gdy VT ograniczy pokój. Przy tempie
bezpieczeństwa 0 w VT pokój jest wyłączony, gdy jest ograniczony, a alarm zostaje włączony. Po
restarcie VT albo Home Assistant, gdy czujnika nadal nie ma, zgłoszenie znika i wraca po połowie
opóźnienia. Opóźnienie skrócone usługą VT `set_safety` nie jest widoczne: ostrzeżenie czeka na
opóźnienie z ustawień.

#### Przerwy, które kocioł robi sam

Po spalaniu wiele kotłów czeka przed ponownym zapłonem: od 2 do 60 minut, często około 20. VT w tym
czasie nadal woła o ciepło. W niektórych kotłach pompa stoi przez większość tego czekania, więc do
grzejników nie dochodzi ciepła woda. Inne kotły trzymają wtedy pompę włączoną. Domyślnie **Nie daje
ciepła** jest w takiej przerwie wyłączony, bo wtyczka trzyma kocioł w grzaniu. Ustawienie **Licz
przerwy, które kocioł robi sam** (poziom zaawansowany, **Ogrzewanie**, domyślnie wyłączone) włącza go
wtedy, z powodem `boiler_pause`. Skorzystać z niego może tylko SmartPI 1.2.1 i nowszy.

**Najpierw ustaw SmartPI, pokój po pokoju.** Włącz to ustawienie dopiero po tym, w ustawieniach
SmartPI każdego pokoju:

1. SmartPI 1.2.1 lub nowszy.
2. **Hot-water heating** włączone.
3. Wybrany jego czujnik temperatury wody: zasilanie obiegu, jak w
   [SmartPI 1.0 i temperatura wody](#smartpi-10-i-temperatura-wody).
4. **Nie daje ciepła** wybrany jako **Heating unavailable entity (optional)**.

Pokój, który chcesz pominąć, zostawia SmartPI bez tego czujnika. Wtyczka nie widzi ustawień SmartPI
i nie pokazuje o nich żadnej naprawy. Przy starszym SmartPI albo bez czujnika wody SmartPI trzyma
swoją korektę tak długo, jak czujnik jest włączony, i jeszcze chwilę potem. Tam, gdzie kocioł robi
przerwy często, taki pokój może być zimniejszy niż dziś.

**Co to daje i komu.** SmartPI wie wtedy o przerwach. Dzieli swoje polecenie przez udział czasu z
ciepłem, najwyżej cztery razy tyle, więc pokoje dostają brakujące ciepło z powrotem. Pokój może
potem trochę przekroczyć nastawę; to sprawka SmartPI. Ustawienie jest dla kotła, który po
spalaniu czeka ze stojącą pompą i do którego grzejniki są podłączone wprost. W naszej własnej
symulacji zysk był bardzo mały: średnia temperatura pokoi zmieniła się o kilka setnych stopnia, w
górę albo w dół, a liczba startów kotła najwyżej o jeden na dobę. Korzyść opiera się na danych
autora SmartPI: jego własnej symulacji i jednym domu.

**Zostaw wyłączone:**

- Przy kotle, którego pompa nigdy nie staje w przerwie (pompa ustawiona na ciągłą pracę): nic nie
  da, a czujnik zostaje wyłączony.
- Przy buforze albo sprzęgle hydraulicznym: pokoje mogą nadal dostawać ciepłą wodę, gdy własna
  pompa kotła stoi, więc czujnik powiedziałby nieprawdę. Wtyczka nie wie, jak jest zbudowany twój
  dom; to ty to oceniasz.
- Przy podłogówce z własną pompą obok grzejników zasilanych wprost z kotła: jej woda płynie, gdy
  pompa kotła stoi. Możesz włączyć ustawienie dla grzejników, ale w SmartPI termostatów podłogówki
  nie wybieraj tego czujnika.
- Gdy używasz automatyzacji dla SmartPI 0.6.x z góry: wstrzymywałaby naukę przy każdej przerwie.
  Usuń ją przy przejściu na SmartPI 1.0 lub nowszy, jak tam napisano.

Kalibracje SmartPI mogą czekać: przy wielu przerwach SmartPI nie startuje impulsu kalibracji o
godzinach, w których w jednym z dwóch poprzednich dni była długa przerwa, ponad 30 minut naraz albo
ponad ćwierć czasu.

**Kiedy czujnik się włącza.** Wszystko poniższe musi zachodzić naraz:

- sterowanie grzeje (grzanie albo jego awaryjny tryb) i wiadomo, że pokój woła o ciepło;
- wiadomo, że palnik jest wyłączony i pompa też, przez minutę bez przerwy. Ta minuta obejmuje start,
  gdy palnik i pompa są przez chwilę wyłączone, a pracuje wentylator i palnik się zapala;
- wiadomo, że ciepła woda jest wyłączona: z jej sygnału albo w kotle, który jej nie grzeje;
- sygnałowi pompy można już ufać (niżej).

Sygnał niedostępny, nieświeży albo niewskazany liczy się jako nieznany, nigdy jako wyłączony:
czujnik wtedy się wyłącza, a minuta liczy się od nowa. **C.o. aktywne** nigdy nie jest czytane w
miejsce pompy. Gdy czujnik jest już włączony z innego powodu (VT nie wzywa, ciepła woda, odcięcie
zewnętrzne, oddanie kotła, usterka), a po nim następuje przerwa, zostaje włączony i zmienia się
tylko powód, więc SmartPI nie widzi luki. Wyłącza się w kroku, który widzi włączony palnik albo
pompę, albo gdy żaden pokój nie woła. To, co wtyczka zapisuje do kotła, się nie zmienia; nic w
sterowaniu nie czyta tego czujnika i żaden alarm od niego nie zależy.

**Czy to działa: `boiler_pauses`.** Przy włączonym ustawieniu czujnik ma atrybut `boiler_pauses`.
`waiting_for_pump` znaczy: jeszcze nie, nie widać było, by pompa pracowała po zgaśnięciu palnika.
Czujnik działa wtedy jak przy wyłączonym ustawieniu. `counted` znaczy, że wtyczka ufa sygnałowi
pompy i liczy przerwy.

**Pompa pracuje** może być dowolnym czujnikiem binarnym, więc wtyczka ufa mu dopiero po próbie. Po
spalaniu na ogrzewanie, bez ciepłej wody, musi zobaczyć ten sygnał włączony przez 30 sekund bez
przerwy, gdy palnik już zgasł: to dobieg pompy. Wystarczy jedno takie spalanie. Sygnał, który idzie
za płomieniem, gaśnie razem z nim i nigdy nie zyska zaufania. Tak samo gniazdko z progiem między mocą
samej pompy a mocą palnika i sygnał zawieszony na „wyłączony”.

Zaufanie przepada, gdy sygnał pokazuje „wyłączony” przez minutę, choć palnik grzeje pokoje. Podczas
grzania ciepłej wody nic nie jest oceniane. Tak samo przez dwie minuty po nim i dopóki sygnał choć
raz nie zgaśnie, bo pompa zasobnika może pracować jeszcze kilka minut. Zaufanie zdobyte wcześniej
wtedy zostaje. Zaufanie jest tylko w pamięci. Zapis ustawienia przeładowuje wtyczkę, więc zawsze
zaczyna od `waiting_for_pump`; tak samo restart Home Assistanta albo przeładowanie wtyczki.

**Gdy zostaje przy `waiting_for_pump`.** Po kilku spalaniach na ogrzewanie bez ciepłej wody
sprawdź, czy **Pompa pracuje** to własna pompa kotła i czy zostaje włączona co najmniej 30 sekund po
zgaśnięciu płomienia. Sygnał, który idzie za płomieniem, albo kocioł bez dobiegu nigdy nie zyska
zaufania. Zostaw wtedy ustawienie wyłączone: nic nie zmienia.

**Pompa pracuje musi być własną pompą kotła,** nigdy pompą obiegu ani zasobnika. Pompa obiegu, która
też chodzi po spalaniu, uchodziłaby za pompę kotła.

**Ustawienie jest pokazane** na poziomie zaawansowanym, tylko tam, gdzie może działać: sterowanie
ustawione, wskazane **Płomień** i **Pompa pracuje**, a także sygnał ciepłej wody albo typ kotła,
który jej nie grzeje. Zapisane jako włączone zostaje pokazane, byś mógł je wyłączyć. „Przywróć
domyślne ustawienia zaawansowane” je wyłącza.

**Kocioł, który nie podaje pracy pompy.** Jeśli da się zmierzyć moc, którą kocioł bierze z sieci,
sygnał pompy może dać gniazdko z pomiarem mocy na jego zasilaniu. W Home Assistancie: Ustawienia →
Urządzenia i usługi → Pomocnicy → Utwórz pomocnika → Sensor progowy. Jako **Sensor wejściowy** wskaż
czujnik mocy gniazdka i ustaw tylko **Górny limit**, a pole **Opóźnienie** (to histereza, czyli zapas
wokół limitu) zostaw na 0, czyli domyślnie. Wskaż pomocnika jako **Pompa pracuje**.

Aby znaleźć limit, obejrzyj historię mocy gniazdka w każdym stanie: wszystko stoi, pracuje sama
pompa, pali się palnik. Ustaw limit między mocą postoju a mocą samej pompy. Przewodnik nie podaje
wartości, bo w każdym kotle jest inna. Pułapki:

- **Wentylator albo elektronika biorą prąd przy wyłączonej pompie:** pomocnik pokaże wtedy pompę
  włączoną, a „Nie daje ciepła” włączy się późno albo wcale. To bezpieczna strona.
- **Zbyt wysoki limit** nie zauważy wolno chodzącej pompy: czujnik włączy się za wcześnie albo
  zaufanie nigdy nie zostanie zyskane. W razie wątpliwości ustaw niżej. Gdy najmniejsza moc pompy
  jest bliska mocy postoju, ta droga nie działa.
- **Gniazdko, które rzadko podaje pomiar,** pokazuje starą moc. Użyj tylko takiego, które podaje
  każdą zmianę o kilka watów albo pomiar co około 10 sekund.
- **Ochrona przed zamarzaniem** i pompa ćwiczona według harmonogramu uruchamiają pompę bez
  wezwania: to nie wpływa na ten czujnik, ale alarm braku przepływu może się pojawić, gdy
  wszystkie zawory są zamknięte.
- **Inne urządzenie w tym samym gniazdku,** na przykład pompa obiegu, psuje odczyt.
- **Nigdy nie wyłączaj kotła tym gniazdkiem:** odcięłoby to dobieg pompy i ochronę przed
  zamarzaniem. Zablokuj jego przełącznik.
- Gdy moc z gniazdka jest niedostępna albo nieznana, pomocnik jest nieznany i przerwa się kończy.
- Po wskazaniu ten sam sygnał czyta też alarm braku przepływu, rysunek i trend ciśnienia.
  Zły limit psuje je wszystkie.

### 4.12 Strona „Smart Boiler” i karty

Dane wtyczki widzisz na dwa sposoby. Oba pokazują te same dane, z tych samych części:

- **Strona Smart Boiler**, gotowa do użycia: wtyczka dodaje ją do menu bocznego Home Assistanta, ze
  stałą nazwą i ikoną.
- **Karty wtyczki** na twoim własnym pulpicie: wybierasz karty i ich kolejność, a pulpitowi
  nadajesz nazwę i ikonę.

Używaj obu albo tylko jednego. Ukrycie strony zostawia karty. Tam, gdzie jest zainstalowany
własny panel VT, VTherm Dashboard, wtyczka pokazuje się też w nim, bez żadnych ustawień
([W VTherm Dashboard](#w-vtherm-dashboard)).

**Co, gdzie i jak się nazywa.** Nazwy samej wtyczki idą za językiem Home Assistanta; tu są
polskie. Nazwy Home Assistanta w polskim interfejsie mogą brzmieć trochę inaczej.

| Co | Gdzie | Nazwa |
|---|---|---|
| Gotowa strona | menu boczne Home Assistanta | **Smart Boiler** |
| Pokazanie albo ukrycie strony, dla wszystkich | Ustawienia → Urządzenia oraz usługi → **Smart Boiler for Versatile Thermostat** → **Konfiguruj** → **Ogólne** | ustawienie **Strona Smart Boiler w menu bocznym** |
| Kolejność i ukrycie pozycji we własnym menu bocznym | twój profil (na dole menu bocznego) → zmiana kolejności i ukrywanie pozycji menu bocznego → **Edytuj**; albo przytrzymaj nagłówek menu bocznego | ustawienie Home Assistanta, osobne dla każdego użytkownika |
| Karty | twój pulpit → edycja → **Dodaj kartę** → wyszukaj „Kocioł” | **Kocioł: stan**, **Kocioł: schemat**, **Kocioł: krzywa grzewcza**, **Kocioł: ostatnie 24 h**, **Kocioł: modulacja palnika** |
| Własny pulpit | Ustawienia → Pulpity → **Dodaj pulpit** | nazwa i ikona, które mu nadasz |
| Wtyczka w VTherm Dashboard, tam, gdzie jest zainstalowany | **Overview** panelu, jego zakładka **Smart Boiler**, każdy termostat i jego **Configuration** | zobacz [W VTherm Dashboard](#w-vtherm-dashboard) |

Stronę widzi każdy. Zmienić coś na niej może tylko administrator, a każda zmiana najpierw prosi
o potwierdzenie.

**Strona w menu bocznym.** Strona ma stałą nazwę i ikonę. Ustawienie **Strona Smart Boiler w menu
bocznym** (ustawienia wtyczki, **Ogólne**; domyślnie włączone) ją pokazuje albo ukrywa, od razu
i bez przeładowania wtyczki. Gdy jest wyłączone, strony nie ma, a jej adres już jej nie
otwiera, ale karty zostają. Nie ma ustawienia nazwy, ikony ani odbiorców. Kolejność w menu
bocznym i to, co każdy w nim widzi, należą do Home Assistanta (tabela wyżej). Własna strona pulpitów
w ustawieniach Home Assistanta (Ustawienia → Pulpity) nie może pokazać tej strony: pokazuje tylko
pulpity, które zrobisz, nigdy strony dodanej przez integrację.

**Nazwa strony w menu bocznym** to **Smart Boiler** w każdym języku: Home Assistant pokazuje
nazwę, którą integracja daje swojej stronie, tak jak jest, taką samą dla każdego. Sama strona używa
języka twojego profilu.

**Własny pulpit z kart.** Jeśli chcesz inną nazwę, ikonę albo miejsce, zbuduj pulpit z kart
wtyczki:

1. Otwórz Ustawienia → Pulpity, dodaj pulpit i nadaj mu nazwę i ikonę.
2. Otwórz go, włącz edycję i dodaj kartę. Wybierak kart pokazuje karty wtyczki pod hasłem
   „Kocioł” (karty są wymienione niżej).
3. Dodaj karty, które chcesz, w kolejności, jaką chcesz, i zapisz.

Odtąd nazwa, ikona, kolejność i widoczność tego pulpitu należą do Home Assistanta, w Ustawienia →
Pulpity. Własną stronę wtyczki możesz zabrać z menu bocznego ustawieniem opisanym wyżej.

| Zakładka | Co pokazuje |
|---|---|
| Przegląd | Od góry: stan, kafelki, instalacja, ciepła woda, krzywa grzewcza, potem zakres czasu z modulacją palnika i wykresami. Opis w całości pod tabelą. |
| Palnik | Dla pokazanego zakresu czasu (niżej), doba lub mniej: metryki palnika, krótkie palenia z udziałem tych poniżej 3 minut obok i palenia (ogrzewanie, ciepła woda, nieznane). Także jak długo trwały pełne palenia ogrzewania, z wyróżnionymi krótkimi. Opis w całości pod tabelą. |
| Zużycie | Gaz na stopniodzień i stopniodni, gaz na stopniodzień z ostatnich 12 tygodni i zmiana wobec wczoraj według przyczyn. Przy nieznanej wartości mówi, dlaczego. Opis w całości pod tabelą. |
| Analizy | Trzy podzakładki: starty grzania palnika, dzień po dniu z ostatnich 4 tygodni i według godzin; sygnatura energetyczna; diagnostyka: restarty interfejsu, nieudane zapłony i zaniki płomienia kotła. Opis w całości pod tabelą. |
| Dziennik | Co wtyczka zdecydowała i dlaczego w zakresie czasu wybranym na jego górze — ostatnie 24 h, chyba że wybierzesz inny, najwyżej ostatnie 14 dni (poniżej). Opis w całości pod tabelą. |
| Stan i alarmy | Diagnoza kotła, moce kotła wobec tego, czego potrzebuje dom, karta odcięcia zewnętrznego, karta otwartych zaworów, wszystkie alarmy, stan sygnałów, wartości budynku i minimalna temperatura zasilania na łagodne dni. Opis w całości pod tabelą. |

**Zużycie, w całości.**

- Gaz na stopniodzień i stopniodni: dla każdego dnia, o ile stopni na dworze było zimniej niż próg
  grzania, zsumowane z ostatnich 7 dni. Kafelek podaje obecny próg.
- Gaz na stopniodzień z ostatnich 12 tygodni. Pogoda wyrównuje się na stopień chłodu, więc tygodnie
  da się porównać, a niżej znaczy lepiej. Każdy tydzień ma wartość od 14 stopniodni i
  prawdopodobne pasmo z rozrzutu dni tego domu.
- Zmiana wobec wczoraj według przyczyn: **Pogoda**, **Ciepła woda**, **Temperatury w
  pokojach** (średnia temperatura zadana w pokojach, ustawiana w VT, a nie ustawienia wtyczki) i
  **Reszta**.
- Przy nieznanej wartości mówi, dlaczego.

**Analizy, w całości.**

Zakładka ma trzy podzakładki, wybierane rzędem przycisków u góry: **Praca palnika**, **Energia**
i **Diagnostyka**. Strona pamięta twój wybór, dopóki jest otwarta. Podzakładka, która czeka na
dane albo nie może ich odczytać, mówi o tym. W VTherm Dashboard rząd przycisków nie jest
rysowany: trzy podzakładki są stronami menu zakładki Smart Boiler, każda pod swoim tematem (zob.
„Zakładka Smart Boiler” niżej).

**Praca palnika.** Starty palnika na ogrzewanie, bez ciepłej wody. Dzisiejszy dzień nie jest
pokazany: dzień pojawia się, gdy się skończy i wtyczka zapisze jego podsumowanie.

- Zdanie u góry podaje średnią liczbę startów na dzień z ostatnich 7 dni i z tygodnia
  wcześniejszego, a gdy oba mają średnią, także temperatura na zewnątrz w obu: sama pogoda zmienia liczbę
  startów.
- Jeden słupek na każdy z ostatnich 28 dni, ostatnie 7 mocniejszym kolorem. Linia przerywana to
  średnia ze wszystkich narysowanych pełnych dni.
- Dzień jest **pełny**, gdy wtyczka widziała palnik przez 90 % jego czasu. Średnia bierze tylko
  pełne dni i potrzebuje ich 4; gdy jest mniej, karta mówi, ile ma. Dzień z brakiem części danych to
  słupek zakreskowany, dzień bez podsumowania to zakreskowana, pusta kolumna.
- Pod dniami średnia liczba startów w każdej godzinie z ostatnich 4 tygodni. Godzina potrzebuje 4
  pełnych dni z danymi z tej godziny. Wiele godzin z rzędu ze startami to taktowanie kotła.
- **Wskazanie** dnia albo godziny pokazuje liczby w wierszu pod dniami. Wiersz
  pokazuje to, co wskazujesz, a gdy nic nie wskazujesz, to, co przytrzymane. Użyj myszy albo klawiatury (Tab, potem
  strzałki, Home i End). Na telefonie dotknij albo przesuń palec w bok: przytrzymywany
  jest kolejno każdy mijany słupek. Kliknięcie, dotknięcie, Enter albo spacja **przytrzymuje** dzień, a godziny
  pokazują wtedy ten dzień zamiast średniej. To samo jeszcze raz albo Escape go puszcza. Godziny
  działają tak samo, osobno.

**Energia.** Sygnatura energetyczna: gaz na grzanie każdego dnia wobec średniej temperatury
zewnętrznej. Zimniejsze dni biorą więcej gazu. Bez wybranego licznika gazu gaz jest szacowany z
modulacji i dwóch stawek gazu, w jednostce danych gazu kotła.

- **Wynik jest na górze**: o ile mniej albo więcej gazu dom zużywa pod sterowaniem niż bez
  niego przy podobnej temperaturze na zewnątrz, a pod nim prawdopodobny zakres. Różnica pokazuje
  się tylko, gdy oba zakresy na siebie nie zachodzą; inaczej karta mówi, że nie widać jeszcze
  wyraźnej różnicy.
- Rysunek pokazuje osobno dni tylko obserwowane i dni pod sterowaniem, każdą grupę z jej linią,
  jeśli ją ma. Pusty punkt to dzień w żadnej linii (ciepły albo bez gazu na grzanie). Pod nim
  mały wiersz przy każdej grupie: o ile więcej gazu dziennie zużywa dom na każdy stopień chłodniej.
- **Jeszcze bez porównania** ma swój powód. Najczęściej trzeba poczekać na więcej dni: każda
  grupa potrzebuje 7 dni grzania. Dzień bez sterowania przybywa tylko, gdy sterowanie jest
  wyłączone albo nieustawione; dzień pod sterowaniem, gdy wtyczka steruje kotłem godzinę lub
  dłużej. Albo na inną pogodę: dni muszą się różnić o 8 °C (14,4 °F). Gdy gaz nie idzie za
  pogodą, sprawdź licznik gazu albo modulację i stawki gazu.
- **Pominięte dni**: dzień jest dopasowywany tylko ze źródłem gazu, którym go zmierzono. Po innym
  liczniku gazu albo innych ustawieniach gazu starsze dni są pomijane, a karta mówi, ile ich jest.
  Liczą się znowu, gdy wrócisz do tego samego źródła. Ostatnie 28 dni jest podsumowane od nowa dla
  nowego źródła. Zmiany źródła z czasu, gdy dni nie były jeszcze nim oznaczane, nie da się
  rozpoznać.
- **Pusta karta** mówi, co wybrać i gdzie: sygnał płomienia, źródło gazu i temperaturę na
  zewnątrz. Przy kotle olejowym nie ma czego porównać.

**Diagnostyka.** Karta **Kocioł i jego interfejs** pokazuje, jak często restartował się interfejs
kotła i jak często kocioł nie zapalił albo stracił płomień. Tylko informuje: bez koloru i bez alarmu,
a sterowanie z niej nie korzysta. Gdy nic dla niej nie wybrano, mówi, co wybrać i gdzie. To, czego nie
da się teraz odczytać, także w pierwszych chwilach po starcie, ma napis „Teraz nieznane”, nigdy
„brak”.

- **Restarty**, gdy wybrano **wskaźnik restartu** ([12.3](#123-interfejs-kotła)), a sterowanie jest
  ustawione: „Ostatnie 24 h: 1 · ostatnie 7 dni: 3”, „brak” albo „200 lub więcej”, i **Ostatni
  restart**, gdy jest znany. „Liczone od {data}” widać, dopóki liczenie trwa krócej niż 7 dni albo gdy
  wskaźnika nie da się teraz odczytać. „Home
  Assistant był w tym czasie wyłączony przez {h} h; restarty z tych godzin nie są policzone” widać,
  gdy był wyłączony łącznie dłużej niż godzinę.
  - **Czego liczba nie obejmuje:** restartu, gdy Home Assistant był wyłączony, restartu samego
    układu PIC bramki (wskaźnik go nie pokazuje) i czasu, gdy wpis wtyczki był wyłączony, a Home
    Assistant działał. Zmiana w ciągu 10 minut od już policzonej to ten sam restart.
  - **Zdrowy interfejs** restartuje się rzadko: raz na tygodnie, po aktualizacji albo zaniku
    prądu. Nocny restart ustawiony w bramce też się liczy.
  - **Na co patrzeć**, gdy restartuje się często: na przyczynę restartu, jeśli interfejs ją
    podaje, na jego zasilanie i na Wi-Fi.
- **Nieudane zapłony** i **Zaniki płomienia**, każde, gdy wybrano własny licznik kotła
  ([12.6](#126-usterki-i-bezpieczeństwo)), ze sterowaniem albo bez: ostatnie 24 godziny i 7 dni, a pod
  nimi „Licznik w kotle: 12”, czyli suma, którą podaje kocioł.
  - To te same liczby, według których oceniany jest alarm **Niestabilny zapłon**; od ilu ostrzega,
    mówi tabela alarmów w [7](#7-alarmy-i-zgłoszenia-w-naprawach).
  - Restart bramki, która przez chwilę pokazuje 0, niczego nie dodaje.
  - „0 może też znaczyć, że kocioł tego nie liczy” widać przy zerze: niektóre kotły odpowiadają 0 i
    nigdy nie liczą.
  - „Liczone od {data}” widać, gdy licznik nie był jeszcze znany przez całe 7 dni.

Te same liczby podają narzędzie stanu dla asystentów i diagnostyka (`gateway_health`,
`ignition_health`).

**Dziennik, w całości.**

Dziennik pokazuje:

- starty i zatrzymania wtyczki;
- przejęcie kotła przez sterowanie, jego oddanie albo trzymanie go przez zapis ustawień;
- przy zatrzymaniu oddanie wysłane, ale jeszcze niepotwierdzone, które następny start ponawia;
- wezwanie ciepła;
- każdy początek i koniec wstrzymywania centralnego ogrzewania przez odcięcie zewnętrzne, z
  temperaturą zewnętrzną, progiem i powodem końca;
- każdy początek i koniec wstrzymywania grzania przez limit otwartych zaworów — za mało otwartych
  zaworów albo zawór, którego nie da się odczytać — z otwarciami razem, potrzebną sumą i, na
  końcu, z tym, jak długo trwało. Wstrzymanie, którego przyczyna się zmienia, to jedno
  wstrzymanie: jeden dodatkowy początek z nową przyczyną po 2 minutach i jeden koniec. Gdy pokój za mały
  na samodzielne grzanie czeka na inne, dziennik mówi o tym dopiero po 30 minutach i bez sum;
- każdy początek i koniec trzymania otwartego zaworu pokoju dla pompy kotła, z nazwą pokoju i
  powodem;
- zapisaną nastawę wody (zmiany o 1 °C i więcej);
- potrzebę obiegu;
- wodę obiegu za zaworem mieszającym, dopóki prowadzi go sterowanie (pierwszą wartość, potem
  zmiany o 1 °C i więcej), i każde zażądane zamknięcie jego zaworu dla bezpieczeństwa, z przyczyną;
- przytrzymanie „wyłącz” z VT, gdy zmienia się jego długość;
- alarmy;
- każdą prośbę **Grzej wodę teraz** i to, jak się skończyła;
- każde wyzerowanie zmierzonej wartości budynku i każde cofnięcie, z wartością, którą miała, i z
  tym, czy nacisnęła osoba, czy automatyzacja; administrator widzi imię osoby;
- restart interfejsu kotła z czasem, po którym sterowanie znów wysłało swoje polecenia;
- zapisane ustawienia, każde zmienione pole z wartością przed i po (temat główny i węzeł MQTT
  tylko jako „zmienione”).

Każdy start i zatrzymanie mówi, dlaczego: Home Assistant wystartował albo się zatrzymuje,
przeładowanie, zapisanie ustawień, integracja wyłączona albo znów włączona, nowa wersja. Gdy
wtyczka tego nie wie, mówi to.

Każdy alarm ma wpis, gdy się zaczyna — z tym, co ustalił, a bez tego z tym, czego pilnuje. Ma
kolejny wpis, gdy zmienia się jego poziom albo ustalenie, a on trwa, i wpis, gdy się kończy:
ustąpił, wtyczka się zatrzymała albo zmieniono ustawienia, z tym, jak długo trwał.

Przy zatrzymaniu każdy trwający alarm się kończy; po starcie ten, który nadal trwa, otwiera się
znowu jako „nadal trwa po ponownym starcie”, liczony od chwili, gdy się zaczął. Wpisy zapisane
przez wcześniejszą wersję zostają, jakie były.

Widać to jako pasy, które przybliża się przeciągnięciem, i jako listę z filtrami.

**Dlaczego:** wpis o długim paleniu, o pokojach, które ciągle wołają, albo o częstych startach
rozwija się pod **Dlaczego**. Pokazuje, co wtyczka zobaczyła w tej chwili:

- jej liczby;
- każdy pokój i jak się miał (niedogrzany i nienagrzewający się, pominięty z powodu okna, świeżo
  podniesiona nastawa i tak dalej; termometr, który zamilkł, z tym, jak dawno VT go zmierzyło);
- wartości reguły;
- dla startów, każdy start z tym, co go wywołało.

**Pokaż na wykresie** przesuwa wykresy na karcie Przegląd do tej chwili, w ciągu ostatnich 24
godzin; gdy wybrany jest inny zakres czasu, który jej nie obejmuje, wykresy wracają do ostatnich
24 h. Dowody zbiera się tylko w chwili zdarzenia, na 100 najnowszych wpisach, i są też w
diagnostyce.

**Stan i alarmy, w całości.**

- Diagnoza kotła, każdy powód prostymi słowami z jego liczbami i dniami, które każda liczba
  obejmuje. Do tego metoda, którą oceniono starty, powód, dla którego jest wstępna, oraz dzień
  początku monitorowania z liczbą dni odczytanych sprzed niego
  ([4.1](#41-monitorowanie-i-diagnoza-kotła)).
- Moce kotła wobec tego, czego potrzebuje dom.
- Karta **Odcięcie zewnętrzne**, widoczna, gdy odcięcie jest włączone. Mówi, czy teraz wstrzymuje
  centralne ogrzewanie, z progiem, pasmem, temperaturą zewnętrzną, skąd pochodzi i od kiedy.
- Karta **Otwarte zawory**, widoczna, gdy włączony jest limit otwartych zaworów.
  Mówi, czy grzanie czeka, jest zablokowane przez zawór, którego nie da się odczytać, jest zamiast
  tego wstrzymane przez odcięcie zewnętrzne albo najkrótszą przerwę, czy nie jest wstrzymane. Gdy
  wołałyby już tylko zawory trzymane otwarte dla pompy, mówi, że grzanie czeka, aż zawoła jakiś
  pokój. Pokazuje otwarcia razem,
  sumy startu i stopu, liczbę zaworów, których nie da się odczytać, i to, czy grzanie ruszyłoby
  teraz, gdyby VT zawołał. Gdy pokój za mały na samodzielne grzanie czeka na inne, mówi to i pomija
  sumy. Gdy wtyczka jeszcze nie wie, zaraz po starcie albo gdy kocioł nie daje danych, mówi „Teraz
  nie wiadomo.”
- Wszystkie alarmy, najpierw aktywne, każdy otwiera swoją historię. Ten, którego nie da się ocenić,
  mówi dlaczego, a trend, ile ma odczytów i ile potrzeba. Ten, który tu nie ma zastosowania — dryf
  histerezy, gdy palenia kończą się z wezwaniem VT, albo zbyt gorąca woda w obiegu, gdy żaden
  obieg nie ma własnego pomiaru — jest osobno w grupie **Nie dotyczy**, z powodem.
- Stan sygnałów.
- Wartości budynku z ich źródłem: wtyczka mierzy je sama z obserwowanych dni i niczego się nie
  wpisuje. Gdy wartość jeszcze się nie liczy, strona pokazuje, jak daleko jest pomiar: dni grzania
  wobec 21 potrzebnych do wartości, która się liczy, i rozrzut temperatur zewnętrznych tych dni
  wobec 8 K.
  - Straty ciepła od 3 dni grzania pokazują wartość wstępną z plakietką „Wczesna”, jej
    prawdopodobnym zakresem i dokładnością, z dopiskiem, że nic jej jeszcze nie używa. Wcześniej
    pokazują „—” i „1 z 3 dni grzania na pierwszą wartość; wtyczka używa jej od 21 dni”. Gdy tydzień był za łagodny albo za równy na zakres poniżej ±100 %, strona to mówi.
  - Próg grzania pokazuje 15 °C z plakietką „Założony”. Od 3 dni pokazuje obok
    niego, dokąd wskazują dni („na razie około 16 °C, ±4 °C”). Gdy zakres jest szeroki, mówi, że
    opiera się to głównie na tym, co zwykłe w domach.
  - Gdy wyzerowanie można cofnąć, strona pokazuje „Reset: {data}” i przycisk **Cofnij reset**
    obok **Zresetuj**. Oba przyciski pytają o potwierdzenie i mówią, ile kosztują; działają tylko
    dla administratora.
- Minimalna temperatura zasilania na łagodne dni z uzasadnieniem albo z powodem, dla którego teraz
  nic nie proponuje ([12.12](#1212-temperatura-wody-z-kotła)):
  - „Bez zmian” tam, gdzie przy najzimniejszej wodzie widzianej dość często cykle są w
    większości dość długie;
  - „Liczenie”, z tym, ile z 20 cykli ma przedział;
  - „Brak wartości do zaproponowania”, gdy kocioł wyłącza się za wcześnie przy każdej dość często
    widzianej temperaturze wody;
  - jej szacunek z mocy kotła, z dopiskiem „jeśli krzywa po prostu utrzymuje ciepło w pokojach
    przy otwartych zaworach” i z temperaturą zewnętrzną, przy której go odczytano.
- Porada o „krzywej”, najniższej wodzie i długich paleniach mówi, o czyjej wodzie jest
  (**Oceniane po wodzie**, **Czyja woda**) i liczy tylko godziny, w których dawano wodę tej
  grupy, tak jak zapamiętała je historia. Historia sprzed jej zapisywania liczy się jako krzywa
  główna, gdy dom nie ma innej grupy, a w przeciwnym razie jest pomijana. W domu z samą krzywą
  główną każdy tekst zostaje bez zmian. Alarm **Za gorąca woda w obiegu** wymienia swój
  obieg (**Za gorące obiegi**).
- Czyją wodę kocioł daje teraz i jaką własną najniższą wodę trzyma kocioł, gdy ją trzyma
  (**Własna najniższa temperatura wody kotła**).

**Przegląd, w całości.**

**Stan i kafelki.**

- Stan z przyczynami — gdy sterowanie nie może działać (**Niedozwolone**), to, co je blokuje,
  każda blokada z nazwy, żeby było wiadomo, co poprawić — i to, czy **Sterowanie** jest
  włączone. Administrator dostaje **Zmień w ustawieniach**, co otwiera stronę wtyczki w
  ustawieniach Home Assistanta, gdzie przełącza się sterowanie. Płomień stanu jest wypełniony,
  gdy palnik pali, obrysowany w kolorze grzania, gdy kocioł jest wezwany do grzania, a palnik nie
  pali — także wtedy, gdy wtyczka nie widzi palnika — i szary w pozostałych przypadkach.
- Tytuł stanu mówi **Wzywa kocioł do grzania**, gdy sterowanie przekazuje wezwanie dalej (z
  dopiskiem „temperatura awaryjna”, gdy używa temperatury awaryjnej): to polecenie, które
  wtyczka wydaje, a nie znak, że kocioł grzeje.
- Wiersz stanu pod tytułem mówi, co robi palnik. Mówi **Kocioł wezwany do grzania — palnik w tej
  chwili nie pali**, **Kocioł wezwany do grzania — wtyczka nie widzi palnika** albo **Wtyczka nie
  widzi palnika**, gdy nie da się odczytać sygnału płomienia.
- Gdy VT woła, a odcięcie zewnętrzne wstrzymuje centralne ogrzewanie, wiersz to mówi, z progiem
  i temperaturą zewnętrzną, jeśli wtyczka je zna ([Odcięcie
  zewnętrzne](#odcięcie-zewnętrzne)).
- Gdy najkrótsza przerwa wstrzymuje grzanie, a VT albo pokój woła, wiersz brzmi **Grzanie czeka:
  najkrótsza przerwa po grzaniu jeszcze trwa**.
- Gdy limit otwartych zaworów wstrzymuje grzanie, a VT albo pokój woła, wiersz też to mówi. Brzmi
  **Grzanie czeka: otwarcia razem 30 %, do startu potrzeba 50 %**, albo **Grzanie jest zablokowane:
  nie da się odczytać zaworu** (z nazwami zaworów, gdzie nazywa je alarm), albo **Grzanie ruszy,
  gdy zawór będzie otwarty**. Przy oznaczonych pokojach brzmi **Grzanie czeka: pokój za mały na
  samodzielne grzanie czeka na inne**. Alarm **Grzanie zablokowane: nie da się odczytać zaworu** pokazuje te same
  nazwy w widżecie alarmów VTherm Dashboard
  ([Start dopiero przy otwartych zaworach](#start-dopiero-przy-otwartych-zaworach)).
- Kafelki z zadaną temperaturą wody, zasilaniem, powrotem, temperaturą zewnętrzną, płomieniem
  i liczbą wołających pokoi, tak jak liczy je wtyczka: każdy pokój raz, nazwany tak, jak
  nazywa go wtyczka. Dwa termostaty, którymi steruje termostat nadrzędny, to jeden pokój pod
  nazwą nadrzędnego.
- Obieg za zaworem mieszającym, który prowadzi wtyczka, ma własny kafelek: jego woda zmieszana, z
  jego nastawą i stanem jego zaworu.
- Obieg mieszany przez kocioł pokazuje swoją nastawę i to, co zgłasza jego urządzenie. Faza jest
  słowami: **mieszany przez kocioł · zadana …**, **czeka, aż urządzenie przyjmie zadaną**,
  **włączony**, **wyłączony: teraz bez ciepła dla tego obiegu**, **jego urządzenie jest poza
  zasięgiem**, **w trakcie oddawania** albo **oddany**.
- **Czyją wodę daje kocioł**, w domu, w którym jakikolwiek obieg ma własną wodę:
  - **Woda z kotła według: …** z obiegami albo **krzywą główną** i **Na tej wodzie wołają teraz: …**.
  - **woda jest trzymana po ostatnim wołaniu z: …**, gdy żaden pokój nie woła, ale trzymanie trwa.
  - **Teraz żadne wołanie nie ustala wody z kotła; woda czeka** tam, gdzie nikt nie woła.
  - **Kocioł grzeje tylko obieg, który sam miesza: …** z jego zadaną, gdy wołają tylko pokoje tego
    obiegu. Pozostałe obiegi są wtedy wyłączone, kafelek z zadaną wody pokazuje wodę tego obiegu,
    a `water_basis` ma wartość `nobody`: mówi o wodzie pozostałych obiegów.
  - **VT nie podaje danych dla: …** dla pokoi, o których VT nic nie mówi.
  - Słowa odróżniają „woła” od „trzymane”, nigdy tylko kolorem. **Stan sterowania** ma to samo w
    `water_basis` (`calling`, `held` albo `nobody`), `water_groups`, `water_rooms` i
    `water_unknown_rooms`.
- Gdy kocioł trzyma własną najniższą wodę albo wtyczka ją sprawdza, status to mówi
  (**Kocioł nie schodzi poniżej własnej najniższej temperatury wody, … ; sterowanie prosi o
  chłodniejszą wodę i działa dalej**, [6.2](#62-zmiany-z-zewnątrz)).
- Dopóki Versatile Thermostat nie przekazał żadnego pokoju, kafelek mówi, by raz go
  przeładować.
- Administrator dostaje też odnośnik do strony Versatile Thermostat, gdzie są pokoje.

**Rysunek.**

- Instalacja narysowana z ustawień i z sygnałów kotła, które wskazałeś.
- Woda jest rysowana jako podgrzana tylko wtedy, gdy palnik pali na ogrzewanie (płomień
  włączony, poza ciepłą wodą): samo wezwanie do grzania jej nie podgrzewa.
- Gdy nie wybrano sygnału pompy, woda jest rysowana w ruchu, gdy palnik pali na ogrzewanie albo na
  ciepłą wodę. Płynie do strony ogrzewania, gdy palnik pali na ogrzewanie, a do zasobnika, gdy
  grzeje ciepłą wodę. Pompa kotła robi się zielona.
- Gdy wtyczka nie odróżnia ogrzewania od ciepłej wody (**pali · nie wiadomo, czy na ogrzewanie, czy
  na ciepłą wodę**), nic nie jest rysowane w ruchu.
- Kocioł z zasobnikiem ma na rysunku też zawór trójdrogowy i obieg zasobnika, a port zaworu po
  tej stronie robi się zielony.
- Kocioł dwufunkcyjny nie ma zaworu trójdrogowego: gdy grzeje ciepłą wodę, rysowany jest w
  ruchu jego kran, a gdy grzeje, jego strona ogrzewania, w obu przypadkach z zieloną pompą.
- Rysunek zatrzymuje się, gdy płomień gaśnie, nawet jeśli pompa kotła jeszcze chodzi.
- Gdy odcięcie zewnętrzne wstrzymuje centralne ogrzewanie, kocioł na rysunku mówi **VT woła ·
  wstrzymane, na zewnątrz ciepło**.
- Gdy najkrótsza przerwa wstrzymuje grzanie, kocioł na rysunku mówi **grzanie czeka · najkrótsza
  przerwa po grzaniu**.
- Gdy limit otwartych zaworów wstrzymuje grzanie, kocioł na rysunku mówi **grzanie czeka · za mało
  otwartych zaworów**, **grzanie zablokowane · nie da się odczytać zaworu** albo **grzanie ruszy,
  gdy zawór się otworzy**. Przy oznaczonych pokojach mówi **grzanie czeka · mały pokój czeka na inne**.
- Gdy nie woła żaden pokój, a tylko zawór trzymany otwarty dla pompy, kocioł na rysunku mówi **wołają
  już tylko zawory trzymane otwarte dla pompy**.
- Gdy kocioł grzeje ciepłą wodę, obiegi stoją i są szare, bo woda idzie do zasobnika: kocioł
  daje ciepłej wodzie pierwszeństwo, to nie usterka.
- Gdy wybrano sygnał **Pompa pracuje**, woda jest rysowana tak, jak mówi sygnał, także po
  zakończeniu palenia, tam gdzie wtyczka wie, w którą stronę kocioł kieruje wodę. Kocioł z
  zasobnikiem bez sygnału ciepłej wody tego nie mówi, więc nic się tam nie rusza. Gdy sygnał
  jest wyłączony albo nieznany, żadna woda nie jest rysowana w ruchu.
- Woda wchodzi do obiegu tylko tam, gdzie jest otwarte urządzenie jakiegoś pokoju w nim, tak jak
  liczy pokoje wtyczka (**Wołające o ciepło**). Rury samego kotła ruszają się tylko do ostatniego
  obiegu, do którego woda wchodzi. Gdy żaden pokój liczony przez wtyczkę nie woła, a każdy obieg
  jest znany jako zamknięty, żadna rura się nie rusza, a o pracy pompy mówi tylko jej zielony
  znacznik. Obieg jest znany jako zamknięty, gdy wtyczka zamknęła jego zawór mieszający ze
  względów bezpieczeństwa albo gdy pokoje są znane i żaden z jego pokoi nie woła.
- Woda wchodzi też do obiegu, w którym zawór jest trzymany otwarty dla pompy, bo naprawdę tam płynie.
  Taki obieg nie jest rysowany jako podgrzany.
- Gdy wtyczka nie widzi pokoi obiegu, rury samego kotła nadal ruszają się, gdy pali na ogrzewanie,
  aż do ostatniego obiegu instalacji. Tak jest przy **Tylko monitorowanie**, przy pokoju
  nieznanym i gdy woła tylko pokój podzielony między dwa obiegi.
- Woda przy zaworze pokoju, który jeszcze się zamyka, nie jest rysowana.
- Wtyczka liczy pokoje tylko przy sterowaniu. Dlatego przy wyłączonym sterowaniu (**Tylko
  monitorowanie**) obieg mówi, że wtyczka nie widzi jego pokoi, wszędzie tam, gdzie palnik może
  grzać, a **nie bierze ciepła**, gdy wiadomo, że palnik nie pali.
- Każdy obieg mówi, co robi:
  - **bierze ciepło** (podgrzany, a pokój w nim jest otwarty);
  - **woda krąży, teraz niepodgrzana** (pompa chodzi, palnik nie pali, pokój jest otwarty);
  - **otwarty dla pompy** (żaden pokój w nim nie woła; zawór jest tam trzymany otwarty do zatrzymania
    pompy);
  - **woda krąży, żaden znany wtyczce pokój nie bierze ciepła** (widoczne, gdy pompa chodzi: woda
    krąży, żaden pokój w nim nie woła);
  - **żaden znany wtyczce pokój nie bierze ciepła** (widoczne, gdy pompa nie chodzi albo nie
    wiadomo, czy chodzi);
  - **nie bierze ciepła** (grzana jest ciepła woda albo wiadomo, że palnik nie pali);
  - **wtyczka nie widzi, czy ten obieg bierze ciepło** albo **wtyczka teraz nie widzi pokoi tego
    obiegu**, gdy sygnał albo pokoje są nieznane.
- Sam kocioł mówi **pali · ogrzewanie**, **pali · żaden pokój nie woła**, **pali · ciepła
  woda**, **wezwany · palnik nie pali**, **stoi · pompa pracuje**, **ciepła woda · palnik nie
  pali**, **pali · nie wiadomo, czy na ogrzewanie, czy na ciepłą wodę**.
  Gdy nie widzi palnika, mówi **wtyczka nie widzi palnika**.
  - **pali · żaden pokój nie woła** jest mówione, gdy palnik grzeje, a wtyczka wie, że żaden pokój
    nie woła: **Wołające o ciepło** wynosi 0, żaden pokój nie jest nieznany, a pomocnik kotła
    centralnego VT jest wyłączony. Mówi to tylko teraz, nie dla chwili z przeszłości. Gdy nie
    wybrano pomocnika albo jest niedostępny, kocioł mówi **pali · ogrzewanie**, bo pokój, którego
    wtyczka nie widzi, mógłby wołać.
    - W przytrzymaniu po „wyłącz” z VT ([4.3](#43-kiedy-grzanie-się-włącza-i-wyłącza)) wiersz stanu
      na Przeglądzie mówi, dlaczego palnik wciąż się pali: `vt_off_held`, „Kocioł centralny VT
      przestał prosić o ciepło: grzanie trwa jeszcze przez przytrzymanie „wyłącz” z VT”.
  - **stoi · pompa pracuje** jest mówione, gdy palnik nie pali, kocioł nie jest wezwany, a
    sygnał pompy jest włączony. Gdy grzanie wstrzymuje odcięcie zewnętrzne, zamiast tego stoją jego
    własne słowa. Pompa może chodzić także z innych powodów, na przykład z ochrony przed mrozem,
    więc te słowa nie mówią, dlaczego.
- Dla chwili z przeszłości rysunek bierze to, co zapisano: obiegi, które wołały, a przy obiegu
  zasilającym i grzejniki, i podłogówkę — jaki rodzaj pokoju wołał. Historia sprzed tego
  zapisu pokazuje tylko zasilanie obiegu, bez gałęzi.
- Obieg, który zasila i grzejniki, i podłogówkę, rozgałęzia się pod pompą na dwie gałęzie:
  grzejnik i pętlę podłogówki, osobno, każde podpisane pod spodem w szerokiej karcie.
- Obieg albo jego pokoje z podłogówką, których wodę kocioł daje teraz, są oznaczone **teraz w
  użyciu**, słowami: **woła** osobno od **trzymane po ostatnim wołaniu**. Nic nie jest oznaczone,
  gdy nikt nie woła, dla chwili z przeszłości ani gdy nie da się odczytać Stanu sterowania.
- W wąskiej karcie obiegi są wymienione z nazwy pod rysunkiem.
- Obieg, któremu nie nadano nazwy, ma swój numer i to, skąd bierze wodę, na przykład **Obieg 1
  · prosto z kotła**.
- Tam, gdzie kocioł grzeje ciepłą wodę, kafelek **Ciepła woda** ([4.8](#48-ciepła-woda)).

![Strona Smart Boiler: stan, kafelki i instalacja narysowana z ustawień](../../images/overview-pl.png)

**Modulacja.**

- Modulacja palnika:
  - jej wartość teraz — **Palnik nie pali**, gdy sygnał płomienia mówi, że palnik nie pali, a nie
    0 %;
  - najwyższa i średnia przy paleniu w pokazanym zakresie czasu, średnia ważona czasem i liczona
    tylko z czasu, gdy płomień palił;
  - dla zakresu z przeszłości dużą liczbą jest ta średnia, tak podpisana, a obok stoi tylko
    najwyższa;
  - pod nimi ten zakres czasu na wykresie 0–100 % z zaznaczonym najwyższym punktem.
- Linia modulacji urywa się, gdy palnik nie pali, więc kocioł, który podaje wtedy 0 %, nie
  pokazuje spadku do 0.
- Bez sygnału płomienia linia pokazuje wartości tak, jak je podaje kocioł, a średnia nie jest
  znana.
- Bez sygnału modulacji karta mówi, gdzie go przypisać: w ustawieniach wtyczki, **Ogrzewanie**,
  **Modulacja**.

**Krzywa grzewcza i progi VT.**

- Krzywa grzewcza z „gdzie jesteśmy”, decyzjami z ostatnich 7 dni i podglądem zmian jej
  nachylenia i przesunięcia. Jest rysowana jak zwykły wykres:
  - temperatura na zewnątrz rośnie w prawo, a woda w górę, więc krzywa opada w prawo (niektóre
    sterowniki kotłów rysują ją odwrotnie);
  - znacznik poza końcami wykresu rozciąga oś, do ±40 °C. Zimny koniec zaczyna się od −20 °C lub
    niżej, według projektowego mrozu, ciepły od +20 °C, a linie krzywej kończą się na +20 °C;
  - jej linie wyznaczają najniższą wodę i najwyższą, jaką przepuszcza instalacja: najniższą z
    maksimum obiegu (70 °C, gdy go nie ma), maksimum kotła i sterowania.
- Gdy najniższej wody nie wpisano — kocioł standardowy albo zapisany jako niekondensacyjny przed
  tym pytaniem — strona pokazuje „—”. Prosi o wartość z instrukcji kotła, nigdy 20 °C,
  które tylko zastępuje ją, gdy sterowanie czeka.
- Przy wyłączonym sterowaniu karta krzywej pokazuje, gdzie krzywa jest teraz: przy temperaturze
  zewnętrznej, której by teraz użyła, wartość tylko do odczytu (atrybut `curve_outdoor_now`
  **Stanu sterowania**). Jako osobny znacznik pokazuje też własną wodę kotła teraz. Kropki z
  ostatnich 7 dni to własna woda kotła na tle temperatury zewnętrznej, godzina po godzinie.
- Pod wykresem panel zmienia to, co może zmienić strona: nachylenie i przesunięcie, a na
  poziomie zaawansowanym rampę i odstęp decyzji. Każde ma własną kontrolkę, z krótkim tekstem
  o tym, co robi i czym ryzykuje. Nachylenie i przesunięcie są rysowane na wykresie, przed i po
  — przerywana linia to zapisana krzywa, ciągła to nowa — aż do zapisu. Nachylenie można
  też zmienić, przeciągając niebieski punkt przy największym mrozie albo strzałkami w górę i
  w dół.
- Obieg może mieć własną krzywą: za zaworem mieszającym prowadzonym przez wtyczkę, zasilany
  prosto, prowadzony przez inną automatykę, za stałym zaworem albo drugi obieg kotła. Własną
  krzywą mogą mieć też pokoje z podłogówką. Wtedy najpierw wybierz krzywą do zmiany, **Główna**
  albo nazwę obiegu (krzywą podłogi jako **<obieg>: podłogówka**). Nachylenie i przesunięcie
  zmieniają wtedy tę krzywą, rysowaną ciągłą linią w jej kolorze nad jej zapisaną, przerywaną.
  Jeden zapis zapisuje każdą zmienioną krzywą. Karta rysuje krzywą każdej grupy i oznacza tę,
  która teraz obowiązuje. Krzywa główna jest rysowana tylko wtedy, gdy „główna” jest wśród grup
  ustalających wodę.

![Krzywa grzewcza z tym, gdzie jest teraz, i własną krzywą podłogi](../../images/curve-pl.png)

- Kafelek **Progi VT** pokazuje dwa progi VT, jeśli wybrałeś je w **Połączeniu z Versatile
  Thermostat**, z ich jednostkami. Administrator zmienia je tam, przez własne `number.set_value`
  Home Assistanta. Pod nimi kafelek wymienia pokoje, które same nie wezwą kotła i na niego czekały,
  a pozostałe zwija pod **Pokaż wszystkie** ([4.3](#43-kiedy-grzanie-się-włącza-i-wyłącza)).
  Kafelek pokazuje próg 0 jako wyłączony.
- Gdy Zone Boiler Demand decyduje, kafelek jest zamiast tego kafelkiem **Zone Boiler Demand**: jej
  odpowiedź, powód, moc, o którą proszą jej strefy, na tle mocy uruchamiającej kocioł, i próg mocy VT;
  próg liczby urządzeń VT tylko jako rezerwa ([4.3](#43-kiedy-grzanie-się-włącza-i-wyłącza)).
- Przy progu urządzeń 1 jeden zawór lekko uchylony przy nastawie podtrzymuje pracę kotła.

**Wykresy.**

- Pokazany zakres czasu — ostatnie 24 h, chyba że wybierzesz inny (niżej) — z recordera, jako
  najwyżej trzy wykresy na jednej osi czasu, każdy tylko tam, gdzie jego encje są wskazane. Obieg
  z własną wodą dodaje wykres (niżej).
- Woda kotła: zasilanie jako pas od najniższego do najwyższego w każdym krótkim odcinku czasu,
  ze średnią jako linią; powrót; zadana, przerywana; i zacieniowany czas, gdy kocioł grzał
  ciepłą wodę.
- Ciepła woda, gdy jest wskazana: zasobnik i jego zadana, przerywana.
- Praca kotła: kiedy VT wołał o ciepło (pomocnik, który przełącza jego kocioł centralny),
  płomień, ogrzewanie i ciepła woda — każde na swoim pasku, gdy jego encja jest wskazana, ze
  stanem w zaznaczonej chwili.
- Obieg z własną wodą — za zaworem mieszającym, który prowadzi wtyczka, albo z własnym
  czujnikiem — ma własny wykres, **nazwa: woda obiegu**, po wodzie kotła. Pokazuje jego zasilanie i
  powrót z własnych czujników, a dla zaworu mieszającego, który prowadzi wtyczka, także jego
  nastawę, z zacieniowanymi odcinkami, gdy zawór był zamknięty dla bezpieczeństwa.
- Taki zawór ma jeszcze jeden pasek w pracy kotła, **nazwa: zawór**, gdy jego encja nastawy jest
  wskazana.

![Ostatnie 24 h: woda kotła, woda każdego obiegu, ciepła woda i praca kotła](../../images/chart-pl.png)

- Osie temperatur są dopasowane do pokazanych wartości.
- Jedna linia zaznacza chwilę na każdym wykresie, z jej godziną nad nimi; każda pozycja legendy
  pokazuje swoją wartość w tej chwili, a dotknięcie jej ukrywa jej linię albo znów ją
  pokazuje, póki strona jest otwarta.
- Wybierz albo odtwórz dowolną chwilę, a kafelki, schemat, krzywa i modulacja ją pokażą —
  modulacja ze znacznikiem w tej chwili i wartością z niej.

**Palnik, w całości.**

**Doba lub mniej.**

- Palenie ucięte przez początek albo koniec pokazanego czasu albo przez przerwę w zapisie kotła, np.
  restart Home Assistanta, nie ma prawdziwej długości. Dlatego jest pominięte w pokazanych
  długościach, jak w kafelkach, a ile ich było i dlaczego, jest tam podane.

**Kilka dni.**

- Kilka dni: metryki palnika z całego zakresu, pod nimi słupki dzień po dniu — starty grzania,
  krótkie palenia i średnie palenie — a wybrany dzień pokazuje swoje palenia.

![Zakładka Palnik: kafelki palnika, palenia na osi czasu i ich długość](../../images/burner-pl.png)

**Zakres czasu.** Na karcie Przegląd, pod instalacją i krzywą grzewczą, oraz na górze karty Palnik
przyciski wybierają, jaki czas pokazuje strona. Na karcie Przegląd stoją tuż nad kartą **Modulacja
palnika** i wykresami, które wszystkie idą za zakresem. Przyciski to **Ostatnie 24 h** (domyślnie),
**Dziś**, **Wczoraj**, **7 dni** i **Wybierz dni** — jeden dzień albo kilka, od–do, wybrane z
list ostatnich 8 dni.

Obie karty pokazują ten sam zakres: wybierz go na jednej, a druga za nim pójdzie. Strona pamięta
go, póki jest otwarta; po odświeżeniu zaczyna znów od ostatnich 24 h. Gdy zakres kończy się teraz,
obok przycisków widać **Na bieżąco**, a strona idzie z zegarem; zakres z przeszłości zostaje taki,
jak go odczytano. Dni to dni samego Home Assistanta, od północy do północy w jego strefie czasowej.

Dziennik ma na górze te same przyciski, a do tego **14 dni** i własne dni do dwóch tygodni wstecz,
bo tylko dziennik trzyma tak dużo. Jego zakres jest jego własny: wybór tam nie zmienia karty
Przegląd ani karty Palnik.

- **Na karcie Przegląd** wykresy i karta **Modulacja palnika** idą za zakresem: ich tytuły go
  podają, najwyższa i średnia są z tego zakresu, a wybrać albo odtworzyć można dowolną jego chwilę.
  Przy kilku dniach oś czasu pokazuje dni, a chwila jest podana z dniem. Zakres z przeszłości,
  na przykład wczoraj, nie ma wartości „teraz”: tam dużą liczbą na karcie modulacji jest średnia
  przy paleniu z tego zakresu, tak podpisana, a obok niej najwyższa.
- **Na karcie Palnik**, dla doby lub mniej — ostatnich 24 h, dziś, wczoraj albo jednego
  wybranego dnia — kafelki i palenia są z tego czasu. Dla ostatnich 24 h to czujniki wtyczki, jak
  dotąd. Dla innego zakresu wtyczka wylicza je według reguł monitora.
  - Przy kilku dniach karta pokazuje najpierw kafelki z całego zakresu, wyliczone tak samo. To
    starty na godzinę i godziny palnika z całego czasu, typowe palenie i udziały ze wszystkich jego
    paleń ogrzewania. Potem idą słupki dzień po dniu: starty grzania, krótkie palenia i średnie
    palenie (czas palenia przez liczbę startów).
  - Minione dni pochodzą z dziennych podsumowań wtyczki, dziś do tej chwili — z jej paleń,
    bledsze. Dzień bez słupków nie ma podsumowania: wtyczka go nie zachowała, na przykład bo tego
    dnia nie działała. Wybierz dzień pod słupkami, żeby zobaczyć jego palenia.
  - Wiersz pod kafelkami mówi, co liczą: kafelki tylko palenia ogrzewania. Typowe i krótkie
    palenia liczą tylko pełne, bo palenie ucięte przez początek albo koniec pokazanego czasu nie ma
    prawdziwej długości. To samo dotyczy palenia uciętego przez przerwę w zapisie kotła, np.
    restart Home Assistanta. Wiersz podaje starty ogrzewania, pełne palenia ogrzewania oraz palenia
    na osi czasu, wszystkich rodzajów, z tym, ile z nich zaczęło się przed pokazanym czasem.
    Kafelki mogą więc liczyć 1 pełne palenie, gdy oś czasu pokazuje 3.
  - Typowe palenie to mediana: środkowe palenie, a przy parzystej liczbie średnia z dwóch
    środkowych. Przy mniej niż 5 pełnych paleniach ogrzewania kafelki typowego i krótkich paleń
    piszą **za mało pełnych paleń, by ocenić** i ile ich jest, zamiast liczby: jedno palenie
    dałoby 100 %. Czujniki zachowują swoje wartości.
  - Linia kondensacji, na karcie Palnik i na kafelku powrotu w Przeglądzie, to ta dla Twojego
    paliwa: 55 °C dla gazu ziemnego, 51 °C dla LPG, 47 °C dla oleju.

**Dlaczego 8 dni.** Wtyczka trzyma własną kopię historii kotła przez 8 dni. W niej palenia z
dowolnego czasu da się wyliczyć według tych samych reguł co ostatnie 24 h. Starsze dni zostają
tylko jako dzienne podsumowania — liczby, a nie pojedyncze palenia — więc własny zakres sięga 8 dni
wstecz. Karta Przegląd czyta recorder Home Assistanta, który domyślnie trzyma 10 dni, więc te same
8 dni działają i tam.

**Karty zostają przy ostatnich 24 h.** Karty na twoim własnym pulpicie nie mają przycisków zakresu:
**Kocioł: ostatnie 24 h** i **Kocioł: modulacja palnika** zawsze pokazują ostatnie 24 h.

**Zmiany ze strony.** Administrator, po potwierdzeniu:

- zapisuje nachylenie i przesunięcie krzywej grzewczej, a na poziomie zaawansowanym rampę i
  odstęp decyzji, **przez własne ustawienia wtyczki**. Obowiązuje każde sprawdzenie, które robią
  ustawienia, odmowa pokazuje ich własny tekst błędu, wtyczka przeładowuje się jak po każdym
  zapisie ustawień, a dziennik to odnotowuje. Zapisu, przy którym ustawienia by się zatrzymały
  (potwierdzenie, inna sekcja), strona nie robi: dokończ go w ustawieniach;
- zmienia dwa progi VT własnym `number.set_value` Home Assistanta, tak jak karta na pulpicie;
  wtyczka nic tam nie zapisuje;
- zapomina zmierzoną wartość budynku własnymi przyciskami wtyczki i to cofa
  ([4.1](#41-monitorowanie-i-diagnoza-kotła)): jest dopasowywana od nowa z dni, które zaczną się
  potem. Jedno i drugie może zrobić tylko
  administrator; strona najpierw pyta i mówi, ile to kosztuje;
- używa Twoich własnych encji ciepłej wody na kafelku **Ciepła woda** — zadanej i włączania —
  akcjami samego Home Assistanta oraz składa prośbę **Grzej wodę teraz**, która niczego nie
  zapisuje do kotła ([4.8](#grzej-wodę-teraz)).

Sterowania nie przełącza się ze strony: przełącza się je w ustawieniach wtyczki (**Tryb
sterowania**, **Sterowanie włączone**), dokąd strona prowadzi administratora.

**Co pokazuje, a czego nie.** Strona pokazuje tylko to, co wtyczka i Home Assistant już wiedzą.
Punkty krzywej, palenia, tygodnie, sygnatura i dziennik pochodzą z wtyczki, a nie z drugiej kopii
jej zasad. Strona nie czyta niczego z VT: nie ma listy pokoi ani temperatur i nastaw
termostatów; są na własnej stronie VT — nazwy wołających pokoi pochodzą z wtyczki. Wartości,
której encja nie jest wybrana w ustawieniach, strona nie pokazuje. Nieznana wartość to luka, nigdy
ostatnia znana przeniesiona dalej.

Wykresy i modulacja na karcie Przegląd, w wybranym zakresie czasu, oraz ostatnie 7 dni krzywej
pochodzą z recordera Home Assistanta (domyślnie 10 dni). Strona używa języka twojego profilu
(angielski i polski; inne języki widzą angielski; jej nazwa, Smart Boiler, jest taka sama w każdym
języku) oraz jasnego albo ciemnego motywu i działa na telefonie.

Godziny idą za ustawieniem strefy czasowej i formatu czasu w twoim profilu — 12 godzin z AM/PM
(„8:00 PM”), 24 godziny („20:00”) albo tak jak w twoim języku lub przeglądarce — tak jak na
stronach samego Home Assistanta. Dni liczone przez wtyczkę i starty według dni i godzin to dni w strefie
czasowej Home Assistanta; gdy strefa profilu jest inna, podzakładka **Praca palnika** w **Analizach** o tym mówi.

**Karty.** Części przeglądu są też kartami na twoje własne pulpity: **Kocioł: stan**, **Kocioł:
schemat**, **Kocioł: krzywa grzewcza**, **Kocioł: ostatnie 24 h** i **Kocioł: modulacja palnika**
(gdzie je znaleźć: tabela na początku tego rozdziału). Nie mają ustawień: każda sama znajduje
wtyczkę, a zmiany podlegają tym samym zasadom. Są dostępne, póki wtyczka działa, czy strona jest w
menu bocznym, czy nie.

Po aktualizacji odśwież stronę przeglądarki, jeśli karta pokazuje jeszcze starą wersję. Strona
Smart Boiler otwarta podczas aktualizacji mówi to sama, gdy Home Assistant wróci: **Smart Boiler
został zaktualizowany: ta strona to jeszcze stara wersja.**, z przyciskiem **Odśwież**.

W odpowiedzi wtyczki może brakować części, której strona potrzebuje — na przykład gdy strona i
wtyczka są z różnych wersji. Karta lub zakładka mówi wtedy **odpowiedź jest niepełna: strona i
wtyczka mogą być z różnych wersji; odśwież stronę**, zamiast się nie wyświetlić.

#### W VTherm Dashboard

**VTherm Dashboard** to własny panel Versatile Thermostat, osobna integracja. Od VT 11 to w nim
VT się konfiguruje i obserwuje, razem z wtyczkami. Tam, gdzie jest zainstalowany, wtyczka
pokazuje się też w nim. Niczego nie ustawiasz: wtyczka sama znajduje panel. Jeśli zainstalujesz
panel później, wtyczka dołącza do niego, gdy tylko panel się uruchomi, bez przeładowania wtyczki;
jeśli panel był otwarty w przeglądarce, odśwież tę stronę przeglądarki. Bez panelu nic się nie
zmienia. Wtyczka jest zrobiona dla wersji panelu od 0.3.0 do 1.0 (bez 1.0). Panel 0.5 jest dla
VT 13. Z VT 12 lub starszym zostań przy panelu 0.4:
0.5 pokazuje tam ustawienia VT tylko do odczytu. Własna strona wtyczki i jej ustawienia od tego
nie zależą.

**Na Overview panelu**, w tej kolejności:

- **Kocioł: alarmy i ostrzeżenia**, pierwszy i na całą szerokość.
  - Na górze podsumowanie: ile alarmów i ostrzeżeń jest włączonych albo, na zielono, **Wszystko
    działa jak należy**, gdy nic nie jest włączone, nie wymaga uwagi ani nie jest nieznane.
  - Gdy żaden alarm ani ostrzeżenie nie jest włączone, podsumowanie mówi, gdzie patrzeć: każdy punkt
    kontrolny, który wymaga uwagi, z tym, co znalazł, a jeśli takiego nie ma, każdy, którego nie da
    się teraz sprawdzić.
  - Pod podsumowaniem alarmy włączone teraz, alarmy nad ostrzeżeniami. **Dlaczego?** obok każdego
    rozwija to, czego alarm pilnuje, dlaczego jest włączony, co znalazł, jego próg, od kiedy trwa i
    dowody, które wtyczka zachowała. Alarmy, których nie da się teraz ocenić, są wymienione pod
    nimi; nie ma wśród nich alarmu, którego funkcja jest wyłączona — np. dlatego, że żaden pokój nie
    podaje, czy jego zawór lub przekaźnik jest otwarty.
  - Potem sześć punktów kontrolnych: **Łączność z kotłem**, **Sygnały**, **Usterka kotła**,
    **Ciśnienie wody**, **Sterowanie** i **Diagnoza kotła**. Gdy diagnoza mówi, że warto się
    przyjrzeć kotłowi, wymienia znalezione problemy, np. częste starty. **Sterowanie** wymaga uwagi,
    gdy włączony jest jego własny alarm, gdy blokada nie pozwala mu działać albo gdy oddało kocioł,
    ale nie wtedy, gdy sam je wyłączysz. Punkt, którego wtyczka nie umie ocenić, pokazuje
    **Nieznany**, nigdy „w porządku”; tak samo **Sterowanie** podczas startu Home Assistanta.

  Widżet czyta własne alarmy wtyczki; nie dodaje żadnych.

  ![VTherm Dashboard: alarmy i ostrzeżenia kotła z punktami kontrolnymi](../../images/dashboard-alarms-pl.png)
- **Kocioł teraz**, po widżecie kotła centralnego VT, na całą szerokość. Po lewej jest ten sam
  rysunek instalacji co na stronie Smart Boiler, większy, żeby napisy były czytelne, z legendą. Obok
  stoi to, co kocioł robi teraz, w grupach, każda wartość tylko tam, gdzie wtyczka ją ma:
  - **Kocioł**: co robi palnik, słowami Przeglądu: pali, jest wezwany do grzania i nie pali, albo
    wtyczka go nie widzi. Grupa ma też wiersz „Sterowanie: …” ze stanem sterowania, modulację
    palnika, wodę z krzywej teraz i wiersz z alarmami i ostrzeżeniami. W wierszu „Sterowanie: …”
    **Wzywa kocioł do grzania** pokazuje się, gdy sterowanie przekazuje wezwanie dalej: to
    polecenie, a nie znak, że kocioł grzeje. Gdy pokoje wołają, ale kocioł nie jest wezwany, a
    palnik nie pali albo go nie widać, pierwszy wiersz grupy mówi, dlaczego kocioł stoi: kocioł
    centralny VT nie woła. Czeka na opóźnienie włączenia. Kocioł zgłasza usterkę. Odcięcie
    zewnętrzne wstrzymuje grzanie. Najkrótsza przerwa jeszcze trwa. Za mało zaworów jest otwartych. Nie da się odczytać zaworu.
    Zawór jeszcze się otwiera. Wołają już tylko zawory trzymane otwarte dla pompy. Przegląd mówi
    to samo w szczegółach płomienia.
    - Gdy sterowanie działa, obok **Wody z krzywej teraz** stoi **Nastawa wysłana do kotła**:
      wartość, którą sterowanie wysłało ostatnio.
    - Gdy różnią się o pół stopnia Celsjusza lub więcej, linia pod nimi mówi dlaczego, jeśli
      wtyczka to wie. Nastawa może dochodzić do celu stopniowo; linia podaje wtedy cel i tempo
      rampy. Albo ogrzewanie jest teraz wyłączone, obieg potrzebuje innej wody lub nastawę trzyma
      maksimum obiegu;
  - **Woda**: zasilanie i powrót, ciśnienie wody, ciepła woda;
  - **Na zewnątrz i pokoje**: temperatura na zewnątrz i ile pokoi woła z ilu (każdy pokój raz);
  - **Obiegi**: każdy obieg po nazwie, a bez nazwy po numerze. Każdy obieg pokazuje, skąd bierze
    wodę, co robi teraz słowami rysunku (**bierze ciepło** tylko wtedy, gdy palnik pali na
    ogrzewanie, a pokój w nim jest otwarty), i jego pokoje, z zaznaczeniem tych, które wołają.
    - Obieg za zaworem mieszającym prowadzonym przez wtyczkę pokazuje wodę zmieszaną i zadaną jako
      liczby oraz własną krzywą słowami.
    - W domu, w którym jakakolwiek grupa ma własną wodę, każdy obieg podaje swój rzeczywisty
      wybór: krzywą główną, własną krzywą albo stałą temperaturę. Dotyczy to także obiegu prosto z
      kotła, obiegu za stałym zaworem i obiegu prowadzonego przez inną automatykę. Obok jest woda
      pokoi z podłogówką dzielących ten obieg, gdy mają własną.
    - Obieg albo jego pokoje z podłogówką, których wodę kocioł daje teraz, są oznaczone, **woła**
      osobno od **trzymane**. Słowami, a nie tylko kolorem. Nic nie jest oznaczone, gdy nikt nie
      woła. Dom z samą krzywą główną wygląda jak dotąd.
    - Obieg mieszany przez kocioł pokazuje swoją nastawę i to, co zgłasza jego urządzenie.

  Na telefonie grupy są pod rysunkiem.

  ![VTherm Dashboard: kocioł teraz, z rysunkiem i każdym obiegiem](../../images/dashboard-boiler-now-pl.png)
- **Krzywa grzewcza**, na całą szerokość, po **Kocioł teraz**: to samo co karta **Kocioł: krzywa
  grzewcza**. Pokazuje, gdzie kocioł jest na krzywej, wodę każdego obiegu, wykres i ustawienia
  krzywej. Tylko pokazuje: nie ma **Podglądu zmian**, suwaka ani odnośnika do ustawień. Krzywą
  zmieniasz na stronie Smart Boiler, w zakładce **Smart Boiler** panelu albo w karcie. Widżet jest
  tylko tam, gdzie sterowanie ustawia temperaturę wody. Znika też, gdy wyłączysz encję **Woda z
  krzywej teraz**.
- **Ostatnie 24 h**, na całą szerokość: te same wykresy co na Przeglądzie strony Smart Boiler,
  z jej suwakiem i odtwarzaniem. Na dole, pod wykresami doby, jest karta **Modulacja palnika**.
  Podąża za chwilą, którą wybierzesz lub odtworzysz na wykresach, jak na stronie. Jest tylko tam,
  gdzie w ustawieniach wtyczki wybrano sygnał modulacji (**Ogrzewanie**, **Modulacja**). Bez tego
  sygnału widżet pokazuje same wykresy.

**Zakładka Smart Boiler** na górnym pasku panelu ma jako swoje strony karty strony Smart Boiler.
Stoją w menu po lewej, podzielonym nagłówkami według tematu: **Przegląd** z zakresem czasu, potem
**Palnik** (**Palnik**, **Praca palnika**), **Energia** (**Zużycie**, **Sygnatura energetyczna**),
**Diagnostyka** (**Diagnostyka**, **Dziennik**, **Stan i alarmy**) i na końcu
**Konfiguracja** (**Ustawienia**). Przegląd nie ma nagłówka. Nagłówki są zawsze rozwinięte. Na telefonie menu
otwiera przycisk u góry. Zakładka strony **Analizy** nie jest tam osobną pozycją: jej trzy
podzakładki są stronami pod swoimi tematami, a rząd przycisków nie jest rysowany. Na samej
stronie Smart Boiler nic się nie zmienia.

Strony to własne widoki strony, bez jej nagłówka. Przegląd i strona Palnik mają
jeden wspólny zakres czasu, jak na stronie; Dziennik ma własny. Dziennik nie ma tam **Pokaż na
wykresie**. Zakładka stoi przed **VT add-ons** panelu. Administrator zapisuje tam krzywą grzewczą i
zapomina wartość budynku tak jak na stronie, po potwierdzeniu.

**Na przeglądzie każdego termostatu VT** widżet **Ten pokój i kocioł** pokazuje:

- czy pokój woła teraz o ciepło (dla pokoju z zaworem regulowanym przez VT liczy się otwarty zawór,
  także gdy jego głowica mówi „bezczynna”, ale nie przy udziale 0). Dla pokoju, którego zawór wtyczka
  tylko trzyma otwarty, mówi **Nie, zawór otwarty dla pompy**;
- że kocioł centralny VT go liczy;
- jego obieg;
- czy najbardziej potrzebuje ciepła w swoim obiegu;
- o ile jest poniżej albo powyżej nastawy;
- jego okno: otwarte, zamknięte albo zamknięte, gdy pokój się dogrzewa;
- w domu, w którym jakakolwiek grupa ma własną wodę, trzy wiersze. Ich nie ma przy starszej
  wtyczce ani w domu z samą krzywą główną:
  - **Woda dla tego pokoju**: krzywa główna, własna krzywa albo stała temperatura. Dla pokoi z
    podłogówką na wspólnym obiegu: **Podłogówka: własna krzywa** albo **Podłogówka: stała
    temperatura**.
  - **Woda z kotła teraz**, w jednym z pięciu zapisów:
    - **Ustawiona dla pokoi z tą wodą**
    - **Jeszcze trzymana dla pokoi z tą wodą, po ostatnim wołaniu**
    - **Dla innych w domu, nie dla tego pokoju**
    - **Czeka: żadne wołanie jej nie ustala**
    - **Nie dla tego pokoju: wodę jego obiegu kocioł ustawia osobno**
  - **Dane z VT**, które mówią **Teraz brak**, gdy VT nic nie podaje o tym pokoju.

Widżet pyta wtyczkę ponownie co 30 sekund. Dla pokoju, którego kocioł centralny VT nie liczy,
widżet pokazuje zamiast tego jeden szary wiersz: pokój nie wzywa kotła, a żeby to zmienić, zaznacz
„Używane przez kocioł centralny” w ustawieniach tego termostatu w VT. Pokój celowo zostawiony poza
kotłem, w jego obiegu w ustawieniach wtyczki, mówi o tym; termostat nadrzędny wymienia termostaty,
którymi steruje i które wołają za jego pokój. Widżet jest ukryty dla termostatu, którego wtyczka
nie zna, i gdy wtyczka nie działa.

**Ustawienia** są w **Configuration** panelu, w grupie **Wtyczki**, jako **Smart
Boiler**; to samo otwiera się ze strony **Ustawienia** w zakładce. To własne ustawienia wtyczki —
te same pola, opisy i sprawdzenia co w oknie ustawień (Ustawienia → Urządzenia oraz usługi →
**Smart Boiler for Versatile Thermostat** → **Konfiguruj**) — ułożone tak, żeby łatwiej je czytać:

- pięć grup: **Kocioł i połączenie**, **Ogrzewanie i obiegi**, **Ciepła woda**, **Bezpieczeństwo
  i zużycie** oraz **Sterowanie**, każda ze swoim stanem: **W porządku**, **Czegoś brakuje** albo
  **Wyłączone**. W każdej grupie sekcje się zwijają, każda z podsumowaniem w jednym wierszu;
- wyszukiwanie w nazwach i opisach ustawień;
- ustawienia zaawansowane za przełącznikiem **Ustawienia zaawansowane**. To poziom szczegółowości
  z **Ogólne**: przełączony, zapisuje się razem z innymi zmianami;
- jeden przycisk **Zapisz** dla wszystkich zmian, który mówi, ile sekcji się zmieniło, oraz
  **Odrzuć**.

Zapis przechodzi te same kroki co **Zapisz i zakończ** w oknie ustawień
([3](#3-szybki-start)). Obowiązuje każde sprawdzenie. Zmiana, która wymaga twojego potwierdzenia,
najpierw pyta i idzie dopiero, gdy potwierdzisz. Odrzucony zapis niczego nie zapisuje: twoje
zmiany zostają, a powód pokazuje się przy jego polu albo sekcji. Zapis przeładowuje wtyczkę, jak
po każdym zapisie ustawień. Sterowanie przełącza się tam też, w pozycji **Tryb sterowania**, według
tych samych zasad. Jeśli ustawienia zmieniły się w międzyczasie gdzie indziej, nic nie jest
zapisywane: wczytaj ustawienia ponownie. Gdy panel nie może wczytać pól formularza Home
Assistanta, ustawienia są tylko pokazane, z tym, gdzie je zmienić.

Każdy widżet to karta jak własne karty panelu, tak wysoka, jak to, co mieści; strony zakładki
mają własne marginesy panelu.

**Kto co widzi.** Panel jest tylko dla administratorów. Jego własna rama — menu i jego własne
napisy — jest po angielsku, francusku albo niemiecku. Części wtyczki idą za językiem twojego
profilu (angielski i polski; inne języki widzą angielski). Wszystkie części wtyczki są pokazane,
gdy tylko wtyczka działa: panel nikomu nie pozwala ukryć ani przestawić widżetów innej integracji,
a wtyczka nie ma do tego ustawienia.

**W sterowaniu nic się nie zmienia.** Widżety i strony tylko pokazują to, co wtyczka wie. Zmiana
zrobiona tam jest taka sama jak na stronie Smart Boiler albo w oknie ustawień, przez te same
sprawdzenia. Sposób, w jaki wtyczka steruje kotłem, się nie zmienia.

### 4.13 Ograniczenie modulacji zostawione przez wcześniejszą wersję

Wcześniejsza wersja mogła ograniczać maksymalną modulację kotła. Obecna wtyczka nie ma takiej
funkcji i nic w tej sprawie nie zapisuje do kotła.

Pojawia się naprawa „Ograniczenie modulacji może nadal hamować kocioł” tam, gdzie magazyn wtyczki
mówi, że ograniczenie mogło zostać. Przychodzi raz, gdy wtyczka odczyta swoje dane przy starcie,
i zostaje, dopóki jej nie zignorujesz. Zdejmij ograniczenie ręcznie, drogą, którą zapisuje się
do kotła:

- **OpenTherm Gateway:** wyczyść nadpisanie maksymalnej modulacji w bramce. W Home Assistancie użyj
  akcji OpenTherm Gateway „Set maximum modulation” z poziomem −1. Albo wyłącz bramkę i włącz ją
  ponownie. Nigdy nie ustawiaj 100 %: to nadpisanie nigdy nie wygasa i zajmuje miejsce własnego
  maksimum termostatu pokojowego.
- **Inne urządzenie:** ustaw jego maksymalną modulację z powrotem na własną wartość, zwykle 100 %.
- **Urządzenie, którego wartości wygasają same, jak EMS-ESP:** nic. Ograniczenie tam znikało po
  około minucie i naprawa się nie pojawia.

### 4.14 °C albo °F

Wtyczka używa jednostki Home Assistanta, °C albo °F (Ustawienia → System → Ogólne → System
jednostek). Dotyczy to wszystkiego, co widzisz i wpisujesz:

- **Ustawienia:** każde pole temperatury pokazuje wartość, granice i krok w tej jednostce. W °F
  pola przyjmują całe stopnie. Wartość, której nie zmieniasz, zostaje dokładnie taka, jak zapisana.
- **Różnica** — przesunięcie krzywej, rampa, margines — jest pokazana w tej
  samej jednostce: 1 °C różnicy to 1,8 °F. Nigdzie nie zobaczysz K.
- **Strona Smart Boiler i karty** pokazują każdą temperaturę w tej jednostce, a wykres krzywej ma w niej
  osie.
- **Encje:** czujniki temperatury przelicza sam Home Assistant. Atrybuty z temperaturą (na przykład
  ustalona nastawa zasilania) wtyczka podaje w tej samej jednostce, tak jak encje klimatu i pogody
  Home Assistanta. Stopniodni są w °C·d albo °F·d, straty budynku w kW na °C albo na °F.
- **Komunikaty** — naprawy, błędy w ustawieniach, odmowy — podają stopnie w tej jednostce.

W środku wtyczka zawsze liczy w °C i w °C zapisuje ustawienia. Dlatego przełączenie Home Assistanta
między °C a °F niczego nie zmienia w grzaniu. Plik diagnostyki zachowuje zapis wtyczki w °C i to
mówi. Każdy wskazany czujnik jest czytany w jego własnej jednostce; czujnik bez jednostki jest
czytany jako °C tylko tam, gdzie Home Assistant działa w °C (rozdział 3, sygnały kotła).
Wtyczka pamięta też jednostkę każdego sygnału w czasie, więc odczyty zapisane przez Home
Assistanta przed przełączeniem przelicza tak, jak zostały zapisane. Jednego przypadku nie widzi:
przełączenia i powrotu wykonanych w całości, gdy wtyczka nie działała; odczyty z tego czasu mogą
być przez chwilę po jej starcie źle odczytane.

Przykłady w tym przewodniku są w °C.

### 4.15 Asystenci AI (MCP)

Asystent AI może zapytać wtyczkę o twój kocioł: „Czy kocioł grzeje?”, „Czemu stanął w nocy?”,
„Czy nie startuje za często?”. Wtyczka dodaje do tego dziewięć narzędzi do zestawu narzędzi AI Home
Assistanta o nazwie **Assist** (od Home Assistanta 2026.11 nazwanego „Device control”). Z tego
zestawu korzystają dwa rodzaje asystentów:

- własny asystent głosowy Home Assistanta, gdy używa modelu językowego (agent rozmowy AI z opcją
  **Control Home Assistant** ustawioną na **Assist** albo **Device control**);
- każda aplikacja AI połączona z **serwerem Model Context Protocol** Home Assistanta (integracja
  „Model Context Protocol Server”).

Wtyczka nie ma własnego kodu MCP: jej narzędzia udostępnia Home Assistant.

**Na co odpowiadają narzędzia:**

| Narzędzie | Odpowiada |
|---|---|
| Boiler status | czy palnik się pali i jego modulacja, woda na zasilaniu i powrocie, temperatura na zewnątrz, ciśnienie wody, ciepła woda, stan sterowania z powodami i z tym, co je blokuje, restarty interfejsu kotła oraz nieudane zapłony i zaniki płomienia |
| Boiler alarms | alarmy i ostrzeżenia włączone teraz, z powodami, od kiedy trwają i z dowodami, alarmy, których nie da się teraz ocenić, z powodem, oraz sześć punktów kontrolnych. Ostrzeżenie o czujniku zewnętrznym nazywa ten czujnik i pokoje, które VT ograniczył. Także otwarte zgłoszenia naprawy wtyczki w Home Assistancie, każde z kluczem, tytułem, ważnością i czasem od kiedy; nazwa w tytule pokazuje się jako „…” |
| Boiler journal | co wtyczka zapisała i dlaczego, od najnowszych — domyślnie ostatnie 24 godziny, najwyżej 7 dni |
| Boiler burner | starty na godzinę, mediana spalania, krótkie spalania, godziny pracy palnika oraz diagnoza kotła z powodami, dniami, które obejmuje każda liczba, metodą i powodem, dla którego jest wstępna. Gdy łagodne dni nie są jeszcze sprawdzone: czego brakuje i jak daleko jest pomiar |
| Boiler analyses | to, co pokazuje zakładka **Analizy**: starty palnika z ostatnich 28 dni, dzień po dniu i według godzin, oraz ten tydzień wobec poprzedniego. Także gaz wobec pogody ze wszystkich przechowywanych dni, najwyżej z roku, bez sterowania i pod sterowaniem |
| Heating curve | nachylenie i przesunięcie krzywej, woda, którą daje teraz, najniższa i najwyższa woda oraz proponowana minimalna temperatura zasilania na łagodne dni |
| Rooms and the boiler | każdy termostat VT tak, jak widzi go kocioł: czy grzeje teraz, jego obieg, czy najbardziej potrzebuje tam ciepła, ile brakuje mu do nastawy, jego okno oraz czy wtyczka trzyma któryś jego zawór otwarty dla pompy. Termostat nadrzędny wymienia te, którymi steruje, a nieudostępnione asystentowi podaje tylko jako liczbę. Gdy limit otwartych zaworów wstrzymuje grzanie, także jego dwa ustawienia, czy jest blisko zamarzania i czy może sam uruchomić kocioł |
| Hot water | ciepła woda teraz, ostatnie ładowania i prośba **Grzej wodę teraz**: czy jest włączona, dlaczego naciśnięcie byłoby teraz odrzucone i jak skończyła się ostatnia |
| Boiler settings | obowiązujące ustawienia, pogrupowane jak menu ustawień: każda wartość z jednostką, wartością domyślną i tym, czy się od niej różni. Może podać tylko jedną grupę |

Zapytaj „Czemu sterowanie nie działa?”, a narzędzie Boiler status wymieni każdą blokadę, tak jak
**Stan sterowania**, także gdy sterowanie jest wyłączone. Gdy sterowanie oddało kocioł na stałe, do
czasu wyłączenia i włączenia go przez ciebie, narzędzie nazwie alarm, który to spowodował.

W domu, w którym jakiś obieg ma własną wodę, narzędzie Boiler status podaje, czyją wodę kocioł daje
teraz i dla których pokoi ([Temperatura wody](#44-temperatura-wody)). Pokój nieudostępniony
asystentowi jest tam tylko policzony. Przy obiegu mieszanym przez
kocioł podaje też jego stan. Narzędzie Rooms and the boiler mówi wtedy, za czym idzie woda każdego
pokoju: za krzywą główną, własną krzywą czy stałą temperaturą.

Narzędzie Boiler status podaje też odcięcie zewnętrzne: czy teraz wstrzymuje, czy by wstrzymało, z
progiem, pasmem, temperaturą zewnętrzną, jej źródłem i od kiedy ([Odcięcie zewnętrzne](#odcięcie-zewnętrzne)).
Dla każdego obiegu za zaworem mieszającym podaje jego wodę teraz, wodę zmieszaną, co ostatnio
dostał zawór (°C albo %) i stan napędu. Podaje też, która z sześciu reguł trzyma zawór prowadzony
przez położenie (`rule`, jak w Stanie sterowania), i czy zawór jest zamknięty dla bezpieczeństwa
albo się nie zamyka.

Gdy Zone Boiler Demand jest ustawiona, narzędzie Boiler status podaje też, co ona mówi
(`zone_boiler_demand`): czy decyduje, jej odpowiedź i powód oraz ile stref się liczy. Podaje też
moc, o którą proszą jej strefy wołające według mocy, moc, od której uruchamiają kocioł, i moc,
poniżej której ich wezwanie się kończy. Nie nazywa żadnej strefy.

Narzędzie Boiler status podaje najkrótszą przerwę (`least_pause`): czy jest włączona, czy
wartość nadaje się do użycia, minuty, czy teraz wstrzymuje ciepło i kiedy się kończy. Ustawienie
podaje narzędzie Boiler settings. Dziennik nigdy nie mówi o przerwie: żaden wpis jej nie podaje.

Narzędzie Boiler status podaje też limit otwartych zaworów (`valve_guard`): czy wtyczka teraz
wstrzymuje ciepło pokoi, powód i to, czy grzanie ruszyłoby, gdyby VT zawołał. Przy **Nie, tylko
alarm** jego `on` to false. Jego `status` to jedno z: free, opening, held, locked, small_rooms, invalid
albo off. Gdy zapisanej wartości nie da się użyć, `problem` mówi której, a limit niczego wtedy nie
wstrzymuje. Narzędzie podaje sumę otwarć, sumy startu i stopu oraz zawory, których nie da się odczytać.
Pokoje bez ciepła nazywa tylko tam, gdzie są udostępnione asystentowi. Obiegi, których drogi nie da się
odczytać, nazywa zawsze, udostępnione czy nie, gdy alarm blokady jest włączony. Podaje też pokoje
oznaczone jako za małe na samodzielne grzanie, których oznaczenie teraz się liczy: ich liczbę i nazwy
tych, które są udostępnione asystentowi.

Podaje też pokoje, które teraz zdejmują limity, bo są blisko zamarzania (`limits_lifted_by`, z liczbą w
`limits_lifted_by_count`; `null`, gdy limit jest wyłączony albo gdy nie wiadomo). Podaje `alarm_cannot_come_because`: co w
Twojej instalacji sprawia, że alarm braku przepływu nigdy nie przychodzi: bypass albo sprzęgło
hydrauliczne, brak sygnału pompy, pokój, którego zawory nigdy nie podają otwarcia, albo brak sygnału
ciepłej wody. Przy **Nie, tylko alarm** ten alarm to jedyna ochrona przed pompą tłoczącą w zamknięte
zawory, więc warto o to zapytać.

Narzędzie Boiler status podaje też **Trzymaj ostatnie zawory otwarte do zatrzymania pompy**
(`hold_last_valves`): czy opcja jest włączona i może tu działać. Jeśli nie może, `cannot_act_because`
mówi dlaczego: VT starszy niż 14, bypass, brak sygnału płomienia albo brak pasującego zaworu. Mówi,
ile zaworów jest teraz trzymanych, od kiedy i czy któryś jest właśnie zamykany albo się nie zamknął.
Podaje też zawory, które spóźnione polecenie wtyczki mogło zamknąć po tym, jak VT je otworzył
(`shut_late` i `shut_late_count`, drugie ustalenie alarmu **Trzymany zawór się nie zamknął**): ich
pokoje mogą zostać zimne.

Przy włączonej opcji narzędzie podaje też każdy zawór, który VT zamknął sam, i dlaczego
nie został trzymany otwarty, ostatnim razem (`not_held` i `not_held_count`, z `cause`, jego słowami w
`cause_text` i z `at`). Większość powodów jest normalna ([Trzymaj ostatnie zawory otwarte do
zatrzymania pompy](#trzymaj-ostatnie-zawory-otwarte-do-zatrzymania-pompy)). Pokój i jego zawór
nazywa tylko tam, gdzie są udostępnione asystentowi.
Narzędzie Rooms and the boiler mówi to przy każdym pokoju (`held_open`). Opcję podaje też narzędzie
Boiler settings.

Narzędzie Boiler status podaje też, kiedy kończy się opóźnienie włączenia centralnego kotła VT
(`start_due_at`, tak jak pokazuje je **Wezwanie do grzania**) i opisuje `no_heat` z jego powodem,
`boiler_pauses` i `rooms_calling`.

Gdy limit otwartych zaworów wstrzymuje grzanie, narzędzie Rooms and the boiler podaje przy każdym pokoju
jego dwa ustawienia, `too_small_to_heat_alone` i `limits_ignored_near_freezing`, czy jest blisko
zamarzania (`near_freezing`) oraz czy może sam uruchomić kocioł, tak jak mówi to kafelek progów.
`can_call_alone` ma jeszcze jedną odpowiedź, `only_with_others`: pokój oznaczony jako za mały na
samodzielne grzanie. `near_freezing` jest nieznane (`null`), gdy temperatura pokoju nie jest znana od
godziny: może być zimny.

Narzędzie Boiler settings podaje też stan limitu i sumę. Podaje dwie listy z zakładki **Pokoje i limity** pod ich
nazwami: pokoje za małe na samodzielne grzanie i pokoje, w których limity obowiązują także blisko
zamarzania, czyli pokoje odznaczone w **Nie respektuj limitów poniżej 7 °C**. Gdy VT jest starszy niż 14
i nic nie jest zapisane, pomija limit, jego liczby i najkrótszą przerwę: tam ich nie oferuje.

Narzędzie Boiler journal wymienia też początki i końce wstrzymywania przez limit, początki i końce
wstrzymywania przez odcięcie zewnętrzne oraz każdy pokój z trzymanym otwartym zaworem i powód, dla
którego się to skończyło. Przy końcu wstrzymania przez limit podaje przyczynę słowami, obok jej kodu.
Wymienia też każdy zapis ustawień z każdym zmienionym polem, przed i po, z temperaturą w jednostce
Home Assistanta.

Gdy ustawienie jest listą pokoi, narzędzia podają obok listy nazwy pokoi, w tej samej kolejności. W
narzędziu Boiler settings to `value_names`. W narzędziu Boiler journal to `before_names` i
`after_names`. Pokój, który nie jest udostępniony asystentowi, ma wartość `null`.

Gdy nie udało się odczytać części odpowiedzi, odpowiedź ma `incomplete`: miejsca, w których coś
zawiodło, jako krótkie kody. To, co jest tam puste albo go brakuje, jest wtedy usterką wtyczki, a nie
znaczy „nic” ani „jeszcze nie wiadomo”. Reszta odpowiedzi jest w porządku. Jeśli to się powtarza,
wyślij plik diagnostyki ze zgłoszeniem ([Co zostaje lokalnie](#what-stays-local)). Odpowiedź bez
`incomplete` została odczytana w całości. Narzędzie, które zawiedzie całkiem, odpowiada błędem.

Dla każdego obiegu za zaworem mieszającym narzędzie Heating curve podaje, czy jego woda jest stała,
czy według własnej krzywej, oraz stałą wodę albo nachylenie i przesunięcie. Dla każdego takiego
obiegu podaje też jego najwyższą wodę, jego wodę teraz i nadwyżkę, czyli o ile cieplejsza od niej
jest woda kotła (ustawiasz ją, od 0 do 20 K). Każdy inny obieg z własną wodą podaje tak samo, tylko
bez jego wody teraz, a nadwyżkę tylko tam, gdzie obieg ma mieszacz.

Narzędzie Boiler settings podaje też wartości budynku, na przykład straty ciepła. Pierwszą,
przybliżoną wartość oznacza jako wczesną i nieużywaną. Podaje też wartości, które wtyczka czyta albo
wylicza, z tym, skąd pochodzą. Są to na przykład progi VT, stan odcięcia zewnętrznego teraz i
temperatura zewnętrzna, którą czyta, przytrzymanie „wyłącz” z VT albo liczba godzin średniej
zewnętrznej, odczytana z pokoi całego domu.

Nazwy narzędzi są po angielsku w każdym języku. Odpowiedzi są w twoim języku i twojej jednostce (°C
albo °F) tam, gdzie wtyczka ma słowa; każda wartość ma też swój kod.

**Narzędzia tylko czytają.** Żadne nie zmienia kotła, sterowania, ustawień ani ciepłej wody. Nawet
gdy poprosisz asystenta „podkręć ogrzewanie”, te narzędzia tego nie zrobią.

**Jak je włączyć.** Narzędzia idą za ekranem **Udostępnij** Home Assistanta (Ustawienia → Asystenci
głosowi → **Udostępnij**; po angielsku **Expose**). Są dostępne, dopóki choć jedna encja wtyczki
jest tam udostępniona — na przykład **Stan sterowania** albo **Diagnoza**.

Narzędzie **Rooms and the boiler** podaje tylko pokoje, których termostat VT jest udostępniony;
dowody w pozostałych narzędziach też nazywają tylko te pokoje. Narzędzia **Boiler alarms**,
**Boiler journal** i **Boiler settings** nazywają encję tylko wtedy, gdy jest udostępniona; inaczej mówią, że encja jest
wskazana, ale nie która. Temat główny i węzeł MQTT nie są nigdy podawane: dziennik mówi tylko, że
się zmieniły, ustawienia tylko, czy są ustawione.

Uwaga: Home Assistant sam udostępnia część nowych encji, gdy włączone jest **Udostępniaj nowe
encje** (**Expose new entities**), co jest jego ustawieniem domyślnym. Wtedy część czujników
temperatury wtyczki jest udostępniona i narzędzia działają. Aby je wyłączyć, cofnij udostępnienie
wszystkich encji wtyczki.

**Prywatność.** To, co odpowie narzędzie, trafia do dostawcy AI wybranego przez ciebie dla
asystenta lub aplikacji MCP — do usługi w chmurze, chyba że uruchamiasz model sam. Są tam fakty
o twoim domu: kiedy jest ogrzewany, temperatury, nazwy pokoi. Udostępnij encje wtyczki tylko
wtedy, gdy się na to zgadzasz.

**Własny asystent VT.** Własny asystent AI Versatile Thermostat przyjmuje stałą listę nazw
narzędzi VT, więc na razie nie używa narzędzi wtyczki.

### 4.16 Dlaczego nie ma ciepła: dla automatyzacji i innych wtyczek

O tym, dlaczego ciepło nie przychodzi, mówią trzy czujniki binarne. Każdy podaje powód jako stały kod
w atrybucie. Może je czytać każdy: automatyzacja, pulpit, inna wtyczka, program spoza Home Assistanta.
Żaden nie jest zrobiony dla jednej wtyczki. Są wszędzie tam, gdzie sterowanie jest ustawione, przy
każdej wersji Versatile Thermostat.

| Czujnik | Włączony | Wyłączony | Kod jest w |
|---|---|---|---|
| **Grzanie wstrzymane** | wtyczka sama wstrzymuje ciepło: gdyby VT teraz zawołał, nie przyszłoby | wtyczka niczego nie wstrzymuje; samo to nie obiecuje jeszcze ciepła | `reason`, gdy włączony |
| **Wezwanie do grzania** | wtyczka wzywa kocioł do grzania | nie wzywa go | `call_reason`, gdy nie jest włączony |
| **Nie daje ciepła** | pokój woła o ciepło, a kocioł go nie daje | ciepło przychodzi, żaden pokój nie woła albo trwa rozruch: opóźnienie włączenia VT lub otwieranie się zaworu | `reason`, gdy włączony |

**Który czytać:**

- Czy wtyczka wstrzymuje ciepło i dlaczego: **Grzanie wstrzymane**. Nie pyta ono, czy ktoś woła.
- Czy wołanie o ciepło coś teraz da: atrybut `may_start` czujnika **Grzanie wstrzymane**. Tylko `true`
  znaczy „tak”.
- Czy pokoje blisko zamarzania zdejmują teraz limity: atrybut `limits_lifted_by` czujnika **Grzanie
  wstrzymane**, lista encji klimatu, pusta, gdy żaden nie zdejmuje
  ([4.3](#blisko-zamarzania-kiedy-limity-nie-obowiązują)).
- Dlaczego kocioł nie grzeje: **Wezwanie do grzania**.
- Kiedy coś wstrzymać, bo pokoje nie dostają ciepła, na przykład regulator, który się uczy: **Nie daje
  ciepła**.

**Kody:**

| Kod | Co znaczy | Grzanie wstrzymane | Wezwanie do grzania | Nie daje ciepła |
|---|---|---|---|---|
| `least_pause` | najkrótsza przerwa po grzaniu jeszcze trwa | tak | tak | tak |
| `valves_not_known` | nie da się odczytać zaworu: grzanie jest zablokowane | tak | tak | tak |
| `valves_too_closed` | za mało otwartych zaworów | tak | tak | tak |
| `small_rooms_wait` | pokój za mały na samodzielne grzanie czeka na inne | tak | tak | tak |
| `valves_opening` | zawór jeszcze się otwiera, ciepło zaraz przyjdzie | – | tak | – |
| `outdoor_cutoff` | na zewnątrz jest cieplej niż próg odcięcia | tak | tak | tak |
| `only_held_valves` | wołałyby już tylko zawory trzymane otwarte dla pompy | tak | tak | – |
| `no_demand` | nic nie woła | – | tak | – |
| `below_threshold` | pokoje wołają, kocioł centralny VT nie | – | tak | – |
| `vt_not_calling` | to samo, tak nazywa to **Nie daje ciepła** | – | – | tak |
| `activation_delay` | VT czeka swoje opóźnienie włączenia | – | tak | – |
| `hot_water` | kocioł grzeje ciepłą wodę | – | – | tak |
| `boiler_fault` | kocioł zgłasza usterkę | – | tak | tak |
| `boiler_pause` | kocioł sam robi przerwę, a jego pompa stoi | – | – | tak |
| `handed_back` | wtyczka nie może ręczyć za ciepło: na przykład kocioł jest oddany albo sterowanie zablokowane | – | – | tak |
| `not_controlling` | wtyczka nie steruje teraz kotłem | – | tak | – |
| `waiting_data` | wtyczka jeszcze nie wie | – | tak | – |

**Zasady dla każdego, kto je czyta:**

- **Najpierw patrz na stan, potem na kod.** Włączony to włączony, bez względu na kod.
- **„Niedostępny” i „nieznany” znaczą „nie wiadomo”, nigdy „wyłączony”.** Co pokazuje każdy z czujników,
  gdy wtyczka nie steruje kotłem albo nie wie, mówi tabela poniżej.
- **Kody są takie same w każdym języku i nie zmieniają się** z wersji na wersję. Użytkownikowi Home
  Assistant pokazuje tekst w jego języku. Nowy rodzaj wstrzymania może dodać kod: nieznany traktuj jak
  „nie ma ciepła z innego powodu”.
- **Jeden kod naraz.** Gdy jednocześnie działa kilka wstrzymań, **Grzanie wstrzymane** podaje pierwsze
  z nich w kolejności z tabeli.
- **Najkrótsza przerwa kończy się na czujniku wcześniej:** jej kod znika z **Grzanie wstrzymane** na
  jedno opóźnienie włączenia VT przed jej końcem, żeby czekanie VT i przerwa skończyły się razem. Gdy
  opóźnienie jest tak długie jak przerwa, kod nie pojawia się wcale. Ciepło czeka do końca: do tej
  chwili atrybut `may_start` jest `false`.
- **Pozwól użytkownikowi wskazać encję:** jej identyfikator można zmienić. Unikalnego identyfikatora
  zmienić się nie da: to identyfikator wpisu konfiguracji z końcówką `_heating_held`,
  `_boiler_called` albo `_no_heat`, z integracji `vtherm_smart_boiler`.
- Niczego nie trzeba rejestrować, a wtyczka nie wie, kto czyta.

**Gdy wtyczka nie steruje kotłem albo nie wie:**

| Kiedy | Grzanie wstrzymane | Wezwanie do grzania | Nie daje ciepła |
|---|---|---|---|
| sterowanie jest wyłączone | wyłączony, `may_start` puste | nieznany, `not_controlling` | niedostępny |
| kocioł jest oddany albo sterowanie zablokowane | wyłączony, `may_start` puste | nieznany, `not_controlling` | włączony z `handed_back`; wyłączony, gdy żaden pokój nie woła |
| kocioł zgłasza usterkę | wyłączony, `may_start` to `false` | wyłączony, `boiler_fault` | włączony z `boiler_fault`; wyłączony, gdy żaden pokój nie woła |
| sterowanie zawodzi przez własny błąd, a kocioł jest oddany | niedostępny, dopóki zawodzi | nieznany, `not_controlling` | włączony z `handed_back` |
| wtyczka czeka na dane kotła | niedostępny | nieznany, `waiting_data` | ostatnia wartość |
| żaden pokój nie odpowiada albo decyzja VT nie jest znana | jak zwykle | nieznany, `waiting_data` | włączony z `handed_back` |
| po restarcie, gdy wtyczka trzyma się swojego ostatniego polecenia | jak zwykle | włączony, jeśli było to polecenie grzania, inaczej nieznany z `waiting_data` | niedostępny do końca startu Home Assistanta |
| Home Assistant startuje, a takiego polecenia nie ma | wyłączony, `may_start` puste | nieznany, `not_controlling` | niedostępny |

Sam Versatile Thermostat słyszy tylko „bez ciepła”, bez powodu: w jego interfejsie dla wtyczek nie ma
na niego miejsca ([Co jest mówione VT](#co-jest-mówione-vt)).

**Przykład.** Powiedz mi, gdy pokój, który woła, od godziny nie ma ciepła, a powodem jest w tej chwili
wstrzymanie przez wtyczkę. W miejsce `binary_sensor.boiler_gives_no_heat` wpisz swoją encję:

```yaml
automation:
  - alias: "Od godziny nie ma ciepła i wstrzymuje je Smart Boiler"
    triggers:
      - trigger: state
        entity_id: binary_sensor.boiler_gives_no_heat
        to: "on"
        for: "01:00:00"
    conditions:
      - condition: template
        value_template: >-
          {{ state_attr('binary_sensor.boiler_gives_no_heat', 'reason') in
             ['valves_too_closed', 'small_rooms_wait', 'valves_not_known', 'outdoor_cutoff'] }}
    actions:
      - action: persistent_notification.create
        data:
          title: "Nie ma ciepła"
          message: >-
            {{ state_attr_translated('binary_sensor.boiler_gives_no_heat', 'reason') }}
```

<a id="connecting-the-boiler"></a>

## 5. Podłączenie kotła

Wtyczka czyta kocioł przez encje, które wybierasz w jej formularzach. Do sterowania potrzebuje
też sposobu **zapisu** do kotła — „ścieżki zapisu” — oraz sposobu oddania kotła jego własnemu
sterowaniu — **oddania sterowania**.

Szczegóły: [`docs/pl/specification/scope.md`, §5](../specification/scope.md#5-sprzęt-obiegi-i-algorytmy-stref) i
[Gateway topology](../specification/scope.md#topologia-bramki). Każde połączenie, pole po polu:
[Połączenia kotła](../specification/device-connections.md).

Pierwszy ekran pyta, **jak kocioł jest podłączony**. Odpowiedź decyduje, co wtyczka może
zapisywać, jak oddaje kocioł i co proponuje urządzenie sterujące:

| Połączenie | Co zapisuje wtyczka | „Wyłącz grzanie” | Oddanie sterowania | Gdy Home Assistant stanie |
|---|---|---|---|---|
| OpenTherm Gateway (integracja) | nastawę sterującą, powtarzaną co 30 s | wyłączone zezwolenie na grzanie w bramce | bezpieczne oddanie sterowania | bramka porzuca nastawę w ciągu minuty: termostat na bramce przejmuje kocioł; bez termostatu grzanie staje |
| Firmware OTGW przez MQTT | to samo, jako polecenia MQTT firmware'u | jak wyżej | jak wyżej | jak wyżej |
| ESPHome OpenTherm | liczbę nastawy i przełącznik grzania, oba trzymane przez ESP | wyłączony przełącznik grzania | wartość, którą podajesz (proponowane) | ESP trzyma ostatnią nastawę i grzanie do restartu, potem bierze swoje wartości startowe ([5.7](#57-esphome-opentherm)) |
| EMS-ESP | swoją nastawę zasilania, która wygasa, powtarzaną co 30 s | nastawa 0 ([5.8](#58-ems-esp)) | limit czasu urządzenia, 1 minuta (proponowane) | nastawa wygasa w ciągu około minuty: kocioł wraca do własnego ustawienia |
| Przekaźnik (kocioł wł./wył.) | przekaźnik | przekaźnik wyłączony | jego stan spoczynkowy | przekaźnik zostaje, jak był |
| Inna encja do zapisu, np. moduł Wi-Fi kotła lub integracja producenta (zaawansowane) | to, co wybierasz, z podanym typem zapisu | przełącznik grzania | twój wybór | zależy od urządzenia |
| Inna integracja, tylko odczyt | nic | — | — | — |

DIYLess z ESPHome: wybierz ESPHome OpenTherm.

Moduł Wi-Fi kotła i integracja producenta nie mają już osobnego wyboru: wybierz „Inną encję do
zapisu”. Instalacja, która wcześniej wybrała „Moduł Wi-Fi kotła lub integracja producenta”, działa
dalej jak dotąd i nie trzeba nic robić. Pierwszy ekran pokazuje ją jako „Inną encję do zapisu”;
zapisana z tym wyborem, zachowuje swój wcześniejszy.

Sterowanie ustawione dla
innego połączenia jest zablokowane („Ustawione sterowanie nie pasuje do połączenia kotła”).
ESPHome i EMS-ESP to sterowniki po stronie Home Assistant: ich topologia to „wirtualna”. Moduły
Wi-Fi i integracje producentów zwykle zapisują do pamięci kotła albo przez chmurę, więc
sterowanie jest proponowane tylko z typem zapisu, który jest znany i nie jest trwały.

**Sterowanie nigdy nie zapisuje przez usługę w chmurze.** Bez internetu wtyczka nie mogłaby oddać
kotła, a usługi w chmurze ograniczają liczbę wywołań. Encja, której integracja podaje, że działa
przez chmurę, jest odrzucana jako cel zapisu i blokuje sterowanie; nadal można ją monitorować.
Samo Wi-Fi nie przeszkadza: urządzenie, do którego Home Assistant łączy się lokalnie, nie jest
chmurą. Pomocnika albo mostu MQTT przed chmurą wtyczka nie zobaczy, więc nie używaj ich do
sterowania.

### 5.1 Ścieżki zapisu

Wyznacza ją połączenie kotła; instalacja skonfigurowana przed pytaniem o połączenie nadal
wybiera ją w pozycji **Urządzenie sterujące** („Ścieżka zapisu”). Samo monitorowanie to tryb sterowania.

- **Encja do zapisu** — interfejs kotła, który udostępnia encje z możliwością zapisu, na
  przykład EMS-ESP albo sterownik OpenTherm na ESPHome. Wtyczka zapisuje nastawę zasilania, a
  grzanie włącza i wyłącza przełącznikiem.
- **OpenTherm Gateway (OTGW)**, przez integrację Home Assistant `opentherm_gw`. Wtyczka zapisuje
  nastawę sterującą i włącza oraz wyłącza grzanie przez bramkę.
- **Firmware OTGW przez MQTT** (Message Queuing Telemetry Transport) — to samo, wysyłane jako
  polecenia MQTT firmware'u.
- **Przekaźnik (kocioł wł./wył.)** — dla kotła, który ma tylko zaciski termostatu pokojowego.
  Tylko włączanie i wyłączanie grzania.

Przełącznik włączania i wyłączania grzania jest w tej wersji **wymagany** do sterowania
temperaturą wody, poza EMS-ESP, gdzie grzanie wyłącza jego własna nastawa 0
([5.8](#58-ems-esp)). Bez niego sterowanie pozostaje zablokowane, a monitor działa.

#### Encja do zapisu

Wybierasz encję nastawy i przełącznik grzania oraz podajesz, jak każda z nich trzyma swoją
wartość („Typ zapisu”):

| Typ zapisu | Znaczenie | Co robi wtyczka |
|---|---|---|
| Wygasający | urządzenie porzuca wartość, jeśli nie jest powtarzana | powtarza ją co 30 sekund |
| Trzymany przez urządzenie | urządzenie zachowuje ostatnią wartość | wysyła ją przy zmianie i co 5 minut |
| Trwały | wartość jest zapisywana w pamięci kotła | bez zapisu: sterowanie pozostaje wyłączone |
| Nieznany (domyślnie) | — | bez zapisu: sterowanie pozostaje wyłączone |

Wybierasz też **sposób oddania sterowania**:

- **Zapis wartości** — nastawa zapisywana przy oddaniu sterowania. Podajesz, co ona robi:
  „Wraca jego własne sterowanie” albo „Grzanie ustaje” (**Co robi wartość oddania**). Ta sama
  liczba znaczy co innego na różnych urządzeniach, więc nie ma wartości domyślnej.
- **Limit czasu urządzenia** — urządzenie wraca do własnego sterowania, gdy wtyczka przestaje
  zapisywać. Wpisujesz limit czasu urządzenia (domyślnie 1 minuta, od 1 do 60).
- **Wyłączenie przełącznika** — przełącznik „sterowania zewnętrznego”, który oddaje sterowanie
  urządzeniu (**Przełącznik sterowania zewnętrznego**). Jest włączony, gdy steruje wtyczka, i
  wyłączony przy oddaniu. Jego **Typ zapisu przełącznika sterowania zewnętrznego** podajesz jak
  wyżej: wygasający jest włączany ponownie co 30 sekund, trzymany przy przejęciu i co 5 minut;
  trwały albo nieznany (domyślnie) jest odrzucany.

Formularz pokazuje pola danego sposobu dopiero po jego wybraniu, a typ zapisu przełącznika grzania
(**Typ zapisu przełącznika grzania**) dopiero po wybraniu przełącznika; typu zapisu, który ustala
połączenie (ESPHome, nastawa EMS-ESP), nie pyta: wtyczka używa typu urządzenia, cokolwiek zapisano
wcześniej. Każda inna wartość, której pole zniknęło, zostaje taka, jak była.

#### OpenTherm Gateway

Wtyczka wysyła nastawę sterującą i powtarza ją co 30 sekund, bo inaczej bramka ją porzuca.
„Wyłącz grzanie” to wyłączone zezwolenie na grzanie w bramce, trzymane i wysyłane ponownie przy
każdym powtórzeniu. Wtyczka nigdy nie zmienia trybu bramki.

### 5.2 Co oznacza oddanie sterowania

Przy każdym wyjściu — wyłączeniu sterowania, alarmie ustawionym na oddanie kotła, zatrzymaniu
Home Assistant, utracie łączności z kotłem, błędzie — wtyczka oddaje kocioł (zobacz
[Bezpieczeństwo i oddanie sterowania](#6-bezpieczeństwo-i-oddanie-sterowania)). Co dzieje się
potem, zależy od twojej instalacji.

Jedno wyjście niczego nie oddaje: zapis ustawień, gdy sterowanie grzeje przez nastawę, która sama
wygasa w ciągu minuty — bramka OpenTherm, EMS-ESP albo wybrana encja zadeklarowana jako wygasająca
po minucie — a zapisane ustawienia zostawiają sterowanie włączone, na tej samej ścieżce zapisu i
tym samym połączeniu. Nowe uruchomienie przejmuje sterowanie w czasie wygasania. Jeśli nie wróci
na czas, własne sterowanie kotła wraca w czasie wygasania; przy samodzielnej bramce grzanie się
zatrzymuje. Naprawy pokazują wtedy, że oddanie sterowania jest zaległe. Wybrana encja liczy się
tylko wtedy, gdy jej nastawa jest zadeklarowana jako wygasająca, limit czasu jako oddanie, limit czasu urządzenia zapisany jako 1 minuta, a przełącznik
grzania nie jest wskazany albo jest zadeklarowany jako wygasający. Sterowanie musi też grzać, z
ostatnią nastawą świeżą i odczytaną tak, jak zapisano. W przeciwnym razie zapis oddaje kocioł.
Każdy inny zapis oddaje sterowanie tak, jak tu opisano.

| Instalacja | Po oddaniu sterowania |
|---|---|
| Bramka z termostatem OpenTherm | przejmuje termostat; grzanie trwa dalej |
| Bramka bez termostatu (samodzielna) | grzanie **ustaje**, dopóki sterowanie nie wróci albo ty nie zadziałasz |
| Encja do zapisu, wartość „Wraca jego własne sterowanie” | grzeje własne sterowanie kotła |
| Encja do zapisu, wartość „Grzanie ustaje” | grzanie **ustaje**, dopóki sterowanie nie wróci |
| Przekaźnik, „Przekaźnik po oddaniu sterowania” = wyłączony (domyślnie) | brak ciepła, chyba że woła termostat podłączony do kotła |
| Przekaźnik, „Przekaźnik po oddaniu sterowania” = włączony | kocioł grzeje według własnego pokrętła albo termostatu |

Po oddaniu sterowania albo gdy Home Assistant nie działa, obowiązuje maksymalna temperatura wody
ustawiona w kotle (albo w termostacie ściennym), a nie we wtyczce: na nim opiera się wtedy
niezmieszany obieg podłogowy.

**Bramka samodzielna może trzymać „grzanie wyłączone”.** Każde oddanie sterowania na bramce wysyła
najniższą wodę, potem „grzanie włączone” (`CH=1`; przez MQTT firmware OTGW `chenable` 1), potem
kasuje nadpisanie (`CS=0`). Wtyczka nie zostawia więc przy oddaniu żadnego „grzania wyłączonego”.
Bramka trzyma za to „grzanie wyłączone” (`CH=0`), które zostawił jakiś inny sterownik. Trzyma je
także po wygaśnięciu nadpisania, dopóki coś nie wyśle „grzanie włączone” albo bramka nie uruchomi
się ponownie. Sterownik, który przyjdzie po nim i wyśle tylko nastawę, nie dostanie wtedy ciepła:
musi najpierw wysłać „grzanie włączone” albo trzeba ponownie uruchomić bramkę. **Włączenie grzania
odebrane przez kocioł** (w **Ogrzewanie**, jeśli ją wskażesz) pokazuje, co ma kocioł.

**Sterowanie** pokazuje, co oddanie sterowania robi w twojej instalacji („Po
oddaniu sterowania”).

### 5.3 Sposób podłączenia bramki

Podajesz, jak bramka jest podłączona („Podłączenie bramki”, w **Interfejs kotła**); Home
Assistant nie potrafi tego odczytać. Pokazane są tylko podłączenia pasujące do ścieżki zapisu;
ESPHome i EMS-ESP są wirtualne bez pytania.

Obieg mieszany przez kocioł jest przy bramce odrzucany i nie robi się tam próby cieplejszej wody
([4.10](#obieg-mieszany-przez-kocioł), [6.2](#62-zmiany-z-zewnątrz)).

| Podłączenie bramki | Co wtyczka może robić |
|---|---|
| Bramka z termostatem | sterować; oddanie sterowania zwraca kocioł termostatowi |
| Bramka bez termostatu (samodzielna) | sterować; oddanie sterowania zatrzymuje grzanie |
| Wirtualnie: sterownik po stronie Home Assistant | sterować przez encje tego sterownika |

Obok podłączenia ten sam formularz pyta, **co jest podłączone do zacisków termostatu bramki**,
tylko gdy jest na nich termostat; bramka samodzielna nie wymaga odpowiedzi — na jej zaciskach nic
nie ma:

| Odpowiedź | Sterowanie |
|---|---|
| Termostat OpenTherm | dozwolone |
| Styk wł./wył. (dwa przewody) | **zablokowane**: tylko monitorowanie |
| Nie wiem | **zablokowane**, dopóki nie sprawdzisz |

**Główny temat** i **węzeł** firmware OTGW są na stronie WWW samej bramki, w jej ustawieniach
MQTT: główny temat to domyślnie `OTGW`, węzeł `otgw-` i identyfikator układu (np.
`otgw-AABBCCDDEEFF`). Każda encja MQTT bramki pokazuje oba w swoim temacie, np.
`OTGW/value/otgw-AABBCCDDEEFF/Tboiler`. Jako **wskaźnik restartu** najlepiej wybrać jej licznik
restartów (`…/otgw-firmware/reboot_count`), który rośnie przy każdym restarcie bramki. Przy
integracji OpenTherm Gateway w Home Assistancie takiego czujnika nie ma: zostaw pole puste.
Formularz mówi, jakie czujniki przyjmuje ([12.3](#123-interfejs-kotła)).

Dlaczego styk wł./wył. blokuje sterowanie: bramka trzyma „grzanie wyłączone” (`CH=0`), które
zostawił inny sterownik, nawet po końcu nadpisania. Termostat wł./wył. na bramce nie mógłby
wtedy ogrzać domu. Termostatu OpenTherm to nie dotyczy.

Co warto wiedzieć przy bramce:

- **Samodzielna:** jeśli Home Assistant stoi dłużej niż około minuty, nastawa wygasa i kocioł
  przestaje grzać. Po oddaniu sterowania przy bramce samodzielnej ochrona przed mrozem zależy od
  własnej ochrony kotła, jeśli ją ma. Wtyczka nie zostawia „grzania wyłączonego”; bramka trzyma
  tylko to, które zostawił inny sterownik ([5.2](#52-co-oznacza-oddanie-sterowania)).
- **Z termostatem:** gdy steruje wtyczka, ustawienie grzania termostatu ściennego i jego
  wyłącznik nic nie robią (jego ustawienia ciepłej wody dalej działają). Po oddaniu sterowania
  grzeje według własnego ustawienia i programu. Wtyczka ostrzega, gdy nastawa termostatu ściennego jest nieznana albo niższa niż 18 °C,
  najniższa temperatura, jaką WHO zaleca w domu w sezonie grzewczym (jeśli wskażesz ten sygnał).
- Strefa VT zbudowana na własnej encji termostatu bramki jest odrzucana.

### 5.4 Przekaźnik (kocioł wł./wył.)

Przekaźnik to przełącznik albo encja termostatu kotła przełączana między grzaniem a wyłączeniem.
`input_boolean` (pomocnik Home Assistant) jest odrzucany, bo niczego nie potwierdza. Wtyczka
tylko włącza i wyłącza grzanie; nie ustawia temperatury wody. Przy przekaźniku nie ma więc obiegu
mieszanego przez kocioł ani próby cieplejszej wody ([4.10](#obieg-mieszany-przez-kocioł)).

Wtyczka nie potrafi odczytać własnych ustawień przekaźnika, więc formularz pyta o:

- potwierdzenie „to osobny styk przekaźnika, a nie ustawienie zapisywane w pamięci kotła” —
  bez niego sterowanie nie ruszy;
- jego stan po zaniku zasilania (**Stan po zaniku zasilania**), jego własny wyłącznik czasowy i to,
  czy zgłasza swój rzeczywisty stan (każde domyślnie „Nie wiem”, traktowane ostrożnie):
  - **zgłasza swój rzeczywisty stan** — tak: wtyczka zapisuje tylko przy różnicy i sprawdza
    przekaźnik; nie albo „Nie wiem”: powtarza polecenie bez potwierdzenia;
  - **stan po zaniku zasilania** — wyłączony: kocioł czeka na Home Assistant; włączony, ostatni
    stan albo „Nie wiem”: po zaniku zasilania kocioł może grzać bez sterowania, dopóki Home
    Assistant nie wróci;
  - **własny wyłącznik czasowy** — brak, długość (**Długość wyłącznika czasowego (min)**, od 10 do
    120 minut; „wł.” jest powtarzane w połowie tego czasu) albo „Nie wiem”. Czy przekaźnik Shelly
    liczy swój auto-off od nowa po powtórzonym „wł.”, nie jest udokumentowane;
- odstęp powtórzeń (od 10 do 300 sekund, domyślnie 300) — pytany tylko tam, gdzie coś jest
  powtarzane: przekaźnik nie podaje swojego stanu albo może mieć własny wyłącznik czasowy;
  długość zadeklarowanego wyłącznika pytana jest razem z nim, a „kocioł grzeje powyżej” przy
  wskazanej mocy kotła (poziom zaawansowany);
- „Przekaźnik po oddaniu sterowania”: wyłączony (domyślnie) albo włączony.

Gdy Home Assistant przestanie działać, przekaźnik zostaje, jak był; możesz go przełączyć ręcznie
w jego własnej aplikacji albo stronie. Przekaźnik z własnym wyłącznikiem czasowym sam wyłącza
grzanie. Przekaźnik w zasilaniu kotła odcina też wybieg pompy i własną ochronę kotła przed
mrozem, a zaciski termostatu pokojowego mogą mieć napięcie sieciowe.

Przekaźnik poza zasięgiem wywołuje alarm po 5 minutach. Wtedy nie ma oddania sterowania, bo nic
nie dotarłoby do przekaźnika; polecenie jest wysyłane ponownie, gdy wróci.

### 5.5 Opcja „Kocioł ma własny regulator pokojowy”

Zaznacz ją tylko wtedy, gdy kocioł ma własny regulator pokojowy, który sam prosi o ciepło, gdy
wtyczka go puści — na przykład panel pokojowy na magistrali kotła. Domyślnie jest wyłączona.

- Na encji do zapisu: gdy VT w ogóle nie odpowiada, kocioł jest oddawany temu regulatorowi i
  każde inne oddanie sterowania też trafia do niego.
- Na przekaźniku: liczy się tylko z „Przekaźnik po oddaniu sterowania” = włączony.
- Przy bramce nie jest oferowana: decyduje odpowiedź o zaciskach termostatu.

Bez tej opcji, gdy VT nie odpowiada, kocioł nie grzeje, a alarm i zgłoszenie w Naprawach mówią
dlaczego.

### 5.6 Nic nie trafia do trwałej pamięci kotła

Wtyczka zapisuje tylko wartości, które wygasają albo które urządzenie trzyma w pamięci
roboczej. Cel oznaczony jako trwały albo o nieznanym typie nigdy nie jest zapisywany: sterowanie
pozostaje wyłączone i mówi dlaczego. Parametry krzywej zapisane w kotle nigdy nie są
zapisywane. Wtyczka zostawia też zezwolenie na ciepłą wodę i zadaną ciepłej wody w kotle tak, jak
są: **Grzej wodę teraz** tylko prosi Twoją automatyzację ([4.8](#grzej-wodę-teraz)). Zmiana, którą
robisz z kafelka **Ciepła woda** na stronie Smart Boiler albo którą robi Twoja automatyzacja na
prośbę, jest Twoją własną akcją na Twojej własnej encji: bramka może trzymać zadaną ciepłej wody w
pamięci, która zużywa się od zapisów, więc niech takich zapisów będzie mało. Wtyczce zostaje jeden
zapis: przy pierwszym starcie po aktualizacji raz przywraca zadaną, którą zostawiło podniesioną jej
dawne wbudowane „grzej wodę teraz”.

### 5.7 ESPHome OpenTherm

ESP z komponentem OpenTherm ESPHome jest dla kotła sterownikiem nadrzędnym: cały czas wysyła
ostatnią nastawę i ostatnie „grzej / nie grzej”, które dostał. Gdy Home Assistant stanie, ESP
trzyma je do swojego restartu — domyślnie 15 minut po ostatnim połączeniu z Home Assistant (jego
`reboot_timeout` API) — a potem bierze wartości startowe z własnej konfiguracji. Dlatego
sterowanie przez ESPHome wymaga zaznaczenia **„W ESP: bezpieczne wartości startowe i krótki
reboot_timeout API”**; wtyczka nigdy nie zaznacza tego za Ciebie. Bez tego sterowanie nie rusza
(„Nie potwierdzono bezpiecznego startu ESP”).

Zaznaczenie potwierdza trzy ustawienia we własnej konfiguracji ESP (nazywa je
[dokumentacja OpenTherm ESPHome](https://esphome.io/components/opentherm/) dla twojej wersji):

- liczba nastawy i przełącznik grzania startują od wartości bezpiecznych bez nadzoru — grzanie
  wyłączone albo umiarkowana temperatura wody;
- żadne z nich nie przywraca po restarcie ostatniej wartości (`restore_value` wyłączone);
- `reboot_timeout` API wynosi kilka minut, więc ESP wraca do tych wartości wkrótce po zniknięciu
  Home Assistant.

We wtyczce: liczba nastawy to encja nastawy, przełącznik grzania to przełącznik grzania; oba
są trzymane przez urządzenie, tak jak trzyma je ESPHome — formularz nie pyta o ich typ zapisu —,
a oddanie sterowania to „Zapis wartości”, której wartość i skutek podajesz.

Przy grzaniu wyłączonym na starcie dom, w którym Home Assistant nie wraca po restarcie ESP, **nie
jest ogrzewany**, dopóki Home Assistant nie wróci. Przy umiarkowanym starcie — grzanie włączone i
umiarkowana temperatura wody, na przykład 45 °C — kocioł grzeje bez regulacji pokojowej, dopóki
Home Assistant nie wróci: pomieszczenia mogą się przegrzać, a podłogówka potrzebuje własnego
ogranicznika.

`force_update: true` ma znaczenie dla świeżości danych: Home Assistant zapisuje wartość czujnika
ESPHome tylko wtedy, gdy się zmienia, chyba że ESP wysyła ją z `force_update`. Bez tego wtyczka nie
odróżni wartości stałej od zamrożonej. Jeśli czujnik liczbowy przez pierwsze sześć godzin nie
powtórzył niezmienionej wartości, dostaje własne zgłoszenie „Czujnik ESPHome … nie powtarza
niezmienionych wartości”. Czujniki binarne (płomień) nie mogą powtarzać wartości; liczy się dla
nich dostępność.

Jako wskaźnik restartu wybierz czujnik czasu pracy, który dodajesz w YAML tego ESP: komponent
OpenTherm nie ma własnego. Formularz przyjmuje liczbę w sekundach albo w innej jednostce czasu, a
resztę odrzuca ([12.3](#123-interfejs-kotła)).

Drugi obieg grzewczy kotła jest tu też ustawiany, gdy kocioł mówi, że go ma: jego liczba
`t_set_ch2` i jego przełącznik `ch2_active` ([4.10](#obieg-mieszany-przez-kocioł)). Odczyt z ESP
powtarza własną wartość wtyczki, więc wtyczka nie robi tu próby cieplejszej wartości
([6.2](#62-zmiany-z-zewnątrz)).

### 5.8 EMS-ESP

Nastawa zasilania EMS-ESP (`selflowtemp`) wygasa w ciągu około minuty, a EMS-ESP jej nie powtarza,
więc wtyczka zapisuje ją co 30 sekund. Wybierz ją jako encję nastawy i jako jej odczyt zwrotny.
Jest wygasająca, jak nastawa EMS-ESP — formularz nie pyta o jej typ zapisu —, a proponowane
oddanie sterowania to „Limit czasu urządzenia” równy 1 minucie: wtyczka przestaje zapisywać, a
kocioł w ciągu około minuty wraca do własnego ustawienia. Zapis ustawień, przy którym
sterowanie trzyma kocioł, niczego tu nie oddaje: nowe uruchomienie zapisuje nastawę ponownie w ciągu tej minuty
([5.2](#52-co-oznacza-oddanie-sterowania)).

- **„Wyłącz grzanie” to nastawa 0** — sposób, który opisuje sama dokumentacja EMS-ESP („Force
  Heating Off”) — zapisywana co 30 sekund jak każda nastawa, i tylko przy nastawie pozostawionej
  jako „Wygasający”: wtedy zatrzymany Home Assistant zostawia kocioł jego własnemu sterowaniu
  w ciągu około minuty. Przełącznik grzania nie jest przy tym połączeniu potrzebny; nigdy nie
  używaj do tego „heating activated” z EMS-ESP — kocioł zapisuje je w swojej pamięci. Co robi
  pompa kotła przy nastawie 0, nie wiadomo.
- Jeśli kocioł od początku ignoruje 0, sterowanie staje i oddaje kocioł; **Sterowanie**
  podaje wtedy: Kocioł nie przyjął „wyłącz grzanie”: wyłącz i włącz sterowanie.
- Kocioł przyjmuje nastawę z magistrali tylko poniżej ustawienia na własnym panelu (dokumentacja
  EMS-ESP): przy tym ustawieniu poniżej najwyższej temperatury wody we wtyczce wyższe nastawy nie
  są przyjmowane, a wtyczka to zgłasza.
- **Sprawdź własny kocioł, zanim włączysz sterowanie.** Dokumenty EMS-ESP wymieniają Buderus
  GB172i z włączoną własną krzywą grzewczą, który nie pozwala wygasnąć ostatniej nastawie, a pewien
  użytkownik opisuje kocioł, który ignoruje „wyłącz”. Sprawdź, że nastawa 0 zatrzymuje grzanie i że
  wartość znika w ciągu kilku minut, gdy nic jej już nie powtarza. Formularz pokazuje to
  ostrzeżenie. Wtyczka nie ma jeszcze zabezpieczenia na ten przypadek.
- Zapisywana tu encja jest sama własnym raportem kotła, więc wtyczka może raz sprawdzić
  cieplejszą wartość, niż prosiła ([6.2](#62-zmiany-z-zewnątrz)).
- Drugi obieg grzewczy, przez moduł mieszający, działa tam, gdzie nie prowadzi go jednostka
  sterująca kotła ([4.10](#obieg-mieszany-przez-kocioł)). Nikt nie potwierdził tego jeszcze na
  prawdziwym module.
- Dla świeżości danych wtyczka słucha powtórzeń EMS-ESP w jego temacie bazowym MQTT (zobacz
  [Świeżość danych](#68-świeżość-danych)).
- Jako wskaźnik restartu wybierz „Uptime (sec)”, nie „Uptime”: drugi to tekst i formularz go
  odrzuca ([12.3](#123-interfejs-kotła)).

### 5.9 Dane kotła, o które bramka nie pyta

Niektóre własne liczniki kotła istnieją w kotle, ale mało która bramka o nie pyta: **nieudane
zapłony** (OpenTherm ID 113), **zaniki płomienia** (ID 114), **prąd płomienia** (ID 36) i **kod
diagnostyczny** kotła (ID 115). Niestabilny zapłon znacznie lepiej widać po liczniku nieudanych
zapłonów niż po krótkich paleniach ([12.6](#126-usterki-i-bezpieczeństwo)).

Możesz kazać bramce o nie pytać. **Wtyczka niczego tu nie wysyła.** Polecenia wpisujesz do bramki
samodzielnie i każde możesz cofnąć. Przeczytaj tę część do końca przed pierwszym poleceniem: jeden zły krok
może sprawić, że bramka przestanie pytać o inne dane, a część tego, co wpiszesz, zostaje w trwałej
pamięci bramki.

**Co dostajesz, według interfejsu.**

- **Firmware OTGW przez MQTT:** wszystkie cztery. Encja każdego pojawia się sama przy pierwszej
  poprawnej odpowiedzi.
- **Integracja OpenTherm Gateway w Home Assistancie:** tylko kod diagnostyczny (115); pozostałych
  nie pokazuje, niezależnie od tego, kto o nie pyta. Zobacz pod krokami.
- **Gdy encja ma już wartość:** nic nie wysyłaj.

**Kroki** dotyczą interfejsu WWW firmware OTGW. Rób je po jednym ID. Wysyłaj polecenia jedno po
drugim i czekaj na każdą odpowiedź.

1. **Zanim zaczniesz**, zapisz starty i godziny palnika i sprawdź, że starty rosną po paleniu. To
   encje bramki w Home Assistancie. Będą ci potrzebne do sprawdzenia dalszych kroków.
2. **Poproś o jedno ID.** Wyślij `AA=113` i poczekaj na odpowiedź (`AA: 113`). Odpowiedź `NS`
   znaczy, że lista bramki jest pełna i nic nie dodano. Usuń wpis, który dodano wcześniej, poleceniem
   `DA=` z jego ID i spróbuj znowu. Nigdy nie usuwaj ID od 116 do 123: z nich pochodzą starty i
   godziny palnika i pomp, a są na liście od fabryki.
3. **Sprawdź przy kolejnych paleniach**, że starty i godziny nadal rosną i że wartość dla tego ID
   przychodzi w ciągu kilku minut. Dopiero potem zrób następne ID tak samo.
4. **Jeśli starty przestaną rosnąć albo wartość nie przyjdzie, wyślij `DA=113`** (ID, które
   dodano) i poczekaj na odpowiedź. Kocioł, który nigdy nie odpowiada na jakieś ID, blokuje
   listę bramki: inne ID z listy, na przykład te, których potrzebują liczniki wtyczki, nie są
   wtedy pytane ponownie. Przyczyną może być to, że kocioł nie odpowiada, że nie zna tego ID
   (firmware OTGW wpisuje je do niewspieranych ID, np. `113R`) albo że termostat OpenTherm nie
   zostawia wolnego miejsca. Odpowiedź `NF` mówi wtedy tylko, że wpisu już nie było.
5. **Każde polecenie wysyłaj raz**, ręcznie, nigdy z automatyzacji ani jako polecenie startowe
   bramki: każdy raz dodaje wpis do trwałej pamięci bramki, a lista ma 32 miejsca. Żeby usunąć
   wpis dodany dwa razy, wysyłaj `DA=113`, aż odpowiedzią będzie `NF`. Bramka może przez jakiś
   czas powtarzać to ostatnie polecenie, więc poczekaj pół minuty. Potem wyślij `AA=113` raz.
6. **Wypełnij pola wtyczki dopiero wtedy, gdy zobaczysz licznik powyżej 0.** To **Nieudane starty
   palnika (licznik)** i **Za słaby sygnał płomienia (licznik)**
   ([12.6](#126-usterki-i-bezpieczeństwo)). Niektóre kotły odpowiadają 0 i nigdy nie liczą. Po
   wypełnieniu licznik zastępuje ostrzeżenie robione z krótkich paleń, więc licznik, który się
   nie rusza, je wycisza.

**Z integracją OpenTherm Gateway w Home Assistancie** nie ma takich kroków, jest tylko kod
diagnostyczny. Najpierw zapisz starty i godziny palnika. Potem uruchom raz z Narzędzi
deweloperskich akcję `opentherm_gw.send_transparent_command` („Send transparent command”), z
twoją bramką jako `gateway_id`, Command `AA` i Argument `115`. Akcja nie pokazuje odpowiedzi
bramki. W ciągu kilku minut czujnik integracji „Manufacturer-specific diagnostic code” powinien
mieć wartość, a starty i godziny muszą nadal rosnąć. Jeśli nie, uruchom tę samą akcję z Command
`DA` i Argument `115`. Nigdy nie uruchamiaj jej z automatyzacji.

**Ryzyko.** Prośba o ID zmienia własną listę pytań bramki, a bramka trzyma ją przez restart.
Przy dziesięciu ID na liście samodzielna bramka pyta o każde mniej więcej raz na minutę
(wyliczone, nie zmierzone). Nastawa sterująca nie jest przez to wypierana. Integracja Home
Assistanta nie dekoduje ID 113, 114 i 36, więc przy niej żadna encja nie pokaże ich odpowiedzi.

**Cofnięcie:** `DA=<ID>` dla każdego dodanego wpisu. Wtedy bramka pyta tak jak przed zmianą.

<a id="safety-and-hand-back"></a>

## 6. Bezpieczeństwo i oddanie sterowania

Ta część wyjaśnia, jak wtyczka oddaje kocioł, jak reaguje, gdy coś innego zmienia kocioł, i jak
sterowanie wraca po zatrzymaniu.

Szczegóły: [`docs/pl/specification/scope.md`, §5](../specification/scope.md#5-sprzęt-obiegi-i-algorytmy-stref)
(bezpieczne oddanie sterowania) i [§7](../specification/scope.md#7-funkcje-według-etapów) (podstawa
sterowania).

### 6.1 Bezpieczne oddanie sterowania

Wtyczka oddaje kocioł przy **każdym wyjściu**, na przykład gdy:

- wyłączasz sterowanie albo usuwasz lub przeładowujesz integrację;
- zadziała alarm ustawiony na oddanie kotła;
- Home Assistant się zatrzymuje;
- łączność z kotłem jest utracona przez 5 minut;
- własny monitor wtyczki zawodzi przez 5 minut;
- wystąpi błąd wewnętrzny;
- wtyczka ustępuje innemu sterownikowi.

Jeden zapis jest wyjątkiem: zapis ustawień, gdy sterowanie grzeje przez nastawę, która sama
wygasa w ciągu minuty (bramka OpenTherm, EMS-ESP albo wybrana encja zadeklarowana jako wygasająca
po minucie), a zapisane ustawienia zostawiają sterowanie włączone, na tej samej ścieżce zapisu i
tym samym połączeniu. Nic nie jest oddawane; nowe uruchomienie przejmuje sterowanie w czasie
wygasania ([5.2](#52-co-oznacza-oddanie-sterowania)). Usunięcie lub wyłączenie integracji,
przeładowanie ze strony integracji w Home Assistancie i restart samego Home Assistanta nadal
oddają sterowanie.

Oddanie sterowania ma trzy części, wysyłane od razu jedna po drugiej, każda próbowana
niezależnie od pozostałych:

1. woda ustawiona na najniższą temperaturę wody;
2. grzanie włączone tam, gdzie przejmuje termostat albo własne sterowanie kotła;
3. zwolnienie: na bramce kasowane jest nadpisanie; na encji — wartość oddania, wyłączenie
   przełącznika sterowania zewnętrznego albo limit czasu urządzenia.

Przekaźnik zamiast tego przechodzi w swój stan „Przekaźnik po oddaniu sterowania”.

Obieg za zaworem mieszającym prowadzonym przez wtyczkę też jest oddawany, przy zatrzymaniu Home
Assistanta jako pierwszy: regulator dostaje z powrotem temperaturę zadaną, którą miał, zanim
przejęło go sterowanie, nigdy powyżej najwyższej temperatury wody obiegu; zawór prowadzony
położeniem zostaje zamknięty — podłoga bez ciepła zamiast za gorącej
([4.10](#obieg-za-zaworem-mieszającym)). Nieudany zapis jest tam ponawiany w następnym kroku —
poza zaworem, którym wtyczka już nie steruje: o nim mówi jedno zgłoszenie w Naprawach,
a zapis nie jest ponawiany.

Zawór pokoju trzymany otwarty dla pompy kotła jest zamykany przy oddaniu kotła, przy każdym zapisie
ustawień i przeładowaniu oraz gdy Home Assistant się zatrzymuje. Wtyczka czeka na jego zamknięcie do
5 sekund. Gdy do tego czasu odczyt nie mówi, że zawór jest zamknięty, wtyczka sprawdza go znów przy
następnym starcie i go zamyka ([4.3](#trzymaj-ostatnie-zawory-otwarte-do-zatrzymania-pompy)).

Oddanie sterowania jest **ponawiane co minutę, aż zostanie potwierdzone**, a wtyczka pamięta o
nim po ponownym uruchomieniu. Dopóki jest zaległe, mówi o tym zgłoszenie w Naprawach. Jeśli
ręcznie przywrócisz kotłu własne sterowanie, możesz to potwierdzić w tym zgłoszeniu, a wtyczka
przestanie ponawiać.

Stała inna wartość w odczycie zwrotnym nastawy po oddaniu liczy się jako wartość innego
sterownika („Po oddaniu kotłem steruje inny sterownik”) dopiero wtedy, gdy wartość oddania
dotarła do nastawy. Jeśli od tego czasu urządzenie się zrestartowało albo jego encje były
niedostępne, ta wartość jest jego własną wartością startową: oddanie zostaje zaległe, pokazane
jako nieudane, i jest wysyłane ponownie.
Gdy wartość oddania mówi „Wraca jego własne sterowanie”, inna wartość po oddaniu jest tym, o co
prosisz: własnym sterowaniem urządzenia. Potwierdza oddanie, bez ostrzeżenia — ale tylko
wartość odległa od najniższej temperatury wody i od ostatniej wartości wtyczki.

Co kocioł robi po oddaniu sterowania, zależy od twojej instalacji: zobacz
[Co oznacza oddanie sterowania](#52-co-oznacza-oddanie-sterowania).

### 6.2 Zmiany z zewnątrz

Każdy zapis jest odczytywany z powrotem — z encji wskazanych w sekcji **Ogrzewanie** jako
**Nastawa c.o. odebrana przez kocioł** i, jeśli jest wskazane, **Włączenie grzania odebrane przez
kocioł**.
Wtyczka pokazuje wartość potwierdzoną przez kocioł albo
„nieznana” — nigdy wartość, o którą prosiła. Gdy odczyt zwrotny pokazuje coś, czego wtyczka nie
zapisała, przypisuje to do jednego z czterech rodzajów:

- **Utracone polecenie** — kocioł wrócił do wartości sprzed, po przerwie w działaniu albo
  ponownym uruchomieniu. Wtyczka wysyła polecenie jeszcze raz. Po 3 takich w ciągu 24 godzin —
  alarm informacyjny.
- **Ignorowane od początku** — kocioł nie przyjmuje wartości w pierwszych 3 próbach sesji.
  Wtyczka przestaje wysyłać tę wartość do końca sesji i informuje cię (zobacz niżej). Jeden
  przypadek jest inny: po wycofaniu się, gdy sterowanie przywrócono przyciskiem (albo wyłączeniem
  i włączeniem), a inny sterownik nadal trzyma swoją wartość, sterowanie znów się wycofa (zobacz niżej).
- **Przycięte** — zawsze ta sama niższa wartość, cokolwiek zostanie wysłane. Wtyczka przyjmuje
  ją jako własny limit kotła; tylko informacja.
- **Inny sterownik** — stała wartość, której wtyczka nie zapisała. Wtyczka raz zapisuje swoją
  wartość z powrotem; druga zmiana w ciągu 24 godzin sprawia, że ustępuje. Gdy wartość jest
  cieplejsza, niż wtyczka prosiła, najpierw przychodzi próba (niżej).

**Odczytane 0.** Nastawa odczytana jako 0 nie jest oceniana, dopóki nie potrwa 2 minut, czyli
tyle, ile ma zapis na to, by się pokazać. Do tego czasu nie zużywa ani jednego ponownego zapisu
na dobę, ani liczby oddań, a ponowny zapis czekający na odczyt czeka dalej. Wtyczka mimo to
odpowiada. W drugim kroku wysyła nastawę i włączenie grzania jeszcze raz, bo zrestartowana bramka
też pokazuje 0. 0, które trwa 2 minuty, i czwarte osobne 0 w ciągu godziny są oceniane jak wyżej.
Bez tego drugiego automatyzacja zapisująca 0 co minutę nigdy nie byłaby zauważona. Każda inna
wartość jest oceniana od razu, jak dawniej. Włączenie grzania odczytane jako 0 znaczy „wyłącz” i
nie jest ruszane.

**Cieplejsza wartość, niż prosiła wtyczka.** Niektóre kotły mają własną najniższą temperaturę
wody, od 10 do 40 °C zależnie od kotła, i pokazują ją jako nastawę, choćby wtyczka prosiła o
chłodniejszą. Chłodniejsza woda, o którą prosi się częściej, sprawia, że to się zdarza często.
Dlatego gdy ten sam odczyt trzyma się cieplej niż prośba, a wtyczka prosi o grzanie, robi ona
**jedną próbę**, zanim ustąpi:

- Prosi raz o odczyt plus 2 °C — nigdy powyżej najwyższej dozwolonej wody, wliczając podłogę — i
  od 2 minut, najwyżej przez 5, patrzy na nastawę, którą zgłasza kocioł, a nie na rzeczywistą
  temperaturę wody. **Stan sterowania** mówi, gdy próba trwa (**Sprawdzanie temperatury wody
  kotła**).
- Kocioł idzie za nią: wtyczka znów prosi o swoją wartość. Jeśli kocioł pokazuje wcześniejszą
  wartość, jest to jego najniższa woda. Sterowanie działa dalej. Wtyczka dalej prosi o swoją
  wartość i przyjmuje cieplejszy odczyt, bo najniższa woda może być własną krzywą kotła, która
  znów opada, gdy na zewnątrz robi się cieplej. „Wyłącz” zostaje, jak było. Zgłoszenie **Kocioł
  ma własną najniższą temperaturę wody** każe podnieść **Najniższą temperaturę wody** do niej
  albo obniżyć własną krzywą kotła, gdy to ona ją ustala. Jeśli kocioł pokazuje zamiast tego
  prośbę wtyczki, wcześniejsza wartość przyszła z zewnątrz i jest oceniana jak wyżej.
- Przyjęta wartość może się przesunąć najwyżej o 2 °C łącznie w ciągu godziny. Większy ruch
  dostaje nową próbę, najwyżej trzy w ciągu 24 godzin; po nich taki ruch jest oceniany jak wyżej,
  żeby dwa sterowniki nie walczyły bez końca. Odczytu powyżej najwyższej dozwolonej wody nigdy
  się nie przyjmuje, ani gdy wtyczka nie prosi o grzanie.
- Kocioł nie idzie za nią i pokazuje inną wartość: trzyma go inny sterownik, a sterowanie
  ustępuje jak wyżej. Zgłoszenie **Kocioł nie przyjmuje temperatury wody z wtyczki: sterowanie
  się wycofało** wymienia każdą możliwą przyczynę. Może to być inny sterownik, który pisze do
  kotła, własna krzywa grzewcza kotła albo kocioł, który nie przyjmuje temperatury wody z
  zewnątrz (niektóre tak mają z wyłączoną własną krzywą). Kocioł, który trzyma własną krzywą przy
  „wyłącz”, jest zapewne nadal brany za inny sterownik. Wtedy żadna cieplejsza wartość nie jest
  przyjmowana.
- Próba kończy się bez wyniku, a własna wartość wtyczki wychodzi znowu, gdy grzanie jest
  odwołane, zaczyna się ciepła woda, sterowanie jest oddane albo prośba dochodzi do odczytu.

Próba jest robiona tylko tam, gdzie odczyt jest własną nastawą kotła: na EMS-ESP, przez własny
moduł kotła i dla encji, którą wybierasz. Nie na ESPHome ani na bramce OpenTherm, których odczyt
powtarza wartość wtyczki, kto by nie pisał: próba mogłaby tam wprowadzić w błąd, a pomaga
**Najniższa temperatura wody** wpisana poprawnie. Drugi sterownik, który akurat milczy podczas
próby, mógłby zostać wzięty za własną najniższą wodę kotła; woda nigdy nie przekracza
najwyższej dozwolonej, a jego następna wartość dalej niż 2 °C dostaje nową próbę.

Podczas ciepłej wody i 2 minuty po niej nic nie jest przypisywane: kocioł obsługuje kran, a to, co
pokazuje, może się przez to zmienić. Ciepła woda odczytywana bez przerwy przez ponad 2 godziny nie
jest brana za ciepłą wodę ([4.8](#48-ciepła-woda)), więc zawieszony sygnał nie ukryje na zawsze
innego sterownika.

**Wtyczka nigdy nie walczy z innym sterownikiem.** Gdy ustępuje, wykonuje pełne bezpieczne
oddanie sterowania i pozostaje wyłączona („zatrzask”). Nigdy nie wraca sama, choćby inny
sterownik milczał bardzo długo. Pojawia się problem w Naprawach; jego przycisk otwiera okno
**Przywróć sterowanie**. Potwierdzenie robi to samo co wyłączenie i włączenie sterowania, które
też działa (w opcjach: odznacz **Sterowanie włączone** i zapisz, potem zaznacz i zapisz znowu).
Ten sam przycisk jest przy każdym problemie zatrzaśniętego sterowania, z jakiejkolwiek
przyczyny. Gdy sterowanie wstrzymuje coś jeszcze, okno to mówi i niczego nie zmienia: czego
brakuje, podaje encja **Sterowanie**.

Jeśli inny sterownik nadal trzyma swoją wartość, sterowanie znów się wycofa, około 6 do 8 minut
po przywróceniu. Jeśli to się powtarza, a innego sterownika nie ma, może to sam kocioł trzyma
cieplejszą najniższą wodę, niż prosi wtyczka: sprawdź jego ustawienia. Wartość niższa niż żądana,
inna niż ta trzymana wcześniej, może być własnym limitem kotła: to tylko informuje. Po restarcie
albo przeładowaniu wtyczka nie pamięta już wycofania się i wartość, której kocioł nie przyjmuje,
też tylko informuje.

Dopóki nikt nie potwierdzi, kocioł nie jest pod sterowaniem wtyczki. Termostat podłączony
przewodem grzeje wtedy dom sam, ale przy samodzielnej bramce nikt nie prosi kotła o ciepło.
Aby się o tym dowiedzieć, zbuduj powiadomienie na alarmie wtyczki „Sterowanie: zmiana przez
inny sterownik” (encja urządzenia Kocioł), na wzór przykładów w
[13](#13-przykłady-automatyzacji).

Jeśli kocioł od początku sesji ignoruje **„wyłącz grzanie” albo „włącz grzanie”** wtyczki,
sterowanie jest blokowane, a kocioł oddawany, z alarmem. Usuń przyczynę
i przywróć sterowanie: przyciskiem w naprawie albo wyłącz je i włącz. Do tego czasu pozostaje
zablokowane.

Jeśli odczyt zwrotny przez 5 minut pokazuje inną nastawę, pojawiają się alarm „brak
potwierdzenia z kotła” i zgłoszenie w Naprawach. Samo to nigdy nie oddaje kotła. Najniższa woda
kotła, znaleziona przez powyższą próbę, nie wywołuje żadnego z nich.

### 6.3 Utrata łączności z kotłem

Wtyczka nic nie zapisuje bez świeżych danych. Gdy odczyt płomienia albo zasilania nie jest
świeży przez 5 minut w ciągu ostatnich 10, łączność jest utracona:

- pojawia się alarm „Sterowanie: utracono dane kotła”, a wtyczka oddaje kocioł;
- przy termostacie przejmuje termostat; przy bramce samodzielnej grzanie ustaje;
- sterowanie wraca samo, gdy dane są świeże przez 60 sekund bez przerwy — przez 10 minut, gdy
  łączność padła ponownie w ciągu godziny, żeby łącze, które co chwilę znika, nie oddawało i nie
  przejmowało kotła co kilka minut.

Awaria czujnika zewnętrznego nie jest utratą łączności: wtyczka używa nastawy awaryjnej, nigdy
zerowego grzania.

### 6.4 Usterka samego kotła

Możesz wskazać własne sygnały usterek kotła: usterkę niskiego ciśnienia wody i inną usterkę,
która go zatrzymuje. Na OTGW usterka liczy się tylko wtedy, gdy jednocześnie włączona jest
„Fault indication” kotła, i ten sygnał też musi być wskazany. Przy firmware OTGW przez MQTT encje
bramki to te na tym samym urządzeniu Home Assistanta co jej nastawa. Encje napisane ręcznie w YAML
nie mają urządzenia: liczą się jako encje bramki, gdy nastawa też go nie ma.

Dopóki taka usterka pokazuje „włączony” przez 5 minut, wtyczka trzyma grzanie wyłączone — bez
oddania sterowania i bez zatrzasku. Grzeje znowu sama, gdy
tylko każda wskazana usterka pokaże „wyłączony” (albo stan nieznany). Odczytaj usterkę na
kotle i postępuj według jego instrukcji.

Niskie, wysokie albo spadające ciśnienie wody i gorące spaliny tylko informują, powiadomieniem,
które mówi, co zrobić. Uszkodzony czujnik ciśnienia nigdy nie zatrzymuje grzania.

### 6.5 Brak oznak, że kocioł grzeje

Blokada kotła, panel ustawiony na lato albo usterka gazu mogą sprawić, że każdy odczyt zwrotny
wygląda dobrze. Jeśli grzanie jest włączone, gdy pomieszczenie potrzebuje ciepła, a przez 30
minut płomień się nie pojawia (albo, bez sygnału płomienia, temperatura zasilania nie rośnie o
5 °C), podczas gdy woda zostaje poniżej nastawy wtyczki, wtyczka zgłasza alarm „Sterowanie: brak
oznak grzania kotła” i zgłoszenie w Naprawach. Podczas poboru ciepłej wody i przez 2 minuty po
nim nic nie jest oceniane. To nigdy nie oddaje kotła: sterowanie trwa dalej.
Oba znikają przy pierwszej oznace ciepła albo gdy wyłączysz sterowanie.

### 6.6 Przekaźnik, który przestaje przyjmować polecenia

- **Poza zasięgiem** (niedostępny przez 5 minut): alarm i zgłoszenie w Naprawach; bez oddania
  sterowania; polecenie jest wysyłane ponownie, gdy przekaźnik wróci.
- **Nigdy nie przyjmuje polecenia** w pierwszych 3 próbach: zgłoszenie w Naprawach. Jeśli nie
  przyjmuje „wyłącz” albo „włącz”, sterowanie jest blokowane, a przekaźnik oddawany.
- **Przestaje przyjmować polecenia** w trakcie sesji (około 15 minut, trzy sprawdzenia):
  zgłoszenie w Naprawach. Jeśli nie przyjmuje „wyłącz”, sterowanie jest blokowane — kocioł może
  dalej grzać — a przekaźnik oddawany. Jeśli nie przyjmuje „włącz”, dom nie jest ogrzewany, a
  wtyczka dalej wysyła „włącz”.
- **Przełączany przez coś innego** (automatyzację, jego przycisk, człowieka): raz przełączany z
  powrotem; druga zmiana w ciągu 24 godzin sprawia, że wtyczka ustępuje.

### 6.7 Jak sterowanie wraca

| Dlaczego sterowanie stanęło | Sterowanie wraca |
|---|---|
| Alarm ustawiony na oddanie kotła (zatrzask) | gdy potwierdzisz **Przywróć sterowanie** w naprawie albo wyłączysz i włączysz sterowanie |
| Inny sterownik (wtyczka ustąpiła) | gdy potwierdzisz **Przywróć sterowanie** w naprawie albo wyłączysz i włączysz sterowanie |
| Zignorowane „wyłącz grzanie” albo „włącz grzanie”; przekaźnik przestaje przyjmować „wyłącz” | tak samo, po usunięciu przyczyny |
| Błąd wewnętrzny | gdy wyłączysz i włączysz sterowanie |
| Inna wartość ignorowana od początku | w następnej sesji |
| Utracona łączność z kotłem | samo, po 60 sekundach świeżych danych (po 10 minutach po drugiej utracie w ciągu godziny) |
| Przekaźnik poza zasięgiem | samo, gdy przekaźnik wróci |
| Usterka samego kotła | samo, gdy usterka zniknie |
| Żadna strefa nie odpowiada | samo, gdy strefa odpowie |
| Własny monitor wtyczki zawodzi | samo, gdy znów działa |
| Blokada: brakujące ustawienie, start Home Assistant | samo, gdy zniknie |
| Encji nastawy albo przełącznika grzania nie ma w Home Assistant | samo, gdy encja wróci |

Kocioł centralny VT nieustawiony albo jego polecenia przełączające coś innego niż pomocnika też są
blokadą: sterowanie czeka, aż poprawisz to w VT. Po starcie sterowanie czeka też, aż VT przekaże
wtyczce swoje termostaty.

Encja nastawy albo przełącznik grzania, których Home Assistant już nie ma — usunięte albo
wyłączone — też są blokadą. Włączenie sterowania jest od razu odrzucane. Jeśli sterowanie trzyma
kocioł, czeka minutę, bo integracja przeładowywana oddaje swoje encje w tym czasie. Potem przestaje zapisywać i oddaje kocioł, na ile się da: co nie może przejść, zostaje
do oddania, z alarmem. Podczas startu Home Assistant nic nie jest z tego powodu blokowane:
integracja może się jeszcze uruchamiać. Sterowanie wraca samo, gdy encja wróci.

Zatrzask przetrwa ponowne uruchomienie i jest wymieniony w jednym zgłoszeniu w Naprawach. Alarm
z reakcją „oddaj kocioł”, który jest już aktywny, gdy włączasz sterowanie, od razu blokuje
sterowanie.

### 6.8 Świeżość danych

Sygnał jest świeży, gdy jego encja jest dostępna i — jeśli ma limit wieku — gdy jego ostatnie
zgłoszenie mieści się w tym limicie. Bez świeżego płomienia i temperatury zasilania sterowanie nic
nie zapisuje i po pięciu minutach oddaje kocioł
([Utrata łączności z kotłem](#63-utrata-łączności-z-kotłem)); przy przekaźniku limity oceniają
tylko monitor, bo sterowanie przełącza przekaźnik według jego własnego stanu. Limity są
własne wtyczki: nie ma na nie formularza i nie można ich zmienić. Limit powstaje dla każdego
wskazanego sygnału i dla encji pogody, z tego, co wtyczka widzi u tego źródła, gdy działa:

- **Na początku: bez limitu.** Liczy się tylko, czy encja jest dostępna, dopóki źródło nie
  powtórzy niezmienionej wartości co najmniej cztery razy w tym uruchomieniu. Potem limit to
  pięciokrotność jego własnego rytmu i co najmniej dwukrotność jego drugiej najdłuższej przerwy,
  od 10 do 30 minut dla sygnałów kotła i od 3 do 12 godzin dla encji pogody. Sygnał kotła, który
  jest tylko pokazywany — liczniki nieudanych zapłonów i zaników płomienia, temperatura w pokoju
  z termostatu przewodowego — może dostać do 12 godzin: jego wieku nie czyta nic, co steruje
  kotłem albo zgłasza alarm. Licznik, który automatyzacja czyta raz na godzinę, dostaje więc
  5 godzin i między dwoma odczytami nie jest problemem sygnału. Źródło, które zgłasza tylko
  zmiany, nigdy go nie dostaje: stała wartość nie jest nieświeża, a limit zatrzymałby sterowanie
  przy stałej pogodzie.
- **Po restarcie** źródło zdobywa limit od nowa.
- **Limit zapisany przez wcześniejszą wersję** jest usuwany przy aktualizacji.

Home Assistant zapisuje wartość encji MQTT i ESPHome tylko wtedy, gdy się zmienia, więc jej własny
czas zgłoszenia nic nie mówi o stałej wartości. Interfejsy same powtarzają swoje wartości —
firmware OTGW co najmniej co 60 sekund, EMS-ESP domyślnie co 10 sekund — i przy tych dwóch
wtyczka słucha wiadomości MQTT urządzenia (tylko czyta) i bierze je za zgłoszenia sygnałów.
Wiadomość liczy się tylko wtedy, gdy niesie wartość: pusta nigdy, a przy EMS-ESP tylko taka, która
ma własne pole tej wartości (na przykład `curflowtemp` dla zasilania). Dlatego gdy urządzenie
wysyła wiadomości bez wartości, jej wiek rośnie, a wartość, która zamarzła, staje się nieświeża.
Wartości ciepłej wody z EMS-ESP i nastawa, którą wysyła, nie mają pola: ocenia je tylko to, co
zgłasza Home Assistant.
O tematy pyta krok połączenia: główny temat i węzeł firmware'u OTGW albo temat bazowy EMS-ESP.
Gdy czas publikacji danych kotła w EMS-ESP wynosi 0 (tylko zmiany), nic się nie powtarza.
Przy ESPHome powtórzenia daje `force_update: true` na jego czujnikach
([5.7](#57-esphome-opentherm)). Integracja OpenTherm Gateway sama przepisuje swoje encje przy
każdym raporcie.

<a id="alarms-and-repair-issues"></a>

## 7. Alarmy i zgłoszenia w Naprawach

Wtyczka informuje o problemach na dwa sposoby:

- **Alarmy** to czujniki binarne na urządzeniu integracji. Większość tylko informuje. Sterowanie
  zmienia tylko kilka z nich, wymienionych w
  [Bezpieczeństwo i oddanie sterowania](#6-bezpieczeństwo-i-oddanie-sterowania).
- **Zgłoszenia w Naprawach** pojawiają się w Home Assistant w Ustawienia → System → Naprawy.
  Każde mówi, co się stało i co zrobić, i zamyka się samo, gdy przyczyna zniknie.

**Które zgłoszenia zostają.** Zgłoszenie, które jest radą — z analizy danych kotła albo ze
sprawdzenia ustawień — zostaje. Przetrwa przeładowanie, zapis ustawień i restart Home Assistant,
i widać je od startu Home Assistant. Jeśli wybierzesz **Ignoruj**, zostaje zignorowane. Znika
tylko wtedy, gdy wtyczka uzna, że przyczyny już nie ma, gdy w ustawieniach nie wskazujesz już
danych, na których się opiera, albo gdy usuniesz integrację. Jeśli przyczyna wróci później, to
nowe zgłoszenie i znów będzie widoczne. Dane niedostępne przez jakiś czas niczego nie zmieniają.

Radami są:

- pokoje, które nigdy same nie wezwą kotła
- krótkie cykle w Versatile Thermostat
- termostaty pominięte przez kocioł centralny VT
- propozycja najniższej temperatury wody
- kocioł na granicy mocy (znika, gdy kończy się to spalanie: gdy widać, że płomień zgasł; gdy stan
  płomienia jest nieznany, zostaje)
- źle rozdzielona ciepła woda i grzanie
- zamienione zasilanie i powrót
- czujnik zewnętrzny czytający jak pokój
- czujniki ESPHome, które nie powtarzają wartości
- obieg grzewczy bez pokoi
- niedokończona konfiguracja
- przegląd zmienionej wartości domyślnej

Pozostałe zgłoszenia mówią o tym, co dzieje się teraz: zaległe oddanie sterowania, blokada,
sygnał, który teraz utknął. Każde ma własną regułę. Niektóre znikają przy przeładowaniu i wracają
od razu, jeśli przyczyna trwa.

**Jedno zgłoszenie na pokój, termostat, czujnik albo obieg.** Pokoje, które nigdy same nie wezwą
kotła, i krótkie cykle w VT mają osobne zgłoszenie dla każdego pokoju. Termostaty pominięte przez
kocioł centralny VT mają osobne dla każdego termostatu, czujniki ESPHome, które nie powtarzają
wartości, osobne dla każdego czujnika, a obiegi grzewcze bez pokoi osobne dla każdego obiegu.
Zignorowanie jednego zgłoszenia nie ukrywa innego: dodany później dostaje własne zgłoszenie i jest
ono widoczne. Zmiana nazwy pokoju zachowuje jego zgłoszenie. Pokój albo termostat, który usuniesz
albo wyłączysz w Home Assistant, traci swoje zgłoszenie.

Propozycja najniższej temperatury wody to jedno zgłoszenie. Jego tekst zależy od tego, kto
ustawia wodę: wtyczka, gdy sterowanie jest włączone, a inaczej kocioł albo jego termostat. Tekst
zmienia się na miejscu, więc **Ignoruj** działa dalej. Krótkie oddanie sterowania, utracone
połączenie albo przeładowanie Versatile Thermostat niczego nie zmieniają. Gdy nie da się nic
ocenić, na przykład przy wyłączonym sterowaniu na samodzielnej bramce, zgłoszenie zostaje bez
zmian.

Alarm, którego dane wejściowe są nieznane, zachowuje swój ostatni stan przez 60 minut, a potem
pokazuje „nieznany”. Nieznana wartość nigdy nie wywołuje alarmu. Niektóre alarmy istnieją tylko
wtedy, gdy wskazane są potrzebne im sygnały. Poniższe nazwy są takie, jak pokazuje je Home
Assistant po polsku.

### 7.1 Kocioł i woda

Alarmy monitora. Informują; wtyczka dalej grzeje.

| Alarm | Znaczenie | Co zrobić |
|---|---|---|
| Niskie ciśnienie wody | poniżej ustawionego poziomu „uzupełnij wodę” | uzupełnij wodę zgodnie z instrukcją |
| Wysokie ciśnienie wody | powyżej ustawionego limitu | zobacz zgłoszenie w Naprawach niżej |
| Spadające ciśnienie wody | spada o więcej niż 0,2 bar, z uwzględnieniem temperatury wody: ostatnia doba wobec dni 4–8 wcześniej, czytane tylko w spokojnych chwilach, przy płomieniu zgaszonym od 10 minut. Tłoczenie pompy podnosi odczyt. Dlatego gdy zmapowany jest jej sygnał albo tryb c.o. kotła, chwile ze stojącą i z pracującą pompą nigdy nie są porównywane. Najpierw bierze się te ze stojącą pompą, a te z pracującą, gdy tamtych jest za mało — pompa chodząca cały sezon. Gdy kocioł pali prawie całą dobę, bierze ostatnie 48 albo 72 godziny, żeby zebrać dość spokojnych chwil. Dopóki nie da się go ocenić, mówi, ile spokojnych odczytów ma, a ile potrzeba | szukaj wycieku |
| Za gorące spaliny | powyżej ustawionych limitów — domyślnie ostrzeżenie powyżej 90 °C, poniżej czego sprawny kocioł kondensacyjny zostaje przy pełnej mocy, i alarm powyżej 100 °C, poniżej 120 °C, na które są plastikowe przewody spalinowe. Dla ostrzeżenia najlepiej pasuje temperatura spalin z danych technicznych kotła przy pełnej mocy i wodzie 80/60 °C, plus 5 °C | umów serwis kotła |
| Spaliny coraz cieplejsze od powrotu | spaliny cieplejsze od powrotu bardziej niż wcześniej: ostatnia doba wobec dni 4–8 wcześniej, przy podobnej mocy — w jednym paśmie 10 punktów modulacji wzrost o ponad 5 °C. Bez sygnału modulacji ponad 10 °C, bo sama moc zmienia tę różnicę o 10–23 °C | umów serwis |
| Częste starty | alarm: więcej startów w ostatniej godzinie niż limit — 12 albo 60 ÷ (czas blokady taktowania kotła + 2 min), gdy podasz ten czas, nigdy powyżej 12; ostrzeżenie: ponad 6 na godzinę przez ostatnie 3 godziny. Nazywa wyzwalacz startów i prawdopodobną przyczynę ([4.3](#43-kiedy-grzanie-się-włącza-i-wyłącza)) | sprawdź cykl w VT (10–15 min dla gazu, co najmniej 20 dla oleju), progi i opóźnienie aktywacji VT, krzywą i limity — zgodnie z przyczyną |
| Niestabilny zapłon | 3 lub więcej paleń na ogrzewanie gaśnie w ciągu minuty od zapłonu w jednym wezwaniu do grzania (w ciągu 15 minut, gdy wezwanie nie jest znane), bez poborów ciepłej wody. Dowody dla tej reguły są słabe. Gdy wskazano liczniki kotła nieudanych startów albo za słabego sygnału płomienia (zaawansowane, Sygnały kotła), reguła zamiast tego używa tych liczników. Daje wtedy alarm przy wzroście o 3 lub więcej na którymkolwiek w ciągu doby — albo o liczbę prób zapłonu kotła, gdy ją podasz. Przy tych licznikach ostrzega też przy wzroście w 2 lub więcej z ostatnich 7 dni | zleć sprawdzenie |
| Dryf histerezy c.o. | pasmo wł./wył. kotła z czasem się przesuwa: o więcej niż 3 °C od ostatniego dnia do dni 4–8 wcześniej (usterka). Albo przesuwa się w ciągu tygodni — mediany dzienne z ostatniego tygodnia wobec tych z 3 tygodni kończących się 3 tygodnie wcześniej, o więcej niż 3 °C albo dwa razy zwykły rozrzut z dnia na dzień. To powolny dryf: widać już około 1 °C na tydzień. Jego atrybut mówi, które. Mierzy się go na przerwach, które palnik robi sam w trakcie wezwania ciepła; gdy palenia kończą się z wezwaniem VT — jak przy sterowaniu wtyczki — takich przerw prawie nie ma i pokazuje „nie dotyczy”, zamiast zostać nieznanym. Dopóki nie da się go ocenić, mówi, ile przerw ma, a ile potrzeba | zleć sprawdzenie |
| Brak przepływu: zawory zamknięte, pompa pracuje | pompa pracuje, a droga dla wody w każdym pokoju jest zamknięta (otwarcie 5 % lub mniej): przez około 3 minuty z palącym się palnikiem albo przez około 5 minut od zgaśnięcia płomienia, łącznie najwyżej około 8 minut. Płomień nieznany liczy się jak zgaszony. Raz dane, ostrzeżenie zostaje do końca swojego odcinka. Samo niczego nie zatrzymuje. Zawór trzymany otwarty dla pompy liczy się jako otwarty, a pokój na przekaźniku jest zamknięty, gdy przekaźnik jest wyłączony. Gdy któregoś pokoju nie da się odczytać, ostrzeżenie kasuje inny, otwarty pokój albo zatrzymanie pompy; w przeciwnym razie trzyma ono ostatni stan przez godzinę, a potem jest nieznane. Nie jest oceniane, gdy kocioł grzeje ciepłą wodę. Co jeszcze nie pozwala mu przyjść: [4.3](#start-dopiero-przy-otwartych-zaworach) | sprawdź zawory albo obejście (bypass); gdzie woda ma inną drogę, zaznacz **Bypass lub sprzęgło hydrauliczne**. Jak ma wołać VT, według liczby czy mocy: [4.3](#start-dopiero-przy-otwartych-zaworach). Z VT 14: **Trzymaj ostatnie zawory otwarte do zatrzymania pompy** albo wybór **Tak, blokada i alarm** |
| Za gorąca woda w obiegu | zasilanie powyżej temperatury alarmowej obiegu przez jego czas (obieg prosto z kotła: nie podczas grzania ciepłej wody). Alarm i jego tekst wymieniają obieg | sprawdź jego maksimum |
| Długie palenie bez nagrzewania | palnik pracuje 3 h — razem z przerwami do 30 min, więc liczy się też kocioł, który ciągle gaśnie i startuje — a pomieszczenia się nie nagrzewają. Opis w całości pod tabelą. | woda za chłodna: podnieś krzywą; jeden pokój: ten pokój; za ciepła: obniż ją — krzywą, a w kotle wł./wył. jego własną nastawę wody |
| Pokoje wciąż wołają | pokój woła 6 h, a kocioł ani razu nie ma postoju — te same pokoje przez cały ten czas poniżej nastaw o 0,5 °C lub więcej — więcej niż zwykłe wahanie regulatora pokoju — albo przy pełnym zapotrzebowaniu w VT. Pokoje wołające na zmianę się nie liczą. Kocioł ma postój, gdy nic nie prosi o ciepło dłużej niż jeden okres regulacji pokoi: najdłuższy z najdłuższego cyklu VT, 10 minut (jeden cykl przy 6 na godzinę, BRE 2017) i czasu blokady taktowania Twojego kotła, jeśli go podasz. Przerwa, gdy ciepło jest nadal wołane, to taktowanie kotła, a nie postój. Atrybuty wymieniają pokoje, a wpis w dzienniku pokazuje każdy pokój i od kiedy wołał, a także pokój, którego termometr milczy — ostatni pomiar w VT starszy niż opóźnienie bezpieczeństwa jego termostatu — i od jak dawna (**Dlaczego**) | woda dla nich za chłodna albo ich własne regulatory; zobacz przyczynę długiego palenia |

**Długie palenie bez nagrzewania**, w całości:

- Przebieg kończy się, gdy płomień gaśnie, a nic nie prosi o ciepło, więc jeden przebieg to jedno
  wezwanie. Godziny ładowania zasobnika się nie liczą.
- Pokój z grzejnikiem ocenia się w oknie 3 h, pokój z ogrzewaniem podłogowym w oknie 6 h, bo
  podłoga odpowiada wolno.
- Pokój z właśnie podniesioną nastawą albo z otwartym lub niedawno zamkniętym oknem jest
  pomijany, aż wróci. Powrót oznacza mniej niż 0,3 °C pod dawną temperaturą. Pokój jest pomijany
  nie dłużej niż 1 h, a dla podłogi 6 h.
- Okno otwarte dłużej niż 10 minut w którymkolwiek pokoju, dłużej niż zwykłe wietrzenie
  (Umweltbundesamt radzi 5 do 10 minut), wstrzymuje „wodę za chłodną”, aż okno się zamknie, a
  pokój wróci. Pokój, któremu zabrakło ciepła w tym czasie, dostaje znacznik „może okno sąsiada”.
- Przyczyna alarmu mówi:
  - woda za chłodna dla niedogrzanych pokoi — więcej niż jednego albo ponad połowy
  - jeden pokój się nie nagrzewa (sam w zaspokojonym domu: sprawdź jego grzejnik lub pętlę
    podłogową, zawór i okno; nie krzywą)
  - kocioł na granicy mocy (płomień cały czas, poniżej nastawy przy wysokiej modulacji)
  - albo woda za ciepła

  Dwie pierwsze są podawane tylko wtedy, gdy woda choć raz w ostatnich 30 minutach doszła do
  nastawy albo jest ponad nią, bo kocioł pracuje na minimum.
- Jedna przyczyna na przebieg: wskazana przyczyna zostaje, dopóki inna nie jest znajdowana bez
  przerwy przez 30 minut, więc pokoje dochodzące do nastawy po kolei nie przełączają jej tam i z
  powrotem. Gdy pierwsza wraca w ciągu tych 30 minut, liczenie zaczyna się od nowa (ASHRAE
  Guideline 36: usterka musi trwać 30 minut, zanim zostanie zgłoszona, przeciw fałszywym
  alarmom).
- Gdy reguła nic nie znajduje, alarm kończy się od razu: żadne źródło nie podaje zwłoki przed
  końcem alarmu.
- W **Dlaczego** alarm wskazuje pokój, którego termometr zamilkł ([4.4](#44-temperatura-wody)), z
  tym, jak dawno VT go zmierzyło.
- Gdy VT czyta wilgotność pokoju z czujnika wybranego w ustawieniach jego termostatu, pokój
  wskazany w alarmie, w którym wilgotność wzrosła o więcej niż 6 punktów w ciągu godziny, jest
  odnotowany w uzasadnieniu. Taki wzrost może dać gotowanie, kąpiel, suszenie lub wietrzenie. Te 6
  punktów to dwa razy dokładność, jaką producenci podają dla zwykłych czujników pokojowych
  (±3 %), bo dwa odczyty mogą się mylić o tyle każdy. Notatka nie zmienia oceny.

Zgłoszenia w Naprawach:

| Zgłoszenie | Znaczenie i co zrobić |
|---|---|
| Niskie ciśnienie wody w instalacji: uzupełnij wodę | poniżej poziomu „uzupełnij wodę” ustawionego z instrukcji. Grzanie trwa; kocioł sam stanie, jeśli ciśnienie spadnie za nisko. Uzupełnij wodę zaworem napełniającym tak, jak mówi instrukcja, patrząc na manometr, potem zamknij zawór; jeśli dalej spada, szukaj wycieku |
| Wysokie ciśnienie wody w instalacji | powyżej twojego limitu alarmu; grzanie trwa. Sprawdź, czy zawór napełniający jest zamknięty. Żeby obniżyć ciśnienie, pozwól instalacji ostygnąć i spuść trochę wody odpowietrznikiem grzejnika, aż manometr pokaże ciśnienie na zimno z instrukcji. Ciśnienie, które skacze przy grzaniu, wskazuje na naczynie wzbiorcze |
| Ciśnienie wody w instalacji ciągle spada | spadło w ostatnich dniach, z uwzględnieniem temperatury wody: ryzyko wycieku. Szukaj kapiącej wody przy grzejnikach, zaworach, kotle i wylocie zaworu bezpieczeństwa; jeśli nic nie znajdziesz, zleć sprawdzenie instalacji |
| Za gorące spaliny | powyżej twojego limitu alarmu; grzanie trwa, ale własne zabezpieczenie spalin kotła może zmniejszyć jego moc albo go zablokować. Umów serwis: wymiennik ciepła, przewód spalinowy, odprowadzenie kondensatu, krążenie wody |
| Sprawdź ostrzeżenie spalin: zmieniła się wartość domyślna | po aktualizacji, gdy ustawiłeś własne ostrzeżenie spalin: domyślnie jest teraz 90 °C, bo spaliny sprawnego kotła kondensacyjnego dochodzą przy pełnej mocy do 77–86 °C. Sprawdź swoją wartość z danymi technicznymi kotła — temperatura spalin przy pełnej mocy i wodzie 80/60 °C, plus 5 °C — i wybierz **Zostaw moją wartość** (pytanie już nie wróci) albo **Użyj nowej wartości domyślnej**. Znika też, gdy zmienisz tę wartość w ustawieniach (**Usterki i bezpieczeństwo**) |
| Kocioł zgłasza usterkę, która go zatrzymuje | wtyczka trzyma grzanie wyłączone, dopóki kocioł ją zgłasza, i włącza je znowu, gdy usterka zniknie. Odczytaj usterkę na kotle i postępuj według jego instrukcji |
| Kocioł wciąż się wyłącza przy najniższej temperaturze wody | w najzimniejszym przedziale 2 K nastawy wody widzianym w co najmniej 20 paleniach z ostatnich tygodni ponad połowa paleń na ogrzewanie skończyła się po kilku minutach. Woda była już dość ciepła, choć pokoje wciąż chciały ciepła, a cieplejszy przedział radził sobie lepiej. Podaje najniższą temperaturę wody o jeden krok 2 K wyższą, do ustawienia w **Temperatura wody z kotła**: dłuższe palenia są prawdopodobne, mniej startów nie jest pewne. Nic się nie zmienia, dopóki jej nie zmienisz ([12.12](#1212-temperatura-wody-z-kotła)) |
| Na wodzie krzywej głównej kocioł wciąż się wyłącza przy najniższej temperaturze | to samo, liczone tylko z godzin, gdy dawano wodę krzywej głównej, tam gdzie część obiegów ma własną wodę. Palenia dla tych obiegów się nie liczą. Rozważ najniższą temperaturę wody, którą podaje; nic nie zmienia się, dopóki tego nie zrobisz |
| Kocioł ma własną najniższą temperaturę wody | kocioł nie schodzi poniżej wartości, którą podaje, choć wtyczka prosi o chłodniejszą wodę: pokazał ją po próbie cieplejszej wartości ([6.2](#62-zmiany-z-zewnątrz)). Sterowanie działa dalej; w łagodną pogodę kocioł może częściej stawać i ruszać. Podnieś **Najniższą temperaturę wody** do tej wartości albo obniż własną krzywą grzewczą kotła, gdy to ona ją ustala. Zgłoszenie znika, gdy odczyt znów pokazuje prośbę wtyczki |
| Kocioł wciąż się wyłącza przy swojej najniższej temperaturze wody | to samo, gdy wodę ustawia samo urządzenie: podnieś jego najniższą temperaturę zasilania albo punkt początkowy jego krzywej; wtyczka nic tam nie zmienia |
| Kocioł jest na granicy mocy dla: … | 3 h palenia bez przerwy przy modulacji 90 % lub więcej, woda wyraźnie poniżej nastawy, pokoje niedogrzane. Sprawdź, czy kocioł jest ustawiony na pełną moc grzania i czy dom nie traci więcej ciepła, niż przewidziano, dobierając kocioł. Sterowanie niczego nie zmienia |

Dla ciśnienia twój limit alarmu musi być niższy niż ciśnienie zadziałania zaworu
bezpieczeństwa, wydrukowane na zaworze.

**Przy aktualizacji do tej wersji.** Ostrzeżenie spalin ustawione jeszcze na dawną wartość domyślną,
85 °C, samo przechodzi na nową, 90 °C, bez powiadomienia. Wartość ustawiona przez Ciebie zostaje bez
zmian; gdy ocenia Twój kocioł — kondensacyjny z czujnikiem spalin — zgłoszenie powyżej raz prosi o
jej sprawdzenie. Gdy Twój próg alarmu nie jest wyższy niż 90 °C, dawna wartość domyślna też zostaje,
a zgłoszenie prosi o zmianę obu w ustawieniach (**Usterki i bezpieczeństwo**).

### 7.2 Sterowanie

Alarmy sterowania mają nazwy „Sterowanie: …”.

| Alarm | Znaczenie |
|---|---|
| Sterowanie: zapis nieudany | zapis nie przeszedł; jest wysyłany ponownie w każdym kroku |
| Sterowanie: kocioł ignoruje polecenie | wartość nigdy nie została przyjęta; alarm podaje encję |
| Sterowanie: zmiana przez inny sterownik | coś innego zapisało do kotła |
| Sterowanie: oddanie nieudane | oddanie sterowania nie zostało potwierdzone |
| Sterowanie: błąd wewnętrzny | błąd we wtyczce zatrzymał sterowanie |
| Sterowanie: brak potwierdzenia z kotła | nastawa nie jest pokazywana z powrotem przez 5 minut |
| Sterowanie: polecenia często giną | 3 utracone polecenia w ciągu 24 godzin (informacja) |
| Brak temperatury zewnętrznej (3 warianty: woda idzie za ostatnim odczytem do podanej godziny, za średnią z ostatniej doby albo za wartością na mroźny dzień; zgłoszenie naprawy) | ani czujnik zewnętrzny, ani encja pogody nie podają temperatury od 15 minut, gdy sterowanie działa; sprawdź oba — zgłoszenie znika, gdy odczyt wróci |
| Brak pewnej temperatury zewnętrznej (te same 3 warianty; zgłoszenie naprawy) | to samo, ale wtyczka pomija czujnik zewnętrzny jako zawieszony albo pokazujący zbyt ciepło i mówi, który to powód; średnia opiera się wtedy tylko na encji pogody. Sprawdź oba — zgłoszenie znika, gdy encja pogody znów czyta albo czujnikowi znów można ufać |
| Grzanie zablokowane: nie da się odczytać zaworu | **Start dopiero przy otwartych zaworach** wstrzymuje grzanie, a pokój, który prosi o ciepło, ma zawór albo przekaźnik, którego otwarcia nie da się odczytać (utracony albo nigdy nie podawany), albo nie da się odczytać encji „droga jest otwarta” obiegu. Taki zawór liczy się jako zamknięty. Przychodzi po 2 minutach blokady, a po starcie po 10 minutach; razem z nim zgłoszenie naprawy i zdarzenie `vtherm_smart_boiler_valve_lock`. Gaśnie, gdy wszystko, co wymienia, da się odczytać przez 2 minuty albo blokada minęła na 10 ([4.3](#blokada-nie-da-się-odczytać-zaworu)) |
| Trzymany zawór się nie zamknął | zawór pokoju był trzymany otwarty dla pompy kotła, a 10 minut po pierwszym poleceniu zamknięcia odczyt nadal nie mówi, że jest zamknięty (gdy trzymanie kończy się zatrzymaniem pompy, to około 11 minut po pompie). Albo spóźnione polecenie mogło zamknąć zawór, który VT otworzył. Dopóki się nie zamknie, grzejnik jest ciepły, gdy tylko kocioł grzeje. Sprawdź zawór i jego łącze radiowe; więcej mówią zgłoszenia naprawy niżej. Niczego w sterowaniu nie zmienia ([4.3](#trzymaj-ostatnie-zawory-otwarte-do-zatrzymania-pompy)) |
| Sterowanie: brak oznak grzania kotła | grzanie włączone przez 30 minut bez płomienia i bez wzrostu temperatury |
| Sterowanie: monitor stale zawodzi | monitor wtyczki zawodził przez 5 minut; kocioł oddany |
| Sterowanie: woda zmieszana za gorąca | obieg za zaworem mieszającym prowadzonym przez wtyczkę: jego woda zmieszana przez minutę o 2 °C powyżej najwyższej temperatury wody obiegu. Sterowanie zamyka zawór, na ile może, aż woda wróci do niej lub niżej ([4.10](#obieg-za-zaworem-mieszającym)) |
| Sterowanie: utracony czujnik wody zmieszanej | wody zmieszanej tego obiegu nie da się odczytać: niedostępna, nieznana albo zbyt długo bez odczytu. Sterowanie zamyka zawór, na ile może, aż odczyt wróci; sprawdź czujnik |
| Sterowanie: oddany obieg mieszany przez kocioł | wtyczka nie ustawia już wody obiegu mieszanego przez kocioł i mówi dlaczego. Urządzenie nie odesłało wody ustawionej przez wtyczkę. Inny sterownik zmienia jego wodę albo przełącznik. Przełącznik nie przyjął polecenia. Został włączony, a kocioł go nie prowadzi. Kocioł zgłasza, że nie ma drugiego obiegu. Encja nie przyjmuje wody do najwyższej temperatury obiegu. Jego encje są niedostępne albo kocioł nie potwierdził, że ma ten obieg (`out_of_reach`). Albo jest błąd we wtyczce. Pozostałe obiegi działają dalej. Zgłoszenie w Naprawach wymienia obieg ([4.10](#obieg-mieszany-przez-kocioł)) |
| Sterowanie: zawór mieszający się nie zamyka, woda kotła ograniczona | woda zmieszana wciąż za gorąca 3 minuty po zamknięciu albo zawór nie może dostać polecenia zamknięcia: regulator, którego najniższa temperatura jest powyżej najwyższej obiegu. Przy zaworze prowadzonym położeniem i utraconym czujniku także zamknięcie, którego nie udało się wysłać przez 3 minuty, gdy ostatnie polecenie zostawiło zawór otwarty, albo ostatnie podane położenie wciąż powyżej 5 % po 3 minutach. Woda kotła jest ograniczona do najwyższej temperatury wody tego obiegu, aż to minie; sprawdź zawór i jego siłownik, zakres regulatora oraz to, czy działa ogranicznik bezpieczeństwa podłogi |

Zgłoszenia w Naprawach dotyczące sterowania:

| Zgłoszenie | Znaczenie i co zrobić |
|---|---|
| Grzanie zablokowane (2 warianty: nie da się odczytać zaworu albo przekaźnika, albo pokój nigdy nie podaje, jak otwarte są jego zawory) | limit otwartych zaworów wstrzymuje grzanie dla pokoju, który prosi, bo nie wiadomo, czy woda ma którędy płynąć. Wymienia pokoje, zawory, obiegi, sumę teraz i sumę potrzebną. Sprawdź baterię, łącze radiowe i samo urządzenie; ciepło wraca samo. Wyjściem jest **Wyłączyć limit otwartych zaworów?**, a to, z czego rezygnujesz, mówi jego strona; nie pomaga przy zaworach, które VT reguluje sam ([4.3](#blokada-nie-da-się-odczytać-zaworu)) |
| Grzanie zablokowane, a w pokoju jest blisko zera (2 warianty, te same dwa) | to samo, przy pokoju blisko zera, który nie zdejmuje limitów (na przykład jest odznaczony w zakładce **Pokoje i limity**): działaj od razu, rury mogą zamarznąć. Otwórz zawór ręcznie, jeśli możesz ([Blisko zamarzania](#blisko-zamarzania-kiedy-limity-nie-obowiązują)) |
| Nie da się odczytać zaworu | zaworu albo przekaźnika nie da się odczytać od 10 minut, niezależnie od tego, czy jego pokój prosi o ciepło. Limit liczy go jako zamknięty, więc grzanie może ruszyć później, a gdy taki pokój woła sam, wcale. Gaśnie, gdy da się go odczytać |
| Pokoje od godziny czekają na ciepło: za mało otwartych zaworów | od godziny limit wstrzymuje grzanie, a wymienione pokoje są o 1 K lub więcej poniżej wartości zadanej albo ich termometru nie można ufać. Najpierw zajmij się zaworem, którego nie da się odczytać; potem obniż sumę startu, daj pokojowi większe otwarcie w VT albo wybierz **Nie, tylko alarm** |
| Zawór trzymany otwarty dla pompy kotła się nie zamknął | 10 minut po tym, jak wtyczka kazała zaworowi się zamknąć, odczyt nadal nie mówi, że jest zamknięty. Wtyczka próbuje dalej. Sprawdź zasilanie zaworu i jego łącze radiowe albo zamknij go ręcznie. Znika, gdy zawór się zamknie albo poruszy go VT ([4.3](#trzymaj-ostatnie-zawory-otwarte-do-zatrzymania-pompy)) |
| Spóźnione polecenie mogło zamknąć zawór | polecenie zamknięcia od wtyczki mogło dotrzeć do zaworu już po tym, jak VT znów go otworzył. Pokój może zostać zimny, dopóki VT znów nie ruszy zaworu. Podnieś temperaturę zadaną w pokoju, aż zawór się otworzy, a potem ustaw ją z powrotem. Znika, gdy zawór się poruszy |
| Zawór mógł pozostać otwarty | wtyczka trzymała zawór otwarty, potem odczyt nie mówił, że się zamknął, a wtyczka nie ma już jak tego dopilnować. W tym czasie ją wyłączono albo usunięto, zawór zniknął z Home Assistanta, VT już go nie reguluje albo sterowanie nie działa. Grzejnik może zostać ciepły. Zamknij zawór ręcznie. Gdy nadal reguluje go VT, możesz też podnieść temperaturę zadaną w pokoju, aż zawór się ruszy, a potem ustawić ją z powrotem: VT wtedy go zamknie. Przycisk potwierdzenia tylko zamyka zgłoszenie, niczego nie rusza. Każdy zawór ma własne zgłoszenie. Zostaje ono także po usunięciu wtyczki. Znika samo, gdy 2 minuty później odczyt mówi, że zawór jest zamknięty, albo gdy wtyczka znów działa i zobaczy, że zawór się zamknął lub poruszył |
| Ustawień najkrótszej przerwy nie da się użyć | zapisany przełącznik albo liczba minut nie nadaje się do użycia: przerwa jest wyłączona, a sterowanie działa jak dotąd. Ustaw **Najkrótszą przerwę po grzaniu** jeszcze raz w **Trybie sterowania**; zapis to czyści |
| Limitu otwartych zaworów nie da się użyć | zapisany przełącznik, suma, czas albo czekanie nie nadaje się do użycia: limit jest wyłączony, a sterowanie działa jak dotąd. Ustaw **Start dopiero przy otwartych zaworach** jeszcze raz w **Trybie sterowania**; zapis to czyści |
| Nie udało się jeszcze oddać kotła | encja nastawy, przełącznik grzania albo bramka nie przyjmuje oddania. Wtyczka ponawia co minutę; w tym czasie kocioł może trzymać ostatnią temperaturę wody. Sprawdź, czy urządzenie jest dostępne. Opis w całości pod tabelą. |
| Po oddaniu kotłem steruje inny sterownik | automatyzacja, program urządzenia albo inna integracja trzyma to, co ustawiła wtyczka. Oddanie liczy się jako zrobione, a wtyczka już tam nie zapisuje. Tam, gdzie oddanie zatrzymuje grzanie, kocioł grzeje tylko pod tamtym sterownikiem |
| Do kotła pisze inny sterownik: sterowanie się wycofało | znów zmienił wartość wtyczki po tym, jak wtyczka raz ją przywróciła. Zatrzymaj go, potem potwierdź **Przywróć sterowanie** w naprawie (albo wyłącz i włącz sterowanie). Jeśli nadal pisze, sterowanie znów się wycofa |
| Kocioł przełącza inny sterownik: sterowanie się wycofało | to samo dla przełącznika, którego wtyczka nie przełączała |
| Sterowanie zatrzymane: kocioł nie przyjmuje „wyłącz grzanie” | od początku sesji. Tam, gdzie oddanie zatrzymuje grzanie, kocioł nie grzeje, dopóki sterowanie nie wróci. Sprawdź przełącznik grzania i ustawienia kotła, potem potwierdź **Przywróć sterowanie** w naprawie (albo wyłącz i włącz sterowanie) |
| Sterowanie zatrzymane: kocioł nie przyjmuje „włącz grzanie” | od początku sesji albo encja, która potwierdza przełącznik, nigdy tego nie pokazała — ta encja potwierdza przełącznik, nie mówi, czy kocioł teraz grzeje. Dom nie jest ogrzewany, dopóki sterowanie nie wróci, także przeciw mrozowi |
| Kocioł ignoruje wartość: sterowanie go oddało | twoje ustawienie **Kocioł ignoruje wartość** każe oddać kocioł; alarm „Sterowanie: kocioł ignoruje polecenie” podaje encję. Sprawdź ją i ustawienia kotła, potem potwierdź **Przywróć sterowanie** w naprawie (albo wyłącz i włącz sterowanie) |
| Sterowanie pozostaje oddane po wcześniejszym alarmie | wcześniejsza wersja oddała kocioł z powodu alarmu, który teraz tylko informuje; potwierdź **Przywróć sterowanie** w naprawie (albo wyłącz i włącz sterowanie) |
| Sterowanie zatrzymane po błędzie we wtyczce | zobacz dziennik; wyłącz i włącz sterowanie, a jeśli błąd wróci, zgłoś go razem z dziennikiem |
| Sterowanie stanęło, a kocioł nie grzeje | coś blokuje sterowanie (**Stan sterowania** podaje co), a tutaj oddanie zatrzymuje grzanie. Kocioł grzeje znowu, gdy sterowanie wróci po usunięciu blokady albo gdy przywrócisz kotłu jego własne sterowanie. Ochrona przed mrozem zależy od własnej ochrony kotła, jeśli ją ma |
| Kocioł nie przyjmuje polecenia: dom nie jest ogrzewany | temperatura wody zapisywana przez wtyczkę nie jest przyjmowana od początku sesji, a nic innego nie grzeje, także przeciw mrozowi. Wtyczka zostaje przy sterowaniu i próbuje znowu w następnej sesji — gdy wyłączysz i włączysz sterowanie albo po restarcie. Sprawdź ustawienia kotła i wybrane encje |
| Kocioł nie pokazuje temperatury wody ustawionej przez wtyczkę | od 5 minut odczyt zwrotny pokazuje inną wartość: kocioł może trzymać własną (limit, blokada) albo odczyt może się spóźniać lub mylić. Sterowanie działa dalej, bez oddania. Sprawdź maksimum kotła i nastawę c.o. wybraną w **Ogrzewanie** |
| Kocioł nie przyjmuje temperatury wody z wtyczki: sterowanie się wycofało | kocioł trzymał cieplejszą wartość i nie poszedł za cieplejszą, o którą wtyczka raz poprosiła ([6.2](#62-zmiany-z-zewnątrz)), więc wtyczka oddała kocioł: grzeje teraz termostat, jego własne sterowanie albo inny sterownik, jeśli są. Zgłoszenie wymienia encję i wartość. Przyczyny do sprawdzenia: inny sterownik, który pisze do kotła; własna krzywa grzewcza kotła; kocioł, który nie przyjmuje temperatury wody z zewnątrz, jak niektóre z wyłączoną własną krzywą. Potem wyłącz i włącz sterowanie |
| Wybierz wodę dla podłogówki | formularz dla podłogówki, która dzieli z grzejnikami obieg prosto z kotła, a jej wody nikt jeszcze nie wybrał: idzie za krzywą grzejników, także gdy grzeje sama. Sterowanie działa jak dotąd. Pyta, jaką wodę podłoga ma wtedy dostawać: zostaw jak jest (krzywa główna), własna krzywa albo stała temperatura. Własną wodę podłogi i limit powyżej 55 °C potwierdzasz w osobnym kroku. Każda odpowiedź je kończy ([4.10](#410-obiegi-i-strefy)) |
| Wysoki limit wody dla podłogówki: … | najwyższa woda podłogi jest powyżej 55 °C i nikt jej nie potwierdził. To granica bezpieczeństwa dla wylewki i rur, a nie temperatura do codziennej pracy, do której zaleca się najwyżej 45 °C. Sterowanie działa z nią dalej. **Zostaw** ją tylko za zgodą instalatora albo wybierz **Zmień limit** ([4.10](#410-obiegi-i-strefy)) |
| Podaj, jaką wodę dostają obiegi grzewcze | formularz, jeden na cały wpis: przy dwóch lub więcej obiegach zasilanych prosto z kotła (sterowanie jest wyłączone, dopóki nie odpowiesz) albo przy obiegu sterowanym przez inną automatykę (do czasu odpowiedzi działa jak dotąd). Dla każdego obiegu pyta o jego wodę — krzywą główną, własną krzywą albo stałą temperaturę —, o najwyższą wodę, gdy podłodze jej brakuje, a dla innej automatyki o to, czy obieg ma mieszacz. Wpisana dotąd „Potrzebna temperatura wody” jest pokazana i po Twoim „tak” staje się stałą temperaturą. Odpowiedź częściowa zostawia zgłoszenie z resztą; obieg usunięty w międzyczasie jest pomijany. Znika, gdy wszystkie odpowiedzi są ([4.10](#410-obiegi-i-strefy)) |
| Obieg mieszany przez kocioł został oddany | sam obieg 2, z powodem, który podaje (jego urządzenie nie przyjęło wody, inny sterownik do niego pisze, nie jest pokazany jako czynny i tak dalej). Obieg prowadzi teraz sam kocioł ze swoim interfejsem; pozostałe obiegi działają jak dotąd. Sprawdź encje obiegu i kocioł. Aby spróbować ponownie, wyłącz i włącz sterowanie albo zapisz ustawienia ([4.10](#obieg-mieszany-przez-kocioł)) |
| Teraz nie można ustawiać obiegu mieszanego przez kocioł | encje obiegu 2 są niedostępne albo kocioł nie potwierdził, że ma drugi obieg. Zapisywane jest tylko jego „wyłącz”, a obieg 1 działa dalej. Zgłaszane po 3 minutach. Wtyczka sama zacznie ustawiać obieg, gdy encje wrócą, a kocioł potwierdzi, że go ma ([4.10](#obieg-mieszany-przez-kocioł)) |
| Obieg mieszany przez kocioł nie jest grzany (4 warianty: z radą dla modułu, który zgłosił 0, albo bez niej; raport modułu potwierdzony albo nie) | moduł mieszający EMS-ESP: nic nie przejmuje obiegu, więc zostaje przy najniższej temperaturze wody z włączoną pompą, a jego podłoga albo grzejniki nie są grzane. Dopóki moduł nie zgłosi tej temperatury, woda kotła nie przekracza najwyższej temperatury tego obiegu. Warianty „nie mogła potwierdzić” każą ustawić moduł samemu: najniższą wodę i włączoną pompę. Warianty z 0 każą odpowiedzieć „Nie” na pytanie, czy polecenie pompy niesie zadaną temperaturę, gdy moduł nie pokazuje wody przy wyłączonej pompie; zapis ustawień próbuje ponownie. Sprawdź moduł i jego encje, potem wyłącz i włącz sterowanie |
| Nie udało się jeszcze oddać obiegu mieszanego przez kocioł | urządzenie obiegu 2 może trzymać ostatnią wodę ustawioną przez wtyczkę albo pompa modułu mieszającego może zostać wyłączona. Wtyczka sama próbuje ponownie, do modułu zapisuje najniższą wodę najwyżej trzy razy. Ustaw obieg na urządzeniu samodzielnie — najniższą wodę i włączoną pompę modułu — i potwierdź; także gdy urządzenia nie ma już na dobre |
| Brak oznak, że kocioł grzeje | grzanie włączone od 30 minut, gdy pokój woła (nie jest oceniane podczas poboru ciepłej wody i przez 2 minuty po nim), bez płomienia i wzrostu zasilania, a woda poniżej nastawy ([6.5](#65-brak-oznak-że-kocioł-grzeje)). Sprawdź blokadę kotła, tryb letni, grzanie wyłączone na panelu albo w aplikacji producenta i gaz. Sterowanie działa dalej, bez oddania |
| Sterowanie czeka na potwierdzenie z bramki | nastawa c.o. odebrana przez kocioł (wybrana w **Ogrzewanie**; na bramce jej „Control setpoint 1”) od 5 minut nie ma wartości. Bez niej wtyczka nigdy nie zobaczyłaby, że oddanie dotarło, więc nie przejmuje kotła |
| Ustawień sterowania nie da się użyć | sterowanie jest wyłączone, a monitor działa dalej; dziennik podaje ustawienie. Ustaw sterowanie ponownie w ustawieniach |
| Sterowanie czeka: czy kocioł jest niskotemperaturowy, czy standardowy? | ustawienia mówią, że kocioł nie kondensuje, ale nie, jakiego jest rodzaju. Odpowiedz w formularzu zgłoszenia, z najniższą temperaturą wody z instrukcji kotła ([4.4](#44-temperatura-wody)); wcześniej zapisana wartość działa dopiero po jej potwierdzeniu. Monitorowanie trwa dalej |
| Część reakcji na alarmy nie jest już dostępna | te alarmy teraz tylko informują; wtyczka wyłącza grzanie tylko wtedy, gdy sam kocioł zgłasza usterkę, która go zatrzymuje |
| Woda kotła za niska dla zaworu mieszającego | ostrzeżenie, osobne dla każdego obiegu za zaworem mieszającym prowadzonym przez wtyczkę: jego najwyższa temperatura wody plus jego zapas (na początku 5 °C) jest wyższa niż najwyższa temperatura wody kotła albo obiegu prosto z kotła. W najzimniejsze dni temu obiegowi może zabraknąć. Podnieś to maksimum, jeśli instalacja na to pozwala, albo obniż maksimum obiegu mieszanego. Jest sprawdzane przy każdym starcie wtyczki, także po zapisie ustawień, i znika przy jej zatrzymaniu |
| Regulator zaworu mieszającego nie zejdzie dość nisko | ostrzeżenie, osobne dla każdego obiegu za zaworem mieszającym prowadzonym przez wtyczkę, którego regulator ma najniższą temperaturę powyżej najwyższej temperatury wody obiegu. Pojawia się po minucie przy włączonym sterowaniu. Wtyczka nie może więc ustawić tam temperatury obiegu ani zamknąć przez niego zaworu; najwyżej prosi o najniższą wartość regulatora. Gdy woda zmieszana zrobi się za gorąca albo zniknie jej czujnik, a regulator chce więcej niż ta najwyższa wartość, woda kotła jest zamiast tego trzymana na tej najwyższej wartości, więc grzejniki na tym samym kotle też dostają chłodniejszą wodę. Popraw zakres regulatora, by przyjmował wartości poniżej najwyższej temperatury wody, i sprawdź, na jaką temperaturę jest ustawiony. Znika samo |
| Ustaw regulator zaworu mieszającego ręcznie | regulator zaworu mieszającego, który wtyczka trzymała, a jego oddanie się nie udało albo nie zostało zrobione, i wtyczka już nim nie steruje. Wtyczka nic tam teraz nie zapisuje. Ustaw regulator na temperaturę ze zgłoszenia albo na inną, odpowiednią dla jego obiegu. Podana temperatura to ta sprzed sterowania, nigdy wyższa niż najwyższa temperatura wody obiegu. Gdy nie jest znana, na przykład dla zaworu trzymanego przez wcześniejszą wersję, zgłoszenie prosi o temperaturę odpowiednią dla obiegu, nigdy wyższą niż najwyższa, jaką mogą dostać podłoga albo grzejniki. Jest jedno zgłoszenie na zawór i zostaje, aż je potwierdzisz. Po restarcie wraca tylko wtedy, gdy je utracono, na przykład przez zanik prądu, zanim Home Assistant je zapisał. Znika też samo, gdy obieg przejmie zawór z powrotem |
| Zamknij zawór mieszający ręcznie | to samo dla zaworu prowadzonego położeniem: może zostać częściowo otwarty, bez niczego, co go reguluje, a obieg za nim, na przykład podłoga, może dostać za gorącą wodę; chroni go tylko jego własny ogranicznik temperatury. Zamknij go ręcznie albo oddaj pod własny regulator, potem potwierdź w zgłoszeniu. Jest jedno zgłoszenie na zawór i zostaje, aż je potwierdzisz. Po restarcie wraca tylko wtedy, gdy je utracono, na przykład przez zanik prądu, zanim Home Assistant je zapisał |

**Nie udało się jeszcze oddać kotła**, w całości:

- Jeśli przywróciłeś kotłu własne sterowanie ręcznie albo urządzenia nie ma już na dobre,
  potwierdź w zgłoszeniu. Wtyczka przestanie ponawiać, zapomni, co była winna, a ustawienia
  przyjmą inne urządzenie.
- Jeśli od przejęcia kotła zmieniłeś w ustawieniach połączenie albo jego urządzenia, oddanie i
  tak idzie do urządzenia, przez które kocioł przejęto. W takim razie sterowanie przejmie kocioł
  przez nowe ustawienia dopiero, gdy oddanie się uda albo je potwierdzisz (**Stan sterowania**:
  **Najpierw oddanie kotła przez połączenie użyte przy przejęciu**).
- Tuż po restarcie albo przeładowaniu zgłoszenie może się pokazać na około minutę, gdy
  urządzenie kotła nie potwierdziło oddania przed końcem zatrzymania. Znika samo, gdy oddanie
  zostanie potwierdzone albo sterowanie znów przejmie kocioł, a dziennik pokazuje przy
  zatrzymaniu **Oddanie kotła wysłane, jeszcze niepotwierdzone**.

**Sterowanie** podaje też odpowiedzi z kreatora, które zostawiają sterowanie wyłączone: tylko
monitorowanie, sterowanie albo topologia niepasujące do połączenia kotła, a przy ESPHome
niepotwierdzony bezpieczny start. Podaje też:

- połączenie z kotłem, którego nie opisuje żaden sprawdzony plik urządzenia wtyczki: to
  połączenie zostaje przy samym monitorowaniu do aktualizacji wtyczki (§7.5)
- encję, którą sterowanie zapisuje lub czyta, a która jest też jedną z Twoich encji ciepłej wody
  ([4.8](#48-ciepła-woda)): sterowanie zostaje wyłączone, dopóki nie wybierzesz osobnej encji dla
  każdej roli
- odczyt zwrotny, który ma inną rolę w ustawieniach — czujnik obiegu, pogodę, pomocnika albo
  progi VT, inną encję sterowania ([12.4](#124-ogrzewanie)): sterowanie zostaje wyłączone,
  dopóki nie wybierzesz osobnej encji dla każdej roli

Dla obiegu za zaworem mieszającym prowadzonym przez wtyczkę ([4.10](#obieg-za-zaworem-mieszającym))
sterowanie podaje:

- brak ustawienia — najwyższej temperatury wody, wody obiegu, czujnika wody zmieszanej albo
  encji zaworu (`mixing_incomplete`)
- jego encję w innej roli — zasilania kotła, innego obiegu, pokoju albo encji, w której pisze
  sterowanie (`mixing_entity_in_two_roles`)
- taki obieg na przekaźniku, który nie ustala temperatury wody (`mixing_on_relay`)
- podłogę w nim bez potwierdzonego ogranicznika bezpieczeństwa
  (`mixing_floor_limiter_not_confirmed`)

Sterowanie zostaje wyłączone, dopóki każdej z tych rzeczy nie poprawisz w formularzu obiegu;
monitor działa dalej.

Dla obiegów z własną wodą sterowanie podaje też, zawsze z nazwą obiegu:

- nie ustawiono żadnego obiegu grzewczego (`one_direct_circuit_only`)
- kilka obiegów prosto z kotła i nie podano, jakiej wody potrzebuje każdy
  (`circuits_water_not_answered`)
- własna woda obiegu nie jest w pełni ustawiona: krzywa bez nachylenia albo stała temperatura
  bez wartości (`circuit_water_incomplete`)
- podłoga na obiegu bez mieszacza bez najwyższej temperatury wody albo bez odpowiedzi, czy
  zasila podłogę (`underfloor_not_answered`)

Dla obiegu mieszanego przez kocioł ([4.10](#obieg-mieszany-przez-kocioł)), każde z własnym
powodem:

- bramka OpenTherm nie potrafi jeszcze ustawiać drugiego obiegu
  (`second_circuit_gateway_faulty`)
- połączenie nie potrafi go ustawiać: DIYLess, własny moduł kotła, encja, którą wybierasz,
  przekaźnik (`second_circuit_not_settable`)
- nie podano, czy obieg prowadzi regulator kotła (`second_circuit_control_unit_not_answered`),
  albo go prowadzi (`second_circuit_control_unit`): wpisz go jako **Sterowany przez inną
  automatykę**
- brakuje encji obiegu albo któraś nie pasuje (`second_circuit_entities`)
- nie podano, czy zasila podłogę (`second_circuit_floor_not_answered`), albo podłoga bez
  najwyższej temperatury wody (`second_circuit_without_max_flow`)
- więcej niż jeden taki obieg (`second_circuit_two`)

Awaria podczas pracy sterowania oddaje sam obieg 2 i niczego innego nie blokuje. Kocioł, który nie
mówi, że ma drugi obieg, też niczego nie blokuje ([4.10](#obieg-mieszany-przez-kocioł)).

### 7.3 Strefy

| Alarm | Znaczenie |
|---|---|
| Sterowanie: oddane, a w pomieszczeniu grozi mróz | pokój poniżej 5 °C, a nic nie grzeje: ochrona przed mrozem zależy od własnej ochrony kotła |
| Sterowanie: żadna strefa nie odpowiada | żadna strefa nie jest znana: nic nie może poprosić o ciepło |
| Sterowanie: decyzja VT nieznana | pomocnik VT nie jest ani włączony, ani wyłączony: nic nie może poprosić o ciepło |
| VT nie dostaje nic nowego z czujnika zewnętrznego | ostrzeżenie: zegar zewnętrzny VT dla pokoju na przełącznikach lub zaworach jest stary. Albo czujnika nie ma od połowy opóźnienia bezpieczeństwa VT, a pokój prosi o dużo ciepła, albo VT już ograniczył taki pokój do niskiego udziału. Atrybuty `sensors`, `silent_since` i `rooms_held` podają czujniki, od kiedy milczą i pokoje ograniczone przez VT. Tylko informacja ([4.11](#411-obok-algorytmów-stref-vt)) |

| Zgłoszenie | Znaczenie i co zrobić |
|---|---|
| Versatile Thermostat nie odpowiada (3 warianty) | żaden pokój nie odpowiada, więc nic nie może poprosić o ciepło. Sprawdź, czy VT jest załadowany, jego termostaty włączone i czy to te z ustawień wtyczki |
| Decyzja Versatile Thermostat nie jest znana (2 warianty) | pomocnik, którego przełącza kocioł centralny VT, od dziesięciu minut nie jest ani włączony, ani wyłączony: wtyczka trzyma grzanie wyłączone albo oddaje kocioł jego termostatowi lub własnemu regulatorowi pokojowemu. Sprawdź, czy pomocnik istnieje i czy kocioł centralny VT go przełącza |
| Kocioł centralny Versatile Thermostat przełącza coś innego niż pomocnika | jego polecenia mają przełączać tylko pomocnika wybranego we wtyczce: polecenie włączenia go włącza, polecenie wyłączenia go wyłącza. Kotłem nigdy nie mogą sterować dwa sterowniki, więc sterowanie czeka. Jeśli to, co przełącza, jest przekaźnikiem kotła, wybierz go jako przekaźnik w ustawieniach sterowania wtyczki |
| Ustaw progi wezwania ciepła w Versatile Thermostat | po aktualizacji: własne ustawienia wtyczki do wezwania ciepła zniknęły, a zgłoszenie podaje twoje. Ustaw w VT próg liczby urządzeń, próg mocy i opóźnienie włączenia; VT nie ma progu otwarcia zaworu |
| Odcięcie zewnętrzne działa od … | po aktualizacji, przy włączonym sterowaniu: centralne ogrzewanie zostaje teraz wyłączone powyżej progu. Zatwierdź je albo zmień próg lub wyłącz opcję w **Trybie sterowania** ([Odcięcie zewnętrzne](#odcięcie-zewnętrzne)) |
| Ustawień odcięcia zewnętrznego nie da się użyć | zapisany próg, pasmo lub przełącznik jest nieużyteczny: odcięcie jest wyłączone, a sterowanie działa jak dotąd. Ustaw odcięcie ponownie w **Trybie sterowania**; zapis usuwa zgłoszenie |
| Ochrona przed mrozem należy teraz tylko do Versatile Thermostat | po aktualizacji: daj każdemu termostatowi preset ochrony przed mrozem w VT albo użyj trybu centralnego VT „Frost protection” i zostaw oba polecenia kotła centralnego VT na pomocniku. „Stopped” w VT nie grzeje niczego, nawet przeciw mrozowi |
| Obieg grzewczy … nie ma pomieszczeń | jedno zgłoszenie na obieg, przy kilku obiegach: wtyczka nie wie, kiedy potrzebuje ciepła, i nie pokazuje dla niego pomieszczenia krytycznego. Dodaj jego pomieszczenia albo usuń obieg |
| Ogrzewanie podłogowe bez limitu temperatury wody | podłogówka bez mieszacza bez najwyższej temperatury wody: sterowanie zostaje wyłączone. Wpisz limit podłogi od instalatora albo z jej instrukcji ([4.10](#410-obiegi-i-strefy)); ogranicza on tylko to, co wysyła wtyczka, więc załóż osobny ogranicznik temperatury na zasilaniu podłogi |
| Podłogówka bez mieszacza: brak odpowiedzi | obieg bez mieszacza — prosto z kotła, prowadzony przez inną automatykę bez mieszacza albo mieszany przez kocioł — którego ustawienia nie mówią, czy zasila pętle podłogowe bez własnego mieszacza: sterowanie zostaje wyłączone. Odpowiedz „Tak” albo „Nie” w ustawieniach każdego obiegu; przy „Tak” wpisz jego najwyższą temperaturę wody |
| VT nie dostaje nic nowego z czujnika zewnętrznego: pokoje mogą wychłodnąć | alarm wyżej, jako zgłoszenie w Naprawach. Podaje czujnik, od kiedy VT nie ma nowej wartości, i pokoje ograniczone dotąd przez VT. Sprawdź czujnik, jego baterię i łączność. Jeśli działa, a tylko jego wartość stoi w miejscu, ustaw dłuższe opóźnienie bezpieczeństwa w ustawieniach zaawansowanych VT; czujnik, który naprawdę się zepsuł, zostanie wtedy zauważony później. Znika najpóźniej wraz z następną nową wartością czujnika. Zgłoszenie „Brak temperatury zewnętrznej” obok dotyczy wody grzewczej |
| Versatile Thermostat nic nie podaje o niektórych pokojach | od 10 minut VT nic nie podaje o wymienionych pokojach, gdy znany jest co najmniej jeden inny pokój (gdy nie znany jest żaden, stoi samo zgłoszenie wyżej). Wtyczka traktuje je jak pokoje, które nie wzywają, więc woda jest ustawiana tylko pod pozostałe pokoje: gdy grzeje tylko podłoga, może być chłodniejsza, niż potrzebują grzejniki. Niczego nie zmienia w kotle. Sprawdź, czy te termostaty są załadowane i włączone; zgłoszenie znika samo, gdy odpowiedzą albo znikną. Jeśli to celowe, odznacz **Używany przez kocioł centralny** przy tym termostacie w VT, a potem oznacz go **Celowo poza kotłem** w jego obiegu. Nie pojawia się podczas startu Home Assistanta, w pierwszych minutach wtyczki ani dla pokoju oznaczonego jako celowo poza kotłem |
| Krótkie cykle w Versatile Thermostat dla …: dużo startów kotła | jedno zgłoszenie na pokój: ustaw w VT cykl pokoju na co najmniej podaną liczbę minut (10 dla gazu, 20 dla oleju), a minimalny czas włączenia w VT na co najmniej podaną liczbę sekund (60, 240) — dlaczego: [4.3](#43-kiedy-grzanie-się-włącza-i-wyłącza). Wtyczka niczego w VT nie zmienia |
| Versatile Thermostat jest za stary dla wtyczki | starszy niż najstarsza wersja obsługiwana przez wtyczkę albo nie może załadować jej menedżera funkcji: VT nie może przekazać swoich termostatów. Zaktualizuj VT; do tego czasu sterowanie jest zablokowane |
| Przeładuj raz Versatile Thermostat | przy pierwszej instalacji, gdy VT działa: uruchom ponownie Home Assistant albo przeładuj wpisy VT; do tego czasu wtyczka nie zna żadnego pokoju. Jego „Zatwierdź” sprawdza ponownie; zgłoszenie znika też samo, gdy tylko przyjdzie pierwszy termostat |
| Kocioł centralny Versatile Thermostat pomija … | jedno zgłoszenie na termostat: nigdy nie włączy kotła. Zaznacz w VT „Używane przez kocioł centralny”, jeśli ten kocioł grzeje jego pokój. Termostat pominięty celowo (obejście) oznacz przez **Napraw** w jego zgłoszeniu albo w formularzu jego obiegu (§4.10). Taki termostat dostaje wodę swojego obiegu, nigdy nie prosi o ciepło i nie jest już wymieniany, a ustawienia obiegu pozwalają to cofnąć. Termostat nadrzędny nad innymi termostatami VT nigdy nie jest wymieniany |
| Pokój … nigdy sam nie wezwie kotła | jedno zgłoszenie na pokój: kocioł centralny VT nigdy nie wzywa kotła dla samego tego pokoju: dostaje on ciepło tylko wtedy, gdy woła inny pokój. Zgłoszenie podaje pokój i jego encję oraz czas, przez jaki czekał przy pełnym zapotrzebowaniu w ostatnich 7 dniach, gdy kocioł nie był wzywany (bez opóźnienia aktywacji VT). Podaje też oba progi VT oraz moc i urządzenia pokoju w VT. Pojawia się, gdy pokój czekał 3 godziny w tym tygodniu, tylko przy obu wskazanych progach VT, i znika, gdy pokój może sam wezwać kocioł. Wtyczka niczego nie zmienia w VT: obniż tam próg albo pozwól temu pokojowi grzać razem z innymi ([4.3](#pokoje-które-same-nie-wezwą-kotła)) |
| Obieg prosi o ciepło od doby bez przerwy | encja **Obieg prosi o ciepło** jakiegoś obiegu pokazuje włączenie bez przerwy od ponad 24 godzin; czas, gdy była niedostępna, nie jest przerwą. Zgłoszenie wymienia każdy taki obieg i jego encję. Kocioł dalej grzeje dla tego obiegu: wtyczka niczego nie zmienia. To pewnie automatyzacja, która nigdy nie wyłącza tej encji, albo encja, która znaczy coś innego: sprawdź automatyzację albo wybierz inną encję w ustawieniach obiegu. Zgłoszenie znika, gdy encja pokaże wyłączenie |

„3 warianty”: kocioł nie grzeje albo wrócił do własnego sterowania (swojego termostatu lub
własnego regulatora pokojowego), albo wtyczka tylko monitoruje.

### 7.4 Łączność

Gdy „Sygnały” są wyłączone, ich atrybuty wskazują sygnał, z którym jest problem.

| Alarm | Znaczenie |
|---|---|
| Sygnały | włączony (połączono), gdy płomień i zasilanie albo przekaźnik są znane i świeże |
| Sterowanie: utracono dane kotła | płomień albo zasilanie nieświeże przez 5 minut w ciągu 10; kocioł oddany |
| Sterowanie: przekaźnik poza zasięgiem | przekaźnik niedostępny przez 5 minut; bez oddania sterowania |
| Problem z czujnikiem zewnętrznym | czujnik zewnętrzny utknął, mocno odbiega od encji pogody albo pokazuje wartość samej encji pogody |
| Sterowanie: czujnik zewnętrzny pominięty | włączony, gdy wtyczka trzyma czujnik zewnętrzny pominięty jako zawieszony albo pokazujący zbyt ciepło; sterowanie używa zamiast niego encji pogody albo wartości awaryjnej. Atrybuty `reason` (zawieszony albo zbyt ciepło) i `since` mówią, dlaczego i od kiedy. Nie włącza się dla czujnika pokazującego zimniej niż encja pogody: ten jest używany |

| Zgłoszenie | Znaczenie i co zrobić |
|---|---|
| Utracono dane kotła: sterowanie go oddało | płomień albo zasilanie nieświeże przez 5 minut w ciągu 10: bez świeżych danych nic nie jest zapisywane. Sprawdź urządzenie, jego łącze oraz encje płomienia i zasilania; sterowanie wraca, gdy dane są świeże przez minutę |
| Przekaźnik jest nieosiągalny (4 warianty) | poza zasięgiem od 5 minut. Wtyczka wyśle polecenie ponownie, gdy wróci; w tym czasie możesz go przełączyć w jego własnej aplikacji albo stronie. Do tego czasu zostaje, jak był, albo robi to, co mówią jego własne ustawienia po zaniku zasilania. Każdy wariant podaje, co zadeklarowałeś: wyłączony (kocioł czeka wyłączony), włączony albo ostatni stan (kocioł może grzać bez sterowania) albo nieznane |
| Przekaźnik nie przyjmuje polecenia | trzy próby w tej sesji się nie udały: sterowanie stoi, dopóki go nie wyłączysz i nie włączysz, a wtyczka spróbuje znowu, gdy sterowanie następnym razem przejmie kocioł. W wariancie „wyłącz” kocioł może dalej grzać |
| Przekaźnik przestał przyjmować polecenia (dwa warianty) | od około 15 minut — trzech sprawdzeń — nie pokazał żadnego polecenia wtyczki. Nie jest „włączony”: dom nie jest ogrzewany, także przeciw mrozowi; wtyczka wysyła „włącz” ponownie przy każdym sprawdzeniu. Nie jest „wyłączony”: kocioł może dalej grzać, a sterowanie staje; przekaźnik ustawiono raz w jego stan po oddaniu sterowania, na którym też nie można polegać |
| Coś innego przełącza przekaźnik: sterowanie się wycofało | automatyzacja, jego przycisk, człowiek albo restarty, których nie zgłasza. Wtyczka raz ustawiła go w stan po oddaniu sterowania i zostawia w spokoju. Podaj jego stan po zaniku zasilania i wyłącznik czasowy, potem potwierdź **Przywróć sterowanie** w naprawie (albo wyłącz i włącz sterowanie) |
| Przekaźnik sam wyłącza się co kilka minut: sterowanie się wycofało | jego własny wyłącznik czasowy (auto-off, „inching”) albo automatyzacja; tak krótki czas za każdym razem uruchamia kocioł, więc przy czwartym razie w ciągu doby wtyczka się wycofuje. Ustaw wyłącznik na co najmniej 30 min albo go wyłącz i podaj to |
| Sterowanie zatrzymane: przekaźnik nie przyjmuje „wyłącz”, Sterowanie zatrzymane: przekaźnik nie przyjmuje „włącz” | od początku sesji; przekaźnik ustawiono raz w jego stan po oddaniu sterowania, na którym też nie można polegać, a monitor działa dalej. Sprawdź go, potem potwierdź **Przywróć sterowanie** w naprawie (albo wyłącz i włącz sterowanie) |
| Sterowanie zatrzymane: przekaźnik przestał przyjmować „wyłącz” | to samo, gdy wcześniej w tej sesji przyjmował polecenia |
| Przekaźnik raz po raz wyłącza się po stałym czasie od „włącz” | gdy jego wyłącznik czasowy to „Nie wiem”: jego własny wyłącznik albo automatyzacja, na przykład „maksymalny czas pracy”, które wyglądają tak samo. Wtyczka od razu włącza go znowu, przestaje to liczyć i powtarza „włącz” co najmniej co połowę tego czasu. Odczytaj długość wyłącznika we własnych ustawieniach przekaźnika i podaj ją albo zmień automatyzację |
| Kocioł nie grzeje, gdy sterowanie jest wyłączone | przekaźnik spoczywa wyłączony, gdy pomieszczenia proszą o ciepło albo grozi im mróz: włącz sterowanie, zmień stan przekaźnika po oddaniu sterowania albo przełącz przekaźnik w jego własnej aplikacji |
| Podaj, co jest podłączone do zacisków termostatu bramki | odpowiedz w **Interfejs kotła**; bez termostatu kocioł w tym czasie nie grzeje |
| Termostat ścienny utrzymałby w domu chłód po oddaniu sterowania | jego ustawienie jest poniżej 18 °C, najniższej temperatury, jaką WHO zaleca w domu w sezonie grzewczym: podnieś je |
| Termostat ścienny nie podaje nastawy | sprawdź jego ustawienie i program oraz to, czy jego nastawa, wybrana w **Termostat przewodowy**, raportuje |
| Encja używana przez wtyczkę zniknęła | wybierz inną w ustawieniach; do tego czasu wtyczka działa bez niej |
| Czujnik ESPHome … nie powtarza niezmienionych wartości | jedno zgłoszenie na czujnik. Home Assistant zapisuje czujnik ESPHome tylko przy zmianie, chyba że ESP wysyła go z `force_update: true`; bez tego stałej wartości nie da się odróżnić od zamrożonej, a czujnik jest oceniany tylko po dostępności. Dodaj mu `force_update: true` w ESP |
| C.w.u. aktywna jest włączona od godzin | **Ciepła woda użytkowa (c.w.u.) aktywna** pokazuje włączenie bez przerwy przez ponad 2 godziny, dłużej niż jakikolwiek prawdziwy pobór: pewnie wybrano dla niej **Ciepłą wodę włączoną** albo czujnik się zawiesił. Dopóki nie pokaże wyłączenia, sterowanie nie bierze tego za ciepłą wodę: znowu ocenia odczyt zwrotny kotła ([4.8](#48-ciepła-woda)). Wybierz własny sygnał kotła „c.w.u. aktywna” |
| C.o. aktywne pozostaje wyłączone, choć kocioł pali | płomień palił się bez przerwy przez ponad 2 godziny, gdy **C.o. aktywne** pokazywało wyłączenie, a żaden sygnał ciepłej wody tego nie wyjaśniał: pewnie encja, której kocioł nigdy nie ustawia, albo zawieszony czujnik. Sterowanie nie bierze takiego palenia za ciepłą wodę; zgłoszenie znika, gdy c.o. aktywne pokaże włączenie. Sprawdź je albo je wyczyść |
| Temperatury zasilania i powrotu wyglądają na zamienione | gdy kocioł grzał, powrót pokazywał o ponad 5 °C więcej niż zasilanie przez ponad godzinę palenia w ostatniej dobie, a zasilanie w tym czasie nigdy nie było o ponad 5 °C wyżej. Gdy kocioł grzeje, woda wychodząca z niego nigdy nie jest chłodniejsza od wracającej; własne czujniki kotła mogą się różnić o najwyżej 4 °C (producent podaje ±2 °C dla każdego). Pierwsze 10 minut każdego palenia, ciepła woda i 2 minuty po niej nie są oceniane. Te dwie encje są pewnie zamienione albo encja powrotu mierzy coś innego: sprawdź **Temperatura zasilania** i **Temperatura powrotu** w części **Ogrzewanie** oraz to, gdzie siedzą czujniki. Wtyczka niczego nie zmienia; zgłoszenie znika, gdy zasilanie pokaże o ponad 5 °C więcej niż powrót, kiedy kocioł grzeje |
| Czujnik zewnętrzny pokazuje temperaturę jak w pokoju | w ostatniej dobie prawie cały czas (95 %) czujnik zewnętrzny trzymał się w granicach 3 °C od średniej temperatury pokoi i nie schodził poniżej 15,5 °C, a dom prosił o ciepło przez co najmniej 6 godzin. Powyżej około 15,5 °C na dworze dom nie potrzebuje ogrzewania (podstawa brytyjskich stopniodni), więc prawdziwy czujnik zewnętrzny pokazałby zimniej. To pewnie czujnik wewnętrzny: sprawdź **Czujnik temperatury zewnętrznej** w części **Ogrzewanie** oraz to, czy wisi na zewnątrz, w cieniu. Wtyczka niczego nie zmienia; doba bez prośby o ciepło zostawia zgłoszenie, a znika ono, gdy odczyty wyjdą poza zakres pokoi |
| Czujnik zewnętrzny pokazuje temperaturę jak w pokoju, daleko od pogody | to samo w zakresie pokoi, a encja pogody pokazywała średnio przez dobę o ponad 6 °C inaczej — to własna granica wtyczki dla czujnika odbiegającego od pogody. Czujnik wewnętrzny albo encja pogody dla innego miejsca: sprawdź oba. Dopóki czujnik pokazuje dużo cieplej niż encja pogody, krzywa grzania już używa w jego miejsce encji pogody. Zgłoszenie znika, gdy odczyty wyjdą poza zakres pokoi albo zbliżą się do pogody na mniej niż 6 °C |

### 7.5 Monitor i sama wtyczka

| Zgłoszenie | Znaczenie i co zrobić |
|---|---|
| Monitor wtyczki stale zawodzi: sterowanie oddało kocioł | od 5 minut, błąd we wtyczce (jest w dzienniku). Sterowanie wraca samo, gdy monitor znów działa |
| Monitor wtyczki przez chwilę zawodził; sterowanie wróciło | jeśli się powtarza, zgłoś to razem z dziennikiem |
| Wtyczka nie wystartowała: dom nie jest ogrzewany | tutaj oddanie zatrzymuje grzanie (bramka bez termostatu, wartość oddania, która zatrzymuje grzanie, albo przekaźnik spoczynkowo „wył.”). Przeczytaj błąd wpisu w Ustawienia → Urządzenia oraz usługi, popraw go i przeładuj wpis; w tym czasie ogrzewaj w inny sposób |
| Wtyczka nie wystartowała: dom może nie być ogrzewany | nie da się odczytać jej ustawień, więc nie wie, co kocioł robi bez niej. Przeczytaj błąd, popraw go i przeładuj wpis; sprawdź kocioł |
| Nie udało się odczytać pamięci wtyczki o kotle | plik, w którym wtyczka pamięta, czy trzyma kocioł, zniknął albo jest uszkodzony. Najpierw oddaje kocioł, jeśli pozwalają na to jej ustawienia; zgłoszenie znika, gdy kocioł pokaże to oddanie, a potem sterowanie działa jak zwykle |
| Wtyczka nie może zapisać swojej pamięci o kotle | pełny dysk albo pamięć tylko do odczytu (błąd jest w dzienniku). Sterowanie nie przejmuje kotła, bo restart mógłby zapomnieć, co zapisało; wtyczka próbuje co minutę, a sterowanie wraca, gdy zapis działa przez kilka minut |
| Kocioł może nadal trzymać wartość ze Smart Boiler | oddaj kocioł ręcznie: ustaw na nowo encję nastawy albo wyczyść nadpisania bramki |
| Ciepła woda i ogrzewanie mogą być źle rozdzielone | gaz liczony jako ciepła woda zmienia się z temperaturą zewnętrzną, a ciepłej wody używa się mniej więcej tyle samo przez cały rok. Dlatego część paleń na ogrzewanie może być liczona jako ciepła woda albo odwrotnie. Straty ciepła budynku i gaz na stopniodzień mają ten sam błąd. Sprawdź sygnały ciepłej wody i ogrzewania. Tylko informacja; znika, gdy gaz na ciepłą wodę przestanie iść za pogodą |
| Ograniczenie modulacji może nadal hamować kocioł | wcześniejsza wersja mogła zostawić ograniczenie, a wtyczka już go nie zdejmuje ([4.13](#413-ograniczenie-modulacji-zostawione-przez-wcześniejszą-wersję)). W OpenTherm Gateway wyczyść nadpisanie (akcja „Set maximum modulation”, poziom −1) albo wyłącz i włącz bramkę; w innych urządzeniach ustaw maksymalną modulację z powrotem na własną wartość, zwykle 100 %. Potem zignoruj komunikat |
| Plik urządzenia wtyczki nie przeszedł sprawdzenia | plik dostarczony z wtyczką, który mówi, co potrafi połączenie z kotłem, nie przeszedł sprawdzenia. Połączenia, które opisuje, zostają przy samym monitorowaniu, dopóki aktualizacja wtyczki nie naprawi pliku: sterowanie dla nich nie działa, a tam, gdzie działało, oddało kocioł. **Tryb sterowania** zachowuje zapisany tryb, z uwagą, że sterowanie czeka na plik urządzenia; nadal możesz tam wyłączyć sterowanie, a zapis zachowuje tryb. Gdy plik zostanie naprawiony, sterowanie wróci tak, jak je zostawiono. Zaktualizuj wtyczkę albo zainstaluj ją ponownie; jeśli komunikat zostanie, napisz do autora wtyczki |
| Brakuje plików urządzeń wtyczki | folder plików urządzeń wtyczki nie ma żadnego pliku albo ma ich mniej, niż jest dostarczanych z wtyczką — aktualizacja mogła zostać przerwana w połowie. Komunikat podaje folder i połączenia, których żaden plik tam nie opisuje: zostają przy samym monitorowaniu, dopóki ich pliki nie wrócą, sterowanie nie jest dla nich dostępne, a tam, gdzie działało, oddało kocioł. Zaktualizuj wtyczkę albo zainstaluj ją ponownie; jeśli komunikat zostanie, napisz do autora wtyczki |
| Konfiguracja Smart Boiler nie jest skończona | sekcje zostawione na później działają z wartościami domyślnymi, a sterowanie zostaje wyłączone tam, gdzie są potrzebne: potwierdź każdą w ustawieniach i wybierz **Zapisz i zakończ**. Pomieszczenia obiegu można wybrać, gdy Versatile Thermostat je przekaże |
| Zadana ciepłej wody nie wróciła jeszcze do swojej wartości | po aktualizacji: dawne wbudowane „grzej wodę teraz” wtyczki zostawiło zadaną ciepłej wody podniesioną. Potem, przy pierwszym starcie po aktualizacji, jedyny zapis nie przywrócił zadanej tak, by kocioł potwierdził ją w ciągu 2 minut — albo Twoja encja była niedostępna przez 5 minut, albo stary przebieg wykorzystał już swoje 3 próby. Zgłoszenie podaje Twoją encję i wartość w jednostce encji. Ustaw ją sam, tam albo w kotle; nic więcej nie jest zapisywane, a zgłoszenie znika, gdy wartość wróci |
| Zadana ciepłej wody może być nadal podniesiona | integrację usunięto, zanim zadana podniesiona przez dawne wbudowane „grzej wodę teraz” wróciła: ustaw sam podaną wartość |

„Kocioł może nadal trzymać wartość” i „może być nadal podniesiona” pojawiają się, gdy integracja
została usunięta, zanim zdążyła po sobie posprzątać.

<a id="state-diagram"></a>

## 8. Diagram stanów sterowania

Diagram pokazuje stany, przez które przechodzi sterowanie, i to, co przenosi je z jednego do
drugiego. Odpowiada tabeli „How control resumes” w
[`docs/pl/specification/scope.md`, §7](../specification/scope.md#7-funkcje-według-etapów) oraz części
[Jak sterowanie wraca](#67-jak-sterowanie-wraca) wyżej.

```mermaid
stateDiagram-v2
    state "Tylko monitorowanie (sterowanie wyłączone)" as Monitoring
    state "Sterowanie włączone, niedozwolone albo czeka na dane" as Waiting
    state "Kocioł oddany, wraca samo" as HandedBack
    state "Zatrzask, kocioł oddany" as Latched
    state "Sterowanie" as Controlling

    [*] --> Monitoring
    Monitoring --> Waiting: włączasz sterowanie
    Waiting --> Controlling: brak blokad, okres rozpoznania minął

    state Controlling {
        state "Postój (grzanie wyłączone)" as Idle
        state "Grzanie" as Heating
        state "Nastawa awaryjna" as Fallback
        state "Usterka kotła: grzanie wyłączone" as BoilerFault
        [*] --> Idle
        Idle --> Heating: pomocnik VT włączony albo obieg prosi o ciepło
        Heating --> Idle: zapotrzebowanie zniknęło
        Idle --> Fallback: ciepło wymagane, temperatura zewnętrzna nieznana
        Heating --> Fallback: temperatura zewnętrzna utracona
        Fallback --> Heating: temperatura zewnętrzna wróciła
        Fallback --> Idle: zapotrzebowanie zniknęło
        Idle --> BoilerFault: kocioł zgłasza usterkę
        Heating --> BoilerFault: kocioł zgłasza usterkę
        Fallback --> BoilerFault: kocioł zgłasza usterkę
        BoilerFault --> Idle: usterka ustąpiła, nikt nie woła
        BoilerFault --> Heating: usterka ustąpiła, ciepło nadal potrzebne
    }

    Controlling --> HandedBack: utrata łączności, brak odpowiedzi stref, monitor zawodzi
    Controlling --> Waiting: blokada (nic nie jest zapisywane, kocioł oddany raz)
    HandedBack --> Controlling: przyczyna zniknęła
    Controlling --> Latched: inny sterownik, zignorowane wyłącz albo włącz grzanie
    Controlling --> Latched: alarm ustawiony na oddanie kotła, błąd wewnętrzny
    Latched --> Controlling: potwierdzasz Przywróć sterowanie w naprawie
    Controlling --> Monitoring: wyłączasz sterowanie, oddanie kotła
    HandedBack --> Monitoring: wyłączasz sterowanie
    Latched --> Monitoring: wyłączasz sterowanie, potem włączasz, by wróciło
    Waiting --> Monitoring: wyłączasz sterowanie
```

Uwagi do diagramu:

- Czujnik **Stan sterowania** ma osiem stanów. **Wyłączone** to „Tylko monitorowanie”.
  **Niedozwolone** to blokada (brakujące ustawienie, kocioł centralny VT nieustawiony albo
  przełączający sam kocioł, start Home Assistant): sterowanie niczego nie zapisuje i oddaje
  kocioł raz, jeśli go prowadziło. **Czeka na dane** to nieświeża łączność z kotłem, jeszcze
  nieznany odczyt zwrotny oraz okres rozpoznania po starcie. Polecenie, które wtyczka trzymała
  przed ponownym uruchomieniem, jest zachowywane albo od razu przywracane, bez czekania.
  **Oddane kotłu** to kocioł oddany własnemu sterowaniu. Wewnątrz „Sterowania” są stany
  **Postój**, **Grzanie** i **Nastawa awaryjna**.
- **Nastawa awaryjna** pojawia się, gdy ciepło jest potrzebne, a temperatura zewnętrzna jest
  nieznana (krzywa jest wtedy brana w punkcie projektowym, zobacz
  [4.4](#44-temperatura-wody)). Nigdy przy przekaźniku: tam kocioł sam ustala temperaturę wody.
- **Żadna strefa nie odpowiada** oddaje kocioł tylko tam, gdzie przejmuje działający termostat
  albo regulator pokojowy; bez niego wtyczka zamiast tego trzyma grzanie wyłączone (zobacz
  [Po ponownym uruchomieniu](#47-po-ponownym-uruchomieniu)).
- **Usterka kotła: grzanie wyłączone** to usterka samego kotła: grzanie jest wyłączone, bez
  oddania kotła i bez zatrzasku, dopóki usterka nie zniknie.
- **Przekaźnik poza zasięgiem** też nie jest narysowany: nie ma oddania sterowania, a polecenie
  jest wysyłane ponownie, gdy przekaźnik wróci.
- Nic nie przywraca zatrzasku samo. Przycisk **Przywróć sterowanie** w jego problemie robi to
  samo co wyłączenie i włączenie sterowania, w jednym kroku. Nigdy nie wymusza grzania: każda
  blokada i każdy limit oceniają następny krok.
- Wartość, którą kocioł ignoruje od początku (inna niż wyłączenie albo włączenie grzania), jest
  pomijana do końca sesji i zapisywana ponownie w następnej.

<a id="entities"></a>

## 9. Encje

Wszystkie należą do jednego urządzenia, nazwanego tak jak wpis (domyślnie „Kocioł”). Encja
monitora istnieje tylko wtedy, gdy wskazane są potrzebne jej sygnały; czujnik **Funkcje** mówi,
które są nieaktywne i dlaczego. Część jest domyślnie ukryta (*ukryta*); **Migawki prognozy** są
domyślnie wyłączone.

**Monitor**

| Encja | Co pokazuje |
|---|---|
| Starty c.o. na godzinę | starty palnika do ogrzewania, na godzinę z ostatnich 24 h; cykle, które mogły być ciepłą wodą, osobno |
| Mediana palenia c.o. | typowa długość cyklu pracy palnika przy ogrzewaniu: środkowy, a przy parzystej liczbie średnia z dwóch środkowych |
| Godziny palnika c.o. (24 h) *ukryta* | godziny pracy palnika do ogrzewania z ostatnich 24 h |
| Krótkie palenia c.o. *ukryta* | udział cykli krótszych niż długość krótkiego palenia (domyślnie 10 min); udział tych poniżej 3 minut w atrybutach |
| Udział kondensacji | udział czasu palenia c.o. z powrotem poniżej progu dla paliwa (55 °C gaz ziemny, 51 °C LPG, 47 °C olej) |
| Stopniodni (7 dni) *ukryta* | stopniodni z tygodnia, liczone od progu grzania |
| Gaz na stopniodzień | gaz na stopniodzień z ostatnich 7 dni, mierzony wskazanym licznikiem gazu, inaczej szacowany; brak w tygodniu poniżej 14 stopniodni |
| Zużycie wobec wczoraj *ukryta* | zmiana zużycia wobec dnia poprzedniego, rozbita na pogodę, ciepłą wodę, temperatury w pokojach (średnią temperaturę zadaną w pokojach) i resztę — reszta oznaczona, gdy to normalna zmienność z dnia na dzień |
| Diagnoza | w porządku, warto się przyjrzeć albo jeszcze za mało danych — z uzasadnieniem, liczbami obok niego i dniami, które każda obejmuje, liczbą dni pod sterowaniem, informacją, czy jest jeszcze wstępna i dlaczego, metodą, którą oceniono starty (`plain` albo `season`), oraz liczbą dni odczytanych sprzed początku monitorowania |
| Problemy z sygnałami | ile wskazanych sygnałów ma problem; stan każdego w atrybutach |
| Funkcje | ile funkcji jest teraz nieaktywnych i dlaczego |
| Współczynnik strat budynku, Próg grzania budynku *ukryte* | używane wartości budynku — zmierzone albo domyślne — ze źródłem; zmierzone straty z prawdopodobnym zakresem. Wartość liczy się od 21 dni grzania i zakresu ±50 % lub węższego. Do tego czasu straty pokazują wartość wstępną ze źródłem `early` albo są `unknown`, dopóki jej nie ma. W automatyzacji sprawdzaj `source`: nic nie używa wartości wstępnej. Próg zostaje na 15 °C, z własną wartością dni w `early`. Atrybuty: `heating_days`, `heating_days_needed`, `outdoor_spread`, `outdoor_spread_needed`, `waits_for` (`days`, `spread` lub `accuracy`), `accuracy` (strat w %, progu w K), `likely_range`; a gdy wyzerowanie można cofnąć, `reset_at`, `reset_days_before` i `reset_days_since` |
| Minimalna temperatura zasilania na łagodne dni | temperatura zasilania, poniżej której grzejniki nie odbiorą minimalnej mocy kotła, więc w łagodne dni kocioł raz za razem się wyłącza i włącza; wartość do rozważenia jako najniższa temperatura wody krzywej, nigdy nie ustawiana przez wtyczkę. Jej karta mówi, dlaczego teraz nic nie proponuje: policzono za mało pełnych cykli grzania, brakuje sygnału, cykle są dość długie, są za krótkie przy każdej temperaturze wody (`short_everywhere`) albo nie ma czego proponować. Ocenia ją według przedziałów nastawy wody po 2 K ([12.12](#1212-temperatura-wody-z-kotła)); atrybuty `reference` i `reference_to` (oceniany przedział), `bands` (każdy z liczbą cykli i krótkich cykli), `band_burns_needed` (20) oraz `estimate_from_power` z temperaturą zewnętrzną, przy której go odczytano, `estimate_outdoor` |
| Migawki prognozy *wyłączona* | ile zapisanych prognoz jest przechowywanych, na przyszłe wydania |
| Strefa krytyczna, obieg … | w każdym obiegu strefa, której własny regulator pracuje teraz najciężej; nigdy pokój, którego temperaturze wtyczka nie ufa, ani pokój z otwartym oknem — według jego czujnika, automatycznego wykrywania VT albo wyłączenia przez VT — ani pokój, który po zamknięciu okna jeszcze się nagrzewa, dopóki nie będzie mniej niż 0,3 °C pod nastawą (przy równo 0,3 °C pod nią nadal jej brakuje) albo nie urośnie o mniej niż 0,2 °C w 30 minut |
| Sygnały | włączony, gdy płomień i zasilanie (oraz przekaźnik) są znane i świeże |
| Problem z czujnikiem zewnętrznym *ukryty* | czujnik zewnętrzny kotła stoi albo nie zgadza się z encją pogody, albo pokazuje wartość samej encji pogody (na przykład szablon przechodzący na prognozę) |
| Długie palenie bez nagrzewania | palnik pracuje 3 h (z krótkimi przerwami) bez nagrzewania pomieszczeń, z prawdopodobną przyczyną ([7.1](#71-kocioł-i-woda)) |
| Od ostatniego zatrzymania kotła | godziny od ostatniego postoju kotła: płomień zgaszony, gdy nic nie prosiło o ciepło (wezwanie VT wyłączone albo nastawa grzania kotła nie cieplejsza niż nastawy pokoi) dłużej niż jeden okres regulacji pokoi — najdłuższy z najdłuższego cyklu VT, 10 minut i czasu blokady taktowania Twojego kotła, jeśli go podasz. Płomień zgaszony, gdy ciepło jest nadal wołane, to taktowanie kotła, nigdy zatrzymanie. 0, gdy stoi; „co najmniej”, gdy w zachowanej historii nie ma zatrzymania albo wezwanie było nieznane w przerwie, która mogła nim być; nieznane, gdy wezwanie w ogóle nie jest znane. Długi postój płomienia, gdy ciepło jest nadal wołane, nie jest oceniany osobno: przy wodzie dużo za zimnej kocioł czeka, aż jego woda ostygnie, zanim zapali się znowu, więc przerwa jest długa, choć pokoje wciąż biorą ciepło, powoli — sama długość tego nie rozstrzyga |
| Pokoje aktywne (24 h) | jaką część ostatniej doby co najmniej jeden pokój był aktywny tak, jak pokazuje VT (jego grzałka albo zawór aktywne), i jaką część VT wołał kocioł: VT liczy zawór trzymany częściowo otwarty jako aktywny, więc to pokazuje, czemu kocioł może prawie nie stawać |
| Pokoje wciąż wołają | te same pokoje niedogrzane przez 6 h, a kocioł nie miał postoju |
| Alarmy (czujniki binarne, włączony = problem) | po jednym na sprawdzenie: ciśnienie wody, spaliny, starty, zapłon, brak przepływu, za gorąca woda w obiegu i pozostałe, i milczący czujnik zewnętrzny VT — [tabela alarmów](#7-alarmy-i-zgłoszenia-w-naprawach). Trzy wczesne ostrzeżenia (spadające ciśnienie wody, spaliny coraz cieplejsze od powrotu, dryf histerezy c.o.) są *ukryte* |

**Sterowanie**

| Encja | Co pokazuje albo robi |
|---|---|
| Sterowanie | czy sterowanie jest włączone; niczego nie przełącza (sterowanie przełącza się w opcjach). Jego atrybuty mówią, co je blokuje, co w twojej instalacji robi oddanie sterowania i co się dzieje, gdy Home Assistant nie działa: tam, gdzie bramka przy oddaniu zatrzymuje grzanie, porzuca nastawę wtyczki około minuty po zatrzymaniu Home Assistant, a kocioł grzeje znowu dopiero po powrocie sterowania |
| Stan sterowania | wyłączone, niedozwolone, oddane kotłu, czeka na dane, grzanie, postój, nastawa awaryjna albo usterka kotła — z przyczynami; temperatura na zewnątrz, z którą ustalono wodę; obowiązujące przytrzymanie „wyłącz” z VT i to, skąd pochodzi ([4.3](#43-kiedy-grzanie-się-włącza-i-wyłącza)); każdy obieg za zaworem mieszającym prowadzonym przez wtyczkę, w `mixing_circuits` ([4.10](#obieg-za-zaworem-mieszającym)); czyją wodę daje kocioł, w `water_basis` (`calling`, `held` albo `nobody`), `water_groups` (identyfikatory obiegów albo `main`), `water_rooms` i `water_unknown_rooms` (encje klimatu), tam gdzie jest zawór mieszający prowadzony przez wtyczkę albo własna woda jakiegokolwiek obiegu ([4.4](#44-temperatura-wody)); próbę cieplejszej wartości, gdy trwa, w `setpoint_probe` (`raised` albo `returning`) z `setpoint_probe_value`, i własną najniższą wodę kotła w `boiler_lowest_water` ([6.2](#62-zmiany-z-zewnątrz)); obieg mieszany przez kocioł w `second_circuit` (jego fazę, cel, odczyt i usterkę, [4.10](#obieg-mieszany-przez-kocioł)) |
| Nastawa zasilania ze sterowania | nastawa, jaką potwierdza kocioł; inaczej nieznana, nigdy wartość żądana. „Potwierdzone przez bramkę” to to, co wysyła bramka, nie to, co przyjął kocioł |
| Temperatura zewnętrzna dla krzywej | temperatura zewnętrzna, której używa krzywa — niższa z bieżącej i średniej — ze średnią, ostatnim odczytem, jego źródłem i liczbą godzin średniej ([4.4](#44-temperatura-wody)); nie przy przekaźniku |
| Zadana wody zmieszanej, obieg N | obieg za zaworem mieszającym prowadzonym przez wtyczkę: jego zadana teraz, nieznana, gdy sterowanie jej nie daje; ze stanem napędu i przyczyną zamknięcia dla bezpieczeństwa — zapisywana w historii, więc strona rysuje jej dobę ([Obieg za zaworem mieszającym](#obieg-za-zaworem-mieszającym)) |
| Woda z krzywej teraz | woda, jaką daje teraz krzywa wtyczki, przy temperaturze zewnętrznej, której używa krzywa, trzymana między najniższą a najwyższą wodą — także przy wyłączonym sterowaniu, więc możesz ją pokazać na jednym wykresie obok wody, na której kocioł pracuje dziś. Jej atrybuty podają nachylenie, przesunięcie, wygięcie, najniższą i najwyższą wodę (bez najniższej, gdy jej nie wpisano), użytą temperaturę zewnętrzną i jej źródło; rampy ani potrzeby obiegu nie ma w wartości. **Steruje kotłem** jest wyłączone, gdy sterowanie jest wyłączone: wartość jest wtedy tylko podglądem. W odróżnieniu od **Nastawy zasilania ze sterowania** nigdy nie jest tym, co dostał kocioł; nie przy przekaźniku |
| Wezwanie do grzania | włączone, gdy wtyczka wzywa kocioł do grzania, wyłączone z powodem, gdy nie; przy zmianie wysyłane jest zdarzenie |
| Odcięcie zewnętrzne | tylko przy włączonym sterowaniu i opcji: włączony, gdy sterowanie wstrzymuje centralne ogrzewanie, bo na zewnątrz jest cieplej niż próg. Atrybuty podają status, od kiedy, próg, pasmo, odczytaną temperaturę zewnętrzną i jej źródło ([Odcięcie zewnętrzne](#odcięcie-zewnętrzne)) |
| Grzanie wstrzymane | włączone, gdy wtyczka sama wstrzymuje ciepło, niezależnie od tego, czy VT woła. Przyczyną jest najkrótsza przerwa, za mało otwartych zaworów, pokój za mały na samodzielne grzanie, który czeka na inne, zawór, którego nie da się odczytać, odcięcie zewnętrzne albo wołałyby już tylko zawory trzymane otwarte dla pompy. Wyłączone, gdy niczego nie wstrzymuje; niedostępne, gdy nie wie. Atrybuty: `reason`, `may_start`, `start_above`, `stop_below`, `openings_sum`, `openings_not_known` i `limits_lifted_by` ([4.3](#czujnik-grzanie-wstrzymane)) |
| Zawór trzymany otwarty | tylko przy ustawionym sterowaniu, włączonym **Trzymaj ostatnie zawory otwarte do zatrzymania pompy** i VT 14 lub nowszym. Włączony, gdy zawór pokoju jest trzymany otwarty dla pompy kotła, do chwili, gdy odczyt mówi, że jest zamknięty; wyłączony, odkąd zajmuje się nim alarm **Trzymany zawór się nie zamknął**. Atrybuty: `rooms`, `valves`, `zones` i `since`. Do **Disturbance entity (optional)** w SmartPI ([4.3](#trzymaj-ostatnie-zawory-otwarte-do-zatrzymania-pompy)) |
| Nie daje ciepła | włączone, gdy pokój woła o ciepło, a kocioł go nie daje, z powodem, także w przerwach, które kocioł robi sam, przy ustawieniu **Licz przerwy, które kocioł robi sam**; niedostępne, gdy sterowanie jest wyłączone — dla algorytmów stref ([Nie daje ciepła](#nie-daje-ciepła)) |
| Wołające o ciepło | pokoje wołające teraz, które to są i na jakich obiegach |
| Sterowanie: … (czujniki binarne) | alarmy sterowania: zapis nieudany lub zignorowany, inny sterownik, oddanie nieudane, utrata łączności z kotłem, oddane, a w pomieszczeniu grozi mróz, i pozostałe. Alarmy zaworu mieszającego i obiegu mieszanego przez kocioł są tylko wtedy, gdy taki obieg jest ustawiony |
| Wyzeruj zmierzone straty ciepła, Wyzeruj zmierzony próg grzania | zapominają zmierzone wartości budynku; dni sprzed nie liczą się już. Tylko administratorzy i automatyzacje |
| Cofnij wyzerowanie zmierzonej straty ciepła, Cofnij wyzerowanie zmierzonego progu grzania | sprawiają, że dni sprzed wyzerowania znów się liczą, przez najwyżej rok; niedostępne, gdy nie ma czego cofać. Tylko administratorzy i automatyzacje ([4.1](#41-monitorowanie-i-diagnoza-kotła)) |

**Ciepła woda** (tylko gdy typ kotła grzeje ciepłą wodę)

| Encja | Co pokazuje lub robi |
|---|---|
| Ciepła woda: prośba o grzanie teraz | włączona, gdy trwa prośba **Grzej wodę teraz**: reaguje na nią Twoja automatyzacja ([4.8](#grzej-wodę-teraz)). Jej atrybuty: kiedy złożono prośbę i kiedy najpóźniej się skończy; jak skończyła się ostatnia — kocioł zaczął grzać ciepłą wodę, bez grzania w wyznaczonym czasie, nie wiadomo albo przerwana przez zatrzymanie —, kiedy ją złożono, kiedy się skończyła i kiedy ruszyło grzanie. Przy każdym końcu wysyłane jest zdarzenie ([4.8](#grzej-wodę-teraz)) |
| Grzej wodę teraz | przycisk, który składa prośbę, tak jak kafelek: administratora albo automatyzacji; odrzucone naciśnięcie mówi dlaczego |

Problemy, które wymagają twojej uwagi, pojawiają się też jako zgłoszenia w Ustawienia → Naprawy.

<a id="how-often-data-updates"></a>

## 10. Jak często odświeżają się dane

- Sygnały kotła są czytane przy każdej zmianie i co najmniej co **30 s**; pokoje, przez
  termostaty VT, co **30 s** i przy każdym kroku sterowania.
- Sterowanie robi krok co **10 s**; nastawa, która wygasa, jest powtarzana co **30 s**, trzymana
  przez urządzenie — przy zmianie i co 5 minut.
- Wskaźniki monitora i diagnoza są liczone co **5 minut**.
- Z encją pogody prognozy są zapisywane co **30 minut** (na przyszłe wydania; sterowanie jeszcze
  z nich nie korzysta).
- Sygnał jest nieświeży po przekroczeniu swojego limitu wieku: własnego limitu wtyczki, ustalanego
  osobno dla każdego sygnału z tego, co wtyczka widzi u tego źródła; nie ma formularza do jego
  zmiany ([Świeżość danych](#68-świeżość-danych)).

<a id="what-stays-local"></a>

## 11. Co zostaje lokalnie

Wszystko. Wtyczka nie łączy się z żadną usługą w chmurze i nic nie wysyła poza Home Assistant.
Czyta encje, zapisuje tylko do wybranych przez ciebie celów, swój stan, ostatnie 8 dni pokoi,
kopię ostatnich 8 dni kotła i zapisane prognozy trzyma we własnym magazynie Home Assistant
(`.storage`), a jej czujniki trafiają
do rejestratora Home Assistant jak każde inne. Pobrana diagnostyka (urządzenie integracji → Pobierz diagnostykę)
zastępuje identyfikatory encji i bramki, zanim ją komuś przekażesz.

Diagnostyka ma też `read_failures`: to, czego wtyczka nie mogła odczytać od startu Home Assistanta,
według miejsc. Każdy wiersz podaje miejsce jako krótki kod, rodzaj błędu, własny plik i wiersz wtyczki,
ile razy zawiodło oraz pierwszy i ostatni raz. Pusta lista jest normalna. Nic w niej nie nazywa twojego
domu: żadnej encji, żadnej nazwy ani tekstu błędu. Wyślij ją ze zgłoszeniem problemu.

Jeden wyjątek zależy od ciebie: jeśli udostępnisz encje wtyczki asystentowi AI, to, co odpowiedzą
jej narzędzia, trafia do wybranego przez ciebie dostawcy AI ([4.15](#415-asystenci-ai-mcp)).

<a id="options-and-risks"></a>

## 12. Opcje i ryzyko

Każda opcja ma ostrożną wartość domyślną. Jej formularz mówi jednym zdaniem, co robi, a drugim,
czym grozi zła wartość; ta część podaje resztę, ekran po ekranie w kolejności menu — opisane, nie
doradzane. Wartości są tu w °C; formularze pokazują je w jednostce Home Assistant. Pole pojawia
się tylko tam, gdzie może działać: nastawa termostatu przewodowego nie wtedy, gdy na zaciskach
bramki nic nie ma, a moc elektryczna kotła tylko przy przekaźniku.

### 12.1 Ogólne

- **Poziom szczegółowości** — prosty (domyślnie) albo zaawansowany. Zmienia tylko to, które pola
  widzisz, nigdy działanie wtyczki; sama zmiana poziomu niczego nie przeładowuje przy **Zapisz i
  zakończ**. **Dodaj obieg** i obiegi poza pierwszym są w menu tylko na poziomie zaawansowanym.
- **Przywróć domyślne ustawienia zaawansowane** — pokazane przy przejściu na prosty. Przywraca
  progi spalin, nastawę „wyłączone”, reakcje na alarmy, **Licz przerwy, które kocioł robi sam**
  oraz rampę i odstęp decyzji ze strony Smart Boiler, a przy zapisie przeładowuje
  integrację. To, co powiedziałeś o instalacji, zostaje: sygnały, kocioł, obiegi, progi
  ciśnienia. Bez zaznaczenia ustawienia zaawansowane działają dalej, ukryte; menu pokazuje wtedy
  „Ogólne (aktywne są ukryte ustawienia zaawansowane)”.
- **Strona Smart Boiler w menu bocznym** — włączona (domyślnie) albo wyłączona, dla każdego
  użytkownika. Wyłączona, strona znika z menu bocznego Home Assistanta, a jej adres już jej nie
  otwiera; karty zostają. Zapisana sama albo z poziomem niczego nie przeładowuje: strona
  pojawia się albo znika od razu. Jej miejsce w menu bocznym i ukrycie tylko u siebie należą do
  Home Assistanta ([4.12](#412-strona-smart-boiler-i-karty)).

### 12.2 Połączenie i typ kotła

- **Połączenie** — wymagane, bez wartości domyślnej. Od niego zależy, co zapisuje sterowanie,
  czym jest „wyłącz grzanie”, jak wygląda oddanie i co robi kocioł, gdy Home Assistant stanie:
  tabela w [5](#5-podłączenie-kotła).
- **Źródło ciepła** — gaz ziemny, LPG, olej, prąd albo inne; wymagane. Kocioł elektryczny nie ma
  płomienia, spalin ani kondensacji, więc te pola i alarmy znikają. Źródło ustala temperaturę
  powrotu, poniżej której spaliny kondensują, i najkrótszy cykl VT, który doradza wtyczka: 10
  minut dla gazu albo LPG, 20 dla oleju (Honeywell DT90).
- **Rodzaj kotła** — tylko ogrzewanie albo dwufunkcyjny, każdy z zasobnikiem lub bez; wymagane.
  Odróżnia podgrzewanie wody od ogrzewania.
- **Technologia kotła** — pytana dla kotła spalającego paliwo: kondensacyjny (domyślnie),
  niskotemperaturowy albo standardowy, jak nazywa je dyrektywa UE 92/42. Kocioł kondensacyjny
  dostaje progi spalin dla kondensacji i jest oceniany po tym, jak często kondensuje. Odpowiedź
  ustala domyślną najniższą temperaturę wody ([12.12](#1212-temperatura-wody-z-kotła)).
  Zła odpowiedź ostrzega za późno albo na darmo, wypacza diagnozę kotła i może pozwolić kotłowi,
  który nie kondensuje, pracować na za zimnej wodzie.

### 12.3 Interfejs kotła

- **Główny temat OTGW** i **Węzeł OTGW** — na stronie WWW samej bramki, w jej ustawieniach MQTT.
  Główny temat to domyślnie `OTGW` i może zawierać ukośnik (np. `dom/OTGW`); węzeł to `otgw-` i
  identyfikator układu (np. `otgw-AABBCCDDEEFF`). Każda encja MQTT bramki pokazuje oba w swoim
  temacie: wartości są pod `top/value/node/` (np. `OTGW/value/otgw-AABBCCDDEEFF/Tboiler`), a
  polecenia wtyczki idą do `top/set/node/`.
- **Temat bazowy EMS-ESP** — domyślnie `ems-esp`; dane kotła są pod `base/boiler_data`. Gdy
  EMS-ESP publikuje tylko zmiany, jego wartości są oceniane wyłącznie po raportach Home Assistant
  ([6.8](#68-świeżość-danych)).
- **Identyfikator bramki** — bramka ustawiona w integracji OpenTherm Gateway; pokazane są tylko
  włączone. Na bramce, przez integrację albo przez MQTT, bramka trzyma włączenie grzania, a
  wtyczka wysyła je ponownie z nastawą co 30 s.
- **Podłączenie bramki** — z termostatem, samodzielna albo wirtualna (sterownik po stronie Home
  Assistant: ESPHome, EMS-ESP). Z termostatem jego nastawa grzania nic nie robi, gdy steruje
  wtyczka. Samodzielna: grzanie staje po oddaniu albo gdy Home Assistant nie działa dłużej niż
  minutę. Zobacz [5.3](#53-sposób-podłączenia-bramki).
- **Co jest podłączone do zacisków termostatu bramki** — tylko dla bramki z termostatem;
  samodzielna nie wymaga odpowiedzi, na jej zaciskach nic nie ma. Dlaczego styk wł./wył. blokuje
  sterowanie: [5.3](#53-sposób-podłączenia-bramki).
- **Nastawa wody zadana przez termostat** — przy termostacie OpenTherm „Control setpoint 1” jego
  urządzenia. Odróżnia prośbę termostatu od innego sterownika i potwierdza oddanie do termostatu;
  przez MQTT bez niej żadne oddanie nie jest potwierdzone.
- **Wskaźnik restartu** — w firmware OTGW najlepiej jego licznik restartów
  (`top/value/node/otgw-firmware/reboot_count`), który rośnie przy każdym restarcie ESP bramki;
  czas pracy też działa, ale jest wysyłany tylko co 5 minut. Gdzie indziej czas pracy, licznik
  restartów albo czas startu. Po restarcie powrót kotła do własnej wartości jest wysyłany
  ponownie, a nie brany za inny sterownik. Jaki czujnik wybrać:
  - **Firmware OTGW:** jego licznik restartów.
  - **EMS-ESP:** „Uptime (sec)”, nie „Uptime”: drugi to tekst, nie liczba.
  - **ESPHome:** czujnik czasu pracy, który dodajesz w jego YAML; komponent OpenTherm go nie ma.
  - **Integracja OpenTherm Gateway w Home Assistancie:** żaden. Zostaw pole puste.

  Formularz odrzuca czujnik, który nie może pokazać restartu: taki, który nie jest liczbą, taki w
  jednostce, która nie jest jednostką czasu (temperatura, procent), i pomiar bez jednostki. Czas
  ostatniego uruchomienia, czas pracy w sekundach, minutach, godzinach lub dniach i licznik bez
  jednostki są przyjmowane. Licznik zrobiony samodzielnie, w YAML albo jako szablon, musi więc być
  bez jednostki (nie „restarty”) i bez klasy stanu `measurement`. Czujnik, który nie ma jeszcze
  wartości, też jest przyjmowany. Zły czujnik zapisany wcześniej zostaje i działa jak dotąd, ale
  pokazuje restart raz po raz: zmień go. Wtyczka nigdy sama nie wypełnia tego pola. Na stronie
  restarty liczy karta w **Analizach**, w podzakładce **Diagnostyka** ([4.12](#412-strona-smart-boiler-i-karty)).

### 12.4 Ogrzewanie

- **Podpowiedź nad polami** mówi, co wybrać dla twojego połączenia:
  - OpenTherm Gateway: gdy jest jedna bramka, encje jej urządzenia kotła są wpisane. Jej
    urządzenie termostatu ma encje o tych samych nazwach, które pokazują to, co widzi termostat:
    nie te, poza nastawą termostatu przewodowego (jego „Room setpoint 1”). Dwie usterki bramki
    liczą się tylko wtedy, gdy sygnalizacja usterki jest włączona: bramka nigdy nie czyści ich
    szczegółów.
  - Firmware OTGW przez MQTT: gdy tematy wartości bramki zasilają po jednej encji, są one
    wpisane; inaczej wybierz płomień kotła, temperaturę wody kotła (zasilanie), temperaturę wody
    powrotnej, modulację względną, ciśnienie wody c.o., aktywną ciepłą wodę i sygnalizację
    usterki.
  - ESPHome OpenTherm: na innych ekranach także `ch_pressure`, `dhw_active`, `fault_indication`
    i `low_water_pressure`.
  - EMS-ESP: także `syspress` (ciśnienie) i jego encja aktywnej ciepłej wody; blokada kotła
    wymaga czujnika z szablonu na podstawie jego kodów serwisowych.
  - Kocioł elektryczny: płomieniem jest włączenie grzałek (stycznik albo własny stan „grzanie”
    kotła). Kocioł olejowy: nie ma licznika gazu, a liczby gazu nie mają sensu.
- **Pod podpowiedzią krótka lista** mówi, co warto wiedzieć o twoim urządzeniu, gdy jego plik to
  podaje: odczyt zwrotny bramki, przełącznik grzania ESPHome, ustawienie panelu przy EMS-ESP.
- **Czy odczytujesz kocioł także przez inną integrację?** — tylko przy przekaźniku. Nie
  (domyślnie): pytamy tylko o płomień, zasilanie, powrót, moc elektryczną kotła, gaz, temperaturę
  zewnętrzną i pogodę; inne sygnały znikają przy zapisie. Tak: każdy sygnał kotła.
- **Płomień** — czytają go wszystkie metryki palnika i łącze z kotłem.
- **Co znaczy 0 % modulacji** — OpenTherm definiuje 0 % jako najmniejszą moc kotła; niektóre
  interfejsy podają procent mocy największej.
- **Nastawa c.o. odebrana przez kocioł** — wymagana do sterowania temperaturą wody. Encja, do
  której wtyczka pisze, albo `selflowtemp` EMS-ESP pokazuje nastawę jako niepotwierdzoną.
- **Włączenie grzania odebrane przez kocioł** — np. „Central heating 1” bramki pokazujące
  Wł./Wył., nie to pokazujące „Pracuje”. Z nią włączanie grzania jest sprawdzane jak nastawa; bez
  niej — niepotwierdzone. Wolniejsza encja opóźnia zauważenie zmiany.
- **Żaden odczyt zwrotny nie może mieć innej roli w ustawieniach** — innego sygnału, encji
  temperatury, żądania albo potrzeby obiegu, urządzenia pomieszczenia, pogody, przełącznika
  sterowania zewnętrznego, wskaźnika restartów, pomocnika albo progów VT. Sterowanie oceniałoby
  swoje zapisy i oddanie kotła po wartości tej encji: wartość daleka od wtyczki mogłaby wyglądać
  na udane oddanie, bliska — na nastawę przyjętą przez kocioł. Ustawienia odrzucają taki wybór,
  niezależnie od tego, co wypełnisz najpierw. Opcje, które mimo to go zawierają — zmienione
  ręcznie albo zapisane przed tym sprawdzeniem — blokują sterowanie ([7.2](#72-sterowanie)).
  Odczyt zwrotny może nadal być encją, do której pisze sterowanie: encją nastawy dla nastawy,
  przełącznikiem grzania dla włączenia grzania. Pokazuje wtedy wartość jako niepotwierdzoną.
- **Pompa pracuje** — własna pompa grzewcza kotła, nigdy pompa obiegu ani zasobnika. OpenTherm nie
  ma standardowego bitu pompy, więc wiele kotłów go nie podaje.
  Bez sygnału, gdy palnik pali, rysunek instalacji pokazuje wodę w ruchu w obiegach, w których
  pokój jest otwarty, albo na ciepłą wodę, ale tylko tam, gdzie wie, co palnik grzeje: grzejniki
  czy ciepłą wodę. Kocioł z ciepłą wodą bez sygnału ciepłej wody albo
  aktywnego ogrzewania tego nie mówi, więc nic nie jest tam rysowane w ruchu. Z sygnałem pompy
  decyduje też on sam: woda jest pokazana w ruchu także, gdy pompa chodzi po zakończeniu palenia,
  a przy wyłączonej albo nieznanej pompie wcale. Przy przekaźniku to pole jest tylko na poziomie
  zaawansowanym, gdy odpowiesz Tak na pytanie o odczyt kotła przez inną integrację.

  Alarm braku przepływu potrzebuje tego sygnału albo **C.o. aktywne**. Z sygnałem pompy zawór
  trzymany dla niej otwarty zamyka się wkrótce po jej zatrzymaniu.
- **Bypass lub sprzęgło hydrauliczne** — tylko na poziomie zaawansowanym, gdy wskazana jest
  pompa albo sygnał aktywnego ogrzewania. Zaznacz przy automatycznym zaworze bypassu albo sprzęgle
  hydraulicznym: zamknięte zawory nie zatrzymają tam przepływu, więc alarm braku
  przepływu jest wyłączony i żaden zawór nie jest trzymany otwarty dla pompy. Zaznacz też tam,
  gdzie woda ma drogę, której wtyczka nie widzi, na przykład grzejnik poza VT: alarm liczy
  tylko zawory i przekaźniki pokoi. Domyślnie niezaznaczone. Zły wybór daje fałszywe alarmy albo przemilcza prawdziwe.
- **Licz przerwy, które kocioł robi sam** — tylko na poziomie zaawansowanym, pokazane, gdy
  sterowanie jest ustawione, wskazane są **Płomień** i **Pompa pracuje**, a wyłączenie ciepłej
  wody wynika z jej sygnału albo kocioł jej nie grzeje. Włącza **Nie daje ciepła** także
  wtedy, gdy kocioł sam robi przerwę, a jego pompa stoi. Domyślnie wyłączone. Najpierw ustaw
  SmartPI i nie używaj tego przy buforze ani sprzęgle hydraulicznym: ryzyko i sposób opisuje
  [Przerwy, które kocioł robi sam](#przerwy-które-kocioł-robi-sam). Zły wybór robi pokoje
  zimniejsze albo mówi nieprawdę.
- **Czujnik temperatury zewnętrznej** — szablon przechodzący na prognozę ukrywa awarię czujnika,
  a sprawdzenie porównuje wtedy prognozę z prognozą. Prognozę wskaż w encji pogody. Czujnik jest
  sprawdzany z encją pogody: zawieszony, odbiegający albo pokazujący samą prognozę jest wskazywany.
  Zawieszony jest pomijany w krzywej i w odcięciu zewnętrznym. Odbiegający jest pomijany tylko
  wtedy, gdy pokazuje cieplej niż encja pogody; pokazujący zimniej jest używany. Wtyczka przywraca
  pominięty czujnik dopiero na dowód, że jest dobry:
  - Zawieszony czujnik zostaje pominięty, dopóki jego odczyt nie oddali się o 0,1 °C lub więcej od
    wartości, przy której stanął, bez względu na encję pogody. Na bramce OpenTherm odczyt równy
    dokładnie 0 nie liczy się jako taki ruch, bo bramka pokazuje 0 po resecie; liczy się dopiero
    następna inna wartość.
  - Czujnik, który pokazywał dużo cieplej, zostaje pominięty, gdy encja pogody nie daje odczytu,
    dopóki sprawdzenie zrobione przy świeżym odczycie pogody nie uzna go za dobry albo
    zimniejszy. Gdy encja pogody czyta, używana jest niższa z dwóch wartości, jak dawniej. Gdy
    nie daje odczytu, czujnik nadal się liczy, dopóki pokazuje zimniej niż zastępnik (trzymana
    wartość albo średnia z ostatniej doby); gdy pokaże cieplej, znów używany jest zastępnik.
  - Brak albo nieudane sprawdzenie nie przywraca żadnego z nich. Restart zachowuje oba. Wybranie
    innego czujnika albo usunięcie encji pogody je kasuje. Wybranie innej encji pogody kasuje tylko
    ten o zbyt ciepłym odczycie.

  Encja pogody nie daje odczytu, gdy jest niedostępna albo — gdy wtyczka już poznała, jak często
  się aktualizuje — gdy nie aktualizowała się dłużej niż jej limit wieku (od 3 do 12 godzin).
  Wtyczka trzyma wtedy przez 1 godzinę ostatnią wartość zewnętrzną, a potem wraca do średniej
  encji pogody z ostatniej doby albo — gdy zapisano mniej niż 6 godzin — do wartości na mroźny
  dzień. Odczyty pominiętego czujnika nigdy nie wchodzą do tej średniej. Zawieszony czujnik nie jest
  używany nigdy. Napraw lub wymień czujnik, który wtyczka zgłasza jako zawieszony albo
  pokazujący zbyt ciepło, i wybierz encję pogody, która pozostaje dostępna.
- **Maksymalna nastawa c.o.** — zasilanie powyżej niej wskazuje ciepłą wodę.
- Temperatury są czytane w jednostce każdej encji. Encja bez jednostki liczy się jako °C; gdy
  Home Assistant działa w °F, jest odrzucana — jej wartość może być w °C urządzenia albo w °F — więc
  najpierw nadaj jej jednostkę ([4.14](#414-c-albo-f)).

### 12.5 Ciepła woda

Każde pole ciepłej wody — sygnały OpenTherm, twoje własne encje i to, co robi z nimi strona Smart
Boiler — jest opisane w [4.8](#48-ciepła-woda). Pola **Twój skrypt lub przycisk „grzej wodę
teraz”** już nie ma: taki skrypt uruchamiaj z automatyzacji na prośbę
([13](#13-przykłady-automatyzacji)). **Histereza załączania ciepłej wody w kotle** zostaje: z nią
kafelek pokazuje zakres kotła.

### 12.6 Usterki i bezpieczeństwo

- **Ciśnienie wody** — z OpenTherm Gateway 0 bar liczy się jako nieznane: bramka pokazuje 0 po
  restarcie.
- **Uzupełnij wodę poniżej**, **Ostrzeżenie: wysokie ciśnienie**, **Alarm: wysokie ciśnienie** —
  tylko informują. Ciśnienie zaworu bezpieczeństwa to w Europie często 3 bar; odczytaj swoje na
  zaworze.
- **Usterka niskiego ciśnienia wody (z kotła)** i **Blokada kotła** — włączone przez 5 minut
  sprawiają, że sterowanie wyłącza grzanie, bez oddawania kotła, aż usterka minie
  ([6.4](#64-usterka-samego-kotła)).
- **Temperatura spalin** — sygnał temperatury spalin. Włącza alarm spalin i wczesne ostrzeżenie o
  zabrudzonym wymienniku.
- **Ostrzeżenie: spaliny** — najlepiej ustawić na temperaturę spalin z danych technicznych kotła
  przy pełnej mocy i wodzie 80 °C na zasilaniu i 60 °C na powrocie, plus 5 °C. Domyślnie 90 °C:
  sprawny kocioł zostaje poniżej przy pełnej mocy. **Alarm: spaliny**: domyślnie 100 °C.
- **Nieudane starty palnika** (OpenTherm ID 113; w firmware OTGW `BurnerUnsuccessfulStarts`) i
  **Za słaby sygnał płomienia** (ID 114; `FlameSignalTooLow`) — z którymkolwiek niestabilny
  zapłon jest oceniany z liczników kotła zamiast z paleń krótszych niż minuta: wzrost o 3 lub
  więcej w ciągu doby na którymkolwiek to alarm (albo o tyle prób, ile robi twój kocioł, niżej),
  a wzrost w 2 z ostatnich 7 dni to ostrzeżenie. Wyzerowanie albo przekręcenie licznika nic nie
  liczy. Strona pokazuje oba liczniki w Analizy, Diagnostyka
  ([4.12](#412-strona-smart-boiler-i-karty)). Wiele bramek nigdy nie pyta kotła o te dwa liczniki;
  jak kazać bramce pytać i na czym się nie potknąć, jest w
  [5.9](#59-dane-kotła-o-które-bramka-nie-pyta).
- **Próby zapłonu przed blokadą** — puste (domyślnie): 3, tyle, ile zwykle przed jedną blokadą.
- **Czas blokady taktowania** — niektórzy producenci używają 5 do 20 minut; jeśli kocioł skraca
  ten czas przy cieplejszej wodzie, wpisz najkrótszy. Alarm częstych startów pojawia się powyżej
  60 ÷ (ten czas + 2) startów w godzinie, nigdy powyżej 12; puste (domyślnie): powyżej 12.
- **Obieg: za gorąco powyżej** i **za gorąco przez** — alarm informacyjny, gdy zmierzone zasilanie
  utrzymuje się powyżej progu: od maksimum obiegu + 5 °C, przez 10 minut. Wymaga odczytu zasilania i
  najwyższej temperatury wody obiegu. Oba pola są tylko na poziomie zaawansowanym.

### 12.7 Gaz i moc

- **Szacowanie zużycia gazu** — domyślnie wyłączone; włączone dla wpisu sprzed tej opcji, który
  ma licznik gazu albo zużycie gazu kotła. Nie dla kotła olejowego. Włączone: pytamy o licznik
  gazu, a bez niego, dla kotła gazowego z sygnałem modulacji, o zużycie gazu kotła; pokazywana
  jest też zmiana zużycia. Przy przekaźniku licznik gazu dowodzi też, że kocioł grzeje.
- **Gaz przy mocy minimalnej** i **przy mocy maksymalnej** — z danych technicznych w instrukcji.
- **Moc minimalna** — dom, który często potrzebuje mniej, każe kotłowi taktować.
- **Moc maksymalna** — największa moc grzewcza w kW (od 1 do 500), pytana, gdy wskazany jest
  sygnał modulacji. Z mocą minimalną i modulacją służy do szacowania ciepła. Musi być większa niż
  moc minimalna; zła wartość wypacza liczby ciepła i gazu.

### 12.8 Termostat przewodowy

- **Nastawa termostatu przewodowego** — czytana od strony termostatu. Ostrzeżenie przychodzi
  poniżej 18 °C, najniższej temperatury, jaką WHO zaleca w domu w sezonie grzewczym. Nie pytamy o
  nią, gdy na zaciskach bramki nic nie ma.
- **Temperatura z termostatu przewodowego** — temperatura pokoju, którą termostat przewodowy
  wysyła do kotła. Tylko zapisywana; sterowanie jej nie używa.

### 12.9 Obiegi

Typy obiegów, pytanie o podłogówkę — z granicami normy EN 1264 dla podłogi i osobnym
ogranicznikiem temperatury, którego podłoga potrzebuje, bo granica wtyczki niczego nie odcina —,
pokoje, pojedyncze urządzenia pokoju, pokoje celowo poza kotłem i potrzeba wody obiegu są
opisane w [4.10](#410-obiegi-i-strefy); najwyższa temperatura wody i 12-godzinna średnia
temperatury zewnętrznej dla domu z pokojami z podłogówką w [4.4](#44-temperatura-wody); obieg za
zaworem mieszającym prowadzonym przez wtyczkę — jego woda, krzywa, czujnik, napęd i ogranicznik
bezpieczeństwa podłogi, z ryzykiem każdego — w [4.10](#obieg-za-zaworem-mieszającym). Poza tym:

- **Dodaj obieg** — w menu ustawień, na poziomie zaawansowanym, dopóki nie ma czterech obiegów
  ([4.10](#410-obiegi-i-strefy)).
- **Dodaj pokoje z obszaru** — skrót: pokoje z obszaru zostają dodane do listy obiegu przy
  zapisie ([4.10](#410-obiegi-i-strefy)).
- **Z nich: podłogówka** — przy jednym obiegu: spośród wszystkich pokoi; obowiązuje ich
  wykładnik krzywej. Oznaczone później nie zmieniają nachylenia własnej krzywej obiegu; gdy jest
  za strome dla podłogi, formularz raz o tym ostrzega ([4.10](#410-obiegi-i-strefy)).
- **Nastawa zaworu** — temperatura ustawiona na termostatycznym zaworze mieszającym (stałym);
  wymagana dla tego typu. Mówi pokojom, jaką wodę dostają, więc wpisz prawdziwą nastawę zaworu
  ([4.10](#410-obiegi-i-strefy)).
- **Najwyższa temperatura wody** — 70 °C, gdy puste; kocioł może ją przekroczyć o własną
  histerezę. Przy pętlach podłogowych bez własnego mieszacza jej opis prosi o granicę podłogi od
  instalatora albo z instrukcji; powyżej 55 °C raz prosi o potwierdzenie, nazywając ryzyko
  ([4.10](#410-obiegi-i-strefy)). Obieg za zaworem mieszającym prowadzonym przez wtyczkę jej
  potrzebuje; dla podłogi formularz proponuje 45 °C, granicę asfaltu lanego — 55 °C dla
  jastrychów cementowych i anhydrytowych.
- **Stała temperatura wody** — dla obiegu za zaworem mieszającym prowadzonym przez wtyczkę, którego
  woda podąża za **Stałą temperaturą**: woda, którą zawór daje obiegowi, bez względu na pogodę
  ([4.10](#obieg-za-zaworem-mieszającym)). Za wysoka: za ciepło w pokojach, a przy podłodze gorący
  jastrych; za niska: pokoje marzną.
- **Woda tego obiegu** — **Krzywa główna** (pierwsza odpowiedź), **Własna krzywa** albo **Stała
  temperatura**, dla obiegu zasilanego prosto, prowadzonego przez inną automatykę i mieszanego
  przez kocioł. Przy dwóch obiegach prosto z kotła sterowanie czeka na odpowiedź. Nachylenie i
  przesunięcie krzywej ustawiasz na stronie Smart Boiler ([4.10](#410-obiegi-i-strefy)). Za
  chłodna: jego pokoje marzną.
- **Stała temperatura tego obiegu** — woda, którą obieg dostaje, gdy grzeje, bez względu na
  pogodę. Za wysoka: za ciepło w pokojach i więcej gazu; za niska: pokoje marzną. Za sprzęgłem
  hydraulicznym może dopływać chłodniejsza.
- **Temperatura wody dla podłogówki**, **Stała temperatura wody dla podłogówki** — dla pokoi z
  podłogą, które dzielą obieg prosto z kotła z grzejnikami: liczą się, gdy grzeją tylko one
  ([4.10](#410-obiegi-i-strefy)).
- **Obieg ma własny mieszacz** — dla obiegu prowadzonego przez inną automatykę. Mieszacz
  schładza wodę z kotła; sama pompa tego nie robi. Błędne „Tak” może wpuścić w podłogę za gorącą
  wodę; przy „Nie” jego najwyższa temperatura wody ogranicza wodę kotła dla całego domu. Bez
  odpowiedzi wszystko działa jak dotąd.
- **Zapas temperatury wody z kotła** — od 0 do 20 K, krok 0,5, dla obiegu za mieszaczem: na
  początku 5 K za mieszaczem z siłownikiem i za mieszaczem innej automatyki, 10 K przed stałym
  zaworem ([4.4](#44-temperatura-wody)).
- **Ten obieg prowadzi regulator kotła**, **Zadana temperatura wody tego obiegu**, **Włącznik
  tego obiegu**, **Kocioł ma drugi obieg**, **Drugi obieg jest włączony**, **Odczyt zadanej
  temperatury wody**, **Polecenie pompy niesie zadaną temperaturę** — dla obiegu mieszanego przez
  kocioł, zależnie od połączenia ([4.10](#obieg-mieszany-przez-kocioł)). Zła encja może wpuścić w
  podłogę za gorącą wodę albo zostawić pokoje zimne.
- **Czujnik zasilania obiegu** — własna woda obiegu: za jego zaworem, jeśli go ma; dla obiegu
  prosto z kotła — za buforem albo sprzęgłem. Pytany przy każdym obiegu na każdym poziomie,
  nieobowiązkowy — puste pole przy obiegu prosto z kotła oznacza zasilanie kotła. Wymagany dla
  zaworu mieszającego prowadzonego przez wtyczkę, którego bezpieczeństwo się na nim opiera;
  nigdy własne zasilanie kotła.
- **Czujnik powrotu obiegu** — woda wracająca z pomieszczeń obiegu, przy każdym obiegu,
  nieobowiązkowy: puste pole przy obiegu prosto z kotła oznacza powrót kotła. Tylko do
  wyświetlania: strona Smart Boiler i VTherm Dashboard rysują go obok zasilania obiegu; sterowanie
  go nie używa. Formularz odrzuca czujnik zasilania tego obiegu, któryś z sygnałów kotła albo
  encję innego obiegu czy innej roli.
- **Ogranicznik bezpieczeństwa podłogi jest zamontowany** — wymagany dla podłogi za zaworem
  mieszającym prowadzonym przez wtyczkę: sterowanie zostaje wyłączone, dopóki go nie zaznaczysz
  (EN 1264-4). Zaznacz go dopiero wtedy, gdy ogranicznik jest na miejscu.
- **Obieg prosi o ciepło** — nieczytelna encja o nic nie prosi, a stan sterowania to mówi.
- **Ma własną drogę dla wody** — dla obiegu prowadzonego przez inną automatykę, który prosi przez
  encję: jego prośba omija limit otwartych zaworów. Zaznacz tylko tam, gdzie jego
  zawór na pewno jest otwarty, gdy prosi, np. przy zasobniku. Bez tego zasobnik zostaje zimny, gdy
  zawory pokoi są zamknięte ([Obieg z własną drogą dla wody](#obieg-z-własną-drogą-dla-wody)).
- **Jego droga jest otwarta** — opcjonalnie, z zaznaczeniem: `binary_sensor`, `switch`,
  `input_boolean` albo `valve`, który jest włączony albo otwarty, gdy woda może tam płynąć. Prośba
  przechodzi tylko wtedy. Gdy nie da się go odczytać, prośba czeka, a alarm blokady to mówi.
- **Usuń ten obieg** — niedostępne dla jedynego obiegu.

### 12.10 Urządzenie sterujące

Encja do zapisu ([5.1](#51-ścieżki-zapisu)):

- **Encja nastawy** — liczba albo pole liczbowe. Inna wartość — maksimum kotła, nastawa ciepłej
  wody — byłaby nadpisywana co 30 s albo co 5 min. Jedna z Twoich encji ciepłej wody
  ([4.8](#48-ciepła-woda)) jest tu odrzucana, tak jak dla przełącznika grzania i przełącznika
  sterowania zewnętrznego.
- **Typ zapisu** — domyślnie nieznany: bez zapisu. Trzeba zadeklarować „wygasający” albo
  „trzymany”; zła deklaracja zużywa pamięć kotła albo pozwala wartości wygasnąć. Trzymany: także
  „wyłączone” zostaje, gdy Home Assistant nie działa.
- **Przełącznik grzania** — bez niego „wyłączone” byłoby niską nastawą. Przy oddaniu jest
  włączany z powrotem tam, gdzie przejmuje kocioł albo termostat. Nigdy znacznik „heating off”
  EMS-ESP.
- **Typ zapisu przełącznika grzania** — co urządzenie robi ze stanem przełącznika: wygasający
  jest powtarzany co 30 s, trzymany zapisywany przy zmianie i co 5 min. Trwały albo nieznany
  (domyślnie) jest odrzucany.
- **Sposób oddania sterowania** — przed nim zapisywana jest najniższa temperatura wody, a
  przełącznik grzania włączany z powrotem tam, gdzie przejmuje kocioł. „Limit czasu urządzenia”
  działa tylko z zapisami wygasającymi.
- **Wartość oddania** — nigdy powyżej najwyższej temperatury wody i nigdy do niej przycinana:
  taka wartość jest odrzucana. Oddanie jest zakończone, gdy pokaże ją odczyt zwrotny.
- **Co robi wartość oddania** — „Wraca jego własne sterowanie” albo „Grzanie ustaje”; bez wartości
  domyślnej. Podane „własne sterowanie” tam, gdzie grzanie naprawdę staje: oddanie zostawia dom
  bez ogrzewania.
- **Przełącznik sterowania zewnętrznego** — przy sposobie oddania „Wyłączenie przełącznika”:
  włączony, gdy steruje wtyczka, wyłączony przy oddaniu. Nigdy ustawienie zapisywane w pamięci
  urządzenia i nigdy przełącznik grzania.
- **Typ zapisu przełącznika sterowania zewnętrznego** — wygasający: włączany ponownie co 30 s, gdy
  steruje wtyczka; trzymany: włączany przy przejęciu i co 5 min. Trwały albo nieznany
  (domyślnie): odrzucany, bo zużyłby pamięć kotła.
- **Limit czasu urządzenia** — 1 do 60 minut; domyślnie 1, jak nastawa EMS-ESP. Kocioł zostaje
  tak długo na najniższej temperaturze wody, a oddanie jest oceniane po tym czasie.
- **Kocioł ma własny regulator pokojowy** — np. panel pokojowy na jego magistrali EMS; oddania
  trafiają wtedy do niego, także gdy VT w ogóle nie odpowiada
  ([5.5](#55-opcja-kocioł-ma-własny-regulator-pokojowy)).
- **W ESP: bezpieczne wartości startowe i krótki reboot_timeout API** — ESP trzyma ostatnią
  nastawę i grzanie do restartu, domyślnie 15 minut po ostatnim połączeniu z Home Assistant
  ([5.7](#57-esphome-opentherm)).

Encja nastawy, przełącznik grzania i przełącznik sterowania zewnętrznego muszą być encjami, które
Home Assistant ma: identyfikator, którego nie ma ani wśród encji, ani w rejestrze encji, jest
odrzucany. Encja z rejestru, która jeszcze się nie wczytała — Home Assistant startuje, jej
integracja się przeładowuje — jest przyjmowana.

Przekaźnik ([5.4](#54-przekaźnik-kocioł-włwył)):

- **Przekaźnik** — nie pomocnik, nie przełącznik strefy VT, nigdy ustawienie zapisywane w
  pamięci kotła. Przekaźnik Zigbee może wyglądać na dostępny długo po awarii.
- **Nie jest ustawieniem zapisywanym w pamięci kotła** — na przykład „heating activated” w
  EMS-ESP jest zapisywane w pamięci. Bez zaznaczenia sterowanie nie startuje.
- **Przekaźnik zgłasza swój rzeczywisty stan** — tak: wtyczka zapisuje tylko wtedy, gdy stan się
  różni.
- **Stan po zaniku zasilania** — własne ustawienie przekaźnika
  ([5.4](#54-przekaźnik-kocioł-włwył)). Wyłączony: kocioł czeka na Home Assistant. Każda inna
  odpowiedź (domyślnie: Nie wiem): kocioł może grzać bez sterowania, aż Home Assistant wróci.
- **Własny wyłącznik czasowy przekaźnika** — PulseTime w Tasmocie albo auto-off w Shelly; czy
  Shelly restartuje go przy powtórzonym „wł.”, nie jest udokumentowane. Brak: zapis tylko przy
  różnicy. Długość (**Długość wyłącznika czasowego (min)**, dokładnie jak w przekaźniku, od 10 do
  120): „wł.” jest powtarzane co jej połowę, a gdy Home Assistant stanie, przekaźnik
  sam wyłącza grzanie. Nie wiem (domyślnie): „wł.” jest powtarzane co odstęp powtórzeń.
  Wyłączenia przychodzące po tym samym czasie od „wł.”, 9 minut lub więcej (10-minutowy
  wyłącznik zmierzony nawet o minutę krócej), są brane za jego wyłącznik; inne liczą się jako
  przełączenie przez coś innego, a czwarte w ciągu doby sprawia, że wtyczka ustępuje. Ustaw
  wyłącznik przekaźnika dopiero wtedy, gdy ruszy sterowanie wtyczki.
- **Odstęp powtórzeń** — puste (domyślnie): 300 s albo keep-alive VT, gdy był najwyżej 300 s.
  Niektóre przekaźniki zapisują każde polecenie.
- **Przekaźnik po oddaniu sterowania** — wyłączony: wtyczka mówi ci, gdy pokój prosi o ciepło
  albo zbliża się do zamarznięcia. Włączony: pokoje ograniczają tylko ich zawory.

### 12.11 Tryb sterowania

- **Sterowanie włączone** — domyślnie wyłączone, tylko w opcjach integracji; automatyzacja
  przełącza je akcją ([3](#3-szybki-start), krok 6).
- **Nastawa „wyłączone”** — domyślnie 10 °C, co najmniej 1 °C poniżej najniższej temperatury
  wody. Sterowanie bez przełącznika grzania jest w tej wersji zablokowane, więc nie jest ona
  jeszcze zapisywana.
- **Odcięcie zewnętrzne** — domyślnie włączone. Powyżej progu centralne ogrzewanie zostaje
  wyłączone, nawet gdy VT woła, także przeciw mrozowi. Ciepła woda nadal grzeje, obieg
  sterowany inną automatyką też (przy włączonym limicie otwartych zaworów tylko ten z zaznaczonym
  **Ma własną drogę dla wody**). Potrzebny jest czujnik zewnętrzny albo encja pogody w
  **Ogrzewaniu**; bez bieżącego odczytu odcięcie nie wstrzymuje. Ryzyko: chłodny dzień powyżej
  progu zostaje bez ogrzewania, a czujnik w słońcu trzyma grzanie wyłączone
  ([Odcięcie zewnętrzne](#odcięcie-zewnętrzne)). Dwa poniższe pola są widoczne tylko przy
  zaznaczonej tej opcji; jej wyłączenie zachowuje ich zapisane wartości.
- **Próg odcięcia** — domyślnie 20 °C, od 10 do 30 °C, co 0,5. Trzymaj go na poziomie
  temperatury pokoi albo wyżej.
- **Pasmo odcięcia** — domyślnie 1 K, od 0,5 do 3 K. Grzanie wraca, gdy na zewnątrz jest o tyle
  chłodniej niż próg; formularz odrzuca punkt powrotu poniżej 9 °C. Gdy odcięcie wstrzymuje
  grzanie, VT przed wersją 14 może uczyć się z cykli bez ciepła: w ciepłe dni lepiej wyłącz jego
  samouczenie. Od VT 14 wtyczka mówi to VT i nie uczy się on z nich, poza przypadkami z
  [Co jest mówione VT](#co-jest-mówione-vt).
- **Start dopiero przy otwartych zaworach** — wybór, oferowany tylko z VT 14 lub nowszym
  ([Start dopiero przy otwartych zaworach](#start-dopiero-przy-otwartych-zaworach)):
  - **Nie, tylko alarm**, domyślnie: alarm braku przepływu mówi, że pompa tłoczy na zamknięte zawory, a
    nic nie jest wstrzymywane.
  - **Tak, blokada i alarm**: kocioł dodatkowo startuje dopiero, gdy zawory pokoi są razem dość
    otwarte. Potem pracuje, dopóki nie zostaną poniżej niższej sumy przez czas czekania albo przez około 3
    minuty, gdy wszystko jest zamknięte. Zawór, którego nie da się odczytać, liczy się jako zamknięty i
    blokuje grzanie bez limitu czasu. Ryzyko: pokój, który woła sam i za mało się
    otwiera, nie dostaje ciepła; zbyt niska suma chroni niewiele. Pola niżej, aż do **Czekanie przed
    zatrzymaniem**, pokazują się tylko przy tym wyborze, i zakładka **Pokoje i limity** (niżej) też.
- **Start od sumy**, **Stop poniżej sumy**, **Czas otwierania siłownika przekaźnika** i
  **Czekanie przed zatrzymaniem** — ich wartości domyślne, zakresy i ryzyka są w tabeli w 4.3. Czas
  otwierania pokazuje się, gdy pokój ma przekaźnik. Gdy opóźnienie włączenia kotła w VT, najwyżej
  5 minut z niego, jest dłuższe, liczy się ono.
- **Najkrótsza przerwa po grzaniu** — domyślnie wyłączona, poziom zaawansowany, oferowana z VT 14
  lub nowszym. Po zatrzymaniu grzania nic nie rusza, dopóki przerwa się nie skończy, także
  zasobnik i wezwania w mróz. Ryzyko: pokoje dłużej czekają na ciepło. Z nią **Długość przerwy** —
  od 3 do 10 minut, 5 po włączeniu ([Najkrótsza przerwa po grzaniu](#najkrótsza-przerwa-po-grzaniu)).
- **Trzymaj ostatnie zawory otwarte do zatrzymania pompy** — domyślnie wyłączone, poziom
  zaawansowany, oferowane z VT 14 lub nowszym tam, gdzie może działać w co najmniej jednym pokoju, a
  nie przy zaznaczonym **Bypass lub sprzęgło hydrauliczne**. Włączone zostaje widoczne, z uwagą, gdy
  nie może nic zrobić. Ostatnie zawory zostają otwarte do zatrzymania pompy, najwyżej 20 minut po
  grzaniu, a potem wtyczka je zamyka. Ryzyko: gdy Home Assistant w tym czasie nagle padnie, zawór
  zostaje otwarty do następnego startu, a grzejnik jest ciepły, gdy kocioł grzeje
  ([Trzymaj ostatnie zawory otwarte do zatrzymania pompy](#trzymaj-ostatnie-zawory-otwarte-do-zatrzymania-pompy)).

**Pokoje i limity.** Osobna zakładka, zaraz po **Trybie sterowania**, w konfiguracji i w opcjach, na
obu poziomach. Pokazuje się dopiero po zapisaniu **Tak, blokada i alarm**, gdy sterowanie jest dostępne.
Ma dwie listy, z polem wyboru przy każdym pokoju, według jego nazwy. Gdy Versatile Thermostat nie podaje
jeszcze pokoi, zakładka mówi to i niczego nie zapisuje.

- **Pokoje za małe na samodzielne grzanie** — na początku pusta. Zaznaczony pokój sam nie uruchamia
  kotła: czeka, aż otwarte będą zawory innych pokoi. Ryzyko: w łagodne dni może czekać godzinami, a gdy
  inne pokoje są wyłączone, nie dostaje ciepła. Nie dla pokoju, który często woła sam. Formularz odrzuca
  listę, która nie zostawia żadnego innego pokoju podającego otwarcie
  ([Pokoje za małe na samodzielne grzanie](#pokoje-za-małe-na-samodzielne-grzanie)).
- **Nie respektuj limitów poniżej 7 °C** — na początku wszystkie pokoje zaznaczone. Gdy taki pokój prosi
  o ciepło poniżej 7 °C, aż odczyt wyniesie 9 °C, a jego własny zawór nie jest na pewno zamknięty,
  kocioł może grzać przy zbyt mało otwartych zaworach. Ryzyko: może się przegrzewać i często startować,
  a między około 5 a 22 % alarm nie przychodzi. Odznacz pokoje stale zimne i pokoje na ochronie przed
  mrozem. Zapisywana jest lista pokoi niezaznaczonych; pokój, który Versatile Thermostat przekaże
  później, jest zaznaczony. Smart Boiler nie chroni przed zamarznięciem: VT albo Zone Boiler Demand
  muszą nadal wołać ([Blisko zamarzania](#blisko-zamarzania-kiedy-limity-nie-obowiązują)).

### 12.12 Temperatura wody z kotła

Domyślna najniższa temperatura wody według technologii kotła — kondensacyjny 20 °C,
niskotemperaturowy 40 °C, standardowy bez wartości — jest opisana w [4.4](#44-temperatura-wody).
Wodę ogranicza niższa z dwóch wartości: najwyższa temperatura wody obiegów (70 °C, gdy żadnej
nie wpisano) i maksymalna nastawa c.o. kotła. Wtyczka może podpowiedzieć najniższą temperaturę
wody jako „Minimalną temperaturę zasilania na łagodne dni”; sama nigdy jej nie zmienia.

**Rampa krzywej podłogówki.** Pole jest w tej pozycji, w konfiguracji i w opcjach, na obu
poziomach. Mówi, jak szybko woda spada, gdy cieplejszy obieg przestaje wołać. Nazwa to ta, którą
pole dostało dla ogrzewania podłogowego, ale działa po każdym obiegu, który potrzebował cieplejszej
wody niż reszta.

- Dotyczy tylko spadku. Nic innego nie spada w tym tempie: gdy krzywa prosi o chłodniejszą wodę,
  nastawa idzie w tempie **Rampy nastawy**. Szybszy spadek to też większy następny wzrost.
- Zakres to 0,1 do 10 °C na minutę, jedna wartość dla wszystkich obiegów, bez wartości
  domyślnej. Puste: spadek idzie w tempie **Rampy nastawy**, jak dawniej.
- Domyślna Rampa nastawy to 1 °C na minutę.
- Za wysokie: kocioł może taktować (to założenie, nie pomiar). Za niskie: kocioł dłużej podaje
  zbyt ciepłą wodę.
- Pole jest pokazane tylko tam, gdzie obok głównej krzywej jest obieg z własną wodą: obieg albo
  jego pokoje z podłogówką, zawór mieszający prowadzony przez wtyczkę albo obieg innej automatyki,
  na którego wodę odpowiedziałeś. Nie ma go przy kotle na przekaźniku ani dla samego drugiego
  obiegu ESPHome. Gdy jest ukryte, zapisana wartość zostaje i nie jest używana. Gdy jest pokazane,
  wartość spoza zakresu zostawia sterowanie wyłączone i wywołuje zgłoszenie „Ustawień sterowania
  nie da się użyć”.

**Jak podpowiedź jest oceniana.**

- **Przedziały wody.** Każdy pełny cykl grzania trafia do przedziału 2 K nastawy wody na jego
  początku (30–32 °C, 32–34 °C i tak dalej, od 10 do 90 °C). Cykl jest
  oceniany, gdy na jego początku wołano o ciepło i nie robiono ciepłej wody. Gdy daje się kilka wód, liczą się tylko cykle danej wody.
  Są trzy rodzaje:
  - **Długi**: trwał 10 minut lub dłużej. Liczy się, cokolwiek go zakończyło i jak bardzo były
    otwarte zawory.
  - **Krótki**: skończył się wcześniej, przez cały czas i na końcu wołano o ciepło, woda doszła
    do nastawy, zawór wołającego pokoju był otwarty co najmniej do połowy, a woda na początku
    była poniżej nastawy.
  - **Nierozstrzygnięty**: każdy inny oceniany cykl, na przykład gdy VT szybko zakończył
    wezwanie, zawory były przymknięte albo nastawa zmieniła się w pierwszych 10 minutach o ponad
    2 K. Nie mówi niczego pewnego.
- **Co jest oceniane.** Najzimniejszy przedział z co najmniej 20 cyklami, wszystkich trzech
  rodzajów. Liczy się dwa udziały: najmniejszy (krótkie z wszystkich) i największy (krótkie plus
  nierozstrzygnięte, z wszystkich). Przedział jest **dość dobry**, gdy nawet największy jest
  najwyżej połową; karta mówi „Bez zmian”, bez liczby. Jest w większości krótki, gdy nawet
  najmniejszy jest ponad połową.
- **Podpowiedź.** Jeśli przedział jest w większości krótki, a cieplejszy przedział z 20
  cyklami jest dość dobry, podpowiedź to jeden krok o 2 K w
  górę. To górna granica ocenianego przedziału (30–32 °C krótkie: 32 °C), nigdy powyżej 50 °C i
  nigdy bliżej niż 2 K poniżej najniższego ograniczenia. Tylko jeden krok: ciepłe przedziały
  biorą się z zimnej pogody, gdy cykle i tak są długie. Następny krok wymaga nowych dowodów, więc
  kolejna podpowiedź może przyjść po kilku dniach od tego, jak zastosujesz pierwszą. Gdy udziały
  nie rozstrzygają, karta mówi **Nie da się ocenić**, z liczbą cykli, których nie dało się
  ocenić, i nie podaje wartości.
- **Krótkie przy każdej temperaturze wody.** Gdy każdy przedział z dość liczną próbą jest w
  większości krótki, nie ma wartości do zaproponowania (stan `short_everywhere`). Nic z
  widzianego nie mówi, że cieplejsza woda by pomogła; przyczyną może być sterowanie pokojów albo
  za duży kocioł. Zobacz przerwy w diagnozie.
- **Za mało cykli.** Gdy żaden przedział nie ma 20 cykli, karta mówi, że liczy, z liczbą cykli
  najpełniejszego przedziału („12 z 20 cykli przy 30–32 °C”).
- **Jak długo.** Ostatnie 28 dni. Gdy wodę ustawia wtyczka, przedział, któremu brakuje cykli,
  może wziąć dni do 180 wstecz, więc łagodna jesienna pogoda wciąż mówi w styczniu. Gdy wodę
  ustawia urządzenie, tylko 28 dni, bo wtyczka nie może wiedzieć, że podniosłeś ją tam sam;
  podpowiedź, którą już zastosowałeś, może zostać do 28 dni. Przy włączonym sterowaniu
  przedziały całkiem poniżej ustawionej najniższej wody są pomijane. Po zmianie ustawienia
  najniższej wody liczą się tylko dni rozpoczęte od zmiany, w każdym przedziale. Czujnik liczy
  więc na nowo i przez pewien czas pokazuje „Liczenie”, aż znów zbierze 20 cykli.
- **Czego nie wie.** Najzimniejsze przedziały przypadają na łagodną pogodę, gdy woła mniej
  pokoi. Cykl, który VT szybko zakończył albo który przymknięte zawory zrobiły niejasnym, jest
  nierozstrzygnięty lub długi, nie jest odrzucany. Dni policzone przez wcześniejszą wersję
  liczy się na nowo, tak daleko, jak sięga 8-dniowa historia; starsze nic nie mówią. Dłuższe cykle po podniesieniu są
  prawdopodobne; mniej startów nie jest pewne.
- **Szacunek z mocy kotła.** Obok czujnik może podać wartość „około”: własną wodę krzywej, z jej
  przesunięciem, przy temperaturze zewnętrznej, przy której dom potrzebuje najniższej mocy
  kotła. To własny punkt przecięcia diagnozy, a czujnik go podaje (`estimate_outdoor`).
  Potrzebuje obu wartości budynku, które się liczą. Obowiązuje tylko wtedy, gdy krzywa po prostu
  utrzymuje ciepło w pokojach przy otwartych zaworach. Gdy krzywa jest cieplejsza, niż trzeba,
  prawdziwa wartość jest niższa. Gdy za zimna albo zawory są zamknięte, jest wyższa, o 10 K lub
  więcej przy połowie zamkniętych. Nie jest więc granicą w żadną stronę i nigdy nie staje się
  podpowiedzią.

### 12.13 Połączenie z Versatile Thermostat

- **Pomocnik przełączany przez kocioł centralny VT** — bez wartości domyślnej. Utwórz go i daj
  kotłowi centralnemu VT oba polecenia na nim ([3](#3-szybki-start), krok 1). VT decyduje, czy
  kocioł grzeje, według własnych progów i opóźnienia włączenia; wtyczka idzie za pomocnikiem i
  ustala wodę.
- **Próg liczby urządzeń VT** i **Próg mocy VT** — opcjonalne; wtyczka podpowiada własne encje
  liczbowe VT. Tylko dla kafelka strony Smart Boiler. Przy progu urządzeń 1 jeden lekko uchylony zawór
  podtrzymuje pracę kotła.

### 12.14 Gdy kocioł nie słucha albo steruje nim inny sterownik

- **Kocioł ignoruje wartość** — pokazane tam, gdzie oddanie zwraca kocioł termostatowi albo jego
  własnemu sterowaniu.
- Sterowanie nigdy nie wraca samo, więc nie ma na to ustawienia. Po ustąpieniu potwierdź
  **Przywróć sterowanie** w problemie w Naprawach ([6.2](#62-zmiany-z-zewnątrz)). Dwa wybory
  „powrót bez udziału użytkownika” z wcześniejszych wersji są przy aktualizacji usuwane z
  ustawień.

### 12.15 Na stronie Smart Boiler

| Wartość | Domyślnie | Co robi i czym ryzykuje |
|---|---|---|
| Krzywa grzewcza | nachylenie 1,2 albo 0,5, gdy każdy pokój krzywej ma podłogówkę; przesunięcie 0 — zapisane raz, przy pierwszym zapisie ustawień sterowania | za strome albo za wysoko przesunięte marnuje gaz i każe palnikowi taktować; za niskie zostawia pomieszczenia zimne |
| Rampa nastawy (zaawansowane) | 1 °C na minutę, w górę i w dół (producenci ograniczają wzrost: Siemens RVL482, Danfoss ECL, Weil-McLain NURO; także spadek to wybór wtyczki, z jej symulacji). Cieplejsza grupa, która zaczyna wołać, dostaje wodę od razu, do 2 °C poniżej swojej | szybciej: nagłe skoki mocy palnika, hałas w rurach i więcej startów; wolniej później nagrzewa pokoje |
| Rampa krzywej podłogówki | puste: spadek w tempie Rampy nastawy; 0,1 do 10 °C na minutę (w pozycji Temperatura wody z kotła, tylko tam, gdzie obok głównej krzywej jest obieg z własną wodą) | tylko dla spadku, gdy cieplejszy obieg przestaje wołać. Za wysokie: kocioł może taktować (założenie). Za niskie: kocioł dłużej podaje zbyt ciepłą wodę |
| Odstęp decyzji (zaawansowane) | 5 min | krócej szybciej idzie za pogodą, ale częściej zmienia wodę; włączanie grzania i tak idzie od razu za VT |

Każda wartość domyślna i jej powód: tabela wartości domyślnych w [specyfikacji, część 7](../specification/scope.md#7-funkcje-według-etapów).

<a id="automation-examples"></a>

## 13. Przykłady automatyzacji

Identyfikatory encji poniżej są dla wpisu nazwanego „Boiler”; swoje znajdziesz na urządzeniu
integracji.

Powiadom, gdy oddanie kotła się nie powiodło:

```yaml
automation:
  - alias: "Kocioł: oddanie nieudane"
    triggers:
      - trigger: state
        entity_id: binary_sensor.boiler_control_hand_back_failed
        to: "on"
    actions:
      - action: notify.notify
        data:
          message: "Oddanie kotła nie przeszło — sprawdź Ustawienia → Naprawy."
```

Powiadom, gdy kotłowi warto się przyjrzeć. Czujnik zachowuje identyfikator, z którym go
utworzono: w instalacji sprzed zmiany nazwy to `sensor.boiler_control_verdict`.

```yaml
automation:
  - alias: "Kocioł: warto się przyjrzeć"
    triggers:
      - trigger: state
        entity_id: sensor.boiler_diagnosis
        to: "worth_a_look"
    actions:
      - action: notify.notify
        data:
          message: "Diagnoza kotła: {{ state_attr('sensor.boiler_diagnosis', 'reasons_text') }}"
```

Powiadom, gdy VT nie dostaje nic nowego z czujnika zewnętrznego, zanim pokoje wychłodną:

```yaml
automation:
  - alias: "Czujnik zewnętrzny milczy dla VT"
    triggers:
      - trigger: state
        entity_id: binary_sensor.boiler_vt_gets_nothing_new_from_the_outdoor_sensor
        to: "on"
    actions:
      - action: notify.notify
        data:
          message: "VT nie dostaje nic nowego z czujnika zewnętrznego: sprawdź baterię i łączność."
```

Czytaj straty ciepła budynku dopiero, gdy się liczą. Do tego czasu czujnik może pokazywać
pierwszą, przybliżoną wartość ze źródłem `early`, której nic we wtyczce nie używa. Czujnik jest
domyślnie ukryty. Ten czujnik szablonowy przekazuje swój stan tylko wtedy, gdy `source` nie jest
`early` ani `default`:

```yaml
template:
  - sensor:
      - name: "Straty ciepła, które się liczą"
        unit_of_measurement: "kW/K"
        state: >
          {% set s = 'sensor.boiler_building_loss_coefficient' %}
          {% if state_attr(s, 'source') not in ['early', 'default', none]
             and states(s) not in ['unknown', 'unavailable'] %}
            {{ states(s) }}
          {% else %}
            unknown
          {% endif %}
```

Oddaj kocioł przed wizytą serwisu — robi to wyłączenie sterowania. Odznacz **Sterowanie
włączone** w opcjach albo zleć to automatyzacji, tu wtedy, gdy włączysz utworzonego przez siebie
pomocnika. Każda osoba, która może przełączyć tego pomocnika, przełącza wtedy sterowanie:

```yaml
automation:
  - alias: "Kocioł: sterowanie wyłączone na wizytę serwisu"
    triggers:
      - trigger: state
        entity_id: input_boolean.boiler_service_visit
        to: "on"
    actions:
      - action: vtherm_smart_boiler.set_control
        data:
          enabled: false
```

Poproś o ciepłą wodę o 17:00 w dni robocze. Akcja tylko składa prośbę: wodę grzeje jedna z
automatyzacji poniżej ([4.8](#grzej-wodę-teraz)). Nie przyjmuje żadnego pola:

```yaml
automation:
  - alias: "Ciepła woda przed wieczorem"
    triggers:
      - trigger: time
        at: "17:00:00"
    conditions:
      - condition: time
        weekday: [mon, tue, wed, thu, fri]
    actions:
      - action: vtherm_smart_boiler.heat_hot_water_now
        continue_on_error: true  # odrzucona m.in. wtedy, gdy kocioł już grzeje ciepłą wodę
```

Odpowiedz na prośbę, podnosząc zadaną ciepłej wody przez swoją własną encję, i przywróć ją, gdy
prośba się skończy. `number.your_hot_water_setpoint` oznacza Twoją encję, tę wskazaną jako **Twoja
encja, która zmienia zadaną ciepłej wody**. Najpierw utwórz pomocnika
`input_number.hot_water_setpoint_normal` (Ustawienia → Urządzenia oraz usługi → Pomocnicy, liczba
od 0 do 90) i ustaw w nim zwykłą zadaną zasobnika: wartość, którą zasobnik trzyma, gdy żadna prośba
nie jest włączona. Przywracanie zawsze zapisuje tę wartość, nigdy odczytaną wcześniej, więc zadana
nie może się wspinać. Jeśli skopiowano wcześniejszą wersję tego przykładu, która zapamiętywała
zadaną zastaną w chwili prośby, zastąp ją: po awarii w trakcie prośby mogła podnosić zadaną o krok
za każdym razem, w stronę wartości, która parzy.

Podniesienie ustawia zwykłą wartość plus krok, ale nigdy powyżej maksimum Twojej encji (jej
atrybutu `max`). Podnieś o więcej niż histereza załączania kotła — tu o 6 °C przy histerezie 5 °C —
i zostań poniżej wartości, która parzy w kranie. Prośba kończy się, gdy kocioł grzeje ciepłą wodę,
więc kocioł grzeje dalej do przywróconej wartości. Podniesienie czeka, dopóki maksimum nie jest
powyżej zwykłej wartości.

Przywracanie ma trzy wyzwalacze, każdy z innego powodu:

- **Zdarzenie `vtherm_smart_boiler_hot_water_request_ended`.** Wtyczka wysyła je przy każdym
  końcu prośby, cokolwiek ją zakończyło: kocioł zaczął grzać ciepłą wodę, bez grzania w
  wyznaczonym czasie, nie wiadomo albo przerwana przez zatrzymanie — także gdy Home Assistant
  startuje znowu po awarii w trakcie prośby ([4.8](#grzej-wodę-teraz)).
- **Start Home Assistanta.** Na wypadek przegapionego zdarzenia: automatyzacji zatrzymanej przez
  zatrzymanie Home Assistanta, zanim zapisała, albo wyłączonej w tym czasie.
- **Zadana powyżej zwykłej wartości przez 10 minut, gdy żadna prośba nie jest włączona.** Siatka
  bezpieczeństwa na wszystko inne, także na zadaną podniesioną ręcznie.

Obie automatyzacje zapisują tylko wtedy, gdy wartość różni się od tej, którą pokazuje Twoja
encja, o więcej niż 0,5, więc kocioł, który zaokrągla do pełnych stopni, nie wywołuje zapisu przy
każdym wyzwoleniu; daj też pomocnikowi pełne stopnie. Przywracanie zapisuje ponadto tylko wtedy,
gdy żadna prośba nie jest włączona: bramka może trzymać zadaną
w pamięci, która zużywa się od zapisów. Każda prośba to dwa zapisy, więc nie proś co kilka minut.
Zadana podniesiona ręcznie wraca do zwykłej wartości po 10 minutach: żeby zmienić zadaną zasobnika
na stałe, zmień zamiast tego pomocnika.

```yaml
automation:
  - alias: "Ciepła woda teraz: podnieś zadaną"
    triggers:
      - trigger: state
        entity_id: binary_sensor.boiler_hot_water_heat_now_request
        to: "on"
    variables:
      normal: "{{ states('input_number.hot_water_setpoint_normal') }}"
      highest: "{{ state_attr('number.your_hot_water_setpoint', 'max') }}"
      raised: "{{ [normal | float(0) + 6, highest | float(0)] | min }}"
    conditions:
      - "{{ is_number(normal) and is_number(highest) and highest | float > normal | float }}"
      - "{{ not is_number(states('number.your_hot_water_setpoint')) or (states('number.your_hot_water_setpoint') | float(0) - raised | float(0)) | abs > 0.5 }}"
    actions:
      - action: number.set_value
        target:
          entity_id: number.your_hot_water_setpoint
        data:
          value: "{{ raised }}"
  - alias: "Ciepła woda teraz: przywróć zadaną"
    max_exceeded: silent  # wyzwolenie w trakcie zapisu jest po cichu pomijane
    triggers:
      - trigger: event
        event_type: vtherm_smart_boiler_hot_water_request_ended
      - trigger: homeassistant
        event: start
      - trigger: template
        value_template: >-
          {{ states('number.your_hot_water_setpoint') | float(0)
             > states('input_number.hot_water_setpoint_normal') | float(999) + 0.5
             and not is_state('binary_sensor.boiler_hot_water_heat_now_request', 'on') }}
        for:
          minutes: 10
    variables:
      normal: "{{ states('input_number.hot_water_setpoint_normal') }}"
      current: "{{ states('number.your_hot_water_setpoint') }}"
    conditions:
      - "{{ not is_state('binary_sensor.boiler_hot_water_heat_now_request', 'on') }}"
      - "{{ is_number(normal) and is_number(current) and (current | float - normal | float) | abs > 0.5 }}"
    actions:
      - action: number.set_value
        target:
          entity_id: number.your_hot_water_setpoint
        data:
          value: "{{ normal }}"
```

Gdy Twoja encja to podgrzewacz wody albo termostat (climate), użyj zamiast tego
`water_heater.set_temperature` albo `climate.set_temperature` z `temperature`, a jej maksimum
odczytuj z atrybutu `max_temp`, a zadaną z atrybutu `temperature`. Żadna automatyzacja niczego nie
zapisuje, dopóki pomocnik nie ma liczby. Przywracanie czeka też, dopóki wartość Twojej encji nie
jest znana, jak tuż po starcie.

Przykład ogólny powyżej pasuje do każdej encji, która przyjmuje liczbę. Każdy interfejs kotła ma
też własną drogę, więc oto po jednym wariancie na drogę. Wszystkie mają tę samą siatkę
bezpieczeństwa: zwykła wartość wraca, gdy prośba się kończy, przy starcie Home Assistanta i po 10
minutach powyżej niej bez prośby. Wszystkie podnoszą o krok, ale nigdy ponad największą wartość
samej encji, i zapisują tylko tam, gdzie wartość się różni. Zamień nazwy zastępcze (`your_…`) na
własne; pomocnik `input_number.hot_water_setpoint_normal` to ten utworzony wyżej. W tych wariantach
przywracanie wyzwala przejście czujnika prośby z włączonego na wyłączony, a wtedy wtyczka kończy
prośbę; zdarzenie z góry działa tak samo.

**Wybierz krok.** Odczytaj w ustawieniach kotła jego własną różnicę załączenia dla zasobnika:
zasobnik jest ładowany dopiero, gdy jest o tyle poniżej swojej wartości zadanej. Użyj tej różnicy
plus zapasu około 1 °C. Domyślne wartości producentów to 5 K (Vaillant, dla kotła), 5 K z zakresem od 2 do 20
K (Buderus) i 6 K z zakresem od 2 do 15 K (Remeha); Twoja może być inna, więc ich nie kopiuj. Krok
mniejszy od różnicy nie zaczyna ładowania, a znacznie większy tylko zbliża wodę do granicy
poparzenia przy kranie. W przykładach jest 6.

**OpenTherm Gateway (główny przykład).** Podnieś zadaną temperaturę ciepłej wody i przywróć ją,
akcją `opentherm_gw.set_hot_water_setpoint`. Wartość zadaną odczytaj z czujnika, który pokazuje to,
co kocioł podaje jako swoją zadaną ciepłej wody, a największą wartość z czujnika, który pokazuje
górną granicę kotła dla niej (OpenTherm ID 48). Po resecie bramki taka granica może pokazywać 0,
dopóki kocioł nie zostanie zapytany ponownie, więc podniesienie czeka, aż będzie powyżej zwykłej
wartości. Oba czujniki należą do integracji bramki; sprawdź ich nazwy na jej urządzeniu. Akcje
bramki i EMS-ESP nie odrzucają żadnej wartości, więc ich przywracanie nic nie zapisuje, gdy
poprawna największa wartość (powyżej 0) jest niższa od zwykłej: zwykła wartość byłaby powyżej tego,
co kocioł przyjmuje, a każdy zapis powtarzałby się. Gdy największa wartość to 0 albo jest
nieznana, przywracanie nadal zapisuje, żeby podniesiona zadana wróciła w dół.

```yaml
automation:
  - alias: "Ciepła woda teraz (OTGW): podnieś wartość zadaną"
    triggers:
      - trigger: state
        entity_id: binary_sensor.boiler_hot_water_heat_now_request
        to: "on"
    variables:
      normal: "{{ states('input_number.hot_water_setpoint_normal') }}"
      highest: "{{ states('sensor.your_hot_water_setpoint_upper_bound') }}"
      raised: "{{ [normal | float(0) + 6, highest | float(0)] | min }}"
    conditions:
      - "{{ is_number(normal) and is_number(highest) and highest | float > normal | float }}"
      - "{{ not is_number(states('sensor.your_hot_water_setpoint_reported')) or (states('sensor.your_hot_water_setpoint_reported') | float(0) - raised | float(0)) | abs > 0.5 }}"
    actions:
      - action: opentherm_gw.set_hot_water_setpoint
        data:
          gateway_id: your_gateway_id
          temperature: "{{ raised }}"
  - alias: "Ciepła woda teraz (OTGW): przywróć wartość zadaną"
    max_exceeded: silent
    triggers:
      - trigger: state
        entity_id: binary_sensor.boiler_hot_water_heat_now_request
        from: "on"
        to: "off"
      - trigger: homeassistant
        event: start
      - trigger: template
        value_template: >-
          {{ states('sensor.your_hot_water_setpoint_reported') | float(0)
             > states('input_number.hot_water_setpoint_normal') | float(999) + 0.5
             and not is_state('binary_sensor.boiler_hot_water_heat_now_request', 'on') }}
        for:
          minutes: 10
    variables:
      normal: "{{ states('input_number.hot_water_setpoint_normal') }}"
      current: "{{ states('sensor.your_hot_water_setpoint_reported') }}"
      highest: "{{ states('sensor.your_hot_water_setpoint_upper_bound') }}"
    conditions:
      - "{{ not is_state('binary_sensor.boiler_hot_water_heat_now_request', 'on') }}"
      - "{{ highest | float(0) <= 0 or highest | float >= normal | float(0) }}"
      - "{{ is_number(normal) and is_number(current) and (current | float - normal | float) | abs > 0.5 }}"
    actions:
      - action: opentherm_gw.set_hot_water_setpoint
        data:
          gateway_id: your_gateway_id
          temperature: "{{ normal }}"
```

Przy oprogramowaniu bramki na MQTT daj każdej automatyzacji tę akcję zamiast
`opentherm_gw.set_hot_water_setpoint`, z poleceniem `maxdhwsetpt` na temacie
`<temat główny>/set/<węzeł>/maxdhwsetpt` i temperaturą jako treścią. Przy podniesieniu:

```yaml
    actions:
      - action: mqtt.publish
        data:
          topic: your_top_topic/set/your_node_id/maxdhwsetpt
          payload: "{{ raised }}"
```

Przy przywracaniu:

```yaml
    actions:
      - action: mqtt.publish
        data:
          topic: your_top_topic/set/your_node_id/maxdhwsetpt
          payload: "{{ normal }}"
```

Bramka zapisuje każdą podaną jej zadaną ciepłej wody (`SW=`) we własnej pamięci EEPROM, a ta zużywa
się od zapisów. Prośba kosztuje więc dwa zapisy: nie proś co kilka minut i nie zapisuj wartości
zadanej w pętli. Dwa inne polecenia bramki nie są dla automatyzacji. `HW=0`, `HW=1` i `HW=A`
(ciepła woda wyłączona, włączona albo automatyczna) też trafiają do tej samej pamięci EEPROM.
`HW=P`, własne jednorazowe ładowanie bramki, nie jest zapisywane, ale jego autor nazywa je
eksperymentalnym, istnieje tylko w oprogramowaniu dla układu PIC16F1847 i nie było tu próbowane.
Akcja `opentherm_gw.set_hot_water_ovrd` nie przyjmuje `P`; poszłoby ono przez
`opentherm_gw.send_transparent_command` (`HW`, argument `P`) albo, przez MQTT, polecenie `hotwater`
z treścią `P`.

**EMS-ESP.** Podnieś wybraną temperaturę ciepłej wody, `dhw/seltemp` (EMS-ESP 3.8.6), i przywróć
ją. Tak radzi sam EMS-ESP: jego polecenie kotła `dhw.onetime` nie doładowuje na żądanie, jak
większość oczekuje. Sprawdza temperaturę zasobnika i ładuje tylko wtedy, gdy jest poniżej wartości
zadanej o więcej niż różnica załączenia, więc jako „grzej teraz” nic nie robi w zasobniku tylko
trochę chłodnym. Polecenie idzie na temat główny, domyślnie `ems-esp`; wartość jest odczytywana z
liczby, którą EMS-ESP udostępnia Home Assistantowi dla wybranej temperatury ciepłej wody (jej
atrybut `max` to największa wartość).

```yaml
automation:
  - alias: "Ciepła woda teraz (EMS-ESP): podnieś wybraną temperaturę"
    triggers:
      - trigger: state
        entity_id: binary_sensor.boiler_hot_water_heat_now_request
        to: "on"
    variables:
      normal: "{{ states('input_number.hot_water_setpoint_normal') }}"
      highest: "{{ state_attr('number.your_selected_hot_water_temperature', 'max') }}"
      raised: "{{ [normal | float(0) + 6, highest | float(0)] | min }}"
    conditions:
      - "{{ is_number(normal) and is_number(highest) and highest | float > normal | float }}"
      - "{{ not is_number(states('number.your_selected_hot_water_temperature')) or (states('number.your_selected_hot_water_temperature') | float(0) - raised | float(0)) | abs > 0.5 }}"
    actions:
      - action: mqtt.publish
        data:
          topic: ems-esp/boiler
          payload: '{"cmd": "dhw.seltemp", "data": {{ raised }}}'
  - alias: "Ciepła woda teraz (EMS-ESP): przywróć wybraną temperaturę"
    max_exceeded: silent
    triggers:
      - trigger: state
        entity_id: binary_sensor.boiler_hot_water_heat_now_request
        from: "on"
        to: "off"
      - trigger: homeassistant
        event: start
      - trigger: template
        value_template: >-
          {{ states('number.your_selected_hot_water_temperature') | float(0)
             > states('input_number.hot_water_setpoint_normal') | float(999) + 0.5
             and not is_state('binary_sensor.boiler_hot_water_heat_now_request', 'on') }}
        for:
          minutes: 10
    variables:
      normal: "{{ states('input_number.hot_water_setpoint_normal') }}"
      current: "{{ states('number.your_selected_hot_water_temperature') }}"
      highest: "{{ state_attr('number.your_selected_hot_water_temperature', 'max') }}"
    conditions:
      - "{{ not is_state('binary_sensor.boiler_hot_water_heat_now_request', 'on') }}"
      - "{{ highest | float(0) <= 0 or highest | float >= normal | float(0) }}"
      - "{{ is_number(normal) and is_number(current) and (current | float - normal | float) | abs > 0.5 }}"
    actions:
      - action: mqtt.publish
        data:
          topic: ems-esp/boiler
          payload: '{"cmd": "dhw.seltemp", "data": {{ normal }}}'
```

Polecenia EMS-ESP i jego encje w Home Assistancie różnią się trochę między wersjami: sprawdź
polecenie dla swojego urządzenia na stronie EMS-ESP „Commands and API Reference”. Tam, gdzie
liczba EMS-ESP jest w Home Assistancie, przykład ogólny z góry robi to samo przez
`number.set_value`.

**ESPHome OpenTherm.** Komponent nie ma jednorazowego ładowania. Podnieś jego liczbę zadanej
ciepłej wody (tę ustawioną przez `t_dhw_set`) i przywróć ją: to jest przykład ogólny z góry, z tą
liczbą jako Twoją encją i bez innej zmiany. ESPHome wysyła wartość do kotła w każdym cyklu i ją
trzyma, więc przywrócenie musi nastąpić: wartość zostawiona podniesiona zostaje podniesiona. Daj
liczbie bezpieczne `initial_value` (zwykła wartość zadana), żeby po restarcie urządzenia kocioł
dostał tę wartość, a nie ostatnie podniesienie.

**Nie sprawdzono.** Czy kocioł trzyma zadaną ciepłej wody (OpenTherm ID 56, `seltemp` w EMS-ESP) w
pamięci, która przeżywa zanik zasilania, i jak jej zużycie się sumuje, nie wiadomo dla żadnego
kotła: traktuj każdy zapis jako koszt, jak wyżej. Nie wiadomo też, jak długo podniesiona wartość
zadana musi się utrzymać, zanim ładowanie ruszy: wtyczka kończy prośbę, gdy kocioł zaczyna grzać
wodę użytkową, dlatego przywracanie na to czeka. Polecenia powyżej pochodzą z dokumentów i kodu
interfejsów; nie były próbowane na prawdziwym kotle.

Przywracanie w przykładach OpenTherm Gateway i EMS-ESP porównuje z tym, co kocioł odczytuje z
powrotem, a nie z tym, co zapisano. Tam, gdzie odczyt kotła nie podąża za zapisem, siatka
bezpieczeństwa nie widzi podniesionej wartości: sprawdź raz ręcznie, czy odczyt podąża za zapisem.
Nie sprawdzono też, czy liczba EMS-ESP w Home Assistancie ma atrybut `max`; obejrzyj atrybuty
liczby, zanim na niej polegasz.

Jeśli przed aktualizacją był wskazany skrypt „grzej wodę teraz”, uruchamiaj go tak samo:
automatyzacją na prośbę, której akcją jest `script.turn_on` z Twoim skryptem.

<a id="troubleshooting"></a>

## 14. Rozwiązywanie problemów

- **Sterowanie się nie włącza albo stan sterowania mówi „Niedozwolone”.** Atrybuty encji
  **Sterowanie** (`blockers_text`, `blocked_by_text`) mówią, czego brakuje; zgłoszenie w Naprawach zwykle mówi,
  co zrobić.
- **Stan sterowania zostaje „Oddane kotłu”.** Wtyczka się wycofała — inny sterownik, kocioł
  ignorujący „grzanie wył.”, alarm ustawiony na oddanie. Usuń przyczynę, potem potwierdź
  **Przywróć sterowanie** w naprawie albo wyłącz i włącz sterowanie.
- **Wtyczka nie zna żadnego pokoju albo któregoś brakuje.** VT przekazuje termostat dopiero
  wtedy, gdy go uruchamia: po pierwszej instalacji uruchom ponownie Home Assistanta albo raz
  przeładuj wpisy VT. Pokój liczy się tylko z zaznaczonym **Używane przez kocioł centralny**
  w jego termostacie w VT; zgłoszenia w Naprawach podają termostaty, którym tego brakuje.
- **Diagnoza mówi „Jeszcze za mało danych” albo brakuje czujnika.** Czujniki **Funkcje** i
  **Problemy z sygnałami** wskazują brakujące albo nieświeże sygnały.
- **„Sygnały” są wyłączone.** Płomień albo zasilanie jest nieświeże lub nieznane: sprawdź
  integrację kotła albo limit wieku sygnału ([Świeżość danych](#68-świeżość-danych)).
- **Włączony alarm.** [Tabela alarmów](#7-alarmy-i-zgłoszenia-w-naprawach) mówi, co każdy znaczy i co zrobić.
- **Pokój woła, a kocioł nie startuje.** Gdy włączony jest limit otwartych zaworów
  albo **Najkrótsza przerwa po grzaniu**, spójrz na **Grzanie wstrzymane** i jego
  atrybuty. `reason`, `openings_sum` i `start_above` mówią, czy przerwa jeszcze trwa, czy zawory są
  dość otwarte, czy któregoś nie da się odczytać ([4.3](#czujnik-grzanie-wstrzymane)).
  `small_rooms_wait` znaczy, że oznaczony pokój czeka na inne
  ([4.3](#pokoje-za-małe-na-samodzielne-grzanie)).
- **Alarm braku przepływu przychodzi często.** Kocioł pali albo jego pompa ma wybieg przy zamkniętych
  zaworach. Sprawdź, jak woła VT: według liczby urządzeń, gdy wszystkie pokoje są na przekaźnikach,
  a w innych domach według mocy, z progiem powyżej mocy małych pokoi
  ([4.3](#43-kiedy-grzanie-się-włącza-i-wyłącza)). Gdy alarm przychodzi już po zgaśnięciu palnika,
  wybieg pompy jest długi: pomaga obejście, a z VT 14 opcja **Trzymaj ostatnie zawory otwarte do
  zatrzymania pompy**.
- **Grzejnik zostaje ciepły, choć pokój już nie woła.** Gdy włączone jest **Trzymaj ostatnie zawory
  otwarte do zatrzymania pompy**, spójrz na **Zawór trzymany otwarty**: dopóki jest włączony, zawór jest
  otwarty celowo, najwyżej 20 minut po grzaniu. Gdy włączony jest alarm **Trzymany zawór się nie
  zamknął**, sprawdź zawór ([7.2](#72-sterowanie)).
- **Wszystkie pokoje grzeją tym samym niskim udziałem, a dom stygnie.** VT mógł przełączyć je w
  tryb bezpieczny: przez czas swojego opóźnienia bezpieczeństwa nie dostał nowej wartości z
  czujnika zewnętrznego albo z termometru pokojowego. Alarm „VT nie dostaje nic nowego z czujnika
  zewnętrznego” i jego zgłoszenie mówią, czy chodzi o zewnętrzny
  ([4.11](#411-obok-algorytmów-stref-vt)). Sprawdź czujnik, jego baterię i łączność.
- **Logi.** Szczegółowe logowanie:

  ```yaml
  logger:
    logs:
      custom_components.vtherm_smart_boiler: debug
  ```

  Do zgłoszenia problemu dołącz pobraną diagnostykę. Pod `read_failures` wymienia ona to, czego
  wtyczka nie mogła odczytać od startu Home Assistanta ([Co zostaje lokalnie](#what-stays-local)).
  Mówi też, kiedy sterowanie
  ostatnio użyło swojego jednego dziennego ponowienia wobec innego sterownika i od kiedy
  przysługuje następne (w `rewrites`): po tym jednym ponowieniu zmiana innego sterownika od razu
  powoduje ustąpienie — tak ma być.

<a id="known-limitations"></a>

## 15. Znane ograniczenia

- **Zmiany, których nie widać w odczycie zwrotnym:** grzanie wyłączone albo tryb letni na panelu
  kotła, blokada kotła, aplikacja producenta, limit modulacji innego sterownika, zezwolenie na
  ciepłą wodę, kocioł obcinający nastawę za bramką — bramka wciąż pokazuje wartość wtyczki. Widać
  je tylko po skutkach: brak oznak grzania kotła, gdy VT woła (po 30 minutach).
- **Kocioł obcinający stałą nastawę** wygląda jak inny sterownik: niższa wartość jest uznawana za
  własny limit kotła dopiero wtedy, gdy wtyczka wysłała wartości różniące się o co najmniej 1 °C.
  Przy jednej stałej wartości jest raz zapisywana ponownie, a druga zmiana w ciągu 24 h każe
  wtyczce się wycofać.
- Jeden kocioł na Home Assistant (jeden wpis). Bez pomp ciepła i sterowania ciepłą wodą. Zawory
  pokoi należą do VT: wtyczka tylko odkłada zamknięcie ostatnich, i to po włączeniu osobnej opcji
  ([4.3](#trzymaj-ostatnie-zawory-otwarte-do-zatrzymania-pompy)).
- **Zawór mieszający:** tylko regulator, który przyjmuje temperaturę zadaną, albo zawór, który
  przyjmuje położenie; siłownik trójpunktowy na dwóch przełącznikach nie jest prowadzony. Pompa
  obiegu zostaje po stronie instalacji. Wtyczka nie porusza od czasu do czasu zaworem przeciw
  zacinaniu, jak codziennie robią to regulatory producentów kotłów.
- Sterowanie temperaturą wody wymaga przełącznika grzania wł./wył. (poza EMS-ESP); bramka z
  termostatem wł./wył. na zaciskach to tylko monitor.
- Kocioł centralny VT musi być ustawiony, z poleceniami na pomocniku, za którym idzie wtyczka.
- Kilka obiegów zasilanych prosto z kotła wymaga odpowiedzi o wodę każdego z nich, zanim ruszy
  sterowanie ([4.10](#410-obiegi-i-strefy)). Ustawiany jest tylko jeden obieg mieszany przez sam
  kocioł, tylko przez ESPHome i przez EMS-ESP bez jednostki sterującej kotła; nikt jeszcze nie
  potwierdził sposobu przez EMS-ESP na prawdziwym module. Obieg, którego temperatury nie da się
  ustawić z zewnątrz, nie jest sterowany.
- **Brak obietnicy mniejszej liczby startów ani oszczędności gazu** z samego wyboru wody: nikt nie
  porównał go ze zwykłą krzywą pogodową w domu z podłogówką i grzejnikami
  ([4.4](#44-temperatura-wody)).
- Kocioł, który trzyma własną krzywą grzewczą, gdy wtyczka wysyła „wyłącz”, jest zapewne nadal
  brany za inny sterownik ([6.2](#62-zmiany-z-zewnątrz)). Wtyczka nie ma jeszcze zabezpieczenia
  dla kotła na EMS-ESP, który nie puszcza nastawy albo ignoruje „wyłącz”
  ([5.8](#58-ems-esp)).
- Wtyczka nie trzyma wody przy czujniku sprzęgła hydraulicznego i nie steruje pompą ani zaworem
  strefowym obiegu zasilanego prosto.
- Połączenie, które tylko czyta („Inna integracja, tylko odczyt”), to tylko monitor: nic nie jest
  zapisywane ([5.1](#51-ścieżki-zapisu)).
- Przekaźnik trzeba potwierdzić jako osobny styk, a nie ustawienie zapisywane w pamięci kotła,
  zanim ruszy sterowanie ([5.4](#54-przekaźnik-kocioł-włwył)).
- Prognozy są zapisywane, ale sterowanie jeszcze z nich nie korzysta.
- W instalacji Home Assistant poza jego kontenerem albo obrazem systemu Home Assistant instaluje
  razem z wtyczką biblioteki integracji MQTT i OpenTherm Gateway, nawet jeśli nie używasz żadnej z
  nich; bez dostępu do sieci w tym momencie wtyczka się nie uruchomi.

<a id="removal"></a>

## 16. Usuwanie

1. Możesz najpierw wyłączyć sterowanie (**Tryb sterowania**, odznacz **Sterowanie włączone**) i
   sprawdzić, że kocioł wrócił do własnego sterowania.
2. Usuń wpis: Ustawienia → Urządzenia oraz usługi → Smart Boiler for Versatile Thermostat → Usuń.
   Wtyczka oddaje kocioł, przywraca zadaną ciepłej wody, którą jej dawne wbudowane „grzej wodę
   teraz” wciąż zostawiło podniesioną, i usuwa swój zapisany stan, dziennik, historię pokoi i
   prognozy. Jeśli oddania nie dało się potwierdzić albo zadanej nie dało się przywrócić, po
   usunięciu zostaje zgłoszenie w Naprawach: zrób to ręcznie. Zatrzymanie oddaje kocioł jak
   każde inne wyjście, więc nie zostawia „grzania wyłączonego” na bramce
   ([5.2](#52-co-oznacza-oddanie-sterowania)). Zawór pokoju trzymany otwarty dla pompy jest
   zamykany; gdy odczyt tego nie potwierdza, wymienia go zgłoszenie naprawy **Zawór mógł pozostać
   otwarty**.
3. Usuń ją w Marketplace albo w HACS (albo usuń jej folder) i uruchom ponownie Home Assistant.
4. Aby kocioł centralny VT znów sterował kotłem, skieruj jego polecenia z powrotem na kocioł w
   centralnej konfiguracji VT.
