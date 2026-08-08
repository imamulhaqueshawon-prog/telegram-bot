# telegram-bot & Offline Shooter Game

## Telegram AI Assistant Bot
This repository hosts a multi-turn Telegram conversational bot integrated with the Groq API (specifically utilizing the `llama-3.3-70b-versatile` model).
Features:
- Full conversational memory tracking.
- Response stream processing.
- Multi-user thread isolation.

To run the bot locally:
1. Complete dependencies installation:
   ```bash
   pip install -r requirements.txt
   ```
2. Start the bot:
   ```bash
   python github.com/imamulhaqueshawon-prog/telegram-bot/new/bot.py
   ```

---

## Free Fire Offline 2D - Local Multiplayer Game (ফ্রি ফায়ার অফলাইন ২ডি)
We have built an offline 2D Multiplayer Shooter game inside the `offline_shooter/` directory inspired by Free Fire, playable completely offline over Local Area Network (LAN) or Mobile Hotspot!

### Features
- **LAN/Hotspot Multiplayer** using Python multi-threaded Sockets.
- **2D Battleground Arena** with obstacle crates for cover.
- **Shrinking Safe Zone** (White Play Zone) which damages players outside it.
- **Live Leaderboard & Live Kill Feed** on custom Pygame HUD overlays.
- **Respawn System**: Players respawn within 3 seconds after being eliminated.

### Rules & Bengali Setup Guide
A complete step-by-step Bengali instructions guide is available inside:
👉 [offline_shooter/README_BG.md](offline_shooter/README_BG.md)
