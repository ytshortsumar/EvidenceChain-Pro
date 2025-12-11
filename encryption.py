from Crypto.Cipher import AES
from Crypto.Util.Padding import pad, unpad
from Crypto.PublicKey import RSA
from Crypto.Signature import pkcs1_15
from Crypto.Hash import SHA256
import hashlib
import base64
import os

# Get Key from Environment
SYSTEM_PASSWORD = os.getenv("EVIDENCE_KEY")
if SYSTEM_PASSWORD is None:
    # Fallback for testing only - remove in production!
    SYSTEM_PASSWORD = "information123"

def derive_key(password):
    salt = b'system_salt'
    key = hashlib.pbkdf2_hmac('sha256', password.encode(), salt, 100000, dklen=32)
    return key

def encrypt_data(plaintext):
    """Encrypt plaintext using AES CBC"""
    key = derive_key(SYSTEM_PASSWORD)
    cipher = AES.new(key, AES.MODE_CBC)
    ct_bytes = cipher.encrypt(pad(plaintext.encode(), AES.block_size))
    iv_ct = cipher.iv + ct_bytes
    return base64.b64encode(iv_ct).decode('utf-8')

def decrypt_data(ciphertext_b64):
    """Decrypt AES CBC ciphertext"""
    key = derive_key(SYSTEM_PASSWORD)
    iv_ct = base64.b64decode(ciphertext_b64)
    iv = iv_ct[:16]
    ct = iv_ct[16:]
    cipher = AES.new(key, AES.MODE_CBC, iv)
    plaintext = unpad(cipher.decrypt(ct), AES.block_size)
    return plaintext.decode('utf-8')

def hash_password(password, salt=None):
    if not salt:
        salt = os.urandom(16)
    hashed = hashlib.pbkdf2_hmac('sha256', password.encode(), salt, 100000)
    return salt.hex() + ":" + hashed.hex()

def verify_password(stored, password):
    salt_hex, hash_hex = stored.split(":")
    salt = bytes.fromhex(salt_hex)
    hashed_check = hashlib.pbkdf2_hmac('sha256', password.encode(), salt, 100000)
    return hashed_check.hex() == hash_hex

# --- NEW: RSA DIGITAL SIGNATURE FUNCTIONS ---

def generate_rsa_keys(username):
    """
    Generates keys. 
    1. Saves PUBLIC key to the server (current folder).
    2. Returns PRIVATE key bytes (so GUI can save it to USB).
    """
    key = RSA.generate(2048)
    private_key = key.export_key()
    public_key = key.publickey().export_key()
    
    # SAVE PUBLIC KEY (Keep this on the server/project folder)
    with open(f"{username}_public.pem", "wb") as pub_file:
        pub_file.write(public_key)
        
    # DO NOT save private key here. Return it to the App.
    return private_key

def sign_data(private_key_path, data_string):
    """Sign a string using the officer's Private Key"""
    try:
        with open(private_key_path, "rb") as f:
            private_key = RSA.import_key(f.read())
        
        h = SHA256.new(data_string.encode())
        signature = pkcs1_15.new(private_key).sign(h)
        return signature.hex() # Return as Hex string to store in text
    except FileNotFoundError:
        return "SIG_FAIL_NO_KEY"

def verify_signature(public_key_path, data_string, signature_hex):
    """Verify that the data was signed by the owner of the Public Key"""
    try:
        with open(public_key_path, "rb") as f:
            public_key = RSA.import_key(f.read())
        
        h = SHA256.new(data_string.encode())
        try:
            pkcs1_15.new(public_key).verify(h, bytes.fromhex(signature_hex))
            return True
        except (ValueError, TypeError):
            return False
    except FileNotFoundError:
        return False
def get_file_hash(filepath):
    """Calculate SHA-256 hash of a file."""
    sha256_hash = hashlib.sha256()
    with open(filepath, "rb") as f:
        # Read file in chunks to handle large files
        for byte_block in iter(lambda: f.read(4096), b""):
            sha256_hash.update(byte_block)
    return sha256_hash.hexdigest()