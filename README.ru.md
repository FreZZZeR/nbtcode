# nbtcode

> **Язык:** [English](https://github.com/FreZZZeR/nbtcode/blob/main/README.md) · Русский — как добавить язык, см. [TRANSLATING.md](https://github.com/FreZZZeR/nbtcode/blob/main/TRANSLATING.md).

Чтение, декодирование, подпись и запись **кодировки** головных устройств BMW **NBT EVO** и **NBT original** по
ENET/HSFZ — маленькая Python-библиотека и CLI без зависимостей.

> 🤖 **Управляется ИИ-агентом или техническим оператором у машины — это не самообслуживаемое
> потребительское приложение.** Каждая команда предполагает того, кто умеет прочитать UDS
> negative-response, подключить ENET и оценить, как изменение повело себя на устройстве. Начните с
> **[AGENTS.md](https://github.com/FreZZZeR/nbtcode/blob/main/AGENTS.ru.md)**: модель работы, две плоскости доступа (почему кодировке и FSC **не
> нужен SSH**) и карта рисков.

> **Область: NBT EVO + NBT original (QNX)** — iDrive **ID3 / ID4 / ID5 / ID6**. Это **не** для MGU / **ID7+**
> (BMW OS 7/8, Linux); это другое головное устройство и другая платформа. См.
> [docs/scope.md](https://github.com/FreZZZeR/nbtcode/blob/main/docs/scope.ru.md).

> ⚠️ **Запись кодировки может «окирпичить» или ухудшить работу головного устройства.** Чтение
> безопасно; запись защищена воротами, по умолчанию идёт «вхолостую» (dry-run) и отказывается
> работать, пока VIN подключённой машины не совпадёт с вашим. Всегда делайте бэкап, проверяйте
> офлайн и держите бэкап как откат. Только на своей машине.

## Статус

Версия 0.8.x, ядро на чистом stdlib, на PyPI (`pip install nbtcode`). Кодировка не зависит от платформы —
один и тот же транспорт HSFZ и подпись `BMWSigVerify` на обоих устройствах; упаковка `root` / SWDL / SWIP
выбирает целевое устройство через `--platform evo|nbt`. Проверено на **NBT EVO** (ARM, iDrive 5/6); **NBT
original** (Intel x86, iDrive 3/4) новее и меньше проверен на живом юните — см. [docs/scope.md](https://github.com/FreZZZeR/nbtcode/blob/main/docs/scope.ru.md)
и постатейный статус ниже. Что доказано, а что нет:

- **Кодировка (диагностическая плоскость) — доказана на реальных данных (NBT EVO).** Транспорт HSFZ, подпись
  `BMWSigVerify`, `read`/`decode`/`verify`/`sign`/`write`. Подписчик воспроизводит собственную подпись NCD
  реальной EVO-машины **байт-в-байт** ([examples/a4a.md](https://github.com/FreZZZeR/nbtcode/blob/main/examples/a4a.ru.md)); тот же алгоритм применим к NBT
  original, но **ещё не воспроизведён на реальной NBT-original машине**. `write` — **по умолчанию
  dry-run**, с воротами по VIN. `recover-key` восстанавливает ваш ключ NCD/L3 из вашей же PSdZData (точно);
  `build-catalog` расшифровывает ваш `.caf` → полный скелет координат (1469 для CAFD `00001EF6`;
  A4A/CarPlay подтверждены), имена — слой сообщества. (`recover-key`/`build-catalog` — extra `crypto` + `openssl`.)
- **FSC-активации, owner-CA (`fsc …`) — крипта доказана офлайн; своп owner-CA подтверждён на машине.**
  `keygen`/`mint`/`verify`/`whosigned`/`fingerprint`/`from-log`/`find-blobb`/`patch-blobb` доказаны на
  реальных якорях и FSC офлайн. Полный путь — сменить якорь на свой (`patch-blobb` + `fw install`),
  сминтить под него, записать FSC — **выполнен на реальной NBT EVO**, где CarPlay на заводском якоре «не
  продавался»: голова приняла сминтенный код и CarPlay вернулся. Два урока: подтверждённая на машине
  запись сделана через **E-Sys**, и голова **проверяет short-VIN машины** в теле FSC (код, сминтенный для
  другой машины, отвергается). Собственные `apply`/`disable` (SwtRoutine `0x0F1F`; store `0x07` = SWID +
  сырой FSC, read `0x0B`, disable `0x0A`) теперь входят в coding-сессию, чтобы открылся L3; по-прежнему
  dry-run по умолчанию, ворота по VIN. `read` не требует SecurityAccess.
- **Root / OPT_DEBUG (`root …`) — реализован, ещё не на живом юните.** Поднимает dev-SSH диагностическим
  SWDL-флешем (`swdl.py`): version-matched `starter.cfg`, dry-run, обратимо.
- **Установка прошивки (`fw …`, опциональный extra `[ssh]`) — отработана на реальной голове QNX 6.5.**
  Безопасная замена файла по dev-SSH (бэкап → upload → **побайтовая обратная сверка** → выставить режим →
  rename-over → рестарт). На реальных головах нет `wc`, а `chmod` лежит в `/opt/os/bin`, поэтому сверка
  читает файл обратно целиком, а режим ставится до rename (0.8.4) — при любом несовпадении команда
  прерывается, не тронув живой бинарь. Полную замену сперва отрепетируйте в эмуляторе.
  См. [docs/testing.md](https://github.com/FreZZZeR/nbtcode/blob/main/docs/testing.ru.md).

## Установка

```bash
pip install -e .          # чистый stdlib; без рантайм-зависимостей
```

## Быстрый старт

```bash
export NBTEVO_OWN_VIN=<ваш VIN>      # VIN машины, которой вы владеете

# 1. Идентифицировать устройство (читает SVK: BTLD + CAFD + VIN). Никогда не предполагать их.
nbtcode identify --host 169.254.199.99

# 2. Сделать бэкап живой кодировки в NCD (делать каждый раз — это и есть откат).
nbtcode read --host 169.254.199.99 -o backup.ncd

# Посмотреть, что говорит текущая кодировка, против каталога.
nbtcode decode --ncd backup.ncd --catalog catalogs/cafd_00001ef6.json

# 3. Восстановить ВАШ ключ подписи кодировки из ВАШЕЙ PSdZData (один раз), затем доказать, что
#    подписчик воспроизводит собственную подпись машины байт-в-байт.
nbtcode recover-key --btld 00001FFD --psdzdata /path/to/psdzdata -o key.json
nbtcode verify --ncd backup.ncd --key key.json

# 4. Поменять байт кодировки и переподписать офлайн (локальная проверка до отправки на машину).
nbtcode sign backup.ncd modified.ncd --key key.json --set 0x3000,107,1,0x80,7

# 5. Записать (DRY RUN, пока нет --commit; --commit заново сверяет VIN и подпись).
nbtcode write --host 169.254.199.99 --ncd modified.ncd --key key.json --l3-key l3.json --commit

# 6. Подтвердить: прочитать обратно и сравнить, посмотреть, как поднимается HMI. Откат = запись backup.ncd.
nbtcode read --host 169.254.199.99 -o after.ncd
```

## Диагностика ENET

```bash
nbtcode discover --bind-ip 169.254.1.10             # локальный IP интерфейса ENET
nbtcode identify --host 169.254.199.99              # VIN и весь SVK, включая SWFL
nbtcode fsc read --host 169.254.199.99 --appno 0x0143 --trace fsc.jsonl
nbtcode reset --host 169.254.199.99 --verify-timeout 60
```

`discover` показывает роли шлюза FEM/ZGW и головного устройства. Трейс FSC записывает в новый JSONL-файл
время, диагностические адреса, ответы входа в сессию и коды NRC. VIN, IP и содержимое FSC в файл не попадают.
`fsc read` использует последовательность E-Sys (`0x03`, затем SWT `0x42`, после чтения штатная `0x01`).
Команда выводит `present`, когда GetFSC возвращает статус `OK` и данные FSC.

`reset` сверяет VIN перед отправкой `11 01`. Успех требует подтверждения `51 01` и нового ответа с тем же VIN
от выбранного блока. При неполной проверке команда показывает, какой этап не подтверждён. Готовность HMI проверяется отдельно.

## Как это работает (один абзац)

NBT EVO заново проверяет криптографическую подпись над своей кодировкой **при каждой загрузке**.
Сырая правка байта откатится, если не пересчитать подпись ключом, который выбирает загрузчик (BTLD).
Поэтому долговечное изменение — это: поправить датагруппы, пересчитать подпись `BMWSigVerify` (MD5,
RSA `e=3`, фирменная BMW кодировка big-number с перестановкой слов, хранится в датагруппе `0x3010`),
затем записать обе через аутентифицированную UDS-сессию кодировки (SecurityAccess L3, `2E` по каждой
датагруппе, подпись последней, `CheckCodingSignature`, CPS, сброс). Математика — в
[`nbtcode/coding.py`](https://github.com/FreZZZeR/nbtcode/blob/main/nbtcode/coding.py); проводной поток — в [docs/protocol.md](https://github.com/FreZZZeR/nbtcode/blob/main/docs/protocol.ru.md).

## Каталоги — как сырая координата становится читаемым параметром

`0x3000,107,bit7` не значит ничего, пока **каталог** не скажет, что это `A4A` на вашей CAFD. Каталоги —
это карты по CAFD, собранные из **вашей собственной** PSdZData через `nbtcode build-catalog` (см.
[catalogs/README.md](https://github.com/FreZZZeR/nbtcode/blob/main/catalogs/README.ru.md)). Это держит провенанс чистым и позволяет сообществу
добавлять устройства вкладом каталогов, а не кода — один и тот же код обслуживает любую сборку NBT
EVO. Чтобы добавить или назвать параметр, следуйте
**[catalogs/CONTRIBUTING.md](https://github.com/FreZZZeR/nbtcode/blob/main/catalogs/CONTRIBUTING.ru.md)** (для людей и агентов).

## Активации FSC (owner-CA)

Отдельная от кодировки возможность: FSC (CarPlay, навигация, A4A…) проверяется против одного модуля
(**blobB**) в прошивке (`e=3`/MD5), а не против ключа кодировки BMW. На своей машине можно перенести
это доверие на **свой** ключ и минтить FSC под ним:

```bash
nbtcode fsc keygen -o owner.json --blobb owner_blobB.bin           # ваш якорь e=3
nbtcode fsc find-blobb NBTCarHU                                    # найти установленный якорь + отпечаток
nbtcode fsc whosigned --fsc a.fsc --fsc b.fsc --recover           # чей якорь на б/у устройстве?
nbtcode fsc patch-blobb NBTCarHU --key owner.json --backup stock_blobB.bin -o NBTCarHU.patched
nbtcode fsc mint --key owner.json --appno 0x0143 -o carplay.fsc   # берёт short-VIN из $NBTEVO_OWN_VIN (или --fscs-id)
nbtcode fsc apply --fsc-dir ./fscs                                # dry-run; добавьте --host/--l3-key/--commit для записи
nbtcode fsc read  --host 169.254.199.99 --appno 0x0143            # статус (безопасно, без SecurityAccess); подписывает известные фичи
nbtcode fsc disable --host 169.254.199.99 --appno 0x0143          # dry-run; добавьте --l3-key/--commit чтобы отключить
```

`verify` / `parse` / `fingerprint` / `from-log` дополняют картину. Установка пропатченного `NBTCarHU` —
шаг замены прошивки (риск «кирпича»): сохраните сток-якорь (`--backup`), держите его для отката и
сначала отрепетируйте своп в эмуляторе — см. [docs/testing.md](https://github.com/FreZZZeR/nbtcode/blob/main/docs/testing.ru.md). nbtcode умеет и сам
установить файл по SSH — `nbtcode fw install` (опциональный extra `[ssh]`): бэкап + rename-over новым
inode, dry-run по умолчанию (`fw pull` снимет живой бинарь для патча, `fw revert` вернёт стоковый).
Этот шаг требует root-шелла на устройстве — см. **[docs/root-access.md](https://github.com/FreZZZeR/nbtcode/blob/main/docs/root-access.ru.md)**: как
включается root/SSH (OPT_DEBUG), почему это ENET-флеш, а не SSH-операция сама по себе, и его риски.

### Какие фичи лицензируются по FSC

`fsc read` подписывает те, что nbtcode знает; любой другой appno печатается голым номером (имена не выдумываем):

| appno | фича | | appno | фича |
|---|---|---|---|---|
| `0x0143` | CarPlay | | `0x00E5` | M Laptimer |
| `0x00A0` | Navi Pro | | `0x009C` | A4A / BMW Apps |
| `0x0120` | Карта Европы (ID5) | | `0x009E` / `0x009F` | iSpeech / TTS |
| `0x00F0` / `0x00F1` | Навигация / Карта (ID4) | | `0x016E` / `0x016F` | Speech NLU / TTS |
| `0x006F` | Спутниковый тюнер | | | |

Два места, где легко ошибиться:

- **FSC привязан дважды** — к **юниту** (ваш якорь) *и* к **машине** (её short-VIN, последние 7 символов
  VIN, в теле FSC). Код, сминтенный для другой машины, отвергается. `mint` берёт short-VIN из
  `$NBTEVO_OWN_VIN` (или `--fscs-id`) — ставьте VIN **целевой** машины.
- **У Android Auto нет FSC.** Это софт (демон `nbt-aad` по root-SSH), а не лицензируемая фича — appno под
  него не существует. По FSC лицензируются только заводские фичи выше.

Своп якоря — **одноразовый** шаг прошивки. Своп обнуляет коды старого якоря, поэтому заново сминтите каждую
нужную фичу и `apply` их; добавить ещё позже — это просто `mint` + `apply`, без повторного флеша. После
`apply` сделайте power-cycle головы, чтобы она перечитала новый FSC.

## Кастомная заставка запуска

Команда `nbtcode startup install` устанавливает AVI и PNG в слот M на NBT EVO,
а `nbtcode startup rollback` восстанавливает оба оригинала.
[Рецепт заставки запуска](https://github.com/FreZZZeR/nbtcode/blob/main/docs/startup-animation.ru.md)

## Лицензия и провенанс

Apache License 2.0 — см. [LICENSE](https://github.com/FreZZZeR/nbtcode/blob/main/LICENSE) и [NOTICE](https://github.com/FreZZZeR/nbtcode/blob/main/NOTICE). Apache 2.0 выбрана вместо MIT ради
двух встроенных защит, обе в её **Разделе 3**:

- **Автоматическая патентная лицензия — защищает пользователей.** Каждый контрибьютор даёт вечную,
  безвозмездную патентную лицензию на свой вклад, поэтому вы можете пользоваться проектом без
  позднейшего патентного иска от тех, кто его написал. (MIT о патентах молчит; Apache их даёт.)
- **Патентная «кнопка самоуничтожения» — защищает проект и сообщество.** Если кто-то начинает
  патентный иск, утверждая, что эта работа нарушает патент, его патентная лицензия на неё
  **прекращается автоматически** со дня подачи — чтобы патенты нельзя было обратить против
  сообщества, продолжая при этом пользоваться грантом.

Ретализация Apache ограничена **патентными** исками по этой работе; она не отзывает права по
авторскому праву или по несвязанным спорам. Более широкое защитное прекращение было бы нестандартной
надстройкой над канонической лицензией — обсуждайте в issue, а не правкой `LICENSE`.

Это независимая реализация, не вендорящая стороннего кода — в основном clean-room, с одним модулем
(`swdl.py`), повторяющим наблюдаемое проводное поведение существующего флешера; см. [CREDITS.md](https://github.com/FreZZZeR/nbtcode/blob/main/CREDITS.md).
