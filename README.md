# ReviewLens: аналіз тональності 4 млн відгуків Amazon із застосуванням PySpark

МКР з дисципліни «Обробка надвеликих масивів даних», КПІ ім. Ігоря Сікорського, ННІ ІПСА.
Група КІ-61мп, команда №7: Євменов Кіріл, Пищик Софія, Трепалін Єгор.

## Швидкий запуск (Docker)

```bash
git clone https://github.com/yo1am1/reviewlens-amazon-pyspark.git
cd reviewlens-amazon-pyspark
docker compose up --build
```

Застосунок відкриється на http://localhost:8501. Він використовує вже навчену модель із `results/`, тому датасет завантажувати не потрібно.

Щоб повністю відтворити конвеєр (завантаження ~1,15 ГБ даних, аналіз, навчання, масштабування):

```bash
docker compose --profile notebook up --build notebook
```

Далі відкрийте http://localhost:8888, ноутбук `MKR_Amazon_Sentiment_PySpark.ipynb`, і виконайте Run All. Для повного прогону Docker потрібно щонайменше 8 ГБ пам'яті.

## Результати (400 тис. тестових відгуків)

| Модель | Accuracy | AUC |
|---|---|---|
| Linear SVM | 89,4 % | 0,955 |
| Logistic Regression | 89,3 % | 0,955 |
| Naive Bayes | 82,7 % | 0,893 |

Датасет: Amazon Reviews Polarity (Zhang et al., 2015), 3,6 млн відгуків для навчання і 400 тис. для тесту, Parquet з Hugging Face.

## Що всередині
- `MKR_Amazon_Sentiment_PySpark.ipynb`: увесь конвеєр у PySpark (дані, Spark SQL, TF-IDF, 3 моделі Spark ML, аналіз помилок, PCA у 3D, масштабування за обсягом і ядрами, демо). Виходи збережені.
- `app.py`: застосунок ReviewLens на Streamlit (демо з підсвіткою слів, пакетний аналіз CSV, панель результатів, 3D PCA).
- `results/`: графіки, таблиці, збережена модель Logistic Regression, інтерактивний `pca_3d.html`.
- `Група7_ОНМД_МКР_Amazon_PySpark.pptx`: презентація з нотатками доповідачів.

## Без Docker
Потрібні Python 3.11 або 3.12 і Java 17+.

```bash
pip install -r requirements.txt
streamlit run app.py                                  # застосунок
jupyter notebook MKR_Amazon_Sentiment_PySpark.ipynb   # конвеєр (~15 хв на 10 ядрах)
```
