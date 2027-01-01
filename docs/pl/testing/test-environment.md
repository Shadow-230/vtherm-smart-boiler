[English version](../../en/testing/test-environment.md)

# Testowy Home Assistant

Status: aktualny.

Home Assistant w Dockerze, w dedykowanym kontenerze LXC na Proxmox, z wtyczką, Versatile Thermostat,
SmartPI i symulatorem kotła tylko do testów (`sim/custom_components/boiler_sim`). Wersje na instancjach
testowych zmieniają się tylko na polecenie użytkownika (użytkownik, 2026-11-17): Home Assistant przez
`--ha WERSJA` przy wdrożeniu, VT i SmartPI albo dołączone do projektu, albo własne instancji (`--own-vt`,
§3); każdy raport z testów zapisuje wersje, które zastał jego przebieg. Wtyczka wymaga Home Assistanta
2026.11.0 lub nowszego (2026.10.4 do 0.2.4). Scenariusze akceptacyjne działają tu
(`docs/en/development/plans/plan-0.2.md`, J4), zanim cokolwiek trafi do prawdziwego kotła.

Claude łączy się z tą instancją dopiero po tym, jak powiesz, że zaczynamy, tylko pod adresem z
`devenv/local.env` i z żadną inną instancją Home Assistant.

## 1. Kontener LXC (ty — J2)

Nowy LXC tylko do testów. SSH Claude'a sięga tego kontenera i niczego więcej. Zapora sieciowa stoi
na hoście Proxmox, poza kontenerem, więc nic w jego wnętrzu — ani Docker, ani użytkownik wdrożeniowy,
ani Claude — nie może jej zmienić (decyzja użytkownika z 2026-10-08).

- Nowy, nieuprzywilejowany kontener Debian 13 z `nesting=1` i `keyctl=1`, używany do niczego innego:
  2 rdzenie, 2 GB pamięci (4 GB jest wygodniejsze), 32 GB dysku.
- Sieć: stały adres IPv4 (zapora kontenera opisana niżej ma wyłączone DHCP), bez adresu IPv6
  (IPv6 „Static” z pustym polem) i publiczny serwer DNS w ustawieniach DNS kontenera (na przykład
  `1.1.1.1`), żeby kontener nie potrzebował niczego w sieci domowej. Jeśli sieć domowa nie wypuszcza
  DNS do internetu, zezwól zamiast tego na DNS routera, regułą
  `OUT ACCEPT -dest <router-ip> -p udp -dport 53` i tą samą z `-p tcp`, nad
  regułami `OUT DROP`.
- Docker Engine z wtyczką compose, z repozytorium Dockera dla Debiana.
- Użytkownik wdrożeniowy, który loguje się kluczem SSH i należy do grupy `docker`.
- Zapora na hoście Proxmox, filtrująca tylko ten kontener:
  1. Najpierw sprawdź, co już tam jest, w powłoce hosta (węzeł → Shell):
     `ls /etc/pve/firewall/`. Plik gościa z `enable: 1` zaczyna filtrować tego gościa,
     gdy zapora Datacenter jest włączona; gość bez pliku zachowuje swój ruch bez zmian.
     `cluster.fw` i `host.fw` węzła nie powinny zawierać reguł, których nie znasz.
  2. Kontener → Network → `net0` → zaznaczone Firewall.
  3. Reguły kontenera: zapisz poniższy plik jako `/etc/pve/firewall/<CT ID>.fw` w powłoce hosta
     albo wpisz to samo w kontener → Firewall. Sprawdź tam, czy każda reguła pokazuje „On” i czy
     jego Options mówią: Firewall: Yes, DHCP: No (Proxmox może domyślnie pokazywać Yes),
     Input policy DROP, Output policy ACCEPT.
  4. Datacenter → Firewall → Options: najpierw Input Policy ACCEPT, żeby host i inni goście
     byli osiągalni jak dotąd (domyślnie Proxmox odrzuca cały ruch do hosta, oprócz jego strony
     WWW i SSH z sieci lokalnej); potem Firewall: Yes. Ustawienie Firewall z powrotem na No
     albo `pve-firewall stop` w powłoce hosta cofa to od razu.

  ```
  [OPTIONS]
  enable: 1
  dhcp: 0
  policy_in: DROP
  policy_out: ACCEPT

  [RULES]
  IN ACCEPT -p tcp -dport 22
  IN ACCEPT -p tcp -dport 8123
  OUT DROP -dest 10.0.0.0/8
  OUT DROP -dest 172.16.0.0/12
  OUT DROP -dest 192.168.0.0/16
  OUT DROP -dest 100.64.0.0/10
  OUT DROP -dest 169.254.0.0/16
  OUT DROP -dest fc00::/7
  OUT DROP -dest 2000::/3
  ```

  Wchodzące (In): tylko SSH i strona Home Assistanta; odpowiedzi na nie przechodzą. Wychodzące
  (Out): internet (obraz, repozytorium Dockera, PyPI, DNS), ale żadnych nowych połączeń z czymkolwiek
  w sieci domowej, bez względu na adres — z produkcyjnym Home Assistantem, jego brokerem i bramką oraz
  z każdym innym urządzeniem (przekaźniki, ESPHome, moduł Wi-Fi kotła); przy wyłączonym IPv6 w ogóle
  bez IPv6. Kontener Home Assistanta też wychodzi z LXC przez `net0`, więc reguły go obejmują; ruch
  między kontenerami wewnątrz LXC (na przykład testowy broker) nigdy go nie opuszcza.
- Sprawdzenie (T-25), przy włączonej zaporze: każda próba połączenia TCP z każdym portem usługi
  produkcyjnego Home Assistanta, jego brokera i bramki oraz z jeszcze jednym urządzeniem w domu (na
  przykład ze stroną WWW routera) musi skończyć się przekroczeniem czasu — z kontenera i z samego LXC.
  Odmowa to porażka: oznacza, że pakiet dotarł do celu. Przez IPv6 (tam, gdzie sieć domowa go ma)
  zaliczone jest też „brak trasy”: IPv6 jest wyłączone. Z kontenera z obrazem, na którym
  działa Home Assistant (polecenie pobiera obraz), dla każdego adresu i portu:

  ```
  docker run --rm --entrypoint python3 ghcr.io/home-assistant/home-assistant:stable -c "
  import errno, socket, sys
  host = sys.argv[1]
  try:
      socket.create_connection((host, int(sys.argv[2])), 5); print('REACHABLE')
  except TimeoutError:
      print('blocked')
  except OSError as e:
      if e.errno == errno.ENETUNREACH and ':' in host:
          print('blocked (no IPv6 route)')
      else:
          print('REACHABLE or rejected:', e)" '<ip>' <port>
  ```

  Z samego LXC, jako użytkownik wdrożeniowy — kod wyjścia 124 oznacza „blocked”, a dla adresu IPv6
  także „Network is unreachable”:

  ```
  timeout 6 bash -c 'exec 3<>/dev/tcp/<ip>/<port>'; echo $?
  ```

  Zalicza się tylko „blocked”. Najpierw uruchom oba sprawdzenia raz dla adresu i portu, do których muszą
  się dostać (np. publiczny serwer WWW na porcie 443): muszą wypisać REACHABLE i 0, co pokazuje, że samo
  sprawdzenie działa. Powtórz całe sprawdzenie po ponownym uruchomieniu LXC. Ty robisz je w J2; Claude
  powtarza je przez SSH dopiero po tym, jak powiesz, że zaczynamy J4, a wtedy także jako
  `docker exec ha-test python3 -c "…"` wewnątrz działającego Home Assistanta.
- Dostęp do internetu, żeby pobrać obraz i wymagania Pythona dla VT (`vtherm_api` z PyPI).
  Home Assistant instaluje `vtherm_api` przy pierwszym uruchomieniu, i nie musi to być wersja,
  do której przypięte są testy (`pyproject.toml`); raport z J4 zapisuje zainstalowaną wersję
  (zadanie CI z najnowszym `vtherm_api` uruchamia to samo zestawienie).

## 2. Dostęp dla Claude'a (ty — J2)

Claude dostaje SSH tylko do tego kontenera, jako użytkownik wdrożeniowy: bez konta, klucza ani tokena do
hosta Proxmox, więc zapora na nim jest poza jego zasięgiem.

1. Wygeneruj parę kluczy tylko dla tego projektu, wewnątrz projektu (ignorowaną przez git):
   `ssh-keygen -t ed25519 -N "" -f devenv/ssh/id_ed25519`. Dodaj `devenv/ssh/id_ed25519.pub` do
   `~/.ssh/authorized_keys` użytkownika wdrożeniowego na LXC.
2. Skopiuj `devenv/local.env.example` do `devenv/local.env` i wpisz host, użytkownika SSH, katalog na
   LXC i adres URL.
   Tego katalogu wdrożenie nie tworzy: utwórz go sam na LXC, a w nim pusty plik znacznika
   `.vtherm-smart-boiler-test-ha` (`touch .vtherm-smart-boiler-test-ha`), który mówi wdrożeniu, że ten
   host to testowy LXC — bez niego nic nie jest kopiowane i Home Assistant nie jest restartowany
   (PB-87).
3. Po pierwszym uruchomieniu i pierwszej konfiguracji, czyli onboardingu (sekcja 3): utwórz długoterminowy token dostępu
   (profil → Security → Long-lived access tokens) i wpisz go do `TEST_HA_TOKEN`.

## 3. Wdrożenie

- Testowy Home Assistant dostaje kod z GitHuba, nigdy z lokalnej kopii (właściciel, 2026-12-20).
  Każde wdrożenie pobiera świeżą kopię najnowszego `qas` z GitHuba do `.tmp/` (folder
  `deploy.XXXXXX`), wysyła pliki tego commita i usuwa kopię, gdy skrypt kończy się sam, po
  odmowie oraz po `INT`, `TERM` lub `HUP`. Gdy proces zostanie zabity wprost (`kill -9`), kopia
  zostaje: to folder `deploy.*`, który następne wdrożenie wymienia i zostawia w spokoju. Żaden plik wtyczki, symulatora ani `devenv/` z bieżącego repozytorium nie jest wysyłany: zmiana
  niescalona do `qas` nie trafi na instancję testową, a niezatwierdzona zmiana w kopii nie jest
  ani wysyłana, ani liczona. `--config NAME` bierze `devenv/config/NAME.yaml` z `qas`; plik, który
  istnieje tylko lokalnie, jest odrzucany. Sam skrypt musi być skryptem z `qas`, bajt w bajt:
  kopia, w której skrypt różni się od skryptu z `qas` choćby jednym bajtem (nowszy, starszy albo
  edytowany), jest odrzucana. Najpierw trzeba podciągnąć skrypt do `qas`.
- Inna gałąź jest wysyłana tylko na słowo właściciela dla tej gałęzi (właściciel, 2026-12-25), by
  zmianę dało się przetestować, zanim zostanie scalona: `--owner-branch NAME` bierze gałąź `NAME`
  tego samego repozytorium na GitHubie zamiast `qas`. Razem z nim `--commit HASH` (pełny skrót
  z 40 cyfr) bierze wcześniejszy commit tej gałęzi zamiast najnowszego, więc gałąź, która poszła
  dalej w trakcie testu, można wdrożyć jeszcze raz taką, jaka była. Sam skrypt musi być wtedy
  skryptem tego commita, bajt w bajt, tak jak w innym razie musi być skryptem z `qas`. Bez tych
  argumentów wysyłany jest najnowszy `qas` i nic niescalonego do `qas` nie trafi na host
  testowy. Błędne argumenty kończą się kodem 2: nazwa, która nie jest zwykłą nazwą gałęzi,
  `--owner-branch` podane dwa razy, `--commit` bez `--owner-branch` albo skrót, który nie jest
  pełny. Gałąź, której GitHub nie ma, albo commit spoza historii gałęzi na GitHubie jest
  odrzucany (`Refused:`, kod 6). Gdzie ta część mówi `qas`, tam podana gałąź go zastępuje.
- VT i SmartPI są jedynym wyjątkiem: to nie jest kod tego projektu i nadal pochodzą z `vendor/`.
  Przed każdym wdrożeniem robione są dwa sprawdzenia (warunek właściciela, 2026-12-20):
  1. Każde dowiązanie w `vendor/custom_components/` musi wskazywać folder, który podaje przypięcie
     w testach (linie `fetch` w `.github/actions/test-env/action.yml`, w wersji z `qas`) — folder,
     a nie każdy plik w nim.
  2. Z GitHuba czytane jest najnowsze zwykłe wydanie każdego z nich (bez logowania; dwa odczyty na
     wdrożenie lub próbny przebieg, a GitHub pozwala na 60 na godzinę bez logowania). Jeśli to
     przypięcie z testów, wdrożenie idzie dalej. Jeśli wyszło nowsze wydanie, wdrożenie
     zatrzymuje się i podaje oba. Decyduje wtedy właściciel: najpierw zmienia się przypięcia
     (pull request) albo to jedno wdrożenie idzie dalej z `--owner-declined NAME=TAG` (`NAME` to
     `versatile_thermostat` albo `vtherm_smartpi`, `TAG` to to najnowsze wydanie). Słowo
     właściciela dotyczy tylko tego wydania: następne znów zatrzyma wdrożenie. Tak samo zatrzymuje
     je przypięcie wyprzedzające najnowsze wydanie (wydanie wycofane). Tak samo zatrzymuje je
     najnowsze wydanie, które ma wersję przypięcia, ale stoi na innym commicie (przesunięty tag):
     decyduje właściciel, jak przy nowszym wydaniu.

  Dowiązanie w `vendor/`, które nie jest przypięciem z testów, zatrzymuje wdrożenie:
  uruchom `scripts/env.sh python scripts/vendor_pins.py --apply`. Ustawia VT, SmartPI i
  `vtherm_api` na wydania przypięte w `qas` na GitHubie, nigdy na inne: nowe wydanie wymaga
  najpierw słowa właściciela i pull requestu (właściciel, 2026-12-26). Bez `--apply` mówi tylko,
  co się różni. Nic nie zmienia, gdy w projekcie działają testy.

  `--own-vt` nie robi żadnego z tych sprawdzeń i nie wysyła ani VT, ani SmartPI (zob. niżej);
  zapis ma wtedy `own`.
- Samo `--owner-declined` bywa odrzucone. Podane z `--own-vt`, dwa razy dla jednego składnika,
  dla nieznanego składnika albo nie jako `NAME=TAG` jest złym argumentem: kod wyjścia 2, zanim
  cokolwiek się stanie. Podanie tagu, który nie jest najnowszym wydaniem, jest odrzucane, a linia
  podaje najnowsze. Podane tam, gdzie najnowsze wydanie jest przypięciem z testów, jest odrzucane
  („nothing to decline”).
- `scripts/deploy_test.sh --dry-run` robi to wszystko, więc potrzebuje sieci do GitHuba. Nadal nie
  czyta klucza ani `devenv/local.env` i łączy się tylko z GitHubem. Wypisuje zapis, pokazuje, co
  zostałoby wysłane, i niczego nie zapisuje.
- Zatrzymanie w tej części to jedna linia na standardowym wyjściu błędów, która zaczyna się od
  `Refused:` i kończy `Nothing was sent to the test host.`, z kodem wyjścia 6. Z hostem testowym
  nie ma połączenia i nic tam nie jest zastępowane. Zły argument kończy się kodem 2, brak czegoś
  tutaj (przed jakąkolwiek siecią) kodem 1, a odmowy samego hosta kodami 3 do 5. Brak czegoś
  tutaj to: dowiązanie w `vendor/`, `python3` (chyba że podano `--own-vt`) i, przy prawdziwym
  wdrożeniu, `devenv/local.env` albo klucz. Folder `deploy.*`
  zostawiony w `.tmp/` przez inne wdrożenie albo przerwane jest pomijany i wymieniany w jednej
  linii (`Left alone: …`). Pliki są pakowane do folderu tymczasowego, zanim nastąpi połączenie z
  hostem. Plik, którego `tar` nie może odczytać (dowiązanie w `vendor/`, które donikąd nie
  prowadzi, albo nieczytelny plik), daje linię `Refused:` z „the files could not be packed” i
  słowami samego `tar`, kod wyjścia 6; z hostem nie ma połączenia.
- Co wypisuje wdrożenie (standardowe wyjście), w tej kolejności: próbny przebieg najpierw
  wypisuje `Would deploy to …`; potem `Source: <gałąź> on GitHub (<adres>), commit
  <commit>.` (`qas` albo gałąź podana w `--owner-branch`), a z tym argumentem linię `Sent on the
  owner's word (--owner-branch).`; po jednej linii dla VT i SmartPI — że to przypięcie z testów i najnowsze wydanie,
  albo że wyszło nowsze, pominięte na słowo właściciela (`--owner-declined`); z `--own-vt` jedna
  linia `VT and SmartPI: the instance's own (--own-vt).`; linię o Home Assistancie; przy
  prawdziwym wdrożeniu, po krokach na hoście, `Deployed to <host> (container …, port …); Home
  Assistant is restarting.`; i potem zapis w jednej linii: `Record: SOURCE=github
  BRANCH=<gałąź> COMMIT=<commit> TREE=<tree> VT=<wersja> SMARTPI=<wersja> VT_NEWEST=<tag>
  SMARTPI_NEWEST=<tag>`. Próbny przebieg wypisuje zapis po linii o Home Assistancie, a po zapisie
  listę plików, które by wysłał.
- Prawdziwe wdrożenie trzyma zapis w pliku `deployed.txt` w katalogu instancji na maszynie
  testowej (`TEST_HA_DIR` albo `TEST_HA_DIR_N`), dziewięć linii: `DEPLOYED_AT=` (czas UTC albo
  `unknown`, gdy zegar maszyny nie dał odpowiedzi), `SOURCE=github`, `BRANCH=` (`qas` albo gałąź
  wysłana na słowo właściciela), `COMMIT=`, `TREE=`, `VT=`,
  `SMARTPI=`, `VT_NEWEST=`, `SMARTPI_NEWEST=` (cztery ostatnie to `own` z `--own-vt`). Każda
  instancja ma własny. Nie ma linii `CHANGES` ani commita `unknown`: gdy commita nie da się
  odczytać, wdrożenie jest odrzucane. Poprzedni zapis jest usuwany, gdy wymieniany jest pierwszy
  plik, a nowy powstaje, gdy wszystkie pliki są na miejscu. Wdrożenie przerwane przed jakąkolwiek
  zmianą zostawia poprzedni zapis bez zmian; przerwane w trakcie nie zostawia żadnego, nigdy
  takiego, który podaje pliki, których już nie ma.
- Raport i pull request z `qas` do `main` podają przetestowany commit z tego zapisu i mówią, czy
  jego drzewo jest drzewem idącym do `main`.
- J4 sprawdza zapis na starcie. Sesja testowa wdraża (najnowszy `qas` albo gałąź wskazana przez właściciela), staje na commicie, który
  wypisało wdrożenie (pobiera `qas` albo tę gałąź z `origin`, potem przechodzi na ten commit;
  program porównuje commit, nie nazwę gałęzi) i uruchamia
  scenariusze. Zanim cokolwiek połączy się z Home Assistantem, program robi te sprawdzenia, w tej
  kolejności. Przy pierwszym, które nie przejdzie, kończy jedną linią, `J4 refused: …`, i kodem
  wyjścia 1.
  1. Nie jest ustawione żadne z: `PYTHONPATH`, `NODE_OPTIONS`, `PYTHONPYCACHEPREFIX` (pusta
     wartość też się liczy jako ustawiona): postawiłyby inny kod albo kod z pamięci podręcznej
     z innego folderu w miejsce plików programu.
  2. `devenv/j4/lib.py` nie jest dowiązaniem (pliki programu muszą leżeć w kopii, w której są
     porównywane). Te dwa pierwsze sprawdzenia robione są, zanim przeczytany zostanie
     `devenv/local.env`.
  3. Katalog instancji jest ustawiony w `devenv/local.env`.
  4. `TEST_HA_SSH_USER` jest tam i jest zwykłą nazwą użytkownika. Program czyta
     `devenv/local.env` jako zwykłe linie `KEY=wartość`: bez cudzysłowów, bez `export`, bez
     komentarza po wartości. Skrypt wdrożenia czyta ten plik jak plik powłoki, więc wartość w
     cudzysłowie działa dla wdrożenia, a program ją odrzuca.
  5. `deployed.txt` instancji, odczytany raz przez SSH, ma `SOURCE=github` raz i podaje jeden
     `COMMIT` z 40 cyfr szesnastkowych (zapis starszego skryptu nie ma `SOURCE`: instancję trzeba
     najpierw wdrożyć jeszcze raz).
  6. Kopia repozytorium sesji ma ten commit.
  7. Każdy plik programu — całe `devenv/j4/` oraz `frontend/e2e/browser.mjs`, `checks.mjs` i
     `server.mjs` — jest plikiem z tego commita, bajt w bajt, i w `devenv/j4/` nie ma żadnego
     innego pliku (poza folderami `__pycache__/`). Komunikat o różniącym się pliku podaje commit i
     plik oraz mówi, by wdrożyć jeszcze raz albo stanąć na tym commicie. Możliwą przyczyną jest
     kopia z `core.autocrlf`, która zmienia każdy plik.

  Odczyt czeka najwyżej 30 s; zmienia to `J4_RECORD_TIMEOUT_S` (liczba całkowita od 1 do 9999;
  każda inna wartość jest pomijana i obowiązuje 30 s). Każdy wynik podaje wdrożony commit
  (pierwsze 8 cyfr) jako przetestowany kod.
- To sprawdzenie widzi pliki programu z danej chwili, a część z nich jest czytana później.
  Python importuje niektóre moduły programu w trakcie przebiegu: każdy jest porównywany w chwili
  ładowania i brany z pliku tylko wtedy, gdy bajty są nadal z wdrożonego commita, nigdy z
  pamięci podręcznej `.pyc`. Jeśli plik się zmienił, scenariusz kończy się błędem „the runner's
  files changed since this run began: …” (`ImportError`). Scenariusz z dashboardem (DB1)
  uruchamia też Node później, a ten czyta skrypt przeglądarki i jego trzy moduły dopiero wtedy.
  Dlatego pliki programu są porównywane jeszcze raz tuż przed startem Node, bez odczytu z hosta;
  jeśli któryś się zmienił, DB1 kończy się tym samym błędem. Zasada: nie przestawiaj kopii
  sesji na inny commit i nie edytuj plików programu, dopóki trwa przebieg. Jeśli to się stało,
  stań jeszcze raz na wdrożonym commicie (albo wdróż jeszcze raz) i powtórz scenariusz.
- Po zmianie skryptu każdą instancję wdraża się jeszcze raz, zanim J4 na niej ruszy: instancja z
  zapisem starszego skryptu jest odrzucana.
- `scripts/deploy_test.sh` wysyła wtyczkę, symulator (który niesie ze sobą swoją fizykę) z jego
  atrapą bramki tylko do testów i wstrzykiwaczem usterek `j4_faults`, `compose.yaml`,
  `compose.vendored.yaml`, konfigurację, którą nazywa `--config NAME` (`devenv/config/NAME.yaml`;
  domyślnie `devenv/config/configuration.yaml`) oraz — chyba że podano `--own-vt` — dołączone VT i
  SmartPI jako pliki — dowiązania do `vendor/` są zamieniane na pliki — jednym strumieniem tar
  przez SSH. Wysyła tylko pliki `qas` (albo gałęzi wskazanej przez właściciela) w stanie, jaki trzyma
  GitHub, więc lokalna zmiana nie trafia do żadnej instancji. Maszyna,
  która uruchamia skrypt, potrzebuje `git`, `curl`, `tar` i `ssh`, a także `python3`, chyba że
  podano
  `--own-vt` (czyta odpowiedź GitHuba; gdy brakuje `python3`, wdrożenie kończy się kodem 1 przed
  jakąkolwiek siecią). Na hoście testowym sam strumień potrzebuje tylko `tar`. Każda
  integracja zastępuje swoją starą kopię w całości. Potem skrypt uruchamia lub restartuje
  kontener.
- Wersje zmieniają się tylko na polecenie użytkownika. `--ha WERSJA` ustawia tag obrazu Home
  Assistanta; bez niego instancja zostaje przy tym, który ma (z jej `.env`, a bez niego z obrazu
  wskazanego w jej `compose.yaml`; bez obu wdrożenie się zatrzymuje). `--own-vt` nie wysyła ani VT,
  ani SmartPI i pomija `devenv/compose.vendored.yaml` w `COMPOSE_FILE`, więc instancja używa tych,
  które ma zainstalowane we własnym `config/custom_components`; jeśli ich tam nie ma, wdrożenie
  zatrzymuje się, zanim cokolwiek zmieni. Bez `--own-vt` dołączone wersje są jak dotąd montowane nad
  nimi tylko do odczytu.
- Pierwsze uruchomienie: otwórz adres URL, utwórz konto właściciela, ustaw lokalizację i jednostki metryczne.

W konfiguracjach nie ma `default_config`, więc nic nie skanuje sieci lokalnej. Do `config/`
kopiowana jest tylko wybrana konfiguracja, jako `configuration.yaml`; własne pliki instancji w tym
katalogu zostają nietknięte.

Symulator potrafi dołożyć inne obiegi grzewcze, w ustawieniach albo w czasie pracy. `circuits`
(albo usługa `boiler_sim.set_circuits`) wymienia obiegi zasilane wprost pompą własną, za stałym
zaworem termostatycznym albo mieszane przez kocioł lub moduł mieszający; bez listy wracają
skonfigurowane. `second_circuit` tworzy encje obiegu, który kocioł miesza sam, a
`boiler_sim.set_second_circuit` ustawia jego usterki. `lowest_water` (albo
`boiler_sim.set_lowest_water`) ustawia najniższą wodę, do jakiej pracuje kocioł, kto by o nią nie
prosił. Pola usług opisuje `sim/custom_components/boiler_sim/services.yaml`. Służą tylko do testów
i nie przechodzą przez restart.

## 4. Instalacja testowa

Ustawiana w interfejsie użytkownika — albo przez API w sesji J4, którą uruchamiasz (testy na
instancjach testowych uruchamiasz Ty), poleceniem `HA_INSTANCE=N scripts/env.sh python
devenv/j4/setup_instance.py ROLA` (gateway, starts, relay, entity albo standalone): tworzy to, czego
brakuje z punktów 1 do 5 (rola relay nie dostaje symulowanej bramki, punkt 4), raz restartuje
instancję i ustawia próg urządzeń VT na 1. Gdy Home Assistant wróci, zapisuje krzywą bazową tak,
jak robi to strona kotła (punkt 5), w każdej roli oprócz relay. W rolach standalone i entity daje
też wtyczce drugi obieg za zaworem mieszającym (zob. „Obieg z zaworem mieszającym” niżej). Z
argumentem `mqtt` zamiast roli dodaje tylko wpis MQTT Home Assistanta na brokerze stanowiska
(usługa `mqtt` z `compose.yaml`, uruchamiana tylko z jej profilem; na instancji entity, gdzie
działa N11), a restart nie następuje:

1. **Konfiguracja centralna VT**: z listą wyboru trybu centralnego i włączonym kotłem centralnym
   VT, z jego progiem liczby urządzeń na 1 (progi VT mają domyślnie 0, a 0 wyłącza próg, więc VT
   nigdy nie przełączyłby pomocnika), progiem mocy i opóźnieniem włączenia na 0, opóźnieniem
   bezpieczeństwa 1440 min, za którym idą strefy (punkt 2), oraz oboma poleceniami na pomocniku
   `input_boolean.j4_vt_central_boiler`, który ma każda konfiguracja w `devenv/config/`:
   `input_boolean.j4_vt_central_boiler/input_boolean.turn_on` i `…/input_boolean.turn_off`.
   O tym, czy kocioł grzeje, decyduje VT; wtyczka idzie za pomocnikiem (I12.8). Nigdy nie kieruj
   tych poleceń na symulowany kocioł.
2. **Jeden termostat VT na każdą symulowaną strefę** (`zone_living`, `zone_bedroom`, `zone_bath`):
   typ „over switch”; przełącznik bazowy `switch.boiler_sim_<zone>_valve`; temperatura pokojowa
   `sensor.boiler_sim_<zone>_temperature`; temperatura zewnętrzna `sensor.boiler_sim_outdoor`. W
   sypialni użyj SmartPI tylko w roli gateway (algorytm strefy, który się uczy; własny wpis SmartPI
   powstaje przed strefami); w każdej innej roli TPI w każdej strefie. Każda strefa jest liczona przez kocioł
   centralny VT. Opóźnienie bezpieczeństwa jest to z konfiguracji centralnej (punkt 1), 1440 min:
   VT uznaje za martwy czujnik, którego stan nie był zapisany przez czas tego opóźnienia (domyślnie
   60 min), i przełącza strefę w tryb bezpieczeństwa, a ustabilizowane pokoje symulatora albo stała
   temperatura zewnętrzna trzymają jedną wartość dłużej.
   W łazience wykrywanie okna czujnikiem, `binary_sensor.boiler_sim_zone_bath_window`, z własnymi
   ustawieniami okna o wartościach domyślnych VT (30 s, 30 s, strefa wyłączana) — konfiguracja
   centralna ich nie ma, a z nimi VT uznaje okno za nieustawione: W2 otwiera to okno
   (`devenv/j4/rooms.py`), a bez niego nie jest uruchamiany.
3. **Smart Boiler for Versatile Thermostat**:
   - Sygnały, podawane na poziomie zaawansowanym: `binary_sensor.boiler_sim_flame`,
     `sensor.boiler_sim_flow`, `sensor.boiler_sim_return`, `sensor.boiler_sim_modulation`,
     `binary_sensor.boiler_sim_dhw_active`, `sensor.boiler_sim_pressure` i
     `sensor.boiler_sim_outdoor`, z `binary_sensor.boiler_sim_ch_active` i
     `binary_sensor.boiler_sim_pump_running` oraz trzy sygnały usterek
     `binary_sensor.boiler_sim_low_pressure_fault`, `binary_sensor.boiler_sim_boiler_lockout`
     i `binary_sensor.boiler_sim_fault_indication`. Rola relay czyta tylko płomień, zasilanie,
     powrót, temperaturę zewnętrzną i pogodę, a stanu kotła nie bierze z przekaźnika. Role
     z bramką (gateway, starts, standalone) dodają odczyty zwrotne bramki (punkt 5); rola entity
     dodaje nastawę sterowania `sensor.boiler_sim_ch_setpoint`.
   - Pogoda: `weather.boiler_sim_weather`.
   - Ciepła woda: priorytet ciepłej wody zaznaczony, w każdej roli.
   - Kocioł: formularz pyta o połączenie (zależnie od roli: bramka OpenTherm, przekaźnik albo
     inna encja), źródło ciepła („gas”), typ kotła („combi”; w roli standalone kocioł
     jednofunkcyjny z zasobnikiem) i jego technologię („condensing”). Tryb sterowania to pełne
     sterowanie, w roli relay włącz/wyłącz. Jeden obieg niemieszany, który obejmuje wszystkie
     pokoje: trzy strefy VT, każda z zaznaczonym w VT „Używane przez kocioł centralny” (I12.11).
4. **Symulowana bramka** (każda rola oprócz relay): Settings → Devices & services → Add integration → „OpenTherm Gateway
   (simulator stub, test only)” → Submit. Jej wpis ma identyfikator bramki `sim`. To zamiennik tylko do
   testów, na symulatorze, w miejsce własnej integracji OpenTherm Gateway Home Assistanta, którą
   nadpisuje tylko w tej instancji (`scripts/deploy_test.sh` nigdzie indziej go nie wdraża).
5. **Sterowanie** (menu opcji, I8) w rolach z bramką. Role gateway i starts mają bramkę z
   termostatem; rola standalone ma samą bramkę, bez pytania o zaciski. Role entity i relay opisane
   są po tym punkcie. **Interfejs kotła** — połączenie bramki „Bramka z termostatem”, zaciski
   termostatu „Termostat OpenTherm” (identyfikator bramki `sim` jest pytany tylko tam, gdzie
   bramek jest kilka); **Ogrzewanie** — odczyty zwrotne
   `sensor.otgw_sim_boiler_control_setpoint` (nastawa grzania, którą dostał kocioł) i
   `binary_sensor.otgw_sim_boiler_master_ch_enabled` (grzanie włączone/wyłączone); **Urządzenie sterujące** —
   ścieżka zapisu „OpenTherm Gateway”, tylko dla wpisu utworzonego przed pytaniem o połączenie;
   **Krzywa grzewcza** — nachylenie 0,97, przesunięcie 1,3 i najniższa woda 20 °C (formularz pyta o
   najniższą wodę; nachylenie i przesunięcie zapisuje strona kotła, gdy Home Assistant wróci, tak
   samo w roli starts; własna krzywa roli starts — nachylenie 1,07, przesunięcie 1,7, najniższa
   woda 25 °C — przychodzi dopiero, gdy potem uruchomisz `base.py starts`, zob. „Kryterium startów
   na czterech instancjach” w rozdziale 5); **Połączenie z Versatile Thermostat** —
   pomocnik `input_boolean.j4_vt_central_boiler`. Program uruchamiający przywraca ten stan
   bazowy po każdym scenariuszu, który go zmienia (`devenv/j4/options.py`, zapisywany pozycja po pozycji
   w menu przez `devenv/j4/walk.py`; `tests/integration/test_j4_walk.py` przeprowadza ten sam stan
   bazowy przez prawdziwy przepływ opcji), także gdy scenariusz stanie w połowie, i włącza z
   powrotem każdy wpis strefy VT, który scenariusz wyłączył. Przed każdym scenariuszem sprawdza
   stan bazowy i rolę instancji — topologię bramki, której scenariusz potrzebuje, zapisaną krzywą
   instancji kryterium startów — i czyta jeszcze raz po 10 s, zanim odmówi, bo Home Assistant
   zapisuje zmianę na dysk kilka sekund później; scenariusz odrzucony albo taki, którego warunek
   wstępny nie jest spełniony (Q5, gdy SmartPI dopiero się uczy), ma wynik NOT RUN z powodem. B6
   restartuje katalog własnej instancji (`TEST_HA_DIR_N`). Każda konfiguracja podaje swoją rolę w
   `input_text.j4_role` (gateway, relay, entity, standalone, starts): scenariusz działa tylko na
   instancji swojej roli, a `base.py` ustawia tylko stan bazowy własnej roli. Sterowanie
   przełącza się przez „Tryb sterowania”, „Sterowanie włączone”, ściśle: gdy wpis jeszcze nie
   działa, zapis jest ponawiany przez 30 s, a odmowa kończy scenariusz porażką, chyba że ją
   przewiduje (G2, G3, R8, N3, N4, K5). B1, B2, B3 i B6 czytają też dziennik wtyczki
   (`vtherm_smart_boiler/journal`): oddanie kotła przed „zatrzymano” i ponowne przejęcie po
   „uruchomiono” — po zabiciu bez oddania. B1, B3, B5 i B6 sprawdzają też kopię historii
   (I14.23): start odczytał kopię, a potem rejestrator tylko od jej końca (diagnostyka wtyczki,
   `history_start`, i jej wiersz w logu), a dni i palenia na stronie kotła po starcie są takie
   same jak przed zatrzymaniem, końce palenia z dokładnością do sekundy — kopia trzyma pełne
   sekundy (F28) — (`devenv/j4/history_copy.py`). E4 i Q1 sprawdzają, że granica
   korekty komfortu jest zapisana dokładnie (L12); dopóki korekta jest niedostępna (I22), dają
   NOT RUN, tak jak Q5 i Q6.
   - Na poziomie zaawansowanym sygnał „Nastawa termostatu przewodowego”
     `sensor.otgw_sim_thermostat_room_setpoint` (własne ustawienie termostatu ściennego, 21 °C w godzinach 06:00–22:00
     i 17 °C poza tym czasem, UTC), tam gdzie symulator go pokazuje: konfiguracja gateway ma
     termostat ścienny, pozostałe go nie mają.
   - Rola entity nie ma bramki. Jej urządzenie sterujące to `number.boiler_sim_flow_setpoint` i
     `switch.boiler_sim_ch_enable`, oba zapisywane jako utrzymywane, z oddaniem wartością 0
     (własne sterowanie kotła); nie pyta o odczyty zwrotne, nastawę sterowania bierze z
     `sensor.boiler_sim_ch_setpoint`, a jej krzywa grzewcza jest jak wyżej. Rola relay ma ścieżkę
     przekaźnika: `switch.boiler_sim_relay` jako osobny styk, który zgłasza swój stan,
     wyłączony po włączeniu zasilania i w spoczynku, bez zegara wyłączania i bez własnego regulatora
     pokoju, i bez krzywej grzewczej.

Żaden okres monitorowania nie wstrzymuje sterowania (decyzja użytkownika z 2026-10-08): sterowanie można
włączyć, gdy tylko instalacja jest skonfigurowana; diagnoza kotła przychodzi po 7 dniach danych.

Inne ścieżki zapisu: każda rola ma w `devenv/config/` własną konfigurację. Rola gateway używa
`configuration.yaml`, domyślnej konfiguracji wdrożenia (nie ma `gateway.yaml`); pozostałe wysyła
się z `--config relay`, `--config entity`, `--config standalone` albo `--config starts`. Ścieżka
przez encje ma `write_type: held` i `ch_write_type: held` w bloku `boiler_sim:` pliku
`entity.yaml`, z `number.boiler_sim_flow_setpoint` i `switch.boiler_sim_ch_enable`; oddanie
sterowania przełącznikiem używa `switch.boiler_sim_external_control`. `device` w tym samym bloku
sprawia, że to urządzenie zachowuje się tak, jak opisuje je jeden z plików urządzeń samej wtyczki
(T9): `ems_esp` wygasa po czasie z pliku, a jego 0 oznacza wyłączenie grzania;
`esphome_opentherm` trzyma to, co dostało, do swojego restartu, a potem startuje od
`initial_setpoint` (bez niej — wartość nieznana). Przekaźnik (kocioł typu włącz/wyłącz) to
`relay.yaml`: ma blok przekaźnika i nie ma termostatu ściennego; tryb sterowania to „Wł./wył.
(przekaźnik)”, a ścieżka przekaźnika używa `switch.boiler_sim_relay`, podanego tak, jak daje go
blok, z zaznaczonym „Ten przekaźnik albo encja termostatu nie jest ustawieniem zapisywanym w
pamięci kotła”. Ścieżka MQTT przez firmware bramki wymaga brokera (stanowisko ma go: usługa `mqtt`
z `devenv/compose.yaml`, uruchamiana tylko z jej profilem) i `mqtt_topic` w konfiguracji — tylko
jeśli droga przez atrapę zawiedzie. Wdrożenie wysyła
tylko pliki `qas` w stanie, jaki trzyma GitHub, więc lokalna zmiana konfiguracji nie trafia do
żadnej instancji: zmiana idzie przez pull request do `qas` (rozdział 3) i stamtąd jest wdrażana.

Zasobnik ciepłej wody: konfiguracja bramki samodzielnej (`standalone.yaml`) ma go także, dla
prośby o ciepłą wodę wtyczki. Kocioł grzeje go według własnej nastawy, 50 °C, i własnej różnicy
załączenia, 5 K: zaczyna, gdy zasobnik jest więcej niż 5 K poniżej nastawy, i kończy na nastawie, a
ogrzewanie w tym czasie czeka. Zmieniona nastawa liczy się od razu. Zasobnik stoi na 48 °C i sam
nie traci ciepła, więc zmienia się tylko przy poborach i ładowaniach. Nastawę zapisuje się w
`number.boiler_sim_dhw_setpoint` (40–65 °C): symulator zachowuje to, co tam zapisano, przez restart
i przez awarię, tak jak bramka zachowuje wysłaną jej nastawę. Atrapa bramki pokazuje temperaturę
zasobnika (`sensor.otgw_sim_boiler_dhw_temp`, OpenTherm ID 26), nastawę potwierdzoną przez kocioł
(`sensor.otgw_sim_boiler_dhw_setpoint`, ID 56) i włączoną ciepłą wodę
(`binary_sensor.otgw_sim_boiler_master_dhw_enabled`); symulator pokazuje różnicę załączenia kotła
tak jak EMS-ESP, jako −5 K (`sensor.boiler_sim_dhw_hysteresis`). Atrapa każdej konfiguracji z bramką
pokazuje też liczniki zapłonów kotła: nieudane starty palnika
(`sensor.otgw_sim_boiler_unsuccessful_burner_starts`, ID 113) i zaniki płomienia
(`sensor.otgw_sim_boiler_flame_signal_too_low`, ID 114). Zaczynają od 0, przetrwają restart, a po
resecie bramki pokazują 0, dopóki bramka nie odczyta ich znowu. Dla roli bramki samodzielnej
`setup_instance.py` ustawia kocioł jednofunkcyjny z zasobnikiem i wybiera wszystkie te encje. Ta
sama konfiguracja ma własną odpowiedź stanowiska na prośbę, zbudowaną jak przykład z instrukcji
(I25): gdy `input_boolean.j4_answer_request` jest włączony, `j4_hot_water_request_raise` przy
włączeniu prośby ustawia nastawę zasobnika na normalną wartość z `input_number.j4_hot_water_normal`
(50 °C) plus 6 °C, nigdy powyżej maksimum encji; `j4_hot_water_request_put_back` przywraca normalną
wartość na zdarzenie wtyczki `vtherm_smart_boiler_hot_water_request_ended`, przy starcie Home
Assistanta i gdy nastawa stoi powyżej normalnej przez 10 minut bez trwającej prośby — nigdy wartości
odczytanej wcześniej, więc awaria nie może jej podnosić. Trzecia automatyzacja,
`j4_hot_water_request_ended`, wpisuje wynik każdego zdarzenia do
`input_text.j4_hot_water_request_ended`, który runner czyta, także po restarcie. Identyfikator encji
prośby zależy od nazwy wpisu, więc runner wpisuje go do `input_text.j4_hot_water_request`, a
wyzwalacz podniesienia czyta go stamtąd. Przed awarią runner zapisuje stany do przywrócenia Home
Assistanta, żeby przełącznik wrócił taki, jaki był.
Pomija wpis, który już istnieje, więc instancję skonfigurowaną wcześniej trzeba wyczyścić i
skonfigurować od nowa.

Symulowany dom, `average` we wszystkich konfiguracjach, reaguje na zmianę ze stałą czasową 22 h:
pokój o temperaturze 20 °C przy +3 °C na zewnątrz i wyłączonym grzaniu stygnie o około 0.65 K w
godzinę (L16; 40 h przed 2026-11-22). W `configuration.yaml` sypialnia, strefa ze SmartPI, jest
lekka i ma grzejnik 2.5 raza większy od jej obliczeniowego zapotrzebowania (`zones:
radiators_light_bedroom`). Nauka SmartPI od zera kończy się w niej po około 11 h w modelu
symulatora. Sypialnia w tempie reszty domu zatrzymuje się na około 20.0 °C, na górnej granicy
pasma nauki SmartPI, i nie kończy żadnej fazy (L15). Q5 ma wynik NOT RUN, dopóki ta nauka trwa.

Obieg z zaworem mieszającym (I28): konfiguracja stand-alone (`standalone.yaml`) i konfiguracja
encji (`entity.yaml`) grzeją salon podłogówką za zaworem mieszającym (`zones: shared_loop`,
`mixing:`). Sypialnia i łazienka mają nadal grzejniki zasilane wprost z kotła. Zawór miesza wodę
z kotła z powrotem z podłogi, a woda w tym obiegu płynie tylko wtedy, gdy pracuje pompa kotła.
Pełny skok zaworu trwa 120 s. Woda zmieszana za zaworem to `sensor.boiler_sim_mixed_water`;
widać też powrót z podłogi i położenie zaworu (`sensor.boiler_sim_mixing_return`,
`sensor.boiler_sim_mixing_valve_position`). Obie role sterują zaworem na dwa sposoby, które daje
wtyczka:

- stand-alone: napęd A, regulator, który przyjmuje temperaturę docelową,
  `number.boiler_sim_mixing_target` (20–55 °C, na starcie 30 °C); zaworem rusza sam regulator;
- encja: napęd B, zawór, który przyjmuje położenie, `number.boiler_sim_mixing_valve` (0–100 %,
  na starcie zamknięty); zaworem rusza wtyczka własną pętlą.

W tych dwóch rolach `setup_instance.py` dodaje w opcjach przez „Dodaj obieg” obieg „Floor”, gdy
wpis wtyczki już istnieje, a VT przekazał jej pokoje (próba co 5 s, najwyżej 3 min): salon,
oznaczony jako podłogówka; „zawór mieszający prowadzony przez wtyczkę”; najwyższa woda 45 °C;
czujnik wody zmieszanej podany wyżej; własna krzywa (nachylenie, które daje jej pokój z podłogówką, 0.5, zapisane przy zapisie; bez
przesunięcia — to strony, I28.9); napęd i
jego encja; potwierdzony własny ogranicznik bezpieczeństwa podłogi. Pierwszy obieg zachowuje
sypialnię i łazienkę. Symulator pamięta polecenie zaworu i temperaturę docelową regulatora przez
restart. Instancję skonfigurowaną wcześniej trzeba wyczyścić, wdrożyć z tą konfiguracją i
skonfigurować od nowa.

## 5. Co działa w J4

Program uruchamiający to `devenv/j4/`, a jego wyniki tworzą raport z testów danej wersji
(`docs/pl/testing/reports/README.md`). Ta strona wymienia każdy skrypt programu i mówi, gdzie
zapisują się wyniki przebiegu (`research/<date>-j4-results.md`, poza gitem).

Scenariusze akceptacyjne z `docs/en/development/plans/plan-0.2.md` (J4) działają najpierw w jednym procesie
(`tests/integration/test_acceptance.py`), a potem tutaj, przez API. Scenariusze używają usług symulatora
— `boiler_sim.set_outdoor`, `fail_signal` (sygnał kotła; `gateway`: bramka poza zasięgiem, jej polecenia
są gubione — utrata łączności; `relay`: stan przekaźnika nieznany;
`thermostat_setpoint`; sygnał usterki), `force_setpoint` (inny sterownik), `ignore_writes`,
`refuse_id1` (potwierdzone, potem porzucone), `clip_setpoint`, `drop_override` (pojedynczy powrót awaryjny),
`start_dhw`, `set_topology`, `set_zone_mode` (strefa wyłączona przez VT zamyka swój zawór),
`set_room_temperature` (jeden pokój ustawiany od razu, na przykład na 4 °C jak przy ochronie przed mrozem), `fail_room_sensor`
(termometr pokoju niedostępny), `freeze_room_sensor` (termometr pokoju zatrzymany na swojej
wartości, nadal dostępny — T3 wywołuje nim tryb bezpieczeństwa VT), `set_window` (czujnik okna pokoju `binary_sensor.boiler_sim_<zone>_window`
otwarty lub zamknięty; przy otwartym oknie pokój traci ciepło pięć razy szybciej), `reset_gateway` i
`restart_device` (utracone polecenie ze śladem), `set_device` (urządzenie zapisywalnej nastawy
zachowuje się tak, jak opisuje je jeden z plików urządzeń wtyczki, zmienione na miejscu, z
`initial_setpoint` po restarcie; bez pliku — znów tak, jak mówi konfiguracja), `relay_restart` (zauważony albo, z `reported: false`,
niezauważony), `relay_wifi_loss`, `relay_switch` (automatyka albo jego przycisk), `set_wall_setpoint`
(nastawa termostatu ściennego zmieniona ręcznie do najbliższej zmiany w jego programie, albo z
`hold` — przez te zmiany; bez temperatury termostat wraca do programu), `set_fault`; przy zasobniku `draw_hot_water` (leci woda z kranu, a zasobnik stygnie), `set_tank`
(temperatura zasobnika albo własna nastawa lub różnica kotła ustawiane od razu), `hold_dhw_charge`
(bez ładowania, jak wtedy, gdy zegar ciepłej wody kotła jest poza swoim programem) i
`freeze_dhw_setpoint` (potwierdzona nastawa przestaje nadążać, od razu albo po kilku kolejnych
zapisach); przy obiegu z zaworem mieszającym `fail_signal` z `mixed_water` (czujnik wody
zmieszanej niedostępny; także `mixing_return`, `mixing_valve`, `mixing_target` — sama encja),
`stick_mixing_valve` (zawór zablokowany tam, gdzie stoi, choć polecenia nadal dochodzą) i
`ignore_mixing_target` (regulator trzyma własną temperaturę docelową, z `read_back` widoczną na
jego encji); a w każdej konfiguracji `ignition_faults` (nieudane starty i zaniki płomienia podnoszą
liczniki) i `reset_ignition_counters` (oba liczniki z powrotem na 0, tak jak zeruje je serwisant)
— oraz własnej usługi atrapy `opentherm_gw.reset_gateway` i opcji (przez nie przełącza się sterowanie: „Tryb sterowania”, „Sterowanie włączone”, I11), a także
testowego wstrzykiwacza usterek `j4_faults` (zadeklarowanego w każdej konfiguracji oprócz `starts.yaml`): `monitor` (własny
monitor wtyczki zawodzi albo znów działa), `restart_with_stores` (wpis zatrzymany, jego magazyny danych
podmienione lub usunięte tak, jak zostawia je awaria, utrata pliku albo inna wersja, i wpis uruchomiony ponownie;
z `options`, `minor_version` i `leftovers` — wpis taki, jak zapisała go wcześniejsza wersja, i encje,
które zostawiła, więc Home Assistant uruchamia przy starcie migracje wtyczki; z
`hot_water_request` — także magazyn prośby, a z `heat_now` magazyn usuniętego wbudowanego „grzej
teraz”, tak jak zostawiła go wcześniejsza wersja; z `history_removed` — kopia historii, więc start czyta
rejestrator w całości), `restore_entry` (własne
opcje i wersja pomocnicza wpisu z powrotem, te pozostałości usunięte), `stored_entry` (wersja, wersja
pomocnicza i opcje wpisu, jako odpowiedź) oraz
`remove_options` (odpowiedzi zabrane z jego opcji, tak jak brakuje ich we wpisie utworzonym przed 0.2.2). Trafia
tylko do testowego Home Assistanta i nigdy nie jest częścią wydania wtyczki. Y1 i Y2 uruchamiają wpis
taki, jak zapisały go dwie wcześniejsze bety, zrobiony własnym skryptem konfiguracji i przejściem do
stanu bazowego każdego tagu (`devenv/j4/upgrade_stores.py`), a potem przywracają wpis instancji
(`devenv/j4/upgrade.py`). Z1–Z8 działają w instancji bramki samodzielnej, z jej zasobnikiem
(`devenv/j4/tank.py`). Prośba o ciepłą wodę (I22): prośba złożona przyciskiem wtyczki, na którą
odpowiada automatyzacja stanowiska — nastawa podniesiona, ładowanie, prośba zgaszona na jego
starcie, nastawa przywrócona, drugie naciśnięcie i naciśnięcie w trakcie ładowania odrzucone, oba
zapisane w dzienniku (Z1); prośba, na którą nie odpowiada żadna automatyzacja — stare wywołanie z
identyfikatorem wpisu odrzucone, nic nie zapisane, bez ładowania, prośba zgaszona po 5 minutach z
„bez ładowania” (Z2); prośba przerwana czystym restartem (Z3) albo awarią (Z4), która wraca
wyłączona i taka zostaje, a zdarzenie podaje „przerwana”, nastawa wraca do normalnej wartości
dokładnie dwoma zapisami — podniesieniem i jednym przywróceniem (L51). Z1 i Z2 sprawdzają też wynik
zdarzenia. Co wciąż było winne usunięte wbudowane „grzej teraz”: aktualizacja z
opcji w wersji podrzędnej 32 ze skryptem „grzej teraz” wśród sygnałów i ze starym magazynem winnym
nastawę — pole usunięte, nastawa zapisana z powrotem raz i potwierdzona (Z5) —, oraz to samo przy
potwierdzeniu kotła zamrożonym na podniesieniu — jeden zapis, potem zgłoszenie podające wartość,
nic więcej, zgłoszenie znika po potwierdzeniu (Z6). Każdy scenariusz prośby zaczyna od magazynu
prośby i starego magazynu opróżnionych przez `restart_with_stores`; po porażce diagnoza zachowuje
wiersze wtyczki o prośbie (L29). Z7 sprawdza liczniki zapłonów: prawdziwe 0 czyta się jako 0, więcej niż 2 wzrosty w ciągu
doby dają alarm, karta na stronie podaje te same liczby, a zerowanie niczego nie liczy; Z8, uruchomiony dobę po Z7, sprawdza ostrzeżenie
tygodniowe. Runner czyta historię rejestratora z podanym końcem okresu: bez niego Home
Assistant odpowiada za jedną dobę od początku, a tydzień Z8 wracał pusty (L31).
N9 i N10 (krok T9 planu szablonów urządzeń) działają na instancji ścieżki przez encje jako jej
tryby i nie wymagają żadnej innej konfiguracji. Każdy przełącza urządzenie symulatora na jeden z
plików urządzeń samej wtyczki (`set_device`), konfiguruje wpis dla tego urządzenia przez formularze
opcji — połączenie, interfejs, urządzenie sterujące — i na końcu przywraca bazę instancji, także
gdy zatrzyma się w połowie: połączenie „Inna encja do zapisu” z jego odpowiedziami i własne
urządzenie symulatora. N9 korzysta z pliku EMS-ESP: nastawa wygasa po czasie z pliku, a „wyłącz”
to nastawa 0, bez przełącznika grzania i z oddaniem sterowania przez limit czasu. Sprawdza, że
sterowanie podtrzymuje nastawę, zapisuje „wyłącz” jako 0 i powtarza je, dopóki VT nie chce ciepła,
oraz oddaje sterowanie, pozwalając nastawie wygasnąć w czasie z pliku. N10 korzysta z pliku
ESPHome: nastawa i przełącznik są trzymane do restartu urządzenia, potem nastawa startuje od
15 °C. Sprawdza, że sterowanie zapisuje je ponownie, gdy urządzenie wróci, bez alarmu, wyłącza
grzanie przełącznikiem, a nigdy przez 0, i oddaje sterowanie wartością. Każdy ma swój test w
jednym procesie (`tests/integration/test_j4_paths.py`). Czysty stan runnera przywraca własne
urządzenie symulatora przed każdym scenariuszem i po nim, a sprawdzenie bazy czyta też połączenie
wpisu: na instancji ścieżki przez encje musi to być „Inna encja do zapisu”. N11 (L48, raporty
MQTT z #369) też działa na instancji ścieżki przez encje, z brokerem MQTT obok niej: usługa `mqtt`
z pliku compose, Eclipse Mosquitto 2.0.20, uruchamiana tylko ze swoim profilem i osiągalna tylko
wewnątrz sieci tej instancji; `setup_instance.py mqtt` dodaje wpis MQTT Home Assistanta i czujnik
czytający temperaturę powrotu z `ems-esp/boiler_data` (kroki są w `devenv/README.md`). Wysyła
poprawne raporty przez 5 min, potem puste, ucięte i bez pola wiadomości, aż powrót stanie się
nieświeży wśród problemów z sygnałami, potem jeden poprawny: za raport liczy się tylko
wiadomość z wartością. Na końcu przywraca mapowanie i bazę. Jego test w procesie uruchamia go z
atrapą MQTT Home Assistanta (`tests/integration/test_j4_mqtt.py`; scenariusz:
`devenv/j4/ems_esp_mqtt.py`).

Zapis ustawień, przy którym sterowanie trzyma kocioł, ma cztery scenariusze: S3 i S4 na
instancji samodzielnej, B7 na instancji bramki z termostatem OpenTherm i N12 na instancji
ścieżki przez encje. S3 i B7 sprawiają, że pokoje wołają, i włączają sterowanie; S3 czeka do
300 s, aż kocioł zacznie grzać pod sterowaniem, B7 czeka 60 s i sprawdza, że nadpisanie trwa.
Każdy zapisuje potem krzywą o nachyleniu większym o 0,02 (S3 przez przejście po opcjach, B7
przez opcje wtyczki) — zmianę poza ścieżką zapisu — i co sekundę przez 90 s pilnuje nadpisania
bramki. Sprawdzane: nadpisanie trwa przy każdym odczycie; od zapisu żadnej nastawy 0 (ostatnie
polecenie oddania sterowania); dziennik od zapisu ma `kept_at_save` i `took_over`, a nie ma
`handed_back`; Sterowanie jest włączone i dalej grzeje (stan sterowania to „heating”; nieznany
stan oblewa scenariusz), a nie tylko nie jest oddane. Zapisywane w dzienniku scenariusza: czas
od zapisu do każdego polecenia nastawy (ostatnie podtrzymanie, potem pierwszy zapis nowego
uruchomienia) oraz znacznik CH symulatora, tylko jako uwaga, bo spada także przy ciepłej wodzie
i przy własnym „wyłączone” sterowania. Symulator gasi nastawę po 60 s i zatrzymuje samodzielny
kocioł bez niej, więc pominięte przeniesienie widać w nadpisaniu. Nachylenie wraca na koniec.

Na instancji samodzielnej napęd zaworu obiegu „Floor” (za zaworem mieszającym) trzyma się, gdy
sterowanie trzyma kocioł, a wtyczka z założenia odmawia przeniesienia sterowania przez zapis,
gdy zawór jest trzymany. Dlatego S3 na czas przebiegu zdejmuje ten obieg przez opcje wtyczki,
tak jak robi to użytkownik, a potem przywraca go tak, jak dodaje go przygotowanie instancji,
przy wyłączonym sterowaniu, a potem zapisuje krzywą podłogi (nachylenie 0,5, przesunięcie 0,0)
przez stronę kotła i kończy się błędem, gdy ten zapis się nie uda. S4 pokazuje odmowę, której S3
unika: ten sam zapis z obiegiem Floor na miejscu. Tak jak S3, sprawia, że pokoje wołają, włącza
sterowanie i czeka do 300 s, aż kocioł zacznie grzać pod sterowaniem. Potem czeka do 300 s, aż
napęd obiegu Floor pokaże w stanie sterowania „regulating” (jego cel zapisany, zawór trzymany),
a gdy nigdy tego nie pokaże, kończy się błędem bez zapisu. Po zapisie czeka 30 s, a nie 90 s
pilnowania nadpisania jak S3, i sprawdza, że w tym czasie poszła nastawa 0, a dziennik od zapisu
ma `handed_back` i nie ma `kept_at_save`. Czyta też dziennik wtyczki i chce, by wiersz
„The settings save hands the boiler back” podał jako powód trzymany zawór (`mixing_holding`).
Nieudany S3 albo S4 zachowuje ten wiersz w swojej diagnozie. S4 nie biegnie na instancji bez
obiegu podłogowego za zaworem mieszającym; nachylenie wraca na jego końcu. N12 sprawdza tę
samą odmowę na ścieżce przez encje: trzymana encja z oddaniem wartością nadal oddaje sterowanie
przy tym samym zapisie — wartość 0,0 trafia do encji w ciągu 30 s, a dziennik ma `handed_back` i
nie ma `kept_at_save`. Stanowisko nie ma instancji EMS-ESP pod sterowaniem (N11 tylko czyta), więc
żaden scenariusz nie wywołuje jego przeniesienia. Po pełnym J4 na
`qas` 9924a54 (I17.5), każdy ze swoim testem w procesie (`tests/integration/test_j4_drops.py`,
`test_j4_paths.py`, `test_j4_units.py`): D1 i D2 ustawiają termostat ścienny 1,5 K powyżej
salonu, który mierzy, trzymają tę nastawę przez zmiany w jego programie, a potem przywracają
program — gdy każdy zapis ginie albo kocioł go pomija, kocioł grzeje na własne wezwanie
termostatu, a nocne 17 °C go nie daje (L34); C5 liczy ponowne wysłanie nastawy od ostatniego
odczytu, który jeszcze widział odczyt zwrotny bramki jako nieznany, bo wtyczka wysyła ją w tej
samej sekundzie, w której bramka wraca (L35); U1 i U2 czyszczą pamięć sterowania, gdy
temperatura zewnętrzna jest już ustawiona, więc średnia zewnętrzna krzywej — zachowywana przez
przeładowania, liczona z 12 h dla obiegu podłogówki — zaczyna się od niej, i sprawdzają ją na
końcu (L32); R7 czeka, aż przekaźnik włączy się na dobre, i tuż przed przeładowaniem sprawdza, że
VT wzywa, a przekaźnik jest włączony (L33); kocioł E6, który często startuje, ma pasmo 2 K w
każdą stronę, więc w modelu symulatora startuje w godzinie E6 około 11 razy, przy wymaganych 6
(L36, `tests/sim/test_control_loop.py`); T1 najpierw, zaraz po przełączeniu na jednostki amerykańskie i przed zapisem, który przeładowuje wpis, czyta rejestr encji wtyczki i porównuje każdy z jej własnych czujników temperatury, w jednostce, w jakiej pokazuje go Home Assistant (jednostka wybrana przez użytkownika, inaczej przypięta, inaczej °F), z odczytem w °C, zapisując, które czujniki są przypięte, które zachowały jednostkę, a które oceniono tylko po jednostce; gdy któryś czujnik pokazuje tę samą jednostkę przed przełączeniem i po nim, nic nie wskazuje, że został zapisany na nowo, więc T1 czeka od przełączenia cały interwał zapisu wtyczki (około 5,5 minuty) przed oceną, a w innym razie ocenia każdy, gdy tylko pokaże nową jednostkę (po przeładowaniu wpisu po przełączeniu jednostek Home Assistant trzyma dawną jednostkę czujników przez każde kolejne przełączenie, aż do przełączenia z `update_units`); sprawdza teksty progu wyłączenia w „Trybie sterowania” w °F oraz zapisuje próg wyłączenia jako 70 °F, sprawdzając, że dziennik trzyma go jako 21,11 °C, a pasmo, pokazane bez zmian, zachowuje zapisaną wartość, potem 68 °F z powrotem na 20 °C; T1 nie toleruje żadnego alarmu, a po powrocie do °C
uruchamia wpis ponownie bez kopii historii — pełny odczyt, jaki daje zapis ustawień — i przez
10 minut przy włączonym sterowaniu pilnuje, by nie przyszło żadne podejrzenie czujnika
zewnętrznego, a krzywa brała czujnik (F29). Q6 (`devenv/j4/corrections.py`) nie jest uruchamiany, dopóki korekta komfortu jest niedostępna
(I22), tak jak E4, Q1 i Q5; poza tym urządza własny dom dla obniżenia wody poniżej krzywej
przez korektę komfortu: krzywa 46,2 °C przy +3 °C (nachylenie 1,3) z włączoną korektą, każdy pokój
ustawiony na 17,6 °C — mniej więcej tam, gdzie TPI VT trzyma go poniżej nastawy, więc jego zawór
od pierwszego cyklu otwiera się dość długo —, a potem nastawa każdego pokoju ustawiona na 18 °C
jedną trzecią cyklu VT po poprzedniej (100 s przy 5 min VT). VT zaczyna cykl termostatu od nowa,
gdy zmienia się jego nastawa, więc zawory otwierają się po kolei i zawsze któryś jest otwarty: kocioł centralny VT
zostaje włączony, a palnik pali bez przerwy. Gdy nastawy ustawić naraz, trzy zawory zamykają się
razem na większą część każdego cyklu, palnik startuje raz na cykl, a obniżenie, które czeka, gdy
kocioł startuje częściej niż przed nim, prawie się nie rusza (L30). Q6 czeka, aż każdy pokój
będzie otwarty poniżej 70 % — wtyczka uznaje pokój za niedogrzany tylko przy pełnym otwarciu — i
zapisuje wypełnienie i temperaturę każdego pokoju; `tests/test_j4_q6.py` pokazuje ten dom w
symulatorze z własnym sterowaniem wtyczki. `configuration.yaml`
instancji 1 zawiera też `input_boolean.j4_circuit_asks`, przełącznik, przez który obieg sterowany przez
inną automatykę z E7 woła o ciepło; E7 dodaje ten obieg przez „Dodaj obieg” i usuwa go na końcu.
Jej `input_boolean.j4_set_control` steruje automatyzacją „J4 set control”, która wywołuje
`vtherm_smart_boiler.set_control`: I2 przełącza przez nią sterowanie i sprawdza, że ta sama akcja
wywołana tokenem runnera — osoby — jest odrzucana; I1 zaznacza „Sterowanie włączone” razem z
inną zmianą, priorytetem ciepłej wody w „Ciepłej wodzie” (I11). Jej `input_boolean.j4_living_heater` to drugie urządzenie
w salonie: T4 robi dla niego termostat VT i termostat nadrzędny VT nad nim i nad termostatem zaworu
pokoju, przez własny kreator VT, i usuwa oba na końcu; T5 zostawia łazienkę poza kotłem przez
naprawę wtyczki i to cofa (I14.8, `devenv/j4/rooms.py`). Oba czytają pokoje po ich prawdziwych
identyfikatorach encji z polecenia instalacji strony kotła, a oznaczenie obiegu z jego własnego
formularza — diagnostyka ukrywa identyfikatory encji (L28) — i porównują z nimi liczby z
diagnostyki.
P2 czyta to, co czyta strona kotła: instalację z temperaturą powrotu, poniżej której kondensuje
źródło ciepła kotła, krzywą ze szkicem, który niczego nie zapisuje, dni, palenia, ładowania i
prośbę o ciepłą wodę oraz metodę diagnozy kotła, powód „wstępnej”, dni odczytane wstecz i okresy
(`devenv/j4/page_checks.py`); P3 zapisuje samo ustawienie „Strona Smart Boiler w menu
bocznym”, wyłączone i znów włączone, przy włączonym sterowaniu i odczytuje wynik z listy paneli
Home Assistanta (`devenv/j4/sidebar.py`). Ich wyniki biorą się
ze stanów encji i liczników poleceń symulatora (atrybuty
`sensor.boiler_sim_persistent_writes`: polecenia na ścieżkę, `ch_writes`, `relay_commands`,
`dhw_enable_writes`, a przy zasobniku `dhw_setpoint_writes` i `dhw_setpoint_log` — zapisy jego
nastawy, także przez restarty; jego stan liczy tylko zapisy typu „zapisywany na stałe” (`persistent`)). Kryterium startów
(decyzja 8 z `docs/en/development/plans/plan-0.2.3.md`; `docs/pl/specification/scope.md`, wartości stałe) odczytuje starty na godzinę z monitora
w ciągu 24 h przy +8 °C i przy −5 °C, każdy z dobowym wahaniem temperatury zewnętrznej ±3 K, i porównuje je ze startami
przy własnej regulacji kotła, przy czym pokoje są tak samo ciepłe jak przy niej (równy komfort): co najwyżej 1.10 razy tyle startów
albo co najwyżej 6 startów na godzinę przy medianie palenia co najmniej 10 min (postanowione w K4, 2026-11-17).
Test z wahaniem, uruchamiany w jednym procesie, zostaje ścisłym xfail przy domyślnym 5-minutowym cyklu TPI w VT
i przechodzi przy cyklu 15-minutowym, który zaleca wtyczka. W Z3
zmierzono, że kryterium jest spełnione tylko przy wyłączonej korekcie komfortu
(`research/2026-10-02-z3-starts-ratio.md`). Kontaktowane adresy to `TEST_HA_URL` i `TEST_HA_URL_N`
instancji oraz maszyna testowa przez SSH. Co jest czytane: zapis wdrożenia, gdy runner startuje;
zapisane wpisy instancji, w sprawdzeniu stanu bazowego przed każdym scenariuszem; log instancji,
do diagnozy każdego nieudanego scenariusza, dla linii startu wtyczki (B1, B5) i dla powodu, dla
którego zapis oddał kocioł (S4). Co jest zabijane: kontener instancji (B6 i Z4). Co jest zmieniane:
plik w katalogu instancji (X1). B3 też czyta log.

T6 (W21, `devenv/j4/rooms.py`) ustawia własne opóźnienie bezpieczeństwa sypialni na 10 minut
przez formularz VT i ustawia pokój 2 K poniżej jego nastawy; pomocnik od początku porusza
zewnętrzną wartość, żeby jej zegar nie był stary, gdy VT przeładowuje pokój. Potem gubi czujnik
zewnętrzny (`fail_signal` `outdoor`) i zamraża termometr sypialni. Mniej więcej pół opóźnienia
później alarm „VT nie dostaje nic nowego z czujnika zewnętrznego” i jego zgłoszenie w Naprawach
muszą być włączone, a tryb bezpieczeństwa VT nadal wyłączony i bez wskazanego pokoju. Gdy VT
ograniczy sypialnię, alarm ją wskazuje i zostaje włączony jeszcze 10 minut. Po powrocie sygnału i
uwolnieniu termometru oba znikają w ciągu 5 minut. Na końcu wszystko wraca na miejsce. Czysty
start stanowiska się nie zmienia: opóźnienie jego pokoi to 1440 minut, więc wczesne ostrzeżenie
wymaga tam czujnika, którego nie ma od 12 godzin. Tempa bezpieczeństwa 0 i zdarzenia VT, którego
wtyczka nie zdążyła zauważyć, nie da się tam wywołać; pokrywają je testy w jednym procesie.

C8 (W29, `devenv/j4/run.py`) działa na instancji z bramką. Symulator ma czujnik własnej liczby
restartów bramki, `sensor.boiler_sim_gateway_restarts`: bez jednostki, jak licznik restartów
firmware OTGW, zachowany przez restart Home Assistanta, niedostępny, gdy bramki nie ma, i o jeden
wyższy, gdy bramka wróci (nie przy samym resecie). C8 wybiera go jako wskaźnik restartu, a licznik
ostatnich 24 godzin na stronie pokazuje „brak”. Po jednym `reset_gateway` nastawa jest wysyłana
ponownie jak w C5, liczba pokazuje 1, dziennik ma restart raz, z jego sekundami, i nie ma ani
oddania sterowania, ani alarmu. Na końcu, także gdy sprawdzenie się nie udało, zdejmuje wskaźnik,
żeby C5 działało bez niego.

X1 (I19.12, `devenv/j4/device_files.py`) działa na instancji 1: to scenariusz negatywny dla
plików urządzeń. Gdy sterowanie trzyma kocioł, wstawia zepsutą kopię pliku urządzenia bramki i
restartuje Home Assistanta w czysty sposób. Restart, a nie przeładowanie: wtyczka czyta swoje
pliki urządzeń raz na uruchomienie i trzyma ten odczyt do restartu Home Assistanta. X1 sprawdza
zgłoszenie w Naprawach, które wskazuje `otgw.yaml`, połączenie w trybie tylko monitorowania
(blokada `device_file_not_checked`), kocioł oddany przy zatrzymaniu i nieprzejęty znowu oraz to,
że „Tryb sterowania” zachowuje pełne sterowanie, które czeka na plik — pokazane obok samego
monitorowania, z uwagą o pliku urządzenia — a zapis go zachowuje i niczego nie przejmuje. Potem
przywraca dobry plik, znów restartuje i sprawdza, że zgłoszenia już nie ma, a sterowanie, które
wróciło takie, jakie je zostawiono, z pełnym sterowaniem, da się wyłączyć i znów włączyć. Czego potrzebuje na maszynie
testowej: SSH tak, jak używa go wdrożenie, i `TEST_HA_DIR` instancji w `devenv/local.env` (bez
niego X1 się nie uruchamia). Co tam robi: w tym katalogu, i tylko tam, gdzie jest plik znacznika
wdrożenia, kopiuje `custom_components/vtherm_smart_boiler/device_templates/otgw.yaml` do
`custom_components/vtherm_smart_boiler/.j4-otgw.yaml.good`, poza folder plików urządzeń, i
zapisuje plik od nowa z jednym wierszem więcej, `max_c: 90` pod `min_c: 8` — limitem wody,
którego format nie ma. Na końcu, także gdy zatrzyma się w połowie, przywraca dobrą kopię i, jeśli
Home Assistant wczytał zepsuty plik, restartuje go na dobrym. Dobra kopia zostawiona przez
wcześniejsze uruchomienie wraca najpierw; wdrożenie usuwa ją razem z folderem wtyczki. Jego testy
(`tests/integration/test_j4_device_files.py`, `tests/test_j4_scenarios.py`) uruchamiają X1 w
jednym procesie, a jego polecenia w lokalnej powłoce, na kopii plików: X1 przechodzi na wtyczce i
nie przechodzi, gdy sprawdzenie przepuszcza zepsuty plik.

DB1 (`devenv/j4/vt_dashboard.py`) sprawdza wtyczkę w prawdziwym VTherm Dashboard. Wdrożenie nie
wysyła żadnego dashboardu: DB1 potrzebuje VTherm Dashboard z jego wpisem na instancji, a bez niego
daje NOT RUN. Gdy go ma, DB1 działa na instancji o dowolnej roli.
Testy przeglądarkowe w CI montują wtyczkę z udawanym Home Assistantem. DB1 otwiera dashboard,
który serwuje instancja, w Chromium bez okna, zalogowanym tokenem runnera, więc dashboard montuje
każdą część wtyczki tak, jak robi to dla użytkownika: ze wszystkimi swoimi właściwościami (props),
razem z `language` (F33). Najpierw wpis dashboardu jest załadowany, a
`vtherm_dashboard/get_ui_plugins` wymienia wtyczkę raz, jako zainstalowaną i gotową, z adresem jej
modułu. Potem polecenia, które wysyłają części dashboardu, odpowiadają w kształcie, który czyta
frontend wtyczki: `alarms`; `zone` dla każdego termostatu VT tak, jak wymienia je dashboard, przy
czym każdy pokój z instalacji wtyczki jest tam pokojem; `settings`; oraz `settings/save` z
nieuzupełnionym „Ogólne”, które wtyczka odrzuca — nic nie zapisane, nic nie przeładowane. Potem
przychodzą widoki, przy 1280 px po angielsku i przy 390 px po polsku: Przegląd z czterema widżetami
wtyczki (krzywej tylko tam, gdzie instalacja ma krzywą),
karta wtyczki z jej dziewięcioma stronami, przegląd termostatu każdego pokoju z „Ten pokój i
kocioł” oraz Konfiguracja z ustawieniami wtyczki. W każdym widoku dashboard załadował wtyczkę,
wtyczka deklaruje części, które DB1 zna, i żadnych innych, każda część jest zamontowana z
właściwościami gospodarza, narysowana i nie pokazuje błędu, nigdzie nie ma „could not be shown”, a
konsola przeglądarki i strona nie pokazują błędu. Na końcu, przy wyłączonym sterowaniu, DB1
przeładowuje wpis wtyczki i sprawdza, że dashboard znów wymienia wtyczkę, a widżety i widżet pokoju
nadal się montują; przy włączonym sterowaniu pomija przeładowanie i mówi o tym, bo przeładowanie
oddaje kocioł. DB1 tylko ogląda: runner ani nie wyłącza przed nim sterowania, ani nie przywraca po
nim instancji (`LOOKS_ONLY` w `run.py`; 2026-12-10 takie wyłączenie zabrało pomiarowi startów jego
okno). Czego potrzebuje na maszynie, która uruchamia J4: Node.js, pakietów
strony (`npm ci` w `frontend/`) i Chromium (`scripts/bootstrap_browser.sh`). Bez nich DB1 się nie
uruchamia i mówi, czego brakuje; tak samo na instancji bez wpisu dashboardu. Skrypt przeglądarki
(`devenv/j4/vt_dashboard.mjs`) dostaje adres instancji i token w swoim środowisku i odrzuca każde
żądanie do innego adresu. Jego testy (`tests/integration/test_j4_dashboard.py`,
`tests/test_j4_dashboard.py`) uruchamiają DB1 w jednym procesie, z zastępnikami dashboardu i
przeglądarki: DB1 przechodzi na wtyczce i nie przechodzi, gdy wtyczki nie ma na liście, gdy
polecenie odpowiada w innym kształcie i gdy konsola pokazuje błąd; bez przeglądarki się nie
uruchamia; przy włączonym sterowaniu przechodzi bez przeładowania, sterowanie zostaje włączone, a w
serii nic nie przełącza sterowania.

MV1 do MV8 (I28, `devenv/j4/mixing.py`) działają na dwóch instancjach z obiegiem za zaworem
mieszającym: stand-alone (napęd A) i encji (napęd B). Każdy scenariusz odczytuje napęd z
`mixing_circuits` stanu sterowania i wywołuje swoją sytuację tak, jak pozwala ten napęd. Bez
takiego obiegu się nie uruchamia i mówi dlaczego. Każdy ocenia encje symulatora i atrybuty samej
wtyczki: wodę i powody w stanie sterowania, temperaturę docelową obiegu, jego stan i
bezpieczeństwo, alarmy, dziennik i zapisy do encji napędu. Sterowanie włącza się dopiero wtedy,
gdy nie wzywa żaden pokój spoza scenariusza: pokój, który wzywa w pierwszym kroku, zajmuje wodę
dla grzejników na 15 minut. Czeka też, aż VT prowadzi każdy wzywający pokój pełną mocą od początku
cyklu — `on_percent` VT co najmniej 0,99 i zawór pokoju włączony 70 s bez przerwy, w ciągu 20 minut
(L52, J4 na `qas` bdc1a78): VT stosuje nową moc pokoju dopiero od następnego cyklu, a trwający cykl
zachowuje swoją krótką część „wł.”, po której pomocnik VT się wyłącza, a sterowanie puszcza kocioł.
Okno, w którym woda zmieszana ma się trzymać, ocenia się tylko w odczytach, gdy sterowanie grzeje,
a kocioł musi grzać w 80 % z nich; z nich liczą się tylko odczyty, gdy pali się palnik (L54, J4 na
`qas` f2aec5b: w przerwie samego palnika woda kotła spada), co najmniej trzy.

- MV1: wzywają wszystkie pokoje. Woda z kotła to krzywa grzejników (cel w stanie sterowania,
  czujnik „Woda z krzywej teraz”), wyżej niż cel podłogi plus 5 K. Woda zmieszana dochodzi do celu
  podłogi z dokładnością 1.5 K i przez 5 minut nie odchodzi od niego dalej niż o 2 K. A: cel
  regulatora to cel obiegu; B: zawór nie jest ani zamknięty, ani całkiem otwarty. Żadnego alarmu
  mieszania.
- MV2: wzywa tylko salon. Woda z kotła to cel podłogi plus 5 K, z powodem `mixing_only`, niżej niż
  krzywa grzejników, i taka jest ostatnio zapisana nastawa. Woda zmieszana dochodzi do celu.
- MV3: zajęcie wody. Ze stanu MV2 sypialnia wzywa przez kilka minut: woda rośnie do krzywej
  grzejników. Potem sypialnia przestaje wzywać: przez 10 minut woda zostaje na krzywej, nigdy z
  `mixing_only`. Wraca do potrzeby podłogi nie wcześniej niż 15 minut (czas podtrzymania) po ostatnim wezwaniu
  sypialni.
  Tylko B (W58), w sumie około godziny (szacunek): sypialnia wzywa dopiero wtedy, gdy woda
  zmieszana przez minutę jest najwyżej 1 K od swojego celu, a zasilanie kotła ma poniżej 36 °C;
  skrypt czeka na to do 45 minut. W ciągu dwóch minut od dojścia wezwania do sterowania zapisana
  nastawa jest blisko krzywej (2 K poniżej). W tym samym kroku zawór jest przymknięty do położenia
  dla nowej wody, wyliczonego z odczytów tuż przed krokiem, z dokładnością do 3 punktów
  procentowych. Przez jego dwie minuty nic zaworu nie rusza. Potem woda zmieszana dochodzi do celu i
  trzyma się blisko niego, jak w MV1, bez alarmu mieszania. NOT RUN, gdy wezwanie podniosłoby wodę o
  mniej niż 3 K. NOT RUN także wtedy, gdy zanim wezwanie doszło do sterowania, woda kotła już
  przekroczyła nową nastawę − 1 K albo była o ponad 1 K chłodniejsza niż woda zmieszana: wtyczka
  słusznie wybiera wtedy rampę. Na A zostaje rampa i nic z tego nie jest sprawdzane.
- MV4: za gorąca woda zmieszana. Na zewnątrz −15 °C, wzywają wszystkie pokoje, woda z kotła ma
  około 55 °C. Czas do zamknięcia liczy się od początku ostatniego nieprzerwanego odcinka powyżej
  45 + 2 °C przed alarmem, nie od pierwszego przekroczenia (L52). A: skrypt zapisuje najwyższy cel regulatora i każe mu pomijać każdy następny
  (`ignore_mixing_target`). B: skrypt przez 160 s zapisuje zawór całkiem otwarty, potem go blokuje
  (`stick_mixing_valve`). Około 60 s po tym, jak woda zmieszana przekroczy 45 + 2 °C, zawór jest
  zamknięty: stan napędu `safety`, `too_hot`, zamknięcie zapisane (A: najniższy cel regulatora,
  20 °C; B: 0 %), `alarm_mixed_water_too_hot` włączony, w dzienniku `mixing_closed`. Około 180 s
  po tym zamknięciu, gdy woda nadal jest za gorąca: `alarm_mixing_valve_not_closing` włączony i
  woda z kotła ograniczona do 45 °C. Potem usterka się kończy; woda zmieszana musi wrócić do 45 °C
  lub niżej, a oba alarmy zgasnąć.
  Tylko B (W60), w sumie około 20 do 40 minut (szacunek): przed zablokowanym zaworem sprawdzany jest
  sprawny. Wzywają tylko sypialnia i łazienka, więc zawór podłogi ma ostatnio zapisane 0 %. Skrypt
  raz otwiera go ręcznie. Alarm musi przyjść około minuty po tym, jak woda przekroczy 45 + 2 °C, i
  wtedy musi zostać zapisane 0 %. Zawór się zamyka, a woda wraca do 45 °C lub niżej, bez drugiego
  stopnia. Potem przychodzi zablokowany zawór, jak wyżej. Tam 0 % liczy się dopiero od alarmu i musi
  być zapisywane ponownie mniej więcej co minutę, aż alarm zgaśnie albo skończy się obserwacja.
  Tylko B (W58), około 7 minut dłużej: skrypt otwiera zawór na siłę dopiero wtedy, gdy pętla samej
  wtyczki otworzy go do 25 %. Od chwili, gdy woda zmieszana jest 3 K powyżej celu, aż do alarmu,
  wartości zapisywane przez wtyczkę mogą tylko maleć. Zapisy 100 % są od skryptu i się nie liczą.
  To nie odróżnia zamykania proporcjonalnego od zwykłej pętli: woda grzeje się tak szybko, że sama
  pętla zamyka równie prędko. Tekst sprawdzenia podaje regułę, którą pokazał stan sterowania.
  Na końcu temperatura zewnętrzna wraca do +3 °C, a pamięć
  sterowania jest czyszczona, żeby średnia zewnętrzna krzywej znów zaczynała się od niej.
- MV5: `fail_signal` `mixed_water`. W ciągu minuty `alarm_mixed_sensor_lost` jest włączony, stan
  napędu `safety`, `sensor_lost`, jego polecenie zamyka zawór (B: zawór zamknięty), w dzienniku
  `mixing_closed`. Na obu napędach zamknięcie liczy się tylko wtedy, gdy zostało zapisane po utracie
  czujnika. Grzejniki nadal grzeją. Czujnik wraca: alarm gaśnie, a napęd znów reguluje.
- MV6: oddanie sterowania. A: skrypt ustawia cel regulatora na 50 °C, sterowanie go przejmuje, a
  wyłączenie sterowania zapisuje z powrotem 45 °C, maksimum obiegu; potem to samo z własnymi
  30 °C regulatora, które wracają jako 30 °C. B: sterowanie otwiera zawór, a wyłączenie
  sterowania zapisuje 0 % i zawór się zamyka. Na końcu wraca początkowy cel regulatora.
- MV7: stały cel. Formularz obiegu dostaje stałe 35 °C. Cel obiegu to 35 °C, woda z kotła to
  wyższa z krzywej grzejników i 40 °C, a woda zmieszana dochodzi do 35 °C. Na końcu formularz
  wraca do krzywej (nachylenie 0.5, bez przesunięcia).
- MV8: własna krzywa podłogi zapisana tak, jak zapisuje ją strona Smart Boiler (I28.9), przy
  wyłączonym sterowaniu: `curve/save` wtyczki z nachyleniem i przesunięciem obiegu. Nachylenie 4,5
  albo 0,1 i przesunięcie +20 albo −16 K są odrzucane i nic się nie zapisuje. 1,2 i +3 K się
  zapisują: strona je pokazuje, a zadana obiegu rośnie, nigdy powyżej 45 °C. Po przywróceniu
  krzywej zadana wraca.
- MV9 (W58): ciepła woda grzana, gdy grzeje podłoga, tylko na instancji encji, około 70 minut
  (szacunek). Wzywa tylko salon. Gdy zawór stoi o 10 punktów procentowych szerzej niż granica dla
  wody 70 °C, co w symulatorze zajmuje około 13 minut, skrypt włącza ciepłą wodę na 35 minut
  (`start_dhw`). Minutę później symulator pokazuje wodę kotła 70 °C. W ciągu minuty od tej chwili
  zawór ma się przymknąć do granicy dla tej wody, jednym zapisem, z dokładnością do 1 punktu
  procentowego. Przez 22 minuty nic go nie otwiera. Potem, choć ciepła woda nadal się grzeje, znów
  się otwiera, najwyżej o 5 % na krok i nie szerzej niż do 1,5 tej granicy. `rule` tego obiegu w
  stanie sterowania to przez te 22 minuty `hot_water` albo `hot_water_limit`, a od 3 minut po
  ciepłej wodzie już żadne z nich. Gdy woda kotła wróci, a wodzie zmieszanej wciąż sporo brakuje,
  jest tam `reopening`; gdy tak się nie złoży, skrypt to mówi i tego nie ocenia. Woda zmieszana
  dochodzi do celu i trzyma się blisko niego, jak w MV1, bez alarmu mieszania i bez zamknięcia dla
  bezpieczeństwa. Na końcu, także po przerwaniu, ciepła woda jest zatrzymywana, a sterowanie
  wyłączane. Nie pokaże gorącej wody z rur, która trafia na zawór: w symulatorze ciepła woda nie
  grzeje wody obiegu grzewczego.

Sprawdzenie bazy w skrypcie odczytuje też obieg z zaworem mieszającym: krzywą, nachylenie,
przesunięcie, 45 °C i ogranicznik, więc na instancji, którą MV7 zostawiłby ze stałym celem, nic
więcej się nie uruchamia; `base.py mixing` przywraca obieg (niżej). Na instancjach samodzielnej i
przez encje odrzuca też wpis bez obiegu Floor za zaworem mieszającym: jego klucze porównuje się
tylko tam, gdzie są zapisane, więc wpis zostawiony bez niego (S3 zdejmuje go i przywraca)
przeszedłby niezauważony; `setup_instance.py` dodaje go znów. `scenario_roles` daje MV1 do MV8
obie role, a MV9 tylko rolę encji; sprawdzenie topologii na instancji stand-alone bierze dla nich
jej własną topologię.
Ich testy w procesie
(`tests/integration/test_j4_mixing.py`) tworzą wpis wtyczki każdej roli przez prawdziwy kreator
konfiguracji wtyczki, krokami samego skryptu konfiguracji, na symulatorze tej roli, i tam
uruchamiają scenariusze. Każdy scenariusz przechodzi na wtyczce przy obu napędach, MV9 przy B.
Każdy nie przechodzi, gdy wtyczka się myli: podłoga sama dostaje krzywą grzejników (MV2), zajęcie wody
kończy się po minucie albo na B woda rośnie w tempie rampy lub zawór nie przymyka się w jej kroku (MV3), zawór
nigdy nie jest zamykany z powodu temperatury albo otwiera się przy za ciepłej wodzie (MV4), utracony
czujnik jest brany za ostatni odczyt (MV5), przejęty cel wraca powyżej maksimum albo zawór zostaje
otwarty (MV6), zawór otwiera się podczas ciepłej wody albo nie zna wtedy granicy (MV9). Na
instancji encji salon należy do obiegu podłogi, więc U1 i U2 oznaczają jako
podłogówkę tylko pokoje, które zasila tam pierwszy obieg: sypialnię i łazienkę. Te same testy
uruchamiają U1, U2, N1 i S1 na tych dwóch instancjach i sprawdzają, że przechodzą obok podłogi.

Woda według obiegów, które wzywają (W32), ma własne scenariusze. Każdy zakłada w symulatorze obiegi,
których potrzebuje (`boiler_sim.set_circuits`), uruchamia wtyczkę na zmienionej kopii własnych
ustawień instancji (`j4_faults.restart_with_stores`), a na końcu przywraca jedno i drugie, także po
niepowodzeniu. Potrzebują symulatora z tego commita, z jego konfiguracją; przy starszym dają NOT
RUN z powodem. Minuty są szacunkiem.

`devenv/j4/water.py`, na instancji z bramką:

- WC1 (15 min): aktualizacja z 0.2.8 z jednym obiegiem. Sterowanie samo działa dalej na głównej
  krzywej i nie ma żadnej nowej naprawy.
- WC2 (20 min): aktualizacja z 0.2.8 z dwoma obiegami. Sterowanie stoi i nic nie zapisuje, dopóki
  naprawa nie ma odpowiedzi dla obu; stała woda 500 °C jest odrzucana.
- WC3 (90 min): jeden obieg ze stałymi 30 °C, drugi na głównej krzywej. Wygrywa cieplejsza woda z
  tych, które wzywają, a nastawa od razu rośnie do 2 °C poniżej niej. Podtrzymanie trwa 15 minut,
  a gdy nikt nie wzywa, woda czeka na krzywej.
- WC4 (25 min): najwyższa woda 60 i 45 °C przy −15 °C na zewnątrz. Woda z kotła nigdy nie
  przekracza 45 °C.
- WC5 (40 min): pokój z podłogówką na obiegu grzejników, z własną wodą.
- WC6 (25 min): obieg za stałym zaworem termostatycznym. Woda z kotła to potrzeba tego obiegu plus
  nadwyżka. Żadna encja nie pokazuje wody za zaworem, więc tu nie jest ona sprawdzana.
- WC7 (45 min): „Rampa krzywej podłogówki” z wpisaną wartością 3 °C na minutę, a „Rampa nastawy”
  zostaje na 1. Obiegi jak w WC3: wzywają wszystkie pokoje, potem wszystkie poza sypialnią
  przestają. Przez 15 minut podtrzymania woda zostaje na krzywej. Potem zapisywane nastawy
  schodzą do 30 °C sypialni w tempie około 3 °C na minutę, ani 1, ani od razu, i nigdy poniżej
  30 °C.

`devenv/j4/second.py`, na instancji przez encje, dla obiegu, który miesza kocioł albo jego moduł:

- WD1 (75 min): przez ESPHome, oba obiegi, potem sama podłoga, potem same grzejniki. Woda jest
  zapisywana przed włącznikiem, każdy obieg wyłącza się po swoim podtrzymaniu, a wyłączenie
  sterowania oddaje oba.
- WD2 (30 min): przez ESPHome, obieg trzyma starą wartość. Tylko on jest oddawany, a wyłączenie i
  włączenie sterowania przejmuje go znowu.
- WD3 (25 min): kocioł mówi, że nie ma drugiego obiegu, potem że ma; potem nigdy go nie uruchamia.
- WD4 (75 min): moduł EMS-ESP, jak WD1. Przy samej podłodze kocioł robi wodę podłogi plus 5 °C.
- WD5 (45 min): moduł trzyma starą wartość. Jego obieg jest oddawany, a woda z kotła nie przekracza
  najwyższej wody podłogi.
- WD6 (30 min): przez ESPHome, encje obiegu poza zasięgiem. Wtyczka to mówi, pierwszy obieg grzeje
  dalej, a obieg jest przejmowany znowu sam, gdy encje wrócą.

`devenv/j4/lowest_water.py`:

- WE1 (45 min, instancja przez encje): kocioł, który nie schodzi poniżej 45 °C. Jedna próba i
  sterowanie działa dalej; zmiana o 1,5 °C jest przyjmowana, o 4,5 °C próbowana jeszcze raz.
- WE2 (35 min, instancja przez encje): inny sterownik trzyma 50 °C. Jedna próba i sterowanie jest
  oddawane.
- WE3 (55 min, instancja samodzielna): nastawa przez chwilę pokazuje 0, a włącznik ogrzewania
  zostaje. Trzy razy w godzinie nic nie zmieniają, czwarty zużywa jedyny w dobie ponowny zapis, a
  następny oddaje sterowanie. Bramka, która gubi też włącznik ogrzewania, jest oceniana starszą
  regułą, przy trzeciej utracie w godzinie (D5).

Ich testy w procesie to `tests/integration/test_j4_water.py`, `test_j4_second.py` i
`test_j4_lowest_water.py`.

Podtrzymanie „wyłącz” VT (I26; `devenv/j4/options.py`, `run.py`, `vt_boiler.py`). Wtyczka
podtrzymuje „wyłącz” VT tylko wtedy, gdy płomień pali się bez ciepłej wody. Długość podtrzymania
wylicza z danych samej instalacji. Stan sterowania pokazuje podtrzymanie w mocy (`vt_off_hold_s`)
i jego źródło (`vt_off_hold_source`: `default`, `learned`, `minimum` albo `none`). Skrypt odczytuje
je przed każdym czekaniem po „wyłącz” VT: R1, R13, R18, N9, N10, E5, E7, L1, V3, V6, R19, V7, V8, V9, V10 i V11. Gdy stan
sterowania nie pokazuje podtrzymania albo nie pokazuje liczby 0 lub większej, skrypt bierze
wartość domyślną, 120 s. Podtrzymanie 0 s jest poprawne: wtedy „wyłącz” VT działa od razu. Nowa
instancja pokazuje 120 s, dopóki wtyczka nie zbierze dość próbek.

- E5, V6 i R19 czekają, aż palnik się zapali, zanim przyjdzie „wyłącz” VT albo „Stopped”:
  podtrzymanie pozwala tylko dalej palić się palnikowi, który już się pali.
- E5 chce, by grzanie wyłączyło się po „Stopped” w ciągu 45 s albo w ciągu podtrzymania w mocy
  minus 5 s, jeśli to krócej. Gdy podtrzymanie zostawia mniej niż 15 s, E5 nie odróżni „Stopped”
  od podtrzymania i mówi to. E5 nie przechodzi, gdy płomień zgasł przed wyłączeniem CH na bramce:
  wtedy każde podtrzymanie też by się skończyło i przebieg niczego nie dowodzi.
- V6 i R19 czekają na nowe opóźnienia VT (VT 12.1 i nowsze anulują swoje czekanie, gdy pokoje
  przestają wzywać, i ogłaszają nowe, gdy wezwą znowu): na „włącz” z VT czekają do 720 s po
  odłożeniu progu VT. Nowe opóźnienie ogłoszone 30 s lub więcej po końcu poprzedniego
  nie jest oceniane: podtrzymanie wtyczki mogło się skończyć wedle jej własnej
  reguły. Dzieje się tak tylko, gdy nic jeszcze nie zawiodło; w przeciwnym razie jest to
  notatka, a scenariusz nie przechodzi.
- V6 i R19 podają, przy ilu odczytach pokazał się powód `activation_delay_held` i od kiedy do
  kiedy po „wyłącz” VT; gdy nie pokazał się ani razu, podają zobaczone powody.
- V6 i R19 przyjmują płomień, który gaśnie w czasie podtrzymania: grzanie musi wtedy ustać w ciągu
  30 s. Palnik musi zgasnąć sam, przy zasilaniu co najmniej 4 K ponad nastawą, do której pracuje
  (symulator sam gasi palnik tylko wtedy, gdy jest za gorąco). Inaczej grzanie skończyło się,
  gdy ciepło jeszcze płynęło, i scenariusz nie przechodzi. Nie przechodzi też, gdy palnik po
  „wyłącz” VT ani chwili nie palił się dalej. Przy podtrzymaniu 0 s chcą grzania wyłączonego przy
  „wyłącz” VT i niczego podtrzymanego przez czekanie VT.
- L1 nie przechodzi też przy starcie palnika, który mogło wywołać tylko podtrzymanie: płomień
  zapalił się między dwoma odczytami, pomocnik VT i ciepła woda wyłączone i bez zmiany, a grzanie
  wtyczki wciąż włączone.

Własne opóźnienie włączenia VT, 120 s, ustawione w centralnej konfiguracji VT przy wtyczce, która
nie grzeje, uruchamiają V3 (bramka) i R18 (instancja z przekaźnikiem) jedną wspólną funkcją. Kroki
i sprawdzenia są te same. R18 dodaje dwa. Po pierwsze, żadne „włącz” do przekaźnika nie przychodzi
w chwili ostatniego odczytu, który widział pomocnika VT wyłączonego, ani przed nią; R18 nie
przechodzi też, gdy pomocnika VT nigdy nie widziano wyłączonego. Po drugie, „włącz” przychodzi po
tym odczycie (szukane do 30 s po pokazaniu się grzania). R18 ocenia polecenia „włącz” od chwili,
gdy pokoje wołają, a nie dopiero od pierwszego pokazania opóźnienia VT. R6 nie biegnie i odsyła
do R18.

V8 (bramka) uruchamia ciepłą wodę, gdy „wyłącz” VT jest przytrzymane (I26.1; J4 na `qas` bdc1a78
wykazał, że tego końca przytrzymania nigdy nie pokazano): pokoje wzywają, wtyczka grzeje przy
palącym się palniku, próg VT idzie ponad każdą liczbę, a 10 s w przytrzymanie, wciąż przy
grzaniu, rusza 3-minutowe grzanie ciepłej wody (`boiler_sim.start_dhw`). Grzanie musi się wyłączyć
w ciągu 30 s od startu ciepłej wody, z poleceniem „wyłącz” do kotła, wcześniej niż puściłoby
przytrzymanie w mocy. Gdy przytrzymanie w mocy jest krótsze niż 55 s (wyuczone 30 s albo brak),
V8 się nie uruchamia: jego końca przez ciepłą wodę nie da się odróżnić od własnego. Przy
sprawdzeniu 10 s w przytrzymanie powody w Stanie sterowania muszą też zawierać `vt_off_held`, a
nie `demand` (W46).

V9 (bramka) gasi palnik samoczynnie, gdy „wyłącz” VT jest przytrzymane (I26.1; ani V6, ani R19
nigdy tego nie widziały, bo ich palniki paliły się przez całe przytrzymanie): jak w V8 do 10 s w
przytrzymanie, potem zadana kotła zostaje przycięta do 20 °C za bramką (`boiler_sim.clip_setpoint`,
`at: boiler`), która wciąż pokazuje zadaną sterowania. Woda kotła jest wtedy za gorąca i palnik
staje, a grzanie kotła wciąż jest włączone: to własne zatrzymanie palnika, nie ciepła woda ani
usterka. Płomień musi zgasnąć w ciągu 30 s, a grzanie wyłączyć się w ciągu 30 s od tego, z
poleceniem „wyłącz” do kotła, wcześniej niż puściłoby przytrzymanie w mocy. Gdy przytrzymanie w
mocy jest krótsze niż 85 s, V9 się nie uruchamia. Na końcu zdejmuje przycięcie, przywraca próg VT i
wyłącza sterowanie. Jak w V8, przy sprawdzeniu 10 s w przytrzymanie powody muszą zawierać
`vt_off_held`, a nie `demand` (W46).

V10 (bramka) sprawdza opóźnienie włączenia w VT 12.1.0: VT kasuje opóźnienie, gdy jego kocioł
centralny przestaje wzywać, i zaczyna nowe, gdy wzywa znowu (pull request VT #2332). Opóźnienie VT
dostaje 120 s, a próg VT idzie ponad każdą liczbę, gdy pokoje wzywają, a wtyczka nie grzeje. Próg
wraca: zaczyna się opóźnienie VT, Stan sterowania pokazuje `activation_delay`, a pomocnik VT jest
wyłączony. 30 s po starcie opóźnienia próg znowu idzie w górę, a 30 s później wraca. Do 30 s po
końcu pierwszego opóźnienia pomocnik VT musi zostać wyłączony, a wtyczka nie może grzać; potem
pomocnik VT musi się włączyć nie wcześniej niż 120 s od powrotu wezwania (z zapasem 5 s na własne
wywołania skryptu), a kocioł grzać. Do VT 12.0.0 pierwsze opóźnienie biegło dalej, więc tam V10
nie przechodzi. Na końcu przywraca próg VT, ustawia opóźnienie na 0 i wyłącza sterowanie. Jego
testy na małej zastępczej instancji (`tests/integration/test_j4_hold.py`) przechodzą przy
zachowaniu VT 12.1, a nie przechodzą przy zachowaniu 12.0.0 i przy wtyczce, która grzeje, gdy VT
czeka.

V11 (bramka) sprawdza, co „Kocioł teraz” i wiersz stanu na Przeglądzie czytają w trzech stanach
(W46; J4 na `qas` 4d5c1657 zobaczyło „Kocioł centralny VT prosi o ciepło” obok **pali · żaden
pokój nie woła**). Pokoje wzywają, wtyczka grzeje na wezwanie VT, a palnik się pali. V11 odczytuje
przytrzymanie w mocy i nie biegnie, gdy jest krótsze niż 20 s: przytrzymanie w drodze do
zera (zmienia się najwyżej o 30 s na dobę, więc może przejść na przykład przez 15 s) albo brak
przytrzymania (0 s). Wyuczone minimum to 30 s. Potem każdy pokój jest zaspokojony, a V11 sprawdza co
5 s, aż Stan sterowania będzie `idle` przez 15 s albo upłynie przytrzymanie, 420 s (VT kończy
swoje impulsy) i 15 s. Każde sprawdzenie czyta pomocnika VT, Stan sterowania z jego `reasons`,
`unknown_zones` i `call_reason`, Wezwanie do grzania oraz **Wołające o ciepło** z jego
`calling_zones` i `calling_circuits`: odczyty, z których korzystają rysunek i wiersz stanu. Trzy
stany muszą pokazać:
- Pierwsze sprawdzenie, VT woła: pomocnik VT włączony, `heating`, powód `demand`, a nie
  `vt_off_held`, Wezwanie do grzania włączone, **Wołające o ciepło** powyżej 0.
- Co najmniej jedno sprawdzenie przytrzymania, gdy ciepło płynie: pomocnik VT wyłączony,
  `heating`, powód `vt_off_held`, a ani `demand`, ani `activation_delay_held`, Wezwanie do
  grzania włączone, **Wołające o ciepło** 0, obie listy i `unknown_zones` puste. Każde
  sprawdzenie przytrzymania z `demand` albo bez `vt_off_held` nie przechodzi.
- Ostatnie sprawdzenie, nic nie woła: pomocnik VT wyłączony, `idle`, powód `no_demand`, a ani
  `vt_off_held`, ani `demand`, Wezwanie do grzania wyłączone z powodem wezwania `no_demand`,
  **Wołające o ciepło** 0, listy puste.

Sprawdzenie w ciągu 15 s od zmiany pomocnika VT, tak jak widziały ją własne sprawdzenia
skryptu, nie jest oceniane: krok sterowania, który idzie za zmianą, mógł się jeszcze nie wykonać.
Używany jest zegar skryptu, nie Home Assistanta, bo mogą się różnić. Odczyt, którego brak, albo
`unavailable`, `unknown`, albo odczyt złego rodzaju nie przechodzi. V11 się nie uruchamia (to
osobny wynik, nie zaliczenie), gdy pomocnik VT nigdy się nie wyłączył albo gdy ciepło przestało
płynąć, zanim sprawdzenie zdążyło ocenić przytrzymanie (I26.1 kończy wtedy przytrzymanie). Na
końcu wyłącza sterowanie i przywraca pokoje, jakie były.

V7 (bramka) wywołuje kilkusekundowe wezwanie VT, które kończy się, zanim palnik się zapali. Próg
VT idzie ponad każdą liczbę, gdy pokoje wzywają, więc VT nie wzywa, a wtyczka jest bezczynna.
Blokada ponownego startu w symulatorze dostaje 15 minut (`boiler_sim.set_lockout`). Pobór ciepłej wody przez 30 s, krótszy niż 60 s
przełączenia kotła, uruchamia blokadę bez płomienia. Próg VT wraca na wezwanie trwające około
5 s: wtyczka grzeje i CH na bramce czyta się jako włączone, ale palnik nie może się zapalić.
Potem „wyłącz” VT i zdjęcie blokady (0 s). CH na bramce musi się wyłączyć w ciągu 20 s (krócej,
gdy podtrzymanie w mocy jest krótsze), sterowanie musi być bezczynne z poleceniem CH wyłączonym,
a żaden płomień nie może się zapalić przez czas podtrzymania w mocy i 30 s dłużej. Na końcu V7
przywraca kotłowi jego własną blokadę (3 minuty), wyłącza sterowanie i przywraca próg VT. Testy w
`tests/integration/test_j4_hold.py` uruchamiają V9, V8, V7, V6 i E5 na małej zastępczej instancji.
Przechodzą na wtyczce zgodnej z I26 i nie przechodzą na regule sprzed niego, gdy podtrzymanie
trzymało grzanie bez względu na płomień. Pokazują też w samym symulatorze, że wezwanie kończy się
przed zapłonem, a grzanie podtrzymane po nim zapala palnik.

Przywracanie sterowania po ustąpieniu (W32; `devenv/j4/run.py`, `paths.py`, `vt_boiler.py`). Każdy
można powtórzyć tego samego dnia: wszystkie poza D4, który tego nie potrzebuje, zaczynają od
czystej pamięci sterowania, tak samo R4.

- D4 (bramka): inny sterownik przestaje pisać; przez 70 minut nic nie wraca samo; przycisk w
  Naprawach przywraca sterowanie; sterownik pisze znowu i sterowanie znów ustępuje.
- D9 (bramka i bramka samodzielna): inny sterownik cały czas trzyma 62 °C. Sterowanie przywraca
  przycisk, a potem wyłączenie i włączenie; za każdym razem ustępuje znowu w ciągu 8 minut, problem
  wraca, a drugiego ponownego zapisu nie ma. Około 40 minut.
- D10 (bramka i bramka samodzielna): 62 °C trzymane, zanim sterowanie włączono pierwszy raz.
  Wtyczka mówi, że kocioł ignoruje polecenie, i nie ustępuje. Około 25 minut.
- R20 (przekaźnik): ustąpienie jak w R4, potem przycisk; znowu automatyzacja, znowu przycisk i
  wezwanie pokojów. Około 40 minut.
- V12 (bramka): przycisk odmawia, gdy polecenie „włącz” z VT wskazuje inną encję, i działa, gdy
  wróci na miejsce. Około 20 minut.

Przerwa, którą kocioł robi sam (W64; `devenv/j4/vt_boiler.py`):

- V13 (bramka): ustawienie **Licz przerwy, które kocioł robi sam** jest włączane przed spalaniem,
  bo jego zmiana przeładowuje wtyczkę, która zapomina, co pokazywał sygnał pompy. Czekanie
  symulatora przed ponownym startem jest ustawione na 30 minut ze stojącą w nim pompą
  (`boiler_sim.set_lockout`, jego opcjonalne pole `pump_stands`; opcja profilu
  `pump_stands_in_wait` jest domyślnie wyłączona i żaden profil jej nie włącza): po zatrzymaniu
  palnika pompa pracuje jeszcze 5 minut, a potem stoi. Próg VT idzie powyżej każdej liczby:
  palnik gaśnie, widać dobieg pompy, a `boiler_pauses` zmienia się na `counted`. Gdy pompa stoi,
  próg wraca do wnętrza czekania: „Nie daje ciepła” przechodzi z `vt_not_calling` na
  `boiler_pause` bez „wyłączony” pomiędzy. Krótki pobór ciepłej wody zaczyna czekanie od nowa:
  `hot_water`, wyłączony, gdy pompa jeszcze chodzi, `boiler_pause` znowu około minuty po jej
  zatrzymaniu, wyłączony, gdy palnik się zapali. Grzanie pozostaje zlecone przez cały czas, a
  zapisy są te same. To samo jeszcze raz przy wyłączonym ustawieniu: nigdy `boiler_pause`. Nie jest
  uruchamiany (to osobny wynik, nie zaliczenie), gdy pompa nigdy nie stanęła albo nie widziano
  dobiegu. Na końcu wszystko wraca na miejsce.

### Limit otwartych zaworów (W61, część pierwsza)

Limit otwartych zaworów, blokada, czujnik „Grzanie wstrzymane” i Smart Boiler jako decydent
Versatile Thermostat są testowane w procesie, w tych samych trzech warstwach co reszta, a jeszcze
nie na testowym Home Assistancie. Stanowisku brakuje dwóch rzeczy, których potrzebują scenariusze,
i jednej, której nie da się zastąpić atrapą.

**Testy w procesie.**

- W `tests/core/`, bez Home Assistanta: limit i jego teksty (`test_valve_guard.py`,
  `test_valve_guard_shown.py`), alarm blokady i dwa ostrzeżenia (`test_valve_watch.py`), kontroler
  przy każdym wierszu kolejności „kto wygrywa” na obu drogach (`test_controller_valve_guard.py`,
  `…_rooms.py`, `…_safe.py`, `test_loop_valve_guard.py` oraz `test_boiler_call.py`,
  `test_controller_cutoff.py` i inne, poprawione przy okazji) i to, co historia, starty, przerwy,
  doby i wartości budynku robią z wstrzymaniem (`test_history_held.py`, `test_starts_hold.py`,
  `test_analyses_held.py`, `…_days.py`, `…_fixes.py`, `test_journal_valves.py`). Ich wspólne
  przygotowanie to `tests/core/valve_guard_support.py`.
- W `tests/integration/`, w procesie testowym Home Assistanta: otwarcia pokoi czytane z danych VT
  (`test_room_openings.py`); co sterowanie zapisuje i pokazuje przy włączonym limicie — czujnik,
  alarm, zgłoszenia do naprawy i ich przycisk, zdarzenie, restart, przeładowanie VT, zapis
  ustawień, obie drogi do kotła (`test_valve_guard.py` i pliki `test_valve_guard_*.py`: to, co
  powiedziane, ustawienia, zapisane wartości, historia i jej kopia, dziennik, narzędzia asystentów,
  diagnostyka); formularze i własna droga obiegu (`test_valve_guard_settings.py`,
  `test_own_way_form.py`); oraz decydent (`test_boiler_decider.py`, `test_vt_asks_decider.py`,
  `test_vendor_asks_decider.py`). Domy budują `tests/integration/guard_support.py` i
  `valve_guard_house.py`.
- Najkrótsza przerwa po grzaniu (W4) ma własne testy w tych samych dwóch miejscach, z listy planu:
  sekundę przed jej końcem i po nim; po zatrzymaniu przez VT, przez limit i przez usterkę; zapisana
  chwila, której brak, która nie jest liczbą, jest w przyszłości albo sprzed roku; jej ostatnie chwile
  przy opóźnieniu VT 0, 120 i 600 sekund oraz nieznanym; żaden rodzaj grzania nie rusza w przerwie, gdy
  strona VT odpowiada, odmawia, zgłasza błąd, nigdy nie pyta i obok Zone Boiler Demand; zasobnik
  zaznaczony i nie; ciepła woda nietknięta; oraz doba z wszystkim wyłączonym, która zapisuje dokładnie
  to, co przedtem. Ich wspólne przygotowanie jest takie jak limitu, z opóźnieniem VT z atrapy niżej.
- Alarm braku przepływu i wybór „tylko alarm” albo „blokada i alarm”: czasy alarmu — 3 minuty palenia, 5
  od zgaśnięcia płomienia, najwyżej 8 — i to, co nie pozwala mu przyjść (`tests/core/test_alarms.py`,
  `tests/integration/test_low_flow_water_path.py`); blokada po 3 minutach, gdy wszystko zamknięte
  (`tests/core/test_valve_guard.py`); wybór w formularzu z jego uwagami
  (`test_valve_guard_settings.py`).
- Pokoje za małe na samodzielne grzanie (W66): ograniczenie, oznaczenia blisko zamarzania oraz to, co jest
  zapisywane i mówione, gdy taki pokój czeka, tylko w procesie. VT 13.0.2 nie pyta decydenta, więc żaden
  scenariusz testowego Home Assistanta nie może tego wywołać; VG1 ma dostać drugą część z oznaczonym
  pokojem.
- Obok nich: liczby i teksty ustawień (`tests/test_valve_guard_config.py`,
  `test_own_way_config.py`, `test_valve_guard_texts*.py` oraz poprawione przy okazji testy wartości
  domyślnych, stałych wartości, tłumaczeń i granicy VT) i testy samej strony
  (`frontend/src/open-valves*.test.ts`).

**Atrapa strony VT dla decydenta.** VT 13.0.2, przypięty, nie pyta żadnego decydenta, a
`vtherm_api` 0.15.0 niesie tylko rejestrację. Dlatego testy decydenta grają VT na własnym
`VThermAPI` z pakietu: `Core` (`test_boiler_decider.py`) to kocioł centralny, który pyta decydenta
tym, co mówią jego własne progi, po powrocie z żądania albo w jego trakcie, może być „not
configured” albo go nie być i słucha „nie”; `ObeyingVt` (`valve_guard_house.py`) dodaje opóźnienie
włączenia VT 14, zapowiadane i zaczynane od nowa po każdym „nie”, oraz pomocnika, który gaśnie od
razu, a włącza się dopiero po opóźnieniu. `test_vt_asks_decider.py` pokazuje, że prawdziwy VT
13.0.2 odrzuca pytanie jako „not supported”, więc limit nie jest na nim oferowany; na najnowszym VT
wczesnego ostrzeżenia sprawdza tylko, że na pytanie przychodzi odpowiedź. Atrapa jest zbudowana z
planu i z umowy pakietu, nie z kodu VT 14.

**Co pokaże dopiero prawdziwy VT 14.** Że VT 14 pyta decydenta wtedy, kiedy mówi plan, po „nie”
czeka swoje opóźnienie od nowa, słucha go też w „Stopped” i czego jego Auto-TPI się wtedy uczy.
VT 14 słucha „prawdy” (`True`) nawet w „Stopped”, dlatego wtyczka nigdy jej nie podaje.
Atrapa zgadza się z planem; nie pokaże, że plan ma rację. Przypięcia (`VT_TESTED`, CI, `vendor/`)
przechodzą na VT 14 dopiero, gdy jest zwykłym wydaniem, został sprawdzony i właściciel powie tak.

**Scenariusze dla testowego Home Assistanta, niezbudowane.** VG1 do VG6 oraz LT1 (najkrótsza przerwa na obu
drogach, z progiem VT przesuniętym jak w V7 i z VT, który słyszy o jedno opóźnienie wcześniej) czekają
na VT 14 i na dwie rzeczy, których stanowisku brakuje: VT, który pyta decydenta (V14.1), i sposób, by przekaźnik
stał się nieczytelny (V14.2). Wszystkie pokoje stanowiska są na przekaźnikach, które otwierają się od
razu, więc J4 pokazałby, że wtyczka wstrzymuje, zatrzymuje i puszcza, a nie to, do czego limit
służy. Pokoje pod termostatem VT, który reguluje zawór w procentach — symulowana głowica z liczbą
otwarcia i zamknięcia, której wartości idą za zapisem i którą można uczynić niedostępną albo głuchą
— też nie są zbudowane (W9.6 planu); scenariusze z zaworami w procentach czekają na nie. To, co
J4 by wywołał, a czego nie, jest zapisane w [planie](../../en/development/plans/plan-w61-enough-flow.md),
część „J4”.

### Ostatnie zawory trzymane otwarte do zatrzymania pompy (W9)

Trzymanie otwartego zaworu pokoju dla pompy kotła jest testowane tylko w procesie, a jeszcze nie na
testowym Home Assistancie.

- **Zasada** (`tests/core/test_valve_hold.py`, bez Home Assistanta): kiedy trzymanie może się zacząć,
  wszystko, co je kończy, i kolejność tego, wybieg pompy, zamykanie i zamykanie ponowne, zapisane
  notatki. Przy danych błędnych, brakujących i pomieszanych zamknięcie nie jest odkładane, a trzymanie
  się kończy.
- **Własna strona VT** (`tests/integration/test_vendor_valve_hook.py`, przygotowanie w
  `valve_hook_bed.py`): działa własny kod VT, a nie atrapa. Termostat z bezpośrednim sterowaniem zaworem
  pyta menedżera, zanim zapisze zawór, a testy utrwalają, co robi z odpowiedzią. Testy tego pytania
  idą też na przypiętym VT 13.0.2. Te, które potrzebują tego, co ma tylko VT 14, są tam pomijane, a
  uruchomiono je na 14.0.0-beta1.
- **Zapis zaworu** (`tests/integration/test_valve_writer.py`, jego dom `valve_writer_house.py`, oraz
  `tests/test_valve_writer_link.py`): notatka zapisana, zanim trzymanie się zacznie, zamknięcie i jego
  powtórki, VT otwierający zawór, gdy wtyczka zapisuje, zawór bez łączności radiowej, awaria,
  wyładowanie, usunięcie oraz krótkie losowe przebiegi, w których żaden zawór nie zostaje zapomniany
  otwarty i żaden otwarty przez VT nie zostaje zamknięty. `test_valve_writer_vt.py` uruchamia zapis pod
  własnym termostatem VT, tam gdzie jest VT 14.
- **Strona sterowania** (`tests/core/test_controller_held_valves.py`, `test_held_valves_control.py`,
  `test_held_valves_shown.py`): żadnego palenia dla samych trzymanych zaworów, trzymany zawór liczony
  za nic w limicie, każde polecenie jak dotąd przy wyłączonej opcji; czujnik, alarm, jego naprawy i
  dziennik.
- **Ustawienie** (`test_valve_hold_settings.py`, `test_valve_hold_told.py`): gdzie jest oferowane, jego
  uwagi, błędna zapisana wartość oraz to, co mówią narzędzia asystentów i diagnostyka.
- **Co jest pokazywane:** odpowiedzi, które czyta strona (`tests/integration/test_zone_held_open.py`),
  oraz rysunek, widżety i dziennik strony (`frontend/src/held-valves*.test.ts`).
- **Na testowym Home Assistancie:** żaden scenariusz nie jest zbudowany. Potrzebuje VT 14 i pokoi,
  których zawór VT reguluje w procentach, a wszystkie pokoje stanowiska są na przekaźnikach (W9.6 planu).

### Kryterium startów na czterech instancjach

Cztery przebiegi kryterium idą obok siebie na instancjach od 2 do 5, każda wdrożona poleceniem
`scripts/deploy_test.sh --instance N --config starts`: `devenv/config/starts.yaml` to dom z porównania
w `tests/sim/test_control_loop.py` — duży kocioł kondensacyjny, trzy strefy z grzejnikami, bez
termostatu ściennego, tak że bez wtyczki kocioł działa według własnej regulacji (własna krzywa, grzeje
zawsze, gdy zawór którejś strefy jest otwarty) — z dobowym wahaniem ±3 K wokół średniej z
`input_number.j4_outdoor_mean`. Instancja 1 zachowuje `configuration.yaml` dla pozostałych scenariuszy.

| Instancja | Port | Przebieg |
|---|---|---|
| 1 | 8123 | pozostałe scenariusze, jeden po drugim |
| 2 | 8124 | pod sterowaniem, +8 °C ±3 K |
| 3 | 8125 | własna regulacja kotła (sterowanie wyłączone), +8 °C ±3 K |
| 4 | 8126 | pod sterowaniem, −5 °C ±3 K |
| 5 | 8127 | własna regulacja kotła (sterowanie wyłączone), −5 °C ±3 K |

Na każdej: trzy strefy VT na TPI, ogrzewające do 20.5, 19.5 i 22 °C (cele symulatora);
krzywa wtyczki daje tę samą wodę co własna krzywa kotła przy temperaturach zewnętrznych kryterium —
krzywa kotła jest prosta, 25 °C przy +20 °C i 1 K więcej na każdy stopień poniżej, krzywa wtyczki
jest wygięta: nachylenie 1.07 i przesunięcie 1.7 K trzymają się w 0.23 K od niej przy +8 °C i −5 °C
±3 K, a nachylenie 1 i przesunięcie 5 K dawały 2.3 K więcej przy +8 °C i 1.4 K więcej przy −5 °C
(L37, `tests/test_j4_config.py`) —, najniższa temperatura wody 25 °C, najwyższa 70 °C, każda inna
opcja z wartością domyślną — korekta komfortu wyłączona; średnia
ustawiona w `input_number.j4_outdoor_mean`; sterowanie włączone tylko na 2 i 4. Po dobie na ustabilizowanie się
porównuje się kolejne 24 h: starty palnika na godzinę (`binary_sensor.boiler_sim_flame` wyłączony → włączony),
przełączenia grzania i średnią temperaturę każdego pokoju (równy komfort: co najwyżej 0.3 K poniżej wartości
przy własnej regulacji kotła); kryterium to co najwyżej 1.10 razy starty na godzinę przy tej regulacji
albo co najwyżej 6 startów na godzinę przy medianie palenia co najmniej 10 min (K4, 2026-11-17). Przebiegi
robi się z domyślnym 5-minutowym cyklem VT i z cyklem 15-minutowym; każdy termostat VT instancji dostaje
swój cykl przez opcje samego VT: `HA_INSTANCE=N scripts/env.sh python devenv/j4/vt_cycle.py 15` (albo `5`),
które na koniec odczytuje cykl publikowany przez każdy klimat.

Instancję, która w międzyczasie obsługiwała inne scenariusze (`--config configuration`), przywraca się
jej wdrożeniem, a potem jej opcje przeprowadza się do bazy dla startów — najpierw sterowanie wyłączone
i jego oddanie zakończone: `HA_INSTANCE=N scripts/env.sh python devenv/j4/base.py starts`
(`--correction` dla przebiegu porównującego korektę komfortu, K4: F8 — odrzucane, dopóki korekta jest niedostępna, I22); `base.py gateway` przeprowadza
instancję do bazy instancji 1 (`devenv/j4/options.py`). Na instancjach stand-alone i encji
`base.py mixing` przywraca obieg podłogi do bazy — jego formularz z powrotem na krzywą, 45 °C i
ogranicznik, potem nachylenie i przesunięcie zapisane tak, jak zapisuje je strona (J4 na `qas`
284af33: host zatrzymany w trakcie MV7 zostawił go ze stałym celem). Skrypt konfiguracji dodaje
obieg podłogi zawsze, gdy wpis go nie ma, także przy ponownym uruchomieniu po błędzie (L53);
dodany wtedy obieg dostaje też nachylenie i przesunięcie zapisane tak, jak zapisuje je strona, jak
przy świeżej konfiguracji razem z krzywą główną (sesja testowa, 2026-12-12).

## 6. Więcej instancji (opcjonalnie)

W tym samym LXC może działać do ośmiu instancji Home Assistant, więc długie scenariusze idą obok siebie —
cztery 24-godzinne przebiegi kryterium startów (pod sterowaniem i przy własnej regulacji kotła, przy +8 °C i
przy −5 °C) w jeden dzień zamiast czterech, a w tym czasie piąta instancja na krótkie scenariusze, albo
ścieżka bramki na jednej, a ścieżka przekaźnika na drugiej. Instancja N = 2 do 8 dzieli obraz, ma własny
katalog, konfigurację, plik znacznika i kontener (`ha-test-N`) i nasłuchuje na porcie 8122 + N (8124 do
8130). Każda kosztuje około 0.2–0.3 GB pamięci (zmierzone) i 1 GB dysku, plus przyrost danych recordera
w ciągu dnia pracy: osiem mieści się w 8 GB, 4 rdzeniach i około 24 GB dysku.

1. Na hoście Proxmox zezwól na jej port do kontenera: dodaj `IN ACCEPT -p tcp -dport 8124`
   (8125 do 8130) do reguł kontenera (`/etc/pve/firewall/<CT ID>.fw` albo kontener →
   Firewall). Reguły wychodzące (Out) zostają bez zmian.
2. W LXC, jako root: `mkdir -p /opt/ha-test-2 && touch
   /opt/ha-test-2/.vtherm-smart-boiler-test-ha && chown -R deploy:deploy /opt/ha-test-2`
   (`-3` do `-8` tak samo).
3. W `devenv/local.env`: `TEST_HA_DIR_N` i `TEST_HA_URL_N` z jej portem.
4. `scripts/deploy_test.sh --instance N` (najpierw próbny przebieg z `--dry-run --instance N`). Po
   zmianie skryptu każdą instancję wdraża się jeszcze raz, zanim J4 na niej ruszy (sekcja 3).
   Potem albo otwórz adres URL, utwórz konto właściciela i wpisz długoterminowy token dostępu do
   `TEST_HA_TOKEN_N`; albo — prościej, i tak robi testowy LXC — daj jej dane logowania pierwszej instancji:
   zatrzymaj ją (`docker compose stop homeassistant` w jej katalogu), skopiuj cztery pliki
   za pomocą `docker cp ha-test:/config/.storage/<file> - | docker cp - ha-test-N:/config/.storage/`
   dla `auth`, `auth_provider.homeassistant`, `onboarding` i `core.config`, i uruchom ją
   ponownie. Wtedy nie potrzebuje własnego konta właściciela, `TEST_HA_TOKEN` działa tam, a
   `TEST_HA_TOKEN_N` zostaje pusty.
5. Ustaw tam instalację testową tak jak w sekcji 4. Claude powtarza w niej też T-25
   (`docker exec ha-test-N …`).
