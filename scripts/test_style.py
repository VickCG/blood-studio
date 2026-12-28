import unittest

from check_style import check


class BloodStyleTest(unittest.TestCase):
    def test_rejects_nested_iteration_even_on_one_line(self):
        source = "fn scan() { for row in rows { while more { read() } } }"
        self.assertIn((1, "nested loop"), list(check(source)))

    def test_sequential_loops_and_literals_are_allowed(self):
        source = '''fn scan() {
    let message = r#"// for { while {"#
    for row in rows { emit(row) }
    while more { read() }
}'''
        self.assertEqual([], list(check(source)))

    def test_checks_limits(self):
        cases = [
            ("fn read(one: str, two: str, three: str, four: str) {}", "more than three parameters"),
            ("fn run() { if ready { if full { if done {} } } }", "control flow exceeds two levels"),
            ("fn run() {\n" + "\n" * 49 + "}", "function exceeds 50 lines"),
            ("\n" * 401, "file exceeds 400 lines"),
        ]
        for source, expected in cases:
            with self.subTest(expected=expected):
                self.assertIn(expected, [message for _, message in check(source)])


if __name__ == "__main__":
    unittest.main()
