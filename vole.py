# vole.py
# Vole simülatörünün ana dosyası: komut satırını okur,
# programı çalıştırır ve sonuçları yazdırır.

from memory import Memory, load_program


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