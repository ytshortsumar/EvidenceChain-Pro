import hashlib
from datetime import datetime
from encryption import encrypt_data, decrypt_data
import shutil


class Block:
    """
    Represents a single block in the blockchain.
    Each block stores encrypted data and is cryptographically linked
    to the previous block using SHA-256 hashing.
    """
    def __init__(self, index, timestamp, data, previous_hash, hash=None):
        self.index = index                  # Position of the block in the chain
        self.timestamp = timestamp          # Time when the block was created
        self.data = data                    # Encrypted evidence or audit data
        self.previous_hash = previous_hash  # Hash of the previous block
        self.hash = hash or self.compute_hash()  # Block hash (computed if not provided)

    def compute_hash(self):
        """
        Generates a SHA-256 hash of the block's contents.
        Any modification in block data will change this hash.
        """
        block_string = f"{self.index}|{self.timestamp}|{self.data}|{self.previous_hash}"
        return hashlib.sha256(block_string.encode()).hexdigest()


class Blockchain:
    """
    Manages the blockchain, including block creation, verification,
    persistence to file, and recovery from stored logs.
    """
    def __init__(self, file_name="evidence_log.txt"):
        self.chain = []             # In-memory blockchain
        self.file_name = file_name  # File used to persist blockchain data
        self.load_chain()

    def create_genesis_block(self):
        """
        Creates the first block of the blockchain.
        This block has no previous hash and initializes the chain.
        """
        encrypted_genesis = encrypt_data("Genesis Block")
        genesis_block = Block(0, str(datetime.now()), encrypted_genesis, "0")
        self.chain.append(genesis_block)
        self.save_block(genesis_block)

    def get_last_block(self):
        """Returns the most recent block in the blockchain."""
        return self.chain[-1]

    def add_block(self, data):
        """
        Adds a standard evidence block to the blockchain.
        The new block is linked to the last block via hash.
        """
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
        """
        Adds a special audit block to record warnings,
        duplicate attempts, or suspicious activity.
        """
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
        """
        Verifies blockchain integrity by checking:
        1) Hash linkage between blocks
        2) Validity of each block's hash
        """
        for i in range(0, len(self.chain)):
            current = self.chain[i]
            if i > 0:
                previous = self.chain[i - 1]

                # Detect broken hash linkage
                if current.previous_hash != previous.hash:
                    print(f"WARNING! Block {i} has been tampered with.")
                    return False

                # Detect altered block contents
                if current.hash != current.compute_hash():
                    print(f"WARNING! Hash of block {i} is invalid.")
                    return False

        print("LOG IS SECURE. No tampering detected.")
        return True

    def save_block(self, block):
        """
        Appends a block to the main log file
        and maintains an automatic backup copy.
        """
        # Write block data to the primary log file
        with open(self.file_name, "a") as f:
            line = f"{block.index}|{block.timestamp}|{block.data}|{block.previous_hash}|{block.hash}\n"
            f.write(line)

        # Create or update backup file to prevent data loss
        try:
            shutil.copyfile(self.file_name, "evidence_log_BACKUP.txt")
        except Exception as e:
            print(f"Backup Error: {e}")

    def load_chain(self):
        """
        Loads blockchain data from the log file.
        If the file does not exist or is empty,
        a genesis block is automatically created.
        """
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
