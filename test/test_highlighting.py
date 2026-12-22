"""Types queries into the BattaDB shell and checks which words are coloured. Needs a Unix-like system.

python test/test_highlighting.py path/to/duckdb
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
    actual = [(char, None if char == " " else colour) for char, colour in line]
    if actual != expected[:-1]:
        failures += 1
        print(f"FAIL {' '.join(text for text, _ in words)}\n  expected {expected[:-1]}\n  actual   {actual}")
    os.close(shell.fd)
print(f"{len(TESTS) - failures} of {len(TESTS)} passed")
sys.exit(failures > 0)
