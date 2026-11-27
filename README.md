# Sage Home

A free, local-first desk assistant from Automarama. Use a Raspberry Pi 5 running 64-bit Raspberry Pi OS, or a Linux computer with Python 3.9 or later. The Pico edition of the owl can act as a peripheral. It cannot run this Linux software.

## First five minutes

Download the ZIP and run the commands below from the extracted folder. For an installed Linux command, use `python3 -m venv ~/.venvs/sage-home`, then `~/.venvs/sage-home/bin/pip install .`. Use `~/.venvs/sage-home/bin/sage-home` in place of `python3 sage.py`.

Download and extract the source ZIP. From the extracted folder run `python3 sage.py --help`. The core commands use the Python standard library. For example:

```sh
mkdir -p "$HOME/SageLibrary"
export SAGE_LIBRARY="$HOME/SageLibrary"
printf '%s\n' 'The spare filter is on the bottom shelf.' > "$SAGE_LIBRARY/workbench.txt"
python3 sage.py find filter
python3 sage.py status
```

Open http://127.0.0.1:8765 on that machine for the gear status dial. Ctrl+C stops the server. To see it on a watch with a browser on the same trusted Wi-Fi, use the Pi’s actual private IPv4 address, e.g. `python3 sage.py status --bind 192.168.1.45`, then open that address at port 8765 on the watch. It exposes only a gear, local time and the Pi's reported temperature when available. The watch view is a web page, distinct from a Bluetooth pairing or a native watch app. Leave router port forwarding off.

## Ask and speak locally

Install [Ollama for Linux](https://ollama.com/download/linux), start it locally and run `ollama pull smollm2:360m` once while online. Then disconnect and try `python3 sage.py ask "Give me three ways to label spare cables"`. Choose another downloaded local model with SAGE_MODEL. The small model is a starting point and can give incorrect answers. Prompts go to localhost. No paid account or API key is required for local questions.

For push-to-talk on a Pi with a USB microphone and speaker, install `alsa-utils` and `espeak-ng` using your OS package manager. In a Python virtual environment install `vosk`, download and extract an [English Vosk model](https://alphacephei.com/vosk/models), and set SAGE_VOSK_MODEL to that directory. Run `python3 sage.py voice`. It listens for six seconds, recognizes speech locally and speaks the local model’s response. Launch it for each turn. Audio is removed at the end of the turn.

## What the tools do

Run `python3 sage.py chat` for a conversation. Try “find filters in my library”, “turn on the desk light”, “print workbench.txt on Desk”, “search the web for a round LCD” or “shop for Waveshare 19192”. The most recent five conversational turns stay in memory until you exit. The voice command supports the same phrases. For live web results in the terminal, set SAGE_SEARCH_URL to your own [SearXNG](https://docs.searxng.org/dev/search_api.html) instance with JSON results enabled. Without that optional service, general search opens the browser.

| Command | Behavior |
|---|---|
| `find filter` | Search names of PDF, EPUB, Markdown and text documents in SAGE_LIBRARY plus the first 128,000 characters of text/Markdown files. |
| `print workbench.txt --printer Desk` | Show the exact file and printer, request confirmation, submit one copy through CUPS. Use `lpstat -p` to find the queue. |
| `web "round LCD for Pi"` | Open a live general web search in your browser, or print its URL on a headless Pi. |
| `wiki "stereopsis"` | Retrieve live article matches and source links from Wikipedia. |
| `shop "Waveshare 19192"` | Open product search. Review the seller, total and checkout yourself. Sage stores no card data and places no orders. |
| `light light.desk state` | Read an explicitly allowed Home Assistant light. `on` and `off` prompt before acting. |

Prefix each command with `python3 sage.py`. Device operations are explicit commands. Model replies are text and cannot issue commands on their own. Only web, wiki and shop send search text to external sites. For Home Assistant set SAGE_HA_URL to its HTTPS address or local loopback HTTP, SAGE_LIGHTS to a comma-separated list of approved light entity IDs and SAGE_HA_TOKEN to a local user's long-lived token. Keep the token in your own environment. Do not include it in the source tree. [Home Assistant REST documentation](https://developers.home-assistant.io/docs/api/rest/)

## Binocular camera bench project

For a bare 240 × 240 round LCD there is also a local gear-face renderer. Install Pillow (`python3-pil` on Raspberry Pi OS) and run `python3 dial.py --preview gear.png` to see the design. If your installed display driver exposes the LCD as a secondary 240 × 240 RGB565 framebuffer, use `python3 dial.py --framebuffer /dev/fb1`. It checks the device format, shows the gear and its reported host temperature, and refreshes every 30 seconds. Use the display manufacturer's wiring and driver for your Pi OS version. Physical panel support is still awaiting a bench run.

Fit two matching camera boards on parallel mounts. The lens looks out through a round pupil. Run two independent ribbons to CAM/DISP0 and CAM/DISP1 on a Pi 5. The SPI forehead display keeps both MIPI ports available. For standard camera boards use 15-to-22-pin camera cables. Attach the ribbons with power disconnected. [Raspberry Pi camera instructions](https://www.raspberrypi.com/documentation/accessories/camera-software.html)

1. Install the Pi OS camera apps and verify both sensor indices with `rpicam-hello --list-cameras`. Cover the left pupil briefly to verify sensor 0 is left. Capture with `python3 sage.py capture pairs/01`. The folder must be new. It saves left.jpg and right.jpg. Do not move the calibration board during an exposure pair.
2. Install the OS packages `python3-opencv` and `python3-numpy`. Capture at least ten usable pairs of a flat checkerboard at varied angles, distances and positions covering the frame. Fix both cameras’ focus and mounts. Use an asymmetric internal-corner count, e.g. 9 by 6, and keep board orientation consistent.
3. Measure the actual square width, e.g. 20 mm, then run `python3 stereo.py calibrate pairs room.npz --cols 9 --rows 6 --square-mm 20`. Check that the estimated baseline matches the measured eye spacing. Recalibrate after moving the cameras.
4. Capture a stationary, textured scene in a new folder, then run `python3 stereo.py disparity scene room.npz disparity.png`. This makes a relative disparity image. Moving scenes need synchronized capture and verified calibration. The baseline and depth accuracy still need validation on physical Sage hardware.

## Windows home AI starter

On Windows x64 with Python 3.9+, `py home_ai.py setup` downloads a pinned llama.cpp CPU build and quantized SmolLM2 weights (about 296 MB). Both are checked against pinned SHA-256 hashes. `py home_ai.py ask "What color is snow?"` and `py home_ai.py chat` run locally afterward. No model weights are bundled. [llama.cpp](https://github.com/ggml-org/llama.cpp) · [runtime release](https://github.com/ggml-org/llama.cpp/releases/tag/b12803) · [quantized model](https://huggingface.co/bartowski/SmolLM2-360M-Instruct-GGUF) · [upstream model and license](https://huggingface.co/HuggingFaceTB/SmolLM2-360M-Instruct)

## License and support

Automarama's original software in this repository is MIT-licensed. Hardware, logos, optional software and downloaded models remain under their respective terms. Run `python3 -m unittest -v test_sage` for the portable checks. Validate connected devices on your own bench. No hosted subscription is needed. If this project helped you and you would like to contribute financially, [request a voluntary support link from Automarama](mailto:sales@automarama.com?subject=Support%20the%20Sage%20Home%20project). [Case files and build notes](https://automarama.com/builds/sage/)
