import sys
import os
import tempfile
import multiprocessing


# Размер IPv6-адреса в байтах (128 бит = 16 байт)
IPV6_BYTE_LENGTH = 16

# Количество групп в канонической форме IPv6
IPV6_GROUP_COUNT = 8

# Размер одной группы IPv6 в байтах (16 бит = 2 байта)
IPV6_GROUP_BYTE_LENGTH = 2

# Количество временных файлов (должно быть степенью двойки для лучшего распределения)
TEMP_FILE_COUNT = 256

# Размер буфера чтения/записи файлов (4 MB)
FILE_BUFFER_SIZE = 4 * 1024 * 1024

# Размер блока чтения бинарных адресов (сколько адресов читаем за раз)
ADDRESSES_PER_READ = 65536

# Размер блока чтения в байтах
READ_BLOCK_SIZE = IPV6_BYTE_LENGTH * ADDRESSES_PER_READ


def ipv6_to_bytes(ip_string: str) -> bytes:
    """
    Преобразует IPv6-адрес в каноническое бинарное представление (16 байт).

    Выполняет:
    - перевод в нижний регистр
    - раскрытие ::
    - дополнение групп нулями
    - преобразование в 16 байт

    Это представление используется для:
    - экономии памяти
    - ускорения сравнения
    - ускорения хеширования
    """

    ip_string = ip_string.strip().lower()

    # Проверяем наличие сокращенной формы "::"
    if "::" in ip_string:

        left_part, right_part = ip_string.split("::")

        left_groups = left_part.split(":") if left_part else []
        right_groups = right_part.split(":") if right_part else []

        # Сколько групп нулей нужно вставить
        missing_groups = IPV6_GROUP_COUNT - (len(left_groups) + len(right_groups))

        groups = left_groups + (["0"] * missing_groups) + right_groups

    else:
        groups = ip_string.split(":")

    result = bytearray(IPV6_BYTE_LENGTH)
    byte_index = 0
    for group in groups:
        value = int(group, 16)
        # Старший байт
        result[byte_index] = (value >> 8) & 0xFF
        # Младший байт
        result[byte_index + 1] = value & 0xFF
        byte_index += IPV6_GROUP_BYTE_LENGTH
    return bytes(result)


def split_input_file(input_path: str, temp_dir: str) -> list:
    """
    Разбивает входной файл на несколько временных файлов.

    Каждый IPv6 адрес:
    - переводится в бинарный вид
    - хешируется
    - записывается в соответствующий временный файл

    Это гарантирует, что одинаковые адреса окажутся в одном файле.
    """

    temp_paths = []
    temp_handles = []

    # Создаем временные файлы
    for i in range(TEMP_FILE_COUNT):
        path = os.path.join(temp_dir, f"chunk_{i}.bin")
        handle = open(path, "wb", buffering=FILE_BUFFER_SIZE)
        temp_paths.append(path)
        temp_handles.append(handle)

    with open(input_path, "r", buffering=FILE_BUFFER_SIZE) as input_file:
        for line in input_file:
            addr_bytes = ipv6_to_bytes(line)
            h = hash(addr_bytes)
            index = h % TEMP_FILE_COUNT
            temp_handles[index].write(addr_bytes)

    for handle in temp_handles:
        handle.close()

    return temp_paths


def count_unique_in_chunk(file_path: str) -> int:
    """
    Подсчитывает количество уникальных IPv6 адресов в одном временном файле.
    """

    unique = set()

    with open(file_path, "rb", buffering=FILE_BUFFER_SIZE) as file:
        while True:
            block = file.read(READ_BLOCK_SIZE)
            if not block:
                break

            # Разбиваем блок на адреса по 16 байт
            for offset in range(0, len(block), IPV6_BYTE_LENGTH):
                addr = block[offset:offset + IPV6_BYTE_LENGTH]
                unique.add(addr)
    return len(unique)


def count_unique_ipv6(input_path: str, output_path: str):
    """
    Выполняет полный алгоритм:

    1. Разбивает входной файл
    2. Параллельно считает уникальные адреса
    3. Суммирует результат
    """

    # Создаем временную директорию
    with tempfile.TemporaryDirectory() as temp_dir:
        # Этап 1
        temp_files = split_input_file(input_path, temp_dir)
        # Этап 2 (параллельный)
        with multiprocessing.Pool() as pool:
            counts = pool.map(count_unique_in_chunk, temp_files)
        total_unique = sum(counts)

    # Записываем результат
    with open(output_path, "w") as output_file:
        output_file.write(str(total_unique))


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