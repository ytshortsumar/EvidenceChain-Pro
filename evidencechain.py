from blockchain import Blockchain
from encryption import encrypt_data, decrypt_data, verify_password, hash_password, SYSTEM_PASSWORD

OFFICERS_FILE = "officers.txt"

# Standard list of allowed evidence status values
STATUS_OPTIONS = [
    "COLLECTED (At Scene)",
    "IN TRANSIT",
    "STORED (Evidence Locker)",
    "CHECKED OUT (Forensic Lab)",
    "CHECKED OUT (Court)",
    "DISPOSED / RELEASED"
]


def load_officers():
    # Load officer usernames and hashed passwords from file
    officers = {}
    try:
        with open(OFFICERS_FILE, "r") as f:
            for line in f:
                line = line.strip()
                if line:
                    parts = line.split("|")
                    if len(parts) == 2:
                        username, hashed = parts
                        officers[username] = hashed
    except FileNotFoundError:
        print("⚠️ Officers file not found. No one can log in yet.")
    return officers


def officer_login(officers):
    # Authenticate officer using stored credentials
    username = input("Officer username: ")
    password = input("Officer password: ")
    if username in officers and verify_password(officers[username], password):
        print(f"✅ Welcome Officer {username}!")
        return username
    else:
        print("❌ Invalid username or password!")
        return None


def register_officer(officers):
    # Admin-only function to register a new officer
    print("\n--- Register New Officer ---")
    username = input("Enter new username: ")

    if username in officers:
        print(f"❌ Error: Officer '{username}' already exists!")
        return

    password = input("Enter new password: ")
    hashed_pw = hash_password(password)

    try:
        with open(OFFICERS_FILE, "a") as f:
            f.write(f"{username}|{hashed_pw}\n")
        officers[username] = hashed_pw
        print(f"✅ Officer '{username}' registered successfully!")
    except Exception as e:
        print(f"❌ Error saving officer: {e}") 


def view_officers(officers):
    # Display all registered officers
    print("\n--- Registered Officers ---")
    if not officers:
        print("No officers found.")
    else:
        for username in officers:
            print(f"👮 Officer: {username}")
    print("---------------------------")


def delete_officer(officers):
    # Admin-only function to delete an officer account
    print("\n--- Delete Officer ---")
    username = input("Enter username to DELETE: ")

    if username not in officers:
        print(f"❌ Error: Officer '{username}' does not exist.")
        return

    confirm = input(f"⚠️ Are you sure you want to delete '{username}'? (yes/no): ")
    if confirm.lower() != "yes":
        print("Deletion cancelled.")
        return

    del officers[username]

    try:
        with open(OFFICERS_FILE, "w") as f:
            for user, hashed_pw in officers.items():
                f.write(f"{user}|{hashed_pw}\n")
        print(f"✅ Officer '{username}' deleted successfully.")
    except Exception as e:
        print(f"❌ Error updating file: {e}")


def get_status_choice():
    # Allow user to select a status from predefined list
    print("\n--- Select Current Status ---")
    for i, status in enumerate(STATUS_OPTIONS, 1):
        print(f"{i}. {status}")

    while True:
        try:
            choice = int(input("Enter status number: "))
            if 1 <= choice <= len(STATUS_OPTIONS):
                return STATUS_OPTIONS[choice - 1]
            print("❌ Invalid number. Try again.")
        except ValueError:
            print("❌ Please enter a number.")


def search_evidence(bc):
    # Search blockchain entries for a keyword or evidence ID
    print("\n--- 🔍 Search Evidence History ---")
    query = input("Enter Evidence ID or keyword to search: ")
    print(f"\nSearching for '{query}'...")

    found_count = 0
    for block in bc.chain:
        try:
            decrypted_data = decrypt_data(block.data)
            if query.lower() in decrypted_data.lower():
                print(f"✅ Found in Block {block.index} | Time: {block.timestamp}")
                print(f"   Details: {decrypted_data}")
                print("-" * 40)
                found_count += 1
        except Exception:
            continue

    if found_count == 0:
        print(f"❌ No records found containing '{query}'.")
    else:
        print(f"📈 Total found: {found_count} entries.")


def check_current_status(bc):
    # Find the most recent status update for a specific evidence item
    print("\n--- 📍 Check Current Status ---")
    evidence_id = input("Enter Evidence ID to locate: ")

    last_known_entry = None
    last_known_time = None

    # Traverse blockchain to find latest matching entry
    for block in bc.chain:
        try:
            decrypted = decrypt_data(block.data)
            if f"'{evidence_id}'" in decrypted:
                last_known_entry = decrypted
                last_known_time = block.timestamp
        except:
            continue

    if last_known_entry:
        print(f"\n🔎 STATUS REPORT FOR: {evidence_id}")
        print(f"🕒 Last Updated: {last_known_time}")
        print(f"📝 Latest Log: {last_known_entry}")
    else:
        print(f"❌ Evidence '{evidence_id}' not found in the chain.")


def evidence_exists(bc, evidence_name):
    # Check whether evidence already exists in blockchain
    for block in bc.chain:
        try:
            decrypted = decrypt_data(block.data)
            if f"'{evidence_name}'" in decrypted:
                return True
        except:
            continue
    return False


def main():
    bc = Blockchain()
    officers = load_officers()

    print("====== EvidenceChain CLI (v4.0 - Status Tracking) ======")

    while True:
        print("\nSelect an option:")
        print("1. Log New Evidence")
        print("2. Log Handling Event")
        print("3. View Full History")
        print("4. Verify Log Integrity")
        print("5. Exit")
        print("6. Register New Officer")
        print("7. View All Officers")
        print("8. Delete Officer")
        print("9. Search Evidence")
        print("10. Check Current Status")

        choice = input("Enter choice (1-10): ")

        if choice == "1":
            officer = officer_login(officers)
            if not officer:
                continue

            evidence_name = input("Enter Evidence Name/ID: ")
            if evidence_exists(bc, evidence_name):
                print(f"❌ Evidence '{evidence_name}' already exists! Use a unique ID.")
                bc.add_audit_block(
                    f"Duplicate attempt to create evidence '{evidence_name}' by Officer {officer}"
                )
                continue

            details = input("Enter details: ")
            status = get_status_choice()

            entry = (
                f"New Evidence '{evidence_name}' by Officer {officer}. "
                f"Status: [{status}]. Details: {details}"
            )

            encrypted_entry = encrypt_data(entry)
            bc.add_block(encrypted_entry)
            print("✅ Entry logged successfully!")

        elif choice == "2":
            officer = officer_login(officers)
            if not officer:
                continue

            evidence_name = input("Enter Evidence Name/ID: ")
            if not evidence_exists(bc, evidence_name):
                print(f"❌ Evidence '{evidence_name}' does not exist! Cannot add handling event.")
                continue

            details = input("Enter details: ")
            status = get_status_choice()

            entry = (
                f"Handling Event for '{evidence_name}' by Officer {officer}. "
                f"Status: [{status}]. Details: {details}"
            )

            encrypted_entry = encrypt_data(entry)
            bc.add_block(encrypted_entry)
            print("✅ Entry logged successfully!")

        elif choice == "3":
            password = input("Enter system password to view history: ")
            if password != SYSTEM_PASSWORD:
                print("❌ Incorrect system password!")
                continue

            print("\n📜 Full Evidence History:")
            for block in bc.chain:
                try:
                    decrypted = decrypt_data(block.data)
                    print(f"Block {block.index} | {block.timestamp} | {decrypted}")
                except Exception as e:
                    print(f"Block {block.index} | {block.timestamp} | ERROR decrypting block: {e}")

        elif choice == "4":
            print("\n🔍 Verifying blockchain integrity...")
            bc.verify_chain()

        elif choice == "5":
            print("Exiting EvidenceChain. Goodbye!")
            break

        elif choice == "6":
            sys_pass = input("Enter System Password to confirm admin rights: ")
            if sys_pass == SYSTEM_PASSWORD:
                register_officer(officers)
            else:
                print("❌ Access Denied: Wrong System Password.")

        elif choice == "7":
            view_officers(officers)

        elif choice == "8":
            sys_pass = input("Enter System Password to confirm admin rights: ")
            if sys_pass == SYSTEM_PASSWORD:
                delete_officer(officers)
            else:
                print("❌ Access Denied: Wrong System Password.")

        elif choice == "9":
            password = input("Enter system password to search: ")
            if password != SYSTEM_PASSWORD:
                print("❌ Incorrect system password!")
                continue
            search_evidence(bc)

        elif choice == "10":
            password = input("Enter system password to check status: ")
            if password != SYSTEM_PASSWORD:
                print("❌ Incorrect system password!")
                continue
            check_current_status(bc)

        else:
            print("❌ Invalid choice. Please enter 1-10.")


if __name__ == "__main__":
    main()
