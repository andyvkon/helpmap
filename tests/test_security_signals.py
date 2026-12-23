import unittest
from app.security_signals import query_indicators,outcome_indicators
class SecuritySignalsTests(unittest.TestCase):
    def test_normal_and_bounded_input(self):
        self.assertEqual(query_indicators(b"category=jobs&state=IL"),())
        self.assertEqual(query_indicators(b"x"*5000),())
    def test_synthetic_possible_patterns_no_input_returned(self):
        self.assertEqual(query_indicators(b"q=union%20select"),("possible_sql_pattern",))
        self.assertEqual(query_indicators(b"q=%3Cscript%3E"),("possible_script_pattern",))
    def test_response_only_signals(self):
        self.assertEqual(outcome_indicators("/api/v2/admin/reviews",401),("protected_route_denial",))
        self.assertEqual(outcome_indicators("/api/v2/resources/nearby",422),("validation_rejection",))
        self.assertEqual(outcome_indicators("/api/v2/reviews",429),("rate_limit_response",))
        self.assertEqual(outcome_indicators("/api/v2/resources/nearby",200),())
