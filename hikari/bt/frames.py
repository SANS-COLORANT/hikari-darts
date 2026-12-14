"""Trames échangées avec l'appli Android sur la liaison Bluetooth série (RFCOMM).

Une trame = 1 octet de type + 4 octets de longueur (gros-boutiste) + contenu.
  type 1 : texte JSON en UTF-8
  type 2 : texte JSON compressé zlib (au-delà de quelques centaines d'octets)
Les messages JSON sont exactement ceux du WebSocket ({"t": "state", ...}, {"t": "action", ...}).
"""
import struct
import zlib

T_JSON = 1
T_DEFLATE = 2
HEADER = struct.Struct('>BI')
MAX_FRAME = 4 * 1024 * 1024
COMPRESS_OVER = 512


def encode(text: str) -> bytes:
    raw = text.encode('utf-8')
    if len(raw) > COMPRESS_OVER:
        packed = zlib.compress(raw, 6)
        if len(packed) < len(raw):
            return HEADER.pack(T_DEFLATE, len(packed)) + packed
    return HEADER.pack(T_JSON, len(raw)) + raw


def decode(kind: int, payload: bytes) -> str:
    if kind == T_DEFLATE:
        payload = zlib.decompress(payload)
    elif kind != T_JSON:
        raise ValueError(f'type de trame inconnu : {kind}')
    return payload.decode('utf-8')


class Decoder:
    """Découpe un flux d'octets en messages (pour les tests et les outils)."""

    def __init__(self):
        self.buf = bytearray()

    def feed(self, data: bytes) -> list[str]:
        self.buf += data
        out = []
        while len(self.buf) >= HEADER.size:
            kind, n = HEADER.unpack_from(self.buf)
            if n > MAX_FRAME:
                raise ValueError('trame trop grande')
            if len(self.buf) < HEADER.size + n:
                break
            payload = bytes(self.buf[HEADER.size:HEADER.size + n])
            del self.buf[:HEADER.size + n]
            out.append(decode(kind, payload))
        return out
