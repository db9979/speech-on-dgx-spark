# Speech

**English** | [Deutsch](README.de.md) · Idea: Dominik Bornhäußer

[![Buy me a coffee](https://img.shields.io/badge/Buy%20me%20a%20coffee-support-FFDD00?logo=buymeacoffee&logoColor=black)](https://buymeacoffee.com/zquu1xu570)

Spark is a voice assistant with a web panel, profiles and monitoring for a Raspberry Pi 5. It brings no models of its own: the language model, helper model, vision, speech recognition, speech output and pictures come from OpenAI-compatible endpoints in the home network (for example Ollama, LM Studio, vLLM, Speaches), plus an optional music service. Runs natively with systemd.

| Assistant | Status | Architecture |
|---|---|---|
| [![Assistant](docs/bilder/en-chat.png)](docs/bilder/en-chat.png) | [![Status](docs/bilder/en-zustand.png)](docs/bilder/en-zustand.png) | [![Architecture](docs/bilder/en-technik.png)](docs/bilder/en-technik.png) |

## Installation

```bash
git clone https://github.com/db9979/speech-on-dgx-spark
cd speech-on-dgx-spark
sudo ./install.sh
```

At the end the address and password are on the screen. The panel is at `https://SPARK:31443` (https is needed so the browser allows the microphone). Then enter for each kind the address of a service in the home network under Settings → Endpoints; until then nothing is set. Guide: [Endpoints](docs/en/endpoints.md).

| Task | Command |
|---|---|
| Update | button in the panel under *Settings → Update* or `sudo speech-spark update` |
| Show addresses | `sudo speech-spark info` |
| Set up endpoints | in the panel under *Settings → Endpoints* (address, key, model, Ersatz, certificate) |
| Develop on the Pi (OpenCode with the language model endpoint, install locally) | `sudo ./install.sh --entwickeln`, then *Features → Develop on the Pi*; used under *Status → Develop* (overview, terminal in the browser, code orders from the chat); guide with pictures in [Installation](docs/en/installation.md#developing-on-the-pi-with-opencode) |
| Screen in remote access (guacd) | `sudo ./install.sh --fernbild`, then *Features → Remote access to servers → Screen* |
| Case (Pironman 5) | `sudo ./install.sh --gehaeuse pironman5`, then restart |
| Uninstall | `sudo ./uninstall.sh` (configuration and endpoints stay; `--purge` deletes everything) |

All options are in [Installation in detail](docs/en/installation.md).

## Latest changes

<!-- New version: add one line at the top here and in CHANGELOG.md, drop the oldest line here (keep 10). Details go to docs/de and docs/en, not into this README. -->

- **V01.1.540** Models only through OpenAI-compatible endpoints in the home network (Settings → Endpoints), a hard cut without taking over old addresses; the music endpoint is optional, Parakeet and the Pi voice stand in; the own model computer with its console, Wärter, Werkstatt, clients, foreign model services, own voices, GPU cap and attack probe is gone
- **V01.1.539** Windows companion: the window stays open after a click, an error after a click no longer ends the program (error log and notification), build error since V01.1.372 fixed so updates arrive again
- **V01.1.538** Reverse proxy in Docker on the Pi: Settings → Security → Reverse proxy also takes the proxy's Docker network; the Pi itself as sender counts as outside
- **V01.1.537** Faster real-time answers, packages B and C: weather and appointments with a time phrase in one round, data fetched beside the first model round and already at the speaking pause, "Use the tone" ends listening earlier by Smart Turn, preparation timed per stage
- **V01.1.536** Faster real-time answers, package A: speed test under Status → Checks, the panel's preparation in the waiting times, faster first words in the basic set, a smaller first audio block for the first piece of an answer
- **V01.1.535** Fix live overview: resting services show grey instead of "not answering", old outages no longer stick, outages from yesterday with their date
- **V01.1.534** RED FIX: a self-test starts every test with a fresh minute instead of wobbling at the rate limit
- **V01.1.533** Fix displays: the language model tile shows the service that answers; draft models are no longer offered as a new language model
- **V01.1.532** Listening and speaking can move to the Pi entirely: Parakeet listens, the Pi voice speaks
- **V01.1.531** Classification (System One) through another service while the own model is off, and the quality test checks that service

All versions: [CHANGELOG.md](CHANGELOG.md)

## How it works

```mermaid
flowchart LR
  subgraph Clients["Devices and apps"]
    B["Browser and phone,<br/>iPhone and Android app,<br/>companion for Windows/Mac"]
    T["Terminal client spark-tui<br/>e.g. on the uConsole"]
    X["ESP32 speakers,<br/>HA Assist via Wyoming :31003,<br/>phone (SIP), Telegram,<br/>Siri, Pebble"]
    M["MCP and API programs<br/>Claude, n8n, Open WebUI"]
  end
  subgraph Panel["Raspberry Pi 5: the Spark"]
    G["Web panel :31080 / :31443<br/>sign-in, 2FA, passkeys,<br/>profiles, releases"]
    R["Router: tool choice<br/>by fixed rules"]
    K["Own knowledge: documents,<br/>reMarkable, memory"]
    S["Guard netguard<br/>allowed targets only"]
    LOG["Request history, live,<br/>backup, update after tests"]
    NB["Emergency mode: Parakeet<br/>and the Pi voice"]
  end
  subgraph Endpoints["Endpoints in the home network (OpenAI-compatible)"]
    LLM["Language model, helper model,<br/>vision"]
    ASR["Speech recognition"]
    TTS["Speech output"]
    IMG["Pictures"]
    MUS["Music (optional)"]
  end
  subgraph Out["Services and sources"]
    E["Home Assistant, calendar,<br/>mail, weather, parcels"]
    Q["SearXNG, Kiwix, Wikipedia,<br/>reMarkable cloud, MCP servers"]
  end
  B --> G
  T --> G
  X --> G
  M -->|"MCP server /mcp"| G
  G --> R
  R --> K
  R --> S
  S --> E
  S --> Q
  S ==>|"home network only,<br/>key and certificate per endpoint"| Endpoints
```

1. You speak into the phone, the browser, one of the apps, the terminal client, a speaker or the phone line. The panel signs you in, sends the sound to the **speech recognition** endpoint and gets text back.
2. The **router** picks by fixed rules which tools the question needs. The panel gives the text with memory, conversation history, own knowledge and exactly these tools to the **language model** endpoint.
3. If the answer needs the calendar, mail, weather, Home Assistant, web search, Kiwix or Wikipedia, the panel fetches the data itself; switching and entering things only after confirmation. The picture endpoint paints and changes pictures, and the panel checks every picture afterwards; an optional music endpoint makes music.
4. The answer goes sentence by sentence to the **speech output** endpoint and is played as a stream while the model is still writing. Priority makes sure spoken answers and important people come first.
5. If an endpoint is gone, its Ersatz takes over; for listening and speaking Parakeet and the Pi voice stand in on the Pi. Chats, reminders and calls keep running, and the emergency mode understands a few fixed commands without a language model.
6. MCP programs use the Spark as an MCP server with their own access, and own programs the language model at `/v1` with a key of their profile (Language model by API).

Every new feature is off by default. Once the admin releases it, it applies to every profile at once; only the admin can block single profiles. Guests get questions and answers only, never a tool. Updates run only after a green self-test and can be rolled back.

## Read more

- [Installation in detail](docs/en/installation.md): installing on the Pi, the `speech-spark` command, all options, update, uninstall
- [Endpoints](docs/en/endpoints.md): entering model services in the home network, Ersatz, certificate, emergency mode, case and control centre
- [Assistant and interface](docs/en/assistant.md): voice chat, phone, features, menu
- [APIs and integration](docs/en/apis-and-integration.md): language model by API, Spark as an MCP server, Siri, Pebble, terminal client
- [iPhone app](docs/en/iphone-app.md) and [Android app](docs/en/android-app.md): chat, calls, panel areas on the phone
- [Security and operation](docs/en/security-and-operation.md): sign-in, locks, backups, guard, self-test, logs
- [Architecture](docs/en/architecture.md): building blocks, path of a request, all storage places (also in the panel under Status → Technical)
- [Technical and troubleshooting](docs/en/technical.md): services and ports, measuring performance, troubleshooting
- [Coding guideline](docs/en/guidelines.md) and [Security checklist](docs/en/security-checklist.md): rules for every change, the checklist for new features

In the panel every feature has its own guide next to its switch under *Features*; the search (Ctrl K) finds each one.

## Support

The project is free. If you like it, you can support it at [buymeacoffee.com/zquu1xu570](https://buymeacoffee.com/zquu1xu570).

## License

FSL-1.1-MIT (Functional Source License), see [LICENSE](LICENSE). You may use, read, change and share the Spark for yourself, your family and friends, for teaching and research; the only thing not allowed is offering it as a competing commercial product. Every version turns MIT on its own two years after its release. Versions up to V01.0.542 remain under MIT. Third-party parts included (e.g. XiaoZhi firmware, Lucide icons) keep their own license. The packages the installation downloads and the models of the endpoints come under their own licenses. This project is not affiliated with NVIDIA or the Qwen team.
