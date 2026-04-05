import customtkinter as ctk
from google import genai
from tkcalendar import Calendar
from datetime import datetime
import json
import re
import os

# --- Storage Files ---
DATA_FILE = "moti_live_cal.json"
CONFIG_FILE = "config.json"

class GeminiCalendar(ctk.CTk):
    def __init__(self):
        super().__init__()

        self.title("Moti-Cal Live Edition")
        self.geometry("1100x800")
        ctk.set_appearance_mode("dark")
        
        self.config = self.load_config()
        self.data = self.load_data() 
        
        self.grid_columnconfigure(1, weight=1)
        self.grid_rowconfigure(0, weight=1)

        # --- Sidebar ---
        self.left_panel = ctk.CTkFrame(self, width=300)
        self.left_panel.grid(row=0, column=0, sticky="nsew", padx=10, pady=10)
        
        ctk.CTkLabel(self.left_panel, text="Moti-Cal", font=("Arial", 26, "bold")).pack(pady=20)

        self.cal = Calendar(self.left_panel, selectmode='day', font="Arial 10",
                           background="#1f1f1f", foreground="white", headersbackground="#3a7ebf")
        self.cal.pack(pady=10, padx=10, fill="x")
        self.cal.bind("<<CalendarSelected>>", lambda e: self.refresh_view())

        # --- LIVE STATUS BAR ---
        self.status_frame = ctk.CTkFrame(self.left_panel, fg_color="#2b2b2b", corner_radius=10)
        self.status_frame.pack(pady=20, padx=10, fill="x")
        
        ctk.CTkLabel(self.status_frame, text="NOW DOING:", font=("Arial", 12, "bold"), text_color="#3a7ebf").pack(pady=(5,0))
        self.now_label = ctk.CTkLabel(self.status_frame, text="Nothing Scheduled", font=("Arial", 16, "bold"), wraplength=250)
        self.now_label.pack(pady=10)

        self.settings_btn = ctk.CTkButton(self.left_panel, text="⚙ API Settings", command=self.open_settings, fg_color="transparent", border_width=1)
        self.settings_btn.pack(side="bottom", pady=20)

        # --- Main View ---
        self.main_view = ctk.CTkFrame(self, fg_color="transparent")
        self.main_view.grid(row=0, column=1, padx=20, pady=20, sticky="nsew")
        
        self.display_label = ctk.CTkLabel(self.main_view, text="Your Schedule", font=("Arial", 22, "bold"))
        self.display_label.pack(pady=10)

        self.task_display = ctk.CTkTextbox(self.main_view, font=("Inter", 16), width=600)
        self.task_display.pack(fill="both", expand=True, pady=10)

        self.input_entry = ctk.CTkEntry(self.main_view, placeholder_text="e.g. 'Make my bed every day at 9am'", height=50)
        self.input_entry.pack(fill="x", pady=10)
        self.input_entry.bind("<Return>", lambda e: self.ask_gemini())

        self.ask_btn = ctk.CTkButton(self.main_view, text="Ask Gemini to Schedule", height=45, command=self.ask_gemini)
        self.ask_btn.pack(fill="x")

        # Start the live clock
        self.refresh_view()
        self.update_live_status()

    def load_config(self):
        if os.path.exists(CONFIG_FILE):
            with open(CONFIG_FILE, "r") as f: return json.load(f)
        return {"api_key": ""}

    def load_data(self):
        if os.path.exists(DATA_FILE):
            with open(DATA_FILE, "r") as f: return json.load(f)
        return {"Daily": [], "Dated": {}}

    def save_data(self):
        with open(DATA_FILE, "w") as f: json.dump(self.data, f)

    def update_live_status(self):
        """Checks what should be happening right now."""
        now = datetime.now().strftime("%I:%M %p").strip("0") # Format: 9:00 AM
        current_hour = datetime.now().hour
        
        selected_date = self.cal.get_date()
        today_tasks = self.data["Daily"] + self.data["Dated"].get(selected_date, [])
        
        current_task = "Nothing Scheduled"
        
        for task in today_tasks:
            # Look for time patterns like 9:00 AM or 15:00
            time_match = re.search(r'(\d{1,2}:\d{2}\s?(?:AM|PM|am|pm)?)', task)
            if time_match:
                task_time_str = time_match.group(1).upper()
                # If the current hour matches the task hour roughly, highlight it
                if now.split(":")[0] == task_time_str.split(":")[0]:
                    current_task = task
                    break
        
        self.now_label.configure(text=current_task)
        # Check again in 10 seconds
        self.after(10000, self.update_live_status)

    def refresh_view(self):
        selected_date = self.cal.get_date()
        self.display_label.configure(text=f"Schedule for {selected_date}")
        self.task_display.configure(state="normal")
        self.task_display.delete("1.0", "end")
        
        if self.data["Daily"]:
            self.task_display.insert("end", "🕒 DAILY ROUTINE:\n", "header")
            for t in self.data["Daily"]: self.task_display.insert("end", f" • {t}\n")
            self.task_display.insert("end", "\n" + "-"*30 + "\n\n")

        dated_tasks = self.data["Dated"].get(selected_date, [])
        if dated_tasks:
            self.task_display.insert("end", f"📅 {selected_date} ONLY:\n")
            for t in dated_tasks: self.task_display.insert("end", f" • {t}\n")
        
        self.task_display.configure(state="disabled")

    def open_settings(self):
        key = ctk.CTkInputDialog(text="Paste API Key:", title="Settings").get_input()
        if key:
            self.config["api_key"] = key
            with open(CONFIG_FILE, "w") as f: json.dump(self.config, f)

    def ask_gemini(self):
        user_input = self.input_entry.get()
        api_key = self.config.get("api_key")
        date_str = self.cal.get_date()
        if not user_input or not api_key: return

        try:
            client = genai.Client(api_key=api_key)
            prompt = f"User: '{user_input}'. Is this DAILY or DATED? Format: TYPE: [DAILY/DATED] | TASK: [Description with HH:MM AM/PM]"
            
            response = client.models.generate_content(model="gemini-2.5-flash-lite", contents=prompt)
            res = response.text.strip()

            t_type = "DATED"
            t_text = user_input
            if "|" in res:
                parts = res.split("|")
                t_type = parts[0].replace("TYPE:", "").strip()
                t_text = parts[1].replace("TASK:", "").strip()

            if t_type == "DAILY":
                self.data["Daily"].append(t_text)
            else:
                if date_str not in self.data["Dated"]: self.data["Dated"][date_str] = []
                self.data["Dated"][date_str].append(t_text)

            self.save_data()
            self.refresh_view()
            self.input_entry.delete(0, 'end')
        except Exception as e:
            print(f"Error: {e}")

if __name__ == "__main__":
    app = GeminiCalendar()
    app.mainloop()