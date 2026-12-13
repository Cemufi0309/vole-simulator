# memory.py
# Bu dosya Vole makinesinin 256 hücrelik belleğini oluşturur,
# bellekten okuma/yazma yapar ve değişen hücreleri takip eder.


class Memory:
    def __init__(self):
        # 256 hücrelik bellek (00'dan FF'ye kadar hepsi başlangıçta 0)
        self.cells = [0] * 256
        # Program yüklendikten sonraki ilk durumu tutacak liste
        self.initial_cells = [0] * 256

    def read(self, address):
        # Adres 0 ile 255 arasında değilse hata ver
        if address < 0 or address > 255:
            raise ValueError("Hata: Bellek adresi 0 ile 255 arasında olmalıdır.")
        return self.cells[address]

    def write(self, address, value):
        # Adres 0 ile 255 arasında değilse hata ver
        if address < 0 or address > 255:
            raise ValueError("Hata: Bellek adresi 0 ile 255 arasında olmalıdır.")

        # Değer 255'ten büyükse veya 0'dan küçükse 256'ya bölümünden kalanı al (taşma kuralı)
        self.cells[address] = value % 256

    def save_initial_state(self):
        # Program belleğe yüklendikten hemen sonra belleğin kopyasını al
        self.initial_cells = list(self.cells)

    def get_changed_cells(self):
        # İlk durum ile son durumu karşılaştırıp değişen hücreleri bulmak için liste
        changed = []
        for address in range(256):
            if self.cells[address] != self.initial_cells[address]:
                changed.append((address, self.cells[address]))
        return changed

def is_hex(text):
    # Metindeki her karakterin geçerli bir onaltılık rakam olup olmadığını kontrol eden fonksiyon
    valid_chars = "0123456789ABCDEFabcdef"
    if len(text) == 0:
        return False
    for char in text:
        if char not in valid_chars:
            return False
    return True

def parse_line(text):
    # Adım 1: ';' işaretinden sonrasını (yorumları) at ve kenar boşluklarını temizle
    clean = text.split(";")[0].strip()

    # Hiçbir şey kalmadıysa boş satır veya sadece yorumdur sonra da atla
    if clean == "":
        return None

    # Adım 2: ':' var mı kontrol etme
    if ":" not in clean:
        return f"missing ':' in '{clean}'"

    # Adım 3: ':' işaretinden ikiye böl ve iki tarafın boşluklarını temizleme işlemi
    parts = clean.split(":", 1)
    addr_str = parts[0].strip()
    val_str = parts[1].strip()

    # Adım 4: Adres tam 2 karakterli geçerli bir onaltılık sayı mı analizi
    if len(addr_str) != 2:
        return f"invalid address length '{clean}'"
    if not is_hex(addr_str):
        return f"invalid hex value '{clean}'"

    # Adım 5: Değer 2 veya 4 karakterli geçerli bir onaltılık sayı mı analizi
    if len(val_str) != 2 and len(val_str) != 4:
        return f"invalid value length '{clean}'"
    if not is_hex(val_str):
        return f"invalid hex value '{clean}'"

    # Adres ve baytları tam sayıya çevirme
    address = int(addr_str, 16)

    if len(val_str) == 2:
        # 1 baytlık veri için
        bytes_list = [int(val_str, 16)]
    else:
        # 2 baytlık komut için (4 basamak) ve ikiye böl
        byte1 = int(val_str[0:2], 16)
        byte2 = int(val_str[2:4], 16)
        bytes_list = [byte1, byte2]

        # Adım 6: 2 baytlık komut FF adresine sığmadığı için (ikinci bayt 256. hücreye taşar)
        if address == 255:
            return f"instruction out of memory bounds '{clean}'"

    return (address, bytes_list)

def load_program(memory, filename):
    # 1. Dosyayı güvenli şekilde açmaya çalışma
    try:
         with open(filename, "r", encoding="utf-8-sig", errors="replace") as file:
            lines = file.readlines()
    except FileNotFoundError:
        return [f"File not found: '{filename}'"]
    except OSError:
        return [f"Cannot open file: '{filename}'"]

    errors = []
    valid_entries = []

    # 2. Her satırı 1'den başlayarak numaralandırıp kontrol etme
    for line_num, line in enumerate(lines, start=1):
        result = parse_line(line)

        if result is None:
            # Boş satır veya yorum, atlama
            continue
        elif type(result) == str:
            # Hata mesajı döndü, satır numarasıyla listeye ekleme
            errors.append(f"Line {line_num}: {result}")
        else:
            # Geçerli (address, bytes_list) demeti döndürme
            valid_entries.append(result)

    # 3. Hata varsa belleğe hiç dokunma ve hata listesini döndürme
    if len(errors) > 0:
        return errors

    # 4. Hata yoksa geçerli verileri sırayla belleğe yazdırma
    for address, bytes_list in valid_entries:
        for i in range(len(bytes_list)):
            memory.write(address + i, bytes_list[i])

    # Program yüklendikten sonraki ilk durumu kaydetme
    memory.save_initial_state()

    # Boş hata listesi döndürme
    return []

def op_load_value(cpu, r, s, t, xy):
    # 2RXY: R yazmacına XY sayısını doğrudan yükle
    effect = cpu.write_register(r, xy)
    return f"LOAD R{r:X} <- {xy:02X}", effect


def op_load_memory(cpu, r, s, t, xy):
    # 1RXY: R yazmacına XY adresindeki bellek değerini yükle
    value = cpu.memory.read(xy)
    effect = cpu.write_register(r, value)
    return f"LOAD R{r:X} <- [{xy:02X}]", effect


def op_store(cpu, r, s, t, xy):
    # 3RXY: R yazmacındaki değeri XY bellek adresine kaydet
    value = cpu.registers[r]
    cpu.memory.write(xy, value)
    effect = f"[{xy:02X}]={value:02X}"
    return f"STORE [{xy:02X}] <- R{r:X}", effect


def op_load_indirect(cpu, r, s, t, xy):
    # DR0S: R yazmacına, adresi S (t) yazmacında bulunan hücrenin değerini yükle
    address = cpu.registers[t]
    value = cpu.memory.read(address)
    effect = cpu.write_register(r, value)
    return f"LOAD R{r:X} <- [R{t:X}]", effect


def op_store_indirect(cpu, r, s, t, xy):
    # ER0S: R yazmacındaki değeri, adresi S (t) yazmacında bulunan hücreye kaydet
    address = cpu.registers[t]
    value = cpu.registers[r]
    cpu.memory.write(address, value)
    effect = f"[{address:02X}]={value:02X}"
    return f"STORE [R{t:X}] <- R{r:X}", effect