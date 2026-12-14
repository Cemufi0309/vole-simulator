# vole.py
# Vole simülatörünün ana dosyası: komut satırını okur,
# programı çalıştırır ve sonuçları yazdırır.

import sys
import float8
from cpu import CPU, signed
from memory import Memory, load_program, is_hex, op_load_value, op_load_memory, op_store, op_load_indirect, op_store_indirect


def print_final_state(stop_message, registers, memory):
    print("FINAL STATE:")
    print(f"  {stop_message}")

    first_row = []
    for i in range(0, 8):
        first_row.append(f"R{i:X}={registers[i]:02X}")
    print("  " + " ".join(first_row))

    second_row = []
    for i in range(8, 16):
        second_row.append(f"R{i:X}={registers[i]:02X}")
    print("  " + " ".join(second_row))

    changed = memory.get_changed_cells()
    if len(changed) == 0:
        print("  Changed memory: none")
    else:
        parts = []
        for address, value in changed:
            parts.append(f"[{address:02X}]={value:02X}")
        print("  Changed memory: " + " ".join(parts))


def op_output(cpu, r, s, t, xy):
    # FR0X: R yazmacının değerini X (t) moduna göre yazdır
    v = cpu.registers[r]

    if t == 0:
        text = f"{v:02X}"
        mode = "hex"
    elif t == 1:
        text = str(signed(v))
        mode = "signed"
    elif t == 2:
        # Yazdırılabilir ASCII aralığı (32-126) dışındaysa çıktı düzenini bozmamak için hex yaz
        if 32 <= v <= 126:
            text = chr(v)
        else:
            text = f"{v:02X}"
        mode = "char"
    elif t == 3:
        text = float8.format_float8(v)
        mode = "float"
    else:
        cpu.stop_reason = "INVALID INSTRUCTION"
        return f"OUT R{r:X} invalid mode {t:X}", "invalid output mode"

    cpu.output.append(text)
    return f"OUT R{r:X} as {mode}", f"output: {text}"


def parse_args(args):
    filename = None
    trace = False
    start = 0
    i = 0

    while i < len(args):
        arg = args[i]

        if arg == "--trace":
            trace = True
            i = i + 1
        elif arg == "--start":
            if i + 1 >= len(args):
                return None, False, 0, "missing value after --start"
            start_str = args[i + 1]
            if len(start_str) != 2 or not is_hex(start_str):
                return None, False, 0, f"invalid start address '{start_str}'"
            start = int(start_str, 16)
            i = i + 2
        elif arg.startswith("--"):
            return None, False, 0, f"unknown option '{arg}'"
        else:
            if filename is not None:
                return None, False, 0, f"unexpected argument '{arg}'"
            filename = arg
            i = i + 1

    if filename is None:
        return None, False, 0, "usage: python vole.py program.txt [--trace] [--start XY]"

    return filename, trace, start, None


def print_load_errors(errors):
    print("LOAD ERRORS:")
    for err in errors:
        print(f"  {err}")
    print(f"{len(errors)} error(s) found. Program not run.")


def main():
    filename, trace, start, error = parse_args(sys.argv[1:])
    if error is not None:
        print(error)
        return

    memory = Memory()
    errors = load_program(memory, filename)
    if len(errors) > 0:
        print_load_errors(errors)
        return

    # İşlem kodu -> o komutu çalıştıracak fonksiyon
    handlers = {
        1: op_load_memory,
        2: op_load_value,
        3: op_store,
        6: float8.handle_addf,
        0xD: op_load_indirect,
        0xE: op_store_indirect,
        0xF: op_output,
    }

    cpu = CPU(memory, start, handlers)
    cpu.run(trace)

    print("OUTPUT:")
    for item in cpu.output:
        print(f"  {item}")

    if trace:
        print("TRACE:")
        print("  STEP PC IR    INSTRUCTION            EFFECT")
        for line in cpu.trace_lines:
            print(line)

    stop_message = f"{cpu.stop_reason} at PC={cpu.last_pc:02X} after {cpu.steps} steps"
    print_final_state(stop_message, cpu.registers, memory)


if __name__ == "__main__":
    main()
