# Endpoints: models in the home network

← [README](../../README.md)

The Spark computes no models itself. Every model comes from an OpenAI-compatible service in the home network, such as Ollama, LM Studio, vLLM, llama.cpp or Speaches. The admin enters the services under Settings → Endpoints. Until then nothing is set: the Spark does not take over addresses from older versions (a hard cut), and the assistant says with fixed sentences what is missing.

## What you need

- A Raspberry Pi 5 (or another 64-bit Linux computer) with the Spark, installed as in [Installation in detail](installation.md).
- For every kind you want to use, a service in the home network with an OpenAI-compatible API. One computer can offer several kinds.

| Kind | Interface | Note |
|---|---|---|
| Language model | `/v1/chat/completions` with tools and streaming | needed for answers; without it the emergency mode understands only fixed commands |
| Helper model | `/v1/chat/completions` | short background jobs; without an address of its own the Spark takes the language model |
| Vision | `/v1/chat/completions` with `image_url` | pictures in a question; without an address of its own the language model |
| Speech recognition | `/v1/audio/transcriptions` | without it Parakeet listens on the Pi when its switch is on |
| Speech output | `/v1/audio/speech` | voices are only the names the service offers; without it the Pi voice speaks when its switch is on |
| Pictures | `/v1/images/generations` and `/v1/images/edits` | the panel checks every picture afterwards on the Pi |
| Music (optional) | the Spark's own music protocol (`/v1/musik …`) | there is no OpenAI standard for music and the Spark ships no server |

## Entering an endpoint

1. Choose the kind under Settings → Endpoints.
2. Enter the address, for example `http://192.168.178.20:11434/v1`: always an IP address in the home network or on this computer, never a name, so no name can point elsewhere later.
3. If the service wants one, enter the key. Then choose the model from the service's list, for speech output the voice.
4. "Check": the Spark asks the service once and remembers with which address and model the check passed. If either changes, the endpoint is "not checked" again; it is still used.

Saving, checking and deleting need the code (second sign-in step). The settings of speech output and speech recognition (voice, speed, text clean-up) stay under Settings → Speech output and Settings → Speech recognition.

## Ersatz and emergency mode

- Every kind can have an **Ersatz**, a second endpoint. If the main endpoint does not answer for 30 seconds, the Spark takes the Ersatz until the main endpoint answers again. It looks every 15 seconds.
- For listening and speaking the Pi itself can stand in: **Parakeet** listens (switch "Emergency listening with Parakeet"), the **Pi voice** speaks with Piper (switch "Pi voice"). Both run only on 127.0.0.1 (ports 31009 and 31022).
- Without a language model the emergency mode understands fixed commands such as lights, time and reminders; chats, reminders and calls keep running.

## How the connection is protected

- **Home network only**: only addresses in the home network or on this computer are allowed. The guard (netguard, level HOME) checks the address again at every use, not only when saving, and refuses the panel's own ports.
- **Certificate**: with https and an own certificate the Spark reads the certificate, you compare the SHA-256 fingerprint and confirm it. After that only exactly this certificate counts (pinned). Without a confirmation https checks the usual way.
- **Keys**: keys live only in `STATE/endpunkte.json` (mode 0600), never in the configuration, on a page, in the log or in the backup. A page only sees whether one is set.
- **Answers are data**: what an endpoint returns is never a command. The panel picks tools by fixed rules, checks pictures afterwards, and logs carry only the kind, fixed words and numbers.
- **Not in the cloud**: the Spark does not take endpoints on the internet (such as OpenAI itself). That would be a later step of its own with its own rules.

## The computer's case (Pironman 5)

If the Raspberry Pi sits in the Pironman 5 case, the small display shows the state, the four LEDs light in the status colour and the fans run by temperature. Switch it on under Features → Case (admin only): choose "Pironman 5", "Set up" (admin code), then "Restart". Or at installation `sudo ./install.sh --gehaeuse pironman5` and restart the Pi afterwards.

- **Set up** writes a marked block into `/boot/firmware/config.txt` (I2C, SPI, fan on GPIO 6 with on and off limits), loads `i2c-dev` and gives the service user the groups `i2c`, `spi`, `gpio`. A copy of the old file stays as `config.txt.speech-spark-alt`. **Remove** takes out only this block.
- **Display** (SSD1306, 128×64) switches every few seconds between the pages Spark, services and maintenance, Pi, endpoint gone or paused, network, models (which endpoint answers per kind), security, devices, house, power, version, active 10 min (how many people asked in the last 10 minutes, without names) and CPU and RAM of the Pi as two big numbers. Under Features → Case every page is shown as a small picture with the values of now: a tap switches a page on or off, dragging or ◀ ▶ changes the order. If an endpoint is gone, its page comes first. During an update the display shows only "Update" with a percentage and a bar. Night mode: off, dim or fully off between two hours; against burn-in the content moves every 3 minutes.
- **LEDs**: green = all running, yellow = pause, a note or a service missing, red = the language model endpoint does not answer.
- **Fans** are run by the kernel itself (overlay `gpio-fan`); the limits apply after the next set-up and restart.

The panel never writes system files itself: it leaves a wish and starts the fixed unit `speech-spark-gehaeuse`, which checks the wish again and writes the block itself. Check with `sudo speech-spark gehaeuse status`; the live box "Case" shows display, LEDs and page, the logs are in the area "gehaeuse".

## The computer at a glance

Status → Summary shows a tile for this computer on top (memory in use, CPU, temperature, disk) and per kind which endpoint answers: main endpoint, Ersatz, Pi or none. Under "Computer" there are curves of the last 20 minutes: CPU, memory, temperature and fan, memory card or SSD, network, power (undervoltage and throttling of the Raspberry Pi) and its services, plus "Panel hung" ([Security and operation](security-and-operation.md)). Under "Needs you" the panel reports by fixed rules: from 80 °C, throttled or short of power, less than 0.5 GiB memory or 10 % disk free, an endpoint not answering. Only numbers and fixed words are shown, never addresses or keys. Logs in the area "system".

## Control centre on the screen

A screen on the Pi's HDMI output shows the control centre: everything on one display, as plain text without a desktop or browser. Switch it on under Features → Control centre on the screen; after that it starts by itself at every boot on the first screen, without a login. Switching it off ends it and the normal login comes back.

- **Top**: overall state, running requests, notes, maintenance and version, below that the numbers of the day.
- **Middle**: the stages listening, router, language model, tools and speaking, next to them the Pi with CPU, memory, temperature and 20-minute curve and the endpoints answering right now. Every running request has its own colour; a finished answer stays with "done in … s" as in the live overview.
- **Left** the devices with a request and the connected devices; **right** the services and targets of the live overview, "Needs you", the latest events, security and maintenance.
- **Bottom** the last 20 minutes as curves and the answers per hour.

The font follows the screen (Full HD about 160 × 45 characters, 4K with a font twice as large). Between "Display off from" and "Display on from" (default 23 to 7 o'clock) it switches the screen dark. Only kind, place, time and numbers are shown, never questions, answers or names: everyone in the room sees it. The display asks only the panel on the same computer (127.0.0.1) with a key of its own. Logs in the area "system" (`schirm: …`).

## Checking and troubleshooting

| What | Where |
|---|---|
| Does every endpoint answer, which model, checked or not | Settings → Endpoints, "Check" |
| Which endpoint answers right now (main, Ersatz, Pi) | Status → Live and Status → Summary |
| Once all the way: listen, answer, speak | Status → Checks |
| Logs of the endpoints (only kind, fixed words, numbers) | Status → Logs, lines with `endpunkt:` |

Technical background: [Security and operation](security-and-operation.md) and [Architecture](architecture.md).
