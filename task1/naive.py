import sys

BUFFER_SIZE = 1024*1024


def ipv6_to_bytes(ip: str) -> bytes:
    """
    Преобразует IPv6 в каноническое бинарное представление (16 байт).
    """

    ip = ip.strip().lower()

    # Разделение по ::
    if "::" in ip:
        left, right = ip.split("::")
        left_parts = left.split(":") if left else []
        right_parts = right.split(":") if right else []

        missing = 8 - (len(left_parts) + len(right_parts))
        parts = left_parts + (["0"] * missing) + right_parts
    else:
        parts = ip.split(":")

    # Преобразование в bytes
    result = bytearray()

    for part in parts:
        value = int(part, 16)
        result.append(value >> 8)
        result.append(value & 0xff)

    return bytes(result)


def count_unique_ipv6(input_path: str, output_path: str):
    """
    Подсчет уникальных ip адресов с использованием структуры set
    """
    unique = set()

    with open(input_path, "r", buffering=BUFFER_SIZE) as f:
        for line in f:
            addr_bytes = ipv6_to_bytes(line)
            unique.add(addr_bytes)

    with open(output_path, "w") as out:
        out.write(str(len(unique)))


def get_paths():
    """
    Получает пути к файлам input и output
    """
    if len(sys.argv) >= 3:
        return sys.argv[1], sys.argv[2]

    # читаем из stdin
    data = sys.stdin.readline().strip()
    parts = data.split()

    if len(parts) != 2:
        print("Expected input_path and output_path")
        sys.exit(1)

    return parts[0], parts[1]


def main():
    input_path, output_path = get_paths()
    count_unique_ipv6(input_path, output_path)


if __name__ == "__main__":
    main()