import os
import re
import spacy
import dateparser
from copy import copy
from datetime import datetime
from num2words import num2words
from word2number import w2n


class DataExtractor:
    def __init__(self, file_path, region):
        """
        Этот класс ищет все даты в тексте.

        :param file_path: str, путь к файлу
        :param region: str, "eur", "usa", "international"
        """
        self.file_path = file_path
        self.text_data = self.load_data()
        self.region = region
        self.all_dates = self.find_date()

    def _validate_file_path(
        self,
    ):
        # проверяем корректность пути и является ли файл файлом
        if not os.path.exists(self.file_path):
            raise FileNotFoundError(f"Такого файла не существует")
        if not os.path.isfile(self.file_path):
            raise FileNotFoundError(f"Это не файл")

    def load_data(self):  # загружаем данные
        self._validate_file_path()  # проверяем корректность пути при загрузке данных
        with open(self.file_path, "r", encoding="utf-8") as f:
            text_data = f.read()
        return text_data

    def find_date_regex(self):
        """
        Эта функция ищет все даты форматов:
        23 September 2022
        23rd of September, 2022
        23 September
        23rd Sep 22
        September the 23rd, 2022
        Jul 01 21
        23/0

        Опциональны запятая между месяцем и годом при буквенном наборе, сам год,
        плавающий ноль, а также суффиксы порядковых числительных и артикль
        "the". Месяц может стоять как до, так и после дня.
        Функция поддерживает разные форматы написания дат, принятые в разных
        странах:
        "eur" — европейский формат (DD/MM/YYYY),
        "usa" — американский формат (MM/DD/YYYY),
        "international" — международный формат (YYYY/MM/DD).

        Соответствующие аргументы передаются при инициализации экземпляра.


        :return: Список всех дат, соответствующих формату
        """

        pattern = r"""
            \b(
            #(D)D (of) Month, (YY)YY
            (?:0?[1-9]|[12][0-9]|3[01])         #день
            (?:st|nd|rd|th)?
            ,?\s*
            (?:\s+of\s+)?
            (?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Sept|Oct|Nov|Dec|
              January|February|March|April|May|June|July|August|
              September|October|November|December)
            .?
            ,?\s*
            (?:(\d{2}|\d{4}))?
            |#Month (the) DD (YY)YY
            (?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Sept|Oct|Nov|Dec|
              January|February|March|April|May|June|July|August|
              September|October|November|December)
            .?
            ,?\s*
            (\s+the\s+)?
            (?:0?[1-9]|[12][0-9]|3[01])
            (?:st|nd|rd|th)?
            ,?\s*
            (?:(\d{2}|\d{4}))?
        """

        if self.region.lower() == "eur":
            pattern += r"""
                |# (D)D.MM.(YY)YY  или  (D)D/MM/(YY)YY
                (?:0?[1-9]|[12][0-9]|3[01])        # день
                [/.-]
                (?:0?[1-9]|1[0-2])                 # месяц
                [/.-]
                (?:\d{2}|\d{4})                    # год
                )\b
            """

        elif self.region.lower() == "usa":
            pattern += r"""
                |# (M)M.(D)D.(YY)YY  или  (M)M/DD/(YY)YY
                (?:0?[1-9]|1[0-2])                 # месяц
                [/.-]
                (?:0?[1-9]|[12][0-9]|3[01])        # день
                [/.-]
                (?:\d{2}|\d{4})                    # год
                )\b
            """

        elif self.region.lower() == "international":
            pattern += r"""
                |# YYYY.MM.DD
                (?:\d{2}|\d{4})                    # год
                [/.-]
                (?:0?[1-9]|1[0-2])                 # месяц
                [/.-]
                (?:0?[1-9]|[12][0-9]|3[01])        # день
                )\b
            """

        dates_reg = []
        for m in re.finditer(pattern, self.text_data, re.IGNORECASE | re.VERBOSE):
            dates_reg.append(m.group(0))

        return dates_reg

    def find_date_ner(self):
        """
        Эта функция ищет все годы, которые написаны цифрами или текстом
        Например:
            in one thousand nine hundred and eighteen
            in 1918
            the year nine hundred and one
            the year 1918

        :return: Список годов в цифрах и буквенном формате
        """
        textual_dates = []

        nlp = spacy.load("en_core_web_sm") # предварительно обрабатываем текст
        # через spaCy, чтобы избежать совпадений с обычными числительными
        text_analyse = nlp(self.text_data)

        dates_ner = []

        for ent in text_analyse.ents:
            if ent.label_ == "DATE":
                dates_ner.append(ent.text)

        years = []

        for year in range(100, 4001):
            text = "in " + num2words(year)
            years.append(text)

        years.sort(key=lambda x: -len(x)) # сортируем список, чтобы
        # даты вытаскивались полностью

        # убираем выражения "in two hundred years", обозначающие будущее время
        pattern = r"\b(" + "|".join(map(re.escape, years)) + r")\b"
        regex = re.compile(pattern, re.IGNORECASE)
        matches = list(regex.finditer(self.text_data))
        in_matches = []

        for m in matches:
            end_pos = m.end()
            following_text = self.text_data[
                end_pos:
            ].lstrip()  # убираем пробелы перед следующим словом
            if not following_text.lower().startswith("years"):
                in_matches.append(m)

        for m in in_matches:
            textual_dates.append(m)

        # годы до тысячи (и не только)
        the_year_str = []
        for date in dates_ner:
            if "the year " in date.lower():
                the_year_str.append(date)

        for date in the_year_str:
            for year in years:
                if year[:3] in date:
                    textual_dates.append(date)

        # годы в тексте без слов
        years_num = []
        for year in range(100, 4001):
            years_num.append(year)
        for date in dates_ner:
            for year in years_num:
                if str(date) == str(year):
                    textual_dates.append(date)
        return textual_dates

    def find_date(self):
        """
        Эта функция вызывает функции поиска полных дат и только годов.

        :return: Список всех дат в ненормализованном формате
        """
        # объединить и сделать так, чтобы даты не повторялись
        return list(set.union(set(self.find_date_regex()), set(self.find_date_ner())))

    def normalize_date_num(self, index: int):
        """
        Эта функция приводит все численные даты
        (D.MM.YYYY
        MM/DD/YYYY
        YYYY-MM-DD)
        к формату MM/DD/YYYY.


        :param index: int, индекс даты в исходном списке self.all_dates
        :return: Дату и заменяем неизвестные параметры на XX/XX/XXXX
        """

        date_str = self.all_dates[index]
        # сначала цифры
        # полная дата
        if re.fullmatch(r"\d{2}[/.-]\d{2}[/.-]\d{4}", date_str):
            if self.region == "eur":
                return f"{date_str[3]}{date_str[4]}/{date_str[0]}{date_str[1]}/{date_str[6]}{date_str[7]}{date_str[8]}{date_str[9]}"
            elif self.region == "usa":  # приводим к обычному формату
                return date_str
            elif self.region == "international":  # приводим к обычному формату
                return f"{date_str[5]}{date_str[6]}/{date_str[8]}{date_str[9]}/{date_str[0]}{date_str[1]}{date_str[2]}{date_str[3]}"

        # только год
        if re.fullmatch(r"\d{4}", date_str):
            self.all_dates[index] = ""
            return f"XX/XX/{date_str}"

        # только день и месяц
        if re.fullmatch(r"\d{2}[/.-]\d{2}", date_str):
            if self.region == "eur":
                self.all_dates[index] = ""
                return f"{date_str[3]}{date_str[4]}/{date_str[0]}{date_str[1]}/XXXX"
            if self.region == "usa":
                self.all_dates[index] = ""
                return f"{date_str[0]}{date_str[1]}/{date_str[3]}{date_str[4]}/XXXX"

        # если в годе только две цифры. учитываем только eur и usa, меняем на 19, потому что сокращают в основном это
        if re.fullmatch(r"\d{2}[/.-]\d{2}[/.-]\d{2}", date_str):
            if self.region == "eur":
                self.all_dates[index] = ""
                return f"{date_str[3]}{date_str[4]}/{date_str[0]}{date_str[1]}/19{date_str[6]}{date_str[7]}"
            if self.region == "usa":
                self.all_dates[index] = ""
                return f"{date_str[0]}{date_str[1]}/{date_str[3]}{date_str[4]}/19{date_str[6]}{date_str[7]}"

        # если в годе только две цифры и в начале даты плавающий 0
        if re.fullmatch(r"\d{1}[/.-]\d{2}[/.-]\d{2}", date_str):
            if self.region == "eur":
                self.all_dates[index] = ""
                return f"{date_str[2]}{date_str[3]}/0{date_str[0]}/19{date_str[5]}{date_str[6]}"
            if self.region == "usa":
                self.all_dates[index] = ""
                return f"0{date_str[0]}/{date_str[2]}{date_str[3]}/19{date_str[5]}{date_str[6]}"

        # если в годе только две цифры и во втором блоке плавающий 0
        if re.fullmatch(r"\d{2}[/.-]\d{1}[/.-]\d{2}", date_str):
            if self.region == "eur":
                self.all_dates[index] = ""
                return f"0{date_str[3]}/{date_str[0]}{date_str[1]}/19{date_str[5]}{date_str[6]}"
            if self.region == "usa":
                self.all_dates[index] = ""
                return f"0{date_str[0]}/{date_str[2]}{date_str[3]}/19{date_str[5]}{date_str[6]}"

        # если в годе только две цифры, а в дне и месяце плавающий 0
        if re.fullmatch(r"\d{1}[/.-]\d{1}[/.-]\d{2}", date_str):
            if self.region == "eur":
                self.all_dates[index] = ""
                return f"0{date_str[2]}/0{date_str[0]}/19{date_str[4]}{date_str[5]}"
            if self.region == "usa":
                self.all_dates[index] = ""
                return f"0{date_str[0]}/0{date_str[2]}/19{date_str[4]}{date_str[5]}"

        # если в годе четыре цифры, а в первом блоке плавающий 0
        if re.fullmatch(r"\d{1}[/.-]\d{2}[/.-]\d{4}", date_str):
            if self.region == "eur":
                self.all_dates[index] = ""
                return f"{date_str[2]}{date_str[3]}/0{date_str[0]}/{date_str[5]}{date_str[6]}{date_str[7]}{date_str[8]}"

            if self.region == "usa":
                self.all_dates[index] = ""
                return f"0{date_str[0]}/{date_str[2]}{date_str[3]}/{date_str[5]}{date_str[6]}{date_str[7]}{date_str[8]}"

        # если в годе четыре цифры, а во втором блоке плавающий 0
        if re.fullmatch(r"\d{2}[/.-]\d{1}[/.-]\d{4}", date_str):
            if self.region == "usa":
                self.all_dates[index] = ""
                return f"{date_str[0]}{date_str[1]}/0{date_str[3]}/{date_str[5]}{date_str[6]}{date_str[7]}{date_str[8]}"
            if self.region == "eur":
                self.all_dates[index] = ""
                return f"0{date_str[3]}/{date_str[0]}{date_str[1]}/{date_str[5]}{date_str[6]}{date_str[7]}{date_str[8]}"

        # если в годе четыре цифры, а в дне и месяце плавающий 0
        if re.fullmatch(r"\d{1}[/.-]\d{1}[/.-]\d{4}", date_str):
            if self.region == "usa":
                self.all_dates[index] = ""
                return f"0{date_str[0]}/0{date_str[2]}/{date_str[4]}{date_str[5]}{date_str[6]}{date_str[7]}"
            if self.region == "eur":
                self.all_dates[index] = ""
                return f"0{date_str[2]}/0{date_str[0]}/{date_str[4]}{date_str[5]}{date_str[6]}{date_str[7]}"

    def normalize_dates_num(self):
        """
        Эта функция запускает функцию изменения дат и проходится по исходному
        списку, создавая новый с нормализованными датами.

        :return: Список дат в формате MM/DD/YYYY
        """
        normalized_num = set()
        for i in range(len(self.all_dates)):
            norm_date = self.normalize_date_num(i)
            if norm_date:
                normalized_num.add(norm_date)
        return normalized_num

    def normalize_date_num_and_text(self, index: int):
        """
        Эта функция приводит все даты, содержащие буквы и цифры
        (Dth Month Year,
        Month Dth, Year,
        Month Dth...)
        к формату MM/DD/YYYY.


        :param index: int, индекс даты в исходном списке self.all_dates
        :return: Дату и заменяем неизвестные параметры на XX/XX/XXXX
        """
        date_str = self.all_dates[index]
        dt = dateparser.parse(date_str)

        if not dt:
            # проверяем, дата ли перед нами, если нет — возвращаем None
            return None

        has_year = re.search(r"\b\d{4}\b|\b\d{2}\b", date_str)

        day = f"{dt.day:02d}"
        month = f"{dt.month:02d}"

        if has_year:
            year = dt.year
            normalized_date_num_and_text = f"{month}/{day}/{year:04d}"
        else:
            normalized_date_num_and_text = f"{month}/{day}/XXXX"

        # убираем дату из исходного списка, если ее удалось нормализовать
        self.all_dates[index] = ""
        return normalized_date_num_and_text

    def normalize_dates_num_and_text(self):
        """
        Эта функция запускает функцию изменения численно-буквенных дат
        и проходится по исходному списку, создавая новый с
        нормализованными датами.

        :return: Список дат в формате MM/DD/YYYY
        """

        normalized_num_and_text = []
        for i in range(len(self.all_dates)):
            if self.all_dates[i]:
                norm = self.normalize_date_num_and_text(i)
                if norm:
                    normalized_num_and_text.append(norm)
        return normalized_num_and_text

    def normalize_date_text(self, index: int):
        """
        Эта функция переводит все числа в текст.


        :param index: int, индекс даты в исходном списке self.all_dates
        :return: Год в числовом формате
        """
        date_str = self.all_dates[index]
        number = w2n.word_to_num(date_str)
        self.all_dates[index] = ""
        return number

    def normalize_dates_text(self):
        """
        Эта функция приводит все годы к формату XX/XX/YYYY.

        :return: Год с неизвестными параметрами XX/XX/
        """
        normalized_text = []
        for i in range(len(self.all_dates)):
            if self.all_dates[i]:
                try:
                    norm = self.normalize_date_text(i)
                    if norm:
                        if len(str(norm)) == 1:
                                normalized_text.append(f"XX/XX/000{norm}")
                        if len(str(norm)) == 2:
                            normalized_text.append(f"XX/XX/00{norm}")
                        if len(str(norm)) == 3:
                            normalized_text.append(f"XX/XX/0{norm}")
                        if len(str(norm)) == 4:
                            normalized_text.append(f"XX/XX/{norm}")
                except ValueError:
                    pass

        return normalized_text

    @staticmethod
    def if_date_exist(normalized_dates: list):
        """
        Эта функция проверяет, существует ли дата. Отсеивает все варианты типа:
        31.06.2003, 31.02.1987.

        Также отсеивает все даты с неизвестной информацией:
        XX.06.2003, 31.06.XXXX

        :param normalized_dates: list, все нормализованные даты формата MM/DD/YYYY
        :return: список только существующих дат
        """
        existing_dates = []
        for date in normalized_dates:
            if "X" not in date:
                try:
                    datetime.strptime(date, "%m/%d/%Y")
                    existing_dates.append(date)
                except ValueError:
                    pass
        return existing_dates

    def get_all_dates(self):
        """
        Эта функция возвращает все даты из текста в формате MM/DD/YYYY
        с сохранением дат с частично неизвестной информацией
        (XX.06.2003, 31.06.XXXX).


        :return: Список дат формата MM/DD/YYYY
        """
        # сохраняем список, чтобы вызывать
        # функцию, которая возвращает только существующие даты
        copy_dates = copy(self.all_dates)

        normalized_nums = list(self.normalize_dates_num())
        normalized_nums_and_t = self.normalize_dates_num_and_text()
        normalized_text = self.normalize_dates_text()
        normalized_all = set(normalized_nums + normalized_nums_and_t + normalized_text)
        self.all_dates = copy(copy_dates)

        return normalized_all

    def get_true_dates(self):
        """
        Эта функция возвращает только полные существующие даты формата
        MM/DD/YYYY.

        :return: Список полных существующих дат формата DD/MM/YYYY
        """
        all_normalized_dates = self.get_all_dates()
        normalized_existing_dates = set(self.if_date_exist(list(all_normalized_dates)))
        return normalized_existing_dates

if __name__ == '__main__':
    date_extractor = DataExtractor("./content/history.txt", "eur")
    print(f"Список всех дат в тексте:\n{date_extractor.get_all_dates()}\n")
    print(f"Список всех полных и существующих дат:\n{date_extractor.get_true_dates()}")
