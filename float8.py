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


def add_float8(byte_s, byte_t):
    # Op-code 6: İki 8-bit Vole float sayısını bit ve tam sayı işlemleriyle toplar
    # 1. Alanları ayır (decode)
    sign_s, exp_s, mant_s = decode_fields(byte_s)
    sign_t, exp_t, mant_t = decode_fields(byte_t)

    # 2. Üsleri hizala (align - büyük üslüyü sola kaydırarak bit kaybını önle)
    if exp_s >= exp_t:
        diff = exp_s - exp_t
        aligned_s = mant_s << diff
        aligned_t = mant_t
        base_exp = exp_t
    else:
        diff = exp_t - exp_s
        aligned_s = mant_s
        aligned_t = mant_t << diff
        base_exp = exp_s

    # 3. İşaretli tam sayı olarak topla (add)
    val_s = -aligned_s if sign_s == 1 else aligned_s
    val_t = -aligned_t if sign_t == 1 else aligned_t
    total = val_s + val_t

    if total == 0:
        return 0x00

    if total < 0:
        res_sign = 1
        res_mag = -total
    else:
        res_sign = 0
        res_mag = total

    # 4 & 5. Normalize et ve 4 bite kırp (normalize & truncate)
    return encode_fields(res_sign, base_exp, res_mag)


def handle_addf(cpu, r, s, t, xy):
    # cpu.py içindeki handlers[6] bağlantısı (Op-code 6: ADDF R <- S + T)
    result = add_float8(cpu.registers[s], cpu.registers[t])
    effect = cpu.write_register(r, result)
    return f"ADDF R{r:X} <- R{s:X} + R{t:X}", effect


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
