# BattaDB 🦆

Write DuckDB queries in Arabic. *Batta* (بطة) is Arabic for duck.

BattaDB is a DuckDB extension, based on [EendDB](https://github.com/Dtenwolde/eenddb) by [Dtenwolde](https://github.com/Dtenwolde), which does the same in
Dutch. It targets DuckDB **v2.0.1**; an extension only loads in the DuckDB version it was built for.

```sql
اختر اسم، وزن
من بط
حيث وزن > ١٫٣ و اسم هو ليس فارغ
رتّب حسب وزن تنازلي
بحد ١٠;
```

## 1. Get it

### Download

Each [release](https://github.com/geertjanw/BattaDB/releases) has two downloads per platform (Linux x64 and ARM, Mac with Apple
silicon, Windows x64). You need only one of them:

- `battadb-shell-….zip`: a DuckDB shell with BattaDB already built in, the easiest way to try it
- `battadb-extension-….zip`: the extension, to load into another DuckDB 2.0.1

The files are not signed. If macOS refuses to open one, run `xattr -d com.apple.quarantine` on it after unzipping.

### Or build it yourself

You need git, Python 3, CMake and a C++ compiler. The first build compiles all of DuckDB, so it takes a while.

```sh
git clone --recurse-submodules https://github.com/geertjanw/BattaDB
cd BattaDB
make
```

This produces:

- `build/release/duckdb`: a DuckDB shell with BattaDB already built in
- `build/release/extension/battadb/battadb.duckdb_extension`: the extension, to load into another DuckDB 2.0.1

## 2. Switch it on

**In the BattaDB shell** (`./duckdb` from the download, or `./build/release/duckdb`):

```sql
SET current_dialect = 'arabic';
```

**In a regular DuckDB 2.0.1 shell**, started with `duckdb -unsigned` because the extension is not signed:

```sql
LOAD '/full/path/to/battadb.duckdb_extension';
SET current_dialect = 'arabic';
```

**In Python** (`pip install duckdb==2.0.1`):

```python
import duckdb

con = duckdb.connect(config={"allow_unsigned_extensions": "true"})
con.execute("LOAD '/full/path/to/battadb.duckdb_extension'")
con.execute("SET current_dialect = 'arabic'")
print(con.sql("اختر ٤٢ باسم الجواب"))
```

Put the `SET` on a line of its own: a query on the same line is read before the dialect changes.

### What `SET current_dialect` does

`SET current_dialect` tells DuckDB which language rules to use for reading your queries. With `'arabic'`, DuckDB reads them
using the rules BattaDB adds: Arabic keywords, digits, punctuation and word order. Everything after that step, such as your
data, the calculations and the results, stays the same.

How it behaves in DuckDB 2.0.1:

- **Off by default:** it starts as `NULL`, meaning normal DuckDB SQL. You have to set it again each time you connect.
- **Only your connection:** other connections aren't affected, and `SET GLOBAL` gives an error.
- **One dialect at a time:** choosing another replaces the current one.
- **The dialect must be loaded first:** otherwise you get `Dialect "arabic" is not installed`.

```sql
FROM duckdb_dialects();                     -- which dialects are available
SET current_dialect = 'arabic';             -- switch on
SELECT current_setting('current_dialect');  -- which one is active
RESET current_dialect;                      -- back to normal
```

Don't confuse it with `dialect_compatibility_mode`, a separate setting for behaving like another engine, such as Spark.

The setting is new in DuckDB 2.0, take a look at the references below for details:

- [Configuration reference](https://duckdb.org/docs/2.0/configuration/overview), under the local options: one table row,
  listing it as a `VARCHAR` that defaults to `NULL`.
- [The pull request that added it](https://github.com/duckdb/duckdb/pull/25508) has the best explanation. For example, a
  dialect can also switch on a matching compatibility mode, which BattaDB doesn't use.
- [DuckDB's parser page](https://duckdb.org/docs/2.0/sql/peg_parser) gives background on how extensions can add grammar
  rules, though doesn't cover this setting.
- [The code itself](https://github.com/duckdb/duckdb/blob/v2.0.1/src/include/duckdb/parser/peg/dialect_extension.hpp) is the
  reference for building a dialect, and what BattaDB is based on.

## 3. Try it

Create two tables, lakes and ducks:

```sql
أنشئ جدول بحيرات (رقم عدد_صحيح مفتاح أساسي، اسم نص);
أدخل في بحيرات القيم (١، 'الكبرى')، (٢، 'الصغرى');

أنشئ جدول بط (رقم عدد_صحيح، اسم نص، وزن عدد_عشري(٥،٢)، ميلاد تاريخ، بحيرة عدد_صحيح);
أدخل في بط القيم
  (١، 'بطوط'، ١٫٢، '2024-01-05'، ١)،
  (٢، 'زيزي'، ١٫٥، '2024-03-01'، ١)،
  (٣، 'دهب'، فارغ، '2025-07-09'، ٢);
```

The results below are shown as tables, because mixed text directions can scramble the output of the shell.

**Everything in a table**

```sql
اختر * من بط;
```

| رقم | اسم | وزن | ميلاد | بحيرة |
|---|---|---|---|---|
| 1 | بطوط | 1.20 | 2024-01-05 | 1 |
| 2 | زيزي | 1.50 | 2024-03-01 | 1 |
| 3 | دهب | NULL | 2025-07-09 | 2 |

**Filter: ducks heavier than 1.3**

```sql
اختر اسم، وزن من بط حيث وزن > ١٫٣;
```

| اسم | وزن |
|---|---|
| زيزي | 1.50 |

**Left join and grouping: count and average weight per lake**

```sql
اختر ب.اسم، عدد(*) باسم العدد، متوسط(ط.وزن) باسم المتوسط
من بط ط اربط يسار بحيرات ب على ط.بحيرة = ب.رقم
جمّع حسب ب.اسم
رتّب حسب العدد تنازلي;
```

| اسم | العدد | المتوسط |
|---|---|---|
| الكبرى | 2 | 1.35 |
| الصغرى | 1 | NULL |

**CASE: heavy, unknown or light**

```sql
اختر اسم، في_حالة عندما وزن > ١٫٣ إذن 'ثقيل'
              عندما وزن هو فارغ إذن 'مجهول'
              وإلا 'خفيف' انتهى باسم فئة
من بط;
```

| اسم | فئة |
|---|---|
| بطوط | خفيف |
| زيزي | ثقيل |
| دهب | مجهول |

**Window function: order of birth within each lake**

```sql
اختر اسم، بحيرة، رقم_الصف() عبر (قسّم حسب بحيرة رتّب حسب ميلاد) باسم ترتيب
من بط
رتّب حسب رقم;
```

| اسم | بحيرة | ترتيب |
|---|---|---|
| بطوط | 1 | 1 |
| زيزي | 1 | 2 |
| دهب | 2 | 1 |

**CTE: count the heavy ducks**

```sql
مع ثقال كالتالي (اختر * من بط حيث وزن > ١٫٣) اختر عدد(*) باسم العدد من ثقال;
```

| العدد |
|---|
| 1 |

**Arabic and English mixed**

```sql
اختر اسم، count(*) OVER () AS total من بط رتّب حسب رقم LIMIT 1;
```

| اسم | total |
|---|---|
| بطوط | 3 |

**Update and delete**

```sql
حدّث بط اجعل وزن = ٢ حيث رقم = ٣;
احذف من بط حيث رقم = ١;
اختر اسم، وزن من بط رتّب حسب رقم;
```

| اسم | وزن |
|---|---|
| زيزي | 1.50 |
| دهب | 2.00 |

**Mistakes** are reported as usual, here for an unfinished `حيث` and a column that does not exist:

```
اختر * من بط حيث;
Parser Error: syntax error at or near ";"

اختر لون من بط;
Binder Error: Referenced column "لون" not found in FROM clause!
Candidate bindings: "وزن", "ميلاد", "رقم"
```

Results come back with regular digits and `NULL`: BattaDB translates what you type, not what DuckDB prints.

## Vocabulary

| English | Arabic | English | Arabic |
|---|---|---|---|
| SELECT … FROM | اختر … من | INSERT INTO … VALUES | أدخل في … القيم |
| WHERE | حيث | UPDATE … SET | حدّث … اجعل |
| AND / OR / NOT | و / أو / ليس | DELETE FROM | احذف من |
| GROUP BY | جمّع حسب | CREATE TABLE | أنشئ جدول |
| HAVING | بشرط | CREATE VIEW … AS | أنشئ عرض … كالتالي |
| ORDER BY … ASC / DESC | رتّب حسب … تصاعدي / تنازلي | ALTER TABLE | عدّل جدول |
| LIMIT / OFFSET | بحد / بعد_تخطي | DROP TABLE | أسقط جدول |
| AS | باسم | PRIMARY KEY | مفتاح أساسي |
| DISTINCT | مميز | NULL / TRUE / FALSE | فارغ / صحيح / خطأ |
| JOIN … ON | اربط … على | INTEGER / BIGINT | عدد_صحيح / عدد_كبير |
| LEFT / RIGHT / FULL JOIN | اربط يسار / يمين / كامل | DECIMAL / DOUBLE | عدد_عشري / مزدوج |
| IS NULL / IS NOT NULL | هو فارغ / هو ليس فارغ | TEXT / BOOLEAN | نص / منطقي |
| IN / LIKE | في / مثل | DATE / TIMESTAMP | تاريخ / طابع_زمني |
| BETWEEN … AND | بين … و | count / sum / avg | عدد / مجموع / متوسط |
| CASE WHEN THEN ELSE END | في_حالة عندما إذن وإلا انتهى | min / max | أصغر / أكبر |

The full lists are in [`src/translations`](src/translations): keywords, functions and types.

## Good to know

- **Keyword spelling is forgiving.** Diacritics and tatweel are ignored, and أ/إ/آ/ا, ى/ي and ة/ه are treated as the same.
  Table and column names are kept exactly as typed.
- **Digits and punctuation.** `٠-٩` (with `٫` and `٬`) and `،` `؛` `؟` `٪` work outside of quoted text. The BattaDB shell
  accepts both `؛` and `;` at the end of a statement; a regular DuckDB shell only accepts `;`.
- **`و` is a separate word:** write `س > ١ و ص < ٢`, not `وص < ٢`.
- **English still works,** also mixed: `اختر count(*) FROM بط;`.
- **Word order** follows Arabic for joins (`اربط يسار`), `مفتاح أساسي`, `مفتاح أجنبي` and `الصف الحالي`.
- **Error messages** point at the right spot, but are in English and name the English keyword (`WHERE` for `حيث`).
- **Autocomplete** in the DuckDB shell suggests Arabic keywords.
- **Colours:** the BattaDB shell colours Arabic keywords, numbers and quoted text like English ones. The exact colours depend
  on your terminal: keywords are blue on a dark background, for example. A regular DuckDB shell with the extension loaded
  does not colour Arabic keywords, because it only knows the English ones.
- **Some words are reserved,** such as `من`, `جدول`, `صحيح` and `كامل`. To use one as a name, put it in double quotes.
- **Functions without an Arabic name** keep their English one, and so do options and settings (`format`, `threads`).
  Double quotes, as in `"عدد"(...)`, call a function by its literal name.

## Arabic in the terminal

Terminals differ in how well they show right-to-left text. That only affects what you see: the queries and the data are not
changed by it.

The BattaDB shell helps terminals with this by adding invisible direction marks around Arabic text. They are only added on
the screen, not to your queries or to results that go to a file or pipe.

**Queries** that start with an Arabic word are laid out from right to left as a whole, with the semicolon on the left. You
can end them with `؛` or `;`. A line that starts with an English word, or has one in the middle, is only partly laid out from
right to left.

**Result tables** (the default `duckbox` mode) keep their columns in place. Without the marks, terminals that reorder
right-to-left text can swap neighbouring Arabic columns, and not in the same way on every row, so that a value appears under
the wrong heading.

In a regular DuckDB shell, a row of a table with the columns number, name, lake and weight can end up like this:

| | Column 1 | Column 2 | Column 3 | Column 4 |
|---|---|---|---|---|
| **Heading** | وزن (weight) | البحيرة (lake) | اسم (name) | رقم (number) |
| **Value** | 1 | 1.2 | الكبرى | بطوط |

If you see this, there or in one of the other table modes, switch to one value per line with `.mode line`. `.mode duckbox`
switches back.

## Changing a word

The translations have not been reviewed by a native speaker yet; corrections are welcome.

1. Edit the `.tsv` files in `src/translations`. Separate alternative spellings with `|`.
2. Run `python3 src/generate_words.py`. It reports missing words and words used twice.
3. Run `make`.

## Tests

```sh
make test
```

A larger suite runs Arabic statements next to their English equivalents and compares the results:

```sh
pip install duckdb==2.0.1
python3 test/test_battadb.py build/release/extension/battadb/battadb.duckdb_extension
python3 test/test_shell.py build/release/duckdb  # typing in the shell, not on Windows
```

## How it works

BattaDB is a [dialect](https://github.com/duckdb/duckdb/blob/v2.0.1/src/include/duckdb/parser/peg/dialect_extension.hpp) on
top of DuckDB's own parser; there is no copy of the parser in this repository.

- `src/arabic_text.cpp` handles spelling, digits and punctuation.
- `src/arabic_dialect.cpp` replaces every Arabic keyword by the English one while the query is split into words, and adjusts the
  word order. DuckDB's grammar does the rest. When a word turns out to be a name, such as a column called `اسم`, it gets
  its original spelling back.
- `src/arabic_words.cpp` is generated from the translations.
- `patches/shell.patch` lets DuckDB's shell colour the words of the active dialect, end a statement on `؛`, and lay out
  Arabic text correctly. It is applied to the `duckdb` folder automatically when building.

## License

MIT, see [LICENSE](LICENSE).
