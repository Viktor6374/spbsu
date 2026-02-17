import pandas as pd
import re
import os
import subprocess
import sys
import shutil

"""
Перед запуском необходимо выполнить:
 sudo apt update
 sudo apt install p7zip-full wget
 pip install pandas openpyxl xlsxwriter
"""

INPUT_FILE = 'input.xlsx'
OUTPUT_FILE = 'result_deanonymized.xlsx'
HASHES_FILE = 'target_hashes.txt'
HASHCAT_URL = "https://github.com/hashcat/hashcat/releases/download/v6.2.6/hashcat-6.2.6.7z"
HASHCAT_DIR = "hashcat-6.2.6"
HASHCAT_BIN = f"./{HASHCAT_DIR}/hashcat.bin"
POTFILE = f"./{HASHCAT_DIR}/hashcat.potfile"

# Популярные домены для авто-подбора ключа
COMMON_DOMAINS = {'com', 'ru', 'net', 'org', 'biz', 'info', 'gov', 'edu', 'uk', 'de'}


class DataDecryptor:
    def __init__(self, input_path):
        self.input_path = input_path
        self.df = None
        self.found_phones = {}  # Словарь {hash: phone_number}

    def load_data(self):
        """
        Чтение данных с поддержкой CSV и Excel.
        """
        print(f"[1/5] Чтение файла {self.input_path}...")
        try:
            self.df = pd.read_excel(self.input_path)
        except ValueError:
            self.df = pd.read_csv(self.input_path)

        # Нормализация имен колонок (убираем лишние пробелы)
        self.df.columns = [c.strip() for c in self.df.columns]

    def _caesar_shift(self, text, shift):
        """
        Применяет сдвиг Цезаря к русскому и английскому тексту.
        """

        ru_alpha = "абвгдежзийклмнопрстуфхцчшщъыьэюя"
        en_alpha = "abcdefghijklmnopqrstuvwxyz"
        result = []

        for char in text:
            is_upper = char.isupper()
            low_char = char.lower()

            if low_char in ru_alpha:
                idx = ru_alpha.find(low_char)
                # Дешифровка: сдвиг влево (idx - shift)
                new_idx = (idx - shift) % len(ru_alpha)
                res = ru_alpha[new_idx]
                result.append(res.upper() if is_upper else res)
            elif low_char in en_alpha:
                idx = en_alpha.find(low_char)
                new_idx = (idx - shift) % len(en_alpha)
                res = en_alpha[new_idx]
                result.append(res.upper() if is_upper else res)
            else:
                result.append(char)
        return "".join(result)

    def solve_text_cipher(self):
        """
        Этап 1: Подбор ключа по домену email и дешифровка текста.
        """
        print("[2/5] Подбор ключей шифрования и дешифровка текстов...")

        decrypted_emails = []
        decrypted_addresses = []
        keys = []
        clean_hashes = []

        for _, row in self.df.iterrows():
            # Получаем сырые данные
            raw_phone = str(row.get('Телефон', ''))
            raw_email = str(row.get('email', ''))
            raw_addr = str(row.get('Адрес', ''))

            # 1. Очистка хеша телефона от
            # Регулярка удаляет всё, что в квадратных скобках
            clean_hash = re.sub(r'\[.*?\]', '', raw_phone).strip()
            clean_hashes.append(clean_hash)

            # 2. Подбор ключа (Brute-force TLD)
            domain_part = raw_email.split('.')[-1] if '.' in raw_email else ""
            detected_key = 0

            # Пробуем все сдвиги от 0 до 32
            for shift in range(33):
                dec_domain = self._caesar_shift(domain_part, shift)
                if dec_domain in COMMON_DOMAINS:
                    detected_key = shift
                    break

            keys.append(detected_key)
            decrypted_emails.append(self._caesar_shift(raw_email, detected_key))
            decrypted_addresses.append(self._caesar_shift(raw_addr, detected_key))

        # Сохраняем промежуточные результаты в DataFrame
        self.df['Clean_Hash'] = clean_hashes
        self.df['Decrypted_Email'] = decrypted_emails
        self.df['Decrypted_Address'] = decrypted_addresses
        self.df['Encryption_Key'] = keys

    def setup_hashcat(self):
        """
        Скачивает и распаковывает Hashcat, если его нет.
        """
        if os.path.exists(HASHCAT_BIN):
            return

        print("[3/5] Hashcat не найден. Скачивание и установка...")
        # Скачивание
        subprocess.run(["wget", "-q", HASHCAT_URL, "-O", "hashcat.7z"], check=True)
        # Распаковка (требует p7zip-full)
        subprocess.run(["7z", "x", "hashcat.7z", "-y"], stdout=subprocess.DEVNULL)

        # Даем права на исполнение
        os.chmod(HASHCAT_BIN, 0o755)
        print("Hashcat установлен.")

    def crack_hashes_gpu(self):
        """
        Этап 2: Взлом хешей с помощью GPU через Hashcat.
        """
        print("[4/5] Запуск GPU-взлома хешей (Hashcat)...")

        # 1. Записываем уникальные хеши в файл
        unique_hashes = self.df['Clean_Hash'].unique()
        # Фильтруем пустые и некорректные строки (SHA1 = 40 chars)
        valid_hashes = [h for h in unique_hashes if len(h) == 40]

        with open(HASHES_FILE, 'w') as f:
            f.write('\n'.join(valid_hashes))

        # 2. Формируем команду Hashcat
        # -m 100: SHA1
        # -a 3: Brute-force
        # -w 3: High workload (для скорости)
        # --potfile-disable: чтобы читать результат напрямую

        masks = [
            "79?d?d?d?d?d?d?d?d?d",  # 79xxxxxxxxx
            "89?d?d?d?d?d?d?d?d?d",  # 89xxxxxxxxx
            "+79?d?d?d?d?d?d?d?d?d"  # +79xxxxxxxxx
        ]

        for mask in masks:
            print(f"   >>> Перебор маски: {mask}")
            cmd = [
                HASHCAT_BIN,
                "-m", "100",
                "-a", "3",
                "-w", "3",
                "--status",  # Показывать статус
                HASHES_FILE,
                mask
            ]

            # Запускаем процесс. subprocess.run будет ждать завершения.
            try:
                subprocess.run(cmd, check=False)  # check=False, т.к. hashcat возвращает разные коды выхода
            except FileNotFoundError:
                print("ОШИБКА: Hashcat не запустился. Проверьте драйверы/права.")
                return

        # 3. Чтение результатов из potfile (формат: hash:password)
        if os.path.exists(POTFILE):
            with open(POTFILE, 'r') as f:
                for line in f:
                    parts = line.strip().split(':')
                    if len(parts) >= 2:
                        self.found_phones[parts[0]] = parts[1]
            print(f"   >>> Взломано: {len(self.found_phones)} из {len(valid_hashes)}")
        else:
            print("   >>> Potfile пуст или не создан.")

    def save_results(self):
        """
        Сборка итогового файла.
        """
        print(f"[5/5] Сохранение результатов в {OUTPUT_FILE}...")

        final_data = []
        for _, row in self.df.iterrows():
            h_val = row['Clean_Hash']
            # Если телефон найден в базе взломанных - подставляем, иначе оставляем хеш
            phone_decrypted = self.found_phones.get(h_val, h_val)

            final_data.append({
                'Телефон (Деобезличенный)': phone_decrypted,
                'Email': row['Decrypted_Email'],
                'Адрес': row['Decrypted_Address'],
                'Ключ шифрования': row['Encryption_Key']
            })

        res_df = pd.DataFrame(final_data)
        res_df.to_excel(OUTPUT_FILE, index=False)
        print("Готово!")


def main():
    # Проверка наличия 7z для распаковки
    if shutil.which('7z') is None:
        print("ОШИБКА: Не установлен архиватор 7z.")
        sys.exit(1)

    solver = DataDecryptor(INPUT_FILE)
    solver.load_data()
    solver.solve_text_cipher()
    solver.setup_hashcat()
    solver.crack_hashes_gpu()
    solver.save_results()


if __name__ == "__main__":
    main()