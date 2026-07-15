#  Slow PC Diagnoser

A real-time desktop utility built with Python and Tkinter that monitors your system's CPU, RAM, and Disk usage, identifies performance bottlenecks, and gives actionable recommendations to speed up a slow PC — all through a clean, dark-themed GUI.

## Features

- **Live System Monitoring** — Real-time CPU, RAM, and Disk usage with animated progress bars and color-coded status (Normal / High / Critical)
- **Top Processes Table** — Displays the top 30 resource-hungry processes (PID, Name, CPU%, RAM%, Status), sortable by any column
- **Process Search/Filter** — Instantly filter running processes by name
- **End Task (Kill Process)** — Force-close unresponsive or resource-heavy processes directly from the UI, with protection against killing critical system processes (e.g. `explorer.exe`, `lsass.exe`, `svchost.exe`)
- **Smart Recommendations** — Automatically generates suggestions (close apps, free up RAM, clear disk space, etc.) based on detected issues
- **System Details Panel** — CPU cores/frequency, RAM/Swap usage, Disk read/write speed, boot time, uptime, and page faults
- **Auto-Refresh / Manual Scan** — Auto-updates every 3 seconds, with the option to pause auto-scan or trigger a manual scan
- **Non-Blocking UI** — Background threading keeps the interface responsive during data collection; table selection is frozen while reviewing a process so it doesn't jump around

## Tech Stack

- **Python 3**
- **Tkinter / ttk** — GUI and themed widgets
- **psutil** — System and process monitoring
- **threading** — Non-blocking background data collection
- **subprocess** — Windows `taskkill` integration (with `psutil` kill as fallback)

## How It Works

1. The app collects live CPU, RAM, Disk, and process data on a background thread every 3 seconds.
2. Metrics are compared against thresholds (60% = High, 85%+ = Critical) to color-code the UI and raise alerts.
3. Based on detected issues, the Recommendations panel updates with relevant, actionable advice.
4. Users can search/filter processes, sort the table, and safely terminate non-critical processes directly from the interface.


> **Note:** For terminating certain protected processes, you may need to run the script as Administrator.

### Author

Syeda Ayesha Rashidi
