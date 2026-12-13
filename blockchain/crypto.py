import hashlib
import secrets

# Standard Base58 alphabet used in Bitcoin addresses and keys
BASE58_ALPHABET = "123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz"

# Elliptic curve parameters for secp256k1 (used in Bitcoin)
P_CURVE = 0xFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFEFFFFFC2F
N_ORDER = 0xFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFEBAAEDCE6AF48A03BBFD25E8CD0364141
Gx = 0x79BE667EF9DCBBAC55A06295CE870B07029BFCDB2DCE28D959F2815B16F81798
Gy = 0x483ADA7726A3C4655DA4FBFC0E1108A8FD17B448A68554199C47D08FFB10D4B8
G_POINT = (Gx, Gy)


def sha256(data: str | bytes) -> str:
    '''
    Creates a SHA-256 hash of a string or bytes and return the hexadecimal representation
    :param data: The input string or bytes to hash.
    :return: A hexadecimal representation of the SHA-256 hash.
    '''
    # Convert string to bytes if necessary
    if isinstance(data, str):
        data = data.encode("utf-8")
    # Create a SHA-256 hash object
    sha256 = hashlib.sha256()
    # Update the hash object with the data
    sha256.update(data)
    # Return the hexadecimal representation of the hash
    return sha256.hexdigest()


def base58_encode(raw: bytes) -> str:
    '''
    Encodes a byte string into a Base58 string.
    :param raw: The byte string to encode.
    :return: a Base58 string
    '''
    # Count leading zeros
    zero_count = 0
    for b in raw:
        if b == 0:
            zero_count += 1
        else:
            break
    
    # Convert the byte string to an integer (big = big-endian)
    num = int.from_bytes(raw, "big")

    # Encode the integer to Base58 (divide by 58 and get the modulo)
    result = []
    while num > 0:
        num, mod = divmod(num, 58)
        result.append(BASE58_ALPHABET[mod])

    ## Add "1" for each leading zero byte
    return ("1" * zero_count) + "".join(reversed(result))


def base58_decode(s: str) -> bytes:
    '''
    Decodes a Base58 string into a byte string.
    :param s: The Base58 string to decode.
    :return: a byte string
    '''

    # Count leading "1"s (which represent leading zero bytes)
    zero_count = 0
    for char in s:
        if char == "1":
            zero_count += 1
        else:
            break

    # Convert the Base58 string to an integer
    num = 0
    for char in s:
        if char not in BASE58_ALPHABET:
            raise ValueError(f"Invalid Base58 character : {char}")
        num = num * 58 + BASE58_ALPHABET.index(char)

    # Convert the integer to a byte string (divide by 256)
    res = []
    while num > 0:
        num, mod = divmod(num, 256)
        res.append(mod)

    # Reverse the order of the bytes to get the correct byte string
    res = bytes(reversed(res))
    # Add leading zero bytes for each leading "1" in the Base58 string
    return (b"\x00" * zero_count) + res

# --- Elliptic Curve Cryptography (ECC) functions for secp256k1 ---

def _point_add(p1, p2):
    if p1 is None:
        return p2
    if p2 is None:
        return p1
    x1, y1 = p1
    x2, y2 = p2
    if x1 == x2 and y1 != y2:
        return None
    if x1 == x2:
        m = (3 * x1 * x1) * pow(2 * y1, P_CURVE - 2, P_CURVE) % P_CURVE
    else:
        m = (y2 - y1) * pow(x2 - x1, P_CURVE - 2, P_CURVE) % P_CURVE
    x3 = (m * m - x1 - x2) % P_CURVE
    y3 = (m * (x1 - x3) - y1) % P_CURVE
    return (x3, y3)

def _scalar_mult(k: int, point):
    result = None
    addend = point
    while k:
        if k & 1:
            result = _point_add(result, addend)
        addend = _point_add(addend, addend)
        k >>= 1
    return result

def generate_keypair() -> tuple[str, str]:
    '''
    Generate a (private_key_hex, public_key_hex) pair on secp256k1.
    The private key is a 32-byte hex string, and the public key is a 65-byte hex string (uncompressed).
    :return: A tuple containing the private key and public key in hex format.
    '''
    priv_int = secrets.randbelow(N_ORDER - 1) + 1
    pub_x, pub_y = _scalar_mult(priv_int, G_POINT)
    priv_hex = f"{priv_int:064x}"
    # Format non compressé : 04 + X + Y
    pub_hex = f"04{pub_x:064x}{pub_y:064x}"
    return priv_hex, pub_hex


def sign_message(private_key_hex: str, message: str) -> str:
    '''
    Sign a message with ECDSA (secp256k1) and return the signature 'r:s' in hex.
    :param private_key_hex: The private key in hex format.
    :param message: The message to sign.
    :return: The signature in the format 'r:s' where r and s are hex strings.
    '''
    priv_int = int(private_key_hex, 16)
    z = int(sha256(message), 16)
    while True:
        k = secrets.randbelow(N_ORDER - 1) + 1
        rx, _ = _scalar_mult(k, G_POINT)
        r = rx % N_ORDER
        if r == 0:
            continue
        k_inv = pow(k, N_ORDER - 2, N_ORDER)
        s = (k_inv * (z + r * priv_int)) % N_ORDER
        if s != 0:
            break
    return f"{r:064x}:{s:064x}"


def verify_signature(public_key_hex: str, message: str, signature: str) -> bool:
    '''
    Check an ECDSA signature using only the public key.
    :param public_key_hex: The public key in hex format (uncompressed).
    :param message: The original message that was signed.
    :param signature: The signature in the format 'r:s' where r and s are hex strings.
    :return: True if the signature is valid, False otherwise.
    '''
    try:
        if not public_key_hex.startswith("04") or len(public_key_hex) != 130:
            return False
        pub_x = int(public_key_hex[2:66], 16)
        pub_y = int(public_key_hex[66:130], 16)
        pub_point = (pub_x, pub_y)

        r_hex, s_hex = signature.split(":")
        r = int(r_hex, 16)
        s = int(s_hex, 16)
        if not (1 <= r < N_ORDER and 1 <= s < N_ORDER):
            return False

        z = int(sha256(message), 16)
        w = pow(s, N_ORDER - 2, N_ORDER)
        u1 = (z * w) % N_ORDER
        u2 = (r * w) % N_ORDER

        point = _point_add(_scalar_mult(u1, G_POINT), _scalar_mult(u2, pub_point))
        if point is None:
            return False
        return (point[0] % N_ORDER) == r
    except Exception:
        return False

