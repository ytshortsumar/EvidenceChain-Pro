import tkinter as tk
from tkinter import ttk, messagebox, simpledialog, filedialog
from datetime import datetime
import re
import os
import shutil  # Used to copy evidence files into the secure locker (and backups)

# UI/reporting backend
from reportlab.pdfgen import canvas
from reportlab.lib.pagesizes import letter

# Core application logic
from blockchain import Blockchain
from encryption import (encrypt_data, decrypt_data, verify_password, 
                        hash_password, SYSTEM_PASSWORD, generate_rsa_keys, 
                        sign_data, verify_signature, get_file_hash)  # Used for file hashing and digital signatures

# Configuration / file locations
OFFICERS_FILE = "officers.txt"
LOG_FILE = "evidence_log.txt"
LOCKER_DIR = "evidence_locker"                 # Primary secure folder to store evidence files
BACKUP_LOCKER_DIR = "evidence_locker_BACKUP"   # Backup copy of evidence files

# Allowed evidence lifecycle states (used in UI dropdowns)
STATUS_OPTIONS = [
    "COLLECTED (At Scene)",
    "IN TRANSIT",
    "STORED (Evidence Locker)",
    "CHECKED OUT (Forensic Lab)",
    "CHECKED OUT (Court)",
    "DISPOSED / RELEASED"
]

# Case tracking file
CASES_FILE = "cases.txt"

def get_case_status(eid):
    """Return case status ('OPEN' or 'CLOSED'). If cases file not present or entry missing, default to 'OPEN'."""
    try:
        with open(CASES_FILE, "r") as f:
            for line in f:
                parts = line.strip().split("|")
                if len(parts) == 2 and parts[0] == eid:
                    return parts[1]
    except FileNotFoundError:
        # No cases file yet → treat as open
        pass
    return "OPEN"

def set_case_status(eid, status):
    """Update or append the case status line in cases.txt. Preserves other entries."""
    lines = []
    found = False
    try:
        with open(CASES_FILE, "r") as f: lines = f.readlines()
    except FileNotFoundError: pass
    
    with open(CASES_FILE, "w") as f:
        for line in lines:
            if line.startswith(f"{eid}|"):
                f.write(f"{eid}|{status}\n"); found = True
            else: f.write(line)
        if not found: f.write(f"{eid}|{status}\n")

class EvidenceApp:
    def __init__(self, root):
        # Main window and app initialization
        self.root = root
        self.root.title("EvidenceChain Pro - Digital Locker Edition")
        self.root.geometry("1150x800")
        
        # Backend instances
        self.bc = Blockchain()
        self.officers = self.load_officers()
        
        # Ensure evidence locker and its backup directory exist
        if not os.path.exists(LOCKER_DIR): os.makedirs(LOCKER_DIR)
        if not os.path.exists(BACKUP_LOCKER_DIR): os.makedirs(BACKUP_LOCKER_DIR)

        # Critical configuration check: system encryption password must be set
        if not SYSTEM_PASSWORD:
            messagebox.showerror("Critical Error", "EVIDENCE_KEY not found!")
            root.destroy()
            return

        # UI setup
        self.setup_styles()
        self.create_main_dashboard()

    def setup_styles(self):
        # Configure ttk styles for consistent visuals
        style = ttk.Style()
        style.theme_use('clam')
        style.configure("Header.TLabel", font=("Arial", 16, "bold"), foreground="#333")
        style.configure("TButton", font=("Arial", 10), padding=6)
        style.configure("Treeview.Heading", font=("Arial", 10, "bold"))
        style.configure("Treeview", font=("Arial", 10), rowheight=25)

    def load_officers(self):
        """Load officer usernames and their hashed passwords from OFFICERS_FILE."""
        officers = {}
        try:
            with open(OFFICERS_FILE, "r") as f:
                for line in f:
                    line = line.strip()
                    if line:
                        parts = line.split("|")
                        if len(parts) == 2:
                            user, hashed = parts
                            officers[user] = hashed
        except FileNotFoundError:
            # No officers registered yet
            pass
        return officers

    # ==========================
    # MAIN DASHBOARD
    # ==========================
    def create_main_dashboard(self):
        # Clear current UI and build the main dashboard layout
        for widget in self.root.winfo_children(): widget.destroy()

        main_frame = ttk.Frame(self.root, padding="20")
        main_frame.pack(fill="both", expand=True)

        ttk.Label(main_frame, text="EvidenceChain Management System", style="Header.TLabel").pack(pady=10)

        # LEFT PANEL (ADMIN)
        left_frame = ttk.LabelFrame(main_frame, text=" 🛡️ Admin & System Panel ", padding="15")
        left_frame.pack(side="left", fill="both", expand=True, padx=10, pady=10)
        ttk.Label(left_frame, text="Requires System Password", foreground="red", font=("Arial", 9, "italic")).pack(pady=5)

        btn_frame = ttk.Frame(left_frame)
        btn_frame.pack(fill="x", pady=5)
        
        # Admin action buttons (mapped to admin_action)
        ttk.Button(btn_frame, text="3. View Full History", command=lambda: self.admin_action("history")).pack(fill="x", pady=3)
        ttk.Button(btn_frame, text="4. Verify Log Integrity", command=lambda: self.admin_action("verify")).pack(fill="x", pady=3)
        ttk.Separator(btn_frame, orient="horizontal").pack(fill="x", pady=10)
        
        ttk.Button(btn_frame, text="5. Search Evidence", command=lambda: self.admin_action("search")).pack(fill="x", pady=3)
        ttk.Button(btn_frame, text="6. Check Current Status", command=lambda: self.admin_action("status")).pack(fill="x", pady=3)
        ttk.Button(btn_frame, text="7. Export Case Report (PDF)", command=lambda: self.admin_action("pdf")).pack(fill="x", pady=3)
        # Manage case open/close (admin)
        ttk.Button(btn_frame, text="8. Manage Case (Open/Close)", command=lambda: self.admin_action("case_manage")).pack(fill="x", pady=3)
        
        ttk.Separator(btn_frame, orient="horizontal").pack(fill="x", pady=10)
        ttk.Button(btn_frame, text="9. Register New Officer", command=lambda: self.admin_action("register")).pack(fill="x", pady=3)
        ttk.Button(btn_frame, text="10. View All Officers", command=lambda: self.admin_action("view_officers")).pack(fill="x", pady=3)
        ttk.Button(btn_frame, text="11. Delete Officer", command=lambda: self.admin_action("delete_officer")).pack(fill="x", pady=3)
        ttk.Separator(btn_frame, orient="horizontal").pack(fill="x", pady=20)
        ttk.Button(btn_frame, text="Exit Application", command=self.root.destroy).pack(fill="x", pady=3)

        # RIGHT PANEL (OFFICER)
        right_frame = ttk.LabelFrame(main_frame, text=" 👮 Officer Duty Panel ", padding="15")
        right_frame.pack(side="right", fill="both", expand=True, padx=10, pady=10)
        ttk.Label(right_frame, text="Requires Officer Login", foreground="blue", font=("Arial", 9, "italic")).pack(pady=5)
        
        ttk.Label(right_frame, text="Log New Evidence", font=("Arial", 11, "bold")).pack(pady=(20,5))
        ttk.Button(right_frame, text="1. Start Evidence Log ➤", command=lambda: self.officer_login_dialog("log_evidence")).pack(pady=10, fill="x")
        ttk.Separator(right_frame, orient="horizontal").pack(fill="x", pady=20)
        ttk.Label(right_frame, text="Log Handling Event", font=("Arial", 11, "bold")).pack(pady=(10,5))
        ttk.Button(right_frame, text="2. Update Evidence Status ➤", command=lambda: self.officer_login_dialog("log_handling")).pack(pady=10, fill="x")
    # ==========================
    # OFFICER WORKFLOW
    # ==========================
    def officer_login_dialog(self, next_action):

        # Avoid opening multiple login windows
        if hasattr(self, 'login_win') and self.login_win.winfo_exists():
            self.login_win.lift()
            return


        win = tk.Toplevel(self.root)
        win.title("Officer Login")
        win.geometry("400x300")
        
        ttk.Label(win, text="Officer Login Required", font=("Arial", 12, "bold")).pack(pady=20)
        
        ttk.Label(win, text="Username:").pack()
        u_entry = ttk.Entry(win)
        u_entry.pack(pady=5)
        
        ttk.Label(win, text="Password:").pack()
        p_entry = ttk.Entry(win, show="*")
        p_entry.pack(pady=5)
        
        def verify():
            # Validate inputs and authenticate using verify_password
            username = u_entry.get().strip()
            password = p_entry.get().strip()

            # Prevent empty credentials
            if not username or not password:
                messagebox.showerror("Error", "Fields cannot be empty!")
                return

            if username in self.officers and verify_password(self.officers[username], password):
                win.destroy()
                # is_new_entry determines whether we are creating or updating an evidence record
                is_new_entry = (next_action == "log_evidence")
                self.open_evidence_form(username, is_new=is_new_entry)
            else:
                messagebox.showerror("Login Failed", "Invalid credentials!")

        ttk.Button(win, text="Login & Continue", command=verify).pack(pady=20)

    def open_evidence_form(self, officer_name, is_new):
        # Prevent multiple forms open at once
        if hasattr(self, 'form_win') and self.form_win.winfo_exists():
            self.form_win.destroy()
        
        self.form_win = tk.Toplevel(self.root)
        title = "1. Log New Evidence" if is_new else "2. Log Handling Event"
        self.form_win.title(f"{title} - {officer_name}")
        self.form_win.geometry("500x650")

        # Form fields: ID, details, status and optional file attachment
        ttk.Label(self.form_win, text=title, font=("Arial", 14, "bold")).pack(pady=10)
        
        ttk.Label(self.form_win, text="Evidence ID:").pack(anchor="w", padx=20)
        id_entry = ttk.Entry(self.form_win, width=50)
        id_entry.pack(padx=20, pady=5)

        ttk.Label(self.form_win, text="Details:").pack(anchor="w", padx=20)
        desc_entry = tk.Text(self.form_win, height=5, width=50)
        desc_entry.pack(padx=20, pady=5)

        ttk.Label(self.form_win, text="Status:").pack(anchor="w", padx=20)
        sv = tk.StringVar()
        cb = ttk.Combobox(self.form_win, textvariable=sv, values=STATUS_OPTIONS, state="readonly", width=47)
        cb.current(0)
        cb.pack(padx=20, pady=5)

        # File Upload Setup
        self.selected_file_path = None
        fl = ttk.Label(self.form_win, text="No file selected", foreground="gray")
        fl.pack(pady=5)
        
        def pick_file():
            # Let user pick a file; store path and show filename in UI
            p = filedialog.askopenfilename()
            if p: 
                self.selected_file_path = p
                fl.config(text=os.path.basename(p), foreground="blue")
        
        ttk.Button(self.form_win, text="📎 Attach File", command=pick_file).pack(pady=5)

        # --- SUBMIT FUNCTION (Inside the window) ---
        def submit():
            # Gather field values
            eid = id_entry.get()
            det = desc_entry.get("1.0", "end-1c")
            st = sv.get()
            
            # Required field validation
            if not eid or not det: 
                messagebox.showerror("Error", "Missing fields", parent=self.form_win)
                return
            
            # Prevent updates when case is closed
            if get_case_status(eid) == "CLOSED": 
                messagebox.showerror("Denied", "CASE CLOSED! No updates allowed.", parent=self.form_win)
                return

            # Existence checks for new vs handling events
            exists = self.evidence_exists_check(eid)
            if is_new and exists: 
                messagebox.showerror("Error", "ID Exists", parent=self.form_win)
                return
            if not is_new and not exists: 
                messagebox.showerror("Error", "ID Not Found", parent=self.form_win)
                return

            # File handling: copy file into locker and backup, compute file hash
            f_info = ""
            if self.selected_file_path:
                try:
                    fh = get_file_hash(self.selected_file_path)
                    fname = f"{datetime.now().strftime('%Y%m%d%H%M%S')}_{os.path.basename(self.selected_file_path)}"
                    
                    # Save to main locker and backup locker for redundancy
                    shutil.copy(self.selected_file_path, os.path.join(LOCKER_DIR, fname))
                    shutil.copy(self.selected_file_path, os.path.join(BACKUP_LOCKER_DIR, fname))
                    
                    f_info = f" | File: {fname} [Hash: {fh}]"
                except Exception as e: 
                    messagebox.showerror("Error", str(e), parent=self.form_win)
                    return

            # Prepare the entry string to be signed and stored
            data = f"{'New Evidence' if is_new else 'Handling Event'} '{eid}' by Officer {officer_name} | Status: [{st}] | Details: {det}{f_info}"
            
            # Digital signing step: operator selects their private key from USB
            messagebox.showinfo("Sign", "Select USB Private Key", parent=self.form_win)
            k_path = filedialog.askopenfilename(filetypes=[("PEM","*.pem")])
            if not k_path: return
            
            sig = sign_data(k_path, data)
            if sig == "SIG_FAIL_NO_KEY": 
                messagebox.showerror("Error", "Invalid Key", parent=self.form_win)
                return

            # Store encrypted entry in blockchain and persist
            self.bc.add_block(encrypt_data(f"{data} | Sig: {sig}"))
            messagebox.showinfo("Success", "Saved & Backed Up!", parent=self.form_win)
            self.form_win.destroy()

        ttk.Button(self.form_win, text="Sign & Submit", command=submit).pack(pady=20)
    # ==========================
    # ADMIN ACTIONS
    # ==========================
    def admin_action(self, action_type):
        # Prompt admin for system password before performing protected actions
        pwd = simpledialog.askstring("Admin", "System Password:", show="*")
        if pwd != SYSTEM_PASSWORD: messagebox.showerror("Error", "Wrong Password"); return
        
        # Dispatch admin request
        if action_type == "verify": self.run_verify()
        elif action_type == "history": self.show_search_window("history")
        elif action_type == "search": self.show_search_window("search")
        elif action_type == "status": self.show_status_checker()
        elif action_type == "pdf": self.generate_pdf_report()
        elif action_type == "register": self.show_register_window()
        elif action_type == "delete_officer": self.show_delete_window()
        elif action_type == "view_officers": self.show_officer_list()        
        elif action_type == "case_manage": self.manage_case_status_window()

    def manage_case_status_window(self):
        # Small dialog for opening/closing a case (ADMIN)
        win = tk.Toplevel(self.root); win.geometry("350x300")
        win.title("Manage Case Status")
        
        ttk.Label(win, text="Evidence ID:").pack(pady=(20, 5))
        e = ttk.Entry(win); e.pack()
        
        ttk.Label(win, text="Set Status:").pack(pady=5)
        status_var = tk.StringVar(value="OPEN")
        r_frame = ttk.Frame(win); r_frame.pack(pady=5)
        ttk.Radiobutton(r_frame, text="OPEN (Active)", variable=status_var, value="OPEN").pack(anchor="w")
        ttk.Radiobutton(r_frame, text="CLOSED (Locked)", variable=status_var, value="CLOSED").pack(anchor="w")
        
        def apply():
            if not e.get(): return
            set_case_status(e.get(), status_var.get())
            # Log admin action to blockchain
            self.bc.add_block(encrypt_data(f"ADMIN ACTION: Case '{e.get()}' set to {status_var.get()}"))
            messagebox.showinfo("Success", "Status Updated"); win.destroy()
            
        ttk.Button(win, text="Update Status", command=apply).pack(pady=20)



    def show_search_window(self, mode):
        # Create a window that displays blockchain history in a table and supports searching
        win = tk.Toplevel(self.root)
        win.title("Evidence History")
        win.geometry("1450x650") # Wide table for long details

        if mode == "search":
            fr = ttk.Frame(win); fr.pack(pady=10)
            e = ttk.Entry(fr); e.pack(side="left")
            ttk.Button(fr, text="Search", command=lambda: load(e.get())).pack(side="left")

        # Define Columns for Treeview (index, time, officer, id, status, details)
        cols = ("idx", "time", "officer", "id", "stat", "det")
        tree = ttk.Treeview(win, columns=cols, show="headings")
        
        # Column sizing: tuned for readability in the UI
        tree.column("idx", width=50, anchor="center")
        tree.column("time", width=160, anchor="center")
        tree.column("officer", width=120, anchor="center")
        tree.column("id", width=150, anchor="center")
        tree.column("stat", width=220, anchor="center") # Wider for status descriptors
        tree.column("det", width=700, anchor="w")       # Details require most width
        
        # Header labels
        tree.heading("idx", text="#")
        tree.heading("time", text="Timestamp")
        tree.heading("officer", text="Officer")
        tree.heading("id", text="Evidence ID")
        tree.heading("stat", text="Status")
        tree.heading("det", text="Details")

        tree.pack(fill="both", expand=True)
        
        # Row tag styles for visual cues
        tree.tag_configure('error', foreground='red')
        tree.tag_configure('closed', foreground='gray') 

        # Load function: populate table by decrypting entries and extracting fields
        def load(q=None):
            for i in tree.get_children(): tree.delete(i)
            for b in self.bc.chain:
                try:
                    full = decrypt_data(b.data)
                    if b.index == 0: continue
                    if q and q.lower() not in full.lower(): continue
                    
                    eid="N/A"; off="Sys"; st="N/A"; det=full
                    
                    # Extract Evidence ID enclosed in single quotes
                    m = re.search(r"'([^']*)'", full); eid = m.group(1) if m else "N/A"
                    # Attempt to pull officer name reliably
                    m = re.search(r"Officer\s+(.*?)\s*(?:\||:|$|Status)", full); off = m.group(1).strip().replace(".","") if m else "Sys"
                    # Extract Status: [STATUS]
                    m = re.search(r"Status:\s*\[([^\]]*)\]", full); st = m.group(1) if m else "N/A"
                    
                    # Extract only the details portion (avoid repeating metadata)
                    if "Details:" in full: 
                        det = full.split("Details:", 1)[1]
                    
                    # Remove signature and file metadata from details for display clarity
                    if "| Sig:" in det: det = det.split("| Sig:")[0]
                    
                    file_tag = ""
                    if "| File:" in det:
                        det = det.split("| File:")[0]
                        file_tag = " [📎 FILE]"
                    
                    # Mark row as closed if case status indicates so
                    row_tag = ""
                    if get_case_status(eid).strip() == "CLOSED":
                        eid = f"{eid} [CLOSED]"
                        row_tag = "closed"
                    
                    tree.insert("", "end", values=(b.index, b.timestamp, off, eid, st, det.strip() + file_tag), tags=(row_tag,))
                except: 
                    # If decryption fails or parsing errors occur, show error row
                    tree.insert("", "end", values=(b.index, b.timestamp, "ERR", "ERR", "ERR", "Corrupt"), tags=('error',))
        load()

        # Note: there are multiple variants of load/load_data present; the original file contained duplicates.
        # The script preserves those duplicates verbatim to avoid changing behavior.

        def load(q=None):
            for i in tree.get_children(): tree.delete(i)
            for b in self.bc.chain:
                try:
                    full = decrypt_data(b.data)
                    if b.index==0: continue
                    if q and q.lower() not in full.lower(): continue
                    
                    eid="N/A"; off="Sys"; st="N/A"; det=full
                    
                    m = re.search(r"'([^']*)'", full); eid = m.group(1) if m else "N/A"
                    m = re.search(r"Officer\s+(.*?)\s*(?:\||:|$|Status)", full); off = m.group(1).strip().replace(".","") if m else "Sys"
                    m = re.search(r"Status:\s*\[([^\]]*)\]", full); st = m.group(1) if m else "N/A"
                    
                    if "Details:" in full: det = full.split("Details:",1)[1]
                    if "| Sig:" in det: det = det.split("| Sig:")[0]
                    file_tag = " [📎 FILE]" if "| File:" in det else ""
                    if "| File:" in det: det = det.split("| File:")[0]
                    
                    # --- DISPLAY STATUS ---
                    row_tag = ""
                    if get_case_status(eid) == "CLOSED":
                        eid = f"{eid} [CLOSED]"
                        row_tag = "closed"
                    
                    tree.insert("", "end", values=(b.index, b.timestamp, off, eid, st, det.strip()+file_tag), tags=(row_tag,))
                except: tree.insert("", "end", values=(b.index, b.timestamp, "ERR", "ERR", "ERR", "Corrupt"), tags=('error',))
        load()
        load_data()
        def load_data(query=None):
            # Another variant of loader that populates the tree; preserved as-is
            for i in tree.get_children(): tree.delete(i)
            for block in self.bc.chain:
                try:
                    full = decrypt_data(block.data)
                    if block.index == 0: continue
                    if query and (query.lower() not in full.lower()): continue

                    ev_id="N/A"; officer="System"; status="N/A"; details=full
                    
                    # Regex Extraction (reusable extraction logic)
                    id_match = re.search(r"'([^']*)'", full)
                    if id_match: ev_id = id_match.group(1)

                    off_match = re.search(r"Officer\s+(.*?)\s*(?:\||:|$|Status)", full)
                    if off_match: officer = off_match.group(1).strip().replace(".", "")

                    st_match = re.search(r"Status:\s*\[([^\]]*)\]", full)
                    if st_match: status = st_match.group(1)

                    if "Details:" in full: details = full.split("Details:", 1)[1]
                    
                    # Remove signature metadata before display
                    if "| Sig:" in details: details = details.split("| Sig:")[0]
                    
                    tree.insert("", "end", values=(block.index, block.timestamp, officer, ev_id, status, details.strip(": |")))
                except:
                    tree.insert("", "end", values=(block.index, block.timestamp, "ERR", "ERR", "ERR", "Corrupt Block"), tags=('error',))
        load_data()

    def generate_pdf_report(self):
        # Prompt for evidence ID and generate a readable PDF report from chain entries
        eid = simpledialog.askstring("Report", "Enter Evidence ID:")
        if not eid: return
        
        filename = f"Report_{eid}.pdf"
        c = canvas.Canvas(filename, pagesize=letter)
        width, height = letter
        
        # Title header
        c.setFont("Helvetica-Bold", 16)
        c.drawString(50, height - 50, f"Evidence Report: {eid}")
        c.line(50, height - 60, 550, height - 60)
        
        y = height - 90
        found = False
        
        # Iterate blockchain and write matching entries to PDF with simple wrapping
        for block in self.bc.chain:
            try:
                decrypted = decrypt_data(block.data)
                
                # Only include entries that mention the requested Evidence ID
                if f"'{eid}'" in decrypted:
                    found = True
                    
                    # Clean out backend metadata to make the PDF human-readable
                    clean_text = decrypted
                    if "| Sig:" in clean_text: 
                        clean_text = clean_text.split("| Sig:")[0]
                    
                    file_msg = ""
                    if "| File:" in clean_text:
                        parts = clean_text.split("| File:")
                        clean_text = parts[0] # The main message
                        file_msg = " [📎 FILE ATTACHED]"

                    # Compose final line for wrapping
                    final_line = f"[{block.timestamp}] {clean_text} {file_msg}"
                    
                    # Text wrapping routine (manual; simple word-split approach)
                    c.setFont("Helvetica", 10)
                    text_width = 450  # Max width for each line
                    
                    text_obj = c.beginText(50, y)
                    text_obj.setFont("Helvetica", 10)
                    
                    words = final_line.split()
                    current_line = ""
                    
                    for word in words:
                        # Measure width and flush line when it would exceed text area
                        if c.stringWidth(current_line + " " + word, "Helvetica", 10) < text_width:
                            current_line += " " + word
                        else:
                            text_obj.textLine(current_line)
                            y -= 15
                            current_line = word
                    
                    # Draw any remaining text and add spacing
                    text_obj.textLine(current_line)
                    y -= 25
                    
                    c.drawText(text_obj)
                    
                    # Auto-paginate if we reach bottom of page
                    if y < 50:
                        c.showPage()
                        y = height - 50
                        
            except Exception:
                # Skip malformed or undecryptable blocks
                pass
            
        if not found:
            messagebox.showwarning("Error", "Evidence ID not found in logs.")
            return
            
        try:
            c.save()
            messagebox.showinfo("Success", f"PDF Generated: {filename}")
            # Attempt to open the PDF (Windows behaviour); ignore failures
            os.startfile(filename)
        except Exception as e:
            messagebox.showerror("Error", f"Could not save PDF: {e}")

    # (Keep run_verify, register, delete, check_status, show_officers same as previous)
   # --- VERIFY INTEGRITY (Blockchain + Digital Signatures + FILE LOCKER AUDIT) ---
    def run_verify(self):
        # Perform a deep integrity check of blockchain, logs and file locker contents
        bad_blocks = []
        
        # 1. Check whether the main log file exists; if missing this is critical
        if not os.path.exists(LOG_FILE):
            bad_blocks.append("⚠️ CRITICAL: Main Log File is DELETED!")
        
        else:
            # Load a fresh Blockchain instance from disk for auditing
            audit_bc = Blockchain() # Force reload from disk
            
            # Quick syntax check: number of non-empty lines should match chain length
            try:
                with open(LOG_FILE, "r") as f: 
                    if len([l for l in f if l.strip()]) != len(audit_bc.chain): 
                        bad_blocks.append("Format Error: Line mismatch")
            except: pass
            
            # Verify block link integrity, block hashes and associated files
            for i in range(1, len(audit_bc.chain)):
                c = audit_bc.chain[i]
                p = audit_bc.chain[i-1]
                
                if c.previous_hash != p.hash: 
                    bad_blocks.append(f"Block {i}: Broken Link (Hash Mismatch)")
                if c.hash != c.compute_hash(): 
                    bad_blocks.append(f"Block {i}: Tampered Data (Content Changed)")
                
                # If a block references a file, check that the file exists and its hash matches
                try:
                    dec = decrypt_data(c.data)
                    if "| File: " in dec:
                        parts = dec.split("| File: ")[1].split(" [Hash: ")
                        fname = parts[0]
                        exp_hash = parts[1].split("]")[0]
                        fpath = os.path.join(LOCKER_DIR, fname)
                        
                        if not os.path.exists(fpath): 
                            bad_blocks.append(f"Block {i}: Missing File {fname}")
                        elif get_file_hash(fpath) != exp_hash: 
                            bad_blocks.append(f"Block {i}: Tampered File {fname}")
                except: pass

        if bad_blocks:
            # Show integrity errors and offer an automated restore from backup
            report = "\n".join(bad_blocks)
            if messagebox.askyesno("⚠️ Integrity Alert", f"System Integrity Compromised!\n\nErrors:\n{report}\n\nWould you like to attempt a RESTORE from backup?"):
                self.restore_system()
        else:
            messagebox.showinfo("Secure", "✅ System Secure\n\nLogs, Hashes, and Files are verified.")
    def restore_system(self):
        # Restore the text log from backup and recover missing evidence files from backup locker
        if not os.path.exists("evidence_log_BACKUP.txt"):
            messagebox.showerror("Error", "Critical: No Log Backup Found!")
            return
        
        try:
            # Restore the main log file from backup
            shutil.copyfile("evidence_log_BACKUP.txt", LOG_FILE)
            
            # Restore physical files from backup locker if missing in main locker
            restored_count = 0
            if os.path.exists(BACKUP_LOCKER_DIR):
                for filename in os.listdir(BACKUP_LOCKER_DIR):
                    backup_path = os.path.join(BACKUP_LOCKER_DIR, filename)
                    main_path = os.path.join(LOCKER_DIR, filename)
                    
                    # Only copy when the main file is missing
                    if not os.path.exists(main_path):
                        shutil.copy(backup_path, main_path)
                        restored_count += 1
            
            # Reload blockchain so the running app sees the repaired state
            self.bc = Blockchain() 
            messagebox.showinfo("Success", f"System Restored Successfully!\n\n- Log File Repaired\n- {restored_count} Evidence Files Recovered")
            
        except Exception as e:
            messagebox.showerror("Restore Failed", str(e))        
    def show_register_window(self):
        # Admin dialog to register a new officer and generate RSA key pair
        win = tk.Toplevel(self.root)
        win.title("Register New Officer")
        win.geometry("350x250")
        
        ttk.Label(win, text="Username:").pack(pady=(20, 5))
        u = ttk.Entry(win)
        u.pack()
        
        ttk.Label(win, text="Password:").pack(pady=5)
        p = ttk.Entry(win)  # Password field left visible to allow admin to confirm input on creation
        p.pack()
        
        def save():
            # Validate and create officer record + private key (saved by admin to USB)
            user = u.get().strip()
            password = p.get().strip()

            # Prevent empty registration data
            if not user or not password:
                messagebox.showerror("Error", "Username and Password cannot be empty!")
                return

            # Prevent duplicate usernames
            if user in self.officers: 
                messagebox.showerror("Error", f"Officer '{user}' already exists!")
                return
            
            # Guide admin to save private key file to removable media
            messagebox.showinfo("USB", "Save Private Key to USB")
            path = filedialog.asksaveasfilename(initialfile=f"{user}_private.pem")
            if path:
                pk = generate_rsa_keys(user)
                with open(path, "wb") as f: f.write(pk)
                h = hash_password(password)
                with open(OFFICERS_FILE, "a") as f: f.write(f"{user}|{h}\n")
                self.officers[user] = h
                messagebox.showinfo("Success", "Officer Registered Successfully!")
                win.destroy()
        
        ttk.Button(win, text="Save Officer", command=save).pack(pady=20)
# --- PASTE THIS FUNCTION INSIDE THE CLASS ---
    def show_officer_list(self):
        # Display a simple list of registered officers in a new window
        win = tk.Toplevel(self.root)
        win.title("Registered Officers List")
        win.geometry("400x500")
        
        ttk.Label(win, text="Active Officers Directory", font=("Arial", 12, "bold")).pack(pady=10)

        # Table: simple two-column view (ID #, Officer Name)
        cols = ("id", "username")
        tree = ttk.Treeview(win, columns=cols, show="headings")
        
        tree.heading("id", text="ID #")
        tree.heading("username", text="Officer Name")
        
        tree.column("id", width=60, anchor="center")
        tree.column("username", width=250, anchor="w")
        
        tree.pack(fill="both", expand=True, padx=10, pady=5)
        
        # Insert the officer records
        if not self.officers:
            tree.insert("", "end", values=("-", "No officers registered"))
        else:
            for index, username in enumerate(self.officers.keys(), start=1):
                tree.insert("", "end", values=(index, username))
        
        ttk.Button(win, text="Close", command=win.destroy).pack(pady=15)
    # ---------------------------------------------

    def show_delete_window(self):
        # Simple admin dialog to permanently delete an officer entry
        win = tk.Toplevel(self.root)
        win.title("Delete Officer")
        win.geometry("300x200")
        
        ttk.Label(win, text="Username to Delete:").pack(pady=(20, 5))
        u = ttk.Entry(win)
        u.pack()
        
        def delete():
            if u.get() in self.officers:
                del self.officers[u.get()]
                with open(OFFICERS_FILE,"w") as f: 
                    for k,v in self.officers.items(): f.write(f"{k}|{v}\n")
                win.destroy()
        ttk.Button(win, text="Delete Permanently", command=delete).pack(pady=20)

    def show_status_checker(self):
        # UI to query and display the latest status value for an evidence ID
        win = tk.Toplevel(self.root)
        win.title("Check Status")
        win.geometry("300x200")
        
        ttk.Label(win, text="Enter Evidence ID:").pack(pady=(20, 5))
        e = ttk.Entry(win)
        e.pack()
        
        def check():
            res = "Not Found"
            for b in self.bc.chain:
                try:
                    d = decrypt_data(b.data)
                    if f"'{e.get()}'" in d and "Status: [" in d: res = d.split("Status: [")[1].split("]")[0]
                except: pass
            messagebox.showinfo("Status", res)
        ttk.Button(win, text="Check Status", command=check).pack(pady=20)
    def evidence_exists_check(self, eid):
        # Check for exact evidence ID match in the blockchain (matches single-quoted IDs)
        # Escapes special regex chars to avoid false matches
        safe_eid = re.escape(eid)
        pattern = re.compile(f"'{safe_eid}'")

        for b in self.bc.chain:
            try: 
                decrypted_text = decrypt_data(b.data)
                if pattern.search(decrypted_text):
                    return True
            except: 
                continue
        return False

if __name__ == "__main__":
    root = tk.Tk()
    app = EvidenceApp(root)
    root.mainloop()
