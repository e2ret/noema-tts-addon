# NOEMA TTS — аддон для Home Assistant

Локальный русский нейросетевой синтез речи (24 кГц, CPU-only) для Home Assistant по протоколу **Wyoming** (порт `10200`).

- Два голоса: **`female`** (женский) и **`male`** (мужской).
- Минимальная сборка на ONNX Runtime (без PyTorch, `llama.cpp`, TensorFlow Lite и ASR).
- Модели (~267 МБ) скачиваются один раз при первом запуске в `/data/model` и сохраняются между обновлениями.

## Установка как локальный аддон в Home Assistant (`amd64`)

1. Скопируйте папку `noema-tts-addon` на сервер Home Assistant в `/addons/local/noema-tts-addon` (или `/root/addons/noema-tts-addon` — в зависимости от вашей установки HAOS / Supervised).
2. В Home Assistant откройте: **Настройки → Дополнения → Магазин дополнений → (⋮) → Проверить наличие обновлений**.
3. Найдите **NOEMA TTS** в разделе *Локальные дополнения* и нажмите **Установить**.
4. В настройках аддона выберите голос (`female` или `male`) и число потоков (`threads`), затем нажмите **Запустить**.
5. Подключите в HA: **Настройки → Устройства и службы → Добавить интеграцию → Wyoming Protocol** → хост `local-noema-tts` (или IP HA / `127.0.0.1`), порт `10200`.
6. Выберите **NOEMA TTS** в настройках голосового ассистента (например, для [`noema-alice`](https://github.com/e2ret/noema-alice)).

## Предсобранный образ через GitHub Actions (без компиляции на сервере HA)

В репозитории уже есть workflow [`.github/workflows/build.yaml`](.github/workflows/build.yaml):

1. Залейте `noema-tts-addon` в свой репозиторий на GitHub (ветка `main`).
2. Дождитесь завершения Action **Build NOEMA TTS Add-on** (соберёт `ghcr.io/<username>/noema-tts-amd64` за несколько минут).
3. В настройках GitHub Packages сделайте пакет `noema-tts-amd64` публичным (**Package settings → Change visibility → Public**).
4. В [`noema_tts/config.yaml`](noema_tts/config.yaml) раскомментируйте строку `image: "ghcr.io/e2ret/noema-tts-{arch}"` (подставив свой логин).
5. Добавьте этот GitHub-репозиторий в **Магазин дополнений → (⋮) → Репозитории** в Home Assistant — установка пройдёт за ~30 секунд.

## Лицензия и сторонние компоненты

Код аддона: **MIT**. В качестве движка и акустических весов используются открытые компоненты под лицензией MIT (`salute-developers/giga-edge-sdk`, `ai-sage/GigaEdge-Models`).
