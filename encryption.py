from Crypto.Cipher import AES
from Crypto.Util.Padding import pad, unpad
from Crypto.PublicKey import RSA
from Crypto.Signature import pkcs1_15
from Crypto.Hash import SHA256
import hashlib
import base64
import os


# Load system encryption password from environment variable
SYSTEM_PASSWORD = os.getenv("EVIDENCE_KEY")

# Fallback password for development/testing environments only
if SYSTEM_PASSWORD is None:
    SYSTEM_PASSWORD = "information123"


def derive_key(password):
    """
    Derives a fixed-length AES key from a password using PBKDF2.
    This protects against brute-force and dictionary attacks.
    """
    salt = b'system_salt'
    key = hashlib.pbkdf2_hmac(
        'sha256',
        password.encode(),
        salt,
        100000,
        dklen=32
    )
    return key


def encrypt_data(plaintext):
    """
    Encrypts plaintext using AES in CBC mode.
    A random IV is generated automatically and
    prepended to the ciphertext for later decryption.
    """
    key = derive_key(SYSTEM_PASSWORD)
    cipher = AES.new(key, AES.MODE_CBC)
    ct_bytes = cipher.encrypt(pad(plaintext.encode(), AES.block_size))
    iv_ct = cipher.iv + ct_bytes
    return base64.b64encode(iv_ct).decode('utf-8')


def decrypt_data(ciphertext_b64):
    """
    Decrypts AES-CBC encrypted data.
    Extracts the IV from the ciphertext before decryption.
    """
    key = derive_key(SYSTEM_PASSWORD)
    iv_ct = base64.b64decode(ciphertext_b64)
    iv = iv_ct[:16]
    ct = iv_ct[16:]
    cipher = AES.new(key, AES.MODE_CBC, iv)
    plaintext = unpad(cipher.decrypt(ct), AES.block_size)
    return plaintext.decode('utf-8')


def hash_password(password, salt=None):
    """
    Hashes a password using PBKDF2 with SHA-256.
    A random salt is generated if not provided.
    """
    if not salt:
        salt = os.urandom(16)
    hashed = hashlib.pbkdf2_hmac('sha256', password.encode(), salt, 100000)
    return salt.hex() + ":" + hashed.hex()


def verify_password(stored, password):
    """
    Verifies a user-entered password against the stored hash.
    The stored value contains both the salt and the hash.
    """
    salt_hex, hash_hex = stored.split(":")
    salt = bytes.fromhex(salt_hex)
    hashed_check = hashlib.pbkdf2_hmac('sha256', password.encode(), salt, 100000)
    return hashed_check.hex() == hash_hex


# ================= RSA DIGITAL SIGNATURE FUNCTIONS =================


def generate_rsa_keys(username):
    """
    Generates a 2048-bit RSA key pair.
    Public key is stored on the system for verification.
    Private key is returned so it can be saved securely by the user.
    """
    key = RSA.generate(2048)
    private_key = key.export_key()
    public_key = key.publickey().export_key()

    # Store public key for future signature verification
    with open(f"{username}_public.pem", "wb") as pub_file:
        pub_file.write(public_key)

    # Private key is not stored on the server
    return private_key


def sign_data(private_key_path, data_string):
    """
    Digitally signs data using the user's RSA private key.
    The signature is returned in hexadecimal format.
    """
    try:
        with open(private_key_path, "rb") as f:
            private_key = RSA.import_key(f.read())

        h = SHA256.new(data_string.encode())
        signature = pkcs1_15.new(private_key).sign(h)
        return signature.hex()

    except FileNotFoundError:
        return "SIG_FAIL_NO_KEY"


def verify_signature(public_key_path, data_string, signature_hex):
    """
    Verifies that the data was signed by the corresponding private key.
    Ensures data integrity and non-repudiation.
    """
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
    """
    Computes the SHA-256 hash of a file.
    Used to verify file integrity and detect tampering.
    """
    sha256_hash = hashlib.sha256()
    with open(filepath, "rb") as f:
        # Read file in chunks to support large files
        for byte_block in iter(lambda: f.read(4096), b""):
            sha256_hash.update(byte_block)
    return sha256_hash.hexdigest()
