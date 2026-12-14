# /// script
# dependencies = ["python-pptx>=1.0", "pillow", "matplotlib", "pandas<3"]
# ///
"""Презентація МКР (команда №7). Числа беруться з results/ після запуску ноутбука. Запуск: uv run build_slides.py
Доповідачі: Єгор (слайди 1-6), Софія (7-9), Кіріл (10-13)."""
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd
from PIL import Image
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_CONNECTOR, MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.oxml.ns import qn
from pptx.util import Emu, Pt

DECK = "Група7_ОНМД_МКР_Amazon_PySpark.pptx"  # also the template: python-pptx's own one does not open in Keynote
BG, CARD, RAISED, LINE = "F7F4EE", "FDFBF7", "E9E2D6", "DDD5C8"
INK, SOFT, MUTED = "1F1B16", "5E554A", "7B7266"
NEG, POS = (200, 67, 58), (62, 142, 90)  # only for negative / positive
HEAD, BODY = "Georgia", "Arial"
LEFT, WIDTH = 80, 1120  # slide is 1280 x 720 units


def one_line(text, size, width):
    """Georgia must fit on one line, otherwise the title runs into the content."""
    from PIL import ImageFont
    try:
        return ImageFont.truetype("Georgia.ttf", size * 4).getlength(text) / 3 <= width
    except OSError:  # font not installed here
        return True


def hexa(c):
    return c if isinstance(c, str) else "%02X%02X%02X" % c


def tint(w, scale=1.35):
    """Word background: the stronger the model weight, the denser the colour, as in the app."""
    a = min(abs(w) / scale, 1) * 0.6
    base = (247, 244, 238)
    return tuple(round(b + (c - b) * a) for b, c in zip(base, POS if w > 0 else NEG))


def px(v):
    return Emu(round(v * 9525))


class Slide:
    def __init__(self, prs, layout, notes, stage=None, title=None):
        self.s = prs.slides.add_slide(layout)
        for ph in list(self.s.placeholders):
            ph._element.getparent().remove(ph._element)
        self.s.background.fill.solid()
        self.s.background.fill.fore_color.rgb = RGBColor.from_string(BG)
        self.s.notes_slide.notes_text_frame.text = notes
        n, self.dy = len(prs.slides), 0
        if n > 1:
            self.text(LEFT + WIDTH - 60, 668, 60, 20, str(n), 12, MUTED, align="r")
        self.dy = 24 if title else 0
        if stage:
            self.text(LEFT, 44, 800, 24, stage, 14, MUTED)
        if title:
            assert one_line(title, 32, WIDTH), title
            self.text(LEFT, 70, WIDTH, 60, title, 32, INK, font=HEAD)

    def text(self, x, y, w, h, lines, size=18, color=INK, bold=False, font=BODY, align="l", gap=8, anchor="t"):
        tf = self.s.shapes.add_textbox(px(x), px(y + self.dy), px(w), px(h)).text_frame
        self._fill(tf, lines, size, color, bold, font, align, gap, anchor)

    def _fill(self, tf, lines, size, color, bold, font, align, gap, anchor):
        tf.word_wrap = True
        tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
        tf.vertical_anchor = {"t": MSO_ANCHOR.TOP, "m": MSO_ANCHOR.MIDDLE}[anchor]
        for i, line in enumerate([lines] if isinstance(lines, str) else lines):
            p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
            p.alignment = {"l": PP_ALIGN.LEFT, "c": PP_ALIGN.CENTER, "r": PP_ALIGN.RIGHT}[align]
            p.space_after = Pt(gap)
            r = p.add_run()
            r.text = line
            f = r.font
            f.name, f.size, f.bold, f.color.rgb = font, Pt(size), bold, RGBColor.from_string(hexa(color))

    def box(self, x, y, w, h, fill=CARD, line=LINE, radius=10, text=None, size=15, color=INK, bold=False, align="c", font=BODY):
        kind = MSO_SHAPE.ROUNDED_RECTANGLE if radius else MSO_SHAPE.RECTANGLE
        b = self.s.shapes.add_shape(kind, px(x), px(y + self.dy), px(w), px(h))
        if radius:
            b.adjustments[0] = min(radius / min(w, h), 0.5)
        style = b._element.find(qn("p:style"))  # drop the theme's shadow and outline
        if style is not None:
            b._element.remove(style)
        b.fill.solid()
        b.fill.fore_color.rgb = RGBColor.from_string(hexa(fill))
        if line:
            b.line.color.rgb, b.line.width = RGBColor.from_string(hexa(line)), Pt(0.75)
        else:
            b.line.fill.background()
        if text:
            self._fill(b.text_frame, text, size, color, bold, font, align, 2, "m")
        return b

    def rule(self, x1, y1, x2, y2, color=LINE, width=1, arrow=False):
        c = self.s.shapes.add_connector(MSO_CONNECTOR.STRAIGHT, px(x1), px(y1 + self.dy), px(x2), px(y2 + self.dy))
        c.line.color.rgb, c.line.width = RGBColor.from_string(color), Pt(width)
        if arrow:
            ln = c.line._get_or_add_ln()
            ln.append(ln.makeelement(qn("a:tailEnd"), {"type": "triangle"}))

    def words(self, x, y, w, parts, size=22):
        """A review with each weighted word on a red or green background. Returns the bottom edge."""
        from PIL import ImageFont
        try:
            font = ImageFont.truetype("Arial.ttf", size * 4)
        except OSError:  # not macOS/Windows
            font = ImageFont.load_default(size * 4)
        unit, line_h, cx, cy = size * 4 / 3, size * 2.1, x, y
        for word, weight in parts:
            ww = font.getlength(word) / (size * 4) * unit + 12
            if cx + ww > x + w:
                cx, cy = x, cy + line_h
            b = self.box(cx, cy, ww, size * 1.75, fill=tint(weight) if weight else BG, line=None, radius=5, text=word, size=size)
            b.text_frame.word_wrap = False
            cx += ww + 3
        return cy + line_h

    def picture(self, path, x, y, w=None, h=None):
        return self.s.shapes.add_picture(path, px(x), px(y + self.dy), px(w) if w else None, px(h) if h else None)


def weighted(text, weights):
    key = lambda t: t.lower().strip(".,!?'")
    return [(t, weights.get(key(t), 0)) for t in text.split()]


def ua(v, digits=1):
    return f"{v:.{digits}f}".replace(".", ",")


def pca_image(path):
    pts = pd.read_csv("results/pca_points.csv")
    fig = plt.figure(figsize=(7, 5.6), facecolor="#" + BG)
    ax = fig.add_subplot(projection="3d", facecolor="#" + BG)
    for lbl, c in [(0, NEG), (1, POS)]:
        d = pts[pts.label == lbl]
        ax.scatter(d.PC1, d.PC2, d.PC3, s=2.5, alpha=0.45, color="#" + hexa(c), linewidths=0)
    for axis, name in [(ax.xaxis, "PC1"), (ax.yaxis, "PC2"), (ax.zaxis, "PC3")]:
        axis.set_pane_color((0, 0, 0, 0.02))
        axis._axinfo["grid"]["color"] = "#" + LINE
        axis.set_label_text(name, color="#" + MUTED, fontsize=10)
        axis.set_tick_params(labelsize=8, labelcolor="#" + MUTED)
    ax.set(xlim=(-0.35, 0.45), ylim=(-0.4, 0.45), zlim=(-0.35, 0.5))
    fig.subplots_adjust(0, 0.02, 0.96, 1)
    fig.savefig(path, dpi=200)


def build():
    prs = Presentation(DECK)
    ids = prs.slides._sldIdLst
    for sid in list(ids):
        prs.part.drop_rel(sid.rId)
        ids.remove(sid)
    layout = prs.slide_layouts.get_by_name("Title and body")
    new = lambda notes, stage=None, title=None: Slide(prs, layout, notes, stage, title)

    models = pd.read_csv("results/models.csv").set_index("модель")
    cores, sizes = pd.read_csv("results/scaling_cores.csv"), pd.read_csv("results/scaling_size.csv")
    neg, pos = pd.read_csv("results/top_neg.csv"), pd.read_csv("results/top_pos.csv")
    cm = pd.read_csv("results/confusion.csv", index_col=0).to_numpy()
    svm, lr, nb = (models.loc[k] for k in ["Linear SVM", "Logistic Regression", "Naive Bayes"])
    pct = lambda v: ua(v * 100) + " %"

    # 1
    s = new("[Єгор] Добрий день. Ми команда номер сім: Кіріл Євменов, Софія Пищик і я, Єгор Трепалін. Ми навчили модель визначати, "
            "задоволений покупець чи ні, на чотирьох мільйонах відгуків Amazon. Внизу справжній приклад із нашого застосунку: зелені слова "
            "модель вважає ознакою позитивного відгуку, червоні негативного. Я розповім про задачу, дані й конвеєр, Софія про моделі "
            "та їхні помилки, Кіріл про масштабування і застосунок.")
    s.text(LEFT, 96, WIDTH, 24, "МКР з дисципліни «Обробка надвеликих масивів даних»", 16, MUTED)
    s.text(LEFT, 140, 1080, 180, ["Аналіз тональності 4 млн відгуків", "Amazon із застосуванням PySpark"], 44, font=HEAD, gap=2)
    s.words(LEFT, 350, 1100, weighted("The plot was boring but the acting was brilliant.", {"plot": -.29, "boring": -1.26, "acting": -.17, "brilliant": .73}), 28)
    s.text(LEFT, 428, 1100, 24, "Колір слова показує, куди воно схиляє рішення моделі. Цей відгук вона вважає негативним на 74 %", 15, SOFT)
    s.rule(LEFT, 560, LEFT + WIDTH, 560)
    s.text(LEFT, 580, 700, 60, ["Євменов Кіріл, Пищик Софія, Трепалін Єгор", "Група КІ-61мп, команда №7"], 16, gap=4)
    s.text(LEFT + 700, 580, 420, 60, ["КПІ ім. Ігоря Сікорського, ННІ ІПСА", "2026"], 16, SOFT, align="r", gap=4)

    # 2
    s = new("[Єгор] Покупці пишуть більше відгуків, ніж магазин встигає прочитати. Оцінка в зірках показує, що клієнт незадоволений, але не "
            "пояснює чому. Ми поставили задачу так: за текстом відгуку визначити, позитивний він чи негативний, і показати, які слова на це "
            "вплинули. Модель має навчитися на мільйонах прикладів, тому звичайного pandas тут мало, і ми взяли Spark.",
            "1. Постановка задачі", "Визначити за текстом, чи задоволений покупець")
    s.text(LEFT, 170, 440, 330, ["Відгуків більше, ніж магазин встигає прочитати",
                                 "Зірки показують оцінку, але не пояснюють причину",
                                 "Потрібні дві відповіді: позитивний відгук чи ні і які слова на це вказують",
                                 "Навчаємо на 3,6 млн відгуків, тому обробляємо дані у Spark"], 20, gap=16)
    for y, txt, w, verdict, c in [(170, "Absolutely love it, works perfectly and arrived early!", {"absolutely": .1, "love": .62, "works": .52, "perfectly": .95, "arrived": .15, "early": .1}, "позитивний, 92 %", POS),
                                  (385, "Broke after two days. Waste of money, do not buy.", {"broke": -.9, "two": -.14, "days": .08, "waste": -1.34, "money": -.47, "buy": -.23}, "негативний, 95 %", NEG)]:
        s.text(600, y, 600, 22, "Відгук", 14, MUTED)
        s.words(600, y + 28, 600, weighted(txt, w), 20)
        s.text(600, y + 124, 600, 34, "Модель: " + verdict, 20, c, bold=True)
    s.rule(600, 360, 1200, 360)

    # 3
    s = new("[Єгор] Датасет створили автори статті Zhang та інші 2015 року, і в ній є готові результати на тих самих тестових відгуках, тож нам є "
            "з чим порівнювати. Модель на TF-IDF у них дає 91 відсоток, n-грами 92, LSTM майже 94, згорткова мережа 95. Наш результат 89,4, "
            "тобто на півтора відсотка нижче за їхній TF-IDF. Чому так, Софія пояснить на слайді з помилками. Словникові методи та хмарні "
            "сервіси ми теж розглядали: перші погано розуміють контекст, другі платні. Ми обрали TF-IDF, бо він добре розпаралелюється у Spark, "
            "не потребує відеокарти, і можна побачити вагу кожного слова.",
            "2. Огляд існуючих рішень", "TF-IDF тут дає 91 %, нейромережі до 95 %")
    s.text(LEFT, 150, 640, 22, "Точність на 400 тис. тестових відгуків Amazon Polarity", 14, MUTED)
    rows = [("Згорткова мережа", 95.07, 0), ("LSTM", 93.90, 0), ("N-грами", 92.02, 0), ("TF-IDF", 91.00, 0), ("Наша Linear SVM", svm.accuracy * 100, 1)]
    for i, (name, v, ours) in enumerate(rows):
        y = 186 + i * 58
        s.text(LEFT, y, 220, 36, name, 17, bold=bool(ours), anchor="m")
        s.box(LEFT + 230, y, v * 4.1, 36, fill=INK if ours else "CFC6B6", line=None, radius=4)
        s.text(LEFT + 230 + v * 4.1 + 12, y, 90, 36, ua(v) + " %", 17, bold=bool(ours), anchor="m")
    s.text(LEFT, 496, 700, 22, "Чотири верхні рядки: Zhang, Zhao, LeCun, 2015, таблиця 4", 13, MUTED)
    s.text(860, 150, 340, 22, "Що ще розглядали", 14, MUTED)
    s.text(860, 186, 340, 150, ["Словники на кшталт VADER погано розуміють контекст",
                                "Хмарні сервіси AWS і Google платні й закриті"], 17, SOFT, gap=14)
    s.text(860, 342, 340, 22, "Чому TF-IDF", 14, MUTED)
    s.text(860, 378, 340, 120, ["Працює у Spark без відеокарти, і видно вагу кожного слова"], 17)

    # 4
    s = new("[Єгор] Ми взяли відкритий датасет Amazon Reviews Polarity з Hugging Face. У ньому три мільйони шістсот тисяч відгуків для навчання і "
            "чотириста тисяч для тесту. Файли у форматі Parquet, разом 1,15 гігабайта. У кожного відгуку є заголовок, текст і мітка. Мітка "
            "один означає чотири або п'ять зірок, нуль одну або дві. Відгуків на три зірки в датасеті немає. Класів порівну, тому точність "
            "тут чесна метрика: якщо вгадувати навмання, вийде п'ятдесят відсотків.",
            "3. Набір даних", "Amazon Reviews Polarity: класів порівну")
    for i, (big, cap) in enumerate([("3,6 млн", "відгуків для навчання"), ("400 тис.", "відгуків для тесту"), ("1,15 ГБ", "у форматі Parquet"), ("1,46 млрд", "символів у навчальній вибірці")]):
        s.text(LEFT + i * 284, 160, 270, 60, big, 36, font=BODY)
        s.text(LEFT + i * 284, 214, 250, 46, cap, 15, SOFT)
    s.rule(LEFT, 290, LEFT + WIDTH, 290)
    s.text(LEFT, 312, 400, 22, "Так виглядає один запис", 14, MUTED)
    for i, (k, v) in enumerate([("label", "1"), ("title", "Amazing!"), ("content", "This soundtrack is my favorite music of all time, hands down. The intense sad…")]):
        s.text(LEFT, 350 + i * 40, 120, 30, k, 17, MUTED)
        s.text(LEFT + 130, 350 + i * 40, 980, 30, v, 17)
    s.rule(LEFT, 486, LEFT + WIDTH, 486)
    s.text(LEFT, 508, WIDTH, 90, ["Мітка 1: чотири або п'ять зірок. Мітка 0: одна або дві. Відгуків на три зірки немає",
                                  "Джерело: Zhang, Zhao, LeCun, 2015. Файли завантажуємо з Hugging Face"], 17, SOFT, gap=8)

    # 5
    s = new("[Єгор] В умові МКР треба мати хоча б один аспект великих даних. У нас їх три. Перший: обсяг, майже півтора мільярда символів лише в "
            "навчальній вибірці. Другий: дані неструктуровані, це вільний текст від чотирьох до тисячі десяти символів, з помилками й сленгом. "
            "Третій: інфраструктура. Усе рахує Apache Spark паралельно на десяти ядрах, і TF-IDF для всіх чотирьох мільйонів текстів займає 37 "
            "секунд. Потокових даних у нас немає, модель працює з відгуками пакетами.",
            "3. Аспект великих даних", "Великий обсяг, текст без структури, обробка у Spark")
    for i, (h, big, cap) in enumerate([("Обсяг", "122,5 млн", ["слів у навчальній вибірці після очищення і видалення стоп-слів", "Відгуків у ній 3,6 млн, символів 1,46 млрд"]),
                                       ("Неструктуровані дані", "4–1010", ["символів у відгуку, половина коротші за 356", "Вільний текст із помилками та сленгом: excelent, awsome"]),
                                       ("Інфраструктура", "37,5 с", ["на TF-IDF для всіх 4 млн текстів", "Apache Spark ділить дані на частини й обробляє їх на 10 ядрах одночасно"])]):
        x = LEFT + i * 384
        s.box(x, 166, 352, 320, radius=14)
        s.text(x + 24, 190, 304, 24, h, 16, SOFT)
        s.text(x + 24, 226, 304, 60, big, 40)
        s.text(x + 24, 304, 304, 170, cap, 17, gap=12)
    s.text(LEFT, 514, WIDTH, 30, "Потокових даних немає: модель класифікує відгуки пакетами", 16, MUTED)

    # 6
    s = new("[Єгор] Ось весь конвеєр. Spark читає п'ять файлів Parquet і тримає їх у пам'яті. Ми об'єднуємо заголовок з текстом, переводимо все в "
            "нижній регістр і прибираємо розділові знаки. Tokenizer ділить текст на слова, StopWordsRemover викидає службові слова. HashingTF "
            "рахує, скільки разів зустрілося кожне слово, і розкладає слова по 262 тисячах комірок. IDF зменшує вагу слів, які є майже всюди. На "
            "цих ознаках навчаємо три моделі й перевіряємо їх на 400 тисячах відгуків. Одну модель зберігаємо, і з нею працює застосунок. Далі Софія.",
            "4. Методи", "Конвеєр: від файлів Parquet до моделі в застосунку")
    top = [("Parquet", "5 файлів, 1,15 ГБ"), ("DataFrame", "кеш у пам'яті, 10,6 с"), ("Очищення", "регістр, розділові знаки"), ("Tokenizer", "текст на слова")]
    bot = [("StopWordsRemover", "без службових слів"), ("HashingTF", "262 144 ознаки"), ("IDF", "вага рідкісних слів"), ("Spark ML", "3 моделі, тест 400 тис.")]
    for r, (row, y) in enumerate([(top, 170), (bot, 320)]):
        for i, (a, b) in enumerate(row):
            x = LEFT + i * 290
            hot = r == 1 and i == 3
            s.box(x, y, 250, 92, fill=INK if hot else CARD, line=None if hot else LINE)
            s.text(x + 18, y + 18, 224, 28, a, 17, BG if hot else INK, bold=True)
            s.text(x + 18, y + 52, 220, 24, b, 14, RAISED if hot else SOFT)
            if i < 3:
                s.rule(x + 254, y + 46, x + 286, y + 46, MUTED, 1.5, arrow=True)
    s.rule(LEFT + 995, 262, LEFT + 995, 291, MUTED, 1.5)
    s.rule(LEFT + 995, 291, LEFT + 125, 291, MUTED, 1.5)
    s.rule(LEFT + 125, 291, LEFT + 125, 317, MUTED, 1.5, arrow=True)
    for i, (a, b) in enumerate([("Spark SQL", "статистика і частоти слів у двох класах"), ("PCA", "20 тис. відгуків у трьох вимірах"), ("Застосунок", "збережена Logistic Regression на Streamlit")]):
        x = LEFT + i * 384
        s.rule(x, 470, x + 352, 470)
        s.text(x, 486, 352, 28, a, 18, bold=True)
        s.text(x, 516, 352, 50, b, 16, SOFT)

    # 7
    times = lambda r: 2 ** abs(r)
    s = new("[Софія] Спочатку ми порахували слова через Spark SQL, після очищення їх 122 з половиною мільйони, і на це пішло дванадцять секунд. Класів "
            "порівну, тому кількості можна порівнювати напряму. Слово refund у негативних відгуках трапляється в 34 рази частіше, ніж у "
            "позитивних, waste у 31 раз. У позитивних найсильніше слово invaluable, у 16 разів частіше. Тобто негативні відгуки легше впізнати за "
            "окремими словами. Ще вони трохи довші: у середньому 421 символ проти 389.",
            "5. Розв'язання: аналіз даних", "«Refund» у негативних відгуках у 34 рази частіше")
    for x, df, c, cap in [(LEFT, neg, NEG, "У скільки разів частіше в негативних"), (LEFT + 590, pos, POS, "У скільки разів частіше в позитивних")]:
        s.text(x, 150, 500, 22, cap, 14, MUTED)
        for i, r in enumerate(df.head(7).itertuples()):
            y, v = 184 + i * 44, times(r.ratio)
            s.text(x, y, 134, 30, r.w, 16, anchor="m")
            s.box(x + 138, y, v * 9.4, 30, fill=c, line=None, radius=4)
            s.text(x + 138 + v * 9.4 + 10, y, 60, 30, f"{v:.0f}×", 16, anchor="m")
    s.rule(LEFT, 514, LEFT + WIDTH, 514)
    s.text(LEFT, 534, WIDTH, 60, ["Враховано слова, які трапилися щонайменше 2000 разів. Spark порахував 122,5 млн слів за 11,7 с",
                                  "Негативний відгук у середньому має 421 символ, позитивний 389"], 16, SOFT, gap=6)

    # 8
    s = new("[Софія] Ми навчили три моделі Spark ML на однакових ознаках. Найточніша Linear SVM, 89,4 відсотка. Логістична регресія відстає на одну "
            "десяту, тобто вони майже однакові. AUC 0,955 означає, що випадковий позитивний відгук отримає вищу оцінку, ніж випадковий негативний, у 95 випадках зі ста. Naive Bayes навчається за дві секунди, але точність менша, 82,7. Праворуч матриця помилок для "
            "SVM: з чотирьохсот тисяч відгуків вона помилилася приблизно на сорока двох тисячах, у бік позитиву трохи частіше. У застосунку "
            "працює логістична регресія, бо вона одразу дає ймовірність.",
            "5. Розв'язання: моделі", "Linear SVM і Logistic Regression майже рівні")
    for x, h in [(LEFT, "Модель"), (LEFT + 250, "Точність"), (LEFT + 370, "AUC"), (LEFT + 470, "Навчання")]:
        s.text(x, 170, 200, 22, h, 14, MUTED)
    for i, (name, m) in enumerate([("Linear SVM", svm), ("Logistic Regression", lr), ("Naive Bayes", nb)]):
        y = 204 + i * 62
        s.rule(LEFT, y, LEFT + 580, y)
        for x, v in [(LEFT, name), (LEFT + 250, pct(m.accuracy)), (LEFT + 370, ua(m.AUC, 3)), (LEFT + 470, ua(m["навчання, с"]) + " с")]:
            s.text(x, y + 16, 240, 30, v, 19, bold=i == 0)
    s.rule(LEFT, 390, LEFT + 580, 390)
    s.text(LEFT, 414, 580, 60, "У застосунку працює Logistic Regression, бо вона видає ймовірність", 17, SOFT)
    mx = 790
    s.text(mx, 150, 420, 22, "Помилки Linear SVM на 400 тис. відгуків", 14, MUTED)
    s.text(mx + 10, 184, 190, 22, "прогноз: негативний", 13, SOFT, align="c")
    s.text(mx + 210, 184, 190, 22, "прогноз: позитивний", 13, SOFT, align="c")
    for r in range(2):
        for c in range(2):
            ok = r == c
            s.box(mx + 10 + c * 200, 212 + r * 140, 190, 130, fill=INK if ok else RAISED, line=None, text=f"{int(cm[r][c]):,}".replace(",", " "), size=26, color=BG if ok else INK)
    s.text(mx, 500, 420, 44, "Верхній рядок: насправді негативні, нижній: насправді позитивні", 13, SOFT)

    # 9
    s = new("[Софія] Найцікавіша помилка пов'язана з запереченнями. Стандартний список стоп-слів у Spark містить слово not, і StopWordsRemover викидає його ще до "
            "навчання. Тому від «Not bad at all, I expected worse» залишаються bad, expected і worse, і модель каже «негативний». Другий приклад справжній, "
            "з тестової вибірки: людина хвалить товар, а лає інші. Ми перевірили це на вибірці з п'яти тисяч відгуків: там, де є заперечення, модель "
            "помиляється у 12,9 відсотка випадків, без нього у 8,6. Перше, що треба виправити: залишити not і додати біграми. "
            "Далі Кіріл.",
            "5. Розв'язання: помилки", "Модель не бачить «not»: у Spark це стоп-слово")
    y = s.words(LEFT, 162, 640, weighted("Not bad at all, I expected worse.", {"bad": -.5, "expected": -.27, "worse": -.92}), 22)
    s.text(LEFT, y + 4, 640, 26, "Модель: негативний, 85 %. Насправді відгук позитивний", 16, SOFT)
    s.rule(LEFT, y + 46, LEFT + 640, y + 46)
    y = s.words(LEFT, y + 66, 640, weighted("This product works great. Burns a long time and does not smell. Do not waste your money on any other products. I have tried them and they are horrible.",
                {"product": -.07, "works": .52, "great": .83, "burns": -.37, "long": .08, "time": .04, "smell": -.15, "waste": -1.34, "money": -.47, "products": -.1, "tried": -.4, "horrible": -1.18}), 18)
    s.text(LEFT, y + 4, 640, 50, "Відгук із тесту. Модель: негативний, хоча покупець хвалить товар, а лає інші", 16, SOFT)
    x = 800
    s.text(x, 156, 400, 22, "Частка помилок, вибірка 5061 відгук", 14, MUTED)
    for i, (big, cap) in enumerate([("12,9 %", "якщо у відгуку є заперечення"), ("8,6 %", "якщо заперечення немає")]):
        s.text(x, 188 + i * 92, 150, 50, big, 30)
        s.text(x + 160, 197 + i * 92, 240, 50, cap, 16, SOFT)
    s.rule(x, 380, 1200, 380)
    s.text(x, 400, 400, 22, "Що виправити", 14, MUTED)
    s.text(x, 430, 400, 90, "Прибрати «not» і «no» зі списку стоп-слів та додати біграми", 18)

    # 10
    pca_image("results/pca_slide.png")
    s = new("[Кіріл] Ми хотіли побачити відгуки на одній картинці, тому стиснули їх до трьох вимірів методом головних компонент. На всіх словах PCA "
            "знаходив радше теми: книги, фільми, електроніку. Тоді ми взяли триста слів, які найбільше впливають на рішення моделі. Негативні відгуки, "
            "червоні, тягнуться в один бік, позитивні, зелені, в інший, але в центрі вони перемішані. Так і має бути: три компоненти зберігають "
            "лише вісім з половиною відсотка інформації. Моделі працюють з усіма ознаками, тому розділяють класи значно краще.",
            "5. Розв'язання: візуалізація", "Класи розходяться, але в центрі змішані")
    s.picture("results/pca_slide.png", LEFT - 10, 144, h=500)
    s.text(760, 180, 440, 260, ["20 тис. відгуків із тесту, 300 слів із найбільшою вагою",
                                "На всіх словах PCA знаходив радше теми, ніж тональність",
                                "Три компоненти пояснюють 8,5 % дисперсії, тому повного розділення тут бути не може"], 18, gap=16)
    for i, (c, t) in enumerate([(NEG, "негативні"), (POS, "позитивні")]):
        s.box(760 + i * 150, 452, 14, 14, fill=c, line=None, radius=3)
        s.text(782 + i * 150, 448, 120, 24, t, 16, SOFT)
    s.text(760, 500, 440, 50, "Хмару точок можна покрутити у вкладці «3D PCA» застосунку", 16, SOFT)

    # 11
    s = new("[Кіріл] Ми двічі виміряли час навчання. Ліворуч один мільйон відгуків на різній кількості ядер: на одному 70 секунд, на восьми 18, тобто в "
            "3,8 раза швидше. Чому не у вісім? Частина роботи не ділиться між ядрами: запуск задач, збирання результатів, оновлення ваг після кожного кроку. "
            "Якщо порахувати за законом Амдала, на таку роботу припадає близько 16 відсотків. Праворуч той самий конвеєр на всіх ядрах: даних "
            "у десять разів більше, а час зріс менш ніж у сім разів, з 9 до 63 секунд. На кластері ми код не запускали.",
            "5. Розв'язання: масштабування", "8 ядер прискорили навчання в 3,8 раза")
    s.text(LEFT, 150, 520, 22, "Час навчання на 1 млн відгуків, с", 14, MUTED)
    for i, r in enumerate(cores.itertuples(index=False)):
        y = 186 + i * 56
        s.text(LEFT, y, 90, 36, f"{int(r[0])} " + {1: "ядро", 2: "ядра", 4: "ядра", 8: "ядер"}[int(r[0])], 17, anchor="m")
        s.box(LEFT + 96, y, r[1] * 4.6, 36, fill=INK if i == 3 else "CFC6B6", line=None, radius=4)
        s.text(LEFT + 96 + r[1] * 4.6 + 12, y, 170, 36, ua(r[1]) + (f"  ({ua(r[2], 2)}×)" if i else ""), 16, anchor="m")
    s.text(LEFT + 620, 150, 500, 22, "Час навчання на всіх 10 ядрах, с", 14, MUTED)
    for i, r in enumerate(sizes.itertuples(index=False)):
        y = 186 + i * 56
        s.text(LEFT + 620, y, 100, 36, ua(r[0] / 1e6, 2 if i < 2 else 1) + " млн", 17, anchor="m")
        s.box(LEFT + 726, y, r[1] * 5, 36, fill=INK if i == 3 else "CFC6B6", line=None, radius=4)
        s.text(LEFT + 726 + r[1] * 5 + 12, y, 70, 36, ua(r[1]), 16, anchor="m")
    s.rule(LEFT, 440, LEFT + WIDTH, 440)
    s.text(LEFT, 462, 500, 60, "До 8× не дійшло, бо частина роботи між ядрами не ділиться", 18)
    s.text(LEFT + 620, 462, 500, 60, "Даних у 10 разів більше, а часу лише в 6,7 раза", 18)

    # 12
    s = new("[Кіріл] Це наш застосунок ReviewLens. Вставляємо будь-який відгук англійською і бачимо тональність, впевненість і слова, які на неї вплинули. Тут "
            "добре видно помилку, про яку говорила Софія: слово not модель не враховує. Ще можна завантажити файл CSV і отримати розбір усіх відгуків або "
            "взяти випадкові з тесту й порівняти зі справжніми мітками. Застосунок запускається однією командою через Docker. Зараз покажемо наживо.",
            "5. Розв'язання: застосунок", "ReviewLens пояснює, які слова вплинули на рішення")
    iw, ih = Image.open("results/app_demo.png").size
    ph = 470
    pw = ph * iw / ih
    if pw > 720:
        pw, ph = 720, 720 * ih / iw
    s.box(LEFT - 1, 157, pw + 2, ph + 2, radius=0)
    s.picture("results/app_demo.png", LEFT, 158, h=ph)
    x = LEFT + pw + 44
    s.text(x, 162, 1200 - x, 300, ["Розбір одного відгуку з вагою слів", "Пакетний аналіз свого CSV або випадкових відгуків із тесту",
                                   "Графіки з результатами і хмара відгуків у 3D"], 18, gap=14)
    s.rule(x, 420, 1200, 420)
    s.text(x, 438, 1200 - x, 22, "Запуск з репозиторію", 14, MUTED)
    s.text(x, 466, 1200 - x, 60, "docker compose up --build", 16, font="Courier New")

    # 13
    s = new("[Кіріл] Підсумуємо. Ми обробили чотири мільйони відгуків на одному ноутбуці, кожен крок займає від секунд до хвилини. Найкраща модель "
            "вгадує тональність у 89,4 відсотка випадків. Це на півтора відсотка менше, ніж TF-IDF у статті, і одну причину ми знаємо: ми "
            "втратили слово not. Вісім ядер прискорили навчання в 3,8 раза. Далі ми б залишили заперечення, додали біграми й спробували "
            "запустити той самий код на кластері. Дякуємо, готові відповісти на запитання.",
            "Висновки", "Ноутбука вистачило на 4 млн відгуків, точність 89,4 %")
    s.text(LEFT, 160, 540, 22, "Що вийшло", 14, MUTED)
    s.text(LEFT, 194, 540, 340, ["Конвеєр у Spark обробляє всі 3,6 млн навчальних відгуків за 63 с",
                                 "Linear SVM: точність 89,4 %, AUC 0,955. TF-IDF у статті Zhang має 91,0 %",
                                 "8 ядер прискорюють навчання в 3,8 раза",
                                 "Застосунок пояснює рішення і запускається однією командою"], 19, gap=16)
    s.text(LEFT + 620, 160, 500, 22, "Що зробили б далі", 14, MUTED)
    s.text(LEFT + 620, 194, 500, 300, ["Залишили б «not» і «no» серед слів та додали біграми",
                                       "Порівняли б із Word2Vec у Spark і невеликим трансформером",
                                       "Запустили б той самий код на кластері й виміряли прискорення"], 19, gap=16)
    s.rule(LEFT + 580, 164, LEFT + 580, 500)

    # 14
    s = new("[Усі] Дякуємо! Готові відповісти на запитання.")
    s.text(LEFT, 220, WIDTH, 80, "Дякуємо за увагу", 44, font=HEAD)
    s.text(LEFT, 320, WIDTH, 90, ["Код, ноутбук і застосунок:", "github.com/yo1am1/reviewlens-amazon-pyspark"], 20, SOFT)
    prs.save(DECK)

    check = Presentation(DECK)
    assert len(check.slides) == 14 and all(sl.notes_slide.notes_text_frame.text for sl in check.slides)
    for n, sl in enumerate(check.slides, 1):
        for sh in sl.shapes:
            assert sh.left >= 0 and sh.left + sh.width <= prs.slide_width and sh.top + sh.height <= prs.slide_height, (n, sh.name)
    print("14 slides ->", DECK)


if __name__ == "__main__":
    build()
