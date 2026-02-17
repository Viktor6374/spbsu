import cv2
import numpy as np


"""
Перед запуском необходимо выполнить:
 pip install opencv-python numpy
"""


class SeasonConverter:

    def __init__(self):
        """
        Инициализация диапазонов цветов в HSV.
        """

        # Диапазон зеленых оттенков (листва летом)
        self.green_lower = np.array([35, 40, 40])
        self.green_upper = np.array([85, 255, 255])

        # Диапазон желто-оранжевых оттенков (листва осенью)
        self.autumn_lower = np.array([5, 40, 40])
        self.autumn_upper = np.array([35, 255, 255])

    @staticmethod
    def load_image(path: str):
        """
        Загружает изображение с диска.

        cv2.imread читает изображение в формате BGR.
        """

        image = cv2.imread(path)

        # Проверка успешности загрузки
        if image is None:
            raise Exception(f"Не удалось загрузить изображение: {path}")

        return image

    @staticmethod
    def create_mask(hsv_image, lower, upper):
        """
        Создает бинарную маску для выделения областей изображения
        с цветами в заданном диапазоне HSV.
        """

        # inRange создает маску:
        # 255 если цвет внутри диапазона
        # 0 если вне диапазона
        mask = cv2.inRange(hsv_image, lower, upper)

        return mask

    @staticmethod
    def shift_hue(hsv_image, mask, target_hue):
        """
        Изменяет оттенок (Hue) пикселей, принадлежащих маске.
        """

        # Создаем копию изображения
        hsv_modified = hsv_image.copy()

        # Разделяем каналы
        hue = hsv_modified[:, :, 0]
        saturation = hsv_modified[:, :, 1]
        value = hsv_modified[:, :, 2]

        # Изменяем hue только там, где mask > 0
        hue[mask > 0] = target_hue

        # Записываем обратно
        hsv_modified[:, :, 0] = hue
        hsv_modified[:, :, 1] = saturation
        hsv_modified[:, :, 2] = value

        return hsv_modified

    def autumn_to_summer(self, image):
        """
        Преобразует осеннее изображение в летнее.

        Алгоритм:
        1. BGR -> HSV
        2. Найти осенние цвета
        3. Изменить их на зеленые
        4. HSV -> BGR
        """

        # Перевод изображения в HSV
        hsv = cv2.cvtColor(image, cv2.COLOR_BGR2HSV)

        # Создание маски осенних цветов
        mask = self.create_mask(
            hsv,
            self.autumn_lower,
            self.autumn_upper
        )

        # Зеленый оттенок ≈ 60
        hsv_modified = self.shift_hue(
            hsv,
            mask,
            target_hue=60
        )

        # Перевод обратно в BGR
        result = cv2.cvtColor(hsv_modified, cv2.COLOR_HSV2BGR)

        return result

    def summer_to_autumn(self, image):
        """
        Преобразует летнее изображение в осеннее.

        Алгоритм:
        1. BGR -> HSV
        2. Найти зеленые области
        3. Изменить их на оранжевые
        4. HSV -> BGR
        """

        hsv = cv2.cvtColor(image, cv2.COLOR_BGR2HSV)

        # Маска зеленых областей
        mask = self.create_mask(
            hsv,
            self.green_lower,
            self.green_upper
        )

        # Оранжевый оттенок ≈ 20
        hsv_modified = self.shift_hue(
            hsv,
            mask,
            target_hue=20
        )

        result = cv2.cvtColor(hsv_modified, cv2.COLOR_HSV2BGR)

        return result

    @staticmethod
    def save_image(image, path):
        """
        Сохраняет изображение на диск.
        """

        cv2.imwrite(path, image)


def main():
    converter = SeasonConverter()
    autumn_image = converter.load_image("Photo1.jpg")

    summer_result = converter.autumn_to_summer(autumn_image)

    converter.save_image(summer_result, "Summer.jpg")
    summer_image = converter.load_image("Photo2.jpg")

    autumn_result = converter.summer_to_autumn(summer_image)

    converter.save_image(autumn_result, "Autumn.jpg")


if __name__ == "__main__":
    main()