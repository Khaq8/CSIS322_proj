# 🌐 CSIS322_proj: TCP Quiz Game

**Course:** CSIS 322  
**Semester:** Fall 2026  
**Project:** TCP Server Quiz Game

---

## Team Members

| Name | Student ID |
|:-----|:-----------|
| Khaled Ahmad | S00032746 |
| Yousef Aman | S00062071 |
| Nourah Alhamdan | S00032629 |
| Abdulrahman Ahmad | S00056245 |
| Yousef Khabsa | S00070708 |

## Project Overview

A TCP-based quiz application with one server and three clients. Players connect to the server, answer five multiple-choice questions, and compete on a shared leaderboard.

### How It Works

1. Start the TCP server
2. Open three client terminals
3. All three players join and play simultaneously

---

## Getting Started

### Prerequisites

- [Git](https://git-scm.com/downloads)
- [Python 3.x](https://www.python.org/downloads/)
> **Note:** No external dependencies required all imports use the Python standard library.

### Installation

**Linux / macOS**

```bash
git clone https://github.com/Khaq8/CSIS322_proj.git
cd CSIS322_proj
python3 main.py
```

**Windows**

```powershell
git clone https://github.com/Khaq8/CSIS322_proj.git
cd CSIS322_proj
py main.py
```

> **Note:** On Windows, use `py` instead of `python` if the command isn't recognized. On some Linux distributions, use `python3` if `python` isn't found. Verify your installation with `python3 --version` or `py --version`.

---

## ✨ Features Implemented

| | Feature | Description |
|---|---------|-------------|
| 🎮 | Normal game (3 players) | All clients receive five questions and a final scoreboard. Scores match submitted choices. |
| ✅ | Different answer patterns | Correct answers earn 1 point; incorrect earn 0. All scores stay within 0–5. |
| ⛔ | Empty or duplicate player name | Server rejects with a readable message. Existing players remain connected. |
| 🔁 | Invalid or blank input | Player can retry; the question does not close due to invalid input. |
| ⚡ | Simultaneous answers | Each player is counted once. No score updates lost; next round starts exactly once. |
| 🚫 | Duplicate / outdated answers | Extra or stale submissions do not affect scores. |
| 📴 | Client disconnects mid-game | Server stops waiting for that player; remaining players finish. Departed player is labeled in final results. |
| 🛑 | Server stopped or unavailable | Client displays a clear error message and exits safely. |
| 🚪 | Late connection attempt | New player receives a rejection; the active game continues unaffected. |
| 📦 | Split / combined message delivery | Receiver correctly handles messages arriving in fragments or multiple messages in one packet. |
| 📋 | Logging system | All events (connections, scores, errors, disconnections) are logged with timestamps to `server.log`. |

---

## 📂 Project Structure

```
TCP_Quiz_Game/
├── main.py
├── server.py
├── client.py
├── requirements.txt
└── server.log
```   
