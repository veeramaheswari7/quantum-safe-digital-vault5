
from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric import mldsa

ALGORITHM = "ML-DSA-65"

PUBLIC_KEY_SIZE = 1952
PRIVATE_KEY_SIZE = 32
SIGNATURE_SIZE = 3309


def generate_ml_dsa_keypair() -> tuple[bytes, bytes]:
    """Generate an ML-DSA-65 public key and private seed."""
    private_key = mldsa.MLDSA65PrivateKey.generate()
    public_key = private_key.public_key()

    public_key_bytes = public_key.public_bytes_raw()
    private_key_bytes = private_key.private_bytes_raw()

    if len(public_key_bytes) != PUBLIC_KEY_SIZE:
        raise ValueError("Unexpected ML-DSA-65 public key size")

    if len(private_key_bytes) != PRIVATE_KEY_SIZE:
        raise ValueError("Unexpected ML-DSA-65 private seed size")

    return public_key_bytes, private_key_bytes


def sign_document(
    document_data: bytes,
    private_key_bytes: bytes
) -> bytes:
    """Sign document data using an ML-DSA-65 private seed."""
    if not isinstance(document_data, bytes):
        raise TypeError("Document data must be bytes")

    if not isinstance(private_key_bytes, bytes):
        raise TypeError("Private key must be bytes")

    if len(private_key_bytes) != PRIVATE_KEY_SIZE:
        raise ValueError("Invalid ML-DSA-65 private seed size")

    private_key = mldsa.MLDSA65PrivateKey.from_seed_bytes(
        private_key_bytes
    )

    signature = private_key.sign(document_data)

    if len(signature) != SIGNATURE_SIZE:
        raise ValueError("Unexpected ML-DSA-65 signature size")

    return signature


def verify_document_signature(
    document_data: bytes,
    signature: bytes,
    public_key_bytes: bytes
) -> bool:
    """Verify an ML-DSA-65 document signature."""
    if not isinstance(document_data, bytes):
        raise TypeError("Document data must be bytes")

    if not isinstance(signature, bytes):
        raise TypeError("Signature must be bytes")

    if not isinstance(public_key_bytes, bytes):
        raise TypeError("Public key must be bytes")

    if len(public_key_bytes) != PUBLIC_KEY_SIZE:
        raise ValueError("Invalid ML-DSA-65 public key size")

    if len(signature) != SIGNATURE_SIZE:
        raise ValueError("Invalid ML-DSA-65 signature size")

    public_key = mldsa.MLDSA65PublicKey.from_public_bytes(
        public_key_bytes
    )

    try:
        public_key.verify(signature, document_data)
        return True
    except InvalidSignature:
        return False
