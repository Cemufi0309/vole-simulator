def signed(value):
    if value >= 128:
        return value - 256
    return value


class CPU:
    def __init__(self, memory, start=0, float_add=None):
        if not 0 <= start <= 255:
            raise ValueError("Başlangıç adresi 00 ile FF arasında olmalıdır.")
        self.memory = memory
        self.registers = [0] * 16
        self.pc = start
        self.ir = 0
        self.float_add = float_add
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

    def format_output(self, value, mode):
        if mode == 0:
            return f"{value:02X}"
        if mode == 1:
            return str(signed(value))
        if mode == 2:
            return chr(value)
        if mode == 3:
            sign = -1 if value & 0x80 else 1
            exponent = ((value >> 4) & 7) - 4
            mantissa = value & 15
            if mantissa == 0:
                return "0"
            return f"{sign * mantissa * 2 ** (exponent - 4):.12g}"
        raise ValueError("Geçersiz çıktı modu")

    def execute(self):
        op, r, s, t, xy = self.decode()
        reg = self.registers
        target = f"R{r:X}"

        if op == 1 or op == 13:  # 1 doğrudan, D dolaylı adresleme
            address = xy if op == 1 else reg[t]
            source = f"{xy:02X}" if op == 1 else f"R{t:X}"
            effect = self.write_register(r, self.memory.read(address))
            return f"LOAD {target} <- [{source}]", effect

        if op == 2:
            return f"LOAD {target} <- {xy:02X}", self.write_register(r, xy)

        if op == 3 or op == 14:  # 3 ve E
            address = xy if op == 3 else reg[t]
            destination = f"{xy:02X}" if op == 3 else f"R{t:X}"
            self.memory.write(address, reg[r])
            return f"STORE [{destination}] <- {target}", f"[{address:02X}]={reg[r]:02X}"

        if op == 4:
            return f"MOVE R{t:X} <- R{s:X}", self.write_register(t, reg[s])

        if op == 5:
            total = signed(reg[s]) + signed(reg[t])
            effect = self.write_register(r, total)
            if total < -128 or total > 127:
                effect += " (OVERFLOW)"
            return f"ADD {target} <- R{s:X} + R{t:X}", effect

        if op == 6:
            instruction = f"ADDF {target} <- R{s:X} + R{t:X}"
            if self.float_add is None:
                from float8 import add
                self.float_add = add
            try:
                result = self.float_add(reg[s], reg[t])
            except OverflowError:
                self.stop_reason = "FLOAT OVERFLOW"
                return instruction, self.stop_reason
            return instruction, self.write_register(r, result)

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

        if op == 15 and t <= 3:
            modes = ["hex", "signed", "ASCII", "float"]
            value = self.format_output(reg[r], t)
            self.output.append(value)
            return f"OUT {target} as {modes[t]}", f"output: {value}"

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

    def format_result(self):
        lines = ["OUTPUT:"]
        for value in self.output:
            lines.append("  " + value)
        if self.trace_lines:
            lines.append("TRACE:")
            lines.append("  STEP PC IR    INSTRUCTION            EFFECT")
            lines.extend(self.trace_lines)
        lines.append("FINAL STATE:")
        reason = self.stop_reason or "RUNNING"
        lines.append(f"  {reason} at PC={self.last_pc:02X} after {self.steps} steps")
        for start in (0, 8):
            row = []
            for i in range(start, start + 8):
                row.append(f"R{i:X}={self.registers[i]:02X}")
            lines.append("  " + " ".join(row))
        changes = []
        for address, value in self.memory.get_changed_cells():
            changes.append(f"[{address:02X}]={value:02X}")
        lines.append("  Changed memory: " + (" ".join(changes) or "none"))
        return "\n".join(lines)
