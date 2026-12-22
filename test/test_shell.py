"""Types queries into the BattaDB shell, and checks the colours, the semicolon and the result table. Needs a Unix-like system.

python test/test_shell.py path/to/duckdb
"""

import fcntl
import os
import pty
import re
import select
import struct
import sys
import tempfile
import termios
import time

# the colours of the dark mode of the shell
KEYWORD, NUMBER, STRING, PLAIN = "38;5;33", "38;5;212", "38;5;220", ""

# (dialect, [(text, colour), ...]): the texts are typed one after the other, separated by a space
TESTS = [
    (None, [("SELECT", KEYWORD), ("weight,", PLAIN), ("42", NUMBER), ("FROM", KEYWORD), ("ducks", PLAIN)]),
    (None, [("اختر", PLAIN), ("42", NUMBER)]),
    (
        "arabic",
        [
            ("اختر", KEYWORD),
            ("وزن", PLAIN),
            ("من", KEYWORD),
            ("بط", PLAIN),
            ("حيث", KEYWORD),
            ("وزن", PLAIN),
            (">", PLAIN),
            ("١٫٣", NUMBER),
            ("و", KEYWORD),
            ("لون", PLAIN),
            ("=", PLAIN),
            ("'أبيض'", STRING),
        ],
    ),
    # English keywords keep their colour, and spelling variants get one
    ("arabic", [("SELECT", KEYWORD), ("٤٢", NUMBER), ("مِن", KEYWORD), ("بط", PLAIN)]),
    # words that are reordered for the grammar
    (
        "arabic",
        [("اختر", KEYWORD), ("*", PLAIN), ("من", KEYWORD), ("بط", PLAIN), ("اربط", KEYWORD), ("يسار", KEYWORD)]
        + [("بحيرات", PLAIN), ("على", KEYWORD), ("صحيح", KEYWORD)],
    ),
]


class Shell:
    def __init__(self, path):
        pid, self.fd = pty.fork()
        if pid == 0:
            env = {k: v for k, v in os.environ.items() if k not in ("NO_COLOR", "AI_AGENT", "CLAUDECODE")}
            env.update(TERM="xterm-256color", LC_ALL="C.UTF-8", HOME=tempfile.mkdtemp())
            os.execve(path, [path, "-no-agent", "-dark-mode"], env)
        fcntl.ioctl(self.fd, termios.TIOCSWINSZ, struct.pack("HHHH", 40, 200, 0, 0))
        self.read(3)

    def read(self, seconds=0.5):
        output = b""
        end = time.time() + seconds
        while time.time() < end:
            if select.select([self.fd], [], [], 0.05)[0]:
                output += os.read(self.fd, 65536)
        return output.decode("utf-8", "replace")

    def type(self, text):
        for char in text:
            os.write(self.fd, char.encode())
            time.sleep(0.005)
        return self.read()


def coloured_line(output):
    """Returns the last version of the edited line as a list of (character, colour)"""
    line = output[output.rindex("memory") :]
    line = line[line.index("D ") + 2 :]
    colour, result = PLAIN, []
    for code, char in re.findall(r"\x1b\[([0-9;]*)[A-Za-z]|(.)", line, re.S):
        if char:
            if char in "\r\n":
                break
            result.append((char, colour))
        elif code in ("00", "0"):
            colour = PLAIN
        elif code in (KEYWORD, NUMBER, STRING):
            colour = code
    return result


failures = 0
for dialect, words in TESTS:
    shell = Shell(os.path.abspath(sys.argv[1]))
    if dialect:
        shell.type(f"SET current_dialect = '{dialect}';\r")
    line = coloured_line(shell.type(" ".join(text for text, _ in words)))
    expected = []
    for text, colour in words:
        expected += [(char, colour) for char in text] + [(" ", None)]
    actual = [(char, None if char == " " else colour) for char, colour in line if char != "\u200f"]
    if actual != expected[:-1]:
        failures += 1
        print(f"FAIL {' '.join(text for text, _ in words)}\n  expected {expected[:-1]}\n  actual   {actual}")
    os.close(shell.fd)

# (typed lines, whether the last one ends the statement)
SEMICOLON_TESTS = [
    (["اختر ٤٠ + ٢ باسم س؛"], True),
    (["اختر ٤٠ + ٢ باسم س;"], True),
    (["اختر ٤٠ + ٢ باسم س؛ -- تعليق"], True),
    (["اختر ٤٠ + ٢ باسم س", "؛"], True),
    (["اختر ٤٠ + ٢ باسم س"], False),
    (["اختر ٤٠ + ٢ باسم \"؛\""], False),
]
for lines, ends in SEMICOLON_TESTS:
    shell = Shell(os.path.abspath(sys.argv[1]))
    shell.type("SET current_dialect = 'arabic';\r")
    output = [shell.type(line + "\r") for line in lines]
    if any("42" in o for o in output[:-1]) or ("42" in output[-1]) != ends:
        failures += 1
        print(f"FAIL {lines}")
    os.close(shell.fd)

# Arabic cells next to each other are separated by a left-to-right mark, so that terminals do not swap the columns
shell = Shell(os.path.abspath(sys.argv[1]))
output = re.sub(r"\x1b\[[0-9;]*[A-Za-z]", "", shell.type("SELECT 'بطوط' AS اسم, 'الكبرى' AS بحيرة;\r"))
for left, right in (("اسم", "بحيرة"), ("بطوط", "الكبرى")):
    if not re.search(f"{left}\u200f\u200e +│ +\u200f{right}", output):
        failures += 1
        print(f"FAIL no separation between {left} and {right}")
os.close(shell.fd)

# lines that start with Arabic are laid out from right to left as a whole, including the semicolon and dates
RLM = "\u200f"
LAYOUT_TESTS = [
    ("اختر * من بط;", f"{RLM}اختر * من بط;{RLM}"),
    ("اختر '2024-01-05'، 1.5;", f"{RLM}اختر '{RLM}2024-01-05'، {RLM}1.5;{RLM}"),
    ("اختر (٥،٢);", f"{RLM}اختر (٥،{RLM}٢);{RLM}"),
    ("SELECT 'بط';", "SELECT 'بط';"),
]
for query, expected in LAYOUT_TESTS:
    shell = Shell(os.path.abspath(sys.argv[1]))
    actual = "".join(char for char, _ in coloured_line(shell.type(query)))
    if actual != expected:
        failures += 1
        print(f"FAIL {query}: {actual!r}")
    os.close(shell.fd)

# Apple's terminal draws lam and alef as one character that is one position wide, which needs an extra space
for program, spaces in (("Apple_Terminal", 2), ("other", 1)):
    os.environ["TERM_PROGRAM"] = program
    shell = Shell(os.path.abspath(sys.argv[1]))
    output = re.sub(r"\x1b\[[0-9;]*[A-Za-z]", "", shell.type("SELECT 1 AS ميلاد;\r"))
    if not re.search(f"ميلاد{RLM}\u200e{' ' * spaces}│", output):
        failures += 1
        print(f"FAIL width of lam and alef in {program}")
    os.close(shell.fd)

total = len(TESTS) + len(SEMICOLON_TESTS) + len(LAYOUT_TESTS) + 4
print(f"{total - failures} of {total} passed")
sys.exit(failures > 0)
