import unittest

from email_automation_kit.template import extract_variables, render_many, render_template


class TestTemplate(unittest.TestCase):
    def test_simple_variable(self):
        self.assertEqual(render_template("Hi {{name}}!", {"name": "Ada"}), "Hi Ada!")

    def test_multiple_variables(self):
        out = render_template("{{name}} owes {{amount}}", {"name": "Bo", "amount": 42})
        self.assertEqual(out, "Bo owes 42")

    def test_if_true(self):
        out = render_template("Hi{{#if vip}} VIP{{/if}}", {"vip": "yes"})
        self.assertEqual(out, "Hi VIP")

    def test_if_false_missing_field(self):
        out = render_template("Hi{{#if vip}} VIP{{/if}}", {})
        self.assertEqual(out, "Hi")

    def test_if_falsey_strings(self):
        for value in ("", "false", "0", "no", None):
            self.assertEqual(render_template("A{{#if x}}B{{/if}}C", {"x": value}), "AC")

    def test_nested_if(self):
        tpl = "{{#if a}}1{{#if b}}2{{/if}}3{{/if}}"
        self.assertEqual(render_template(tpl, {"a": 1, "b": 1}), "123")
        self.assertEqual(render_template(tpl, {"a": 1, "b": 0}), "13")
        self.assertEqual(render_template(tpl, {"a": 0, "b": 1}), "")

    def test_unclosed_if_raises(self):
        with self.assertRaises(ValueError):
            render_template("{{#if a}}x", {"a": 1})

    def test_missing_error(self):
        with self.assertRaises(KeyError):
            render_template("Hi {{name}}", {}, missing="error")

    def test_missing_keep(self):
        self.assertEqual(render_template("Hi {{name}}", {}, missing="keep"), "Hi {{name}}")

    def test_missing_blank(self):
        self.assertEqual(render_template("Hi {{name}}!", {}, missing="blank"), "Hi !")

    def test_missing_default(self):
        out = render_template("Hi {{name}}", {}, missing="default", defaults={"name": "friend"})
        self.assertEqual(out, "Hi friend")

    def test_bad_policy(self):
        with self.assertRaises(ValueError):
            render_template("x", {}, missing="explode")

    def test_extract_variables(self):
        self.assertEqual(extract_variables("{{name}} {{#if vip}}{{city}}{{/if}}"), {"name", "vip", "city"})

    def test_render_many(self):
        out = render_many("Hi {{name}}", [{"name": "A"}, {"name": "B"}])
        self.assertEqual(out, ["Hi A", "Hi B"])

    def test_none_value_is_missing(self):
        self.assertEqual(render_template("[{{name}}]", {"name": None}, missing="blank"), "[]")


if __name__ == "__main__":
    unittest.main()
