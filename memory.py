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
        # Örnek: 300 yazılırsa 300 % 256 = 44 olur
        self.cells[address] = value % 256

    def save_initial_state(self):
        # Program belleğe yüklendikten hemen sonra belleğin kopyasını al
        self.initial_cells = list(self.cells)

    def get_changed_cells(self):
        # İlk durum ile son durumu karşılaştırıp değişen hücreleri bul
        changed = []
        for address in range(256):
            if self.cells[address] != self.initial_cells[address]:
                changed.append((address, self.cells[address]))
        return changed