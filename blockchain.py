import hashlib
from datetime import datetime
from encryption import encrypt_data, decrypt_data
import shutil

class Block:
    def __init__(self, index, timestamp, data, previous_hash, hash=None):
        self.index = index
        self.timestamp = timestamp
        self.data = data 
        self.previous_hash = previous_hash
        self.hash = hash or self.compute_hash()

    def compute_hash(self):
        block_string = f"{self.index}|{self.timestamp}|{self.data}|{self.previous_hash}"
        return hashlib.sha256(block_string.encode()).hexdigest()

class Blockchain:
    def __init__(self, file_name="evidence_log.txt"):
        self.chain = []
        self.file_name = file_name
        self.load_chain()

    def create_genesis_block(self):
        encrypted_genesis = encrypt_data("Genesis Block")
        genesis_block = Block(0, str(datetime.now()), encrypted_genesis, "0")
        self.chain.append(genesis_block)
        self.save_block(genesis_block)

    def get_last_block(self):
        return self.chain[-1]

    def add_block(self, data):
        """Add normal block"""
        last_block = self.get_last_block()
        new_block = Block(
            index=last_block.index + 1,
            timestamp=str(datetime.now()),
            data=data,
            previous_hash=last_block.hash
        )
        self.chain.append(new_block)
        self.save_block(new_block)

    def add_audit_block(self, warning_message):
        """Add a special block to log duplicate attempts or warnings"""
        encrypted_warning = encrypt_data(f"⚠️ AUDIT ALERT: {warning_message}")
        last_block = self.get_last_block()
        audit_block = Block(
            index=last_block.index + 1,
            timestamp=str(datetime.now()),
            data=encrypted_warning,
            previous_hash=last_block.hash
        )
        self.chain.append(audit_block)
        self.save_block(audit_block)

    def verify_chain(self):
        for i in range(0, len(self.chain)):
            current = self.chain[i]
            if i > 0:
                previous = self.chain[i-1]
                if current.previous_hash != previous.hash:
                    print(f"WARNING! Block {i} has been tampered with.")
                    return False
                if current.hash != current.compute_hash():
                    print(f"WARNING! Hash of block {i} is invalid.")
                    return False
        print("LOG IS SECURE. No tampering detected.")
        return True

    def save_block(self, block):
        """Append a block to the txt file AND create a backup"""
        # 1. Write to Main File
        with open(self.file_name, "a") as f:
            line = f"{block.index}|{block.timestamp}|{block.data}|{block.previous_hash}|{block.hash}\n"
            f.write(line)
            
        # 2. CREATE BACKUP COPY (This is the critical fix)
        try:
            # This creates the file 'evidence_log_BACKUP.txt' automatically
            shutil.copyfile(self.file_name, "evidence_log_BACKUP.txt")
        except Exception as e:
            print(f"Backup Error: {e}")

    def load_chain(self):
        """Load blockchain from txt file, or create genesis block if file doesn't exist"""
        try:
            with open(self.file_name, "r") as f:
                for line in f:
                    line = line.strip()
                    if line:
                        parts = line.split("|")
                        if len(parts) == 5:
                            index, timestamp, data, previous_hash, hash_val = parts
                            block = Block(int(index), timestamp, data, previous_hash, hash_val)
                            self.chain.append(block)
            if not self.chain:
                self.create_genesis_block()
        except FileNotFoundError:
            self.create_genesis_block()
