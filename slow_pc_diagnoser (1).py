import tkinter as tk
from tkinter import ttk, messagebox
import psutil
import threading
import time
import platform
import datetime
import subprocess  

BG      = "#0f1117"
CARD    = "#1a1d27"
CARD2   = "#22263a"
ACCENT  = "#4f8ef7"
ACCENT2 = "#7c5cf6"
GREEN   = "#22c55e"
YELLOW  = "#f59e0b"
RED     = "#ef4444"
TEXT    = "#e2e8f0"
MUTED   = "#64748b"
BORDER  = "#2d3148"
BTN_BG  = "#2563eb"
BTN_HOV = "#1d4ed8"

CRITICAL_PROCESSES = ["system idle process", "system", "registry", "smss.exe", 
                      "csrss.exe", "wininit.exe", "services.exe", "lsass.exe", 
                      "svchost.exe", "explorer.exe"]

def get_status_color(percent):
    if percent < 60:   return GREEN
    elif percent < 85: return YELLOW
    else:              return RED

def get_status_label(percent):
    if percent < 60:   return "Normal"
    elif percent < 85: return "High"
    else:              return "Critical"

class ProgressBar(tk.Canvas):
    def __init__(self, parent, width=300, height=12, **kw):
        super().__init__(parent, width=width, height=height,
                         bg=CARD, highlightthickness=0, **kw)
        self.w = width
        self.h = height
        self._draw(0, ACCENT)

    def _draw(self, pct, color):
        self.delete("all")
        r = self.h // 2
        self.create_rounded_rect(0, 0, self.w, self.h, r, fill=CARD2, outline="")
        fill_w = max(0, int(self.w * pct / 100))
        if fill_w > r * 2:
            self.create_rounded_rect(0, 0, fill_w, self.h, r, fill=color, outline="")

    def create_rounded_rect(self, x1, y1, x2, y2, r, **kw):
        pts = [x1+r, y1, x2-r, y1, x2, y1, x2, y1+r,
               x2, y2-r, x2, y2, x2-r, y2, x1+r, y2,
               x1, y2, x1, y2-r, x1, y1+r, x1, y1]
        self.create_polygon(pts, smooth=True, **kw)

    def set(self, pct):
        self._draw(pct, get_status_color(pct))

class SlowPCDiagnoser(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Slow PC Diagnoser")
        self.state("zoomed")           
        self.configure(bg=BG)
        self.running    = True
        self.auto_scan  = True         
        self.user_selecting = False    
        self._last_disk_io   = None    
        self._last_disk_time = None
        self.cached_procs    = []      
        self.sort_ascending  = {}      

        self.f_title = ("Segoe UI", 20, "bold")
        self.f_head  = ("Segoe UI", 11, "bold")
        self.f_big   = ("Segoe UI", 22, "bold")
        self.f_small = ("Segoe UI",  9)
        self.f_mono  = ("Consolas",  9)

        self._build_ui()
        self._refresh()

    def _build_ui(self):
        header = tk.Frame(self, bg=BG)
        header.pack(fill="x", padx=20, pady=(18, 0))

        tk.Label(header, text="⚡ Slow PC Diagnoser",
                 font=self.f_title, bg=BG, fg=TEXT).pack(side="left")

        btn_frame = tk.Frame(header, bg=BG)
        btn_frame.pack(side="right")

        self.btn_scan = tk.Button(
            btn_frame, text="🔍  Scan Now",
            font=self.f_small, bg=BTN_BG, fg=TEXT,
            relief="flat", padx=12, pady=6, cursor="hand2",
            command=self._manual_scan)
        self.btn_scan.pack(side="left", padx=(0, 8))

        self.btn_auto = tk.Button(
            btn_frame, text="⏸  Pause Auto",
            font=self.f_small, bg=CARD2, fg=TEXT,
            relief="flat", padx=12, pady=6, cursor="hand2",
            command=self._toggle_auto)
        self.btn_auto.pack(side="left", padx=(0, 8))

        self.btn_kill = tk.Button(
            btn_frame, text="💀  End Task",
            font=self.f_small, bg="#7f1d1d", fg=TEXT,
            relief="flat", padx=12, pady=6, cursor="hand2",
            command=self._kill_selected)
        self.btn_kill.pack(side="left")

        self.lbl_time = tk.Label(header, text="", font=self.f_small, bg=BG, fg=MUTED)

        tk.Label(self,
                 text=f"System: {platform.node()}  •  {platform.system()} {platform.release()}",
                 font=self.f_small, bg=BG, fg=MUTED).pack(anchor="w", padx=22)
        self.lbl_time.pack(anchor="e", padx=22)

        tk.Frame(self, bg=BORDER, height=1).pack(fill="x", padx=20, pady=8)

        row1 = tk.Frame(self, bg=BG)
        row1.pack(fill="x", padx=20)

        self.cpu_card  = self._metric_card(row1, "CPU Usage")
        self.ram_card  = self._metric_card(row1, "RAM Usage")
        self.disk_card = self._metric_card(row1, "Disk Usage")
        for c in (self.cpu_card["frame"], self.ram_card["frame"]):
            c.pack(side="left", fill="both", expand=True, padx=(0, 10))
        self.disk_card["frame"].pack(side="left", fill="both", expand=True)

        self.banner = tk.Label(self, text="", font=self.f_head,
                               bg=BG, fg=TEXT, anchor="w", padx=14, pady=8)
        self.banner.pack(fill="x", padx=20, pady=(8, 4))

        rec_frame = self._make_card(self)
        rec_frame.pack(fill="x", padx=20, pady=(0, 8))
        tk.Label(rec_frame, text="💡 Recommendations",
                 font=self.f_head, bg=CARD, fg=ACCENT).pack(anchor="w", padx=14, pady=(10, 2))
        self.lbl_rec = tk.Label(rec_frame, text="Scanning...",
                                font=self.f_small, bg=CARD, fg=MUTED,
                                anchor="w", justify="left", wraplength=900)
        self.lbl_rec.pack(anchor="w", padx=14, pady=(0, 10))

        row2 = tk.Frame(self, bg=BG)
        row2.pack(fill="both", expand=True, padx=20, pady=(0, 16))

        self.stats_frame = self._make_card(row2, width=240)
        self.stats_frame.pack(side="left", fill="y", padx=(0, 10))
        tk.Label(self.stats_frame, text="System Details",
                 font=self.f_head, bg=CARD, fg=ACCENT).pack(anchor="w", padx=14, pady=(12, 4))
        self.stats_labels = {}
        for key, label in [
            ("cpu_cores",  "CPU Cores"),
            ("cpu_freq",   "CPU Freq"),
            ("ram_total",  "Total RAM"),
            ("ram_avail",  "Available"),
            ("swap_used",  "Swap Used"),
            ("disk_total", "Disk Total"),
            ("disk_free",  "Disk Free"),
            ("disk_read",  "Disk Read/s"),   
            ("disk_write", "Disk Write/s"),
            ("boot_time",  "Boot Time"),
            ("uptime",     "Uptime"),
            ("page_faults","Page Faults"),
        ]:
            row = tk.Frame(self.stats_frame, bg=CARD)
            row.pack(fill="x", padx=14, pady=1)
            tk.Label(row, text=label, font=self.f_small,
                     bg=CARD, fg=MUTED, width=14, anchor="w").pack(side="left")
            lbl = tk.Label(row, text="—", font=self.f_mono, bg=CARD, fg=TEXT, anchor="w")
            lbl.pack(side="left")
            self.stats_labels[key] = lbl

        proc_frame = self._make_card(row2)
        proc_frame.pack(side="left", fill="both", expand=True)

        ph = tk.Frame(proc_frame, bg=CARD)
        ph.pack(fill="x", padx=14, pady=(12, 6))
        tk.Label(ph, text="Top Processes",
                 font=self.f_head, bg=CARD, fg=ACCENT).pack(side="left")
        
        search_frame = tk.Frame(ph, bg=CARD)
        search_frame.pack(side="right", padx=10)
        tk.Label(search_frame, text="🔍 Filter:", font=self.f_small, bg=CARD, fg=MUTED).pack(side="left", padx=(0,4))
        self.search_var = tk.StringVar()
        self.search_var.trace_add("write", lambda *args: self._apply_filter())
        self.search_entry = tk.Entry(search_frame, textvariable=self.search_var, font=self.f_small, 
                                     bg=CARD2, fg=TEXT, bd=0, insertbackground=TEXT, width=18)
        self.search_entry.pack(side="left", ipady=3, padx=2)
        self.search_entry.config(highlightthickness=1, highlightbackground=BORDER, highlightcolor=ACCENT)

        cols = ("PID", "Name", "CPU%", "RAM%", "Status")
        self.tree = ttk.Treeview(proc_frame, columns=cols, show="headings",
                                 height=14, style="Dark.Treeview")
        
        for col, w in zip(cols, [60, 200, 70, 70, 90]):
            self.sort_ascending[col] = False
            self.tree.heading(col, text=col, command=lambda c=col: self._sort_column(c))
            self.tree.column(col, width=w, anchor="w" if col == "Name" else "center")
            
        self.tree.pack(fill="both", expand=True, padx=10, pady=(0, 10))
        self._style_treeview()

        # UI FIX: Bind selection events to freeze UI jumping
        self.tree.bind("<<TreeviewSelect>>", self._on_tree_select)
        self.bind("<Button-1>", self._on_screen_click)

    def _metric_card(self, parent, title):
        frame = self._make_card(parent)
        tk.Label(frame, text=title, font=self.f_small,
                 bg=CARD, fg=MUTED).pack(anchor="w", padx=14, pady=(12, 2))
        big = tk.Label(frame, text="0%", font=self.f_big, bg=CARD, fg=TEXT)
        big.pack(anchor="w", padx=14)
        bar = ProgressBar(frame, width=190, height=10)
        bar.pack(anchor="w", padx=14, pady=4)
        status = tk.Label(frame, text="Normal", font=self.f_small, bg=CARD, fg=GREEN, pady=4)
        status.pack(anchor="w", padx=14)
        return {"frame": frame, "big": big, "bar": bar, "status": status}

    def _make_card(self, parent, width=None):
        kw = {"bg": CARD, "bd": 0, "highlightthickness": 1,
              "highlightbackground": BORDER, "highlightcolor": BORDER}
        if width:
            kw["width"] = width
        return tk.Frame(parent, **kw)

    def _style_treeview(self):
        s = ttk.Style(self)
        s.theme_use("clam")
        s.configure("Dark.Treeview",
            background=CARD2, foreground=TEXT, fieldbackground=CARD2,
            rowheight=24, font=("Consolas", 9), borderwidth=0)
        s.configure("Dark.Treeview.Heading",
            background=CARD, foreground=MUTED,
            font=("Segoe UI", 9, "bold"), relief="flat")
        s.map("Dark.Treeview",
            background=[("selected", ACCENT2)],
            foreground=[("selected", TEXT)])

    def _fmt(self, b):
        if b >= 1 << 30: return f"{b/(1<<30):.1f} GB"
        if b >= 1 << 20: return f"{b/(1<<20):.0f} MB"
        return f"{b/(1<<10):.0f} KB"

    def _on_tree_select(self, event):
        """Freezes automatic rendering updates while the user evaluates a process row."""
        self.user_selecting = True

    def _on_screen_click(self, event):
        """Unfreezes the table if the user clicks anywhere outside the process table."""
        widget = event.widget
        if not isinstance(widget, ttk.Treeview) and widget != self.btn_kill:
            self.tree.selection_remove(self.tree.selection())
            self.user_selecting = False

    def _sort_column(self, col):
        self.sort_ascending[col] = not self.sort_ascending[col]
        items = [(self.tree.set(k, col), k) for k in self.tree.get_children("")]
        if col in ["CPU%", "RAM%"]:
            items.sort(key=lambda t: float(t[0].replace('%', '')), reverse=not self.sort_ascending[col])
        elif col == "PID":
            items.sort(key=lambda t: int(t[0]) if t[0].isdigit() else 0, reverse=not self.sort_ascending[col])
        else:
            items.sort(key=lambda t: t[0].lower(), reverse=not self.sort_ascending[col])
        for index, (val, k) in enumerate(items):
            self.tree.move(k, "", index)

    def _manual_scan(self):
        self.btn_scan.config(text="⏳  Scanning...", state="disabled")
        threading.Thread(target=self._collect, daemon=True).start()

    def _toggle_auto(self):
        self.auto_scan = not self.auto_scan
        if self.auto_scan:
            self.btn_auto.config(text="⏸  Pause Auto")
            self._refresh()
        else: 
            self.btn_auto.config(text="▶  Resume Auto")

    def _kill_selected(self):
        sel = self.tree.selection()
        if not sel:
            messagebox.showwarning("No Selection", "Please select a process from the table first.")
            return
        vals = self.tree.item(sel[0], "values")
        pid  = int(vals[0])
        name = vals[1]
        
        if name.lower() in CRITICAL_PROCESSES:
            messagebox.showerror("Action Denied", 
                                 f"'{name}' is a critical System Process.\nForce closing it will crash your operating system.")
            return

        if not messagebox.askyesno("Kill Process",
                                   f"Kill '{name}' (PID {pid})?\n\nThis will force-close the process."):
            return
        try:
            if platform.system() == "Windows":
                cmd = f"taskkill /F /PID {pid}"
                result = subprocess.run(cmd, shell=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
                if result.returncode == 0:
                    messagebox.showinfo("Done", f"'{name}' (PID {pid}) has been forcefully terminated.")
                else:
                    p = psutil.Process(pid)
                    p.kill()
                    messagebox.showinfo("Done", f"'{name}' (PID {pid}) has been killed via fallback.")
            else:
                p = psutil.Process(pid)
                p.kill()
                messagebox.showinfo("Done", f"'{name}' (PID {pid}) has been killed.")
            
            self.user_selecting = False  
            self._manual_scan() 
        except psutil.NoSuchProcess:
            messagebox.showerror("Error", "Process already ended.")
        except psutil.AccessDenied:
            messagebox.showerror("Access Denied", "Run your code/editor as Administrator to modify system operations.")
        except Exception as e:
            messagebox.showerror("Error", str(e))

    def _refresh(self):
        if not self.running or not self.auto_scan:
            return
        threading.Thread(target=self._collect, daemon=True).start()

    def _collect(self):
        cpu_pct     = min(psutil.cpu_percent(interval=1), 100.0)
        cpu_freq    = psutil.cpu_freq()
        cpu_cores   = psutil.cpu_count(logical=False)
        cpu_logical = psutil.cpu_count(logical=True)

        ram  = psutil.virtual_memory()
        swap = psutil.swap_memory()

        try:
            disk = psutil.disk_usage("C:\\")
        except Exception:
            disk = psutil.disk_usage("/")

        now      = time.time()
        disk_io  = psutil.disk_io_counters()
        read_ps  = write_ps = 0.0
        if self._last_disk_io and self._last_disk_time:
            dt = now - self._last_disk_time
            if dt > 0:
                read_ps  = (disk_io.read_bytes  - self._last_disk_io.read_bytes)  / dt
                write_ps = (disk_io.write_bytes - self._last_disk_io.write_bytes) / dt
        self._last_disk_io   = disk_io
        self._last_disk_time = now

        procs = []
        for p in psutil.process_iter(['pid', 'name', 'cpu_percent', 'memory_percent', 'status']):
            try:
                info = p.info
                if info.get('pid') == 0:          
                    continue
                info['cpu_percent'] = min(info.get('cpu_percent') or 0, 100.0)
                procs.append(info)
            except Exception:
                pass
        procs.sort(key=lambda x: x.get('cpu_percent') or 0, reverse=True)
        self.cached_procs = procs[:30] 

        total_faults = 0
        try:
            for p in psutil.process_iter(['num_page_faults']):
                try:
                    total_faults += p.info.get('num_page_faults') or 0
                except Exception:
                    pass
        except Exception:
            pass

        boot_ts  = psutil.boot_time()
        boot_dt  = datetime.datetime.fromtimestamp(boot_ts)
        uptime_s = time.time() - boot_ts
        h, m     = divmod(int(uptime_s) // 60, 60)

        self.after(0, lambda: self._update_ui(
            cpu_pct, cpu_freq, cpu_cores, cpu_logical,
            ram, swap, disk, read_ps, write_ps,
            total_faults, boot_dt, h, m))

    def _update_ui(self, cpu_pct, cpu_freq, cpu_cores, cpu_logical,
                   ram, swap, disk, read_ps, write_ps,
                   total_faults, boot_dt, h, m):

        self.lbl_time.config(
            text=f"Last updated: {datetime.datetime.now().strftime('%H:%M:%S')}")

        self._update_card(self.cpu_card,  cpu_pct)
        self._update_card(self.ram_card,  ram.percent)
        self._update_card(self.disk_card, disk.percent)

        freq_str = f"{cpu_freq.current:.0f} MHz" if cpu_freq else "N/A"
        self.stats_labels["cpu_cores"].config( text=f"{cpu_cores}P / {cpu_logical}L")
        self.stats_labels["cpu_freq"].config(  text=freq_str)
        self.stats_labels["ram_total"].config( text=self._fmt(ram.total))
        self.stats_labels["ram_avail"].config( text=self._fmt(ram.available))
        self.stats_labels["swap_used"].config( text=self._fmt(swap.used))
        self.stats_labels["disk_total"].config(text=self._fmt(disk.total))
        self.stats_labels["disk_free"].config( text=self._fmt(disk.free))
        self.stats_labels["disk_read"].config( text=f"{self._fmt(read_ps)}/s")
        self.stats_labels["disk_write"].config(text=f"{self._fmt(write_ps)}/s")
        self.stats_labels["boot_time"].config( text=boot_dt.strftime("%d %b %H:%M"))
        self.stats_labels["uptime"].config(    text=f"{h}h {m}m")
        self.stats_labels["page_faults"].config(text=f"{total_faults:,}")

        if not self.user_selecting:
            self._apply_filter()

        issues = []
        recs   = []
        if cpu_pct > 85:
            issues.append("🔴 CPU Overloaded")
            recs.append("• Close heavy apps (browser tabs, games, video editors)")
        if ram.percent > 85:
            issues.append("🔴 RAM Critical")
            recs.append("• Close unused programs  •  Consider adding more RAM")
        if disk.percent > 90:
            issues.append("🔴 Disk Almost Full")
            recs.append("• Delete temp files (run: cleanmgr)  •  Move files to external drive")
        if cpu_pct > 60 and cpu_pct <= 85:
            issues.append("🟡 CPU High")
            recs.append("• Check which process is using CPU in the table above")
        if ram.percent > 60 and ram.percent <= 85:
            issues.append("🟡 RAM High")
            recs.append("• Restart browser  •  Close background apps")

        if issues:
            self.banner.config(
                text="⚠  " + "   |   ".join(issues),
                fg=RED if any("🔴" in i for i in issues) else YELLOW)
        else:
            self.banner.config(text="✅  System looks healthy — no issues detected", fg=GREEN)

        if recs:
            self.lbl_rec.config(text="   ".join(recs), fg=YELLOW)
        else:
            self.lbl_rec.config(text="✅  No action needed. Your PC is running well!", fg=GREEN)

        self.btn_scan.config(text="🔍  Scan Now", state="normal")

        if self.auto_scan:
            self.after(3000, self._refresh)

    def _apply_filter(self):
        query = self.search_var.get().lower()
        
        for row in self.tree.get_children():
            self.tree.delete(row)
            
        count = 0
        for p in self.cached_procs:
            if count >= 15: 
                break
            name = p.get('name') or 'N/A'
            if query and query not in name.lower():
                continue
                
            cpu = p.get('cpu_percent') or 0
            mem = p.get('memory_percent') or 0
            tag = "red" if cpu > 30 else "normal"
            
            self.tree.insert("", "end", values=(
                p.get('pid', '?'),
                name[:30],
                f"{cpu:.1f}%",
                f"{mem:.1f}%",
                p.get('status', '?'),
            ), tags=(tag,))
            count += 1
            
        self.tree.tag_configure("red",    foreground=RED)
        self.tree.tag_configure("normal", foreground=TEXT)

    def _update_card(self, card, pct):
        color = get_status_color(pct)
        card["big"].config(text=f"{pct:.1f}%", fg=color)
        card["bar"].set(pct)
        card["status"].config(text=get_status_label(pct), fg=color)

    def on_close(self):
        self.running = False
        self.destroy()

if __name__ == "__main__":
    app = SlowPCDiagnoser()
    app.protocol("WM_DELETE_WINDOW", app.on_close)
    app.mainloop()

