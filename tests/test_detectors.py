import unittest
from src.detectors import PIIDetector
from src.replacements import PIIReplacer

class TestPIIDetectors(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.detector = PIIDetector()
        cls.replacer = PIIReplacer()

    def test_email_detection(self):
        text = "Contact us at rashi.patil@gmail.com or john.doe@example.com for details."
        results = self.detector.detect(text)
        emails = [r.original for r in results if r.pii_type == "EMAIL"]
        self.assertIn("rashi.patil@gmail.com", emails)
        self.assertIn("john.doe@example.com", emails)

    def test_phone_detection(self):
        # Positive case with prefix
        t1 = "Our promoter contact is +91 9876543210."
        r1 = self.detector.detect(t1)
        phones1 = [r.original for r in r1 if r.pii_type == "PHONE"]
        self.assertIn("+91 9876543210", phones1)

        # Positive case with keyword context
        t2 = "Mobile: 9876543210 or Telephone: +1 555 123 4567"
        r2 = self.detector.detect(t2)
        phones2 = [r.original for r in r2 if r.pii_type == "PHONE"]
        self.assertIn("9876543210", phones2)
        self.assertIn("+1 555 123 4567", phones2)

        # Negative case: bare 10-digit number representing capital/shares without phone context
        t3 = "The company issued 9876543210 equity shares aggregating to millions."
        r3 = self.detector.detect(t3)
        phones3 = [r.original for r in r3 if r.pii_type == "PHONE"]
        self.assertEqual(len(phones3), 0)

    def test_ssn_detection(self):
        t1 = "His SSN is 123-45-6789."
        r1 = self.detector.detect(t1)
        ssn1 = [r.original for r in r1 if r.pii_type == "SSN"]
        self.assertIn("123-45-6789", ssn1)

        # Raw ssn with context
        t2 = "Social Security number is 123456789."
        r2 = self.detector.detect(t2)
        ssn2 = [r.original for r in r2 if r.pii_type == "SSN"]
        self.assertIn("123456789", ssn2)

        # Negative case: bare 9-digit number
        t3 = "The reference ID is 123456789."
        r3 = self.detector.detect(t3)
        ssn3 = [r.original for r in r3 if r.pii_type == "SSN"]
        self.assertEqual(len(ssn3), 0)

    def test_credit_card_detection(self):
        # Valid Luhn number (Visa test card)
        t1 = "Pay using card 4111 1111 1111 1111."
        r1 = self.detector.detect(t1)
        cc1 = [r.original for r in r1 if r.pii_type == "CREDIT_CARD"]
        self.assertIn("4111 1111 1111 1111", cc1)

        # Invalid Luhn number
        t2 = "Number 4111-1111-1111-1112 is not valid."
        r2 = self.detector.detect(t2)
        cc2 = [r.original for r in r2 if r.pii_type == "CREDIT_CARD"]
        self.assertEqual(len(cc2), 0)

    def test_ip_address_detection(self):
        t1 = "Connect to 192.168.1.100 and IPv6: 2001:db8:85a3:0000:0000:8a2e:0370:7334."
        r1 = self.detector.detect(t1)
        ips = [r.original for r in r1 if r.pii_type == "IP_ADDRESS"]
        self.assertIn("192.168.1.100", ips)
        self.assertIn("2001:db8:85a3:0000:0000:8a2e:0370:7334", ips)

        # Invalid octet
        t2 = "Wrong IP is 256.100.100.100."
        r2 = self.detector.detect(t2)
        ips2 = [r.original for r in r2 if r.pii_type == "IP_ADDRESS"]
        self.assertEqual(len(ips2), 0)

    def test_dob_detection(self):
        # With context
        t1 = "Date of Birth: 15/08/1998 and Born on: August 15, 1998."
        r1 = self.detector.detect(t1)
        dobs = [r.original for r in r1 if r.pii_type == "DOB"]
        self.assertIn("15/08/1998", dobs)
        self.assertIn("August 15, 1998", dobs)

        # Without context (business date)
        t2 = "The Annual Report dated 15/08/2025."
        r2 = self.detector.detect(t2)
        dobs2 = [r.original for r in r2 if r.pii_type == "DOB"]
        self.assertEqual(len(dobs2), 0)

    def test_name_detection(self):
        t1 = "Rashi Patil and Rohan Dey attended the meeting."
        r1 = self.detector.detect(t1)
        names = [r.original for r in r1 if r.pii_type == "PERSON"]
        self.assertIn("Rashi Patil", names)
        self.assertIn("Rohan Dey", names)

    def test_company_detection(self):
        t1 = "Microsoft Corporation and ABC Technologies Private Limited are partners."
        r1 = self.detector.detect(t1)
        companies = [r.original for r in r1 if r.pii_type == "COMPANY"]
        self.assertIn("Microsoft Corporation", companies)
        self.assertIn("ABC Technologies Private Limited", companies)

        # Negative check: avoid redacting generic corporate words without context
        t2 = "The Company will consult its Board of Directors."
        r2 = self.detector.detect(t2)
        companies2 = [r.original for r in r2 if r.pii_type == "COMPANY"]
        self.assertNotIn("Company", companies2)
        self.assertNotIn("Board", companies2)

    def test_address_detection(self):
        t1 = "Registered at 123 MG Road, Mumbai, Maharashtra - 410501, India."
        r1 = self.detector.detect(t1)
        addresses = [r.original for r in r1 if r.pii_type == "ADDRESS"]
        self.assertTrue(any("123 MG Road" in addr for addr in addresses))

    def test_edge_cases(self):
        # 1. Multiple PII in one sentence
        t1 = "Contact Rohan Dey at rohan.dey@gmail.com, phone: 9876543210."
        r1 = self.detector.detect(t1)
        types = [ent.pii_type for ent in r1]
        self.assertIn("PERSON", types)
        self.assertIn("EMAIL", types)
        self.assertIn("PHONE", types)

        # 2. Punctuation handling
        t2 = "Send mail to cs.connect@kshinternational.com."
        r2 = self.detector.detect(t2)
        emails = [ent.original for ent in r2 if ent.pii_type == "EMAIL"]
        self.assertIn("cs.connect@kshinternational.com", emails)

    def test_consistent_replacement(self):
        repl1 = self.replacer.get_replacement("PERSON", "Kushal Hegde")
        repl2 = self.replacer.get_replacement("PERSON", "Kushal Hegde")
        self.assertEqual(repl1, repl2)

        # Different type/value must receive different replacement
        repl3 = self.replacer.get_replacement("PERSON", "Sarthak Malvadkar")
        self.assertNotEqual(repl1, repl3)

if __name__ == "__main__":
    unittest.main()
