def signed(value):

    if value >= 128:
        return value - 256
    return value


class CPU:
    def __init__(self, memory, start=0, handlers=None):
        if not 0 <= start <= 255:
            raise ValueError("Başlangıç adresi 00 ile FF arasında olmalıdır.")
        self.memory = memory
        self.registers = [0] * 16
        self.pc = start
        self.ir = 0
        self.handlers = {} if handlers is None else handlers
        self.steps = 0
        self.last_pc = start
        self.stop_reason = None
        self.output = []
        self.trace_lines = []

    def fetch(self):
        first_byte = self.memory.read(self.pc)
        second_byte = self.memory.read((self.pc + 1) % 256)
        self.ir = (first_byte << 8) | second_byte
        self.pc = (self.pc + 2) % 256

    def decode(self):
        opcode = self.ir >> 12
        r = (self.ir >> 8) & 0xF
        s = (self.ir >> 4) & 0xF
        t = self.ir & 0xF
        xy = self.ir & 0xFF
        return opcode, r, s, t, xy

    def write_register(self, index, value):
        self.registers[index] = value % 256
        return f"R{index:X}={self.registers[index]:02X}"

    def execute(self):
        op, r, s, t, xy = self.decode()
        reg = self.registers
        target = f"R{r:X}"

        if (op == 4 and r != 0) or (op == 10 and s != 0) or (op == 12 and self.ir != 0xC000) or (op in (0xD, 0xE, 0xF) and s != 0):
            self.stop_reason = "INVALID INSTRUCTION"
            return self.stop_reason, ""

        if op == 4:
            return f"MOVE R{t:X} <- R{s:X}", self.write_register(t, reg[s])

        if op == 5:
            total = signed(reg[s]) + signed(reg[t])
            effect = self.write_register(r, total)
            if total < -128 or total > 127:
                effect += " (OVERFLOW)"
            return f"ADD {target} <- R{s:X} + R{t:X}", effect

        if op in (7, 8, 9):
            if op == 7:
                name, symbol, result = "OR", "|", reg[s] | reg[t]
            elif op == 8:
                name, symbol, result = "AND", "&", reg[s] & reg[t]
            else:
                name, symbol, result = "XOR", "^", reg[s] ^ reg[t]
            instruction = f"{name} {target} <- R{s:X} {symbol} R{t:X}"
            return instruction, self.write_register(r, result)

        if op == 10:
            value = reg[r]
            for _ in range(t):
                value = (value >> 1) | ((value & 1) << 7)
            return f"ROTATE {target} right {t}", self.write_register(r, value)

        if op == 11:
            instruction = f"JUMP {xy:02X} if {target} == R0"
            if reg[r] == reg[0]:
                self.pc = xy
                return instruction, f"PC={xy:02X}"
            return instruction, "not taken"

        if op == 12:
            self.stop_reason = "HALT"
            return "HALT", ""

        if op in (1, 2, 3, 6, 0xD, 0xE, 0xF):
            handler = self.handlers.get(op)
            if handler is None:
                raise NotImplementedError(f"{op:X} komutu henüz bağlanmadı.")
            try:
                return handler(self, r, s, t, xy)
            except OverflowError:
                if op != 6:
                    raise
                self.stop_reason = "FLOAT OVERFLOW"
                return f"ADDF R{r:X} <- R{s:X} + R{t:X}", self.stop_reason

        self.stop_reason = "INVALID INSTRUCTION"
        return self.stop_reason, ""

    def step(self, trace=False):
        if self.stop_reason is not None:
            return

        self.last_pc = self.pc
        self.fetch()
        self.steps += 1
        instruction, effect = self.execute()
        if trace:
            line = (f"{self.steps:6d} {self.last_pc:02X} {self.ir:04X}  "
                    f"{instruction:<22} {effect}")
            self.trace_lines.append(line if effect else line.rstrip())
        if self.steps >= 1000 and self.stop_reason is None:
            self.stop_reason = "STEP LIMIT REACHED"

    def run(self, trace=False):
        while self.stop_reason is None:
            self.step(trace)
        return self.stop_reason
