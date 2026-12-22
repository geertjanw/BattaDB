"""Runs every Arabic query next to its English equivalent and compares column names and rows.

pip install duckdb==2.0.1
python test/test_battadb.py path/to/battadb.duckdb_extension
"""

import os
import sys
import tempfile

import duckdb

PAIRS = [
    (
        'أنشئ جدول بط (رقم عدد_صحيح مفتاح أساسي، اسم نص ليس فارغ، وزن مزدوج، ميلاد تاريخ، بحيرة عدد_صحيح)',
        'CREATE TABLE بط (رقم INTEGER PRIMARY KEY, اسم TEXT NOT NULL, وزن DOUBLE, ميلاد DATE, بحيرة INTEGER)',
    ),
    (
        "أدخل في بط القيم (١، 'بطوط'، ١٫٢، '2024-01-05'، ١)، (٢، 'زيزي'، ١٫٥، '2024-03-01'، ١)، (٣، 'دهب'، فارغ، '2025-07-09'، ٢)، (٤، 'لولو'، ٠٫٩، '2025-08-01'، ٩)",
        "INSERT INTO بط VALUES (1,'بطوط',1.2,'2024-01-05',1),(2,'زيزي',1.5,'2024-03-01',1),(3,'دهب',NULL,'2025-07-09',2),(4,'لولو',0.9,'2025-08-01',9)",
    ),
    (
        "أنشئ جدول بحيرات كالتالي اختر * من (القيم (١، 'الكبرى')، (٢، 'الصغرى')، (٣، 'البعيدة')) ب(رقم، اسم)",
        "CREATE TABLE بحيرات AS SELECT * FROM (VALUES (1,'الكبرى'),(2,'الصغرى'),(3,'البعيدة')) ب(رقم, اسم)",
    ),
    ("اختر * من بط حيث وزن > ١ و اسم مثل '%ي%'", "SELECT * FROM بط WHERE وزن > 1 AND اسم LIKE '%ي%'"),
    (
        'اختر اسم من بط حيث وزن هو فارغ أو رقم في (١، ٢) رتّب حسب رقم',
        'SELECT اسم FROM بط WHERE وزن IS NULL OR رقم IN (1,2) ORDER BY رقم',
    ),
    (
        'اختر اسم من بط حيث وزن هو ليس فارغ رتب حسب وزن تنازليا القيم_الفارغة أخيرًا بحد ٢ بعد_تخطي ١',
        'SELECT اسم FROM بط WHERE وزن IS NOT NULL ORDER BY وزن DESC NULLS LAST LIMIT 2 OFFSET 1',
    ),
    (
        'اختر اسم من بط حيث رقم ليس بين ٢ و ٣ رتّب حسب الكل',
        'SELECT اسم FROM بط WHERE رقم NOT BETWEEN 2 AND 3 ORDER BY ALL',
    ),
    (
        'اختر بحيرة، عدد(*) باسم العدد، متوسط(وزن) باسم المتوسط من بط جمّع حسب بحيرة بشرط عدد(*) > ١',
        'SELECT بحيرة, count(*) AS العدد, avg(وزن) AS المتوسط FROM بط GROUP BY بحيرة HAVING count(*) > 1',
    ),
    ('اختر مميز بحيرة من بط رتّب حسب بحيرة', 'SELECT DISTINCT بحيرة FROM بط ORDER BY بحيرة'),
    ('اختر عدد(مميز بحيرة) من بط', 'SELECT count(DISTINCT بحيرة) FROM بط'),
    ('اختر عدد(الكل بحيرة) من بط', 'SELECT count(ALL بحيرة) FROM بط'),
    (
        'اختر ط.اسم، ب.اسم باسم موطن من بط ط اربط بحيرات ب على ط.بحيرة = ب.رقم رتّب حسب ط.رقم',
        'SELECT ط.اسم, ب.اسم AS موطن FROM بط ط JOIN بحيرات ب ON ط.بحيرة = ب.رقم ORDER BY ط.رقم',
    ),
    (
        'اختر ط.اسم، ب.اسم من بط ط اربط يسار بحيرات ب على ط.بحيرة = ب.رقم رتّب حسب ط.رقم',
        'SELECT ط.اسم, ب.اسم FROM بط ط LEFT JOIN بحيرات ب ON ط.بحيرة = ب.رقم ORDER BY ط.رقم',
    ),
    (
        'اختر ط.اسم، ب.اسم من بط ط اربط كامل خارجي بحيرات ب على ط.بحيرة = ب.رقم رتّب حسب الكل',
        'SELECT ط.اسم, ب.اسم FROM بط ط FULL OUTER JOIN بحيرات ب ON ط.بحيرة = ب.رقم ORDER BY ALL',
    ),
    (
        'اختر اسم من بط ط اربط نصفي بحيرات ب على ط.بحيرة = ب.رقم رتّب حسب اسم',
        'SELECT اسم FROM بط ط SEMI JOIN بحيرات ب ON ط.بحيرة = ب.رقم ORDER BY اسم',
    ),
    (
        'اختر اسم من بط ط اربط مضاد بحيرات ب على ط.بحيرة = ب.رقم',
        'SELECT اسم FROM بط ط ANTI JOIN بحيرات ب ON ط.بحيرة = ب.رقم',
    ),
    ('اختر عدد(*) من بط اربط متقاطع بحيرات', 'SELECT count(*) FROM بط CROSS JOIN بحيرات'),
    ('اختر * من بط اربط طبيعي يسار بحيرات رتّب حسب رقم', 'SELECT * FROM بط NATURAL LEFT JOIN بحيرات ORDER BY رقم'),
    ('اختر * من بط اربط بحيرات باستخدام (رقم) رتّب حسب رقم', 'SELECT * FROM بط JOIN بحيرات USING (رقم) ORDER BY رقم'),
    (
        'اختر أ.رقم، ب.رقم من بط أ اربط حتى_تاريخ بحيرات ب على أ.رقم >= ب.رقم رتّب حسب الكل',
        'SELECT أ.رقم, ب.رقم FROM بط أ ASOF JOIN بحيرات ب ON أ.رقم >= ب.رقم ORDER BY ALL',
    ),
    ('اختر * من بحيرات اربط موضعي بط', 'SELECT * FROM بحيرات POSITIONAL JOIN بط'),
    (
        "اختر اسم، في_حالة عندما وزن > ١ إذن 'ثقيل' عندما وزن هو فارغ إذن 'مجهول' وإلا 'خفيف' انتهى باسم فئة من بط رتّب حسب رقم",
        "SELECT اسم, CASE WHEN وزن > 1 THEN 'ثقيل' WHEN وزن IS NULL THEN 'مجهول' ELSE 'خفيف' END AS فئة FROM بط ORDER BY رقم",
    ),
    (
        'اختر رقم، مجموع(رقم) عبر (رتّب حسب رقم صفوف بين ١ سابق و الصف الحالي) باسم م من بط رتّب حسب رقم',
        'SELECT رقم, sum(رقم) OVER (ORDER BY رقم ROWS BETWEEN 1 PRECEDING AND CURRENT ROW) AS م FROM بط ORDER BY رقم',
    ),
    (
        'اختر رقم، مجموع(رقم) عبر (رتّب حسب رقم صفوف بين الصف الحالي و غير_محدود تال) باسم م من بط رتّب حسب رقم',
        'SELECT رقم, sum(رقم) OVER (ORDER BY رقم ROWS BETWEEN CURRENT ROW AND UNBOUNDED FOLLOWING) AS م FROM بط ORDER BY رقم',
    ),
    (
        'اختر رقم، مجموع(رقم) عبر (رتّب حسب رقم نطاق بين غير_محدود سابق و ١ تال) باسم م من بط رتّب حسب رقم',
        'SELECT رقم, sum(رقم) OVER (ORDER BY رقم RANGE BETWEEN UNBOUNDED PRECEDING AND 1 FOLLOWING) AS م FROM بط ORDER BY رقم',
    ),
    (
        'اختر اسم، رقم_الصف() عبر (قسّم حسب بحيرة رتّب حسب وزن تنازلي) باسم ت من بط رتّب حسب الكل',
        'SELECT اسم, row_number() OVER (PARTITION BY بحيرة ORDER BY وزن DESC) AS ت FROM بط ORDER BY ALL',
    ),
    (
        'اختر اسم من بط بتأهيل رقم_الصف() عبر (قسّم حسب بحيرة رتّب حسب رقم) = ١ رتّب حسب رقم',
        'SELECT اسم FROM بط QUALIFY row_number() OVER (PARTITION BY بحيرة ORDER BY رقم) = 1 ORDER BY رقم',
    ),
    (
        'اختر رتبة() عبر ن باسم ر من بط نافذة ن كالتالي (رتّب حسب رقم) رتّب حسب ر',
        'SELECT rank() OVER ن AS ر FROM بط WINDOW ن AS (ORDER BY رقم) ORDER BY ر',
    ),
    (
        'مع ثقال كالتالي (اختر * من بط حيث وزن > ١) اختر عدد(*) من ثقال',
        'WITH ثقال AS (SELECT * FROM بط WHERE وزن > 1) SELECT count(*) FROM ثقال',
    ),
    (
        'مع تكراري ع(س) كالتالي (اختر ١ اتحاد الكل اختر س + ١ من ع حيث س < ٥) اختر مجموع(س) من ع',
        'WITH RECURSIVE ع(س) AS (SELECT 1 UNION ALL SELECT س + 1 FROM ع WHERE س < 5) SELECT sum(س) FROM ع',
    ),
    ('اختر ١ باسم س اتحاد اختر ١', 'SELECT 1 AS س UNION SELECT 1'),
    ('اختر ١ باسم س اتحاد الكل اختر ١', 'SELECT 1 AS س UNION ALL SELECT 1'),
    (
        'اختر رقم من بط تقاطع اختر رقم من بحيرات رتّب حسب رقم',
        'SELECT رقم FROM بط INTERSECT SELECT رقم FROM بحيرات ORDER BY رقم',
    ),
    ('اختر رقم من بط باستثناء اختر رقم من بحيرات', 'SELECT رقم FROM بط EXCEPT SELECT رقم FROM بحيرات'),
    (
        "اختر حوّل('٤' = '4' إلى نص)، حوّل('12' باسم عدد_صحيح) + ١، '7'::عدد_كبير",
        "SELECT CAST('٤' = '4' AS TEXT), CAST('12' AS INTEGER) + 1, '7'::BIGINT",
    ),
    ("اختر حاول_تحويل('بط' إلى عدد_صحيح) باسم ن", "SELECT TRY_CAST('بط' AS INTEGER) AS ن"),
    (
        "اختر تاريخ '2026-01-31' + فترة ١ شهر باسم ت، فترة '3' أيام باسم ف",
        "SELECT DATE '2026-01-31' + INTERVAL 1 MONTH AS ت, INTERVAL '3' DAYS AS ف",
    ),
    (
        'اختر استخرج(سنة من ميلاد) باسم س، استخرج(شهر من ميلاد) باسم ش من بط رتّب حسب رقم',
        'SELECT EXTRACT(YEAR FROM ميلاد) AS س, EXTRACT(MONTH FROM ميلاد) AS ش FROM بط ORDER BY رقم',
    ),
    ('اختر أول_غير_فارغ(وزن، ٠) باسم و1 من بط رتّب حسب رقم', 'SELECT COALESCE(وزن, 0) AS و1 FROM بط ORDER BY رقم'),
    ('اختر * استبعد (ميلاد، وزن) من بط رتّب حسب رقم', 'SELECT * EXCLUDE (ميلاد, وزن) FROM بط ORDER BY رقم'),
    ('اختر * استبدل (رقم * ١٠ باسم رقم) من بحيرات', 'SELECT * REPLACE (رقم * 10 AS رقم) FROM بحيرات'),
    (
        'اختر اسم من بحيرات ب حيث موجود (اختر ١ من بط حيث بط.بحيرة = ب.رقم) رتّب حسب اسم',
        'SELECT اسم FROM بحيرات ب WHERE EXISTS (SELECT 1 FROM بط WHERE بط.بحيرة = ب.رقم) ORDER BY اسم',
    ),
    (
        'اختر اسم من بحيرات ب حيث لا يوجد (اختر ١ من بط حيث بط.بحيرة = ب.رقم)',
        'SELECT اسم FROM بحيرات ب WHERE NOT EXISTS (SELECT 1 FROM بط WHERE بط.بحيرة = ب.رقم)',
    ),
    (
        'اختر رقم = أي (اختر رقم من بحيرات) باسم م من بط رتّب حسب رقم',
        'SELECT رقم = ANY (SELECT رقم FROM بحيرات) AS م FROM بط ORDER BY رقم',
    ),
    ('اختر [س * ٢ لكل س في [١، ٢، ٣] إذا س > ١] باسم ق', 'SELECT [س * 2 FOR س IN [1,2,3] IF س > 1] AS ق'),
    ('اختر مجموع(س) من نطاق(١٠) ن(س)', 'SELECT sum(س) FROM range(10) ن(س)'),
    (
        'اختر بحيرة، عدد(*) من بط جمّع حسب تجميع_تراكمي (بحيرة) رتّب حسب الكل',
        'SELECT بحيرة, count(*) FROM بط GROUP BY ROLLUP (بحيرة) ORDER BY ALL',
    ),
    (
        'اختر بحيرة، رقم، عدد(*) من بط جمّع حسب مكعب (بحيرة، رقم) رتّب حسب الكل',
        'SELECT بحيرة, رقم, count(*) FROM بط GROUP BY CUBE (بحيرة, رقم) ORDER BY ALL',
    ),
    ('اختر عدد(*) ترشيح (حيث وزن > ١) من بط', 'SELECT count(*) FILTER (WHERE وزن > 1) FROM بط'),
    ('محور بط على بحيرة باستخدام عدد(*) رتّب حسب رقم', 'PIVOT بط ON بحيرة USING count(*) ORDER BY رقم'),
    ('حدّث بط اجعل وزن = ٢٫٢٥ حيث رقم = ٣', 'UPDATE بط SET وزن = 2.25 WHERE رقم = 3'),
    (
        "أدخل أو استبدل في بط القيم (٤، 'لؤلؤة'، ١، '2025-08-01'، ٢)",
        "INSERT OR REPLACE INTO بط VALUES (4,'لؤلؤة',1,'2025-08-01',2)",
    ),
    (
        "أدخل أو تجاهل في بط القيم (٤، 'س'، ١، '2025-08-01'، ٢)",
        "INSERT OR IGNORE INTO بط VALUES (4,'س',1,'2025-08-01',2)",
    ),
    (
        "أدخل في بط القيم (٤، 'س'، ١، '2025-08-01'، ٢) على تعارض افعل لا_شيء",
        "INSERT INTO بط VALUES (4,'س',1,'2025-08-01',2) ON CONFLICT DO NOTHING",
    ),
    ('احذف من بط حيث رقم = ١ أرجع اسم', 'DELETE FROM بط WHERE رقم = 1 RETURNING اسم'),
    ('اختر * من بط رتّب حسب رقم', 'SELECT * FROM بط ORDER BY رقم'),
    ("عدّل جدول بط أضف عمود لون نص افتراضي 'أبيض'", "ALTER TABLE بط ADD COLUMN لون TEXT DEFAULT 'أبيض'"),
    ('عدّل جدول بط سمّ عمود لون إلى اللون', 'ALTER TABLE بط RENAME COLUMN لون TO اللون'),
    ('اختر * من بط رتّب حسب رقم', 'SELECT * FROM بط ORDER BY رقم'),
    ('أنشئ عرض خفاف كالتالي اختر اسم من بط حيث وزن < ٢', 'CREATE VIEW خفاف AS SELECT اسم FROM بط WHERE وزن < 2'),
    ('اختر * من خفاف رتّب حسب اسم', 'SELECT * FROM خفاف ORDER BY اسم'),
    ('أنشئ جدول إذا لم يوجد بط (س نص)', 'CREATE TABLE IF NOT EXISTS بط (س TEXT)'),
    ('أنشئ متسلسلة م ابتداء مع ٥ زيادة حسب ٢', 'CREATE SEQUENCE م START WITH 5 INCREMENT BY 2'),
    ("اختر nextval('م')، nextval('م')", "SELECT nextval('م'), nextval('م')"),
    ('أنشئ ماكرو ضعف(س) كالتالي س * ٢', 'CREATE MACRO ضعف(س) AS س * 2'),
    ('اختر ضعف(٢١)', 'SELECT ضعف(21)'),
    ("أنشئ نوع حجم كالتالي تعداد ('صغير'، 'كبير')", "CREATE TYPE حجم AS ENUM ('صغير', 'كبير')"),
    ("اختر 'كبير'::حجم", "SELECT 'كبير'::حجم"),
    ('أنشئ جدول أب (رقم عدد_صحيح مفتاح أساسي)', 'CREATE TABLE أب (رقم INTEGER PRIMARY KEY)'),
    (
        'أنشئ جدول ابن (رقم عدد_صحيح، أب عدد_صحيح، مفتاح أجنبي (أب) يشير_إلى أب (رقم)، تحقق (رقم > ٠)، فريد (رقم))',
        'CREATE TABLE ابن (رقم INTEGER, أب INTEGER, FOREIGN KEY (أب) REFERENCES أب (رقم), CHECK (رقم > 0), UNIQUE (رقم))',
    ),
    (
        'أنشئ جدول مركب (مفتاح نص، ب عدد_صحيح، مفتاح أساسي (مفتاح، ب))',
        'CREATE TABLE مركب (مفتاح TEXT, ب INTEGER, PRIMARY KEY (مفتاح, ب))',
    ),
    ('اوصف مركب', 'DESCRIBE مركب'),
    ('اوصف ابن', 'DESCRIBE ابن'),
    ('اعرض جداول', 'SHOW TABLES'),
    ('ابدأ معاملة', 'BEGIN TRANSACTION'),
    ('احذف من بط', 'DELETE FROM بط'),
    ('تراجع', 'ROLLBACK'),
    ('اختر عدد(*) من بط', 'SELECT count(*) FROM بط'),
    ('أنشئ مخطط مزرعة', 'CREATE SCHEMA مزرعة'),
    ('أنشئ جدول مزرعة.وز (س عدد_صحيح)', 'CREATE TABLE مزرعة.وز (س INTEGER)'),
    ('أسقط مخطط مزرعة تتابعي', 'DROP SCHEMA مزرعة CASCADE'),
    (
        "انسخ (اختر * من بحيرات) إلى 'lakes.csv' (format csv، header صحيح)",
        "COPY (SELECT * FROM بحيرات) TO 'lakes.csv' (format csv, header TRUE)",
    ),
    ("اختر * من اقرأ_csv('lakes.csv')", "SELECT * FROM read_csv('lakes.csv')"),
    ('أنشئ جدول ب٢ (رقم عدد_صحيح، اسم نص)', 'CREATE TABLE ب٢ (رقم INTEGER, اسم TEXT)'),
    ("انسخ ب٢ من 'lakes.csv'", "COPY ب٢ FROM 'lakes.csv'"),
    ('اختر * من ب٢', 'SELECT * FROM ب٢'),
    ('أسقط جدول ابن', 'DROP TABLE ابن'),
    ('اختر \'؛ ،١\'، "اسم"، $$؟$$ /* تعليق ؛ */ \u200f من بحيرات', 'SELECT \'؛ ،١\', "اسم", $$؟$$ FROM بحيرات'),
    ('اِخْتَر اسم مـــن بحيرات بحد 1', 'SELECT اسم FROM بحيرات LIMIT 1'),
    ('اختر ١٬٥٠٠ + ٢٫٥', 'SELECT 1_500 + 2.5'),
    ('اجعل threads = 1', 'SET threads = 1'),
    ('اشرح اختر ١', 'EXPLAIN SELECT 1'),
    ('لخّص بحيرات', 'SUMMARIZE بحيرات'),
    ('استخدم memory', 'USE memory'),
]


def run(con, query):
    result = con.execute(query)
    return [d[0] for d in result.description or []], result.fetchall()


arabic = duckdb.connect(config={"allow_unsigned_extensions": "true"})
english = duckdb.connect()
arabic.execute(f"LOAD '{os.path.abspath(sys.argv[1])}'")
arabic.execute("SET current_dialect = 'arabic'")
os.chdir(tempfile.mkdtemp())  # some statements write a file
failures = 0
for ar, en in PAIRS:
    expected = run(english, en)
    try:
        actual = run(arabic, ar)
    except duckdb.Error as e:
        actual = e
    if repr(actual) != repr(expected):
        failures += 1
        print(f"FAIL {ar}\n  expected {expected}\n  actual   {actual}")
print(f"{len(PAIRS) - failures} of {len(PAIRS)} passed")
sys.exit(failures > 0)
