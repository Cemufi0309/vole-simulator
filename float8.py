# float8.py
# Brookshear (Bölüm 1.7) 8-bit kayan noktalı sayı formatı:
#   Bit 7     : İşaret biti (0 = pozitif, 1 = negatif)
#   Bit 6..4  : 3-bit excess-4 üs alanı (-4 ile +3 arası)
#   Bit 3..0  : 4-bit mantissa (nokta solda: 0.m3m2m1m0)

EXPONENT_BIAS = 4
MIN_EXPONENT = -4
MAX_EXPONENT = 3
MANTISSA_BITS = 4


class FloatOverflowError(OverflowError):
    # Üs +3 sınırını aştığında fırlatılır (cpu.py içindeki OverflowError ile uyumludur)
    pass


def bit_length(value):
    # Pozitif bir tam sayının kaç bit sürdüğünü bit kaydırma ile bulur
    length = 0
    temp = value
    while temp > 0:
        temp >>= 1
        length += 1
    return length


def decode_fields(byte_val):
    # 8-bit baytı (işaret, gerçek üs, 4-bit mantissa) alanlarına ayırır
    b = byte_val & 0xFF
    sign = (b >> 7) & 0x1
    exp_field = (b >> 4) & 0x7
    exponent = exp_field - EXPONENT_BIAS
    mantissa = b & 0xF
    return sign, exponent, mantissa


def encode_fields(sign, exponent, mantissa):
    # (sign, exponent, mantissa) değerini normalize edip yuvarlamadan 4 bite kırparak paketler
    if mantissa < 0:
        raise ValueError("Mantissa negatif olamaz.")

    if mantissa == 0:
        return 0x00

    bits = bit_length(mantissa)
    if bits > MANTISSA_BITS:
        shift = bits - MANTISSA_BITS
        norm_mant = mantissa >> shift
        norm_exp = exponent + shift
    else:
        shift = MANTISSA_BITS - bits
        norm_mant = mantissa << shift
        norm_exp = exponent - shift

    if norm_exp > MAX_EXPONENT:
        raise FloatOverflowError("FLOAT OVERFLOW")

    if norm_exp < MIN_EXPONENT:
        return 0x00

    exp_field = norm_exp + EXPONENT_BIAS
    return ((sign & 0x1) << 7) | ((exp_field & 0x7) << 4) | (norm_mant & 0xF)


def to_float(byte_val):
    # Teknik kısıt gereği SADECE Op-code F (X=3) çıktısını yazdırmak için kullanılır
    sign, exponent, mantissa = decode_fields(byte_val)
    if mantissa == 0:
        return 0.0
    value = float(mantissa) / 16.0 * (2.0 ** exponent)
    return -value if sign == 1 else value


def format_float8(byte_val):
    # Op-code F (X=3) ekran çıktısı için string döndürür
    return str(to_float(byte_val))
