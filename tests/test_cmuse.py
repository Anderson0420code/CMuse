import os
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from cmuse.cli import run_source
from cmuse.parser import parse
from cmuse.cgen import generate_c


class TestVM(unittest.TestCase):
    def test_hello(self):
        out = run_source('int main() { println("hi"); return 0; }')
        self.assertEqual(out, "hi\n")

    def test_arith(self):
        out = run_source("println(1 + 2 * 3); println(10 / 3); println(10 % 3);")
        self.assertEqual(out, "7\n3\n1\n")

    def test_recursion(self):
        src = """
        int fact(int n) { if (n <= 1) { return 1; } return n * fact(n - 1); }
        println(fact(10));
        """
        self.assertEqual(run_source(src), "3628800\n")

    def test_loop_and_array(self):
        src = """
        int[] a = [5, 3, 8];
        push(a, 1);
        int s = 0;
        for (int i = 0; i < len(a); i++) { s += a[i]; }
        println(s);
        println(a);
        """
        self.assertEqual(run_source(src), "17\n[5, 3, 8, 1]\n")

    def test_string_concat(self):
        src = 'str s = "a" + 1 + true; println(s);'
        self.assertEqual(run_source(src), "a1true\n")

    def test_short_circuit(self):
        src = """
        int calls = 0;
        bool side() { calls += 1; return true; }
        bool r = false && side();
        println(calls);
        """
        # globals: calls is top-level, side() assigns via GSTORE
        self.assertEqual(run_source(src), "0\n")

    def test_while_break(self):
        src = """
        int i = 0;
        while (true) { i++; if (i >= 5) { break; } }
        println(i);
        """
        self.assertEqual(run_source(src), "5\n")


class TestCBackend(unittest.TestCase):
    def run_c(self, src):
        c_src = generate_c(parse(src))
        with tempfile.TemporaryDirectory() as d:
            c_path = os.path.join(d, "prog.c")
            exe = os.path.join(d, "prog")
            with open(c_path, "w") as f:
                f.write(c_src)
            subprocess.run(["gcc", "-std=c99", "-w", c_path, "-o", exe], check=True)
            return subprocess.run([exe], capture_output=True, text=True).stdout

    def test_c_matches_vm(self):
        src = """
        int fib(int n) { if (n < 2) { return n; } return fib(n-1) + fib(n-2); }
        int main() {
            for (int i = 0; i < 10; i++) { print(fib(i)); print(" "); }
            println("");
            int[] a = [3, 1, 2];
            println(a);
            return 0;
        }
        """
        self.assertEqual(self.run_c(src), run_source(src))


if __name__ == "__main__":
    unittest.main()
